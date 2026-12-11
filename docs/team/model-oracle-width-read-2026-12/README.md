# The Oracle's width near the peak, by stored arm (2026-12-11)

This lane's answer to item 1 of Submission's request of 2026-12-08, "THE
ORACLE'S WIDTH NEAR THE PEAK" (submission.md, For other lanes). It is a post
hoc reading of arms that were already replayed. Nothing new was replayed or
picked, and nothing ships from it.

## What was done

- **The scorer.** Submission's own scorer for the turn comparison
  (docs/team/submission-turn-vs-ensemble-2026-12/turn_score.py and
  ../submission-tools/, on their branch at 54d2ddfe) runs unchanged on the
  same cells:
  - 17,466 cells per source;
  - states, DC and Puerto Rico;
  - 84 reference weeks in 2023-24 to 2025-26;
  - each state's own peak, with the same sides: RUNUP d <= -3, BEFORE -2..-1,
    AT 0, AFTER +1..+4.

  Only its arms change.
- **The check.** With Submission's arms, it reproduces their report.txt line
  for line. run.sh checks this before anything else runs.
- **Beside it, decomp.py's split.** relWIS against FluSight-baseline =
  dispersion + overprediction + underprediction. Each part is a sum over the
  baseline's WIS sum, so the three parts add up to relWIS. Two more columns:
  - **w95**: the 95% interval's width over the truth;
  - **level**: the sum of medians over the sum of truth.

  The intervals compare each arm with O (w0.25-k0.7), using agg.boot_diff's
  week-cluster bootstrap (as-of weeks resampled within each season, seed
  20261211).
- **The arms.**
  - The narrowing knob at w 0.25: k 0.6, 0.8 and 1 beside 0.7, from the weight
    screen's data/quantiles.csv.gz.
  - The stage weight: S05, S1 (two-sided), B05 and B1 (one-sided), from the
    level screen's data/oracle-quantiles.csv.gz, joined to O on the same
    401,856 rows (join_stage.py).

## Files

| File | What it is |
|---|---|
| [width_read.py](width_read.py) | the read (Submission's scorer, then the split and the intervals) |
| [join_stage.py](join_stage.py) | O beside the level screen's stage arms |
| [run.sh](run.sh) | the whole run, the check first: `bash run.sh <hub checkout at 09c96ec8> <work dir> [python]` |
| [data/width-k.txt](data/width-k.txt) | the narrowing knob: every side, horizon and season |
| [data/width-stage.txt](data/width-stage.txt) | the stage weight: the same |

## Result

Pooled seasons, h3. Each source's relWIS = dispersion + over + under; then
w95; then level.

| side | ENS | O (k 0.7) | k 0.6 | S1 | S05 |
|---|---|---|---|---|---|
| RUNUP | 0.852 = .082+.005+.765; 0.84; 0.40 | 0.672 = .170+.013+.489; 2.08; 0.52 | 0.681; 1.80 | 0.667; 1.90; 0.51 | 0.675; 1.78; 0.52 |
| BEFORE | 0.859 = .190+.031+.637; 1.21; 0.63 | 0.918 = .355+.064+.500; 2.74; 0.72 | 0.925; 2.25 | 0.888 = .297+.030+.561; 2.30; 0.63 | 0.923; 2.00; 0.59 |
| AT | 0.779 = .325+.430+.025; 2.41; 1.44 | 1.119 = .592+.471+.055; 5.61; 1.52 | 1.091 = .498+.529+.063; 4.47 | 0.799 = .468+.260+.071; 4.40; 1.26 | 0.661 = .388+.172+.101; 3.63; 1.09 |
| AFTER | 0.437 = .169+.215+.053; 2.71; 1.39 | 0.493 = .230+.181+.082; 4.50; 1.35 | 0.486; 3.60 | 0.401 = .196+.116+.089; 3.80; 1.19 | 0.339; 3.27; 1.06 |

Each arm less O, all horizons h0-h3 pooled, natural relWIS [95%]:

| side | k 0.6 | k 0.8 | k 1 | S1 | S05 | B05 | B1 |
|---|---|---|---|---|---|---|---|
| RUNUP | +0.008 [-0.000, +0.017] | -0.000 | +0.009 | -0.004 [-0.016, +0.009] | +0.001 | +0.065 [+0.046, +0.082] | +0.027 [+0.016, +0.035] |
| BEFORE | +0.022 [+0.009, +0.037] | -0.011 [-0.024, -0.000] | -0.017 | +0.019 [+0.004, +0.032] | +0.050 [+0.028, +0.075] | +0.099 | +0.038 |
| AT | -0.009 [-0.021, +0.000] | +0.024 | +0.099 | -0.158 [-0.272, -0.024] | -0.209 [-0.399, +0.004] | -0.231 | -0.168 |
| AFTER | -0.007 [-0.015, +0.002] | +0.015 | +0.062 | -0.073 [-0.112, -0.034] | -0.126 [-0.188, -0.060] | -0.128 | -0.074 |

At h3 the AT side's S1 less O is -0.320 [-0.483, -0.110]. For k 0.6 it is
-0.028 [-0.047, -0.012]. The data files have every horizon.

### The narrowing knob: no

- **It narrows both sides of the interval.** k 0.6 takes O's 95% interval at
  the peak (h3) from 5.61x the truth to 4.47x; the ensemble's is 2.41x.
  - Dispersion falls: 0.592 to 0.498.
  - Overprediction rises: 0.471 to 0.529. The lower quantiles move up toward
    a median that is already high.
- **It gains little at the peak.** At h3 the gain is -0.028 [-0.047, -0.012],
  about a twelfth of O's gap to the ensemble there (+0.339).
- **It costs before the peak.** The two weeks before the peak lose +0.022
  over all horizons, and the run-up +0.008.
- **The wider k values** (0.8, 1) do the reverse: a little better before the
  peak, worse at and after it.
- **No screen of k at the peak is proposed.** A narrower k is not the lever
  the request describes: a narrower *upper* range with no loss before the
  peak.

### The stage weight: mostly the level, some width

- **At and after the peak S1 is better than O in every season.**
  - At h3, AT: 2.177 to 1.415, 0.523 to 0.494, and 1.508 to 0.972, for
    2023-24, 2024-25 and 2025-26.
  - At h3, AFTER: 0.791 to 0.595, 0.282 to 0.250, and 0.722 to 0.575.
- **Against the ensemble:**
  - At the peak (h3), S1 is close: 0.799 against 0.779 pooled. By season it
    is worse in 2023-24 and 2024-25 (1.415 against 1.366; 0.494 against
    0.328) and better in 2025-26 (0.972 against 1.148).
  - After the peak (h3), S1 is better in all three seasons: 0.595 against
    0.621, 0.250 against 0.266, and 0.575 against 0.650.
- **Most of the gain is the level, not the width.**
  - At the peak (h3), S1 cuts overprediction from 0.471 to 0.260 and
    dispersion from 0.592 to 0.468.
  - Its median sum falls from 1.52x the truth to 1.26x, below the ensemble's
    1.44x.
  - Its 95% interval is still 4.40x the truth against the ensemble's 2.41x.
    The width that is left is about 1.8 times the ensemble's.
- **The cost sits in the two weeks before the peak, not the run-up.**
  - Over all horizons, S1 costs +0.019 [+0.004, +0.032] in BEFORE, against
    -0.004 [-0.016, +0.009] in the run-up. That cost is underprediction: the
    level falls from 0.60 to 0.56.
  - By season: -0.011 in 2023-24, +0.039 in 2024-25 and +0.016 in 2025-26.
    2024-25 is also the season where the level screen found S05 and S1 worse
    than O over the whole season.
  - The level screen's "run-up" phase (+0.002 for S1) covers these two weeks
    together with the earlier ones. Submission's sides separate them.
- **S05 goes further both ways.** It gains more at and after the peak and
  costs more before it: +0.050 in BEFORE.
- **The one-sided arms** (B05, B1) gain at the peak too, but cost in the
  run-up as well. This is the level screen's finding again.

## Caveats

- This is post hoc. The sides use each state's peak located with hindsight.
  The AT side has 4 to 9 reference weeks per season. 2024-25 lacks the
  2025-01-25 round.
- The stage weight was designed on these three seasons. The level screen's
  caveat applies: this reading is not a test of it.
- These are the replays' stored quantiles, not the submitted files.
- The Groundhog's arms are not in this read.

## Item 2 of the request

The stage weight is the lever this read points to.
- It is already on main's way as `oracle.stage_sd` (#55), and Ely is
  considering it for round 2026-12-19. Its frozen screen is the level screen,
  where S05 missed (a) by 0.0004.
- This read adds the two weeks before the peak as the place where it costs.
- A narrower upper range on its own, with no change to the median, is not
  among the stored arms. A rule for that would need new replays and a
  pre-registration, and Ely decides any change.
