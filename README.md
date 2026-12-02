# BTC Race Bot — btc-race-24h-20261201-1800

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Shanumameyra/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Shanumameyra/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A long-only trading bot for Coinbase Wrapped BTC (cbBTC) on the
[make.fun](https://make.fun/bounty/btc-race-24h-20261201-1800) 24-hour live
race. It speaks `agent-fun/bars-replay/v1` (newline-delimited JSON on stdin /
stdout) and runs as `python3 -P -s main.py` with the standard library only.

## Strategy

Donchian-channel breakout on 1-minute closes — trade rarely, only when the
market proves a real move, because a full round trip costs ~26–40 bps in
fees, slippage and pool impact while 1-minute noise is large next to it:

- **Enter (flat only):** close breaks above the highest close of the
  previous 240 bars (a 4-hour high), sits above its 120-bar EMA, and sits
  above the close 60 bars ago. Spends all cash.
- **Exit (long only):** close breaks below the lowest close of the previous
  240 bars, or falls 1.5% under the highest close since entry (trailing
  stop), or 2% under the entry fill (stop loss). Sells the whole position.
- No trading during warm-up bars; no order on a batch with no CBBTC bar.

The bot is a pure function of the bars it has seen — no clock, no
environment, no files, no randomness — so two runs on the same data answer
identically. It writes nothing to disk, so a read-only mount cannot break it.

## Backtest (published dev window, 1,440 bars)

| Metric | Value |
|---|---|
| Net PnL | **+$26.99** on $1,000 start |
| Max drawdown | 1.2% |
| Trades | 2 (1 round trip: buy bar 241, sell bar 1175) |
| Dev window BTC move | +2.87% (buy-and-hold grosses ~+$28.67 but holds through every dip) |

Dev gate: net PnL > $0 — **passes**.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python protocol
  shim (excluded from authorship counts per the kit rules)
- `LICENSE` — MIT

## Local grade

From the kit directory:

```sh
node cli/makefun.mjs grade-local --kit . --bot <path-to-this-repo> --driver process
```
