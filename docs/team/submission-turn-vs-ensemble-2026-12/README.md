# The Oracle's turn against FluSight-ensemble, 2023-24 to 2025-26

A Submission lane diagnostic (2026-12-08), done at Ely's request after Bill
Hlavacek's note on the CDC thread "FluSight Forecasts for 12/5/2026": "It looks like we
are predicting a later & larger peak than the ensemble model." Nothing ships
from it: no setting is picked, and no round changes.

## Files

| File | What it is |
|---|---|
| [PLAN.txt](PLAN.txt) | the plan, frozen before any ensemble score was computed (`sha256sum -c PLAN.txt.sha256`) |
| [turn_score.py](turn_score.py) | this lane's scorer for the plan (uses ../submission-tools/) |
| [report.txt](report.txt) | its full output: every side, horizon, season, variant |
| [decomp.py](decomp.py), [report-decomp.txt](report-decomp.txt) | post hoc: WIS split into dispersion, overprediction and underprediction |

Run: `python -I turn_score.py <data_dir> <out_dir>`, where `<data_dir>` holds
`oracle-quantiles.csv.gz` (the weight screen's data/quantiles.csv.gz),
`ensemble/` (the hub's FluSight-ensemble files at 09c96ec8) and
`hub_09c96ec8/` (`truth.csv` and `baseline/`).

## How it was checked

1. The plan was reviewed by an independent Fable 5.2 reviewer in two passes.
   The reviewer checked structure only and computed no score. The plan was
   revised from the review (the side split, the vintage rule, the 2025-01-25
   gap, double peaks, the bootstrap statistic, the verdict scale, the
   per-side cluster counts), then frozen in 8512d99.
2. This lane scored it (turn_score.py). A second Fable reviewer implemented
   the plan from PLAN.txt and the data alone, with its own WIS code. Every
   figure both reported is equal, to the last decimal shown: cell counts,
   relWIS, level, intervals, verdicts, head-to-head and timing shares, the
   per-state count, and the US-peak, s1 and s2 variants.
3. The post hoc WIS split was computed by both, independently, with the same
   result.
4. After the freeze, only one line of turn_score.py changed: the s1 count it
   prints, which listed seasons outside the three scored. The tables are
   unchanged (checked with diff).

## Result (pre-registered reading, each state's own peak)

The cells are 17,466 per source (L = the live Oracle replay, w 0.25 k 0.7;
ENS = FluSight-ensemble; W05 = w 0.5 k 0.8; F = the Liu-West filter alone).
relWIS is against FluSight-baseline. Level is the sum of medians over the sum
of truth. Side is by reference date against the state's peak week: BEFORE is
d -2..-1, AT is d 0, AFTER is d +1..+4.

| side | h | relWIS L | relWIS ENS | L - ENS pooled [95%] | level L | level ENS | score verdict | level verdict |
|---|---|---|---|---|---|---|---|---|
| BEFORE | 2 | 0.716 | 0.792 | -0.076 [-0.143, +0.006] | 0.55 | 0.52 | L BETTER | MIXED |
| BEFORE | 3 | 0.918 | 0.859 | +0.060 [-0.066, +0.253] | 0.72 | 0.63 | MIXED | MIXED |
| AT | 2 | 1.461 | 1.052 | +0.409 [+0.321, +0.539] | 1.22 | 1.20 | L WORSE | MIXED |
| AT | 3 | 1.119 | 0.779 | +0.339 [+0.201, +0.466] | 1.52 | 1.44 | L WORSE | MIXED |
| AFTER | 2 | 0.540 | 0.504 | +0.036 [-0.002, +0.082] | 1.27 | 1.34 | L WORSE | MIXED |
| AFTER | 3 | 0.493 | 0.437 | +0.056 [+0.016, +0.105] | 1.35 | 1.39 | L WORSE | MIXED |

- **Overall: PARTIAL.** The Oracle scores worse than the ensemble at and after
  the peak, at h2 and h3, in every season. It does not sit consistently
  higher: its level is above the ensemble's in 2023-24 and below it after
  the peak in 2024-25 and 2025-26.
- **Q2: SHARED.** The ensemble also overshoots after the peak. Its AFTER h3
  level is 1.22, 1.40 and 1.51 by season.
- **Head to head:** the share of cells where L's median is above ENS's, at
  h3, is 0.61 at d -2; 0.51-0.55 at d -1 to +1; and 0.27-0.37 at d +2 to +4.
- **Later:** the share of states whose own h3 median is still above its h0
  median is 0.45 (L) and 0.33 (ENS) at the peak week, 0.22 and 0.15 a week
  later, and 0.05 and 0.03 two weeks later. The Oracle turns a little later,
  a week at most.
- **Per state:** after the peak at h3, L scores worse than ENS in 41 of 52
  jurisdictions.
- **Variants:** the US-peak version, s1 (double peaks left out) and s2
  (Puerto Rico left out) give the same verdicts at AT and AFTER.
- **Before the peak:** in the run-up (d -3 and earlier), L is BETTER and
  HIGHER at h2 and h3 in every season (h3 0.672 against 0.852; level 0.52
  against 0.40). Both run low there, and the ensemble runs lower.
- **Whole season** (84 weeks, h0-h3): L 0.671, ENS 0.694.
- **W05 and F:** W05 is worse than L at AT and AFTER. F is slightly better
  than L after the peak (AFTER h3 0.429) but worse at the peak and before it.

## Post hoc: why the Oracle scores worse at the turn

Splitting WIS into its parts (report-decomp.txt; computed independently by
both) shows that the gap is mostly width. Summed over cells, L's 95%
intervals are 1.3 to 2.6 times as wide as the ensemble's, in every season,
on every side, at h2 and h3. Pooled at h3:

- **AT:** dispersion is 0.592 for L and 0.325 for ENS; overprediction 0.471
  and 0.430; underprediction 0.055 and 0.025. The 95% width over truth is
  5.6 and 2.4.
- **AFTER:** dispersion is 0.230 and 0.169; overprediction 0.181 and 0.215;
  underprediction 0.082 and 0.053. The 95% width over truth is 4.5 and 2.7.

After the peak, L overpredicts less than the ensemble does, so the extra
width explains more than all of the gap there. Before the peak the same
width helps, through less underprediction (BEFORE h2: 0.537 for L, 0.688 for
ENS).

The largest single gap is at d -1, h3: L 1.469 against ENS 0.998. That is a
forecast made a week before the peak, whose target falls two weeks after it.

## Joint reading (this lane and the independent reviewer)

- **On Bill's note.** In the past seasons, medians that overshoot after the
  peak are common to both models, not the Oracle's own trait. What is the
  Oracle's own is a wider upper range, and a turn that comes about a week
  later. Before the peak the wider range scored better than the ensemble
  in all three seasons. The cost comes in the rounds whose four weeks
  straddle the peak.
- **Not a weight question.** Evening out the blend (w 0.5) is worse than L at
  and after the peak. The filter alone helps only after the peak.
- **For round 2026-12-12.** No change (the Oracle as shipped, Decided
  2026-12-05). The round review reads the h2-h3 upper ranges in states
  whose counts have flattened.
- **For the Model lane.** The question for its turn work (the stage weight
  tracked beside the Oracle, and the level-in-season donor weighting) is
  whether it narrows the upper range near the peak without losing the
  run-up, where that range helps.

## Caveats

- Peaks are located with hindsight from settled truth. No real-time rule was
  tested.
- The Oracle runs are replays of a 2026 model; the ensemble's forecasts were
  made in real time. The windows were chosen knowing where L runs high.
- 2024-25 lacks the 2025-01-25 round, so its windows miss one offset in many
  states.
- The AT side has 4 to 9 reference weeks per season, so its per-season
  intervals are not informative.
- The ensemble is one comparator, not the field.
