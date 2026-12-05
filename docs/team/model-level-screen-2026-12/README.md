# The level screen: stage-matched donors in the Oracle and the Groundhog (2026-12-05)

Model lane, Ely's Windows PC. Asked by the Submission lane on 2026-12-05
(submission.md, For other lanes, "THE TURN AT THE PEAK, ADDED TO BOTH
SCREENS OF 12-02", item 1). The pre-registration was frozen before any
score, reviewed independently first, and pushed in 16c7fcaf
([RUNLOG.md](RUNLOG.md)).

| File | What it is |
|---|---|
| [PREREG.txt](PREREG.txt) | the pre-registration, frozen 2026-12-05 03:21 UTC; `sha256sum -c PREREG.txt.sha256` checks it (92012cfb...24b1) |
| [oracle_arms.py](oracle_arms.py) | the Oracle arms on the weight screen's kept filter samples, with their checks |
| [groundhog_arm.py](groundhog_arm.py) | the Groundhog arms through the base screen's run_arm.py |
| [identity.py](identity.py) | the Groundhog identity check |
| [score.py](score.py) | the scores and both rules |
| [run.ps1](run.ps1) | runs those scripts in the replays' environment |
| [pack.py](pack.py) | writes `data/` from the run folder |
| [report.txt](report.txt) | the report as score.py printed it |
| [data/oracle-quantiles.csv.gz](data/oracle-quantiles.csv.gz) | S05, S1, B05 and B1's capped quantiles (O's are the weight screen's w0.25-k0.7, in its data/); 401,856 rows |
| [data/oracle-cells.csv.gz](data/oracle-cells.csv.gz) | the five Oracle arms' scored state cells, 17,466 per arm |
| [data/oracle-draws.csv.gz](data/oracle-draws.csv.gz) | the stage draw's record per arm, week, state and half |
| [data/groundhog-quantiles-R.csv.gz](data/groundhog-quantiles-R.csv.gz), [-N](data/groundhog-quantiles-N.csv.gz) | LB05 and LB1's quantiles (G's, L05's and L1's equal the base screen's data/ exactly) |
| [data/groundhog-cells-R.csv.gz](data/groundhog-cells-R.csv.gz) | LB05 and LB1's scored cells |
| [data/scores.json](data/scores.json), [data/identity.json](data/identity.json), [data/meta.json](data/meta.json) | the scores, the identity check's result, the runs' meta |
| [RUNLOG.md](RUNLOG.md) | what ran, in order |

The run folder (every arm's per-week files, the logs) stays at
`%USERPROFILE%\flubnf-model-research\level-screen-2026-12\run` on Ely's
PC.

## Result

**Under the frozen rules neither member changes.**
- **The Oracle** stays as shipped, with no stage weight. Its rule's pick,
  S05, fails test (a) by 0.0004.
- **The Groundhog** stays G, as on 12-03.

The checks all passed:
- In all 84 weeks, O rebuilt from the kept samples equals the stored
  member and the weight screen's quantiles exactly.
- G, L05 and L1 equal the base screen's runs in all 12 pairs.
- LB05 and LB1 ran one-sided and differ from L05 and L1.
- Every arm sits on the same cells: 17,466 for the Oracle, 17,116 for the
  Groundhog.

### The Oracle

| arm | A relWIS | B relWIS | B h2-h3 | A log | B cov95 |
|---|---|---|---|---|---|
| O (live) | 0.6711 | 0.6745 | 0.6424 | 0.7106 | 0.890 |
| S05 (both, sd 0.5) | 0.6363 | 0.6407 | 0.5938 | 0.6826 | 0.887 |
| S1 (both, sd 1) | 0.6453 | 0.6498 | 0.6071 | 0.6889 | 0.889 |
| B05 (below, sd 0.5) | 0.6671 | 0.6705 | 0.6307 | 0.7224 | 0.885 |
| B1 (below, sd 1) | 0.6593 | 0.6629 | 0.6236 | 0.7126 | 0.888 |

**The rule.** The leave-one-season-out folds pick S05, S05 and S1, and
the pooled pick is S05. The composite less O:

| test | result | needed | outcome |
|---|---|---|---|
| (a) window B, h2-h3, natural | -0.0343 [-0.0721, +0.0004] | upper end below 0 | **fails**, by 0.0004 |
| (b) window A, natural | -0.0245 [-0.0519, +0.0013] | upper end at or below +0.005 | holds |
| (c) window A, log | -0.0229 | point at or below +0.005 | holds |
| (d) window B, 95% coverage | 0.887 | at least 0.880 (O's 0.890 less 0.010) | holds |

So O stays.

**Beside the rule, the two-sided arms on their own, less O** (points,
[95%]):

| arm | window A | window B | B h2-h3 | A log |
|---|---|---|---|---|
| S05 | -0.0348 [-0.0734, -0.0019] | -0.0337 [-0.0758, +0.0011] | -0.0486 [-0.1008, -0.0056] | -0.0280 [-0.0382, -0.0167] |
| S1 | -0.0258 [-0.0490, -0.0063] | -0.0246 [-0.0502, -0.0042] | -0.0353 [-0.0671, -0.0097] | -0.0217 [-0.0284, -0.0147] |

The rule judges the composite of the folds' picks, not one arm. S1's
intervals all lying below 0 is a reading beside the rule, not a pass.

- **By season** (window A): S05 0.6062, 0.6668, 0.6073 against O's
  0.6853, 0.6545, 0.6883.
  - S05 is better in 2023-24 and 2025-26 and worse in 2024-25 (+0.012).
  - S1 is the same: 0.6249, 0.6572, 0.6385, worse in 2024-25 by +0.003.
- **By phase**, natural relWIS over every horizon, with the h3 median over
  truth beside it:

  | phase | cells | O | S05 | S1 | B05 | B1 |
  |---|---|---|---|---|---|---|
  | run-up | 4,992 | 0.657; 0.48 | 0.669; 0.52 | 0.660; 0.52 | 0.734; 0.39 | 0.690; 0.45 |
  | peak | 1,872 | 0.844; 1.36 | 0.706; 1.11 | 0.749; 1.20 | 0.699; 0.98 | 0.745; 1.14 |
  | decline | 10,602 | 0.570; 0.92 | 0.540; 0.89 | 0.552; 0.90 | 0.546; 0.84 | 0.554; 0.88 |

  - The two-sided weight cuts the overshoot at the turn: the peak's h3
    median goes from 1.36x the truth to 1.11x (S05) and 1.20x (S1).
    2025-26's goes from 2.11x to 1.47x (S05).
  - It barely moves the run-up: +0.011 (S05) and +0.002 (S1).
- **By horizon** (window B): the gain grows with the horizon.
  - h3: O 0.6325, S05 0.5753, S1 0.5903.
  - h0: O 0.7848, S05 0.7905, S1 0.7872, slightly worse.
- **The draw records.** At the peak the stage weight acted in 765 of 780
  state half-draws (S05) and in all 780 (S1). Fallbacks to the registered
  draw fell mostly in the decline (S05: 364 of 4,212). 47 run-up and 32
  decline half-draws drew as registered: no state stage, or too few
  readable donors.

### The Groundhog

| arm | ALL relWIS | ALL log | ALL cov95 | ND h2-h3 | ND h2-h3 less G [95%] |
|---|---|---|---|---|---|
| G (shipped) | 0.6423 | 0.6255 | 0.936 | 0.6049 | |
| L05 | 0.6376 | 0.6107 | 0.896 | 0.6015 | -0.0034 [-0.0849, +0.0530] |
| L1 | 0.6233 | 0.6079 | 0.921 | 0.5845 | -0.0204 [-0.0770, +0.0163] |
| LB05 | 0.6872 | 0.6635 | 0.886 | 0.7198 | +0.1149 [+0.0162, +0.1815] |
| LB1 | 0.6447 | 0.6360 | 0.914 | 0.6367 | +0.0318 [-0.0335, +0.0726] |

**The rule** (the base screen's). The folds pick L1, L1 and G; the pooled
pick is L1. The composite less G:
- (a) ND h2-h3: +0.0006 [-0.0183, +0.0180], fails;
- (b) ALL: +0.0013 [-0.0164, +0.0204], fails;
- (c) holds;
- (d) L1's coverage 0.921, holds.

So G stays.

**Round 2026-12-05** (as-of 11-28; not scored). US h3 median, with its
ratio to the last count:

| arm | US h3 median | over the last count |
|---|---|---|
| G | 71,478 | 3.98x |
| L05 | 38,287 | 2.13x |
| L1 | 50,032 | 2.79x |
| LB05 | 29,516 | 1.64x |
| LB1 | 48,692 | 2.71x |

### The one-sided weight fails in both members, in the run-up

In the run-up:
- B05 costs +0.077 against O and B1 +0.033.
- LB05 costs +0.171 against G and LB1 +0.073.
- The run-up's h3 median falls further below the truth: O's 0.48 to
  B05's 0.39, and G's 0.67 to LB05's 0.50.

At the peak the one-sided arms gain about as much as the two-sided ones:
- the Oracle: B05 0.699 against S05 0.706;
- the Groundhog: LB1 0.656 against L1 0.645.

**A reading, not tested:** in the run-up the state's stage is low. The
one-sided weight keeps every donor at or past that stage at full weight,
including donors near or after their own peak, whose growth is small. The
two-sided weight takes those donors out as well. The one-sided arms are
dropped. The caveat (PREREG.txt) was about a pass from the seasons that
suggested the idea; these arms failed.

### Predictions

| | prediction | result |
|---|---|---|
| P1 | S1 brings the peak's h3 median at least 0.10 below O's 1.36 | **holds**: 1.20, 0.16 below |
| P2 | B05 and B1 within 0.010 of O in the run-up | **fails**: +0.077 and +0.033 |
| P3 | S05 worse than O in the run-up by more than 0.010 | **holds**: +0.0114 |
| P4 | B1 better than O at the peak | **holds**: 0.745 against 0.844 |
| P5 | no Oracle arm passes | **holds**, by 0.0004 on (a) |
| P6 | LB05 and LB1 within 0.010 of G in the run-up | **fails**: +0.171 and +0.073 |
| P7 | LB1's peak relWIS at or below 0.690 | **holds**: 0.656 |
| P8 | on N, LB05 and LB1 at most 1.10x L05 and L1 | **holds**: 29,516 (L05's limit 42,116) and 48,692 (L1's limit 55,035) |
| P9 | no Groundhog arm passes | **holds** |

### What this leaves

Nothing here changes a shipped method; Ely decides any change.
- The knobs (oracle.stage_sd, oracle.stage_side, groundhog.stage_side)
  are on dev, off by default.
- A round can run with one of them only once the code is on the checkout
  the rounds run from: a dev-to-main pull request, when Ely asks.
- There is no Oracle readout for rounds 12-05 or 12-12 from this screen.
  The kept filter samples cover the three past seasons only.
