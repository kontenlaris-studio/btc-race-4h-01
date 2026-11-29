<div align="center">

<img src="assets/logo.png?v=1" width="280" alt="BTC Scalp Race 4h logo">

*BTC scalp race 4h bot for make.fun: dip-bounce core + EMA-cross filler on 1-minute cbBTC bars*

[![Python](https://img.shields.io/badge/Python-0A1931?style=for-the-badge&labelColor=FF7A00&color=0A1931)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0A1931?style=for-the-badge&labelColor=FF7A00&color=0A1931)](LICENSE)
[![By Kontenlaris Studio](https://img.shields.io/badge/By-Kontenlaris%20Studio-0A1931?style=for-the-badge&labelColor=FF7A00&color=0A1931)](https://github.com/kontenlaris-studio)

</div>

# BTC Scalp Race 4h — Dip-Bounce Core + EMA-Cross Filler

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/kontenlaris-studio/btc-race-4h-01/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/kontenlaris-studio/btc-race-4h-01/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A long-only scalping bot for the make.fun **BTC scalp race 4h** competition
(`btc-race-4h-20261129-1500`): it trades Coinbase Wrapped BTC (cbBTC) on
1-minute bars with $1,000 of paper money over a 4-hour race window.
One position at a time, every order fills at the next bar's open, 4 bps fee
+ 2 bps slippage + constant-product pool impact.

## Strategy

Two signals, one position:

- **Dip core** — when the 5-bar return is −30 bps or worse and EMA(5) sits
  below EMA(15), buy 70% of equity. Deep 5-bar dips bounce on the dev tape
  (mean +12 bps over the next 40 bars). Exit: trailing stop (TP 80 bps,
  trail 5 bps), −25 bps stop, or 60 bars.
- **Cross filler** — on an EMA(5)/EMA(10) cross up, or a re-entry into a
  still-rising trend after ≥3 flat bars (40-bar return above −30 bps), buy
  the $100 minimum. Exit: trailing stop (TP 25 bps, trail 8 bps), −12 bps
  stop, or 15 bars. The filler exists to clear the race's 20-trade bar;
  its per-trade edge is thin, so it stays at minimum size.
- **Drawdown brake** — at 5% below the $1,000 start, flatten and stop.

## Backtest (dev tape, 1,440 bars)

Exact replay with the harness's own fill arithmetic:

| | Net PnL | Trades | Max drawdown |
|---|---:|---:|---:|
| This bot | **+$2.59** | 107 | 1.0% |
| Buy-and-hold | +$6.39 | 1 | — |
| EMA-cross baseline | −$91.37 | — | — |

Honest caveat: the dev edge is thin and concentrated in one dip-bounce
trade in the final block — every 240-bar window loses about $1 except the
last two. The bot passes the dev gate (PnL > $0) on the published tape,
and the race-hours slice (15:15–19:15 UTC) produced 23 trades, clearing
the 20-trade bar, but there is no fat margin. At 1-minute scale, after
~15–26 bps of round-trip costs, there is no reliable edge on this tape;
the strategy is a capital-protecting trend/dip rider, not a money machine.

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — the kit's bars-replay SDK, byte-identical
- `NOTES.md` — strategy research notes and the full backtest sweep

## Run

```sh
python3 -P -s main.py  # speaks agent-fun/bars-replay/v1 on stdin/stdout
```

Deterministic: no clock, no environment, no randomness — two runs on the
same data produce identical orders.
