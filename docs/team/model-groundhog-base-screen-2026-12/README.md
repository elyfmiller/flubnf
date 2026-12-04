# The Groundhog's donor weighting from a high base (2026-12)

**Result: no weighting passes the rule, so the shipped Groundhog (G) stays.**
Scored 2026-12-03 03:16 UTC under the frozen [PREREG.txt](PREREG.txt)
(sha256 9d7a076f..., frozen 03:06 UTC in c0490d24, before any arm but G
ran). Ely decides any change, and whether the Groundhog keeps all four
horizons in round 2026-12-12.

Asked by the Submission lane on 2026-12-02 (submission.md, "THE
GROUNDHOG'S GROWTH FROM A HIGH BASE"): round 2026-12-05 went in with the
Groundhog's h0 and h1 only, because its h2-h3 medians grew a typical state
3.9x by h3 (the US 3.98x, 1.29x the record).

## What ran

Ten arms, each the shipped Groundhog with one change, replayed over every
vintage of 2023-24, 2024-25 and 2025-26 (R, hub 3a83d410, 52 states and the
US) and for round 2026-12-05 (N, as-of 2026-11-28, hub cdcepi main
9224a267, not scored):

| arm | change |
|---|---|
| G | none (own share 0.5, size kernel sd 1, window 2, FluSurv-NET 0.5) |
| K05, K2 | size kernel sd 0.5, 2 |
| O1 | own share 1 |
| B4 | donor window 4 epiweeks |
| A25 | FluSurv-NET weight 0.25 |
| L05, L1 | the new stage weight, sd 0.5, 1 (`groundhog.stage_sd`) |
| T10, T20 | the new trend weight, sd 0.10, 0.20 (`groundhog.trend_sd`) |

The stage weight favours donor weeks at a similar share of their season's
total: a donor's ln(count / its location-season's total) against the
state's ln(newest count / its expected season total), the expected total
read as the Oracle's stage rule reads it. The trend weight favours donor
weeks that grew like the state's last three weeks. Both act in the
admissions and the FluSurv-NET pools (PREREG.txt, ARMS).

Before the freeze, G replayed on the new code equalled the stored record
(code f05e70f7) in all 432,124 quantiles, relWIS 0.6802, 0.6272 and
0.6448, pooled 0.6423 on 17,116 cells; it did again on the frozen commit.

## The rule

Leave one season out: each held-out season gets the arm with the lowest
ND (as-of November and December) h2-h3 natural relWIS on the other two
seasons; the three held-out seasons form the composite.

- Picked per fold: O1 for 2023-24, L1 for 2024-25, T20 for 2025-26. Picked
  on all three seasons: L1.
- Composite less G:

  | test | composite less G | holds |
  |---|---|---|
  | (a) ND h2-h3 natural, 95% upper end below 0 | +0.0219 [-0.0105, +0.0685] | no |
  | (b) ALL natural, upper end at most +0.005 | +0.0141 [-0.0128, +0.0438] | no |
  | (c) ALL log, point at most +0.005 | +0.0107 [+0.0007, +0.0223] | no |
  | (d) L1's ALL 95% coverage at least 0.90 | 0.921 | yes |

- Why it fails: no arm wins every season, so the arm picked on two seasons
  loses on the third. Each fold's pick is worse than G on its held-out
  season's ND h2-h3: O1 0.6049 against 0.6039 in 2023-24, L1 0.6386
  against 0.6169 in 2024-25, T20 0.6257 against 0.5932 in 2025-26.

## Every arm (the 52 states)

relWIS is natural scale unless marked; differences are the arm less G on
the cells both scored, with the week-cluster bootstrap's 95% interval.

| arm | ALL | ALL log | 95% cov | ND h2-h3 | ND h2-h3 less G | ALL less G | ALL log less G |
|---|---|---|---|---|---|---|---|
| G | 0.6423 | 0.6255 | 0.936 | 0.6049 | | | |
| K05 | 0.6431 | 0.6235 | 0.933 | 0.5952 | -0.0097 [-0.0148, -0.0048] | +0.0008 [-0.0030, +0.0058] | -0.0020 [-0.0053, +0.0017] |
| K2 | 0.6494 | 0.6370 | 0.937 | 0.6158 | +0.0108 [+0.0068, +0.0167] | +0.0071 [+0.0043, +0.0100] | +0.0115 [+0.0079, +0.0146] |
| O1 | 0.6406 | 0.6375 | 0.896 | 0.5928 | -0.0121 [-0.0174, -0.0042] | -0.0017 [-0.0070, +0.0044] | +0.0120 [+0.0068, +0.0181] |
| B4 | 0.6817 | 0.6473 | 0.939 | 0.6587 | +0.0538 [+0.0325, +0.0788] | +0.0395 [+0.0168, +0.0637] | +0.0158 [+0.0054, +0.0256] |
| A25 | 0.6748 | 0.6654 | 0.905 | 0.6519 | +0.0470 [+0.0202, +0.0697] | +0.0325 [+0.0104, +0.0523] | +0.0398 [+0.0293, +0.0518] |
| L05 | 0.6376 | 0.6107 | 0.896 | 0.6015 | -0.0034 [-0.0814, +0.0556] | -0.0047 [-0.0619, +0.0457] | -0.0148 [-0.0294, +0.0011] |
| L1 | 0.6233 | 0.6079 | 0.921 | 0.5845 | -0.0204 [-0.0738, +0.0164] | -0.0190 [-0.0520, +0.0089] | -0.0176 [-0.0255, -0.0092] |
| T10 | 0.6502 | 0.6378 | 0.914 | 0.6123 | +0.0074 [-0.0272, +0.0670] | +0.0079 [-0.0181, +0.0404] | +0.0123 [+0.0017, +0.0246] |
| T20 | 0.6386 | 0.6244 | 0.923 | 0.6027 | -0.0023 [-0.0294, +0.0420] | -0.0038 [-0.0241, +0.0218] | -0.0011 [-0.0094, +0.0085] |

Beside the rule:
- The stage weight is the largest effect and the least steady. L1 by
  season (ALL): 0.6619, 0.6364, 0.5836 against G's 0.6802, 0.6272, 0.6448.
  Most of its gain is 2025-26; it costs in 2024-25. It helps h2-h3 and
  costs h0-h1 (ND h0-h1 0.6611 against 0.6385). L05 does the same more
  strongly, and its 95% coverage falls to 0.896 (ND h0-h1: 0.832).
- The narrower size kernel (K05) is the steadiest: better on ND h2-h3 in
  every season (0.5978, 0.6008, 0.5882 against 0.6039, 0.6169, 0.5932),
  about even on ALL (+0.0008). It was never picked: each fold had a better
  arm on its two seasons.
- O1 helps ND h2-h3 but costs on the log scale; its 95% coverage is
  0.896 and twice as many truths fall below its 2.5% quantile (0.056
  against G's 0.029).
- The trend weight does not do what P1 expected: T10 is worse than G on
  ND h2-h3, T20 about even.
- A wider window (B4) and less FluSurv-NET weight (A25) are clearly worse.
- The US (natural, ALL): every arm but B4 and A25 is better than G
  (0.6008); K05 0.5816, O1 0.5662, L05 0.5839, L1 0.5848.

report.txt has every window, horizon and season, the US and the lower
tail.

## N: round 2026-12-05 (as-of 2026-11-28), not scored

| arm | US h3 median | over the last count | over the US record | states' weekly growth to h3, median [10%, 90%] | states above their record at h3 |
|---|---|---|---|---|---|
| G | 71,478 | 3.98x | 1.29x | 1.406 [1.329, 1.459] | 21 |
| K05 | 61,289 | 3.41x | 1.10x | 1.388 [1.282, 1.450] | 15 |
| K2 | 66,081 | 3.68x | 1.19x | 1.430 [1.392, 1.476] | 26 |
| O1 | 66,634 | 3.71x | 1.20x | 1.398 [1.291, 1.485] | 21 |
| B4 | 44,049 | 2.45x | 0.79x | 1.345 [1.287, 1.391] | 12 |
| A25 | 65,664 | 3.66x | 1.18x | 1.372 [1.240, 1.456] | 15 |
| L05 | 38,287 | 2.13x | 0.69x | 1.232 [0.999, 1.401] | 0 |
| L1 | 50,032 | 2.79x | 0.90x | 1.305 [1.113, 1.413] | 1 |
| T10 | 78,788 | 4.39x | 1.42x | 1.421 [1.350, 1.518] | 26 |
| T20 | 75,141 | 4.18x | 1.35x | 1.428 [1.350, 1.501] | 26 |

The stage arms bring the states' implied growth to 1.23 and 1.31 a week,
inside the 1.2 to 1.35x a week observed at 11-28, and the US h3 below its
record; B4 is at 1.35; the others stay at 1.37 to 1.43, and the trend arms
raise the US. For scale, Submission's full-field readout of the round puts
the field's median US h3 at 29,863 (submission.md, 2026-12-03). The stage
weight is the arm with the unsteady record above. Whether any of this is
right for this season shows only when the weeks of 12-05 to 12-26 are in.

## Predictions

- P1 (the trend arms beat G on ND h2-h3 by 0.005): fails.
- P2 (K05, K2, O1, B4 within 0.010 of G on ND h2-h3): fails (K2 +0.0108,
  O1 -0.0121, B4 +0.0538).
- P3 (no arm moves ALL by more than 0.010): fails (B4, A25, L1).
- P4 (on N, the stage arms below 3.0x, the trend arms above): holds.
- P5 (no arm passes): holds.

## Records

- [PREREG.txt](PREREG.txt), its sha256, and the frozen scripts:
  [run_arm.py](run_arm.py), [run_arms.ps1](run_arms.ps1),
  [identity.py](identity.py), [score.py](score.py).
- [report.txt](report.txt): score.py's output. [RUNLOG.md](RUNLOG.md):
  what ran, when.
- data/ ([pack.py](pack.py)): quantiles-R.csv.gz and quantiles-N.csv.gz
  (one column per arm, nine significant digits), cells-R.csv.gz (every
  arm's scored cells, exact), meta.json (each run's record), scores.json
  (score.py's figures).
- The code: `groundhog.stage_sd` and `groundhog.trend_sd`, off by default
  (c0490d24). Any run reproduces in about 1.5 minutes per arm.
