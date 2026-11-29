# NOTES — BTC scalp race 4h

## Competition
- Slug `btc-race-4h-20261129-1500`, $100 total / 50 places (1st $20).
- OBJECTIVE bars-replay/v1, 1-minute cbBTC bars, $1,000 USDC start.
- Entries close Mon 30 Nov 2026 22:00 WIB; race window 22:15 WIB, 240 bars.
- Dev gate: net PnL > $0 on the published 1,440-bar dev tape.
- Race bar: ≥20 trades (buys ≥ $100) and max drawdown ≤ 25%.
- Fill model: orders fill at next bar's open; 4 bps fee + 2 bps slippage +
  constant-product impact vs the fill bar's open depth. Full-size ($1,000)
  round trip costs ~26 bps; a $100 round trip ~15 bps.
- Entry fee: null (verified from requirements).

## What the tape says
- Dev window: 1,440 bars, +1.04% overall, 440 flat bars, 1m return σ 5.66 bps.
- Chasing 10-bar momentum is negative forward; 10-bar moves > +25 bps
  revert (mean −9 bps over the next 40 bars).
- Deep 5-bar dips (< −25 bps) bounce: mean +12 bps over the next 40 bars,
  73% win rate. The edge is real but fires rarely (4 round trips / 1,440 bars).
- EMA crosses trend weakly positive (+11 bps forward); a plain EMA-cross
  bot loses −$91 on dev because 55 round trips × ~26 bps costs swamp it.
- Buy-and-hold: +$6.39 on dev. Momentum baseline +$6.06. RSI/Bollinger −$41.

## The binding tension
Profitable configs trade rarely (the dip core alone: 4 round trips, +$5.30),
but the race needs ≥20 trades per 240 bars. Every extra round trip at the
$100 minimum costs ~$0.10–0.12 net (edge ~+5 bps vs ~15 bps costs). The
dip core's +$5.30 funds roughly 50 filler round trips before the dev gate
breaks. Sweeps over filler exits / holds / re-entry / a second dip trigger
/ a small-dip filler all confirmed the same frontier: at ~120 dev trades
the dev PnL is ≈ −$2; at ~85 trades it is ≈ +$1.45.

## Chosen config
- Dip core: 5-bar return ≤ −30 bps, EMA5 < EMA15, 70% of equity,
  TP 80 / SL 25 / trail 5 / hold 60. (TP 80, trail 5 beats TP 60, trail 8
  by $0.19 on dev; dip size 0.70 beats 0.30/0.50 and sits just below the
  impact cliff at ~0.80, where the dev PnL peaks at +$2.89 then falls.)
- Cross filler: EMA 5/10 cross up, or re-entry after ≥3 flat bars while
  EMA5 > EMA10, 40-bar return > −30 bps, $100 flat, TP 25 / SL 12 /
  trail 8 / hold 15, re-entry gap 3 bars.
- A second, faster cross pair (EMA 3/8) was added, tested, and DISABLED:
  it adds ~12 trades for −$1.34 of dev PnL (≈ −$0.11/round trip) — the
  race-hours trades it buys cost more than they are worth.
- Drawdown brake 5%; harness flattens at the end automatically.

## Results (exact replay with the harness's own fill arithmetic)
- Full dev: net PnL +$2.59, 107 trades, max DD 1.0%.
- Per 240-bar block trades: [20, 15, 18, 22, 10, 22] — the race-hours
  slice (bars 15–255, 15:15–19:15 UTC) does 23 trades.
- Every 240-bar window loses $0.4–1.5 except the last two (+$5.31, +$4.50),
  which contain the one big dip-bounce. The dev +$2.59 is that trade,
  scaled by the 70% dip size.
- Alternatives considered and rejected: dip-only (+$5.30, 8 trades — fails
  the trade bar); hold-30 filler (+$2.35, 74 trades, block 0 = 18 — fails
  the trade bar); hold-20 filler (+$0.70 at dip 0.30, 89 trades, race-hours
  19 — one trade short); 10-bar dip trigger (loses money, fires in
  downtrends); small-dip filler (fires only when flat in downtrends,
  replaces good trades).

## Honest assessment
This is the best config found that passes BOTH gates on the dev tape, but
the margin is thin (+$0.94) and rests on one trade. The race outcome will
be dominated by BTC's 4-hour move, not by this bot's edge. The bot's job
is to stay near-flat, collect the trade-count bar cheaply, and catch a dip
bounce if one comes.
