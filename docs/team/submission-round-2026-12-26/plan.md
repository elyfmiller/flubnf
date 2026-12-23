# Round 2026-12-26 (EW51 data week 12-19; due Wed 12-23, 11 PM ET = 8 PM PT)

## Claims to check
1. The score drop: of the Oracle's season WIS excess over FluSight-ensemble (state cells), 39% is target week 12-12;
   of that week, 53% is round 11-21 h3, 28% round 11-28 h2, 17% round 12-05 h1, 2% round 12-12 h0.
   Excess is overprediction plus width. TX, FL, CA, PA = 51% of the Oracle's 12-12 excess.
2. Season pairwise relWIS: through 12-05 Oracle 0.612 (34/55), Groundhog 0.633 (37/55); through 12-12 0.727 (46/59), 0.785 (48/59).
3. Replay with stage-matched donors (s05/fc_*.csv.gz; rounds 11-14, 11-21, 11-28, 12-12): relWIS O 0.741, S1 0.612, S05 0.582,
   ensemble 0.510; on target 12-12 the excess over the ensemble goes 9,148 (O), 2,950 (S1), 700 (S05).
   A pick toward the leaders (margin 0.05) scores 0.581, no better than S05 alone.
4. More of the same is locked in: rounds 11-28, 12-05, 12-12 still have targets 12-19 to 01-02. What-if season relWIS after 12-19:
   Oracle about 0.81-0.90 for a US count of 16.8k-22.7k; rank about unchanged.
5. Past seasons, Dec-Feb, state-weeks after one falling first report (g0 < 0.95), all horizons: S05 is best or tied of the Oracle arms
   whether the next report falls, holds or rises; more filter weight (w 0.5) and narrower spread (k 0.6) are worse.
   Differences there are small (O 0.817, S05 0.800 when it falls again); few independent weeks.
6. Groundhog pairs (bt/ghpairs.csv): after a second fall, L05 0.728, L025 0.720, G 0.782, L05T20 0.742, the 0.1 trend pairs 0.783-0.794.
   What-if runs (scen_*): with flat or falling data the trend 0.1 runs fall to 4-6k US at h3, trend 0.2 to 7-13k.
   The Groundhog run here equals the console's 12-16 files (G05, G05T20) in all locations but Wyoming (set aside there).

## Which plan (US first report C, NHSN share of hospitals reporting R)
ga = (C / R) / (19,727 / 75.3). Raw C is compared first report to first report.
- Plan 1, past the peak: ga <= 0.95 (C <= 18,700 at 75% reporting)
- Plan 2, flat: ga 0.95 to 1.05 (18,700 to 20,700 at 75%)
- Plan 3, rising again: ga >= 1.05 (C >= 20,700 at 75%)
- R 70% or more: use ga. R 60-70%: use ga, and read states under 60% by hand. If C/19,727 and ga fall in different plans: Plan 2.
- Plan 4, unreadable: R under 60%, or no data by 11:00 PT.

## Runs
Oracle (console, one at a time, 15-36 min each):
- every plan: O05 (stage-matched donor draw 0.5) first; O1 (1.0) second.
- Plan 3 only: O0 (0) third.
- Plan 4 with data: O05 with Weeks to drop 1 in place of O1.
- Plan 4 without data: no run; the safety file (round 12-19's h1-h3 moved to h0-h2, no h3).
Groundhog (run in the container, seconds):
- Plan 1: G05, G025, G1, G05T20. Plan 2: G05, G025, G1, G05T20. Plan 3: G05, G1, G05T20. No trend 0.1 runs.
Not tested: more filter weight, narrower spread, one-sided stage ("below"), donor window.

## Staying in the pack
As last week: per-location pick toward the leaders' median (base O05 / G05 kept unless another is nearer by > 0.05), a location stops at the
last horizon within 1.5x of the leaders (5 or more in, else leaders or field), Spencer's red flag, member table, hub check.

## Clock (PT)
8:45-9:25 data (last three releases) - 9:30 plan named - 11:00 Oracle files up - 12:15 pick (5 of 10 leaders were in by 12:12 last week) -
12:30 Ely decides - 12:45 fork commit and pull request - 3 PM flight - about 4 PM refresh (8 leaders were in by 3:39) - 8 PM deadline.

# After the Fable review (2026-12-22): all six fixes accepted. This section replaces the rule and the runs above.
Plan by ga = (C / R) / (19,727 / 75.3); at 75% reporting:
- Plan 1, past the peak: 0.75 to 0.95 (C 14,800 to 18,700)
- Plan 2, flat: 0.95 to 1.05 (18,700 to 20,700)
- Plan 3, rising again: 1.05 or more (over 20,700)
- Plan 4, unreadable: ga under 0.75, R under 60%, or no data by 11:00 PT.
Raw and adjusted readings in different plans: Plan 2. States read by hand: share down 10 points or more from their own 12-12 share.
Oracle: O05 then O1 in Plans 1-3; Plan 3 adds O0 only if O1 is up by 10:40 PT. Plan 4 with data: O05, then O05 with Weeks to drop 1.
Plan 4 without data: the safety files (safety/).
Groundhog (run in the container; gh_run.py):
- Plan 1: G05 and G05T20 as equal bases (no margin between them), G1, G025, G0
- Plan 2: G05, G1, G05T20, G0
- Plan 3: G05, G1, G0, G05T20
- Plan 4 with data: Plan 2's list
No trend 0.1 runs.

# The in-flight refresh, fixed ahead (Ely 2026-12-22: "yes, but planned ahead of time")
Purpose: re-pick on the leading teams that file after midday (last week 5 of 10 by 12:12 PT, 8 by 3:39 PT).
Same run files, same settings file (stage_round.sh), only the field differs. No new run, no new hand clearance, no location back that
Ely left out by name, no change of rule or limit.
Times (PT):
- 3:45 start: the hub pull request must be open and unmerged with our midday commit at its head; else stop.
- Refresh the field, stage_round.sh into late/, refresh_gate.py midday late.
- Per model: NO CHANGE, stop. HOLD, the midday file stays. GO, an independent Fable check rebuilds the file from the same inputs
  (byte-identical) and answers AGREE; else the midday file stays.
- 5:15 last push: one new commit on the fork branch (as Ely, no force push); the open pull request takes it.
- Validation read after about 5 minutes. If it fails or is not green by 6:15, a new commit puts the midday files back.
- One refresh only. Nothing is pushed after 6:15. Ely gets one message with what changed, to read on landing.
- If the pull request was not open before the flight: no refresh push without Ely; the files wait on the fork, and Ely has from landing
  to 8:00 PT to open it.
Gate limits: hub check, population, gate, red flag, record all clean; leaders in at least 5 and no fewer than midday; US medians within 15%;
at most 20 state targets lost.
Decided by Ely 2026-12-22: laptop runs the Oracle; Groundhog files run here may be submitted; flat-or-higher lifted for this round.

# The refresh after the second review (fixes 3-7 accepted; this replaces the lines it changes)
- Gate limits added: checks tied to the exact file by sha256; state sum per horizon within 15%; none of the ten largest states moves by
  more than 1.5x at any horizon; 20 targets lost counted gross; teams in no fewer than midday. Only a printed GO is a go; a crash is a HOLD.
- Right before the push, read the pull request again: open, unmerged, head still the midday commit; else stop.
- A failed push: stop, midday stays. After a put-back, the committed files' sha256 must equal midday's.
- HOLD: nothing is pushed. The refreshed files stay staged and Ely gets the reasons (states, sizes) to answer after landing. On Ely's
  yes by 7:15 PT the independent check and the push follow, last push 7:20, validation read by 7:30, else put back. No answer: midday stands.
- Last week's change (3 to 8 leading teams in) would have been a HOLD on both models (Oracle: Ohio 1.94x at h3; Groundhog: Florida 1.92x, Pennsylvania 1.55x, state sum +16% at h3).
- Third review, both fixes in: US and state-sum 97.5% within 1.5x per horizon; outside the ten largest states no median over 2x, and at
  most 10 targets over 1.5x. All eight test files behave (seven bad ones HOLD, one harmless one GO).

# New clock (2026-12-22, 02:45 UTC): Ely leaves for LAX at 11:30 PT, at the airport about 1:00, flight 3:07. Replaces every earlier time up to the 3:45 refresh.
- 8:45 first data check, then every 10 minutes. Plan and run list to Ely within 10 minutes of the data.
- Oracle 0.5 first, uploaded as soon as it is done. Run 1 only counts if it is up by 10:30; 0.5 alone is enough (replay: 0.582 alone,
  0.581 with the pick). No 0 run. Groundhog runs and their checks are done while the Oracle runs.
- 10:35 stage; 10:55 recommendation after the independent review; 11:05 Ely agrees, fork commit; 11:15 Ely opens the hub pull request.
- No data by 10:00, or no Oracle file by 10:35: the safety file for that model goes in, so a pull request is open before 11:30.
- Few leading teams are in that early (last week 2 of 10 by 10:40 PT, 5 by 12:12), so the first files are close to the base runs.
- 12:30 update: stage again with the leading teams then in (and late Oracle files, if the first were safety files). Pushed only on Ely's
  yes, by 2:40, before boarding; otherwise the open pull request stays.
- 3:45 refresh as planned, compared with the files then on the pull request.

# Deadline moved (CDC email, 2026-12-22): round 12-26 due Mon 12-28, round 01-02 due Mon 01-04, round 01-09 due Wed 01-06, all 11 PM ET (8 PM PT).
NHSN data still comes on Wednesdays (12-23, 12-30). Ely runs the Oracle Thursday morning, 12-24. This replaces the Wednesday clocks above,
the 12:30 update and the in-flight refresh. The data rule (Plans 1-4), run lists, staging and gate stand.
- Wed 12-23: data check from 9:00 PT; the lane reads the plan, runs the Groundhog and its checks, and sends Ely the Thursday run list.
- Thu 12-24, morning PT: Oracle 0.5, then 1 (Plan 3 adds 0; Plan 4 has 0.5 with Weeks to drop 1). Stage, independent review,
  recommendation. On Ely's yes, fork commit and pull request the same day, as the copy that is safely in.
- The hub's tasks.json still said Wednesday at 16:45 UTC 12-22 (submissions_due end -3; Monday needs +2). Check it before the pull
  request; if it is unchanged, a pull request after Wednesday can fail validation, so commit to the fork and wait for the change.
- Mon 12-28, 3:45 PT: stage again on the field then in, with the gate's reading; pushed on Ely's yes (or by the gate's rules if Ely
  allows that). Last push 7:00 PT. Teams may file as late as Monday evening.
- Safety files only if the data is not out by Monday noon PT.
- Ely, 12-22: CDC's email confirms the Monday deadline, so the pull request opens Thursday without waiting for tasks.json. A failure on the
  submission window alone is not a fault in the files. Monday's changes are pushed only on Ely's yes.

# Runs after the deep analysis (2026-12-23; replaces Plan 3's run lists and the pick). Agreed by Ely 2026-12-23: the average, no pick, Groundhog MA, OR, MN, WY out for now.
See deep/synthesis.md, last section. Oracle 0.5 (needed), 1 (optional). Groundhog GAVG = average of G05 and G05T20.
