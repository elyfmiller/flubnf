# Test: rerun the Oracle on revision-corrected data (round 2026-12-26), lane draft 2026-12-27
Ely's question: is it worth correcting the data (the last weeks, which are revised up) before the fit, and rerunning tonight?
State: both files are committed on the fork (5ebc606d); no pull request yet. Due Monday 12-28 8 PM Pacific. Earlier decision (12-23, 12-27): no general shift.

## What exists
- FluBNF holds the correction as a research setting (spec.extra "reporting": app/core/completeness.py). The default engine refuses its likelihood
  form (app/core/engines/lwf.py, pf_mean_scale_column) and the form has no control for it. Three earlier versions were rejected
  (docs/archive/RELEASE-1.0.md): about even overall, worse Groundhog, the January 2025 turn better.
- So: no app change. kit/corrected_console.py makes a copy of the hub file with the newest four weeks raised by one factor per week, the same
  in every location (x1.117, 1.031, 1.017, 1.010; deep/A's flat model, settled value), and opens a second console on it with its own state folder.
## Evidence (corr/by_peak.py, corr/compare.py)
- Oracle stage 0.5, two past seasons, Dec-Feb, forecasts scaled by the flat factor (a stand-in for a refit), WIS after / before by weeks from the last data
  week to the state's own peak: -1 1.18, 0 1.22, +1 0.96, +2 0.90, +3 0.91, +4 0.92. Weighted by the US odds 0.97; by a state mix (40% at or past) 1.01.
- This season's submitted Oracle, full shift: h0 1.00, h1-h3 1.07 (deep/A).
- Now, typical state over the ten leaders' median, h0-h3: committed 0.85 / 0.86 / 0.91 / 0.84; scaled x1.117 0.95 / 0.96 / 1.01 / 0.94.
  If the truth follows the leaders' forecasts: 0.980 for the file (h0 only: 0.985).
- Groundhog rerun on the corrected data: 1.09 / 1.03 / 1.00 / 0.86 of the leaders, expected 1.008. Leave the Groundhog.
## Proposal
1. One Oracle run tonight on the corrected data, stage 0.5, same other settings. The committed files stand.
2. Swap only if ALL hold, set before the run: (a) typical state over leaders between 0.9 and 1.1 at every horizon; (b) no more cells outside 1.5x than the
   committed file; (c) hub check green, no population or red flag; (d) the lane and an independent review agree. Then Ely decides.
3. If it swaps, a new commit on the fork before the deadline.
