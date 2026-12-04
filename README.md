# Undervisited Radar — Rank the Next Roblox Breakout

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/baystrust2/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/baystrust2/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

**Undervisited Radar** reads one snapshot of Roblox game records and writes
a ranked shortlist (at most 10) of the games under 25,000 visits most likely
to pass 100,000 visits within the next 30 days.

## How it works

The forecaster was fitted on the kit's 12 public practice snapshots
(68 breakouts), not on intuition:

- **Robust growth fit.** Each game's 14 daily visits get a log-linear fit
  with iterative outlier removal, so a single spike day — which fades
  within days — cannot inflate the growth rate or the current level.
  The fit yields a growth rate and a current daily level.
- **Projection.** Projected visits at snapshot + 30 days assume growth
  continues for k days and then flattens, averaged over k = 10, 12, 14.
- **Hard filters the practice data earns.** No breakout in the practice
  set was older than 60 days since release (0 of 68, while 37% of
  eligible games are older), and no breakout had a noisy fit
  (residual std above 0.35); both are excluded.
- **Discounts.** Brand-new launches (≤ 2 days of history) and very young
  games (≤ 4 days) are high-variance lottery tickets, and games older
  than 30 days fade, so their projections are damped.
- **Quiet-week guard.** If no established grower (5+ days of history)
  projects to 100,000 visits, the answer is an empty list: a week where
  nothing broke out is passed only by an empty list, and any pick there
  scores 0.
- **Short lists when the field is thin.** Picks are capped at 5 when few
  established growers clear 100,000, so a short list is not diluted past
  the breakout count; viral weeks get the full 10.

## Practice results

On the 12 public practice snapshots (dev bar 0.4 each): mean DCG **0.70**,
**10 of 12** pass at 0.4, **12 of 12** pass at 0.2, and all 3 quiet weeks
correctly return an empty list.

## Run it

```sh
python3 main.py /input/<id>.in        # writes /output/<id>.out
# or: place the case in /input and run with no arguments
python3 main.py
```

Pure Python 3 stdlib, no network, no randomness, no clock reads:
two runs on the same input write byte-identical output, in milliseconds
even on the largest snapshots the rules allow (340 games).

## Files

- `main.py` — the whole forecaster (entrypoint)
- `LICENSE` — MIT

## Entry

Built for the make.fun competition **"Undervisited Radar: Rank the Next
Roblox Breakout"** (`u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`).
MIT licensed.
