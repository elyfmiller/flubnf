# A. Revisions: what 12-19 will settle at, and what to do with it
Method, all out of sample unless marked: releases per data week (hub vintages) for 2024-25, 2025-26, 2026-27. "Settled" = about 4+ weeks after first report.
Model: national factor from the last 4 known weeks (chain ladder) + shrunken state history + shortfall of the first report against ED growth (steep below -0.5 log) + 0.3 x the state's drop in reporting share (that 0.3 rests on 3 weeks, partly in sample). Coefficients for this season come from 2024-26 only.

## 1. This season
- US lag-1 ratio by week, 10-03 to 12-12: 1.054 1.054 1.053 1.054 1.041 1.076 1.054 1.085 1.070 1.095 1.084. Later: lag 2 about +1.3%, lag 3 +0.7%, then about +1%. First to settled for weeks to 11-28 (n=9): mean 1.095, 1.067-1.125.
- 12-12 (+8.4%) was in line with the last four weeks (1.070-1.095), larger than October (about 1.05). 57% of states with 20+ rose over 5%, 29% over 10%, 16% over 20%. Illinois gave 392 of the net 1,659.
- Share reporting at first report is known for 4 weeks only: 74.6, 75.0, 75.3, 72.5 (12-19 lowest). It fills to 81-84% a week later. US count gain / share gain (logs) 0.80, 0.78, 0.77 (n=3). By state, drop from the state's usual share vs revision: rank corr 0.51, 0.62, 0.52 (n=49, 52, 51); level alone -0.57, -0.52, -0.38.
- Persistence by state is real but modest: ICC 0.12, 0.18, 0.22 by season; adjacent-week rank corr 0.23, 0.34, 0.35; season to season 0.30-0.50.

## 2. Test, lag-1 value, states with 20+ (sum of absolute error / sum; mean abs log error)
| season | weeks, n | none | flat national | state history | full (no share) |
|---|---|---|---|---|---|
| 2024-25 | 20, 914 | .068 .089 | .061 .081 | .058 .078 | .053 .069 |
| 2025-26 | 24, 989 | .082 .090 | .070 .085 | .063 .077 | .059 .074 |
| 2026-27 | 10, 439 | .070 .092 | .056 .081 | .050 .075 | .042 .060 |
Nationally the state model is no better than the flat factor (mean abs error .021 vs .022, 48 weeks; this season .013 vs .011).
12-19, US: 22,112 first; first update about 24,300 (23,600-25,100); settled about 25,000 (80% 24,200-26,000). Flat gives 24,700, state sum 25,500.
States: state_estimates_1219.csv (set = settled, lo/hi = 80%; raw2/d2 = change since 12-05 before/after correction).
Most misleading: IL 638 -> 1,200 (640-1,520), MA 160 -> 310 (165-390; 42% reporting vs 91% usual), OR 132 -> 193 (160-250; 45% vs 84%); next DC, NV, KY, MO, KS, MS (x1.2-1.3). In IL, all 4 earlier first reports this season that fell far below ED growth were revised x1.6-2.1.

## 3. 12-05 to 12-19, corrected (>8% either way)
See the csv column cls ("?" = the 80% range, widened for count noise, includes no change). US about 24,300 -> 22,000 -> 25,000: +3% over two weeks, +14% over the last one; ED share +19% and +21%.
18 of the 19 states rising on raw counts are firm. Raw "falling" but not after correction: IL, MA, PA, VA. MN counts fall while ED rose 71%: treat as unclear.

Rising (20): NE ME ND NM ID WV DC KS AZ VT MT NH IA CA HI MO MD WI OH MI. Probably rising (6): SD AR IL NV CO OK. Flat (9): NC TX NY UT CT PA DE MA VA.
Falling (10): NJ IN LA FL PR AL TN WY WA AK. Probably falling (7): SC MN RI KY MS GA OR.
Oregon's large correction rests on the share term (without it x1.26); the only two earlier drops that deep, UT and PR on 12-05, were revised x5.6 and x5.4.

## 4. Would shifting forecasts have helped? (WIS after / before; below 1 is better; states)
| | h0 half | h0 full | h1-3 half | h1-3 full |
|---|---|---|---|---|
| Oracle submitted, targets to 12-12 (10 rounds) | .983 [.909,1.084] | 1.002 [.854,1.199] | 1.029 [1.013,1.045] | 1.070 [1.035,1.105] |
| Groundhog submitted | .981 [.947,1.032] | .992 [.925,1.092] | 1.036 [1.019,1.050] | 1.084 [1.047,1.116] |
| FluSight-ensemble | .994 [.919,1.091] | 1.065 [.891,1.300] | .981 [.962,1.009] | .983 [.941,1.042] |
| Oracle stage .5, 2024-26 (37 weeks) | .946 [.923,.980] | .914 [.863,.986] | .981 [.968,1.000] | .969 [.942,1.009] |
| Groundhog shipped, 2024-26 | .980 [.949,1.020] | .987 [.916,1.077] | 1.010 [.990,1.033] | 1.029 [.990,1.078] |
| Groundhog stage .5, 2024-26 | .954 [.929,.991] | .932 [.876,1.022] | .983 [.970,1.003] | .974 [.945,1.016] |
Groundhog rerun this season on corrected data for all states (10 weeks, truth to 12-19 as projected): G0 1.076 h0, 1.085 h1-3; G05 1.033, 1.037; G1 1.056, 1.046: worse.
Even the true revision, known in advance, would have made our h1-h3 worse this season (1.05-1.10): those forecasts were already too high at the turn.
Turn risk: round 12-12, h0, full shift: Oracle 1.50, Groundhog 1.37, ensemble 1.60.
States whose expected revision exceeds the national one by over 0.2 log, full correction, past seasons (42 state-weeks): Oracle h0 .59 / .83 by season, h1-3 .69 / .67; Groundhog stage .5 h0 .54 / .78, h1-3 .64 / .58. This season submitted: n=2 each at h0 (.41, .36). Between 0.1 and 0.2: mixed (0.86-1.25), leave alone.
Holiday weeks: lag-1 US 12-21-24 1.174, 12-28-24 1.045, 12-20-25 1.081, 12-27-25 1.091; Thanksgiving week this year 1.070. More variable, not smaller. Full h0 shift helped in all 4 Christmas as-of weeks (.79-.90), both models; all four were rising seasons.

## Side findings
- Scores for target 12-19 use the unrevised count. With the projected truth, h0 of round 12-19 moves: Oracle relative WIS .93 -> .78 (rank 30 -> about 50 of 87), Groundhog 1.15 -> .63 (rank 61 -> about 26).
- Setting the week aside in Groundhog overshoots: h0 median MA 646, OR 329 (G05) because growth is applied twice.
- Runs with IL/MA/OR replaced: gh/three/{G05,G1,G0}; all states corrected: gh/cor; as reported: gh/raw.
