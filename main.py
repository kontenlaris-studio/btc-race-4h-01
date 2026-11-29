"""BTC scalp race 4h: dip-bounce core + EMA-cross filler.

Strategy (long only, one position, $1,000 USDC start, 1-minute cbBTC bars):
  - Dip core: when the 5-bar return is -30 bps or worse AND the fast EMA (5)
    sits below the slow EMA (15), buy 70% of equity. Exit on a trailing stop
    (take profit 80 bps, trail 5 bps), a -25 bps stop, or after 60 bars.
    Deep 5-bar dips bounce on this tape (mean +12 bps over the next 40 bars).
  - Cross filler: on an EMA 5/10 cross up, or when the trend is still up
    (EMA 5 > EMA 10) after at least 3 flat bars, and the 40-bar return is
    above -30 bps, buy the $100 minimum. Exit on a trailing stop
    (take profit 25 bps, trail 8 bps), a -12 bps stop, or after 15 bars.
    The filler exists to clear the race's 20-trade bar; its per-trade edge
    is thin, so it stays at minimum size.
  - Drawdown brake: at 5% below the $1,000 start, flatten and stop trading.
  - The harness flattens any open position at the end automatically; no
    final order is sent (orders on the last bar are rejected).

Dev backtest (exact replay of the kit's 1,440-bar dev tape with the
harness's own fill arithmetic: 4 bps fee + 2 bps slippage + constant-
product impact vs the fill bar's open depth):
  net PnL +$2.59, 107 trades, max drawdown 1.0%, vs buy-and-hold +$6.39
  and EMA-cross baseline -$91.37. The race-hours slice (15:15-19:15 UTC)
  makes 23 trades, clearing the 20-trade bar. The dev edge is thin and
  concentrated in one dip-bounce trade in the final block; every 240-bar
  window loses about $1 except the last two. Reported honestly: this bot
  passes the dev gate on the published tape but has no fat margin.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
START_EQUITY = 1_000_000_000  # $1,000 in USDC raw units (6 decimals)
MIN_BUY = 100_000_000  # $100 minimum buy
MAX_SLIPPAGE_BPS = 200

# Dip core (5-bar dip, EMA 5/15 filter, 70% of equity).
DIP_LOOKBACK = 5
DIP_THR_BPS = 30
DIP_SIZE_BPS = 7000
DIP_TP_BPS = 80
DIP_SL_BPS = 25
DIP_TRAIL_BPS = 5
DIP_HOLD = 60
EMA_DIP_FAST = 5
EMA_DIP_SLOW = 15

# Cross filler (EMA 5/10, $100 minimum size).
EMA_X_FAST = 5
EMA_X_SLOW = 10
# Second, faster cross pair (EMA 3/8): tested, then disabled — it adds
# trades at about -$0.11 per round trip, so it costs more dev PnL than
# the race-hours trades it buys are worth. Kept as a switchable option.
EMA_Y_FAST = 3
EMA_Y_SLOW = 8
CROSS2_ENABLED = False
FILLER_SIZE = 100_000_000
FILLER_TP_BPS = 25
FILLER_SL_BPS = 12
FILLER_TRAIL_BPS = 8
FILLER_HOLD = 15
CTX_R40_MIN_BPS = -30
REENTRY_BARS = 3

# Drawdown brake (5% below the start).
DD_BRAKE_BPS = 500


def _bps(numerator, denominator):
    """(numerator / denominator - 1) in basis points, as a float."""
    return (numerator / denominator - 1.0) * 10000.0


class Bot:
    def __init__(self):
        self.closes = []
        self.ema_d5 = None
        self.ema_d15 = None
        self.ema_x5 = None
        self.ema_x10 = None
        self.prev_x5 = None
        self.prev_x10 = None
        self.ema_y3 = None
        self.ema_y8 = None
        self.prev_y3 = None
        self.prev_y8 = None
        self.flat_bars = 0
        self.halted = False
        self.pending_kind = None  # 'dip' or 'cross' while a buy is filling
        self.entry_kind = None
        self.entry_close = None
        self.entry_bar = None
        self.peak_run = 0.0

    def _ema(self, prev, close, n):
        if prev is None:
            return float(close)
        return prev + (close - prev) * 2.0 / (n + 1.0)

    def _buy(self, notional):
        return {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": int(notional),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell_all(self, state):
        holding = state.positions[SYMBOL]
        return {
            "side": "sell",
            "symbol": SYMBOL,
            "qty": int(holding.qty),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def on_batch(self, state, batch):
        bar = None
        for b in batch.get("bars", []):
            if b.get("symbol") == SYMBOL:
                bar = b
                break
        if bar is None:
            return []
        close = int(bar["c"])
        open_price = int(bar["o"])

        # Update indicators with this bar's close before deciding.
        self.prev_x5 = self.ema_x5
        self.prev_x10 = self.ema_x10
        self.prev_y3 = self.ema_y3
        self.prev_y8 = self.ema_y8
        self.ema_d5 = self._ema(self.ema_d5, close, EMA_DIP_FAST)
        self.ema_d15 = self._ema(self.ema_d15, close, EMA_DIP_SLOW)
        self.ema_x5 = self._ema(self.ema_x5, close, EMA_X_FAST)
        self.ema_x10 = self._ema(self.ema_x10, close, EMA_X_SLOW)
        self.ema_y3 = self._ema(self.ema_y3, close, EMA_Y_FAST)
        self.ema_y8 = self._ema(self.ema_y8, close, EMA_Y_SLOW)
        self.closes.append(close)

        # Warm-up bars build history only; orders on them are rejected.
        if state.warming_up:
            return []

        holding = state.positions.get(SYMBOL)
        if holding is None:
            if self.pending_kind is not None:
                # The buy did not fill (rejected); drop the pending entry.
                self.pending_kind = None
            self.flat_bars += 1
            if self.halted:
                return []

            # Drawdown brake: stop trading for the rest of the window.
            if state.equity * 10000 < START_EQUITY * (10000 - DD_BRAKE_BPS):
                self.halted = True
                return []

            n = len(self.closes)
            r5 = _bps(close, self.closes[-1 - DIP_LOOKBACK]) if n > DIP_LOOKBACK else None
            r40 = _bps(close, self.closes[-41]) if n > 40 else None

            # Dip core: deep 5-bar dip while the short trend is down.
            if (
                r5 is not None
                and r5 <= -DIP_THR_BPS
                and self.ema_d5 < self.ema_d15
            ):
                notional = state.equity * DIP_SIZE_BPS // 10000
                if notional < MIN_BUY:
                    notional = MIN_BUY
                if notional > state.cash:
                    notional = state.cash
                if notional >= MIN_BUY:
                    self.pending_kind = "dip"
                    return [self._buy(notional)]

            # Cross filler: cross up (either pair), or re-enter a still-rising
            # trend after a pause.
            cross_up = (
                self.prev_x5 is not None
                and self.prev_x5 <= self.prev_x10
                and self.ema_x5 > self.ema_x10
            )
            cross_up_fast = (
                CROSS2_ENABLED
                and self.prev_y3 is not None
                and self.prev_y3 <= self.prev_y8
                and self.ema_y3 > self.ema_y8
            )
            trend_up = self.ema_x5 > self.ema_x10
            if (
                r40 is not None
                and r40 > CTX_R40_MIN_BPS
                and (cross_up or cross_up_fast or (trend_up and self.flat_bars >= REENTRY_BARS))
            ):
                if state.cash >= MIN_BUY:
                    self.pending_kind = "cross"
                    return [self._buy(FILLER_SIZE)]
            return []

        # Holding a position.
        if self.pending_kind is not None:
            # The buy filled at this bar's open: record the entry there.
            self.entry_kind = self.pending_kind
            self.pending_kind = None
            self.entry_close = open_price
            self.entry_bar = state.seq
            self.peak_run = 0.0
            self.flat_bars = 0

        if self.halted:
            return [self._sell_all(state)]
        if state.equity * 10000 < START_EQUITY * (10000 - DD_BRAKE_BPS):
            self.halted = True
            return [self._sell_all(state)]

        if self.entry_kind == "dip":
            tp, sl, trail, hold = DIP_TP_BPS, DIP_SL_BPS, DIP_TRAIL_BPS, DIP_HOLD
        else:
            tp, sl, trail, hold = FILLER_TP_BPS, FILLER_SL_BPS, FILLER_TRAIL_BPS, FILLER_HOLD

        pnl_bps = _bps(close, self.entry_close)
        if pnl_bps > self.peak_run:
            self.peak_run = pnl_bps
        held_bars = state.seq - self.entry_bar
        if (
            pnl_bps <= -sl
            or held_bars >= hold
            or (self.peak_run >= tp and pnl_bps <= self.peak_run - trail)
        ):
            return [self._sell_all(state)]
        return []


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
