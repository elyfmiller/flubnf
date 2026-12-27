# Independent review, round 2026-12-26 (written 2026-12-27, before reading lane_read_1227.md)
Scripts and outputs here: lib.py, r1_sound.py (r1.out), r2_shift.py (r2.out), r2c_now.py (r2c.out), r3_leave.py (r3.out), r4_limit.py (r4.out).
Field: watch/1227_1935/ft, 66 teams, 10 of 10 leading teams. Hub data unchanged since 12-23. Deadline per hub tasks.json: reference date + 2 days = Monday 12-28.

## 1. Are both files sound? Yes, both.
- Oracle (in/O05, byte-identical to the console upload dbe37174): 4,876 quantile rows, 53 locations x 4 horizons x 23 levels, whole numbers,
  no crossing, dates consistent, hub check GREEN, no red flag. US median 1.03-1.06x the sum of its states. Spread: 95% band over median
  1.19 / 1.82 / 2.57 / 3.32 by horizon, 1.1-1.4x the leaders' typical width; no state under 0.74x.
- Groundhog (in/GAVG): same shape; it is the average of G05 and G05T20 (largest difference 0.5, rounding). Spread 1.3-2.0x the leaders'.
  It is NOT the Groundhog file uploaded today (69af3e30 = in/T20_console, a variation): stage GAVG, not the upload.
- Large states: nothing outside 1.5x of the leaders in either model at h0-h2. CA, TX, NY, PA, FL all within 0.75-1.42x.
- US row: Oracle 0.90 / 0.97 / 1.04 / 1.01 of the leaders. Groundhog 0.96 / 0.94 / 0.95 / 0.83, and its US median at h3 (13,514) is 13% under
  the sum of its own states (15,475). Inside the limit; not scored in our tally; no action.
- Oracle h0 is low against what 12-19 will settle at: A's settled estimate is above the Oracle's 75% level in 20 of 52 states (Groundhog: 3).

## 2. The shift: send the Oracle AS IS. If the lead and Ely want less lean, half_h0 only. Not full_h0, not half_all.
My re-run reproduces A exactly (WIS after / before, states):
- This season, Oracle as submitted, h0, 10 rounds: half 0.983 [0.915, 1.073], better in 9 of 10; full 1.002 [0.863, 1.189]. h1-h3: half 1.029, worse in 8 of 9.
- Stage 0.5 replays this season (4 rounds only): h0 half 0.963, 0.906, 0.866, then 1.122 at the turn round 12-12.
- Past seasons, stage 0.5, h0: 2024-25 half 0.942 (16 of 17 weeks), full 0.901; 2025-26 half 0.953 (15 of 20), full 0.935 [0.834, 1.068].
- Christmas as-of weeks (12-21-24, 12-28-24, 12-20-25, 12-27-25): half 0.89-0.93, full 0.79-0.87. All four were rising weeks.
- Turn weeks (first weeks the US fell): as-of 01-04-25 half 1.08 / full 1.20; 01-03-26 1.23 / 1.51; 01-10-26 1.13 / 1.30; this season's 12-12 round
  1.23 / 1.50 (submitted), 1.12 / 1.33 (stage 0.5). Later in a decline the shift helps again (0.89-0.98).
- This file, if 12-19 settles as A says (US 25,465) and 12-26 = that x g: half_h0 is better for g above about 0.86 (0.73 at g=1), worse below
  (1.16 at g=0.8, 1.28 at 0.7). full_h0 breaks even at g=0.90 and costs 1.55 at g=0.8. If 12-19 settles only half as far, half breaks even near g=0.96.
- If the truth is drawn from the leaders' pooled forecast: half_h0 0.917 on h0, 0.983 on the whole file; full_h0 0.924 / 0.984; half_all 0.989.
  By single leader, half_h0 helps under 7 and hurts under 3.
What this adds up to: h0 is 16-21% of the file's WIS. Half_h0 is worth about 1-2% of the round's Oracle score in expectation and costs
2-4% if 12-26 turns down by 10% or more (B put about 15% on a peak at 12-19 or before). Full_h0 doubles the turn loss for no extra
expected gain. half_all is refuted by this season's h1-h3 result (1.03-1.07).
Why as is:
- The leaders are less of one camp than the median suggests. US medians at h0: 20.7k, 22.0k, 22.0k, 23.8k, 24.0k, 25.0k, 26.5k, 26.9k, 28.0k, 28.5k;
  20% of all teams are at or below the Oracle's US h0. By state the Oracle is lower: typically 1 of 10 leaders at or below it at h0
  (none in 18 of 51 states), 3-4 of 10 at h1-h3. Scored state by state against each leader's own forecast, half_h0 gains 9-16% of h0 under
  five of them and is neutral under the other five (0.96 to 1.05: NU-EMBERS, UGA, Epistorm, Gatech, LUcompUncertLab).
- This season, where the Oracle's median sat 0.67-0.8 of the leaders', it scored the same against them as elsewhere (1.37 vs 1.38, n=220),
  although the truth came in above us 87% of the time.
- A gain of 1-2% that sits inside its own interval does not pay for a hand edit of model rows the night before, the reversal of a
  12-23 decision on evidence that has not changed, and state factors of 1.88 (IL), 1.94 (MA), 1.46 (OR) that the "no made-up counts"
  rule was written against. The two files are also a hedge as they stand: the Groundhog is at the leaders' level (0.99 at h0).
- The right fix is in the model (a revision nowcast for the last week), for the Model lane, since the h0 lean has been there in 8 of 11 rounds.
If half_h0 is chosen anyway: MA then passes at h0 only, OR at all horizons (I would still leave both out), and the staged file needs its own round check.

## 3. Leave-outs (1.5x against the leaders' median, from h0 up without gaps; states and DC)
Oracle, as is: 189 of 204 targets by the rule.
| state | ratio h0-h3 | by the rule | my call |
| DC | 0.74 / 0.66 / 0.66 / 0.58 | h0 only | h0 only |
| ME | 0.81 / 0.68 / 0.65 / 0.58 | h0-h1 | h0-h1 |
| VT | 0.79 / 0.71 / 0.69 / 0.665 | h0-h2 | h0-h2 |
| MN | 0.668 / 0.69 / 0.67 / 0.63 | h0-h2 | h0-h2 by the rule; passes h0 by 0.001 with all ten leaders above us at h0-h1. Out whole is defensible. |
| MA | 0.50 / 0.65 / 0.73 / 0.78 | out | out; flag stands (first report at 42% reporting) |
| OR | 0.661 / 0.77 / 0.93 / 0.94 | out | out; flag stands |
| CA | 0.90 / 0.98 / 0.89 / 0.82 | all | CLEAR the flag: the leaders' median falls the same way (2,839 to 1,842), 4 of 10 leaders are at or below us at h0 |
| NE | 0.86 / 0.80 / 0.84 / 0.79 | all | CLEAR: inside the limit at every horizon, the leaders fall after h1 too |
The Oracle needs no hand calls for CA, TX, AZ, OH, MI: all five are inside the limit at every horizon.
Groundhog: 194 of 204 by the rule plus returns.
| CA | 0.89 / 0.87 / 0.75 / 0.63 | h0-h2, h3 by exemption | CLEAR the flag; keep h3 (see 4) |
| NE | 0.94 / 0.83 / 0.81 / 0.72 | all | CLEAR |
| MN | 1.04 / 1.18 / 1.21 / 1.15 | all | CLEAR and RETURN: the leaders also rise (240 to 254), 7 of 10 are below us at h3 but we are inside their range |
| OR | 0.88 / 1.04 / 1.30 / 1.31 | all | RETURN, no flag |
| MA | 0.79 / 1.26 / 1.70 / 2.07 | h0-h1 | RETURN h0-h1 only; h2-h3 (442, 492) stay out |
| WY | 1.22 / 1.77 / 1.91 / 1.61 | h0 only | h0 only, or leave out: 8 of 10 leaders below us at h0 |
| IN | 0.95 / 0.84 / 0.77 / 0.63 | h0-h2 | h0-h2 |
| UT | 0.87 / 0.77 / 0.59 / 0.50 | h0-h1 | h0-h1; no leader is below us at h1-h3 |
| OH | 0.89 / 0.76 / 0.76 / 0.63 | h0-h2, h3 by exemption | keep h3 (see 4) |
Evidence for the limit, this season (r4): on the high side (over 1.5x) we scored 3.4x (Oracle, n=77) and 4.0x (Groundhog, n=142) the
leaders' median WIS, against 1.35-1.38 inside. On the low side 1.56 (Oracle, n=195) and 1.47 (Groundhog, n=49): a small gain from cutting.
So the high-side cuts (MA h2-h3, WY) matter most.

## 4. Groundhog CA, OH, IN, UT at h3: keep CA and OH, cut IN h3 and UT h2-h3 by the rule.
- CA h3 1,157 is 0.38 of the settled 12-19 estimate. Four weeks after their own peak, states stood at a median 0.33-0.48 of it
  (203 state-seasons; CA 0.31-0.45). So the row says "CA peaked at 12-19". Three of ten leaders are at or near it (1,047, 1,192, 1,195);
  the leaders' median sits at the Groundhog's 74th percentile, inside its band.
- Low-side Groundhog cells at h2-h3 this season scored 1.39x the leaders, the same as its other cells (n=20, 6 rounds, all while rising,
  truth above our median 20 of 20). No score case for cutting, none for keeping: a wash. The exemption is Ely's hand call and stands.
- Say it plainly to Ely: CA h3 is the largest single exposure in the file and is a bet on a peak by 12-26.

## 5. Not flagged by anyone
- FIX: the Oracle is not staged. watch/1227_1935/O_plan.txt holds one line: "--add 06:3: the picked file has no rows for 06". O_ALLOW is
  empty, so CA is dropped by its flag and the hand call stops the script. Set O_ALLOW=06,31 and O_ADD= (not needed).
- FIX: settings still hold G_OUT=25,27,41,56. For the returns: G_OUT= (or 56), G_ALLOW=06,31,27. The rule then gives MA h0-h1 and WY h0.
- CDC's refreshed counts (ua7e-t2fy), which the 12-23 plan said to read on Monday, are not in the folder. I have no network. They would test
  A's state factors (IL, MA, OR) and are the one thing that could change the shift decision; read them before filing.
- After restaging, run round_check on the staged files in their model-named folders, and coverage.
- The leaders' split at h0 (above) and the Groundhog's US row under its own states at h3.

## After reading lane_read_1227.md: where I differ
- The lane leans to half_h0 "now that all ten leaders sit above us". By state that is nearly so at h0 (typically 9 of 10 above us), not
  on the US row (one below, two level) and not at h1-h3. It does not change the arithmetic: 1-2% of the round expected, 2-4% lost at a
  turn. I stay with as is and would not object to half_h0; nothing larger.
- Groundhog MA and WY: the lane keeps both out; the rule returns MA h0-h1 and WY h0. Either is fine (3 targets); the high side is where the
  limit has earned its keep, so out whole is the safer reading and I do not press the point.
- Oracle MA, OR out, CA and NE cleared, Groundhog OR and MN back, CA and OH h3 kept: agreed.
- The lane staged an all-cleared Oracle under watch/1227_1935/Oall; the settings path (O_ALLOW empty with O_ADD 06:3) still stops, so the FIX stands.
