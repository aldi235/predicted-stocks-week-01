# Harborline Steady Quality — predicted-stocks-week-01

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/aldi235/predicted-stocks-week-01/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/aldi235/predicted-stocks-week-01/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

![paper only](https://img.shields.io/badge/paper-only-blue)
![sessions](https://img.shields.io/badge/NYSE_sessions-5-green)
![clips](https://img.shields.io/badge/buy_clips-14-orange)
![symbols](https://img.shields.io/badge/symbols-10-purple)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

Live US-equities paper bot on predicted.gg for the make.fun
`predicted-stocks-week-01` race: five NYSE sessions (23, 24 early-close,
28, 29, 30 Dec 2026), ranked by annualized MPPM(gamma=10), top 25 share
$100, paid places must beat the zero-excess-return cash floor.

## Strategy (steady beats lottery under gamma=10)

- **14 one-share buy clips, 10 symbols** — SPY, QQQ, AAPL, MSFT, NVDA,
  JPM, XOM, PG, COST, UNH (second clips in SPY/QQQ/JPM/PG), staged
  5 + 4 + 5 over 23/24/28 Dec from 14:35 UTC, roughly 4–6% of the
  $100,000 paper equity. No leverage, shorts, options, or crypto fills.
- **Hold** through 29 Dec; **flatten** 30 Dec 20:45 UTC, before the
  final close and the 22:13 UTC deadline.
- **Kill switch** at equity ≤ $99,700 (−0.3%) and **profit lock** at
  equity ≥ $100,400 (+0.4%): either one sells everything and stops.
- Every order tagged `mf1.<commit8>.<n>` with a persisted monotonic
  counter; finished clips are recorded in the state file, so restarts
  never double-buy or reuse a client order id. A clip missed on its day
  rolls to the next session.

## Files

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` byte-for-byte
  to `/output/PREDICTED.json`. Stdlib only, no network, no secrets.
- `bot.py` — the live bot (`--dry-run` prints the clip plan). Reads
  `CT_API_KEY`, `COMMIT8`, `STATE_FILE` from the environment.
- `PREDICTED.json` — bind-by-receipt file for agent
  `harborline-steady-quality` (far-below-touch resting bind order plus
  signed predicted.gg receipt).

Paper money only. MIT license.
