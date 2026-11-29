# The Oracle SIHRS weight screen in today's form (2026-11-29)

Model lane, Ely's Windows PC. Asked by the Submission lane on 2026-11-27
(submission.md, For other lanes, "THE ORACLE WEIGHT SCREEN ON THE WINDOWS
PC"). The pre-registration was frozen before any score and pushed in
73365300, while the replays were still running ([RUNLOG.md](RUNLOG.md)).

| File | What it is |
|---|---|
| [PREREG.txt](PREREG.txt) | the pre-registration, frozen 2026-11-27 17:58 UTC; `sha256sum -c PREREG.txt.sha256` checks it (0626c2ba...279a) |
| [replay.py](replay.py), [replay.ps1](replay.ps1) | the replays in the live form, keeping each week's filter samples, the step's arguments and the floor's inputs |
| [arms.py](arms.py) | one arm from the kept inputs; `check`: the live arm must rebuild the stored member exactly |
| [score.py](score.py) | `build` (every arm's capped quantiles), `score` (the state cells), `report` (the tables, the leave-one-season-out k, the bootstrap, the rule) |
| [prebuild.py](prebuild.py) | `score.py build`'s loop body for the weeks already stored, run while later weeks still replayed |
| [run.ps1](run.ps1) | runs those scripts in replay.ps1's environment |
| [pack.py](pack.py) | writes `data/` from the run folder |
| [report.txt](report.txt) | the report as `score.py report` printed it |
| [data/quantiles.csv.gz](data/quantiles.csv.gz) | every arm's capped quantiles: season, as-of, location (FIPS), horizon, level, then one column per arm (21), whole admissions; 401,856 rows, 8.8 MB |
| [data/cells.csv.gz](data/cells.csv.gz) | the scored state cells of every arm as `score.py score` wrote them: 17,466 per arm, 10.6 MB |
| [RUNLOG.md](RUNLOG.md) | what ran, in order |

The replays, the kept filter samples, the per-week arm files and the logs
stay outside the repository, at
`%USERPROFILE%\flubnf-model-research\oracle-weight-screen-2026-11\run` on
Ely's PC.

## Result

**No candidate passes. Under the rule the Oracle stays at weight 0.25,
narrowing 0.7.**

The data: three seasons and 84 as-of weeks, with 17,466 state cells per arm.
Window B (reference dates from December 1) covers 23, 25 and 25 weeks,
15,178 cells in all. In all 84 weeks, the live arm rebuilt from the kept
inputs equals the stored member exactly.

The comparator is the live arm (w 0.25, k 0.7): in window B, relWIS 0.6745,
log 0.7212, 95% coverage 0.890. Each candidate weight is shown at its
leave-one-season-out k; the differences are against the live arm:

| w | k by season | relWIS | diff [95%] | log diff | seasons better | cov95 |
|---|---|---|---|---|---|---|
| 1 | 1, 1, 1 | 0.9445 | +0.2700 [+0.1485, +0.4463] | +0.1999 | 0 of 3 | 0.871 |
| 0.75 | 1, 1, 1 | 0.7978 | +0.1234 [+0.0664, +0.2020] | +0.1182 | 0 of 3 | 0.899 |
| 0.5 | 0.8, 0.8, 0.8 | 0.7194 | +0.0449 [+0.0212, +0.0784] | +0.0539 | 0 of 3 | 0.884 |
| 0.375 | 0.8, 0.7, 0.7 | 0.6961 | +0.0217 [+0.0090, +0.0375] | +0.0277 | 0 of 3 | 0.877 |

Every candidate fails all four tests, (a) to (d). The nearest any came to
passing a test is w 0.75's 95% coverage: 0.899, still under 0.90.

- **Heavier weights do worse everywhere.** A weight above 0.25 is worse in
  every season and in both windows. Window A shows the same: w 0.5 at its
  own k is +0.0427 [+0.0196, +0.0737].
- **The loss grows with the horizon.** In window B at h3, w 1 (k 1) scores
  1.0718 against the live arm's 0.6325; at h0 it is 0.8636 against 0.7848.
- **Seasons:** 2024-25 is where the heavier weights lose least (window B:
  w 0.375 +0.008, w 0.5 +0.017). 2023-24 and 2025-26 lose most.
- **Narrowing.** The heavier the weight, the less narrowing its best arm
  takes: k 1 for w 1 and 0.75, k 0.8 for w 0.5. At w 0.25, k 0.7 has the
  best natural relWIS in both windows and is the leave-one-season-out
  pick in every season. The next is reported beside the rule, not part of
  it. In window B, k 0.8 at w 0.25:
  - costs +0.0041 natural relWIS;
  - has the lower log relWIS (0.7204 against 0.7212);
  - reaches 95% coverage 0.915, against the live arm's 0.890.
- **The live arm's own coverage** is under 0.90 in both windows: 95%
  coverage 0.890 in B and 0.893 in A.
- **F, the Liu-West filter alone**, through the same floor and cap. In
  window B: relWIS 0.7960 (+0.1215 on the live arm), log 0.8916, 95%
  coverage 0.881. Weight 1 through the step scores worse than F (0.9445
  at k 1, 0.9961 at k 0.7). So, as the pilot showed, weight 1 through the
  step is not the filter alone.

Predictions: P1 to P4 hold, P5 fails.
- **P1**, no candidate passes: holds.
- **P2**, w 1 worse than the live arm by more than 0.05 in window B: holds
  (+0.2700).
- **P3**, at k 0.7 in window B, 95% coverage falls as w rises: holds. For w
  0.25, 0.375, 0.5, 0.75 and 1 it is 0.890, 0.872, 0.851, 0.803 and 0.758.
- **P4**, w 0.5's leave-one-season-out k is at least 0.7 in every season:
  holds (0.8 in all three).
- **P5**, in window A, w 0.5 at its own k is within 0.030 of the live arm:
  fails (+0.0427).

## Against what was known

- **0.25 against 0.5.** On these weeks in the older form (the to_date seed,
  no narrowing), 0.25 beat 0.5 by 0.029. In today's form, with the cap,
  the gap at 0.5's own k is 0.043 in window A (0.6711 against 0.7139).
- **The filter alone, from December on.** Submission's figures came from
  the width screen's C0 week sums, with both arms unnarrowed: natural
  +0.126, log +0.191, 95% coverage 0.91 against 0.97. Here the live arm
  has narrowing 0.7 and both arms have the cap: natural +0.1215, log
  +0.170, 95% coverage 0.881 against 0.890.
- **Round 2026-11-28 at 0.5.** That round's h3 was lower than at 0.25 in
  all 53 locations. The falling coverage of the heavier weights here
  points the same way. Nothing of that round is scored here.

## For the rounds

Under the rule nothing changes: round 2026-12-05 runs at w 0.25, k 0.7.
The Submission lane scores `data/quantiles.csv.gz` again with its own scorer
before the joint recommendation. Ely decides.
