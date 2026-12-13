# Filter weight after the peak (2026-12-13)

A pre-registered back-test of Ely's observation (round 2026-12-12) that more
of the Liu-West filter's weight in the Oracle step looked better right after
the peak. It fails: on three past seasons, w 0.75 is worse than the live
w 0.25 after each state's own peak, and a real-time rule that picks those
weeks well does not rescue it. The Oracle stays at w 0.25.

| file | what |
|---|---|
| [PREREG.txt](PREREG.txt) | the plan, frozen (sha256 in PREREG.txt.sha256) after two revisions from its review |
| [prep_vintages.py](prep_vintages.py) | per-state weekly releases from the hub's target-data history |
| [run.py](run.py) | the tests and pass items; refuses to run if PREREG.txt changed |
| [report.txt](report.txt) | the frozen run's output |
| [review-plan.md](review-plan.md) | the independent plan review, re-review and final check (Opus) |
| [review-results.md](review-results.md) | the independent results check (Opus, own code) |

Data: the weight screen's scored state cells
(model-oracle-weight-screen-2026-11, 17,466 per arm, 2023-24 to 2025-26),
each state's peak from settled NHSN data, and the hub's weekly releases for
the Wednesday view. Differences are (sum WIS candidate - sum WIS live) / sum
FluSight-baseline WIS; intervals are a week-cluster bootstrap by season.

## Results

w 0.75 at narrowing 1 (the weight screen's narrowing for it) less live
(w 0.25, narrowing 0.7), by phase against each state's own peak:

| phase | all weeks | T December to February |
|---|---|---|
| run-up (5+ weeks before) | +0.067 [+0.016, +0.144] | +0.094 |
| 3-4 weeks before | +0.017 [-0.006, +0.050] | +0.021 |
| 1-2 weeks before | +0.389 [+0.152, +0.747] | +0.390 |
| peak to 3 weeks after | +0.119 [+0.059, +0.184] | +0.132 [+0.066, +0.208] |
| 4+ weeks after | +0.110 [+0.074, +0.154] | +0.248 |

- Worse in every phase pooled; 3-4 weeks before the peak is within noise
  (and slightly better in 2025-26, -0.016). After the peak and in the
  run-up, worse in all three seasons.
- w 1 (narrowing 1 or 0.7) and w 0.5 (narrowing 0.8) are worse too; all 16
  arms heavier than 0.25 are worse just after the peak in December to
  February (results check).
- The real-time rule (the turn watch's table, raw and revision readings at
  0.85 or more, and two falling first reports) picks the right weeks: in
  December to February 96% of the 416 state-weeks it fires in are at or
  past the peak (recall 37% of the weeks just after a peak). But on those
  weeks w 0.75 loses by +0.184 [+0.091, +0.278], log +0.47, 95% coverage
  0.871 against 0.902; worse in every season (+0.20, +0.07, +0.29).
- Pass items (fired cells, December to February): 1 fails, 2 fails, 3
  fails, 4 holds, 5 fails. Two falling first reports alone (R2) fails the
  same way.

Predictions: P1 (worse after the peak) holds, +0.115. P2 (smaller just
after the peak than later) fails on all weeks (+0.119 against +0.110) and
holds in December to February (+0.132 against +0.248). P3 (run-up worse by
more than 0.05) holds on the point, +0.067 (interval's lower end +0.016).
P4 (precision 80% or more) holds, 0.957. P5 (R1 fails) holds.

## Reading

The 2026-12-05 reading against the US peak said the same: heavier filter
weight loses before, at and after the peak. The turn watch locates the weeks
after a peak well, but the filter's projection is not better there.

## Limits, and what is left

- This season runs 3-5 weeks ahead of the donor seasons, more than these
  three, so the filter-donor gap after the peak may differ now. The test for
  this season is prospective: round 12-12's w 0.25, 0.75 and 1.00 files
  (all narrowing 0.7) scored by state phase as truth arrives, from
  2026-12-16.
- No stage-matched donor draw in these arms (S1 untested with heavier
  weight).
- Run fix after the freeze: one reporting line read `g.asof` (a pandas
  method); it reads `g["asof"]`. Nothing else in run.py changed.
