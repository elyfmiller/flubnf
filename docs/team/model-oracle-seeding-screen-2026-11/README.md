# The Oracle SIHRS seeding screen (2026-12-01; range ends 2026-12-08)

Model lane, Ely's Windows PC. Asked by the Submission lane on 2026-11-27
(submission.md, For other lanes, "THE SEEDING ASSUMPTIONS, A SENSITIVITY
SCREEN, AFTER THE WEIGHT SCREEN"). The pre-registration was frozen before
any score and committed in 14da8f22 (19:33:20 UTC), 20 seconds before its
replays started ([RUNLOG.md](RUNLOG.md)).

| File | What it is |
|---|---|
| [PREREG.txt](PREREG.txt) | the pre-registration, frozen 2026-11-29 19:33 UTC; `sha256sum -c PREREG.txt.sha256` checks it (50613192...fe9e81) |
| [replay.py](replay.py), [replay.ps1](replay.ps1) | the replays in the live form, one arm's research knob on top |
| [check.py](check.py) | the identity check: a replay at the defaults against the weight screen's stored member |
| [score.py](score.py) | `build` (every arm's capped quantiles), `score` (the state cells), `report` (the tables, the bootstrap, the rule) |
| [pack.py](pack.py) | writes `data/` from the run folder, and checks P's L against the weight screen |
| [report.txt](report.txt) | the report as `score.py report` printed it |
| [data/quantiles-P.csv.gz](data/quantiles-P.csv.gz) | the past seasons' capped quantiles: season, as-of, location (FIPS), horizon, level, then one column per arm, whole admissions; 401,856 rows, 3.8 MB |
| [data/quantiles-S.csv.gz](data/quantiles-S.csv.gz) | the same for this season: 38,272 rows |
| [data/cells-P.csv.gz](data/cells-P.csv.gz), [data/cells-S.csv.gz](data/cells-S.csv.gz) | the scored state cells of every arm as `score.py score` wrote them, each with its `.json` (hub, truth's last week, cells per arm) |
| [RUNLOG.md](RUNLOG.md) | what ran, in order |

The records hold all six arms. The range ends (A10, A26, S70, S95)
joined them on 2026-12-08, when their replays were done.

The replays, the per-week arm files and the logs stay outside the
repository, at
`%USERPROFILE%\flubnf-model-research\oracle-seeding-screen-2026-11\run` on
Ely's PC.

## Result

**U fails test (a). Under the rule the attack rate stays at 0.18.**

| test | needed | U less L | passes |
|---|---|---|---|
| (a) P, window A, natural relWIS | 95% upper end at or below +0.010 | +0.0098 [-0.0072, +0.0285] | no |
| (b) P, window A, log relWIS | 95% upper end at or below +0.010 | -0.0015 [-0.0067, +0.0037] | yes |
| (c) S, natural relWIS | point at or below +0.010 | -0.0012 | yes |

The data:
- P, the past seasons: 84 as-of weeks, 17,466 state cells per arm. Truth
  and FluSight-baseline: hub 09c96ec8.
- S, this season: as-of 10-03 to 11-21. Truth through 11-21, at the
  reading's commit (cdcepi main fc6286fe). Cells count when their target
  week is 11-07 or earlier: 728 per arm, from the as-of weeks 10-03 to
  10-31.

The comparator, L, is the live form: on P, window A, relWIS 0.6711, log
0.7106, 95% coverage 0.893.

- **The point estimate is just under the margin; the interval is not.** On
  P, U is +0.0098 worse in natural relWIS. The interval's upper end is
  +0.0285, because the seasons disagree:

  | season | L | U | U less L |
  |---|---|---|---|
  | 2023-24 | 0.6853 | 0.7166 | +0.0313 |
  | 2024-25 | 0.6545 | 0.6447 | -0.0098 |
  | 2025-26 | 0.6883 | 0.7156 | +0.0273 |

- **On the log scale it is a tie**: -0.0015, with an interval of
  [-0.0067, +0.0037].
- **Coverage does not move.** 95% coverage on P, window A, is 0.894
  against 0.893; 50% coverage is 0.458 against 0.457.
- **The cost grows with the horizon.** On P, window A, U less L is -0.0050
  at h0, then +0.0071, +0.0124 and +0.0149 at h1 to h3.
- **Window B** (reference dates from December 1) gives the same:
  +0.0092 [-0.0073, +0.0288], log -0.0017.
- **The early weeks** (reference dates before December 1) cost most:
  +0.0188 [+0.0088, +0.0329], with log -0.0005. Most of it is 2024-25's
  early weeks: 0.6175 against 0.5691.
- **This season** (all its scored weeks are early): U 0.6020 against L
  0.6032 in natural relWIS, log 0.5583 against 0.5563, 95% coverage 0.960
  against 0.964.

## The range ends (2026-12-08)

Reported, not ranked (PREREG.txt). Each arm less L, natural and log
relWIS (lower is better), on P with the week-cluster bootstrap's 95%
interval, on S as a point:

| arm | attack rate | s0 | P, natural | P, log | P, 95% coverage | S, natural |
|---|---|---|---|---|---|---|
| A10 | 0.10 | 0.85 | +0.0173 [-0.0090, +0.0462] | -0.0017 [-0.0095, +0.0061] | 0.891 | -0.0011 |
| U | 0.124 | 0.85 | +0.0098 [-0.0072, +0.0285] | -0.0015 [-0.0067, +0.0037] | 0.894 | -0.0012 |
| A26 | 0.26 | 0.85 | -0.0054 [-0.0219, +0.0091] | +0.0028 [-0.0019, +0.0074] | 0.891 | -0.0004 |
| S70 | 0.18 | 0.70 | -0.0034 [-0.0072, +0.0002] | -0.0051 [-0.0099, -0.0008] | 0.895 | -0.0035 |
| S95 | 0.18 | 0.95 | +0.0004 [-0.0034, +0.0042] | +0.0012 [-0.0015, +0.0040] | 0.891 | -0.0007 |

L, the live form, is 0.6711 natural, 0.7106 log and 0.893 at 95% on P,
and 0.6032 natural on S. P, window A; 17,466 state cells per arm on P,
728 on S.

- **Over their ranges, the attack rate moves the score and s0 hardly
  does.** From 0.10 to 0.26, the attack rate takes P's natural relWIS from
  +0.0173 to -0.0054 against L. From 0.70 to 0.95, s0 takes it from
  -0.0034 to +0.0004.
- **The attack rate's effect turns with the season.** Natural relWIS on P,
  window A:

  | season | A10 (0.10) | U (0.124) | L (0.18) | A26 (0.26) |
  |---|---|---|---|---|
  | 2023-24 | 0.7373 | 0.7166 | 0.6853 | 0.6565 |
  | 2024-25 | 0.6384 | 0.6447 | 0.6545 | 0.6682 |
  | 2025-26 | 0.7364 | 0.7156 | 0.6883 | 0.6669 |

  In 2023-24 and 2025-26 each higher attack rate scores better; in
  2024-25 each lower one does. So no attack rate wins in every season, and
  none of the three pooled intervals excludes zero.
- **And with the horizon.** A higher attack rate costs at h0 and helps
  from h1 on, most at h3: A26 is 0.7931 at h0 and 0.6192 at h3, against
  L's 0.7808 and 0.6311. A lower one is level or a little better at h0
  and worse from h1 on: A10 is 0.6550 at h3.
- **In the early weeks** (reference dates before December 1), 0.18 does
  best of the four attack rates: A10 +0.0221 [+0.0099, +0.0374], U
  +0.0188 [+0.0088, +0.0329], A26 +0.0090 [-0.0038, +0.0274].
- **s0.** S70 is a little better than L: natural -0.0034 [-0.0072,
  +0.0002], log -0.0051 [-0.0099, -0.0008] (the only window-A
  interval wholly below zero), and -0.0035 on S, the lowest there. S95 is
  level with L overall, and worse in the early weeks: +0.0043 [+0.0020,
  +0.0060]. No change to s0 follows from this screen (PREREG.txt).
- **Coverage hardly moves**: 95% coverage on P is 0.891 to 0.895 across
  the arms, against L's 0.893.
- **This season** (728 cells, all from as-of weeks before December 1):
  every arm is within 0.0035 of L.
- **Window B** (reference dates from December 1) gives the same picture
  ([report.txt](report.txt)).

## Predictions

P1, P2 and P3 fail; P4 holds.
- **P1**, U passes the rule: fails (test (a)).
- **P2**, A10, U and A26 each within 0.010 of L (P, window A, natural):
  fails. U (+0.0098) and A26 (-0.0054) are within it; A10 (+0.0173) is
  not.
- **P3**, s0 matters more than the attack rate: fails, the other way
  round. The larger s0 move, |S70 - L| = 0.0034, is about a fifth of the
  larger attack-rate move, |A10 - L| = 0.0173.
- **P4**, the attack rate acts mostly early: holds. On P, |U - L| is
  0.0188 in the early weeks and 0.0092 in window B.

## Checks

- **P's L is the weight screen's live arm.** On all 401,856 rows, its
  capped quantiles equal the weight screen's w0.25-k0.7 column. Its 17,466
  scored cells equal that arm's cells in every score column (`pack.py`).
- **The pre-registration** still hashes to 50613192...fe9e81. `score.py`
  checks it before it scores or reports.
- **The replays** ran on code 14da8f22, or on f9adb199, which adds only
  this folder's notes (app and flubnf clean), and the public engine. All
  steps exited 0. Their error logs hold only the reporting-gap notices the
  weight screen's replays also had. Two stops of the PC and five pauses
  changed the wall clock and no number ([RUNLOG.md](RUNLOG.md)).
- **Adding the range ends changed nothing that was read on 12-01.** L's
  and U's quantiles and scored cells, on P and on S, equal those of the
  first records, and the report's U lines and the rule are the same.

## For the rounds

Under the rule nothing changes: the rounds run at attack rate 0.18, s0
0.85. The screen is done. The Submission lane can score `data/` again with
its own scorer. Ely decides.
