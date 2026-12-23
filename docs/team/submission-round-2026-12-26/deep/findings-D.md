# D: the field (truth 12-23; states only; scripts beside this file)
## 1 Standings (pairwise relative WIS, baseline = 1; `q1b.py`, `sens.py`)
| | (a) to 12-12, truth 12-16 | (b) to 12-12, truth 12-23 | (c) to 12-19 |
|---|---|---|---|
| Season, Oracle | 0.727, 46 of 59 | 0.699, 43 of 59 | 0.820, 43 of 57 |
| Season, Groundhog | 0.785, 48 | 0.751, 47 | 0.877, 45 |
| Rounds 11-14 on, Oracle | 0.782, 47 of 65 | 0.730, 46 of 65 | 0.932, 54 of 67 |
| Rounds 11-14 on, Groundhog | 0.899, 55 | 0.833, 55 | 1.052, 60 |
| FluSight-ensemble, season | 0.510, 9 | 0.495, 8 | 0.545, 8 |
Pools differ (two teams fall under 75% in c). Same teams throughout: season Oracle 44, 41, 43 and Groundhog 46, 45, 45 of 57;
11-14 on Oracle 47, 46, 52 and Groundhog 55, 55, 59 of 65. The revision helped a little; the new week did the harm.
States lost most against the ensemble (11-14 on, to 12-19): Oracle FL 14%, TX 12%, PA 9%, CA 9%, NJ 6% of the excess;
Groundhog CA 21%, FL 13%, TX 11%, NY 7%, PA 7%. Without its top five states: Oracle 47, Groundhog 52 of 67.
The 12-19 loss is in old rounds (over-forecasts of 11-28, 12-05, 12-12): Oracle/ensemble 2.66, 2.02, 1.59, then 1.13 for last round's h0.
## 2 Round 12-19, h0 (`q2.py`, `sens.py`)
Oracle 0.925, 29 of 87: 48 states, low in 33, under 780, over 199, WIS 2,086 vs ensemble 1,842; CA is 431 of the under.
Groundhog 1.143, 61 of 87: 50 states, high in 35, over 750, under 101, WIS 2,707 vs 1,895.
Truth 8% higher (as the last two first reports were): Oracle 38, Groundhog 33 of 87.
Left out, added back (`addback.py`): no rank moves by more than 1. Oracle with IL -0.010 (helps, 28), PR +0.003, DC and WY +0.001.
Groundhog with WY +0.006 to +0.008 (hurts), PR -0.003 to 0.000. Against the ensemble alone IL was poor (77.5 vs 49.8).
h1-h3 vs leaders' median (typical state): Oracle 0.93, 0.97, 1.03; Groundhog 1.10, 1.01, 0.96. 80% ranges wider: Oracle 1.19, 1.34, 1.50; Groundhog 1.74, 1.80, 1.63.
## 3 Reference (`wf.py`, `luck.py`, `prop.py`)
WIS / FluSight-ensemble, rounds 11-14 to 12-19 (6 overlapping rounds) | round 12-12 | round 12-19 (h0):
old list 0.931 | 1.063 | 1.075; proposed list 0.940 | 0.948 | 1.020; top 10 picked each week from data then available 0.947 | 1.024 | 0.994; all teams 1.009 | 1.004 | 1.019.
Old list has hindsight before 12-19, proposed list has it throughout. The ensemble comes out the morning after the deadline, so it cannot be used.
Proposed: old list less NAU-vulPES and PSI-PROF_MOA, plus ACCIDDA-Chromantis and GT_Influencers-ensemble.
Best on targets 12-12 and 12-19: CEPH-Rtrend_fluH 0.75, Gatech 0.76, Epistorm 0.82, NU-EMBERS 0.82, DMAPRIME-HYB 0.84 (49 models).
Rank correlation of team scores: 12-05 with 12-19 0.13; lean of medians on 11-28/12-05 with score on 12-19 0.59 (48 models): low-leaning teams won.
## 4 Rebounds, limits, filing (`q3.py`, `q4.py`, `cap.py`, `asym.py`, `last.py`, `filing.py`)
Median/truth h0..h3. This season, old list: target 12-05 0.90 0.80 0.78 0.82; 12-12 1.19 1.14 0.99 0.97; 12-19 1.04 1.30 1.23 1.04.
Past ensemble, Nov-Feb states with 30+: rebound after dip 0.81 0.70 0.61 0.53 (134 cells per horizon, 39 rounds; below 1 in all 3 seasons);
one week past the state's peak 1.12 1.42 1.65 1.77. This season's rebound cells, old list: 1.00 1.03 1.06 0.99 (37 to 31 cells).
States in that class now (16): AR CA CO CT DE HI MI MT NV OK RI TX UT WI WY PR.
Ceiling on our median vs a weekly-picked top 10, rounds 11-14 on, placement of 67: Oracle none 54, 1.5x 49, 1.25x 38, 1.0x both ways 11;
Groundhog 60, 49, 34, 22. Gain is mostly targets 12-12 and 12-19, one event.
Past rounds 12-20 to 01-24 (16 rounds, 3,012 cells), 1.25x ceiling / none, 90% by round: Oracle 0.993-1.006, Groundhog 0.986-0.999, Groundhog stage 0.5 0.998-1.029.
Past rebound cells Nov-Feb: 1.25x ceiling cost 3-10% in every season for both models. Raising our low medians to the ensemble: mixed by season.
Filing: usual weeks UMass-axial_r2, Gatech by about 16:30 ET on data day; LU, NU-EMBERS, flusion 14:49 to 20:49; NAU/UGA about 20:00-21:00; Epistorm last.
2025-12-27 (data Wed, due Mon as now): nothing on hub main until Sun 12-28; 9 of 55 files authored by Wed night. Merge times, not upload times.
Median of UMass-axial_r2, LU, Gatech, NU-EMBERS, flusion vs old list: within 5% through round 12-05; 13-14% lower at h2-h3 in round 12-19.
In now: NU-EMBERS (states' sum at h3 0.47 of last week) and SahilLab-Trio (1.29) disagree; NU-EMBERS alone ran 0.75-0.93 of the list at h3.
