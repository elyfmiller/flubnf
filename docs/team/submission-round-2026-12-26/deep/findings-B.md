# Question B: has the US peaked?

Short answer: probably not. The 12-05 maximum (23,909) is very likely already passed by 12-19 once late hospitals report
(about 25,100; 50% 24,300 to 25,900; 90% 23,300 to 27,000). The most likely peak weeks are 12-26 and 01-02, about equal.
All growth figures are log changes (0.10 = about 10%). "Past seasons" = 2022-23 to 2025-26 unless stated.

## 1. Is the 12-19 rise real? Yes
- Hospital reporting: 72.5% of hospitals in the first 12-19 report, against 74.6 to 75.3% in the first reports for 11-28, 12-05, 12-12,
  which reached 81 to 84% a week later. Each 1% gain in share added 0.78% to the US count (0.80, 0.78, 0.78 in those three weeks).
  Same slope to 85.6%: 25,310. Sum of states done one by one: 25,100. To stay below 12-05 the share would have to stop near 80%.
- ED share, US: 3.70, 3.54, 3.46, 4.20. First reports are revised up 2 to 4% (8% once; n = 12 weeks), so 12-19 likely ends near 4.3.
  States are revised by a median 3 to 4%, a few by 10 to 25% (AK, ME, VT, AL, WV).
- ED rose in 44 of 49 states in 12-19. In 2022-23 it rose in 17 of 51 in the week of 12-17 and 7 of 51 in 12-24. That is the main difference
  from the one past early season.
- Positivity: 36 states already have 12-19: 16.8 to 18.3% pooled, 15.3 to 17.0% weighted by admissions. US itself ends 12-12 (15.0).
- How well ED change tracks revised admissions change, US, Nov to Mar: with ED up 0.15 or more, admissions rose in 28 of 28 weeks and rose again the
  following week in 28 of 28 (final ED values; weeks within a season are not independent, 5 seasons). States: up in 90 to 98% by season.
  Fall of 0.02 to 0.10: admissions still rose in 27% of 15 weeks; Thanksgiving is the usual reason.
- Size: ED alone misses the same-week US change by 0.09 to 0.18 (rmse, season left out). First-report change is better (0.03 to 0.09); both together
  about the same or slightly better. ED adds most for states (0.10 to 0.15 against 0.11 to 0.17).
- Timing: ED leads by part of a week. US correlations in past seasons are 0.71 to 0.89 same week and 0.74 to 0.91 with ED one week earlier (this season, 7 weeks: 0.42 and 0.75); US ED peaked one week
  before admissions in 3 of 4 seasons, same week in 1. Across states within a week, ED change explains 15 to 34% of next week's admissions change,
  admissions' own change 0 to 6% (5 of 5 seasons).
- Thanksgiving distorts ED: the week after it ran 0.21 to 0.47 below admissions change in 4 of 4 past seasons, 0.25 this year. So the ED fall
  of 12-05 was not evidence of a peak. The 12-12 fall was real in both series.

## 2. Past seasons
- National dip and fresh rise before Christmas: none in 4 seasons, none in 12 FluSurv-NET seasons. We are outside the record.
- Early peak: one season (2022-23: 26,793 on 12-03, then -0.11, -0.11, -0.10, -0.01, -0.33, -0.67). This season matches it through 12-12
  (-0.11) and breaks from it on 12-19. In 2022-23 none of 33 states already past their maximum regained it in the next four weeks.
- Dip then ED jump at any time, US: one case (week of 2025-01-18, ED +0.22, admissions +0.06, then +0.21, +0.23). States: 81 cases; admissions higher
  a week later in 91, 85, 100, 64% by season.
- Christmas effect, all seasons moved onto this year's calendar (Christmas on a Friday). Change in weekly growth:
    into 12-26: +0.03 (sd 0.04, NHSN n = 4); +0.05 (0.11, FluSurv n = 12)
    into 01-02: -0.21 (0.15); -0.25 (0.11)
    into 01-09: -0.39 (0.09); -0.34 (0.10)
  So growth normally holds through Christmas week, fades in New Year week, and turns clearly negative after it. 01-09 fell in 4 of 4 NHSN seasons.
- ED falls in New Year week before admissions do: ED change was 0.21 to 0.37 below admissions change that week in 4 of 4. A lower ED share for
  01-02 (seen 01-06) will not by itself mean admissions peaked.
- First reports in holiday weeks: final / first 1.03 (2023-24); 1.29 for 12-21-2024, released 12-26, then 1.12, 1.09, 1.07; 1.14, 1.12, 1.09, 1.11 in 2025-26.
  Not worse than ordinary weeks except once.
- Double peaks by state (smoothed, fall and re-rise of 15% or more, first peak around the holidays): 2 of 42, 13 of 39, 8 of 51, 6 of 49 states;
  second higher in 0, 5, 7, 2. The US season maximum came late (Feb) in 1 of 4 NHSN and 5 of 12 FluSurv seasons.

## 3. Probabilities and ranges (revised values)
| US season maximum | 12-05 or before | 12-19 | 12-26 | 01-02 | 01-09 or later |
|---|---|---|---|---|---|
| probability | 4% | 11% | 33% | 35% | 17% (about 5% January 9 to 16, 12% a later second wave) |

| week | median | 50% | 90% |
|---|---|---|---|
| 12-26 | 29,000 | 26,000 to 32,500 | 22,500 to 38,000 |
| 01-02 | 29,500 | 24,500 to 37,500 | 19,500 to 52,000 |
| 01-09 | 21,500 | 16,000 to 32,000 | 12,000 to 53,000 |
| 01-16 | 14,000 | 9,500 to 25,000 | 6,500 to 53,000 |
First reports would be roughly 10 to 12% lower.

Method: simulation (final.py) from 25,100 with three stories: past NHSN seasons with 2022-23 at half weight (0.45), FluSurv 12 seasons (0.30), and
"the 12-19 jump is a one-off" (0.25). Weights are my judgement. Raw output: 2, 10, 33, 38, 16% and medians 29,700, 30,300, 21,900, 14,200;
I shaded slightly toward no growth. With the one-off story at 0.5: 4, 18, 33, 34, 11% and medians 28,100, 27,500, 19,600, 12,700.
Skill check, season left out (NHSN): the same regression missed 2022-23 by +0.08, +0.30, +0.90, +1.83 (too high) and 2024-25 by
-0.08, -0.32, -0.49, -0.80 (too low). The first target week is fairly well known; the last two are not.

## 4. States
Counts for 12-19 are my estimates after late reporting (reporting-scaled change 0.7, ED change 0.3). Percent = against the earlier maximum.
- Still rising (24 by rule, 55% of admissions including TX, NY): CA 3,170 (+38%; ED 3.57 to 5.12; positivity 22 to 29%), OH 1,090 (+21%; ED 3.28 to 4.40),
  MI 770 (+20%; ED 3.13 to 3.92), AZ 660 (+41%; ED 3.54 to 4.97), TX 2,860 (+8%; ED 5.12 to 6.27, new high; 67% reporting). Also CO, MO, OK, NM, AR, MD,
  WI, NV, MN, NE, ID, IA, KS, WV, NH, ME, MT, SD.
- Near a peak or flat: NY 1,680 (+6%, passes the rule, but ED 3.30 only equals 11-28 and positivity is flat at 19%), PA 1,590 (+5%; ED 3.02 equals
  11-28), NC 830 (+4%; ED 5.37 against 5.18), VA 550 (-2%), NJ 590 (-8%; ED flat at 3.13, below 3.93), IN, MA, CT. FL 1,610 (-11%) sits here, but
  its ED series stops at 11-28, so low confidence.
- Past it: GA 430 (-19%; ED 2.47 against 3.60), TN 600 (-20%; ED 4.06 against 5.12), KY, LA, SC, AL, MS, WA.
- Cannot tell: IL (first count 638 against 997, 72% reporting, but ED 2.45 to 3.43 and positivity 19 to 28%: leans rising), UT, OR (45% reporting), PR, DE, RI, HI.
  Too small: ND, DC, VT, WY, AK.
Rough state median paths: state_paths.csv (scaled to the raw US simulation medians; 01-09 and 01-16 are weak).

## What would change my mind
- 12-19 staying below about 23,900 in the 12-30 release with reporting back at 83% or more: the peak was 12-05.
- ED for 12-26 below 4.0: the one-off story gains; cut 01-02 onward by about a quarter. ED at 5 or more: the upper half of the ranges.
- CA, AZ, OH, MI not growing in 12-26: the national rise has no other large source.
Limits: 4 NHSN seasons, 1 early one, 0 with this shape. FluSurv overlaps the same seasons and measures a different area.
