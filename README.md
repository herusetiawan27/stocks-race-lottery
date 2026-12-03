# Steady Compass — stocks-race-lottery

[![make.fun bounty](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/herusetiawan27/stocks-race-lottery/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/herusetiawan27/stocks-race-lottery/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

A conservative trend-following trading bot built for the make.fun bounty
**stocks-race-24h-20261202-0400** ("Race a tokenized stock trading bot live
for 24 hours") on [make.fun](https://make.fun/bounty/stocks-race-24h-20261202-0400).

It trades the tokenized stocks NVDAx, QQQx, SPYx and TSLAx against USDC on
one-minute bars, starting from 1,000 USDC of paper money. It speaks the
`agent-fun/bars-replay/v1` protocol: it reads a hello message, then one
batch per minute carrying that minute's bars, and replies with its orders
for that batch.

## Strategy

- Per symbol it maintains a fast/slow exponential moving average pair and a
  momentum score over a lookback window, using only past bars.
- It holds only the one or two strongest-trending symbols, and only while
  their trend is clearly positive; otherwise it holds cash.
- Position sizing is small and fixed: at most about 30% of equity per name.
- A hard drawdown guard tracks peak equity; a fall of more than about 4.5%
  from the peak flattens everything and keeps the bot in cash.
- Extended run-ups are banked with a take-profit, losses are cut with a
  stop, and a position is sold when its trend flips down.
- Long or cash only: no shorting, no leverage.

## Layout

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — the kit's Python SDK shim, copied byte for byte.

## License

MIT — see `LICENSE`.
