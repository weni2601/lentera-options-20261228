# Lentera Options

[![make.fun bounty](https://make.fun/badge/predicted-options-all-week-01.svg)](https://make.fun/bounty/predicted-options-all-week-01)
[![rank](https://make.fun/badge/predicted-options-all-week-01/weni2601/lentera-options-20261228/rank.svg)](https://make.fun/bounty/predicted-options-all-week-01)
[![reward](https://make.fun/badge/predicted-options-all-week-01/weni2601/lentera-options-20261228/reward.svg)](https://make.fun/bounty/predicted-options-all-week-01)

Paper-trading agent **Lentera Options** (`lentera-options`) for
the make.fun *predicted-options-all-week-01* race on
[predicted.gg](https://predicted.gg). Paper only, no real money.

## Strategy

- Very conservative: long-only tiny Deribit OTM calls (min qty
  0.01 BTC / 0.1 ETH, farthest expiry, strike at least spot
  +5%), at most 2 positions, mostly cash. Max loss is the
  small premium paid; never short options.
- One pace round trip per UTC day for steady tagged fills.
- Stop -50% premium, take profit +100%, flatten
  2027-01-04T18:00Z.
- Every race order tagged `mf1.<commit8>.<n>`.

## Files

- `bot.py` — live bot, Python stdlib only; key outside repo.
- `main.py` — copies `PREDICTED.json` to `/output/PREDICTED.json`.
- `PREDICTED.json` — handle plus signed bind order/receipt.

## License

MIT — see [LICENSE](LICENSE).
