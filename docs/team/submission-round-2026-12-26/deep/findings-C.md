# Question C: settings (states only, h0-h3, WIS summed over cells / FluSight-baseline's; negative difference = first option better)

Truth 12-23. Brackets: 90% interval, resampling whole forecast weeks. "Past" = Dec-Feb forecast weeks of 2023-24, 2024-25, 2025-26
(37 weeks, ~7,540 cells), as-released inputs. "Now" = this season's replays: Oracle 5 rounds (11-14, 11-21, 11-28, 12-12, 12-19;
no stage runs exist for 12-05; 765 cells, 6 target weeks); Groundhog 11 rounds (1,938 cells), rerun here on pack/vint.
Oracle replays at stage 0 equal the submitted files of 11-14 to 11-28, so the replays are faithful.

## 1. Arms by situation
| Oracle | 23-24 | 24-25 | 25-26 | now |
|---|---|---|---|---|
| 0.5 | .646 | .752 | .640 | .622 |
| 1 | .674 | .737 | .678 | .665 |
| 0 | .752 | .728 | .736 | .838 |

- 0.5 minus 1: past -.011 [-.030,+.007], now -.043 [-.100,-.012] by round, [-.109,+.011] by target week. 0.5 minus 0: past -.038 [-.085,.000], now -.216.
- Now, only targets 12-12 and 12-19 make the difference. Targets 11-14..12-05: 0.5 .519, 1 .509, 0 .540. On the truth of 12-16, 0.5 minus 1 was
  -.027; on 12-23 truth -.043; with 12-19 scaled up for its usual revision -.035. So 0.5 held and strengthened.
- Fell then rose (first reports: <.95 then >1.05; Dec-Feb; 376 state-weeks of h0-1): 0.5 .731, 1 .742, 0 .761. By a revised-data
  definition: .912, .902, .905. Not separated. Two national cases only: 2025-01-25 (second, larger wave) 0.5 1.17, 1 1.11, 0 1.09;
  2026-01-31 1.29, 1.30, 1.31.
- By time from the final peak (hindsight), 0.5 minus 0: 2-3 weeks before +.051, 1 before -.212, at -.240, 1 after -.103, 2 after -.036. Groundhog G05
  minus G0: +.161, -.075, -.283, -.210, -.130. The stage weight is a bet that the peak is near or past; it loses less when wrong than it gains when right.

## 2. Choosing rules
| | past | now |
|---|---|---|
| Oracle: 0.5 minus last round's pick toward leaders (margin .05; ensemble stands in for leaders in past seasons) | -.016 [-.046,+.011] | +.006 [-.021,+.019] |
| rise -> 1, else 0.5, minus always 0.5 | +.008 | +.044 |
| rise -> 0, else 0.5, minus always 0.5 | +.032 | +.203 |
| average of 0.5 and 1, minus 0.5 | +.004 | +.014 |
| average of all three, minus 0.5 | +.012 | +.054 |
Choosing with one season held out picks 0.5 every time. Best run per state in hindsight would gain only .025-.044.

| Groundhog | 23-24 | 24-25 | 25-26 | now |
|---|---|---|---|---|
| G05 | .696 | .761 | .594 | .782 |
| G1 | .692 | .709 | .618 | .826 |
| G0 | .709 | .681 | .693 | .953 |
| G05T20 | .686 | .719 | .583 | .742 |
| average G05+G05T20 | .686 | .738 | .581 | .743 |
| G05T30 (single run, tried here) | .685 | .727 | .578 | .742 |
| pick toward leaders, G05 default | .700 | .683 | .659 | .748 |
- Average minus G05: past -.017 [-.027,-.009], now -.039 [-.057,-.027], better in 11 of 11 rounds and 11 of 11 target weeks.
- G05T20's own edge is in states at a new high (past -.043). In states whose high was 2-3 weeks ago (26 states now) it is worse than G05 (past +.017
  [-.033,+.065], now +.052 on 122 cells). The average covers both.
- G05 below, G05T20 below: past +.06 to +.09 worse. G05T10, G1T20 worse now (+.14, +.07). None earns a run. Oracle "below" and weeks dropped: not tested.
- Oracle narrowing: past best .8-.9, now .5. No case to leave .7.
- Stopping at 1.5x of the leaders: this season dropped Groundhog cells were poor (rel 1.02-1.13 v .69-.74 kept); past dropped cells were no worse than kept.

## 3. This round's Groundhog files (US first report 22,112; states' sum about 23,500 once revised)
| | US h0 | h1 | h2 | h3 | states: h0 / h3 over revised last week | >1.5x from last round's leaders at 01-09 |
|---|---|---|---|---|---|---|
| G0 | 28.3k | 30.4k | 32.9k | 33.3k | 1.27 / 1.59 | 45 of 51 |
| G1 | 26.4k | 26.3k | 24.4k | 20.9k | 1.19 / 0.96 | 28 |
| G05 | 25.8k | 23.5k | 21.0k | 17.1k | 1.16 / 0.78 | 13 |
| G05T20 | 21.4k | 18.4k | 14.6k | 10.0k | 0.94 / 0.51 | 10 |
| average | 23.6k | 21.0k | 17.8k | 13.5k | 1.03 / 0.63 | 7 |
G0 is not plausible. G1 and G05 run high at h0. G05T20 falls too fast late (h3 under .35 of last week in 11 states: CA, DE, IL, KY, MS, OR, PA, RI, TN, UT, WA).
High in every G05-type file on a low first report: MA, MN, WY (h3 above 1.5x); also GA, OR, WI, AK in G05 and G1. Check reporting there.

## Limits
Few independent weeks (3 seasons; 5-6 weeks now). I compared about 30 options, so small gains are partly selection. G05T30 was found here. Past
"leaders" are the ensemble. Leaders themselves score .51-.52 against our .62 and .74: choosing among our runs closes little of that gap.
Scripts: rules.py, lead.py, final.py, extra.py, groups.py, q1.py, q1b.py, truthsens.py, narrow.py, scen.py, flags.py.
