# Independent review of deep/synthesis.md (round 2026-12-26), 2026-12-23
Scripts here: rlib.py, r1_settle.py, r2_place.py, r3_prep.py, r3_an.py (o / g), r4_now.py, r5_field.py, r6_us.py, r7_guard.py; outputs r*.out.
Quantiles for past and replayed runs were taken from deep/C/X.pkl (checked against bt/ocells: WIS sums agree to 0.01%); all scoring is my own.

## Verdict on the plan
1. Oracle 0.5 as the base: AGREE. Stage 1 as "recommended": not needed (see fix 2).
2. Groundhog average of G05 and G05T20: AGREE as a hedge that keeps us near the field, not as a proven gain. Not G1.
3. No general shift; hold-outs: AGREE, with the list widened for Groundhog (fix 4).
4. Monday pick and 1.5x limit: PARTLY. Keep the limit and the look at rising states; drop the pick.
5. Leading-team list unchanged: no evidence against; not re-examined.

## Recomputed numbers
| item | synthesis | mine |
|---|---|---|
| 12-19 settled | about 25,000 (24.2-26.0k) | 24,700; chain ladder on the last 4 weeks 24,800 (24,200-25,200); by reporting share 24,500-25,200; past Dec-Jan factor (n=25) 23,700 |
| Placement, to 12-12, truth of 12-16 | Oracle 0.727 (46/59), Groundhog 0.785 (48) | same |
| Same forecasts, truth of 12-23 | 0.699 (43), 0.751 (47) | same |
| With target 12-19 | 0.820 (43/57), 0.877 (45) | same; with 12-19 scaled for its expected revision 0.770 (42), 0.823 (45) |
| Oracle by weeks to peak, 0.5 / 1 / 0 | at peak .446 .544 .682; 1 before .885 .935 1.093; 2 before .853 .815 .802; 3 before .755 .730 .706 | same (1 before, stage 0: 1.094) |
| Weighted by B's odds | .788 / .798 / .857 | .788 / .798 / .858; sums instead of ratios .774 / .780 / .826 |
| Weighted by what each state looked like at the time (no hindsight), this season's mix | not done | Dec-Feb .835 / .845 / .868; 0.5 minus 1 = -.011 [-.015, -.006], 37 weeks; Christmas weeks -.012 [-.018, -.007], 13 weeks; 0.5 ahead in 3 of 3 seasons |
| Groundhog by B's odds | avg .757, G05 .775, G1 .726, G1+G05T20 .727 | same |
| Groundhog avg minus G05, past, this season's mix | -.017 (pooled) | -.005 [-.010, -.001] Dec-Feb; +.002 [-.003, +.006] Christmas weeks |
| Groundhog avg / G05, this season | -.039, 11 of 11 rounds | .669 / .700 (-.031); targets to 12-12 .633 / .663; 12-19 scaled .644 / .672, better in 10 of 11 rounds |
| US expected score under B's paths, avg vs G05 | +7.5% | +7.5% (h0 alone +18%); paths x0.85: -0.7%; x0.75: -8% |
| Shift of submitted files x1.04 / x1.08, h0; h1-3 | A: .98 / 1.00; 1.03 / 1.07 | Oracle 1.00 / 1.03; 1.04 / 1.09. Groundhog 1.00 / 1.02; 1.04 / 1.09 |

## Findings
Oracle (B against C). The lane's table and weighting reproduce exactly. Its two weaknesses do not change the answer: with sums instead of
ratios 0.5 still leads by .006; grouping past state-weeks by what was visible at the time (at a new high, rebounding below the high, flat,
falling; as-released counts) and weighting by this season's mix gives 0.5 a lead of .011-.012, in every season. Other odds move the gap by
about .02 either way; only a peak mostly three or more weeks away favours 1 (.796 v .806). The loss when 0.5 is wrong (.02-.04) is smaller than
the gain when right (.05-.10). Thin point: in past Christmas weeks 565 of 676 state-weeks were at a new high; only 19 were rebounding and 22
flat. This season 18 of 52 states are at a new high. Every past Christmas comparison is mostly about a regime that covers a third of this round.

Groundhog. The past edge of the average is in states at a new high (.649 v .674). In flat, rebounding and falling states it is level with or
slightly behind G05 (+.004 to +.013). With this season's mix the past edge is nil. This season's edge is real (10 of 11 rounds) but is one season
with one turn in which lower forecasts won. On the US the average beats G05 only if 12-26 settles below 25,800 (B: 18%); with B's paths cut 15%
they tie. So the evidence does not separate them. The average is the one nearest the field: mean log distance of state medians to NU-EMBERS
.15 / .27 / .37 / .45 (h0-h3) against .19 / .37 / .51 / .62 for G05, and nearest at h0 to 7 of the 9 usable files in. G1 is further from NU-EMBERS
(.22 to .78), worse this season (.710) and has 28 states over the 1.5x limit (G05 13, average 7). Averaging is a few lines; check that both files have the same
rows and that quantiles stay ordered after rounding.

Revisions. No general shift stands for this season's files. Note A's own table shows a shift helped the stage-0.5 runs in past seasons
(h0 .946); the verdict rests on this season. IL: every candidate (696-770 at h0) and NU-EMBERS (777) sit near 0.6 of A's settled value;
staying in keeps us with the field. MA and OR are the opposite problem: the low first report makes the Groundhog read them as early in the
season, and it climbs (MA 260 to 523, OR 197 to 259 by h3 in G05) against NU-EMBERS 297 to 135 and 213 to 93. MN (321 v 131) and WY (46 v 10) do the same.

Peak outlook. Used correctly as weights; the conclusion does not depend on B's exact odds. B's level is in no file: its 12-26 median (29,700)
is the 0.73 quantile of the average, 0.65 of G05, 0.93 of NU-EMBERS. Our intervals are wide enough to carry it. Stated too firmly: "12-19
settles above 12-05" is about 3 in 4, not a fact (usual revision alone gives a tie; the rest is a reporting-share slope from 3 weeks).

Missed by all four. Stage 0.5, the trend average, no shift and a ceiling toward teams that anchor on first reports all lean low, and were
tested one at a time. California shows the sum: first report 2,658, settled about 3,080, ED up 43%; the average gives 2,516 for 12-26, G05
2,720, NU-EMBERS 2,416. California was 431 of the 780 under-forecast in Oracle's last h0. I tested a rule (use G05 where the average's h0
median is below the first report in a rising state): it failed in all 3 past seasons (.803 v .778), so I propose no rule, only that the
ceiling is never applied to CA, TX, AZ, OH, MI.

## Fixes
1. Say 12-19 settles at 24,500-25,000 and is above 12-05 with about 3 in 4, not as fact.
2. Oracle stage 1 is optional, not recommended: the Monday pick it serves showed no gain (C: always 0.5 better by .016 past, level now).
3. Present the Groundhog average as the stay-near-the-field choice with no measurable past gain under this season's mix; "11 of 11" becomes 10 of 11.
4. Groundhog hold-out or limit list: MA, OR, MN, WY (too high late), not IL (with the field).
5. Drop the Monday pick; keep the 1.5x limit, never on CA, TX, AZ, OH, MI.
6. Thursday's files must stand if Monday is missed.

## Plan for tomorrow
Thursday: Oracle 0.5, one run (15-36 min); stage 1 only if time allows. Groundhog: average of G05 and G05T20 (files exist, seconds), fallback
G05. Hold MA, OR, MN, WY out of the Groundhog unless within 1.5x of NU-EMBERS at h3; keep IL. Look at CA by eye in both files.
Monday, 20 minutes: with 5 or more leading teams in, apply the 1.5x limit except in the five rising states, restore held-out states that pass, read the CDC refresh for IL. No pick, no rerun.
