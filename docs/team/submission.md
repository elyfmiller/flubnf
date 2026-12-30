# Submission lane notes

The weekly FluSight run: data checks, validation, the hub pull requests
and CDC's rules. The season's facts are in
[FLUSIGHT-2026-27.md](../FLUSIGHT-2026-27.md).

## Now

- 2026-12-30 (21:44 UTC): IS A POOR MIDDLE OF THE SEASON NORMAL FOR US?
  NO (Ely's question of 12-30). submission-season-standing-2026-12-30/.
  Pairwise relWIS against the baseline, states with DC and PR, targets to
  12-26 on the hub truth of 12-30: Oracle 0.840 (43 of 57), Groundhog 0.851
  (44), middle team 0.706, ensemble 0.552 (5).
  - PAST REPLAYS AT THE END OF DECEMBER, placed among that season's real
    teams: Oracle 2 of 27, 2 of 28, 5 of 40; Groundhog 4, 1, 1 (2023-24,
    2024-25, 2025-26). At season's end Oracle 2, 4, 17; Groundhog 2, 1, 11.
  - THE REPLAYS FLATTER US: they see only the data known each week, but the
    settings were chosen by comparing scores on those seasons
    (ORACLE-SIHRS.md calls 2026-27 the first prospective test). Live, we
    were 33 and 37 of 55 before the December dip (targets to 12-05).
  - What moved us since: 66% of the Oracle's excess over the ensemble is
    target weeks 12-12, 12-19 and 12-26; 52% is horizon 3 (Groundhog 54% in
    12-12 and 12-19, 54% horizon 3). FL, TX, PA most (Groundhog CA, FL, TX).
  - Still open: 59, 84 and 69% of the season's baseline error came after
    this point in the past three seasons. But places are sticky: of 29
    teams in the bottom 30% at the end of December, 1 ended in the top half.
    19 stayed in the bottom 30%, 9 ended between; of 24 near our own place
    (0.65 to 0.90), 11 ended in the bottom 30% and 2 in the top half.
    In the replays our own relWIS rose by 0.1 to 0.2 from December to late
    February, so no recovery by itself.
  - Same rounds (11-14, 11-21, 11-28, 12-12): stage 0.5 places 25 of 65, as
    submitted 50 (chosen after some of these weeks). Round 12-19 so far:
    Oracle 31 and Groundhog 21 of 87. Round 12-26, one week on a first
    report: 72 and 45 of 89 (US 21,967 and 23,573 against 28,847).

- 2026-12-30 (20:45 UTC): ROUND 2027-01-02, THE DATA THROUGH 12-26 (hub
  18631332, 17:13 UTC) AND THE RUN LIST: PLAN 3, RISING. Due Mon 01-04,
  11 PM ET. submission-round-2027-01-02/ (arms.py, arms.txt).
  - US first report 28,847 at 71.8% reporting; 12-19 was 22,112 at 72.5%
    (now 24,453), 12-12 21,617, 12-05 23,971. ga 1.32, a season high.
  - States first report to first report: 40 up, 5 flat, 7 down; 29 of 52
    at their season high. By hand: IL (881; its 12-19 went 638 to 1,305),
    MA (37% reporting), DC (45%), OR and ID (about 50%), GA and MD (falls
    with a large drop in reporting). No collapsed or zero week.
  - Past weeks like it (US up 15%+, mid-December to mid-January, 9 weeks),
    WIS over the baseline: Oracle 0.5 0.712, 1 0.747, 0 0.831, ensemble
    0.783; filter weight 0.5 0.958. In 2024-25, which went on to a higher
    peak, the order is reversed (0 0.779, 1 0.802, 0.5 0.832). Groundhog
    0.5/0.2 0.691, 1/0.2 0.701, 1/0 0.722, 0.5/0 0.746, 0/0 0.766.
  - Runs for Ely: Oracle 0.5, then 1, then 0, last round's other settings
    (Fable agrees with the list and asked for the 0 run).
  - Groundhog run here, US h0-h3: 0.5/0 27,318 / 23,411 / 19,585 / 16,673;
    1/0 28,600 / 26,238 / 23,176 / 20,241; 0/0 31,105 / 32,404 / 30,955 /
    30,193; 0.5/0.2 23,529 / 18,674 / 15,164 / 12,636; 1/0.2 24,633 /
    20,740 / 16,936 / 14,437. Which one is open: last round's average of
    0.5/0 and 0.5/0.2 starts about 12% under the newest count.

- 2026-12-28 (23:46 UTC): ROUND 2026-12-26 CLOSED. Last look at 88 teams,
  all ten leading teams in: staged again on the final field with the same
  settings, both files come out the same (refresh_gate.py: NO CHANGE,
  Oracle 6ffa5e8d, Groundhog 13d5226d), and they equal the hub's main. Hub
  data and CDC's second dataset unchanged (still the 12-18 release). The
  twice-daily check is off.

- 2026-12-28 (16:46 UTC): ROUND 2026-12-26 IS MERGED (hub pull request
  4529, merge c20ff286). Both files on the hub's main equal the ones
  submitted (Oracle 6ffa5e8d, Groundhog 13d5226d). Hub data and CDC's
  second dataset unchanged; 73 teams in, all ten leading teams among them,
  none of them changed.

- 2026-12-28 (01:38 UTC): THE COMPARISON ON THE TEN ROUNDS ALREADY
  SUBMITTED AND SCORABLE (10-10 to 12-12; description only, does not count
  toward the rule). plan-expected-revisions-2026-12/evidence/submitted-rounds/.
  Hub truth of 12-23, targets to 12-12, states. Below 1 is better.
  - RAISING WOULD HAVE HURT: the Oracle 1.080 of its score as submitted
    (US 1.131), worse in all 8 rounds where the factor was on; flat 10%
    1.101; Groundhog 1.082. Place among teams 43 to 47 of 59.
  - NOR WOULD KNOWING THE REVISIONS: each state's settled count known in
    advance gives 1.028 (h0 0.927, h1 1.006, h2 1.061, h3 1.063). In the
    replays of the past seasons it helps (0.91, 0.92).
  - WHAT COSTS US THIS SEASON IS WIDTH 2 AND 3 WEEKS AHEAD. The Oracle's
    medians equal the ensemble's (ratio 1.00). Its score over the
    ensemble's: h0 1.15, h1 1.21, h2 1.43, h3 1.76; the spread part alone
    is 1.16 at h3 against the ensemble's 0.61. Place by horizon: 24 of 57,
    27 of 59, 41 of 59, 44 of 54.
  - ROUND 12-26'S SETTINGS ALREADY CLOSE MUCH OF IT: replayed on the same
    cells (24 states, 5 weeks) 1.20 of the ensemble against 1.47 as
    submitted; h3 1.44 against 2.30. Partly in sample: they were chosen
    on this season.
  - DO NOT NARROW FURTHER ON THIS: another 0.7 on top gives 0.90 this
    season, but 1.10 and 1.08 in the past seasons, whose 50% ranges
    already held only 28 to 40%. All of this season's scored weeks come
    before a peak.
  - Corrects the 12-28 01:28 reading that the Oracle's low level matters
    most: it is low in the past seasons' replays, not against the field
    this season.

- 2026-12-28 (01:28 UTC): PLAN FOR A CORRECTION SWITCH, READY FOR ELY
  (Ely's request of 12-27, for round 2027-01-02). plan.md, spec.md and
  evidence/ in plan-expected-revisions-2026-12/. Five Opus reviewers in
  three Delphi rounds, then Fable: no must-fix left (evidence/reviews/).
  - WHAT: a setting, off by default, that multiplies the Oracle's finished
    forecast by what the newest week usually gains after its first report
    (12-19: x1.110; US 22,112 estimated at 24,541). It corrects the
    forecast, not the data: refitting on corrected data scored the same
    (refit / raised 1.002 [0.99, 1.02]) and needed far more code.
  - RESULT, WIS over the run on reported counts, 27 weeks, 24 states:
    raised 0.969 [0.94, 1.01]; 0.959, 0.978, this season 1.023. Refit
    0.971; 0.962, 0.978, 1.038 ("useful" by the rule fixed before
    scoring). Chance alone 0.990. State's peak 2+ weeks ahead 0.94; from
    1 week before it to 2 after 1.07 (refit 1.10).
  - THE GAIN IS NOT PROOF THAT KNOWING THE REVISIONS HELPS: a flat 10%
    raise gave 0.952. See For other lanes.
  - ROUND 2027-01-02: NOT SUBMITTED (5 of 5). The raised copy is made and
    stored beside the submitted file each week:
    submission-tools/raise_file.py, ready, no FluBNF change needed.
  - LATER THIS SEASON: only for states whose season high is 3+ weeks old
    (0.903 there, found after the scores), if 6 rounds with 10+ such
    states score 0.95 or less together and under 1.00 in 5 of 6. Fixed in
    spec.md, section 5. About 2027-03-20 at the earliest. On 12-19 only
    AK, DE, HI and PR count (comparison/2026-12-26-practice).
  - Groundhog: worse in both sets of refits. Not raised.
  - Comparison first (Decided 12-28); the setting is not built unless it
    passes. Nothing on dev or main has changed.

- 2026-12-27 (23:23 UTC): ROUND 2026-12-26 IS IN: hub pull request 4529
  (opened by Ely; two files, 5ebc606d), validation green. Not merged at
  this time. The fork's main was fast-forwarded to the hub's
  (6757d7b6) before it was opened.

- 2026-12-27 (20:06 UTC): CORRECTING THE NEWEST DATA BEFORE THE FIT: NOT
  THIS ROUND (lane and Fable; Ely has the last word). Ely's question of
  12-27. deep/corr/ (plan, scripts, review).
  - FluBNF has it as a research setting (spec.extra "reporting",
    app/core/completeness.py); the default engine refuses the likelihood
    form (lwf.py, pf_mean_scale_column) and the form has no control.
  - Oracle at stage 0.5, two past seasons, forecasts scaled by the expected
    revision (a stand-in for a refit), WIS after / before by weeks from the
    newest week to the state's peak: -1 1.18, 0 1.22, +1 0.96, +2 0.90,
    +3 0.91. Under this week's peak odds 0.97 to 1.06.
  - It would bring the Oracle's typical state from 0.85 / 0.86 / 0.91 /
    0.84 of the leaders to 0.95 / 0.96 / 1.01 / 0.94 (estimate). A refit
    would add growth at h1-h3 as well: 9 of 51 states turn into new highs.
  - Groundhog rerun here on corrected data: 1.09 of the leaders at h0. No.
  - submission-tools/corrected_console.py opens a second console on a
    corrected copy (x1.117, 1.031, 1.017, 1.010, every state) for a test
    run; it refuses to start while FluBNF is open. A Groundhog run through
    it matched gh_run.py exactly; no Oracle run has gone through it.
  - CDC's second dataset (ua7e-t2fy) is still the 12-18 release.
  - For the Model lane: a revision step for the newest weeks inside the
    model, on the default engine, back-tested with real refits.

- 2026-12-27 (19:51 UTC): ROUND 2026-12-26 COMMITTED TO THE FORK, FOR
  ELY'S PULL REQUEST (due Mon 12-28, 11 PM ET). elyfmiller/flusight-
  forecast-hub FluBNF_submission at 5ebc606d, one commit on cdcepi main
  6757d7b6 (a fast-forward from 70d820d2), as Ely, no trailers; title
  "NAU_PyBNF forecast 2026-12-26 (EW51)".
  - Oracle 6ffa5e8d... (51 locations, 4,531 rows, 189 state targets): the
    0.5 console run of 12-27 (bbc129a9...). Out MA, OR; DC h0, ME h0-1,
    MN and VT h0-2. US 21,967 / 21,712 / 19,404 / 16,517.
  - Groundhog 13d5226d... (51, 4,531, 191): average of G05 and G05T20. Out
    MA, WY; UT, PR h0-1; CA, IN, OH h0-2. US 23,573 / 20,956 / 17,758 /
    13,514.
  - Leading teams' medians (ten in): 24,470 / 22,386 / 18,636 / 16,376.
  - Checks: hub GREEN, no population flag, no red flag, last week in the
    band 51/51 twice, no median above a record; member table none apart
    from both. Coverage 96.4% and 86.4%.
  - The Oracle leans about 15% under the leaders at h0. Scaling h0 by half
    the expected revision was tested and not used (Fable: 1-2% gained in
    expectation, 2-4% lost at a turn). deep/review-final.md.
  - Ely's console Groundhog run (stage 0, trend 0.2) equals the container's
    in all but 2 of 4,876 rows, by one admission.

- 2026-12-27 (00:51 UTC): ROUND 2026-12-26, THE TWO CHECKS OF 12-26: ALL
  TEN LEADING TEAMS IN (64 teams). US medians h0-h3: leading 24,470 /
  22,386 / 18,636 / 16,376; the Groundhog average 23,573 / 20,956 /
  17,758 / 13,514 (typical state 1.00 / 1.00 / 0.97 / 0.89 of the leaders).
  - Tested a swap to the average of G1 and G05T20: nearer the leaders'
    median (0.115 against 0.147), better in past Decembers (-0.017), worse
    this season from 11-14 (+0.075, 5 of 5 weeks). Fable's review: keep
    the agreed average (gain under the 0.05 margin, not robust to which
    leaders count, upper tail above every leader's). Kept.
  - OR and MN now pass the 1.5x limit at every horizon; MA (h2-h3) and WY
    (h1-h3) do not. MN also needs a hand clearance (phase check). CA and
    OH end at 0.63 of the leaders at h3: to look at by eye.
  - Hub data and CDC's second dataset unchanged. No Oracle run yet.

- 2026-12-26 (00:45 UTC): ROUND 2026-12-26, THE TWO CHECKS OF 12-25: no
  change to the plan. 55 teams in (five new, none a leading team), still 6
  of 10 leading teams; hub data and CDC's second dataset unchanged; the
  Groundhog at 175 state targets as before. No Oracle run yet.

- 2026-12-24 (22:09 UTC): ROUND 2026-12-26, WAITING FOR THE ORACLE RUN
  (Ely runs it by Monday 12-28). A look at the hub twice a day until then,
  8:43 and 16:43 Pacific (watch.sh, scratchpad), and the last look Monday
  15:45.
  - 50 teams in, 6 of 10 leading teams (Epistorm, Gatech, LUcomp-puca,
    NU-EMBERS, PSI-PROF_MOA, UMass-axial_r2). US medians h0-h3: leading
    22,928 / 20,083 / 16,628 / 13,629; all 25,098 / 22,980 / 20,785 /
    18,825; the Groundhog average 23,573 / 20,956 / 17,758 / 13,514.
  - Groundhog under the agreed settings: 175 state targets, with MA, OR,
    MN, WY out. MN is within 1.5x at every horizon and OR through h2, so
    both could return on Ely's yes. CA and NE need a hand clearance (the
    phase check reads a fall while still growing).
  - Hub data unchanged since 12-23; CDC's second dataset still 12-18.

- 2026-12-23 (18:47 UTC): ROUND 2026-12-26, DEEP ANALYSIS AFTER THE
  REVISIONS (four independent Opus agents, then a Fable review; folder
  submission-round-2026-12-26/deep/, synthesis.md first).
  - Placement, season relWIS through 12-12 on the truth of 12-16, then of
    12-23: Oracle 0.727 (46 of 59) to 0.699 (43), Groundhog 0.785 (48) to
    0.751 (47). With 12-19: 0.820 (43 of 57), 0.877 (45).
  - 12-19 likely settles near 25,000 (review 24,700), about 3 in 4 to end
    above 12-05. ED visits 3.46 to 4.20 percent, a season high.
  - Season peak odds (judgement): 12-05 or before 4%, 12-19 11%, 12-26
    33%, 01-02 35%, later 17%.
  - Oracle: stage 0.5 in every state, run 1 optional. Groundhog: average
    of G05 and G05T20 (avg_runs.py; hub check GREEN, no flags), US
    23,573 / 20,956 / 17,758 / 13,514.
  - No general shift for revisions. Groundhog MA, OR, MN, WY proposed out
    Thursday; the 1.5x limit Monday, not in CA, TX, AZ, OH, MI.
  - Asked of Ely: the average, dropping the pick toward the leaders, the
    four leave-outs. CDC email 12-23: ED data early, deadline unchanged.

- 2026-12-23 (17:33 UTC): ROUND 2026-12-26, THE DATA THROUGH 12-19 (hub
  5c4b25b7, 17:16 UTC): PLAN 3, RISING AGAIN.
  - US first report 22,112 at 72.5% reporting; 12-12 was 19,727 at 75.3%
    (now 21,386), 12-05 21,665 (now 23,909). ga 1.16, raw 1.12.
  - States by ga: 38 up, 7 flat, 6 down (IN, KY, MN, MS, SD, WA). phase
    check unreadable: MA (42% reporting), OR (45%), SD, FL. No collapsed
    or zero week, so no state set aside.
  - Season relWIS to 12-19: Oracle 0.820 (43 of 57), Groundhog 0.877
    (45), ensemble 0.545; inside the what-if range of 12-22.
  - Round 12-19 at h0 against the baseline: Oracle 0.93 (ensemble 0.82 on
    the same states; 30th of 85), Groundhog 1.15 (0.80). Rounds 12-05 and
    12-12 on the same week: Oracle 2.48 and 2.59.
  - Groundhog runs (gh_run.py), US h0-h3: G05 25,754 / 23,523 / 20,952 /
    17,076; G1 26,435 / 26,274 / 24,449 / 20,940; G0 28,301 / 30,352 /
    32,912 / 33,312; G05T20 21,392 / 18,388 / 14,564 / 9,951. No red
    flag, no population flag; one h3 median above a record (G0, NM).
  - tasks.json carries the Monday deadline (7043159c).
  - Thursday: Oracle stage-matched donor draw 0.5, 1, 0, no set-asides.

- 2026-12-22 (16:45 UTC): HOLIDAY DEADLINES (CDC email to teams): round
  12-26 due Mon 12-28, 01-02 due Mon 01-04, 01-09 due Wed 01-06, all 11 PM
  ET; NHSN data still on Wednesdays, ED visit data on the Mondays. Hub
  tasks.json not changed yet at 16:45 UTC; check it before the pull
  request. New clock: last section of submission-round-2026-12-26/plan.md.

- 2026-12-22 (02:43 UTC): ROUND 2026-12-26 CLOCK MOVED EARLIER (Ely
  travels from 11:30 AM Pacific Wednesday). First data check 8:45, files
  staged 10:35, recommendation 10:55, pull request 11:15; an update at
  12:30 on Ely's yes; the 15:45 refresh as before. Last section of
  submission-round-2026-12-26/plan.md.

- 2026-12-22 (01:39 UTC): ROUND 2026-12-26 READY AHEAD. Plan, settings
  example and safety files' script: docs/team/submission-round-2026-12-26/
  (plan.md, later sections replace earlier ones). New tools:
  - gh_run.py writes the Groundhog's hub files here (the console's row
    writer, set-asides, 10x shrink cap on the larger level). All eight
    12-16 console files come back within 2 rows of 4,876, one admission
    each (rounding); three are byte-identical.
  - stage_round.sh stages and checks both models from one settings file;
    on last week's inputs it rebuilds both submitted files exactly.
  - refresh_gate.py: NO CHANGE, GO or HOLD for a later field. Last week's
    midday-to-late change would be a HOLD on both models (Ohio 1.94x;
    Florida 1.92x at h3).
  - mix.py --bases: several equal base runs (without it, output unchanged).
  - Two scheduled tasks on Wednesday, 9:00 and 15:45 Pacific.

- 2026-12-22 (01:30 UTC): WHY THE SCORE FELL, AND THE PLANS FOR ROUND
  2026-12-26 (due Wed 12-23, 11 PM ET). Scratchpad round-2026-12-26/
  (plan.md, review/review.md; Fable reviewed, six fixes accepted).
  - Season pairwise relWIS (states with PR), targets to 12-05 then to
    12-12: Oracle 0.612 (34 of 55) to 0.727 (46 of 59), Groundhog 0.633
    (37) to 0.785 (48), ensemble 0.464 to 0.510. CDC's 12-18 report,
    season: Oracle 0.64 to 0.74, Groundhog 0.70 to 0.82.
  - 39% of the Oracle's season excess over the ensemble is target week
    12-12; of it, round 11-21 h3 53%, 11-28 h2 28%, 12-05 h1 17%, 12-12
    h0 2%. Overprediction and width; TX, FL, CA, PA are half.
  - Replay (rounds 11-14, 11-21, 11-28, 12-12): O 0.741, S1 0.612, S05
    0.582, ensemble 0.510; excess on target 12-12 9,148 / 2,950 / 700.
    S05's edge is mostly that one week, and it was chosen after the turn
    (without it: S1 0.509, S05 0.520, O 0.542, review's figures).
  - Rounds 11-28 to 12-12 still have targets to 01-02. What-if season
    relWIS after 12-19 is scored: Oracle 0.81-0.90, Groundhog 0.88-0.97,
    ranks about unchanged.
  - Past seasons after one falling first report (Dec-Feb): S05 best or
    tied of the Oracle arms; w 0.5 and k 0.6 worse. Groundhog pairs, new
    here: L05 0.728, L025 0.720, L05T20 0.742, trend 0.1 pairs
    0.783-0.794 when it falls again. The trend 0.1 runs are dropped.
  - The Groundhog runs in this container (app.core.groundhog.
    forecast_week, gh_run.py) and equals the console's 12-16 G05 and
    G05T20 files within 1 admission everywhere but Wyoming (set aside).
  - Plans by the US first report per reporting share against 12-12's
    (19,727 at 75.3%), ga: 1 past the peak 0.75-0.95; 2 flat 0.95-1.05;
    3 rising 1.05 up; 4 unreadable (under 0.75, share under 60%, or no
    data by 11 AM Pacific). Oracle O05 then O1 (3 adds O0; 4 adds O05
    with Weeks to drop 1). Groundhog 1: G05 and G05T20 equal bases, G1,
    G025, G0; 2: G05, G1, G05T20, G0; 3: G05, G1, G0, G05T20.
  - Safety files for no data: round 12-19's h1-h3 as h0-h2, no h3; hub
    check GREEN on both (safety/).
  - Coverage through 12-19: Oracle 96.8%, Groundhog 85.7%.
  - Open for Ely: a refresh after the pull request is up, Groundhog files
    run here, flat-or-higher for this round.

- 2026-12-17 (17:08 UTC): ROUND 2026-12-19 MERGED: cdcepi/FluSight-forecast-hub#4438
  merged at 01:11 UTC 12-17 (b4ec08fc). MODEL CARDS OUT OF DATE (the
  Thursday reminder): both cards (model-metadata, last changed c736656b,
  09-30) describe calendar-matched donors only. As submitted for 12-19:
  - Oracle: per location, stage-matched donor draw width 0.5 in 30
    locations (US included), 1 in 7, 0 (the card's method) in 12.
  - Groundhog: stage-matched donor weight with trend weight 0 in 20,
    with trend-matched weight 0.1 or 0.2 in 31.
  - Neither card says that the run is picked per location by nearness to
    the leading teams' median, or that horizons stop at the last one
    within 1.5x of it. Pairing and margin are not back-tested.
  Offered Ely a draft metadata update as a separate hub pull request;
  Ely decides.

- 2026-12-17 (00:19 UTC): ROUND 2026-12-19 VALIDATION PASSED on
  cdcepi/FluSight-forecast-hub#4438 (head 70d820d2): Hub Submission
  Validation (R) succeeded in 4m 30s; github-actions comment "All
  validation checks passed." Pull request open, waiting on the hub's
  merge. The 00:30 task now only checks the head and a late leading team.

- 2026-12-17 (00:11 UTC): ROUND 2026-12-19 HUB PULL REQUEST OPEN (Ely):
  https://github.com/cdcepi/FluSight-forecast-hub/pull/4438 "NAU_PyBNF
  forecast 2026-12-19 (EW50)", head 70d820d2, 2 files (+9,156), GitHub's
  test merge ref present (no conflict). Its one check, Hub Submission
  Validation (R), was still running at 00:10; the 00:30 UTC task reads the
  result (web-fetch; gh api is refused for cdcepi here).

- 2026-12-17 (00:09 UTC): ROUND 2026-12-19 COMMITTED TO THE FORK, FOR
  ELY'S PULL REQUEST (hub deadline 11 PM ET, 04:00 UTC). elyfmiller/
  flusight-forecast-hub FluBNF_submission at 70d820d2, one commit on
  cdcepi main 7606e9ed (a fast-forward from 8658f75c), as Ely, no
  trailers; title "NAU_PyBNF forecast 2026-12-19 (EW50)" (the week ending
  12-19 is MMWR week 50; the 00:30 task text had EW51, corrected).
  - Oracle 18e35562... (49 locations, 4,508 rows; out DC, IL, WY, PR).
  - Groundhog acc986cc... (51 locations, 4,646 rows; AK and MA h0-2; out
    WY, PR).
  - Before committing, the lane and Fable each refreshed the field at
    00:07 UTC: no team file new or changed since 23:49 (PSI-PROF_MOA and
    Epistorm-Ensemble_Flu still not in), so check_2350 stands.
  - Checks on the committed files (round-2026-12-19/commit_check):
    hub check GREEN, no population flag, gate exit 0, red flag none, last
    week inside the h0 95% band 49/49 and 51/51, no h3 median above a
    record; same results as check_2350's round_check.
  - Compare link for Ely: https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  - The 00:30 task now only checks whether the pull request is open and
    whether a late leading team came in; it does not recommit (Ely
    decides). Chart page kicker updated.

- 2026-12-17 (00:05 UTC): ROUND 2026-12-19, CHART PAGE ON THE NEW PLAN.
  The forecast chart page (artifact 9wqgyAFsL1VDovqQ4akh7E, version 3) now
  shows check_2350 (field and leading-team medians from the 23:49 field:
  53 teams, 49 for most locations; 8 of 10 leaders). US week ending Jan 9:
  Oracle 17,269, Groundhog 20,264, field 18,495, leaders 18,604. Oracle DC
  and IL shown as not submitted. Page checked in Chromium (no errors, no
  overflow at 1280 and 400 px). The 00:30 UTC scheduled task refreshes the
  field, re-runs small_review.sh into check_0030, reads IL first, and
  commits to the fork by 03:00 UTC (check_2350's files by 02:30 if nothing
  newer is agreed).

- 2026-12-17 (00:00 UTC): ROUND 2026-12-19, REVIEW 2 AND CONSENSUS 5
  (Fable; field at 23:49 UTC). The reviewer's staged files are
  byte-identical to the lane's check_2350 (Oracle 192, sha256
  18e35562fb06c296; Groundhog 198, acc986cccd51180f); checks agree;
  coverage after this round 96.8% (Oracle) and 85.7% (Groundhog). Oracle
  DC and IL: no "Weeks to drop" run (the reviewer's lean, accepted by the
  lane: no back-test, and last round's fork file started from the 12-05
  week has IL at 1,633 for the week ending 12-19, above the 1,546 upper
  limit; DC 27). Groundhog AK h3, MA h3, and WY, PR stay out. Watch:
  Groundhog IL h0 is in by 3 admissions; re-read IL first if the field is
  refreshed again. Joint recommendation to Ely: commit check_2350 in place
  of decided_2030 and make it the 02:30 fallback. Scratchpad
  review_work_1219/review_2.md, plan_2.csv, consensus_5.md.

- 2026-12-16 (23:53 UTC): ROUND 2026-12-19, THE SMALLER REVIEW, LANE
  FIRST (run early at Ely's word; field at 23:49 UTC: 53 teams, 8 of 10
  leading teams, all five other NAU members). Scratchpad
  round-2026-12-19/check_2350/ (small_review.sh); lane_review.md section 11.
  Margin 0.05 for both, Ely's six calls. Oracle 192 state targets (h0-h3 48
  each; out DC and IL at h0 0.61x and 0.49x of the leaders on every run,
  WY, PR); KS, ND, WV in through h3 by the limit itself; picks O05 31, O1 7,
  O0 15; sha256 18e35562fb06c296. Groundhog 198 (AK, MA h0-2; out WY, PR);
  HI in through h3; US on G05 (the other five fail the 3x record check at
  h3 97.5%); sha256 acc986cccd51180f. round_check: both hub GREEN, red
  flag none, population no flag, last week inside the h0 95% band 49/49
  and 51/51, no median above a record. Member table: 49 compared each,
  typical 1.02x and 0.93x, none apart. US medians h0/h3: Oracle 20,518 /
  17,269 (0.91-0.93x the leaders); Groundhog 26,828 / 20,264
  (1.09-1.24x). decided_2030's Oracle picks were made at margin 0.01 (the
  20:00 interim), not 0.05; same horizons at either margin on this field.
  DC and IL: first reports revised up 1.3-2.1x in recent weeks, reporting
  share down on 12-12 (IL 81% to 72%, DC 64% to 45%); no per-state
  set-aside offered (neither week is collapsed). Lane lean: one Oracle run
  as O05 with "Weeks to drop" 1, picked by hand for DC and IL only, if the
  reviewer agrees; Groundhog AK h3 and MA h3 stay out. Lane recommendation:
  check_2350 replaces decided_2030 as the plan and the 02:30 fallback (Ely
  decides). Fable review 2 started in the background (review_2.md,
  plan_2.csv).

- 2026-12-16 (20:27 UTC): ROUND 2026-12-19, THE DECIDED PLAN STAGED (Ely's
  six calls, Decided 20:27; field at 19:32 UTC). Scratchpad
  round-2026-12-19/decided_2030/. Oracle: the 20:00 interim plus KS, ND,
  WV h3 (plan_stage.py --add, new): 199 state targets (h0 50, h1 50, h2 50,
  h3 49; MA h0-2; out WY, PR); picks O05 38, O1 5, O0 10; 4,669 rows,
  sha256 1f8ba1023a64235d; the added rows are O05's, verbatim. Groundhog:
  the 20:21 plan, 192, sha256 d7f74a12c43f1869. round_check on both: hub
  GREEN, population no flag, red flag none (ND h3 97.5% the highest at
  10.6x its three-week mean), last week inside the h0 95% band 51 of 51,
  no hL median above a record; flat-or-higher fails 43 and 47 (lifted).
  US medians h0/h3: Oracle 20,518 / 17,269 (0.88x the last week),
  Groundhog 26,828 / 20,264 (1.03x). Member table: no other NAU member in
  yet, no comparison. Not committed to the fork: the 00:00 review and the
  00:30 pick re-run it on the field then.

- 2026-12-16 (20:21 UTC): ROUND 2026-12-19, THE EIGHT GROUNDHOG RUNS AND
  CONSENSUS 4 (Fable; field at 19:32 UTC, 3 of 10 leading teams in).
  Saved in the session scratchpad: round-2026-12-19/in/<label>/ (runs
  read-only), pick6_10/ (pick, plan, staged file, round_check);
  review_work_1219/consensus_4.md (reviewer), consensus_4_lane.md (lane).
  THE RUNS (Ely's console, numbered as the 20:08 list):
  #1 control: byte-identical to G05 (sha256 0227117b6aa04c2b), so the
  console reproduces and the margin stays 0.05.
  States' median over G05 (geometric mean, last week at least 10):
  #2 0.5/0.2 h0 0.891, h3 0.736; #3 0.5/0.1 0.820, 0.614;
  #4 0.25/0.2 0.926, 0.773; #5 0.25/0.1 0.915, 1.016;
  #6 0.5/0.05 0.881, 1.123; #7 0.25/0.05 0.927, 1.459.
  h3 over G05, 10th-90th across states: #2 0.50-1.00, #3 0.30-0.96,
  #4 0.60-0.96, #5 0.67-1.90, #6 0.66-2.34, #7 0.85-2.49.
  #8 0/0.2 against G0 at h0: HI 0.750, GA 0.775, LA 0.894, SC 0.904,
  WA 0.931, FL 0.932, US 0.980 (the trend weight lowers h0 where the
  newest weeks slowed).
  The 0.05 trigger fired (#3's states' h0 0.920 of #2's), so the 20:08 rule
  would have put #6 and #7 in place of #2 and #4.
  CONSENSUS 4: (a) Groundhog clearances extended, agreed: --allow
  02,05,10,13,17,28,30,44,48,49,53 (AK, AR, DE, GA, IL, MS, MT, RI, TX, UT,
  WA), the consensus-1 reasoning (the UNREADABLE floor rejects the leading
  teams' own files there; without the clearance the pick falls back to
  the runs farther from them, Georgia G05 at 0.62 against 0.09-0.45). The
  1.5x limit, record and PAST/TOP checks still apply; each state is Ely's
  hand call by name. (b) Reviewer's counter, lane agrees: #6 and #7 are
  diagnostics; candidates are the screened six (G05 base, G025, #2-#5).
  The reason predates the runs: 0.05 is outside the screened widths, and
  the test written for it (h0 band width) measured the wrong thing; the
  results show it (h3 erratic, h0 not lower than #3's, most of its wins
  over #3 inside 0.05). The screened list also gives more targets; stated,
  not the reason. State targets under the per-horizon 1.5x limit:
  candidate list               consensus-1 clearances   extended
  20:08 rule (#6, #7 in)       180 (172 leaders-only)   184 (178)
  screened six                 189 (183)                192 (188)
  G05 alone                    142
  One tie: Alaska, where #3, #4 and #5 sit at 0.211 with identical
  medians; the lane lists the runs in the numbered order and gets #3, the
  reviewer got #4. Kept the numbered order (also for the 00:00 review).
  THE AGREED GROUNDHOG PLAN (pick6_10, margin 0.05, --out 56,72): picks,
  49 states + DC + US: G05 9, G025 4, #2 8, #3 13, #4 7, #5 10; US G05.
  192 state targets: h0 50, h1 49, h2 47, h3 46; partial AK h0-2, AZ
  h0-1, MA h0-1, WV h0; out WY, PR. Hawaii comes in via #2 (1.16, 1.29,
  1.17, 1.12 of the leading teams), its first in weeks: a hand call.
  Staged 2026-12-19-NAU_PyBNF-GroundHogCGR.csv sha256 d7f74a12c43f1869,
  4,508 rows, 51 locations. round_check: hub GREEN, population no flag,
  gate pass, red flag none, last week inside the h0 95% band 51 of 51, no
  hL median above a record, flat-or-higher FAILS in 47. US last week
  19,727; h0 26,828, h3 20,264 (1.03x), h3 97.5% 79,809.
  ORACLE: unchanged, the 20:00 interim (196 state targets, 172 leaders-
  only); no new Oracle runs.
  For Ely: flat-or-higher (lift for this round?); the hand clearances by
  name (Oracle AK, AR, DE, GA, IL, MS, MT, RI, UT; Groundhog the eleven
  above); Hawaii; the 0.05 margin; the member-table rule (drop only when
  apart from both the members and the leading teams); Oracle KS, ND, WV h3
  (optional). The 00:00 UTC review re-runs the pick on the field then.

- 2026-12-16 (20:08 UTC): ROUND 2026-12-19, EIGHT GROUNDHOG RUNS AGREED
  (consensus_2.md, consensus_3.md; a Groundhog console run takes seconds,
  Ely asked for one numbered list). Data, Wyoming set-aside and every other
  setting as G05; stage-matched / trend-matched donor weight:
  1. 0.5 / 0 (G05R, control: does the console reproduce G05? If not, the
     pick's margin is at least the largest per-location distance between
     the two files);
  2. 0.5 / 0.2 (G05T20); 3. 0.5 / 0.1 (G05T10); 4. 0.25 / 0.2 (G025T20);
     5. 0.25 / 0.1 (G025T10): candidates;
  6. 0.5 / 0.05 (G05T05), 7. 0.25 / 0.05 (G025T05): width not screened;
     candidates only if G05T10's states' h0 (geometric mean, last week at
     least 10) is at least 3% below G05T20's, they forecast every location
     G05 does, and their h0 95% band is at least 0.8x G05's; then they
     replace G05T20 and G025T20. Otherwise diagnostics;
  8. 0 / 0.2 (G0T20): diagnostic only, the trend weight's direction on this
     week's data (h0 against G0 in HI, GA, FL, LA).
  Candidates capped at 6, fixed before any result: G05 (base), G025 and
  four trend runs; G0 and G1 leave the pick. Margin 0.05 against G05 at
  every location. Ely sees the pick's state-target total beside G05 alone
  under the same limit (on the 19:32 field: G05 alone 142; G05 + G025 142
  at margin 0.05, 144 at 0.01); if the gain is small, both recommend G05
  alone. Model card: name both weights and say the pairing (and 0.05) was
  not back-tested.

- 2026-12-16 (19:56 UTC): ROUND 2026-12-19, INDEPENDENT REVIEW 1 AND
  THE CONSENSUS ROUND (Fable; field at 19:32 UTC, 13 teams, 3 of 10
  leading teams in, no NAU member in). Saved in the session scratchpad:
  review_work_1219/review_1.md, plan_1.csv, fix.md, consensus_1.md;
  staged_1/ candidates (Oracle sha256 57f99135..., Groundhog 10d294aa...,
  not hub-validated).
  - Reviewer's plan: Oracle 196 of 204 state targets (pick O05 / O1 / O0
    in 38 / 5 / 8; out WY, PR; h3 out in KS, MA, ND, WV); Groundhog 145
    (pick G05 / G025 / G1 in 26 / 21 / 3; h0 49, h1 39, h2 29, h3 28; out
    HI, WY, PR). The lane's plan on the same field was 148 / 127. Every
    difference came from four points below.
  - Data: the "reporting fell from 84% to 75%" compares a revised share
    with a first report (11-21 was first reported at 74.7%, later 83.0%);
    falls also in states reporting 85-96% (NJ, SC, WA, AL, TN, CT, IN).
    The US reads at or just past the top.
  - Blockers raised: flat-or-higher not lifted (fails every run but O0
    and G0, the two furthest from the field); mix.py drops locations on
    phase-check flags the leading teams' own files fail (Illinois floor
    794 against puca 744, EMBERS 669; Utah's anchor 205 x 5.59 = 1,146);
    the pick has no ceiling (Groundhog PR G0 3.95x the leaders at h3);
    member table and leading teams can point opposite ways; stage.py
    cannot build per-horizon or mixed plans.
  - Two slips by the reviewer, recorded as stated: it ran
    tools/positivity.py, which rewrote the packet's data/positivity.csv
    (the lane's copy is byte-identical: sha256 bd399d24..., cmp same); and
    a git log -1 showed it the lane's headline counts (148 / 127) before it
    derived its own.
  - Consensus (lane and reviewer; Ely's amended scope):
    1. Hand clearances, each Ely's call: Oracle AK, AR, DE, GA, IL, MS,
       MT, RI, UT; Groundhog AK, IL, UT, WA (the leading teams fail the
       same floor or anchor). The per-horizon limit still applies.
    2. Oracle DC and OR: no special leave-out; the limit decides (in under
       the either-reference rule, out under leaders-only: 8 targets).
    3. Per-horizon limit: the picked run within 1.5x either way of the
       reference; the leading teams' median alone where 5 or more are in
       for the location, either the leaders' or the field's where 3-4,
       the field's where fewer than 3. The final run prints the totals
       under leaders-only and under either.
    4. Horizons from h0 upward, no gaps.
    5. One new Groundhog run asked of Ely: stage-matched donor weight 0.5
       plus trend-matched donor weight 0.20, all else as G05 (G05T20).
       Optional second, only if time: trend 0.10 (G05T10). Withdrawn:
       stage 0.5 + aux 0.25 (worst Nov-Dec h0-h1 score in the base screen,
       0.6993 against 0.6385) and stage 1 + trend 0.20 (stage 1 raised
       h1-h3 today). Expect a few percent lower h0 in states past their
       top (HI, GA, FL, LA, WA type), higher at the top; not the US; untested
       with the stage weight. No Oracle run (a "Weeks to drop" 1 run would
       anchor on 12-05, above the leading teams).
    6. Tie margin (joint recommendation; changes the decided 0.01): keep
       the base run (O05, G05) unless another eligible run is nearer by
       more than 0.05; new runs enter only by that margin and the checks.
    7. Flat-or-higher: joint recommendation to lift it this round in
       every location, phase check reported beside it.
    8. Member table: joint recommendation to drop a location only when it
       is apart from both the members and the leading teams (changes the
       10-28 rule); a location submitted without h3 is "not compared";
       fewer than three members in, no comparison, fork commit not held.
    9. Agreed: WY, PR out in both; Oracle KS, MA, ND, WV h3 out; Groundhog
       HI out unless the new run comes inside the limit; US rows under the
       same rule; tool fixes (mix.py run/phase-check match and missing
       horizons, member_table.py reference-date guard, round_check's
       red flag with the floor of 10); the lane builds its own stager,
       hub-validates, and compares with staged_1.

- 2026-12-16 (19:33 UTC): ROUND 2026-12-19, INDEPENDENT FABLE REVIEW
  STARTED (Ely: "go ahead and perform independent reviews of the files.
  Based on what has been submitted so far by other teams, what horizons and
  what states we plan to submit ... save that review. Then we might do
  another smaller review once more teams get submitted later"). Packet:
  the seven runs, data, checks, tools, Decided; field 13 teams (3 of the
  10 leading teams in). The lane's plan on the same field (session
  scratchpad round-2026-12-19/lane_review.md, section 8): Oracle 148 state
  targets in 39 locations, Groundhog 127 in 45 (h0 45, h1 35, h2 23, h3
  24), both before Spencer's member table.

- 2026-12-16 (18:53 UTC): ROUND 2026-12-19, THE 0 RUNS AND GROUNDHOG 0.25.
  Oracle draw 0 sha256 665e4e7a..., Groundhog weight 0 44102a1d...,
  Groundhog weight 0.25 3f69e822.... Field 11 teams (2 of the 10 leading
  teams in). Spencer's red flag: none in any of the three.
  - Oracle 0 does not turn: US h3 31,642 (1.95x the field, highest of 11);
    states h3 typical 1.77x the field; New Mexico's h3 median above its
    record. Groundhog 0: US h3 41,941 (2.58x the field); five h3 medians
    above records. Groundhog 0.25: h0 higher than 0.5 (US 28,673 against
    26,828), h3 a little nearer the field (states typical 1.42x against
    1.50x), narrower upper tails.
  - Pick dry run (mix.py; each run's own phase-check flags and the record
    check make it ineligible at a location): Oracle 0.5 / 1 / 0 in 36 / 2 /
    6 locations, no eligible run in the eight unreadable states and Utah;
    Groundhog 0.5 / 0.25 / 1 / 0 in 26 / 18 / 3 / 1, none in AK, HI, IL,
    UT, WA. mix.py --members makes Spencer's member table a pick filter, so
    a location drops only where no run passes; final pick at about 17:30
    Arizona with the real members.

- 2026-12-16 (18:39 UTC): THIS SEASON'S RANKING AND A PER-LOCATION PICK
  (proposal). Ely: follow the leading models, "we're not a leading model
  ... our goal is just to try our best to save as many percentage points as
  possible as we get through the peak and all the way to the end of the
  season"; open to mixing the console runs across locations.
  - Every team's pairwise relative WIS (state cells, h0-h3, latest truth,
    targets to 12-05; score_field.py): rounds 11-14 on, 66 teams, Oracle
    0.554 (35th), Groundhog 0.603 (45th); season, 55 teams, Oracle 0.612
    (34th), Groundhog 0.633 (37th). Leading teams (rounds 11-14 on, hub
    ensembles set apart): NAU-ABERT 0.394, UMass-axial_r2, LUcompUncertLab-
    puca, UGA_flucast-Scenariocast, NAU-vulPES, Gatech-ensemble_prob,
    UMass-flusion, NU-EMBERS, PSI-PROF_MOA, Epistorm-Ensemble_Flu (0.461).
    Last two rounds, 8 of the 10 had merged by 17:31 Arizona.
  - Proposal (mix.py, for the independent review): per location, the run
    whose h0-h3 medians sit nearest the leading teams' median (3 or more in;
    else every other team's), whole locations, rows copied unchanged; the
    leave-outs and Spencer's checks then apply to the mixed file. Dry run
    with 2 leaders in: Oracle 0.5 in 40 locations, 1 in 13; Groundhog 0.5
    in 48, 1 in 5.

- 2026-12-16 (18:29 UTC): ROUND 2026-12-19, THE 1.0 FILES AND SPENCER'S
  CHECKS. Oracle draw 1 sha256 2ec654e8..., Groundhog weight 1 c1b8e64e...
  (Wyoming set aside as in the 0.5 runs). The field is now 9 teams (12
  files, 3 FluSight files set apart); the 0.5 figures are re-run against it.
  - Oracle 1 does not turn: US 20,967 / 23,454 / 23,510 / 21,286; field h3
    median 15,132, ours 1.41x, the highest of 10 (Oracle 0.5: 17,269,
    1.14x). States h3 typical 1.32x the field (0.5: 1.11x). The phase check
    flags the same 25 as 0.5. Oracle 0.5 stays the candidate.
  - Groundhog 1: h0 the same as 0.5 (US 26,955 against 26,828), higher at
    h1-h3 (US h3 26,016 against 20,264); states h3 typical 1.90x the field
    (0.5: 1.54x), above every team in 32 of 52 (0.5: 20). Groundhog 0.5
    stays the candidate. Lower weights are the direction that lowers h1-h3;
    0.25 was not in the base screen (only 0.5 and 1 were).
  - Spencer's red flag (h3 97.5% over the last week above 30x, last week at
    least 10): none in any of the four files. Wyoming's 230 (32.9x the
    reported 7) is excluded by the at-least-10 condition, and Wyoming is on
    the leave-out list.
  - Spencer's member table cannot run yet: no NAU member is in for 12-19
    (last two rounds they merged 16:00-18:00 Arizona on the Wednesday). Run
    on round 12-12 with all five members in, the submitted Oracle would have
    been apart in 26 of 47 locations (typical 1.47x the members); it did not
    run that night because the members merged after the review. From this
    round it runs as late as the deadline allows, before the fork commit.
  - Member table estimate for the Groundhog 0.5 (phase-check passes, whole
    locations): last round the members' h3 median sat 1.14x the full field
    and 1.29x the early teams; with members at field x 1.00 / 1.14 / 1.29,
    15 / 27 / 32 states pass (60 / 108 / 128 targets); Groundhog 1: 2 / 6 /
    19. The Groundhog needs about 145 a round to end the season at 75%.

- 2026-12-16 (18:02 UTC): ROUND 2026-12-19, THE 0.5 FILES (Ely's console,
  data through 12-12; Wyoming's 12-12 week set aside in both runs, the app's
  recommendation: "7 after 38", collapsed, both models from 12-05).
  Oracle draw 0.5 sha256 5d78ded7..., Groundhog weight 0.5 0227117b...;
  4,876 rows, 53 locations each. The lane's read (step 1) is in the session
  scratchpad (round-2026-12-19/lane_review.md); the independent Fable review
  follows at 19:00 UTC (Ely: "we'll have an independent Fable review this
  around noon").
  - Oracle 0.5: US 20,518 / 21,661 / 20,343 / 17,269, a turn at h1; the
    field so far (7 teams) 20,208 / 19,897 / 19,505 / 17,389. Gate PASS; no
    record; Wyoming's red flag (32.9x) is against the reported 7 (about 6x
    against 38). Flat or higher fails in 47 of 53; the phase check flags 25
    (8 unreadable by reporting, 8 hand checks, 8 run-up turns, Utah).
  - Ely, on the flat-or-higher rule: "The rule is written for rising. We
    could possibly be at the peak." The decision on lifting it for this
    round comes with the joint recommendation.
  - Groundhog 0.5: h0 1.2-1.5x the last week in nearly every state (US
    26,828, 1.36x); above every team in 28 (h0) to 38 (h1) of 52; the stage
    weight does not fix the level.

- 2026-12-16 (17:26 UTC): ROUND 2026-12-19, THE DATA THROUGH 12-12 (hub
  61f52875, released 17:22 UTC). Files in the session scratchpad
  (round-2026-12-19/: turnwatch.txt, reporting.txt, rescore.txt,
  weight_score.py).
  - US: first report 19,727 at 75.3% of hospitals reporting; 12-05's first
    report was 21,665 at 75.0% (since revised to 23,715 at 84.2%). First
    report to first report 0.91, the first fall this season; at 12-05's
    revision (x1.095) 12-12 would settle near 21,600, still below 12-05.
    Turn watch: past_call "not established" (one falling week; reporting
    not held); the analogue table puts PAST at 0.91 raw, 0.82 adjusted for
    reporting, 0.91 revised. National positivity stale (latest 12-05).
  - States: "likely past peak" SC, WA, HI; "possibly past (one reading)"
    PA, IL, FL, TN, AL, LA; "past? check reporting" TX, CA, GA, KY, MS, NV,
    OR, RI, DE, AK (counts fell with reporting). Still rising: ME, NM, SD,
    ND, NE, ID; Ohio slowing (1.45 to 0.94 first to first).
  - The 12-11 triggers: S05. US first report 19,727 (at or below about
    23,400) with TX (1.17 to 0.87), OH (1.45 to 0.94) and IL (1.71 to 0.49)
    slowing; first-report growth 0.91, not 1.3 or more; S1 less O does not
    cross zero.
  - Re-score with 12-05 revised and 12-12 added (rounds 11-14, 11-21,
    11-28, 12-12; 612 state cells; relWIS, first reading): O 0.729, S05
    0.578, S1 0.605, ensemble 0.504; h2-h3 O 0.822, S05 0.552, S1 0.605;
    target week 12-12 O 1.529, S05 0.827, S1 1.013, ensemble 0.768. S05
    less O -0.151 [target-week bootstrap 90%: -0.398, +0.002], S1 less O
    -0.124 [-0.292, -0.005]; revised reading the same order (S05 -0.130,
    S1 -0.111). S05 beats O at h2-h3 in 48 of 51 states; at h0 it is a
    little worse in the earlier rounds.
  - Weight files on target week 12-12 (one week; a first reading, not
    evidence against the back-test of 12-13): round 12-12 at h0, w 0.25
    1.698, w 0.75 1.351, w 1.00 1.236, ensemble 1.534; round 11-28 at h2,
    w 0.25 1.364, w 0.50 0.959, ensemble 0.622 (revised: 1.105, 0.805,
    0.547). Hawaii at 0.75 (12-12 h0): WIS 2.6 against 2.8 at 0.25.
  - Asked of Ely: Oracle stage-matched donor draw 0.5 first (then 1 and 0
    for the review); Groundhog weight 1, 0.5, 0.

- 2026-12-16 (17:07 UTC): ROUND 2026-12-19, BEFORE THE DATA. The hub's
  target data was still the 12-09 update at 17:04 UTC (the last three
  landed 16:45-17:20 UTC). Ready in the session scratchpad: the revision
  table rebuilt from the hub's target-data history (matches the 12-09 table
  in all 583 location-weeks) and the O / S05 / S1 re-score generalized to
  any truth file and rounds (reproduces the 12-09 numbers exactly; adds a
  target-week bootstrap of S05-O and S1-O). Coverage through round 12-12
  (coverage.py on hub main dd55db8e): Oracle 1,980 of 2,040 (97.1%), 163 of
  204 a round to end at 85%; Groundhog 1,726 of 2,040 (84.6%), 174 of 204 a
  round. Positivity refreshed: national 17.3% to 16.1% in the week ending
  12-05, the week after Thanksgiving week (a holiday week; not read as a
  turn); state data to 12-12, 28 states under 100 tests that week.
  Correction: the console reads the hub's target data (app/core/data.py,
  pull_hub), so the 12-19 runs wait for this week's data; the 17:00 UTC
  message that the draw-1 run could start before it was wrong. Runs asked
  of Ely once the data is in: Oracle stage-matched donor draw 1, 0.5 and 0
  (weight 0.25, narrowing 0.7, tail cap 10 shrink, as 12-12); Groundhog
  stage-matched donor weight 1, 0.5 and 0 (else as 12-12).

- 2026-12-13 (20:18 UTC): FILTER WEIGHT AFTER THE PEAK: FAILS
  (submission-weight-phase-2026-12, plan frozen fb47f3a after two
  revisions from its Opus review; results checked by a separate Opus
  reviewer with its own code, every number reproduced). On the weight
  screen's cells (2023-24 to 2025-26), by each state's own peak, w 0.75
  (narrowing 1) less live w 0.25: peak to 3 weeks after +0.119 [+0.059,
  +0.184] (December to February +0.132), 4+ weeks after +0.110, run-up
  +0.067; worse in every phase pooled (3-4 weeks before the peak within
  noise); after the peak and in the run-up worse in all three seasons;
  w 1 and w 0.5 worse too. The turn watch's rule finds the weeks after a
  peak (precision 0.957 in December to February, recall 0.37) but w 0.75
  loses on them, +0.184 [+0.091, +0.278], 95% coverage 0.871 against
  0.902: pass items 1, 2, 3, 5 fail. Recommendation: the Oracle stays at
  w 0.25 everywhere. Lesson for this lane: the 12-05 reading (against the
  US peak) already said this; it should have been checked before the
  experiment was proposed. Left: this season's own test, round 12-12's
  0.25 / 0.75 / 1.00 files scored by state phase as truth arrives
  (from 12-16).

- 2026-12-13 (19:56 UTC): FILTER WEIGHT AFTER THE PEAK, BACK-TEST STARTED
  (Ely's observation that more filter weight looked better right after the
  peak; proposed 12-12 when Ely asked for weekend experiments). Plan:
  submission-weight-phase-2026-12/PREREG.txt, under independent review
  (Opus, per the interim rule) before it is frozen; nothing scored yet.
  Uses the weight screen's stored cells (three seasons, 21 arms), phases by
  each state's settled peak, and a real-time rule (the turn watch's table
  plus two falling first reports, from the hub's weekly vintages). If it
  passes, the rule ships w 0.75 rows for the states it picks from round
  2026-12-26; Ely decides.

- 2026-12-12 (01:34 UTC): CONSOLE ON MAIN CHECKED (Ely ran it after the
  PR #55 merge, on round 2026-12-12's data and settings: weight 0.25,
  narrowing 0.7, tail cap 10 shrink). Stage-matched donor draw 0:
  byte-identical to round 12-12's shipped-run 0.25 file (sha256
  70c83a55..., 4,876 rows, 53 locations). Draw 1: all 4,876 values equal
  the Model lane's tracked S1 for 12-12 (sha256 f262f05a...). The console
  is ready for the 12-16 runs.

- 2026-12-12 (00:34 UTC): POSITIVITY CHECK FIXED AFTER ITS REVIEW (Fable,
  independent; scripts in the session scratchpad). Changes: (1) positivity
  never makes a past-peak call; it adds "(positivity confirms)" to "likely
  past peak" and "(positivity agrees)" to "possibly past (one reading)"
  from two falling admission weeks; the table rule stands. (2) A two-week
  fall counts only if it exceeds twice its binomial standard error: Texas
  (18.9, 18.5, 18.2 on about 170 tests) and California no longer read as
  falling; Georgia (23.3, 15.9, 8.8) still does. (3) Suppressed positive
  counts and weeks with no test count are not read (Louisiana's 0.34,
  Tennessee's 3.18 and Ohio's 2.41 were artifacts; NM, RI, MT, AK, NE, ID
  and PR read "rising or flat" with no data). (4) A positivity lag reads
  "stale". (5) Holiday weeks run to Jan 17 (8 of 17 pre-peak state
  firings were in the week ending 2025-01-11). (6) Docstrings corrected:
  of 104 state-seasons 56 have no readable run; of the 43 that fell two
  weeks at some point, 13 first fell 3-15 weeks before the peak, so
  "almost never before" was wrong; the national false-alarm count names
  the seasons left out. Re-run on round 12-12's data: every other column
  and every past_call identical to the committed run.

- 2026-12-12 (00:34 UTC): PR #55 (dev to main, the stage-matched donor
  draw) MERGED as 05c239a (merge commit, the repo's convention); main's
  tree is identical to dev's. CI on main: all 9 jobs passed (tests on
  Linux and Windows, 3.11 and 3.12; installs on macOS and Windows).

- 2026-12-11 (21:43 UTC): ROUND 2026-11-28'S 0.5 FILE SCORED (Ely
  uploaded it from run 20261125T221251-f9f105; sha256 0b46d3b7...,
  verified). States + DC, relWIS against FluSight-baseline, h0-h1 (102
  cells; h2-h3 not yet reported): 0.25 (the shipped run, from the stage
  tracking's O) 0.507, 0.5 0.504, S05 0.517, S1 0.501, ensemble 0.469 as
  reported; revision-scaled 0.517 / 0.528 / 0.545 / 0.523 / 0.496. 0.5
  better than 0.25 in 16 of 51 states. The US: every source ran low at h0
  and h1 (truth 19,216 and 21,665 first report; medians 15,221-16,637 at
  h0). The US medians for 12-12 (h2) and 12-19 (h3): 0.25 26,537 / 34,136;
  0.5 21,731 / 25,874; S05 20,062 / 20,606; S1 22,328 / 25,048; ensemble
  21,544 / 24,230. Scored again on 12-16 and 12-23.

- 2026-12-11 (21:36 UTC): THE STAGE WEIGHT THIS SEASON, FOR ROUND
  2026-12-19: JOINT RECOMMENDATION S1 (Model lane's stage tracking, dev
  b77c27a; re-scored here and by an independent Fable review, which saw
  neither this lane's read nor these notes).
  - Rebuilds: rounds 11-14, 11-21, 11-28 and 12-12, O equal to each run's
    own Oracle file in all 4,876 rows; re-scored here, the Model lane's
    table reproduced exactly.
  - This season, states + DC, relWIS (O / S05 / S1 / ensemble): as
    reported, all 459 cells 0.599 / 0.531 / 0.537 / 0.464 (h2-h3 0.658 /
    0.513 / 0.536 / 0.442; h0-h1 0.545 / 0.547 / 0.538 / 0.484). With the
    newest weeks revision-scaled (this lane: each state's median one-week
    revision; review: its first-to-final ratio, US 12-05 x1.079): all
    0.587 / 0.542 / 0.541 / 0.479 (lane), 0.562 / 0.530 / 0.524 / 0.467
    (review). Less O, state bootstrap (review): S05 -0.031 [-0.081,
    +0.003], S1 -0.038 [-0.075, -0.012] scaled. S1's gain survives the
    revision, S05's does not; the gain is all h2-h3 and came from slower
    growth (h3 medians against scaled truth: O 1.10x, S1 0.88x, S05 0.77x,
    ensemble 0.80x), not from a turn: no turn has happened yet.
  - Past seasons by weeks to the US peak (review, all 17,466 cells): -8..-4
    S05 +0.003, S1 -0.002; -3..-1 S05 +0.035, S1 +0.011; 0..+2 S05 -0.193,
    S1 -0.121. Round 12-19 likely sits 1-3 weeks before the US peak (US
    like-for-like growth 1.21 two weeks running; past peaks after the
    holidays): S05's cost band, where S1 costs about a third as much.
  - Round 12-12 shapes against the scaled last count (US 23,382): S05 1.01,
    1.11, 1.09, 0.95 (h3 below the last count in 31 of 51 states, incl.
    Ohio, Indiana, Tennessee, Texas, all still growing): implausible as a
    median; S1 1.04, 1.23, 1.32, 1.27, close to the ensemble (1.08, 1.18,
    1.25, 1.14).
  - Recommendation: round 12-19's Oracle with the stage weight at sd 1
    (S1), a judgment outside the level screen's frozen rule (which kept O);
    O is the fallback. Run both on 12-16 and choose with the new data. Move
    to S05 if the US first report for 12-12 is at or below about 23,400
    with Texas, Ohio and Illinois slowing; stay with O if first-report
    growth is 1.3 or more, or if the re-score with 12-05 revised and 12-12
    added puts S1 less O across zero. Needs the stage weight on main
    before the run (a dev-to-main pull request by the Model lane, at Ely's
    request). Ely decides.

- 2026-12-11 (21:23 UTC): SENT TO THE MODEL LANE (Ely): the shipped
  Oracle run folders of rounds 11-14 (20261112T081320-cf3385, ec45db1c...),
  11-21 (20261118T122436-8089f5, 833200f2...), 11-28
  (20261125T205457-e27e6e, 1b78d77f...) and 12-12 (20261209T140233-1e1141)
  for the stage-tracking inbox, with a hand run of track.ps1 asked for
  before round 12-19's deadline (S05 and S1 beside O and the ensemble on
  the reported weeks; round 12-12's S05 medians, 97.5% and turns); and the
  requests of 12-08 (width), 12-09 (the Groundhog's h2-h3) and 12-11 (S05
  in shadow, the oracle.py docstring). Round 12-05's run folder no longer
  exists on the laptop. Round 11-28's 0.5 run is 20261125T221251-f9f105
  (0b46d3b7...), its Oracle file to be uploaded here for the prospective
  scoring.

- 2026-12-11 (20:56 UTC): WHY THE ORACLE DOES NOT PEAK WHEN THE FIELD DOES
  (Ely: the ensemble and many teams begin to peak this week, ours do not;
  "this may be a model problem"). This lane's analysis and an independent
  Fable check (code, round files and stored arms; it did not see this
  lane's read); scratchpad hump/.
  - Round 12-12 (all 93 hub files, cdcepi main 79f19142): the ensemble's
    median rises then falls inside h0-h3 in 32-36 of 52 states (peak at h2
    in 28; shallow: h3/h2 0.95, 7 states fall more than 10%); the median
    team turns in 43% of states, about 10 teams never turn. Ours: the
    submitted Oracle 0 of 46, the 0.25 run 1 of 52, 0.75 4-5, 1.00 none
    (its 22 falls are straight-line declines), the Groundhog 0. Against the
    ensemble our level agrees at h0 (O25 1.00x) and diverges by h3 (1.62x).
  - The mechanism (flubnf/oracle.py; both reviews): the submitted median
    takes the filter's first-week growth (lam_T) and holds it for weeks 2-4,
    blended at w 0.25 with donor growth from weeks within two epiweeks of
    the same calendar week (SHIPPED_STAGE_SD 0). The filter's own path o_h
    is divided out at every weight (F_h = exp(P_h - o_h)). In mid-December
    2023-24, 2024-25 and 2025-26 were in their run-up and this season is
    3-5 weeks ahead of them, so the donors rise and the median cannot turn
    inside the window; at w 1 it is a straight line in log. The docstring's
    "G_k = G_T for all k gives F = 1" does not match the code (review).
  - Past seasons (stored arms, states, post hoc): where the ensemble's
    median turned and the Oracle's did not (353 location-weeks; the review's
    stricter cut 193), the truth turned in about a third, fell from h0 in a
    third, kept rising in a third. Overall the two are level (h2-h3 L 0.922,
    ENS 0.875; the review's bootstrap cannot separate them). By phase: 3+
    weeks before the peak the Oracle was right (truth still rising; L 0.781
    against 0.866); at the peak week and just after it loses badly (review,
    log WIS d 0..+1: ENS 1.144, L 1.422, S05 0.890).
  - Stage-matched donors (S05, the level screen's arm) on the same cells:
    h2-h3 0.752 (review's cut 0.697), better than both; all common
    location-weeks h2-h3 L 0.640, S05 0.591, ENS 0.682 (log WIS S05 less L
    -0.053 to -0.024). S05 fixes the level and the upper range more than the
    shape. Not supported: a heavier weight (cannot turn; the 1.00 run
    undershoots) or restoring the filter's own path (the filter alone
    scores worst, 1.333).
  - Joint reading: a model problem, structural and narrow: the Oracle cannot
    turn before the calendar does, and the cost falls at the peak week and
    just after, which is where the East and South are. Caveats: S05 was
    chosen on these three seasons; 2022-23, the one past season ahead of the
    calendar, is not among them; the phase is known only afterwards.
  - Recommendation: run S05 in shadow from round 12-12 (the stage tracking
    rebuilds it once the round's run folder is on the PC) and score it as
    the next settled weeks arrive; whether S05 ships for round 12-19 (due
    12-16) is Ely's call, with the full review first. The review leans to
    two or three settled weeks before shipping; this lane notes that the
    gain is concentrated in exactly the coming peak weeks. Expect the
    Oracle's h2-h3 to score poorly if the field's peak is real.

- 2026-12-09 (22:40 UTC): ROUND 2026-12-12 COMMITTED TO THE FORK, FOR
  ELY'S PULL REQUEST (hub README: files by 11 PM ET). elyfmiller/
  flusight-forecast-hub FluBNF_submission at 8658f75c, one commit on
  cdcepi main 73120d82 (a fast-forward), as Ely, no trailers.
  - Oracle 53a7c5f8... (47 locations, 4,324 rows): the weight 0.25 run
    (70c83a55...) without ID, LA, PR, UT (reporting collapses), TN (h3
    median 1.70x its record, 2.35x the field; 97.5% 5.0x the record) and MS
    (flat counts at 65% reporting; 1.29x the record); Hawaii's 92 rows from
    the weight 0.75 run (3776a940...; 32, 27, 23, 19 against 81, 65, 53, 41).
  - Groundhog 9d2fa3b7... (21 locations, 966 rows): horizons 0-1 only, in
    AZ, WY, SD, IN, IL, OH, NM, CO, AR, RI, TN, VT, MT, IA, WV, MN, KS, KY,
    WI, MO, AK (first-report growth >= 1.3, reporting held); no US row.
  - Checks on the committed files: hub check GREEN, no population flag,
    gate PASS, red flag none (Oracle h3 97.5% at most 10.0x the last week;
    Groundhog h1 at most 4.8x), last week inside the h0 band (47 of 47, 21
    of 21); flat or higher fails only Hawaii, by design (falling; passes
    the phase check). Member table not run: no other NAU team's file for
    12-12 in cdcepi main or open pull requests at review time.
  - Ely opened cdcepi/FluSight-forecast-hub pull request #4361 ("NAU_PyBNF
    forecast 2026-12-12 (EW49)", head 8658f75c). The hub's validation
    (run 48422920914) succeeded in about 4 minutes: "All validation checks
    passed" for both files (read from the public pages; gh api is not
    enabled for cdcepi in this session).
  - Review: this lane's read (round-2026-12-12/lane_review.md, scratchpad),
    an independent Fable review (files, data, checks; not the lane's
    notes), joint recommendation; Ely chose option B (the joint 46 plus
    Hawaii at 0.75). Field at review: 47 teams; US h0 median 25,229, h3
    25,930; the Oracle's US h3 47,267 (1.82x, 39th of 41).
  - Weight options (Ely ran 0.25, 0.75, 1.00 for all locations): 0.25 kept
    on the past-season evidence (0.75 worse in every season, +0.123; heavier
    weights worse still the week before and of a peak). Mix and match (a
    heavier-weight row where 0.25 looks too high), back-tested post hoc on
    the weight screen's stored arms by this lane and reproduced
    independently by Fable: in the 96 past location-weeks where 0.25's h3
    median overshot the record to date, relWIS 0.863 (0.25), 1.606 (0.75),
    2.652 (1.00), 1.153 (filter alone), 0.25 best in every season; where the
    data fell two weeks and 0.25 still rose (16), 0.578 / 0.679 / 0.748 /
    0.669. A whole file mixed on the first set scores worse (0.703 at 0.75,
    0.748 at 1.00, 0.684 F) than unmixed (0.671); leaving those cells out
    scores better (0.663). Hawaii at 0.75 is a one-state exception (Ely),
    to be scored with the 0.75 and 1.00 files as the truth comes in.
  - Time-of-season rules (Ely: some locations may fail flat or higher at
    this time of season; red flags should depend on it): proposal and
    check in round-2026-12-12/PROPOSITIONS.md and phase_check.py
    (scratchpad), reviewed by Fable twice; reported beside the standing
    rule this round. Past state-weeks Nov-Jan: four weeks on, the count was
    below the last week in 20% of run-up weeks, about 53% near the top, 80%
    past the peak. Coverage (75% evaluation rule): Oracle 96.9% of the
    season's state targets with this round, Groundhog 84.6%; if CDC scores
    from 11-21 only, the Groundhog would sit near 64%, so thin Groundhog
    rounds cannot continue.

- 2026-12-09 (19:08 UTC): ROUND 2026-12-12, THE TURN WATCH ON THE DATA
  THROUGH 12-05 (hub a55e0bf8, released about 16:45 UTC; Ely asked for where
  the data sit in the uncertain window). Method written and reviewed before the
  release (independent Opus; Fable was at its limit until 19:00 UTC); output
  checked by an independent Opus read and an independent Fable read (neither
  saw this lane's read); every number re-computed by both from the raw files.
  Tool: submission-tools/turnwatch.py (README step 1).
  - Revisions this season (hub releases since 9-30): US first reports rise
    4-9% a week later and 7-11% in all; states' median 1-6%, the top tenth
    10-29%, almost never down. Illinois' first reports run about 0.6 of the
    final (median one-week ratio 1.73); Oregon and Kentucky 1.2. Utah, South
    Dakota, West Virginia, Wisconsin and Wyoming were never revised.
  - US: still rising, not past. First report to first report 1.23, 1.19,
    1.31, 1.21: no slowdown; 21,665 likely settles near 23,200-24,000.
    Level 0.63 of the median past peak. Past US peaks came without a prior
    slowdown in 2022-23 and 2023-24, and three of four seasons peaked or had
    a major high between 12-30 and 01-04, which is h2-h3 this round.
  - At or near the top (the Oracle's risk zone this round): the East
    slowed like for like (VA 1.64 -> 1.10, NC 1.59 -> 1.09, NY 1.49 -> 1.11,
    PA 1.45 -> 1.07; also NJ, MD, SC, GA, MS, WA). California and Florida,
    flat for weeks, picked up (1.17, 1.11 first to first). TX, TN and AL
    still grow but sit at 0.86-0.98 of their median past peak.
  - Run-up: IL, OH, IN, MN, IA, WI, MO, KS, CO, AZ, NM, AR, KY, MI and the
    small Plains and Mountain states.
  - Past: Hawaii plausibly (four falls since 10-17, 68% reporting; not in
    the Oracle file). Delaware one falling week only.
  - Unreadable: Utah (180 -> 44 at 49% reporting; never revised this season,
    so it may stand), Idaho, Puerto Rico (9%), Louisiana (59%), Nevada,
    Oregon, DC.
  - The analogue odds: in the first December week of the past four seasons a
    peak 1-2 weeks ahead happened only in 2022-23 (12 of 52 states, 0 of 156
    otherwise), so the tool's 15 early-peak flags read "if 2022-like"; its
    December skill is +0.32 pooled.
  - For tonight's review: the Oracle's 12-12/12-19 medians and upper
    quantiles in the risk-zone states against growth of 1.1 or less (last
    round its h3 97.5% was 2-3.4x the ensemble's there: MS 3,200 against
    933, SC 3,824 against 1,532; US 120,435 against 62,271); h0 should sit
    above the first-report counts (scored on revised values); Illinois'
    upper tail (963 already above last round's h0 97.5%, 894); no fit from
    UT, ID or PR's collapse; no location reliably past, so nothing here
    supports a filter-only choice.

- 2026-12-08 (16:08 UTC): THE ORACLE'S TURN AGAINST FLUSIGHT-ENSEMBLE,
  2023-24 TO 2025-26 (Ely: "go ahead with the ensemble turn comparison",
  with the plan and the execution each reviewed independently by Fable).
  Folder: docs/team/submission-turn-vs-ensemble-2026-12/ (README has the
  tables).
  - Process: plan written, reviewed by an independent Fable reviewer in two
    structural passes (no score computed), revised, frozen in 8512d99
    (PLAN.txt sha256 f77c8ad9...) before any ensemble score. Scored here
    and, separately, by a second Fable reviewer from the plan and data
    alone: every figure both reported is equal. The post hoc WIS split
    was computed by both too, with the same result.
  - Result: PARTIAL. At and after each state's peak, L (the live Oracle
    replay) scores worse than FluSight-ensemble at h2 and h3 in every
    season (AT h3 1.119 against 0.779, +0.339 [+0.201, +0.466]; AFTER h3
    0.493 against 0.437, +0.056 [+0.016, +0.105]; worse in 41 of 52
    jurisdictions after the peak). Its level is not consistently higher
    (MIXED): above the ensemble's in 2023-24, below it after the peak in
    2024-25 and 2025-26. The ensemble overshoots after the peak too
    (SHARED: AFTER h3 level 1.22, 1.40, 1.51). The Oracle turns a little
    later: its h3 median is still above its h0 median in 45% of states at
    the peak week against 33%, and in 22% against 15% a week later.
  - Before the peak the order reverses: in the run-up L is better and
    higher at h2 and h3 in every season (h3 0.672 against 0.852); both run
    low there, the ensemble lower. Whole season: L 0.671, ENS 0.694.
  - Post hoc, why: width. L's 95% intervals are 1.3 to 2.6 times as wide
    as the ensemble's. Dispersion is most of the gap at the peak (h3 0.592
    against 0.325) and more than all of it after the peak, where L
    overpredicts less (0.181 against 0.215). The same width cuts
    underprediction before the peak.
  - Joint reading: on Bill's note, overshooting medians after the peak
    are shared; the Oracle's own traits are a wider upper range and a turn
    about a week later, which helped in the run-up and cost in the rounds
    whose four weeks straddle the peak (largest gap: d -1, h3, 1.469
    against 0.998). Evening out the weight does not help (w 0.5 is worse
    at and after the peak). Round 12-12: no change (Decided 12-05); the
    review reads the h2-h3 upper ranges where counts have flattened. For
    the Model lane's turn work: whether the stage weight or the donor
    weighting narrows the upper range near the peak without losing the
    run-up.

- 2026-12-08 (02:21 UTC): THE SEEDING SCREEN'S RANGE ENDS, SCORED HERE AND
  BY THE INDEPENDENT REVIEWER: NOTHING CHANGES (Model lane, dev 0f542897;
  model.md Now and For other lanes, 12-08 01:20 UTC).
  - Reproduced with this lane's tools (score_arms.py, agg.py,
    rule_seeding.py): every figure in report.txt to the fourth decimal (all
    six arms; windows A, B and early; natural and log; by season; coverage;
    S). PREREG.txt sha256 OK. L's and U's quantiles equal the 12-01 records
    row for row (P 401,856 rows, S 38,272), and P's L equals the weight
    screen's w0.25-k0.7, so the 12-03 re-scoring stands. The rule: (a)
    fails (+0.0098 [-0.0072, +0.0285]), (b) and (c) pass: attack rate 0.18,
    s0 0.85.
  - Range ends less L, P, window A, natural: A10 +0.0173 [-0.0090,
    +0.0462], A26 -0.0054 [-0.0219, +0.0091], S70 -0.0034 [-0.0072,
    +0.0002] (log -0.0051 [-0.0099, -0.0008]), S95 +0.0004 [-0.0034,
    +0.0042].
  - Joint reading (this lane's read written first, then the independent
    reviewer on the files and data alone; the reviewer's figures below
    re-computed here, except its Bonferroni interval):
    - The attack rate is a small level dial: a lower value gives higher,
      wider forecasts (h3 median sums against L: U 1.055, A10 1.082, A26
      0.949). Its sign turns with the season (U - L +0.031, -0.010,
      +0.027), and with three seasons the season is the real unit. Test
      (a)'s interval is wider than its margin, so "fails" means "not shown
      no worse", not "0.18 is better".
    - Post hoc, by phase: the effect sits at the turn. With the reference
      date within a week of the US peak (as the 12-05 note; L 0.8441, h3
      median 1.36x the truth), A26 scores -0.0483 [-0.0910, -0.0035] (h3
      1.28x), U +0.061, A10 +0.096; in the run-up A26 is worse, +0.0154
      [+0.0072, +0.0234]. Concentrated: the five holiday weeks 12-27 to
      01-11 carry more than U's whole difference (+0.0116 of +0.0098), and
      Texas is 47% of A26's gain. Not a lever: real time cannot tell the
      run-up from the turn (12-05), and the stage weight already tracked
      beside the Oracle (S05) cut the peak's h3 to 1.11x in its screen.
    - s0 is close to inert (medians move under 0.5%). S70's log interval
      is the only window-A interval of ten that excludes zero; at a
      Bonferroni 99.5% level it is [-0.0117, +0.0012] (reviewer, post
      hoc), and its log difference changes sign by season (+0.0051,
      -0.0060, -0.0130; natural -0.0007, -0.0009, -0.0086). No change, no
      follow-up on s0 alone.
    - On "a later and larger peak than the ensemble" (12-05): seeding is
      neither the cause nor the lever. At as-of 11-21 the whole attack-rate
      range moves the h3 state-median sum by -6% to +8%, s0 by under 0.5%.
      In the record, the live arm's h3 runs LOW before the peaks (sum of
      medians over truth 0.50-0.52) and HIGH 1-4 weeks after them (1.35)
      (reviewer, by each state's own peak; by the US peak here, median
      ratios 0.48 in the run-up and 1.36 at the turn).
      So the risk is in states whose data have turned; the past overshoot
      weeks were reference dates in late December and early January.
  - For round 12-12: no change (attack rate 0.18, s0 0.85; the Oracle as
    shipped, Decided 12-05). The review reads h2-h3 in states whose counts
    have turned.
  - Possible follow-ups, for Ely to choose: (1) a noise floor, an L
    replicate with another seed on the weeks near each peak (about 12 per
    season, on the PC), since no screen yet knows how much replay noise
    alone moves relWIS; (2) the Oracle's turn against FluSight-ensemble's
    in the past seasons (reference dates 2 weeks before to 4 after the
    peak, h2-h3 bias and WIS), from stored arms and hub files, which this
    lane could do without new replays.
  - Also: step 7 of the round in submission-tools/README.md (7537425):
    copy the Oracle's run folder to the PC's stage-tracking inbox (the
    Model lane's request of 12-05 05:15 UTC, not answered until now). Round
    11-28's 0.5 file (0b46d3b7) is only on Ely's laptop since the container
    reset; it is needed again for the prospective scoring.

- 2026-12-05 (02:02 UTC): HOW TO ADDRESS THE OVERSHOOT AT THE TURN (Ely,
  relayed: "can you ask how we can address this?"). Tested here first, on
  the weight screen's stored arms (post hoc, no new replays): a
  turn-triggered blend, 0.25 normally and a heavier weight (w 0.5 k 0.8,
  w 0.75, w 1 or the filter alone) in cells where the filter's own median
  path falls by h3 (or ends below the last week). It does not work: every
  variant is worse over the three seasons, +0.029 to +0.127 [all
  intervals above 0], in every season. The filter calls a turn far too
  often (in 25% of cells before the US peak, 70% at it, 96% after);
  switching to the filter alone gains a little at the peak (0.820 against
  0.844) and loses before (0.711 against 0.657) and after (0.697 against
  0.570). The 10-24 width screen's per-week growth cap (G) was already
  worse than the clip at every level. What is left is the donor paths
  themselves (For other lanes, 12-02 and 12-05): weight donor weeks by
  where they sat in their own season (level against the season's
  expected total or peak) so that near a high level the paths bend. It
  needs code in the donor bank and the kept filter samples on the PC, so
  it is the Model lane's; this lane cannot test it here.
  Recommendation for round 12-12: the Oracle stays at 0.25 (nothing tested
  beats it, at the peak or overall); the Groundhog keeps h0-h1 unless its
  screen lands; the review's leave-outs handle states far above their
  records and the field; and the 11-28 0.25 and 0.5 files are scored as
  their truth arrives.

- 2026-12-05 (01:58 UTC): "A LATER AND LARGER PEAK THAN THE ENSEMBLE":
  WHAT THE PAST SEASONS SAY ABOUT EVENING OUT THE BLEND. Bill Hlavacek, on
  the CDC thread "FluSight Forecasts for 12/5/2026" (relayed by Ely
  through another session): "It looks like we are predicting a later &
  larger peak than the ensemble model." Ely: think about evening out the
  Groundhog and mechanistic parts next week; factor it into the tests.
  - This round, US medians h0..h3: FluSight-ensemble 22,444, 25,999,
    29,288, 30,218 (bending at h2-h3); the Oracle at 0.25: 21,062, 27,528,
    35,535, 43,851 (about 1.25x a week throughout); the Groundhog 24,887,
    35,844 (h0-h1 only).
  - The weight screen's stored arms (2023-24 to 2025-26; state cells; this
    lane's reading, post hoc, not a test), by phase against the US peak
    week, relWIS against FluSight-baseline: at the peak (1 week before to 1
    after) w 0.25 0.844, w 0.375 0.905, w 0.5 0.98-0.99, w 0.75 1.185, the
    filter alone 1.046; in the run-up 0.654 against 0.657 (w 0.5 k 0.8);
    in the decline 0.596 against 0.641. Over the run-up and peak, w 0.5 is
    worse in every season (0.654/0.739, 0.854/0.895, 0.670/0.742) and at
    every horizon (h3 0.733/0.827).
  - Direction (median of forecast median over truth): before the peak
    every arm runs LOW (0.66-0.77); around the peak the medians centre
    (0.99, 1.00), but their h3 runs HIGH: 1.35 at 0.25 and 1.47 at 0.5,
    against 0.94 for the filter alone. So the overshoot at the turn comes
    from the donor paths, and a weight of 0.5 does not remove it; only the
    filter alone does, at a large cost before and after the peak.
  - Reading: the evidence on file does not support evening out the weight
    for round 12-12; it points at the donor paths at the turn, which is
    what the Groundhog screen (For other lanes, 12-02) asks about.

- 2026-12-03 (17:00 UTC): ROUND 2026-12-05 MERGED ON THE HUB: cdcepi
  merged pull request #4269 on 2026-12-02 at 15:29 ET (232a42be; our head
  93691e8f unchanged). The post-round list is done: the two Model lane
  screens filed (6944813), the tools in the repository (09b72de), the
  seeding screen re-scored (8ab2454).

- 2026-12-03 (02:13 UTC): THE LANE'S TOOLS ARE IN THE REPOSITORY; THE
  SEEDING SCREEN RE-SCORED INDEPENDENTLY; ROUND 2026-12-05 IN THE FULL
  FIELD.
  - Tools (Ely, 2026-12-02): docs/team/submission-tools/ (09b72de, this
    branch, for Ely's merge), with a README giving the weekly order. They
    replace the scratchpad tools these notes name before 2026-12-02. The
    scorer reproduces the weight screen's report and the seeding screen's
    to the fourth decimal; stage.py reproduces round 12-05's submitted
    files byte for byte; the weekly scripts reproduce the round's recorded
    figures.
  - The seeding screen, this lane's own scoring of the Model lane's
    data/quantiles-P and -S (hub 09c96ec8; this season on 59380307 to
    target week 11-07): U - L (a) +0.0098 [-0.0072, +0.0285], fails; (b)
    -0.0015 [-0.0067, +0.0037]; (c) -0.0012 on 728 cells; by season
    +0.0313, -0.0098, +0.0273. The same as model.md of 2026-12-01: the
    attack rate stays 0.18.
  - Round 12-05 against the full field (70 teams, field_fetch.sh after the
    deadline): the Oracle's US h3 43,851 is 1.47x the field median 29,863
    (57th of 64 from the bottom); its states typically 1.50x the median at
    h3 and above every team in none (the partial field of 10 at 19:00 UTC
    had 23). The Groundhog's US h1 35,844 is 1.43x the median (63rd of
    65); its states 1.27x at h1, above every team in none.

- 2026-12-02 (20:06 UTC): ROUND 2026-12-05 SUBMITTED: cdcepi pull
  request #4269 (Ely; "NAU PyBNF", elyfmiller:FluBNF_submission into main,
  two commits f7855484 and 93691e8f). The hub's "Hub Submission Validation
  (R)" run on 93691e8 succeeded (14m 38s), and its bot comment reads "All
  validation checks passed" for both files (submission_time,
  counts_lt_popn and max_hosp_popn_frac among them). GitHub's test merge
  (refs/pull/4269/merge 7cd8c245, on main 5568cd51) adds only our two
  files, with the hashes the plausibility check passed (f6f5247a...,
  71bc6a01...). Read from the public pull request pages and the hub's git
  refs (the GitHub API is not open to this session for cdcepi). Waiting on
  the merge; this lane looks again 12-03.

- 2026-12-02 (19:11 UTC): ROUND 2026-12-05 UPDATED ON THE FORK, FOR
  ELY'S PULL REQUEST: FluBNF_submission at 93691e8f (on f7855484, no
  history rewritten), as Ely, no trailers. Oracle f6f5247a... (50
  locations, 4,600 rows), Groundhog 71bc6a01... (45 locations, h0-h1,
  2,070 rows): the files the plausibility check passed. The branch adds
  only these two files to cdcepi main 5b38d229; both pass the hub check
  as pushed, no population-share flag.

- 2026-12-02 (19:10 UTC): ROUND 2026-12-05: THE FINAL CHECK AGAINST THE
  FIELD, AND AN INDEPENDENT PLAUSIBILITY CHECK OF THE RESULT (Ely asked
  for both; the two reviewers were separate Fable 5.2 agents, neither
  given this lane's reasons). Field at 19:00 UTC: 10 teams plus FluSight
  reference files, two calling a decline.
  - Joint after the field check (this lane's read, then the reviewer's):
    the Oracle without Louisiana as well (flat counts, h3 863 above its
    record 713 and every team's, max 489); Florida and California kept,
    flagged (their flat counts coincide with reporting falling 85 to 77%
    and 91 to 71%); the Groundhog with horizons 0 and 1 only (both
    reviews: its h2-h3 not defensible, US h3 71,478 = 1.29x the record and
    1.69x the highest team; tasks.json makes every horizon optional and a
    test file passes the hub check) and without Nevada (flat 148, 154,
    151). Fallback: all horizons, without the US, Nevada and Utah rows.
  - Reporting-adjusted last-week growth (count scaled by the reporting
    drop): US 1.35x (raw 1.21x), CA 1.13x, FL 1.09x, LA 1.15x, NV 1.10x,
    MT 1.17x, WA 1.59x, HI 1.03x, PR 0.72x. It weakens the Oracle
    Louisiana pull (its path from the adjusted level is about 1.16x a
    week) and does not rescue the Groundhog's h2-h3 (1.3-1.45x a week).
  - The plausibility check of those candidates (Oracle f6f5247a..., 50
    locations; Groundhog 71bc6a01..., 45 locations, h0-h1): both PASS
    WITH FLAGS, no change required, "submit both as is". Flags: the
    Oracle's California and Florida h2-h3 medians (1.94x and 2.07x on
    flat reported counts; the one optional fix it names); heavy h3 upper
    tails (US q75 63,685 above the record; the shrink cap sets the 97.5%
    at 10x and lets the 99% exceed it, by design); Oracle h0 leaning low.
    The Groundhog's h1 aggressive (US 2.00x) and its lower tails too
    wide (h0 2.5% near 0.38x the median), all inside the intervals.

- 2026-12-02 (18:33 UTC): ROUND 2026-12-05 COMMITTED TO THE FORK, FOR
  ELY'S PULL REQUEST (due tonight 23:59:59 ET). elyfmiller/
  flusight-forecast-hub FluBNF_submission at f7855484, one commit on cdcepi
  main 5b38d229 (a fast-forward of the merged 692c91a5), as Ely, no
  trailers. Oracle 3207bbdf... (51 locations, 4,692 rows), Groundhog
  03f89a65... (46, 4,232); byte-identical to the uploads apart from the
  dropped rows. Checks on the committed files: hub check GREEN, no
  population-share flag, gate PASS, flat or higher holds, last week inside
  the h0 band in all. Seen beside the leave-outs, from the weight screen's
  stored cells: in October to December weeks where a state was falling,
  w 0.5 scored 0.907 and the filter alone 0.870 against the live 0.924
  (336 cells, no interval; every arm near the baseline), while overall the
  live 0.25 wins for falling, flat and rising states alike.

- 2026-12-02 (18:21 UTC): ROUND 2026-12-05: THE JOINT RECOMMENDATION
  (this lane's read, then the Fable 5.2 independent review, given the
  files, data and checks but not the read; both in this lane's
  scratchpad, round-2026-12-05/). Ely decides.
  - Oracle: submit 51, leave out Puerto Rico (both: 36% reporting, counts
    294 to 134, relWIS 1.83, truth below median 72%) and Hawaii (the
    reviewer; this lane had kept it: relWIS 2.58, truth below median 89%,
    falling for weeks at 61% reporting, h3 1.41x against the field's 0.80x
    for Hawaii).
  - Groundhog: submit 46, leave out Puerto Rico, Hawaii, Washington,
    Florida (both; as last round) and California, Louisiana, Montana (the
    reviewer, this lane agreeing: stalled further at lower reporting, CA
    1859, 1772, 1706 and LA 386, 416, 411, h3 3.16x and 3.31x against
    field maxima 1.44x and 1.19x; MT 55, 50, 50 with h3 4.58x, above its
    record). Keep the US row (the reviewer's leave-out was 55%, and it
    called keeping defensible; flag: h3 71,478 = 1.29x the record, while
    its h0 1.39x is the best-supported number in either file). Alaska
    open, lean keep.
  - Notes: the Oracle's h0 (1.17x) may run low (every past season rose
    1.36-1.48x the week after Thanksgiving, and 17,955 will likely be
    revised up). The field had 6 teams at review time.
  - For the Model lane (to file after the round): the Groundhog's
    post-Thanksgiving ratios come from low-base seasons (2023-25, a
    quarter of this level), so it puts 22 h3 medians above state records;
    a level- or phase-aware damping is the structural fix.

- 2026-12-02 (18:17 UTC): ROUND 2026-12-05: THE FILES ARE IN; DUE
  TONIGHT. Oracle bfe518bb..., Groundhog 8c8d0714..., 53 locations each,
  4,876 rows; app d04ef5d3 (main 11-29), public engine 8410f794, the same
  settings as 11-28 (seed early season, w 0.25, narrowing 0.7, cap 10x
  the larger level, shrink); data through 11-28. Checks (round_check.py):
  hub check GREEN, no population-share flag, gate PASS (h3 typical 11.6x
  / 12.3x, max 16x Michigan), no red flag, flat or higher holds (Oracle
  notes Hawaii and Puerto Rico at h0), last week inside the h0 band 53 of
  53. US h3: Oracle 43,851 (2.44x), Groundhog 71,478 (3.98x, 1.29x the
  record 55,536). Above their records at h3: Oracle 7 locations,
  Groundhog 22. This lane's read is written; the independent review is
  running.

- 2026-12-02 (17:53 UTC): ROUND 2026-12-05 (EW48): READY FOR THE FILES;
  THIS LANE'S CONTAINER WAS RESET. Ely runs the forecasts on a new Mac
  today. CORRECTED 18:17 UTC: the hub window closes TODAY, Wednesday
  12-02, 23:59:59 ET. cdcepi reverted tasks.json to end 3 days before the
  reference date on 11-30 (fc6286fe, "Revert submission due date back to
  Wednesday"); this entry read the Thanksgiving-week rule without checking
  the current file.
  - Data: hub target data of 2026-12-02 12:19 ET (cdcepi f1143949), last
    week 11-28 (Thanksgiving): US 17,955 (1.21x); 11-21 revised from the
    first report's 13,668 to 14,824. NHSN preliminary reporting, week
    11-28: US 74.6% of hospitals (83.0% for 11-21, first reported 74.7%),
    so this week's count will likely be revised up too. Lowest: Puerto
    Rico 36%, Kansas 51%, Idaho 51%, Wyoming 55%, Arkansas 55%, Oklahoma
    58%, Rhode Island 58%, Hawaii 61%.
  - The settings under the screens: weight 0.25 (the weight screen, no
    weight passes); attack rate 0.18 and s0 0.85 (the seeding screen: the
    US value 0.124 fails test (a) by a hair, +0.0098 [-0.0072, +0.0285];
    model.md 2026-12-01; its range ends run until about 12-05 or 12-06).
    This lane's independent re-scoring of the seeding screen is owed: the
    reset took its scorer.
  - The reset (found 12-02): the scratchpad was wiped, so the lane's
    tools named in these notes (scratchpad tools/, wscreen/tools/, the
    serology downloads) and its clones are gone. Rebuilt for this round:
    the Python environment; a cdcepi clone; the hub fork clone
    (/home/user/flusight-forecast-hub, origin the fork, upstream cdcepi);
    a dev worktree for app.core.hubcheck and scripts/sense_check.py; and
    tools/round_check.py (the hub check and population share, the gate,
    Spencer's red flag, flat or higher as amended 2026-11-12, last week
    in the h0 band, records, growth), which on round 11-28's submitted
    files reproduces this lane's recorded figures (US h3 34,136 and
    55,408; Louisiana 1.26x and 1.82x its record). Asked Ely whether the
    lane's tools may live in the repository so a reset cannot take them.

- 2026-11-29 (16:05 UTC): THE ORACLE WEIGHT SCREEN: NO WEIGHT PASSES;
  THE ORACLE STAYS AT 0.25. JOINT READ WITH THE MODEL LANE. The Model
  lane's records (origin/dev 996ac7f3, docs/team/
  model-oracle-weight-screen-2026-11/: report.txt, data/quantiles.csv.gz,
  data/cells.csv.gz) scored again by this lane's own scorer (scratchpad
  wscreen/tools/score_arms.py, score_cells.py, rule.py; hub 09c96ec8)
  before reading its report: the same 17,466 state cells per arm, every
  arm's relWIS, log relWIS and coverage equal to the fourth decimal in
  both windows, the same bootstrap intervals, and per-cell WIS within
  1e-12 for four arms checked cell by cell (w 0.25 k 0.7, w 0.5 k 0.8,
  w 1 k 1, F).
  Window B (reference dates from December 1, 73 weeks, 15,178 cells),
  each weight at its leave-one-season-out k against the live arm (w 0.25,
  k 0.7: 0.6745, log 0.7212, 95% coverage 0.890):
  - w 0.375 (k 0.8 / 0.7 / 0.7): 0.6961, +0.0217 [+0.0090, +0.0375],
    log +0.0277, worse in every season.
  - w 0.5 (k 0.8): 0.7194, +0.0449 [+0.0212, +0.0784], log +0.0539,
    worse in every season (+0.069, +0.017, +0.075).
  - w 0.75 (k 1): 0.7978, +0.1234 [+0.0664, +0.2020].
  - w 1 (k 1): 0.9445, +0.2700 [+0.1485, +0.4463].
  - F, the filter alone (reported, not ranked): 0.7960, +0.1215.
  No candidate meets any of the four tests. Window A tells the same
  (w 0.5 +0.0427 [+0.0196, +0.0737]).
  Reading: accuracy falls steadily as the filter's weight rises, in
  every season and at every horizon; the gap grows with the horizon (w
  0.5 k 0.7 against live: h0 0.807 / 0.785, h3 0.696 / 0.633). A heavier
  weight wants less narrowing (its best k rises from 0.7 to 1). The
  screen tested no weight below 0.25, so it cannot say whether less
  filter weight would do better; the slope at 0.25 points that way.
  Predictions: P1 (no candidate passes), P2, P3 and P4 right; P5 (w 0.5
  within 0.030 of the live arm in window A) wrong (+0.043).
  Beside the rule: the live arm's 95% coverage on these replays is
  0.890 (k 0.8 gives 0.915 at +0.004 natural, -0.001 log), while this
  season's live state forecasts cover 0.98 (dashboard, 11-25): the
  replays run narrower than the live rounds.
  Still owed: round 2026-11-28's two Oracle files (0.25 submitted, Ely's
  0.5 run 0b46d3b7) scored prospectively as 11-28 to 12-19 settle; the
  hub card's "weight one half" fixed to 0.25 (separate hub pull request,
  Ely's approval).

- 2026-11-28 (20:01 UTC): THE WEIGHT SCREEN: NO RECORDS YET. On
  origin/dev the screen's folder still holds only the frozen text and the
  scripts (73365300, 2026-11-27 17:58 UTC), and model.md has no entry
  since 11-27 18:00 UTC; the replays were due to end about the afternoon
  UTC of 11-28 at below-normal priority, and the App lane ran merges and
  release checks on the PC today. Not overdue against the decision
  (a result by Tuesday 12-01 still reaches round 12-05). Next look
  2026-11-29 16:00 UTC.

- 2026-11-27 (21:17 UTC): WHERE THE ORACLE LOSES IN PAST SEASONS: THE
  PEAK WEEKS. From the width screen's C0 week sums (the 10-24 live form:
  stage-rule seed, w 0.25, k 0.7, no cap; 84 weeks of 2023-24 to
  2025-26; state cells; ratio of WIS sums against FluSight-baseline, not
  the dashboard's pairwise measure), by reference date against the US
  peak week (hub 09c96ec8: 2023-12-30, 2025-02-08, 2026-01-03):
  early growth (6+ weeks before) 0.662; run-up (5 to 2 before) 0.638;
  PEAK (1 before to 1 after) 0.849, log 0.878, 95% coverage 0.91, worst
  in every season (0.980, 0.819, 0.830); decline (2 to 5 after) 0.600
  but 0.367 to 0.904 by season, log 0.814; tail 0.539. States peak at
  other weeks than the US, so the phases are approximate.

- 2026-11-27 (20:38 UTC): ROUND 2026-11-28 MERGED; THE DASHBOARD'S FIRST
  2026-27 SEASON SCORES. cdcepi merged pull request #4237 on 2026-11-26
  at 15:26 ET (a5394482; our 692c91a5 unchanged). The FluSight dashboard
  updated 2026-11-25 21:03 UTC (reichlab/flusight-dashboard predevals/data
  69879ff), truth through 11-21. scripts/dashboard_score.py on every
  team's hub files (cdcepi 5938030) matches its "2026-2027 season" and
  "Last 4 weeks" sets for all 79 to 85 models to 2e-14.
  Relative WIS (pairwise, scaled to FluSight-baseline; place among the
  models in the set):
  - The dashboard's season set (5 rounds: its config lists the 2026-27
    reference dates without 11-07 and 11-14, for every model), states,
    83 models: Oracle SIHRS 0.744 (52nd), log 0.604 (55th), 50% / 95%
    coverage 0.69 / 0.98; Groundhog CGR 0.797 (60th), log 0.562 (48th);
    FluSight-ensemble 0.561 (13th). National, 79: Oracle 0.517 (48th),
    Groundhog 0.610 (58th), ensemble 0.354 (13th).
  - All seven scored rounds (10-10 to 11-21; this lane's figure, not a
    dashboard set), states, 85 models: Oracle 0.712 (52nd), log 0.573
    (56th); Groundhog 0.738 (57th), log 0.531 (43rd); ensemble 0.531
    (9th). National, 81: Oracle 0.532 (51st), Groundhog 0.607 (60th).
  - Last 4 weeks (rounds 10-31 to 11-21), states, 85: Oracle 0.678
    (42nd), Groundhog 0.730 (53rd); national, 81: 0.517 (52nd), 0.580
    (58th). Last 2 weeks, states, 82: 0.729 (43rd), 0.837 (59th).
  - NAU teams, states, seven rounds: ABERT 0.544 (11th; 936 of 1,144
    cells), vulPES 0.595 (27th), epymorph 0.669 (45th), FourCAT 0.701
    (48th), Oracle 0.712 (52nd), Groundhog 0.738 (57th); UGA INFLAenza
    0.580 (24th).
  - Where the gap is, states, mean WIS per forecast: Oracle 35.9
    (spread 24.1, below truth 7.7, above 4.2), Groundhog 35.5 (25.6,
    6.3, 3.6), ensemble 25.4 (15.4, 7.7, 2.3): the interval width is
    about 85% of the Oracle's gap to the ensemble and 90% of the
    Groundhog's, as on 10-30.
  - Since the first scores (10-30, three partial rounds): states Oracle
    0.72 (49th of 65) to 0.71 (52nd of 85), Groundhog 0.75 (52nd) to
    0.74 (57th); national Oracle 0.50 to 0.53, Groundhog 0.73 to 0.61.

- 2026-11-27 (19:55 UTC): THE ATTACK RATE AND s0: THE FABLE 5.2 REVIEW
  AND THE JOINT READ (Ely's three steps: this lane's read, written first
  in its scratchpad serology_s0/lane_read.md; the reviewer's, given the
  findings and sources but not the read; then this). The reviewer
  re-retrieved the sources; every citation in the two searches holds;
  this lane re-checked its new claims against the downloads.
  ATTACK RATE, 12.4% (Tokars 2018 / Carrat 2008): HOLDS WITH CHANGES.
  - 12.4% stands as the central value; state a range of 10-17%, the
    CDC median 8.3% over the natural-infection symptomatic fractions:
    0.84 (Leung 2015, outbreak studies) 9.9%, 0.75 (White et al. 2025,
    US adults, weekly PCR, 2022-23: 201 of 269 symptomatic) 11.1%, 0.669
    (Carrat) 12.4%, 0.56 (Cohen et al. 2021 Lancet Glob Health, PHIRST
    South Africa, PMID 34019838: "268 (56%) of 478 infections were
    symptomatic") 14.8%, 0.50 (convention) 16.6%. Cite White beside
    Carrat: a reviewer will object that challenge studies in healthy
    adults are not natural infection, and White is US natural
    infection. Serologic definitions (Flu Watch 18%, SHIVERS 35%) are an
    upper arm on a different meaning of "infection".
  - Open (the reviewer's most serious point): Tokars' median is
    2010-11 to 2015-16 (one season at 3.0%), while the seed divides the
    NHSN-era typical season's admissions per person (2022-23 on). The
    attack rate should describe the same seasons; CDC's recent burden
    pages are blocked here (cdc.gov 403) and Morris 2025's 2016-20
    range runs higher. The screen's 10% and 26% arms bracket it.
  - The 18% is not wrong, only badly sourced: dropping Vinh 2021 is
    right; i0 scales with the attack rate (0.69x at 12.4%).
  s0: KEEP 0.85 AND THE RANGE 0.70-0.95; DO NOT ADOPT THE SEARCHER'S
  0.60-0.92.
  - This lane's read leaned lower (Yang 2015's onset S 0.645-0.706,
    mapped through the model's waning to an August 1 s0 of 0.55-0.66).
    The reviewer's two objections hold and this lane withdraws it:
    Yang's S is weakly identified (the paper: the immunity period "was
    less constrained and thus not analyzed"; nine seasons and a pandemic
    span only 64.5-77.4%), and with the model's one-year waning the
    immune pool at August 1 is about 0.96 x the attack rate (a season
    centred six months earlier, e^-0.5 / (1 - e^-1)), so s0 about 0.88
    at 12.4% and 0.83 at 18%; 0.55-0.70 needs multi-year immunity the
    model does not have. Vaccination, left out of that calculation,
    lowers it; drift raises it.
  - The searcher's low end rested on one Portuguese J.2 figure (61.8%
    at or above titre 40, read as full protection) that Hong Kong
    contradicts (19.8% immune to J.2); its "nothing above 0.89" was one
    credible bound; its Lee 2022 conversion misread "immune to at least
    1 strain" of four.
  - Co-circulation pushes an aggregate (single-strain) s0 up: an H3N2
    infection does not deplete H1N1 or B susceptibles (the reviewer's
    first-order depletion match, 1 / sum(w_k^2 / s_k)).
  - Citation chain for s0 (no US serosurvey gives a number): pre-season
    serology, Cheng et al. 2026 Euro Surveill (Hong Kong, PMID 41822984)
    and Guiomar et al. 2026 Euro Surveill (Portugal, PMID 41684322);
    titre to protection, Hobson 1972 (PMID 4509641) and Coudeville 2010
    (PMID 20210985); the estimator, Xiong et al. 2026 Lancet Infect Dis
    (PMID 42009019, doi 10.1016/S1473-3099(26)00061-7; s0 = 1 - the
    relative reduction in R); the US model lower bound, Yang 2015; the
    non-identifiability, Cope et al. 2018 PLoS Comput Biol (PMID
    30114215); and the waning consistency above. The s0 0.70 arm of the
    sensitivity screen is the test of the lower end.
  Not reviewed by anyone yet: the Xiong appendix (the Georgia US
  cohort's absolute immune fractions) and Kandula et al. 2017 AJE (PMID
  28174833, subtype-specific US forecasting).

- 2026-11-27 (19:18 UTC): A US SOURCE FOR THE ATTACK RATE: THE
  LITERATURE (Ely, Decided, same day). A research agent searched PubMed
  and Crossref; every number below was read in the retrieved abstract or
  full text, and this lane re-checked each quote against the downloads.
  - No post-2009 US study gives an all-ages, population serologic
    (fourfold rise) infection attack rate for a season, and none gives
    season or subtype values for 2022-23 to 2025-26.
  - Li et al. 2025 (Nat Commun, PMID 41360781, doi
    10.1038/s41467-025-66431-2), cited in flubnf/sihrs_priors.py
    S0_SOURCES as the CDC US panel, is an H5N1 cross-reactivity study
    ("We assessed the pre-existing cross-reactive immunity to 2.3.4.4b
    A(H5N1) viruses ... 723 people"); it reports no seasonal
    seroconversion, so it supports neither an attack rate nor s0 (the
    code's note says only that an s0 estimate "could be built" from it).
  - US anchors for an all-ages seasonal infection attack rate:
    - Tokars, Olsen, Reed 2018 (CID, PMID 29206909, CDC): symptomatic
      influenza, all ages, median 8.3% (95% CI 7.3-9.7), 3.0% to 11.3%
      by season, 2010-11 to 2015-16. Indirect: divided by a symptomatic
      fraction, 66.9% (Carrat et al. 2008, AJE, PMID 18230677, challenge
      studies) gives 12.4% (4.5-16.9 by season); CDC's 50% convention
      gives 16.6% (6.0-22.6).
    - Somes et al. 2018 (Vaccine, PMID 29716771, placebo arms, not US
      only): infection with asymptomatic, unvaccinated, 22.5% children,
      10.7% adults; about 13% all ages weighted (agent's weighting).
    - Yang, Lipsitch, Shaman 2015 (PNAS, PMID 25730851): 7.9% to 24.1%
      by season (CORRECTED 19:55 UTC from 8.2%: 2011-12 is 7.9%),
      2003-04 to 2012-13, US cities; mean of the non-pandemic seasons
      14.1% with the corrected 2012-13 (17.4%), median 13.3%. Inferred by an SIRS model with a
      filter, so not independent of this model's own assumptions.
    - US household serology of the 1970s (Seattle, Fox et al. 1982,
      PMID 7114033: 17-24% overall, 6-13% of adults; Houston), child
      weighted; the "5-20%" figure traces to Tecumseh 1976-81.
    - Post-COVID US cohorts, weekly PCR (a floor): HEROES-RECOVER
      2022-23, 7.1% of working adults (White et al. 2025, PMID
      39446477); CASCADIA 2022-24, 17% over two seasons, child weighted.
  - Non-US, the same fourfold-rise method as the Vietnam source: UK Flu
    Watch, 18% (95% CI 16-22) of unvaccinated people a winter (Hayward
    et al. 2014, PMID 24717637); New Zealand SHIVERS 2015, 35% with HAI
    or NAI.
  Reading: the US evidence supports the 10-26% range rather than
  narrowing it; its centre sits near 12-17% depending mostly on the
  symptomatic fraction assumed, so 18% is inside it toward the upper
  end. The stage-rule seed pins on a typical season's admissions, so a
  typical-season value is the matching quantity. A candidate for the
  sensitivity screen must be fixed before any score: Ely to choose (this
  lane's proposal: 12.4%, Tokars 2018 / Carrat 2008, two measured
  estimates; 16.6% under CDC's 50% convention is within 0.92x of 18%).
  Sources and downloads: this lane's scratchpad, serology/raw/.

- 2026-11-27 (18:43 UTC): THE WEIGHT SCREEN IS RUNNING; ITS FROZEN TEXT
  CHECKED. The Model lane's replays started 17:52:58 UTC on the PC (public
  engine 8410f794, the rounds' engine; about 19 to 20 hours, so Saturday
  11-28 afternoon UTC). PREREG.txt (origin/dev 73365300,
  docs/team/model-oracle-weight-screen-2026-11/) verifies against its
  sha256 0626c2ba... and is item 3 as Ely confirmed it, with this lane's
  two readings (window B, k picked in the same window) and three of its
  own: weight 1 means through the step (the filter alone, F, reported
  apart: its pilot found them different), the live cap on every arm,
  ties in the k pick to the k nearer 0.7 then the larger.
  This lane's scorer now follows the frozen text where it differs from
  the width screen's: the bootstrap stratified by season with
  default_rng(20261127), the tie rule, common cells. Truth and baseline:
  hub 09c96ec8 (cdcepi, "Archive target data", 2026-09-30); on it this
  lane's baseline totals equal the width screen's in all 84 weeks to its
  stored rounding (5e-5), so that screen's truth was this commit too.
  Next: score the arms' capped quantiles when they land, apply rule.py,
  compare with the Model lane's report, joint recommendation to Ely.

- 2026-11-27 (17:48 UTC): THE ORACLE WEIGHT: THE FILTER ALONE LOSES
  FROM DECEMBER ON TOO, ON THE RECORDS ALREADY IN THE REPOSITORY. Read
  after Ely confirmed the rule (Decided, 11-27), from the width screen's
  week sums (docs/team/model-oracle-width-screen-2026-10/data/
  week_sums_C0.csv.gz: the lab Mac's replays of 2023-24 to 2025-26 in
  the 10-24 live form, the filter alone stored at k 1.0 only). This
  lane's own aggregation first reproduced the screen's report exactly
  (0.668 / 0.699 / 0.92 at k 0.7; shrink 15x minus none +0.0023
  [-0.0038, +0.0080] | +0.0082 [+0.0026, +0.0138]).
  Filter alone against 0.25, both unnarrowed (k 1.0), no output rule:
  - Window B (reference dates from December 1): 0.828 / 0.901 against
    0.702 / 0.710; natural +0.126 [+0.070, +0.183], log +0.191 [+0.139,
    +0.256]; worse in every season (0.973 / 0.795, 0.761 / 0.678,
    0.857 / 0.692); 95% coverage 0.91 against 0.97.
  - Window A (whole season): +0.151 [+0.095, +0.215] natural.
  - Against the live 0.25 at k 0.7: +0.160 [+0.100, +0.224] in B.
  Reading: the gap narrows a little after November but stays large, so
  w = 1 will not pass the rule. The screen on the PC is still the only
  test of 0.5 to 0.75 in today's form; for 0.5 to pass in B the curve
  would have to fall from 0.25 to 0.5 and rise steeply after. The old
  form's step (0.5 to 0.25 at the to_date seed, 0.749 to 0.720) points
  the same way. Not a reason to stop the screen: the narrowing per w is
  what it adds. Scripts: this lane's scratchpad, wscreen/tools/agg.py.
  This lane's scorer for the arms is ready (wscreen/tools/score_cells.py
  and rule.py, written apart from the console's and score_arm.py): its
  WIS and log WIS equal flubnf.wis on 3,000 random cells (largest
  relative difference 5e-16); on upstream 3a83d410 it scores exactly the
  screen's 17,466 cells in all 84 weeks, and its baseline WIS totals
  agree to 0.005% (the truth difference above); rule.py applies item 3
  and was run on stand-in arms only.

- 2026-11-26 (05:37 UTC): ROUND 2026-11-28: THE ORACLE AT WEIGHT 0.5,
  LOOKED AT BY THIS LANE AND THE INDEPENDENT REVIEWER (Ely's rerun out of
  curiosity; the pull request, #4237, passed the hub's validation and is
  unchanged). Run details identical to the submitted run except the
  weight (0.5, the default; filter^0.5 x donor^0.5 against the submitted
  filter^0.25 x donor^0.75). Oracle 0b46d3b7..., 53 locations (Ely's
  copy is the record); the Groundhog is byte-identical to the first run.
  - h0 barely moves (US 15,221 vs 15,774); h3 is lower in all 53
    (median ratio 0.83, 0.55 to 0.99): US 25,874 (1.89x the last week)
    vs 34,136, 97.5% 59,293 vs 88,388. Most where recent counts are flat
    or falling (Puerto Rico 0.55, Hawaii 0.58, DC 0.63, Maine 0.64,
    Florida, California 0.69, Washington 0.71, Louisiana 0.72), least
    where they rise fast (Virginia 0.99, Georgia 0.95). In Hawaii,
    Maine, Oregon, California, DC and Puerto Rico part of the dip the
    filter follows is reporting.
  - Checks: GREEN, population 0 over, gate PASS; flat or higher fails in
    DC, Hawaii and Puerto Rico (those rows would be left out); no h3
    median above a state record (6 at 0.25). Field: US h3 at the field
    median (25,078), beside NAU-ABERT 27,955, vulPES 28,046, FourCAT
    25,191; h3 typical 1.13-1.14x the field (1.38x at 0.25), with a new
    low end (DC 0.38x, Maine 0.51x, Nebraska 0.53x, Vermont 0.62x). US
    h0 below 50 of 54 teams.
  - Readings: the reviewer would rather have had the 0.5 file (60%; in
    its scenarios the 0.5 wins in 41 of 52 states on the field-median
    path, 33 at 1.2x a week, 15 at 1.3x); this lane leans 0.25 (US growth
    three weeks after Thanksgiving week has been 1.97x to 5.88x the week
    before in 2022-2025, the 0.5's 1.89x is under all four; the Model
    lane's three-season replays favor 0.25 by 0.029 relative WIS,
    interval clear of 0). Both: one unscored week of one national wave
    cannot pick the weight; do not replace the open pull request.
  - Both flag: the Oracle's hub card says "weight one half"; every round
    this season used 0.25 (card update, Open).
  Lane read: scratchpad round-2026-11-28/w50_lane.md; reviewer:
  review_fable/review.md, "50/50 run". The weighting question for next
  week goes to Model (For other lanes, 2026-11-26).
- 2026-11-26 (05:27 UTC): ROUND 2026-11-28'S HUB PULL REQUEST IS OPEN:
  https://github.com/cdcepi/FluSight-forecast-hub/pull/4237 (Ely). Head
  692c91a5; checked by git: the merge ref ee2c355d (main ff8f3b28 +
  head) exists, so GitHub sees no conflict; against main it adds only
  the two files, byte-identical to the checked ones (Oracle bc19fff2...,
  52; Groundhog 9cc30edf..., 49); the hub config on the merge ref has
  submissions_due end -2 (Thursday) and timezone US/Eastern. The hub's
  validation check is Ely's to read. A git watcher reports a merge, a
  head change or a lost merge ref, for two hours.
- 2026-11-26 (05:22 UTC): ROUND 2026-11-28 (EW47) COMMITTED TO THE FORK
  (Ely: "go, keep California and Louisiana"). Branch FluBNF_submission
  fast-forwarded to cdcepi main ff8f3b28, then 692c91a5 (pushed;
  04659561..692c91a5): the Oracle without Puerto Rico, 52 locations,
  4,784 rows (bc19fff2...); the Groundhog without Hawaii, Puerto Rico,
  Washington and Florida, 49 locations, 4,508 rows (9cc30edf...), both
  byte-identical to the staged, checked files. Ely opens the hub pull
  request; due Thursday 11-26 by 23:00 ET (the hub check accepts until
  23:59:59 ET).
- 2026-11-26 (05:18 UTC): ROUND 2026-11-28 (EW47) REVIEWED IN THREE
  STEPS (Decided, 2026-11-25). Files as uploaded: Oracle 1b78d77f...,
  Groundhog 31abadcb..., 53 locations each; same build (2a540a34), engine
  (8410f794) and settings as 11-21 (Oracle weight 0.25, narrowing 0.7,
  cap 10x the larger level, shrink). All checks pass.
  - Reporting (NHSN preliminary, week ending 11-21): US 74.7% of
    hospitals (84.0% the week before); US 13,668 (1.13x; about 1.27x per
    reporting hospital). Puerto Rico 9% (5 hospitals), Massachusetts 39%
    (from 91%); Idaho, Arkansas, Kansas, Oklahoma 51-53%.
  - Field (58 other teams after the data; NAU-ABERT 2.05x, vulPES 2.05x,
    FourCAT 1.84x, epymorph 1.21x US h3 over the last week): Oracle
    2.50x, upper middle; Groundhog 4.05x, the highest of 60 (next
    3.47-3.92x: Cornell_JHU-hierarchSIR, UGA INFLAenza, CU-ensemble, VT
    PRIME); the Groundhog's h3 is typically 1.97x the field median, with
    0-2 teams above it in most states. Its US h3 median 55,408 sits at
    the all-time record (55,541). Thanksgiving-period US growth h3 over
    the week before: 1.97x (2022, from 10,923), 2.94x, 4.92x, 5.88x
    (2023-2025, from 2,484-3,581).
  - Step 1 (this lane, scratchpad round-2026-11-28/lane_review.md):
    Oracle without Puerto Rico; Groundhog without Hawaii and Puerto
    Rico, Louisiana optional.
  - Step 2 (Fable 5.2 reviewer, review_fable/review.md): Oracle without
    Puerto Rico (85%) and Massachusetts (60%); Groundhog without Hawaii
    90, Washington 85, Puerto Rico 85, Louisiana 75, Florida 75,
    California 70, US 60, Utah, Nevada, Alaska 55 (percent).
  - Step 3: per-state relative WIS of past rounds (ratio of WIS sums
    against FluSight-baseline on the same cells): Groundhog Hawaii 5.38,
    Washington 1.48, Alaska 1.14, Florida 0.99, California 0.74,
    Louisiana 0.53, Utah 0.57, Nevada 0.54, US 0.59; truth above the
    Groundhog's median in Louisiana 15/18, Utah 14/18, Nevada 13/18, US
    12/18, Florida 8/18, California 9/18, Washington 2/16, Hawaii 1/12.
    (This lane's first per-state figures were wrong: its one-off script
    mixed the baseline's ED-visit quantiles into the baseline's WIS. The
    round scorer, tools/score_recent.py, filters the target and is
    unaffected.) Washington's fall (314 to 260) came at 98% reporting;
    Florida grew 1.02, 1.15, 1.04 at 81-85%.
  - JOINT RECOMMENDATION: Oracle 52 (without Puerto Rico); Groundhog 49
    (without Hawaii, Puerto Rico, Washington, Florida). Optional, split:
    Groundhog California (reviewer 65% out: about 1.07x a week at last
    week's coverage, h3 5,954 against a record of 4,599; lane keep:
    record decent at 0.74) and Louisiana (reviewer 60% out: about 870 at
    its own growth against a median of 1,298; lane keep: the Groundhog
    has run low there, 15 of 18). Both keep Massachusetts and the US row.
    Staged: Oracle bc19fff2..., 52 locations, 4,784 rows; Groundhog
    9cc30edf..., 49 locations, 4,508 rows; hub check GREEN, population
    check 0 over, gate PASS, no red flag, flat or higher. Ely decides.
- 2026-11-26 (00:25 UTC): CORRECTION to the entry below: round
  2026-11-28's hour on Thursday is not stated anywhere. Checked by an
  independent agent and here:
  - Hub check: admin.json timezone US/Eastern; hubValidations ends the
    window at 23:59:59 of the end date, so the check accepts files
    until Thu 11-26 23:59:59 ET (21:59:59 in Flagstaff), measured when
    the pull request's validation runs.
  - CDC: 622bb15b's message reads "Updating for submission deadline
    change next week" (A. Hines, 11-20). The README and
    model-output/README still say Wednesday 11 PM ET and "We do not
    accept late forecasts"; no Thanksgiving notice on cdc.gov. Veterans
    Day week had the same change (data Thursday, ensemble Friday 11-13);
    this week's data came out Wednesday as usual.
  - Reading: Thursday by 23:00 ET (21:00 in Flagstaff) very likely
    counts for the ensemble; the only certain time was Wednesday 23:00
    ET. Earlier on Thursday is safer.
- 2026-11-25 (00:15 UTC): ROUND 2026-11-28 (EW47) IS DUE THURSDAY
  11-26 AT 23:00 ET (21:00 in Flagstaff), not Wednesday: cdcepi main
  ae329a37 has submissions_due end -2 (changed 11-20, 622bb15b; the
  README's time of day, 11 PM ET, unchanged). The review runs in three
  steps from this round on (Decided, 2026-11-25).
- 2026-11-18 (21:26 UTC): ROUND 2026-11-21 MERGED ON THE HUB:
  https://github.com/cdcepi/FluSight-forecast-hub/pull/4132 merged at
  21:26 UTC (16:26 ET; merge commit 47cd5e0b). Checked by git on cdcepi
  main 540011f2: both files are there, byte-identical to the checked
  ones (Oracle 833200f2..., 53 locations; Groundhog 457bfb57..., 51,
  without Hawaii and Puerto Rico). The watcher has stopped. Next: the
  round 2026-11-28 run when data through 11-21 lands; the Model lane's
  two-sided recalibration screen (For other lanes, 2026-11-18) is still
  open.
- 2026-11-18 (20:25 UTC): ROUND 2026-11-21'S HUB PULL REQUEST IS OPEN:
  https://github.com/cdcepi/FluSight-forecast-hub/pull/4132 (Ely). Head
  04659561; checked by git: the merge ref 6af4ea65 (main 6563e621 + head)
  exists, so GitHub sees no conflict; against main it adds only the two
  files, byte-identical to the checked ones (Oracle 833200f2..., 53;
  Groundhog 457bfb57..., 51); the hub config on the merge ref has
  submissions_due end -3 (tonight) and popn_frac 0.005. The hub's
  validation check is Ely's to read (no GitHub API access to cdcepi
  here). A git watcher (tools/watch_pr.sh) reports a merge, a head
  change or a lost merge ref, for two hours.
- 2026-11-18 (20:22 UTC): ROUND 2026-11-21 (EW46) COMMITTED TO THE FORK
  (Ely: "go, drop Hawaii and Puerto Rico from the groundhog"). Branch
  FluBNF_submission fast-forwarded to cdcepi main 6563e621, then
  04659561 (pushed; 65250bf6..04659561): the Oracle as uploaded, 53
  locations, 4,876 rows (833200f2...); the Groundhog without Hawaii (15)
  and Puerto Rico (72), 51 locations, 4,692 rows. No evening of the
  lower half this round. Checks on the committed pair: hub check GREEN,
  population check 0 over, gate PASS, no red flag, flat or higher. Ely
  opens the hub pull request; due 23:00 ET tonight.
- 2026-11-18 (20:20 UTC): ROUND 2026-11-21'S INDEPENDENT REVIEW (Ely's
  request; a separate agent given the files and the data, not this
  lane's reading; scratchpad round-2026-11-21/review2/review.md).
  Verdicts: the Oracle as is, 53 locations (about 80% confident; DC
  optional); the Groundhog without Hawaii and Puerto Rico (about 75%).
  Checked here against the data and the 11 other teams in:
  - Groundhog Hawaii: h3 median 236 (path 92, 129, 164, 236) against the
    state's all-time high of 125 (2025-01-04), six flat weeks 58-86, the
    field's h3 median 83 (max 228). Left out of the Groundhog in rounds
    11-07 and 11-14 too.
  - Groundhog Puerto Rico: h3 median 760 (325 to 760) against weeks 294,
    264, 256 (40% of hospitals reporting the last), the field's h3
    median 285 (max 505).
  - Optional, Oracle DC: h3 median 15 against the field's 29 (max 47);
    the last count 9 at 45% of hospitals reporting; the interval covers.
  - Its other concerns: the h3 97.5% sits at the 10x cap in 43 Oracle and
    52 Groundhog locations; both files' US 97.5% is 115,130, twice the
    all-time high (55,541, 2025-02-08) and above every other team (the
    next 90,259): for the Model lane's screen (the cap as a plausibility
    guard). The Groundhog is the field's highest at h1-h3 nationally;
    the latest week is an incomplete first report.
  - Staged as recommended (Oracle 53 locations, 4,876 rows, as
    uploaded; Groundhog without 15 and 72, 51 locations, 4,692 rows):
    hub check GREEN for both, population check 0 over, gate PASS, no red
    flag, flat or higher everywhere. Waits on Ely's leave-out decision.
- 2026-11-18 (20:11 UTC): CORRECTION: THE SLOWDOWN IS MOSTLY REPORTING;
  NO GROUNDHOG LEAVE-OUT ON IT (Ely: "who is to say that the 6 states
  that fell in counts are simply not an artifact of reporting noise?").
  - NHSN's preliminary release (data.cdc.gov mpgq-jmmr, hospitals
    reporting): the week ending 11-14 has 4,378 hospitals reporting (76%)
    against 4,965, 4,908 and 4,785 (86, 85, 83%) the three weeks before.
    In most states that fell, fewer reported: Idaho 32 against 37-39,
    West Virginia 44 against 60, DC 5 against 9, Iowa 74 against
    100-105, Illinois 143 against 166-172, Missouri 75 against 92-93;
    of the six, Puerto Rico 22 against 27-29, Maine 25 against 32-34,
    Alaska 16 against 17-18, New Hampshire 24 against 26, South Carolina
    68 against 73; New Jersey reported in full (81) and dipped 5%.
  - First reports rise: the US week 10-24 6,006 to 6,529 now, 10-31
    8,245 to 8,711, 11-07 9,395 to 10,112 (+4 to +9%); Illinois' 11-07
    went from 110 to 219. So last week's growth was likely about 1.2,
    not 1.14, and this morning's "growth is slowing" (above) and the
    lean of the newest scored targets rest on an incomplete week.
  - Other teams' implied weekly growth to the h3 median (13 so far): US
    Cornell_JHU-hierarchSIR 1.38 (3.58x), our Groundhog 1.39 (3.78x),
    our Oracle 1.32 (3.08x), the rest 1.08-1.21 (HallAI 0.93). By state,
    each team's fastest 1.35-1.79, mostly in Idaho or West Virginia (the
    field reads those drops as noise); the Groundhog's fastest 1.48, its
    median 1.40 (hierarchSIR 1.37, the rest 1.17-1.28).
  - History (hub data, seasons 2022-23 to 2025-26): US four-week growth
    of 3.78x or more in three of four seasons (max 5.13, 3.64, 6.46,
    7.18); in the 16 US weeks with prior growth of 1.15-1.30 a week,
    the next four weeks' ratio had a median of 2.95, at or above 3.08x
    in 7 and at or above 3.78x in 5. States in a like phase (910
    state-weeks): 26% at or above 1.28 a week, 17% at or above 1.40.
  - This lane's recommendation now: both files as uploaded, 53 locations
    each, no evening. Ely decides.
- 2026-11-18 (20:05 UTC): ROUND 2026-11-21 REVIEWED (Ely's two files,
  -modified; Oracle 833200f2..., Groundhog 1885af7e...; 53 locations and
  4,876 rows each). Run record (Ely's second report, -modified,
  0e97eab0...; the first upload was a 2025-11-22 replay's report):
  reference date 2026-11-21, data through Nov 14; replicates 3,
  particles 10,000; Groundhog donors flusurv@06eff6a7, own-state 0.50,
  size-matched (new words in the report, not a new setting: the kernel
  is at dcef8bee too); Oracle step on, weight 0.25; narrowing 0.7; cap
  10, shrink, larger; app build 2a540a34; pybnf 1.8.1, PyBNF 8410f794.
  Run time 35 min 55 s (14 min 38 s last round).
  - Checks 1-5 (tools/check_pair.sh): hub check GREEN for both;
    population check 0 over and 0 near misses (largest 0.219 and 0.154
    of the limit, popn_frac 0.005); gate PASS (h3 typical 11.0x and
    10.9x the three-week mean, max 15x); no red flag; flat or higher in
    all 53 for both (the Oracle's Hawaii a note: 73, 85, 98, 120 against
    76); every h3 97.5% at or under 10x the larger level (US 115,130 for
    both). Seed stages: LA and NV newly on the old pin.
  - The medians run ahead of the data. US weeks 8,711, 10,112, 11,513
    (1.21 a week over three weeks, 1.14 last week); implied weekly
    growth from last week to h3: Oracle 1.32, Groundhog 1.39 (US h3
    35,415 and 43,467). States: observed 1.24 (three weeks) and 1.11
    (last week); implied Oracle 1.28, Groundhog 1.40, the Groundhog
    about 1.4 in the 17 states that fell last week too (Idaho 51, 51, 17
    to an h3 of 77; Illinois 219, 140 to 550). The two models' h3
    medians more than 1.5x apart in 22 states, the Groundhog higher in
    all.
  - The field so far (11 teams, all after the data): US h3 field median
    22,062; Oracle 1.61x, Groundhog 1.97x (above every team). By state at
    h3, typical Oracle 1.23x (16 above 1.5x, 5 below 1/1.5, all of them
    states that fell), Groundhog 1.59x (29 above, none below). At h0 both
    in line (0.94x, 1.02x).
  - The lower half evened (scripts/even_lower.py, per horizon) would put
    the h3 2.5% quantile above last week's count in 39 of 52 states for
    the Groundhog (Illinois 178 against 140, Maine 85 against 36) and
    11 for the Oracle. This week the lower half is what carries a
    plateau; this lane recommends no evening this round.
- 2026-11-18 (19:26 UTC): THE SHRINK IS STILL ABOVE THE MEDIAN ONLY
  (Ely asked, while round 2026-11-21 runs). flubnf/tailcap.py on main
  and dev has the modes clip and shrink; no lower-half mode was built.
  The Model lane's screen (docs/team/model-cap-both-halves-2026-11)
  found no lower-half rule worth it (mirror, log balance, LN, and
  Amendment 1's gentle balance in admissions: no WIS gain, some
  coverage lost), and that the level evens the band in the rise. The
  submitted files agree: the 95% band wider below the median than
  above, in state cells h0-h3, Oracle 16% (10-31) and 28% (11-07) on
  the mean, 1% (11-14) on the larger level; Groundhog 4%, 15%, 1%.
  Part 2 of the screen (the Oracle on C0's 84 stored weeks) is still to
  run.
- 2026-11-18 (19:23 UTC): ROUND 2026-11-21 CAN RUN, WITH THE SAME
  OPTIONS (Ely asked). The week ending 2026-11-14 is on cdcepi main
  (5fe13b25, 16:41 UTC; 53 locations; US 11,513, and 11-07 revised from
  9,395 to 10,112). The hub's deadline is back to Wednesday
  (submissions_due end -3, c704166a): tonight, 23:00 ET. popn_frac is
  still 0.005.
  - The options, as round 2026-11-14's run record: Oracle step on,
    weight 0.25; spread narrowing 0.7; upper-tail cap 10, form shrink,
    level larger (both members); seed denominator expected total
    (early season); replicates 3, particles 10,000; Groundhog donors
    flusurv@06eff6a7, own-state 0.50; the public engine.
  - The build: main is 2a540a34 (#7) against round 2026-11-14's
    dcef8bee. Its model-side changes are speed (the Groundhog's calendar
    cache and donor memo, flubnf/analogue.py) and run timing
    (run_timing.json); App's #93 check: every forecast, score and
    stored file byte-identical. The report's ratio fix (e32c2f38) is
    on this branch only, so this week's report still divides by the
    mean: capped locations read 12-15x where the files hold 10x the
    larger level.
  - Seed stages (tools/stage_now.py): LA and NV join the old to_date
    pin (now AK, CA, FL, HI, LA, NV, PR, UT, WA); next TX 25%, TN 23%,
    AL 22%.
  - Growth is slowing: US week on week 1.33, 1.16, 1.14; 17 of 52
    states fell in the week to 11-14 (11 the week before). The newest
    observed targets ran high: the truth above our median in 24%
    (Oracle) and 21% (Groundhog) of states for round 2026-11-07's h1,
    38% and 39% for round 2026-11-14's h0. Over rounds 10-17 to 11-14,
    every observed cell: WIS ratio (sum of WIS, the mean of 2 x pinball
    over 23 levels, over the sum of FluSight-baseline's on the same
    cells) 0.63 (Oracle, 719 cells) and 0.65 (Groundhog, 736); 95%
    coverage 0.97 and 0.98 (tools/score_recent.py). No change of
    option is proposed on one week; the review reads h3 against the
    slower growth.
- 2026-11-12 (22:04 UTC): ROUND 2026-11-14 MERGED ON THE HUB, AND THE
  5 PM ET FIELD CHECK. cdcepi #4060 merged at 20:31 UTC (merge commit
  07c0814e, in main 7cf88ab9); both files on main are byte-identical to
  the checked ones (Oracle ec45db1c..., 53; Groundhog 4178cfd5..., 49).
  The field (tools/field_round2.sh, which now records each file's commit
  time; tools/field_compare.py): 37 other teams committed after the hub
  posted the 11-07 week (14:46 UTC), all four NAU teams among them; three
  earlier ones left out (GT_Influencers-ensemble, HallAI-FluTrend,
  docxology-panelqr).
  - h0: in line. Our median over the median of the other teams, typical
    0.98x (Oracle) and 0.97x (Groundhog), no location outside 1/1.5 to
    1.5x. This morning's ten low h0 flags came from teams that forecast
    before the data.
  - h3: on the high side, as the review saw. US h3 medians: Oracle
    27,233, Groundhog 30,739, against a field median of 20,521 (35 teams
    with a US row; 3 above the Oracle, 2 above the Groundhog). By
    location: typical 1.25x (Oracle, 16 above 1.5x, 4 below 1/1.5:
    Nebraska, Montana, DC, Iowa, all with a falling last week) and 1.42x
    (Groundhog, 14 above, none below); each model in the field's top
    three in 13 locations. Above every other team: the Oracle's New
    Jersey (1,587 against a field maximum of 1,558; weeks 91, 157, 256,
    383) and the Groundhog's Maine (185 against 158; weeks 14, 16, 23,
    38) and Utah (283 against 280).
  - The NAU member table (Spencer's 1.5x; the five other members all
    in): the Oracle typical 1.05x, apart in 13 of 53 (nine high at 1.50
    to 1.75x, four low as above); the Groundhog typical 1.28x, apart in
    12 of 49, all high, the widest Maine 2.22x and Puerto Rico 2.05x
    (whose last week fell). No red flag; flat or higher holds (amended
    rule). The member rule's reading is still Open (2026-11-05); in
    round 2026-11-07 Ely let such flags stand.
  - This lane's read: nothing new enough to reopen the merged files.
    If one location is reconsidered, the Groundhog's Maine is the
    clearest. A change now is a new hub pull request before the 9 PM ET
    cutoff (deadline 11 PM ET); Ely decides.
- 2026-11-12 (19:20 UTC): DEV IS OPEN AGAIN (App lane): THIS BRANCH CAN
  MERGE, WITH THE GATE FIX AND THE REPORT'S RATIO ON THE CAP'S LEVEL. For
  Ely's merge into dev; nothing here touches model or output code.
  - The gate fix (935fd08a, the Open item App names: a value capped at
    exactly 10x the larger level can read 30.000000000000004x the
    three-week mean): dev d65af3fe (after #7 into main, then #8 and #9)
    is merged into this branch (e41323aa, no conflict), and
    tests/test_sense_check.py passes on it (6).
  - The report's h3 97.5% figure (Open, 2026-11-12; Ely: "Why is
    Connecticut 15?"): app/core/report_grid.py divides each member's
    figure by the level its upper-tail cap used. The run hands
    grid_data the outcome's tail_cap "levels" (output.tail_level), kept
    on each panel as "tail_levels"; tail_ratios takes
    flubnf.tailcap.cap_level per member. The page's key and each panel's
    hover name the level ("over the larger of the last week and the mean
    of the last three weeks, the level the cap used"; for
    larger_groundhog, each model's own). A location the cap held reads
    the cap's factor as submitted: the test's Connecticut shape (weeks
    4, 4, 13; a 97.5% of 130 as filed) reads 10x, where the mean gave
    18.6x. A run without the cap, or a bundle written before, stays on
    the mean. Red stays above 15x, now of the same level. Tests:
    app/tests/test_report_grid.py 28 passed (3 new); with the report,
    weekly-file and tail cap suites, 162 passed.
  - Spencer's report (the lane's scratchpad tools/spencer_report.py):
    flat or higher on the amended rule (Decided, 2026-11-12). It fails
    only where a median falls from one horizon to the next or the h3
    median is below the last week; an earlier horizon below the last
    week prints as an allowed note. On round 2026-11-14's uploaded
    files: the Oracle flat or higher in all 53, Hawaii (60, 67, 77, 87
    against 67) and Montana (16, 19, 21, 25 against 17) as notes, as Ely
    decided; the Groundhog in all 53. The tool still lives only in the
    scratchpad (Open, 2026-11-04).
  - cdcepi #4060 at 18:39 UTC, by git: not merged; head 65250bf6
    unchanged; merge ref f86842e3 present, so no conflict. This lane's
    git watcher stopped at its two-hour limit; the 22:00 UTC comparison
    checks the PR again. App read it still waiting at 19:15 UTC.
- 2026-11-12 (16:56 UTC): ROUND 2026-11-14 SUBMITTED: cdcepi #4060's hub
  validation passed, all green (Ely). It waits on the hub team's merge;
  this lane's git watcher reports the merge. The 22:00 UTC comparison
  with the other teams still runs and flags only what stands out. With
  this round's files in, PRs #1-#4 on elyfmiller/flubnf can merge (Now,
  2026-11-11); Ely decides.
- 2026-11-12 (16:39 UTC): ROUND 2026-11-14'S HUB PULL REQUEST IS OPEN:
  https://github.com/cdcepi/FluSight-forecast-hub/pull/4060 (Ely). Head
  65250bf6, Ely's "Merge branch 'cdcepi:main' into FluBNF_submission"
  (16:37 UTC) on top of 40de18cc; the local fork clone is fast-forwarded
  to it, so the next commit builds on it. Checked by git: the merge ref
  f86842e3 (main 4b7e3251 + head) exists, so GitHub sees no conflict;
  against main the PR adds only the two files, byte-identical to the
  checked ones (Oracle ec45db1c..., 53; Groundhog 4178cfd5..., 49); the
  hub config on the merge ref has popn_frac 0.005 and submissions_due
  end -2 (Thursday). This lane cannot read the hub's validation check
  (no GitHub API access to cdcepi); Ely reads it. A git watcher
  (tools/watch_pr.sh) reports a merge, a head change or a lost merge ref.
- 2026-11-12 (16:29 UTC): ROUND 2026-11-14'S RUN RECORD CONFIRMED (Ely's
  weekly report, -modified, sha256 ab26f5d2...): reference date
  2026-11-14, data through Nov 7 (live target data); replicates 3,
  particles 10,000; Groundhog donors flusurv@06eff6a7, own-state 0.50;
  Oracle step on, weight 0.25; model settings "Seed denominator expected
  total (early season), Oracle blend weight 0.25 (default 0.5), Spread
  narrowing 0.7 (default 1), Upper-tail cap 10 (default 0), Upper-tail
  form shrink, Upper-tail level larger"; app build dcef8bee; pybnf 1.8.1,
  PyBNF build 8410f794 (lanl/PyBNF, bngsim 0.15.1): the public engine
  (round 11-07: pybnf 1.3.0, 2fdadee0 feature/particle-filter, app
  9d4520d). Run time 14 min 38 s. The report carries the same US numbers
  as the uploaded files (93,950; 27,233; 30,739; 11,844; 11,571). The
  report's run settings name the level but not the per-member levels or
  the capped cell counts; the files show both members on the larger
  level (40 Groundhog and 36 Oracle locations above 10x the mean).
  Checklist items 1-9 done; the pair waits on Ely's pull request.
- 2026-11-12 (16:26 UTC): THE GROUNDHOG ALSO WITHOUT ALASKA AND WASHINGTON
  (Ely, after an independent review); RECOMMITTED. 40de18cc on
  FluBNF_submission, authored as Ely; Groundhog 49 locations (Ely's
  upload less HI, MT, AK, WA; sha256 4178cfd5...), Oracle 53 unchanged
  (ec45db1c...); both byte-identical on the fork, GREEN, population and
  gate pass, merges cleanly into cdcepi main 4b7e3251. THE INDEPENDENT
  REVIEW (a Fable model, given the files and facts but not this lane's
  decisions; scratchpad round-2026-11-14/fable/review.md): Oracle
  plausible, drop none (about 75%); Groundhog usable, drop Hawaii (85%),
  Washington (70%; too high in 12 of 14 scored targets) and Alaska (60%;
  10 of 14, actual a typical 0.60 of its median); it would have kept
  Montana (10 of 14, 0.82). Artifacts for the Model lane, none holding
  the round: the Groundhog's US h0 2.5% (4,296) is below the sum of its
  states' 2.5% (4,980; the US row equals the sum of the 52 others, 9,395
  against 9,393); the Groundhog's median growth alternates by horizon
  (1.24, 1.43, 1.27, 1.46, median over locations); at h3 the 97.5% sits
  on the 10x cap in 53 of 53 Groundhog and 47 of 53 Oracle locations
  (the review would fit 5-6x to the coverage record); the Oracle's US h3
  97.5% (93,950) is above the sum of its states' (82,653), from the
  per-location cap. NAU TEAMS: of the others only NAU-epymorph is in for
  this round (ABERT, FourCAT, vulPES not yet). Settled weeks 10-17 to
  11-07, states, the 504 cells all six NAU models share, WIS over
  FluSight-baseline's on the same cells: ABERT 0.58, vulPES 0.62,
  FourCAT 0.69, epymorph 0.69, Groundhog 0.76, Oracle 0.80; by round
  (10-17 / 10-24 / 10-31 / 11-07): Groundhog 0.78 / 0.77 / 0.67 / 0.93,
  Oracle 0.98 / 0.64 / 0.65 / 0.88, ABERT 0.56 / 0.47 / 0.56 / 1.57,
  vulPES 0.62 / 0.56 / 0.60 / 1.09. US for 11-28: Oracle 20,532,
  Groundhog 21,647 today; ABERT 20,948, vulPES 20,948, FourCAT 18,418
  in their 11-07 rounds (data through 10-31); epymorph today 12,666 (a
  plateau: 11,960 to 12,438 by 12-05).
- 2026-11-12 (15:47 UTC): THE GROUNDHOG ALSO WITHOUT MONTANA; RECOMMITTED.
  4c32f25d on FluBNF_submission ("GroundHogCGR also without Montana"),
  authored as Ely, on 67b0e5fe; the Groundhog file is Ely's upload less
  Hawaii and Montana, 51 locations (sha256 337194f4...), byte-identical
  on the fork; GREEN; merges cleanly into cdcepi main 584976d2. The
  Oracle is unchanged (53). THE TRACK RECORD behind it (truth as of
  e8e87a56; each settled target week at 1-3 weeks ahead, actual over the
  median, median over states): both models have been too LOW this
  season, not too high: Groundhog 1.23 (10-24), 1.45 (10-31), 1.22
  (11-07); Oracle 1.31, 1.48, 1.16. Only at h0 in round 11-07 did they
  overshoot (0.96 and 0.88). Montana is the exception for the Groundhog:
  six of its last eight forecasts of Montana were too high (0.74, 0.62;
  0.90, 0.61, 1.17; 0.30, 0.53, 0.89) while Montana sat at 17-27 for
  five weeks; this round it said 17 to 63. Illinois, Iowa, Kansas and
  Nebraska look like Montana this week but their record is mixed (at or
  above the Groundhog's medians for 10-31), and this week's drops may be
  partly late reporting, so they stay.
- 2026-11-12 (15:40 UTC): ROUND 2026-11-14 (EW45) COMMITTED TO THE FORK.
  FluBNF_submission on elyfmiller's fork: 67b0e5fe "NAU_PyBNF forecast
  2026-11-14 (EW45): upper tail at 10x the larger of the 3-week mean and
  the last week, both models (GroundHogCGR without Hawaii)", authored as
  Ely, on top of cec8608 (in cdcepi main); merges cleanly into cdcepi
  main a6c4a1c6 and adds only the two files. Oracle: Ely's upload
  unchanged, 53 locations (sha256 ec45db1c...); Groundhog: Ely's upload
  less Hawaii, 52 (d20c5bc4...; upload 6e9c0376...). Both on the fork
  byte-identical to the checked files. Ely opens the hub pull request:
  https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  THE REVIEW (checklist, Decided 2026-11-11):
  (1) Hub checks GREEN on both (17 checks; 212 monotone whole-number
  blocks, horizons 0-3). (2) Population: the hub raised popn_frac from
  0.001 to 0.005 today (2e59ad41, Annabella Hines, 09:52 ET); largest
  ratio 0.229 Groundhog, 0.164 Oracle. At 0.001 the Groundhog's Puerto
  Rico h3 q0.99 3,669 would have failed (1.145; Louisiana 0.912), the
  Oracle 0.822. (3) Gate PASS: h3 97.5% over the 3-week mean typical
  11.5x (Groundhog) and 11.4x (Oracle), max 17x Rhode Island.
  (4) No red flag (widest South Dakota 15.7x of the last week). The
  member table cannot run: of the other members only epymorph is in.
  Flat or higher: the Oracle's Hawaii (60, 67, 77, 87; last week 67) and
  Montana (16, 19, 21, 25; last week 17) dip at h0 only; both kept under
  Ely's amended rule (Decided). (5) From the files: no location's 97.5%
  above 10x the larger level; 40 Groundhog and 36 Oracle locations above
  10x the mean (possible only on the larger level); US h3 97.5% 93,950 =
  10 x 9,395 in both; q0.99 above q0.975 in every block (shrink, not
  clip). The weekly report (app build, engine, weight, narrowing, seed
  rule) was asked of Ely and not yet seen here. (6) State by state:
  tools/state_table.py in this lane's scratchpad. The Oracle grows less
  where the last week fell (h3 2.23x the last week) than where it rose
  (3.17x); the Groundhog about the same everywhere (3.44x fell, 3.54x
  flat, 3.22x rose). US h3 medians 27,233 (Oracle) and 30,739
  (Groundhog). (7) Seed stages: FL and UT moved to the old to_date pin
  this week (with AK, CA, HI, PR, WA); next LA 25%, NV 21%, TX 20%.
  (8) The engine (first round on public PyBNF), Oracle 11-07 to 11-14:
  medians moved with the data (h2/h3 shift over the surprise 0.97,
  0.82-1.08; baseline 1.06), lower half 0.95 h0 / 0.97 h3 (baseline
  0.93), growth 1.30 to 1.31; the 95% widths 1.07-1.08, the level change.
  Nothing reads as the engine. (9) tasks.json: still Thursday (end -2),
  11 PM ET. THE FIELD SO FAR: 8 other teams; 6 of them (docxology,
  HallAI, Emory, GT_Influencers, influcast, ACCIDDA) committed Tuesday
  or Wednesday, before the 11-07 week was posted, so where the newest
  week fell (Illinois 152 to 110, Nebraska 21 to 11) their h0 medians
  sit 2-3.5x above it, and the comparison mostly measures the data gap.
  US h3 medians among them 6,524 to 29,155 (middle about 18,000); ours
  with ACCIDDA and Emory at the top. The Groundhog's flat states agree
  with the field at h0 (CA 1,633 against 1,572-1,864) and sit high at
  h3 (CA 3,717 against 1,345-2,534; Hawaii 184 against 38-114). Rerun
  around 22:00 UTC when more teams with this week's data are in.
- 2026-11-12 (14:48 UTC): THE WEEK ENDING 2026-11-07 IS ON cdcepi main.
  Annabella Hines's merge e8e87a56 (#4055, 09:46 ET, 14:46 UTC);
  this lane's 5-minute watch caught it and the hourly check is deleted.
  Round 2026-11-14 can run; the deadline is still Thursday (tasks.json
  submissions_due end -2 on the same commit), 11 PM ET by the README,
  23:59:59 ET for the automated check. 53 locations for 11-07, none NA.
  US 9,395 (2.76 per 100k), up 9% on 10-31; 10-31 was revised up from
  8,245 to 8,583 (136 revised cells in all, mostly 10-31 and 10-24, as
  usual backfill). The population check's estimate on this data (q0.99
  about 1.3 x 10x the larger level, over 0.1% of population): Puerto Rico
  1.07 (weeks 236, 294, 262; larger level 264; limit 3,203), Louisiana
  0.85 (171, 246, 300), Florida 0.71, Hawaii 0.60. So Puerto Rico is
  still the likely RED; Louisiana is now the one to watch. No location
  has 0 in both earlier weeks, so the gate's floating-point edge (fixed
  in 935fd08, not on main) cannot arise this round. Cutoff suggested to
  Ely: files to this lane by 9 PM ET, the pull request by 10 PM ET.
- 2026-11-11 (20:19 UTC): THE LEVEL SETTING IS ON main (App; checked here).
  Ely merged #5 (dev into main) as dcef8bee; main and dev (90a3a4e8, with
  #6's test-only fix for GitHub's ubuntu-26.04) have the same tree, and
  main's flubnf/tailcap.py carries LEVEL_CHOICES. Ely's laptop is on
  dcef8bee, so this round's run record should name app sha dcef8bee. At
  the run Ely sets cap 10 and level larger by hand (the form restores 15
  and mean); the review's tail_cap check confirms it. This lane's gate fix
  (935fd08) is not on main: it waits on this branch for a later merge,
  and today's data cannot reach its edge. PRs #1-#4 stay unmerged until
  this round's files are in. The round still waits for the week ending
  2026-11-07 on cdcepi main (hourly check, last at 19:41 UTC: not yet).
- 2026-11-11 (18:16 UTC): ROUND 2026-11-14 READINESS (App's check of
  ~18:15 UTC), ANSWERED POINT BY POINT; Ely decides the open points.
  (1) THE HUB'S POPULATION CHECK IS 0.1%. Confirmed on cdcepi main:
  validations.yml max_hosp_popn_frac, popn_frac 0.001
  (cstm_check_tbl_value_max_popn_frac: a quantile value above 0.001 x the
  location's population fails; equal passes). FluBNF's app/core/hubcheck
  (0.30) misses it; this lane's scratchpad tools/popn_check.py reproduces
  it. Round 11-07 as submitted: Puerto Rico h3 q0.99 3,125 of 3,203
  (0.976) in the Groundhog, 2,667 (0.833) in the Oracle; Florida 0.58.
  The cap bounds the 97.5% quantile, not the 0.99: in those Puerto Rico
  blocks q0.99 ran 1.23-1.32x q0.975. Estimate on data through 10-31
  (q0.99 about 1.3 x 10x the larger level, over the limit): Puerto Rico
  1.19 (the larger level 294, so the 97.5% may reach 2,940 and the 0.99
  about 3,800 against 3,203; 0.96 on the mean), Florida 0.67, Louisiana
  0.66, Hawaii 0.62. So a RED on Puerto Rico is likely wherever its upper
  tail reaches the cap. The review runs the check on both files and gives
  Ely the list. Ely's options: accept the RED and the hub team's review;
  leave Puerto Rico out of the failing file(s); or clip at 0.1% (a new,
  unregistered change). This lane's suggestion: leave it out of the
  failing file, the practice we already use, no new method.
  (2) THE FORM OPENS AT 15x AND THE MEAN (last_form.json from 11-04): Ely
  sets 10 and larger by hand. Catch: the run record's tail_cap (n 10,
  mode shrink, level larger, levels pf and analogue larger, cells above 0
  for both), and the files themselves: no h3 97.5% above 10x the larger
  level (half an admission allowed), and some blocks between 10x the mean
  and 10x the larger where the last week is above the mean, which a run
  on the mean cannot produce.
  (3) THE ENGINE COMPARISON. Agreed: the 95% widths now mix the engine
  and the level change. Definition (left out of the 2026-11-10 entry):
  the ratio of log(q97.5/q2.5), q2.5 floored at 1, new round over old at
  the same horizon, median over states (h0 0.88, h3 0.89 on 10-31 to
  11-07). Added the lower half, log(q50/q2.5), which the upper cap never
  touches: on 10-31 to 11-07, h0 0.93 (10th-90th 0.83-0.99), h3 0.93
  (0.85-1.06). For the engine the review reads the medians (the shift
  over the newest week's surprise, 1.06 on 10-31 to 11-07) and the lower
  half; the 95% widths are reported, not read as the engine's.
  (4) CODE: noted; the laptop runs #5's merge commit. This lane's gate
  fix (935fd08, below) is on its branch for a later merge; today's data
  cannot reach the edge.
  (5) THURSDAY: tasks.json is re-checked on cdcepi main before the pull
  request. The card changes (A, B, C under Open) go as their own hub pull
  request after the forecast files are in. Agreed.
  (6) FOR ELY, this lane's input:
  - Cutoff: the full review (structure, hub checks with the 0.1% check,
    the gate, Spencer's flags, flat or higher, state by state, the
    engine, the run record) takes about 30-45 minutes from the files. If
    the files reach this lane by 9 PM ET (02:00 UTC Friday), the full
    review without the member table; the pull request opens by 10 PM ET
    (03:00 UTC) at the latest, an hour before 11 PM ET for the validation
    and one recommit.
  - Waiting for three members: suggest not. Last round they arrived
    between 21:25 UTC Wednesday and 01:00 UTC Thursday, two hours before
    that deadline; with Thursday's deadline, likely Thursday evening. The
    member table runs on whatever is in (epymorph usually first), with
    last week's members as a guide, and the 1.5x rule applies before the
    pull request if three are in by the cutoff (how to read it: Open,
    2026-11-05).
  - Hub names: rounds 10-31 and 11-07 used Ely's -modified uploads
    renamed here (contents unchanged, sha256 recorded); both routes have
    worked. Same as last week unless Ely prefers the console's override.
  - Fork access: a dry-run push to elyfmiller/FluSight-forecast-hub
    (FluBNF_submission) went through today; the real push confirms it.
- 2026-11-11 (17:12 UTC): ROUND 2026-11-14 DEADLINE MOVED TO THURSDAY;
  NO NEW TARGET DATA YET (from App, checked here on cdcepi main). Hub
  commit d0357402 (2026-11-06, "Temporary submission deadline edit"):
  tasks.json submissions_due end -2 (was -3), so the automated check
  closes Thursday 2026-11-12 23:59:59 US/Eastern (admin.json); the
  README's stated time is 11 PM ET, the one to aim for. The hub's
  target-hospital-admissions.csv still ends at the week of 2026-10-31
  (17:12 UTC today, Veterans Day); its update is manual, so it most
  likely lands Thursday (inferred, not announced). The round runs only
  once the target data includes the week ending 2026-11-07; the files are
  not built on the 10-31 data. FluBNF's Output-page deadline badge reads
  the vendored app/core/assets/flusight-tasks.json (end -3) and will call
  the round closed after 11 PM ET tonight: display only, and the vendored
  copy is not edited for a temporary change. The level knob's merge
  (this branch) still waits on Ely, with a day more for it.
- 2026-11-11 (07:27 UTC): THE ORACLE KEEPS `larger`; THREE POINTS FROM
  APP FOR TODAY'S REVIEW. The Model lane's check on the PC (model.md, For
  other lanes, 07:10 UTC, dev 13e6b969): output.tail_level larger for
  both members, 10x, mode shrink, not larger_groundhog; on the Oracle's
  own October rounds the larger level costs the two members alike.
  (1) CORRECTION to the 07:02 entry: the gate can fail on floating point
  at exactly 30x. With weeks 0, 0, x the capped h3 97.5% is 10x, and
  10x / (x / 3) comes out 30.000000000000004 for 511 of x = 1..5000
  (13, 26, 29, 49, ...); scripts/sense_check.py fails on ratio > 30
  while printing "30x" (App reproduced it end to end: "FAIL (1 at
  horizon 3): Vermont 30x"). Not possible today: the two weeks before
  today's last week (10-24, 10-31) are at least 4 in every state (the
  minimum is the District of Columbia's 4), so every ratio is well under
  30. The fix, a tolerance (3 x upper > 30 x the three weeks' sum, or
  ratio > 30 (1 + 1e-9)), comes in a commit after Ely merges this branch
  (Open), since App tested the branch at f2674500.
  (2) THE REVIEW CHECKS THE RUN RECORD'S tail_cap: n 10, mode shrink,
  level larger, levels pf larger and analogue larger, and cells above 0
  for BOTH pf and analogue. app/ui/pipeline.py builds the observed weeks
  inside a try/except that passes; if that block failed, every limit
  would be NaN and the cap would do nothing while the record still says
  larger. The cells counts include the US blocks. (App ran the branch's
  obs and cap blocks on the October rounds: the Model lane's arms
  exactly, 0 values differ.)
  (3) THE MEASURE: this lane's 2026-11-04 "relative WIS" figures (10x
  against 15x, the mirrored shrink) are pairwise relative skill against
  every team (scripts/dashboard_score.py, the dashboard's measure). The
  Model lane's amendment 2 uses a ratio of WIS sums against
  FluSight-baseline; per-cell WIS is the same, and the method explains
  most of the 0.014-0.017 gap on the Oracle. Name the measure when
  quoting either.
- 2026-11-11 (07:02 UTC): THE ROUND'S CHECKS ON THE LARGER LEVEL (Decided,
  2026-11-11). The Model lane checked the knob against its cap screen
  before the merge: the same limits, 0 of 28,416 differ (model.md, For
  other lanes, 06:30 UTC). For today's review: the cap check reads the
  limit as 10x the larger of the last reported week and the three-week
  mean (this lane's scratchpad tools/shape_scan.py, CAP_LEVEL=larger by
  default, CAP_LEVEL=mean for the old reading); the run record's tail_cap
  should name level larger and each member's level (pf and analogue
  both larger, or pf mean under larger_groundhog). Unchanged on purpose:
  the gate (scripts/sense_check.py, h3 97.5% over the three-week mean,
  30x) and Spencer's red flag (over the last week, 30x). The larger level
  cannot trip the gate: the last week is at most three times the
  three-week mean that contains it, so 10x the larger is at most 30x the
  mean, and exactly 30x only where the two earlier weeks were 0 (in
  floating point that exact case can read just over 30 and fail the gate;
  corrected in the entry above). Before
  the review: the Model lane's answer on the Oracle (model.md, For other
  lanes) and the Engine lane's notes.
- 2026-11-11 (05:39 UTC): THE TAIL CAP'S LEVEL KNOB, CODED (the Model
  lane's request at Ely's word, "Yes, ask Submission"; docs/team/model.md,
  For other lanes, 2026-11-11 05:20 UTC). On the branch
  assited_dev/bold-sagan-kfw8gg (dev merged in at 245e70d7, then 40b99a1),
  for Ely's merge into dev. output.tail_level, beside output.tail_mode:
  mean (the last three reported weeks' mean, the registered form and the
  default, unchanged), last (the last reported week), larger (the larger
  of the two), and larger_groundhog, the per-member form the Model lane
  said a one-member choice would need (the Groundhog on the larger, the
  Oracle SIHRS on the mean). flubnf/tailcap.py: cap_level, last_level,
  member_levels, limit_for(level=); app/ui/pipeline.py takes each
  member's limit from the same obs and records level and levels in the
  run record's tail_cap; app/core/knobs.py registers it (NOT_IN_RETRO,
  like the cap); docs/ORACLE-SIHRS.md has a paragraph. With the default,
  the cap's limits and files are as before. Tests (tests/test_tailcap.py):
  each level on a plain series; Delaware's jump (8, 13, 48: 10x is 230 on
  the mean, 480 on last and larger); zero or unknown levels mean no cap;
  the per-member choice; a Delaware-like block the mean cuts and the
  larger spares, in both forms. The Methods page's note count goes 11 to
  12 (app/tests/test_methods_polish.py). Full suite: 4813 passed, 221
  skipped, none failed. Not changed: the weekly report's h3 figure and
  the gate (scripts/sense_check.py) stay on the three-week mean, and the
  historical ceiling keeps its own recent level. Ely's to decide: the cap
  n (10x now), the level today's run uses, and whether the Oracle SIHRS
  takes it (larger_groundhog if not). For the laptop the branch has to
  reach the code the run uses (dev, then main as usual).
- 2026-11-11 (02:33 UTC): THE REPOSITORY MOVE IS DONE (App lane). The
  remote stays github.com/elyfmiller/flubnf; the old repository is
  elyfmiller/flubnf-archive-2026-11, archived (not "flubnf-archive" as
  the entry of 2026-11-10 says). This branch: old cc24e81, now 6191c75,
  files identical (same tree). This lane's session clone and its dev
  worktree were fetched with --prune and reset to the new repository
  before this push (the branch, local main and the worktree); no old
  commit stays on a local ref. Old commit ids map to new in
  docs/archive/commit-map-2026-11.txt on dev; the ids these notes cite
  from 2026-10-09 on are old ids. Pull requests were renumbered: #93 is
  #1, #104 #2, #105 #3, #106 #4. The public engine wheel is back at the
  same URL with the same sha256. The FluSight hub pull request is
  unaffected.
- 2026-11-11 (01:30 UTC): THE ENGINE LANE'S 11-07 GATE PASSED (read in
  docs/team/engine.md on dev, 6647862, before the move). Round 2026-11-14
  runs on the public engine; no fallback. The PC's private engine
  reproduced the submitted 11-07 Oracle file exactly (0 of 4,692 values
  differ); the public run sat within the noise of a reseeded private run
  on every measure (within 1.15x); public medians 0.25% higher on
  average against 0.01% for the reseed (passed on its 0.01 floor,
  reported for the 11-18 side-by-side); 159 of 159 cells ok; Hawaii and
  Delaware alike on both engines. Time: 820 s public against about 385 s
  private on the PC (2.1x; the console's PUBLIC_COST_RATIO is 2.4), so
  allow 2.1-2.4x the laptop's usual run. Wednesday's review still sets
  the Oracle against round 2026-11-07 (entry below); expected: an
  ordinary week's movement. Freeze for the move from 01:45 UTC: nothing
  pushed to elyfmiller/flubnf until the App lane says it is done, then
  every copy is reset first (entry below).
- 2026-11-10 (17:56 UTC): THE REPOSITORY MOVES TONIGHT (from the App
  lane), before Wednesday's round. elyfmiller/flubnf becomes a new
  repository with the same name; the old one becomes
  elyfmiller/flubnf-archive. Eight commits that named Claude take Ely's
  name; the files are identical, but every commit id from 2026-10-09 on
  changes, so the commit ids these notes cite from that date on are the
  archive's. This branch (assited_dev/bold-sagan-kfw8gg, the card draft
  under Open) is carried as it stands at the freeze; this entry is its
  last change before the move. After the move, every copy of this lane
  (the session clone and its dev worktree) runs `git fetch origin` and
  `git reset --hard origin/<branch>` against the new repository before
  any push: a push from an old copy would bring the old commits back.
  Wednesday's submission runs from Ely's laptop on the new clone.
- 2026-11-10 (16:18 UTC): WEDNESDAY'S ROUND, FROM THE APP LANE (second
  message). Round 2026-11-14 submits from Ely's laptop on the public
  engine, once Ely has merged #101 and opened FluBNF twice (the second
  open installs the engine). If the round looks wrong,
  `./setup_engine.sh --private` on the laptop is the way back and the
  round runs on the private engine. Today the Engine lane reruns round
  2026-11-07 on the public engine and sets it against the submitted
  private files, state by state; the result goes on its notes branch.
  Not there yet at 16:18 UTC (engine-public's newest commit is 00:40
  MST, docs/team/engine.md has no 2026-11-07 comparison). Read it before
  Wednesday's review: same data, same round, only the engine changed, so
  it is the direct measure; this lane's week-to-week baseline (entry
  below) is the second one. Ely approves the card's engine clause in the
  hub pull request (Open, 2026-11-10).
- 2026-11-10 (15:41 UTC): THE ENGINE SWITCH IN WEDNESDAY'S REVIEW (round
  2026-11-14, the first on public PyBNF; the App lane's request). Done on
  the branch assited_dev/bold-sagan-kfw8gg while #101 (dev to main) is
  open; nothing pushed to dev. On top of the state-by-state review
  (2026-11-05), the Oracle SIHRS file (as uploaded, before any leave-out)
  is set against round 2026-11-07's, which ran on the private engine:
  where the two rounds share a target week (new h0-h2 against old
  h1-h3), how far the medians moved against how far the newest week
  explains (the newest week over the old h0 median), the 95% widths at
  the same horizon, and the implied growth to h3. docs/ENGINE.md expects
  the switch to act like a change of random numbers (the same draws on
  144 of 144 cells given the same random inputs; total WIS 1.0013x), so
  the shifts should look like an ordinary week's. The ordinary week, on
  the private engine with the same settings (the 10x shrink, narrowing
  0.7, the weight one quarter), 2026-10-31 to 2026-11-07, 46 states:
  the newest week over the old h0 median 1.20 (10th-90th 0.87-1.66); the
  h2-against-h3 move over that 1.06 (0.90-1.23); 95% width new over old
  0.88 at h0 (0.78-1.07), 0.89 at h3 (0.75-1.04); implied weekly growth
  1.27 then 1.31. Only Idaho and South Dakota moved more than 1.5x
  beyond what the data explain. The earlier weeks changed the cap and
  the narrowing, so their widths are no baseline. A clearly wider spread
  than that, or many states beyond 1.5x, goes to Ely with the files.
  The check is this lane's scratchpad tools/engine_shift.py (truth, old
  file, new file); like the other round checks it should move into
  scripts/ (Open).
- 2026-11-05 (02:37 UTC): ROUND 2026-11-07 STANDS AS MERGED (Ely: too
  late to drop; more rigorous checking from next week). FOR THE NEXT
  ROUND (2026-11-14, run Wednesday 2026-11-11) AND FUTURE AGENTS OF THIS
  LANE, what happened and what to do differently:
  - Timeline (UTC): files to the fork 19:25 Wed; #3995 opened 19:44; the
    state-by-state plausibility review only at 19:55, after the pull
    request; the Groundhog's Hawaii dropped and recommitted about 21:45;
    merged before 23:27; the other members' files: only epymorph at
    21:25 Wed, all five on cdcepi main by 01:01 Thu. So the member table
    could only run after the merge, when any change needs a new hub pull
    request that Ely must open.
  - What slipped through: Groundhog rises in states whose data are flat
    or falling. Hawaii (dropped), Alaska (observed 0.97/week; 12 to 36
    at h3), Montana (1.01; 27 to 97), Washington (1.12; 179 to 766, the
    Oracle 323). All four showed in this lane's review and again in the
    member table.
  - Next round, before anything goes to the fork: (1) the state-by-state
    review on both models: each model's implied weekly growth to h3
    against the observed growth over the last 3 weeks, the two models'
    h3 medians against each other (1.5x), and any rise where the data
    are flat or falling; (2) the member table on whatever members are
    in (epymorph usually first), with last week's member files as a
    guide, rerun as the rest arrive; (3) the list goes to Ely with the
    files, so locations are dropped before the pull request, not after.
  - Read the member table with each member's growth beside it: this
    week the others' median was pulled low by two near-plateau members
    (implied weekly growth FourCAT 1.11, epymorph 1.14; observed 1.25),
    so 21 locations flagged, many in line with the data. See Open.
- 2026-11-05 (01:02 UTC): ROUND 2026-11-07 MEMBER TABLE (all five other
  members in, from cdcepi main), run on the merged pair. No red flags
  (Copycat the widest member, typical 17.5x); flat or higher everywhere.
  The rule flags 21 locations. Oracle (typical 1.10x the others), 8 of
  51, all near the line: DC 0.61, Maine 0.61, Vermont 0.65, New Jersey
  1.58, South Dakota 1.60, Idaho 1.62, Alabama 1.63, Puerto Rico 1.64.
  Groundhog (typical 1.28x), 13 of 52: Nevada 1.53, California 1.55,
  Wisconsin 1.59, Idaho 1.59, New York 1.61, Connecticut 1.63, Oregon
  1.70, Puerto Rico 1.78, Montana 1.90, Maine 1.95, Delaware 2.00,
  Washington 2.30, Alaska 2.40. The others' median is pulled low this
  week: implied weekly growth to h3 (typical state) FourCAT 1.11 and
  epymorph 1.14 against INFLAenza 1.22, the Oracle 1.30, ABERT 1.32, the
  Groundhog 1.34, Copycat 1.42; observed 1.25. Several flags sit with
  the data (South Dakota observed 1.79/week, Delaware 1.75, Idaho 1.54,
  New Jersey 1.53). Three do not: Alaska (observed 0.97/week; Groundhog
  12 to 36), Montana (1.01; 27 to 97) and Washington (1.12; 179 to 766,
  the Oracle 323). The round is merged, so any change needs a new hub
  pull request from FluBNF_submission before 03:00 UTC; Ely decides.
  Staged, hub check GREEN: stage_rule (Oracle 43, Groundhog 39) and
  stage_c (the Groundhog without Alaska, Montana and Washington, 49; the
  Oracle unchanged).
- 2026-11-04 (23:27 UTC): ROUND 2026-11-07 MERGED: #3995 is in cdcepi
  main (seen at 23:27 UTC, main 6d17ab8 contains cec8608). The files on
  main are byte-identical to the checked pair: GroundHogCGR 52
  locations (0de90710...), OracleSIHRS 51 (9402fb92...). The 01:00 UTC
  member table still runs; with the round merged, a flagged location
  would need a new hub pull request before 03:00 UTC, which waits on Ely.
- 2026-11-04 (22:11 UTC): ROUND 2026-11-07, VALIDATION PASSED ON THE
  RECOMMIT (Ely: both commits on #3995 green; not yet merged by the hub
  admin). Before that, checked here: #3995's merge with cdcepi main
  (bd63a14 over 487bc2a) adds exactly our two files, byte-identical to
  the checked pair, and the Python hub check is GREEN on both against
  main's tasks.json. The hub's own check results stay unreadable from
  this session (403). Next: the member table at 01:00 UTC; the git watch
  records the merge.
- 2026-11-04 (21:47 UTC): ROUND 2026-11-07, THE GROUNDHOG'S HAWAII LEFT
  OUT (Ely) AND RECOMMITTED (cec8608 on FluBNF_submission; #3995 now
  heads there). Hawaii peaked at 86 (week ending 10-17), then 67 and 54;
  each newest week has since been revised up by about 4, so 54 likely
  ends near 58, still falling (two falling weeks, not three as told to
  Ely earlier). The Groundhog's medians 58, 80, 104, 141 (h3 95% 20-690)
  against the Oracle's left-out 44, 47, 51, 57 and epymorph's 61, 52, 44,
  36. Since the peak the Groundhog has called a rise in Hawaii every
  round and run about 1.3-2.3x high (round 10-17: 88 for the week that
  came in at 67, 123 for the one at 54; 10-24: 90 for 67, 109 for 54;
  10-31: 66 for 54), though the observed weeks stayed inside its wide 95%
  bands. The new Groundhog file is the submitted one minus Hawaii's 92
  rows (52 locations, sha256 0de90710...); the Oracle file is unchanged
  (9402fb92...). Checks on the pair: hub check GREEN for both, gate PASS,
  no red flags (the Groundhog's widest is now 11.7x, Alaska), flat or
  higher everywhere; the member table still waits (only epymorph in at
  21:25 UTC). round-2026-11-07/in holds the new pair for the 01:00 UTC
  member table; the git watch on #3995 restarted on cec8608 (a container
  restart had stopped it). Neither model forecasts Hawaii this round.
- 2026-11-04 (19:55 UTC): ROUND 2026-11-07, VALIDATION PASSED (Ely: the
  hub's checks are green on #3995); THE SUBMITTED FILES REVIEWED FOR
  PLAUSIBILITY. The files at the pull request's head (10589b5) are
  byte-identical to the checked ones. As a whole they are plausible: the
  Oracle's medians continue the observed rise (implied weekly growth to
  h3 1.30, typical state, against 1.25 observed over the last three
  weeks; US 10,783 to 25,408, the sum of its state medians 23,240 at h3),
  the Groundhog's a little faster (1.34; US 9,619 to 26,293); the last
  week sits inside every h0 95% band; no h3 top above 12.8x the last
  week. The Groundhog lifts slowly growing states to the national pace
  (forecast growth more than 1.15x the observed rate in 14 states), and
  three of them stand out: Hawaii (weeks 78, 86, 67, 54, falling; medians
  58, 80, 104, 141; epymorph 61 to 36; last week 2.04x the members), Montana
  (27 last; medians 30 to 97; the Oracle 43, epymorph 24) and Alaska (12
  last; 14 to 36; the Oracle 14, epymorph 12). The Oracle runs below the
  Groundhog in the old-pin and small states (h3 Alaska 0.39x, Washington
  0.42x, Montana 0.44x, Maine 0.45x). The member table, once three other
  members are in, decides under the rule; a flagged location means a
  recommit to FluBNF_submission, which updates #3995 and reruns the
  validation.
- 2026-11-04 (19:44 UTC): ROUND 2026-11-07, HUB PULL REQUEST #3995 OPENED
  BY ELY (cdcepi/FluSight-forecast-hub#3995, from
  elyfmiller:FluBNF_submission, head 10589b5). GitHub's test merge
  (3747e66, on cdcepi main 42725dd) adds only our two files. This
  session cannot read the hub's checks or comments (the GitHub API and
  pages for cdcepi are closed to it, and attaching the repository was
  refused); it watches the pull request by git (a head change, the merge
  ref, the merge into main), and the hub's "Hub Submission Validation
  (R)" result comes from Ely or the merge.
- 2026-11-04 (19:25 UTC): ROUND 2026-11-07 COMMITTED TO THE FORK AT 10x
  (Ely's choice; Decided). FluBNF_submission on elyfmiller's fork:
  commit 10589b5 "NAU_PyBNF forecast 2026-11-07 (EW44): upper tail
  shrunk to 10x for both models (Oracle without Delaware and Hawaii)",
  authored as Ely, on top of b71aadb (last week's fork sync, already in
  cdcepi main); pushed without force. The Oracle file is Ely's 10x upload
  minus Delaware and Hawaii (51 locations, sha256 9402fb92...), the
  Groundhog file Ely's 10x upload (53, c82858ea...); both on the fork
  byte-identical to the checked ones. Against cdcepi main 42725dd the
  branch merges cleanly and adds only those two files. The fork clone is
  back at /home/user/flusight-forecast-hub (shallow, sparse). Ely opens
  the hub pull request:
  https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  The member table runs once three other members are in (a watcher; the
  6 PM Arizona check-in at 01:00 UTC runs it regardless); a location it
  flags would mean a recommit, Ely decides. The deadline is 8 PM Arizona
  time (03:00 UTC).
- 2026-11-04 (19:20 UTC): ROUND 2026-11-07 AGAINST EPYMORPH (the only
  other member in at 19:17 UTC, cdcepi/FluSight-forecast-hub#3981);
  THE GROUNDHOG'S DELAWARE; ELY ON THE TWO-SIDED CAP.
  - Ely (2026-11-04): the cap should act in both directions, above and
    below the median, above all in the middle of the exponential rise;
    the work comes later (Open). Ely is moving the agents' runs to the
    Windows machine, since other lab members need the Mac Studio.
  - Widths at 10x are in epymorph's range: the h3 97.5% over the last
    week, typical state, Oracle 7.3x, Groundhog 7.5x, epymorph 7.5x (h0
    1.9x, 2.1x, 2.9x); the 2.5% over the last week at h3 0.39, 0.46,
    0.29. At 15x our h3 top is 10.9x and 11.2x, about 1.45x epymorph's.
    Our bands are narrower than epymorph's about our own medians (h3 95%
    width over the median 2.64 and 2.28 against 4.05) because our medians
    are higher.
  - Medians agree at h0 and h1 (ours over epymorph's, typical state:
    Oracle 0.93 and 1.05, Groundhog 0.87 and 1.11; our median inside
    epymorph's 50% band in 39 to 45 of 52 states) and part at h2 and h3
    (Oracle 1.26 and 1.62, Groundhog 1.45 and 1.95; at h3 more than 1.5x
    apart in 34 and 39 states). US medians h0 to h3: epymorph 11,119,
    12,009, 12,754, 12,824; Oracle 10,783, 14,198, 19,021, 25,408;
    Groundhog 9,619, 13,709, 19,003, 26,293. The split is the shape:
    median growth per step, typical state, epymorph 1.32, 1.13, 1.07,
    1.03 (a plateau), the Oracle 1.27, 1.30, 1.30, 1.31 (the rise
    continued), the Groundhog 1.14, 1.43, 1.37, 1.42. Epymorph also ran
    low at long horizons last week (round 10-31, h3 0.72x the other four
    members' median, 0.81x the ensemble's). Last week's h0 medians all
    sat under the truth (10-31 over the h0 median, typical state:
    epymorph 1.08, ensemble 1.14, Oracle 1.21, Groundhog 1.33); the
    Groundhog's first step is again the lowest (1.14x the last week).
  - The Groundhog's Delaware is the only state whose median stalls at h3
    (56, 108, 141, 142) after strong early growth; Delaware jumped 3.7x
    in its last week, and its donor weeks after such a jump flatten.
    Epymorph's Delaware h3 median is about 63, the Oracle's 225.
- 2026-11-04 (19:11 UTC): ROUND 2026-11-07, THE 15x PAIR CHECKED; THE
  POST-PROCESSING CHAIN CHECKED FOR THE "CUT" LOWER BANDS (Ely: the bottom
  quantiles look cut off rather than shrunk like the top; is the inverse
  of the cap applied, and is the post-calibration step sound?).
  - The 15x pair (same run settings, tail cap 15): both files 53
    locations, GREEN on app.core.hubcheck, gate PASS (h3 15.0x typical
    and at most), no red flag (h3 97.5% over the last week: Oracle 10.9x
    typical, widest Rhode Island 16.1x; Groundhog 11.4x, widest Alaska
    17.2x); US h3 Oracle 5,030-25,408-98,000, Groundhog
    4,469-26,293-98,000. Flat or higher: the Oracle fails in Hawaii only,
    as at 10x. Delaware at 15x: the Oracle 16 to 102 at h0 (median 77)
    and 18 to 345 at h3 (225), the Groundhog 11 to 109 and 17 to 345; no
    location's upper half is squeezed flat; the h0 band leans upward
    again (upper half over lower half, typical state: Oracle 1.42 against
    0.93 at 10x, Groundhog 2.20 against 1.27). Widths against the NAU
    members (h3 97.5% over the last week, typical state): ours 7.4x and
    7.6x at 10x, 10.9x and 11.4x at 15x; epymorph today 7.6x; last week's
    members 6.8x (FourCAT) to 10.0x (epymorph), Copycat 17.6x. Member
    table: only epymorph in at 19:09 UTC.
  - The chain, step by step. (1) The tail cap acts above the median only
    and no inverse is applied below it: between Ely's 10x and 15x files
    every median and every level below the median is identical (212 of
    212 blocks, both models). (2) The narrowing (oracle.narrow 0.7, the
    Oracle only) is symmetric on the log scale, q' = m (q/m)^0.7 for every
    level, so it lifts the lower edge rather than cutting it: undone on
    Delaware's Oracle, the 2.5% is about 8 at h0 and 6 at h3 against 16
    and 18 submitted. (3) The output floor (app/core/floor.py) adds
    Poisson(0.35) noise to the samples; it shows only near zero (the
    Oracle's 1% is 0 in 26 blocks of 9 small jurisdictions). The steps do
    what they are documented to do.
  - What looks cut is the forecasting sample's own lower edge: the 2.5%
    stays flat or falls across the horizons while the median climbs (the
    Oracle in 45 of 53 locations, e.g. Alabama 124, 120, 111, 99 under
    medians 223 to 558; the Groundhog in 36, e.g. Colorado 43, 43, 44, 43
    under 110 to 303). The Liu-West filter's sample keeps trajectories
    at the pre-rise level, and the Groundhog's donors include seasons
    that stalled; with the top shaped by the cap and the bottom left as
    the model drew it, the fan's lower edge reads as a straight cut. The
    same lower-half width is the 2026-10-28 handoff to the Model lane.
  - The shrink mirrored onto the lower half (each location's cap exponent
    applied to every level, both halves; a post hoc check on our
    as-submitted rounds 10-10, 10-17 and 10-24, truth through 10-31, the
    hub's target data in the oracle-output form): states relative WIS,
    Oracle 15x 0.670 one-sided against 0.656 mirrored, 10x 0.646 against
    0.620; log scale 0.627 against 0.598 and 0.633 against 0.589;
    Groundhog 15x 0.669 against 0.650, 10x 0.631 against 0.597, log 0.557
    against 0.542 and 0.561 against 0.534. The mirror trades 0.9 to 1.7
    of spread for 0.3 to 0.9 more above truth per state forecast. Three
    October rounds, files that predate the narrowing: a lead for the
    Model lane's replay screen (For other lanes), not a change for this
    round.
  - Staged (recommendation, Ely decides between the pairs): at 15x, the
    Oracle without Hawaii (52 locations; the upload minus 92 rows byte
    for byte, sha256 e43ccf23...) and the Groundhog as uploaded
    (fc45b8d6...); at 10x, the pair staged at 18:54 UTC (the Oracle
    without Hawaii and Delaware). Both stagings GREEN, gate PASS, no red
    flag, flat or higher everywhere.
- 2026-11-04 (18:54 UTC): ROUND 2026-11-07, THE 10x PAIR CHECKED (Ely's
  run: app build 9d4520d, seed season_total_early, weight 0.25,
  narrowing 0.7, tail cap 10 shrink; data through 2026-10-31). Both
  files: 53 locations, horizons 0-3, 212 monotone whole-number blocks;
  GREEN on app.core.hubcheck against cdcepi main's tasks.json; gate PASS
  (h3 10.0x typical and at most); no red flag (h3 97.5% over the last
  week: Oracle 7.4x typical, widest Oregon 11.1x; Groundhog 7.6x, widest
  Hawaii 12.8x). Oracle h0 medians 1.27x the last week (10th-90th
  1.06-1.43), Groundhog 1.15x (1.08-1.23); the last week inside the h0
  95% band everywhere; US h3 Oracle 5,030-25,408-65,333, Groundhog
  4,469-26,293-65,333. Flat or higher: the Oracle fails in Hawaii
  (medians 44, 47, 51, 57 against a last week of 54; on the old pin),
  the Groundhog passes everywhere; CA and WA (on the old pin from this
  week) pass, with the Oracle's h3 medians at 2.07x and 1.80x the last
  week against about 2.85x elsewhere. The member table: only epymorph
  in at 18:51 UTC (cdcepi/FluSight-forecast-hub#3981).
  - Ely: the quantiles below the median look off in places like
    Delaware. Delaware's last week jumped from 13 to 48, 2.09x the
    three-week mean (23) that sets the cap, so the 10x limit is 230. The
    Oracle's h3 median before the cap is 225 (95% 18 to 1,334); the
    shrink takes the exponent its worst horizon needs (0.01) to every
    horizon, so the Oracle's Delaware band has no upper half left (h0:
    2.5% 16, median 77, 97.5% 78). The Groundhog's Delaware (exponent
    0.29) keeps its upper half; its lower half is lumpy (25% to 50%
    levels 51 to 56, then 11 at 2.5%) and its lowest levels fall from h1
    to h2.
  - Beyond Delaware: the 10x shrink acts in nearly every state this
    week, because growth (the last week 1.30x the three-week mean,
    typical state) carries the h3 medians toward a limit set on the
    lagging level. Exponent by location (1 = untouched; from the
    report's before-cap 95% bounds): median 0.54 for both models; under
    0.5 in 22 Oracle and 17 Groundhog states. The lower half is never
    touched, so the h0 band turns lopsided downward: the width below the
    median over the width above, typical state, Oracle 0.49 before the
    cap and 1.09 after, Groundhog 0.32 and 0.79; the Oracle's h0 lower
    half is the wider one in 29 of 52 states. On the WIS spread term,
    states: Oracle 17.3 below the median and 15.9 above, Groundhog 18.6
    and 16.3; last week the ensemble was 8.8 below and 11.6 above.
    Estimated at 15x from the same before-cap bounds: median exponent
    0.74 Oracle and 0.79 Groundhog, under 0.5 in 3 and 0 states, lower
    over upper 0.71 and 0.46; Delaware's Oracle exponent 0.24.
  - Staged (recommendation, Ely decides): the Oracle file without Hawaii
    (flat or higher) and Delaware (no upper half), 51 locations, the
    upload minus those 184 rows byte for byte (sha256 9402fb92...);
    the Groundhog file as uploaded (c82858ea...). Both GREEN, gate PASS,
    no red flag, flat or higher everywhere. The member table runs again
    once three other members are in; the deadline is 8 PM Arizona time
    (03:00 UTC).
- 2026-11-04 (16:59 UTC): ROUND 2026-11-07 PREPARATION: THE NEW WEEK, THE
  SEED STAGES, 10x AGAINST 15x ON THIS SEASON'S SCORED WEEKS (Ely runs
  both today and compares; the choice stays with Ely and the PI); THE
  ROUND TOOLS REBUILT.
  - The data (cdcepi main d3586ac, merged 16:56 UTC; through 2026-10-31):
    US 8,245, 1.30x the week before (6,331; that week revised up 5.4%
    from 6,006); states median 1.39x (10th-90th 0.99-1.91); the 10-24
    week revised up a median 3.7% across states (0.81-2.80). The newest
    week fell 20% or more in New Mexico (50 to 37), Oklahoma (69 to 52)
    and Rhode Island (16 to 9). No location is missing the week.
  - The seed stage (resolve_state, season_total_early, on this vintage):
    AK, CA, HI, PR and WA are on the old to_date pin. CA and WA crossed a
    quarter of their expected totals this week, so their Oracle forecasts
    flatten from this round (the flat-or-higher check will show it). Next:
    UT 24%, FL 22%, LA 19%, NV 17%, TX 15%, MT 15%, PA 15%. The script
    reproduces the 10-24 list recorded on 2026-10-30.
  - 10x against 15x on this season's weeks. The shrink applied after the
    fact (main's flubnf/tailcap.py, at each round's own data vintage) to
    our uncapped as-submitted files of rounds 10-10, 10-17 and 10-24,
    scored with every team's files on the truth through 2026-10-31 (the
    hub's target data in the oracle-output form, since the hub's oracle
    output was not yet updated; the same construction reproduces the
    hub's oracle output on the 10-24 vintage, 8,550 of 8,550 cells).
    Relative WIS, states, no cap / 15x / 10x: Oracle 0.769 / 0.670 /
    0.646, Groundhog 0.767 / 0.669 / 0.631; log scale Oracle 0.649 /
    0.627 / 0.633, Groundhog 0.572 / 0.557 / 0.561; national Oracle 0.533
    / 0.473 / 0.443. On the truth through 10-24 the same rounds read
    Oracle states 0.800 / 0.709 / 0.678, 10x ahead on every scale; one
    week of growth narrowed the lead and gave 15x the log scale. Oracle
    states per forecast: spread 17.85 / 13.91 / 12.02, below truth 7.21
    / 7.99 / 8.98. With round 10-31's real files added (Ely's 15x at
    93314fb1 and 10x at d68fcfca on the fork, the Oracle on its 48
    submitted locations), four rounds: Oracle states 0.670 (15x) against
    0.652 (10x), Groundhog 0.677 against 0.643; log scale Oracle 0.629
    against 0.638, Groundhog 0.571 against 0.578. Round 10-31 alone (h0,
    the 1.39x week): Oracle states mean WIS 21.19 at 15x against 21.76 at
    10x (below truth 9.83 against 11.76; 95% coverage 0.94 against 0.87),
    Groundhog 21.18 against 20.86; log WIS lower at 15x for both; US
    lower at 10x for both. Caveats: the 10-10 to 10-24 files predate the
    narrowing (0.7) and the weight 0.25, so they start wider than today's
    runs, and the scored forecasts are mostly short horizons. Reading:
    as growth picks up, truth lands in the upper half and the tighter
    cap pays back its width in under-prediction; 10x still leads on the
    natural scale, 15x on the log scale and in the newest week.
  - The round tools, lost to the 10-30 restart, rebuilt in the Submission
    scratchpad and checked on round 10-31. tools/spencer_report.py: red
    flags (the h3 97.5% over the last reported week above 30x, where that
    week is at least 10), the member table (h3 median over the median of
    the six other members' h3 medians; apart outside 1/1.5 to 1.5; at
    least three others in the location), flat or higher, and what to
    leave out. It reproduces the recorded 10-31 member table exactly
    (Oracle 1.01x, 6 of 48; Groundhog 1.01x, 5 of 53; INFLAenza 6%, ABERT
    11%, epymorph 34%, Copycat 68%, FourCAT 85%) and no member red flag
    (over the three-week mean instead, Copycat would show three).
    tools/members_tonight.sh collects the members' files from cdcepi main
    and open hub pull requests; tools/round_plaus.py (structure, h0
    against the last week, US h3) reproduces the recorded 10-31 figures;
    tools/compare_caps.py puts two runs side by side with the members'
    widths, and scores them once truth is in.
  - Two gaps this round. The R validator could not be rebuilt here (the
    binary download was refused in this session); the file check is
    app.core.hubcheck (the hubValidations checks in Python, against cdcepi
    main's tasks.json; GREEN on both 10-31 files and on epymorph's), and
    the hub runs its own R validation on the pull request. The hub fork
    clone was also lost: to commit, the fork is added to the session
    again, or Ely commits the checked files.
  - The dashboard: unchanged since 2026-10-29 (60ad25d). The weekly
    standing check runs once it updates.
- 2026-10-30 (21:46 UTC): PULL REQUEST #76 MERGED BY ELY INTO dev (merge
  commit 44f5224): scripts/dashboard_score.py and its tests are on dev, the
  weekly standing check from here on. GitHub's tests were green on the
  head 0ca59ad (Ubuntu and Windows, Python 3.11 and 3.12). It reaches
  main with the next dev to main pull request.
- 2026-10-30 (21:07 UTC): THE DASHBOARD SCORER'S PULL REQUEST, SEPARATE FROM
  THE PUBLIC ENGINE ONE (Ely): https://github.com/elyfmiller/flubnf/pull/76,
  assited_dev/bold-sagan-kfw8gg (0ca59ad) into dev; it touches none of
  #61's files. GitHub's tests run on the pull request; once they are
  green, Ely's merge, a merge commit: `gh pr merge 76 --merge --repo
  elyfmiller/flubnf`. It replaces the git sequence in the entry below.
- 2026-10-30 (20:41 UTC): THE DASHBOARD SCORER IS ON BRANCH
  assited_dev/bold-sagan-kfw8gg FOR ELY'S MERGE INTO dev (Ely's go;
  0ca59ad, authored as Ely, based on dev 90b1bfd). scripts/dashboard_score.py
  reproduces the FluSight dashboard's scores from the hub's files: WIS per
  forecast against target-data/oracle-output.csv (natural and log(x + 1)),
  split into spread and the penalties for truth below or above the
  intervals, 50% and 95% coverage, and scoringutils' pairwise relative
  skill scaled to FluSight-baseline; it prints our two models' relative
  WIS, placement among this season's models and the error split, national
  and states, and --dashboard compares every model with the dashboard's
  published scores (exit 1 on any difference). On the hub's files of the
  rounds 2026-05-30, 10-10, 10-17 and 10-24 it matches the dashboard of
  2026-10-29 for all 76 national and 79 state models to 5e-15. Tests:
  tests/test_dashboard_score.py (WIS against flubnf.wis, the split, the
  pairwise ratios, a small hub end to end, the dashboard check); with
  test_sense_check.py 12 passed here, ruff clean; GitHub's tests run once
  the branch is on dev. The weekly check, once the dashboard updates:
  (1) the hub's files: `git clone --filter=blob:none --no-checkout
  --depth 1 https://github.com/cdcepi/FluSight-forecast-hub.git field`,
  then in it `git sparse-checkout set --no-cone 'model-output/*/<round>-*'`
  (one pattern per round) `'/target-data/oracle-output.csv'` and `git
  checkout main`; (2) the dashboard's scores: `git clone --depth 1 --branch
  predevals/data https://github.com/reichlab/flusight-dashboard.git dash`;
  (3) `python scripts/dashboard_score.py field <rounds> --dashboard dash`.
  The "Last 4 weeks" set holds the last five round ids
  (predevals-config.yml), so from the 2026-11-07 round the 2026-05-30
  round drops out; four teams submit parquet, which needs pyarrow (the
  script says when a file is skipped). Ely's merge, a merge commit:
  `git fetch origin && git checkout dev && git merge --no-ff
  origin/assited_dev/bold-sagan-kfw8gg && git push origin dev`.
- 2026-10-30 (20:30 UTC): FIRST DASHBOARD SCORES (THREE ROUNDS); THE GAP TO
  THE ENSEMBLE IS WIDTH; THE ORACLE CAP SCREEN SPLIT BY SEED STAGE (handed
  to the Model lane under For other lanes).
  - The scores. The FluSight dashboard (reichlab/flusight-dashboard,
    branch predevals/data, scores of 2026-10-29) has no 2026-27 season set
    yet; our rounds 10-10 (h0-h2), 10-17 (h0-h1) and 10-24 (h0) are in its
    "Last 4 weeks" sets, which also hold other models' 2026-05-30 round.
    Relative WIS (pairwise relative skill scaled to FluSight-baseline;
    rank among the 63 national and 65 state models with 2026-27
    forecasts): Oracle SIHRS national 0.50 (41st), states 0.72 (49th),
    log scale 0.31 (40th) and 0.73 (53rd); GroundHog CGR 0.73 (56th) and
    0.75 (52nd), log 0.42 (52nd) and 0.67 (39th); FluSight-ensemble 0.29
    (12th) and 0.50 (7th); FluSight-baseline 61st and 62nd. State 50% /
    95% coverage: Oracle 0.79 / 0.99, Groundhog 0.75 / 0.99, ensemble
    0.73 / 1.00. The pack, states: INFLAenza 0.53, FourCAT 0.56, ABERT
    0.57, vulPES 0.57, epymorph 0.71, Oracle 0.72, Groundhog 0.75, Copycat
    0.79. This lane's scorer, rebuilt from every team's hub files (WIS on
    the 23 quantiles, also on the log(x+1) scale; each pair of models'
    mean-score ratio on the forecasts both made, the self-ratio 1
    included, geometric mean, scaled to the baseline), matches the
    dashboard for all 76 national and 79 state models to 1e-14. It
    differs from this lane's earlier pooled ratios (Oracle 0.698,
    Groundhog 0.823; For other lanes, 2026-10-28) by method only.
  - Where the error comes from (states, mean WIS per forecast over the
    three rounds): spread (interval width) 13.1 Oracle, 14.4 Groundhog,
    8.0 ensemble; below truth 4.4, 3.4, 3.6; above truth 1.0, 1.0, 1.2;
    total 18.5, 18.8, 12.9. The spread is 90% of the Oracle's gap to the
    ensemble, and 90% of its national WIS. In the 10-10 round (the old
    seed) the Oracle's under-prediction was 5.6 per state forecast against
    the ensemble's 3.6 (national 106 against 37).
  - What-if, the 2026-10-31 settings from the first round (left out of
    the report at Ely's word; for the record): the Oracle's 10-10 round
    rerun in the cloud on the 10-03 vintage (seed season_total_early,
    weight 0.25, narrowing 0.7; the same retro run on the 10-10 vintage
    reproduced Ely's narrowed 10-17 US rows exactly, 92 of 92); 10-17
    Ely's narrowed rerun; 10-24 as submitted; the Groundhog's kernel
    retro (own share 0.5, kernel sd 1) on each vintage; the 10x
    location-wide shrink through main's tailcap; locations as submitted,
    other teams unchanged. Oracle 0.34 (20th) and 0.56 (20th); Groundhog
    0.49 (41st) and 0.60 (31st). The seed fix alone would have scored
    worse (states 0.72 -> 0.85, national 0.50 -> 0.62), because it widened
    the 10-10 bands; with the width controls it adds 0.02 (states; 0.04
    on the log scale). After the fixes the gap is the medians: misses
    (below plus above truth) 5.8 Oracle and 6.3 Groundhog per state
    forecast, the ensemble 4.8.
  - The one-page report for Bill and Rich (placements, the error split,
    the three fixes for over-dispersion; the what-if removed at Ely's
    word) went to Ely on 2026-10-30.
  - THE ORACLE CAP SCREEN, SPLIT BY SEED STAGE (Ely's question: did the
    replays carry the S drain?). Every arm of the 84-week screen ran the
    corrected seed (model-oracle-width-screen-2026-10/prereg/PREREG.md,
    section 1), but that rule returns a jurisdiction to the old to_date
    pin once it passes a quarter of its expected season total.
    resolve_state (season_total_early) on every archived hub vintage of
    the three seasons gives the share of state-weeks on the old pin:
    2023-24 Oct 2%, Nov 7%, Dec 31%, Jan 92%, Feb-Apr 100%; 2024-25 Nov
    1%, Dec 24%, Jan 94%, Feb-Jun 100%; 2025-26 Nov 2%, Dec 28%, Jan 92%,
    Feb-Jun 100%. Joined to the screen's week sums
    (data/week_sums_C0.csv.gz at k 0.7; 76 of the 84 weeks have an
    archived vintage): in the 50 weeks with more than 90% of states on
    the old pin every rule scores the same (relWIS 0.616, log 0.734, 95%
    coverage 0.90 under none, shrink 10x and 15x, clip 10x and 15x): the
    false depletion holds the tails under any cap. Only the 15
    corrected-seed weeks (under 10% on the old pin: 2023-10-07 to 12-02,
    2024-11-16 to 12-14, 2025-11-15 to 12-06) test a rule (relWIS / log /
    95% coverage): none 0.572 / 0.599 / 0.96; shrink 15x 0.577 / 0.617 /
    0.88; shrink 10x 0.614 / 0.649 / 0.80; clip 10x 0.584 / 0.611 / 0.88;
    clip 15x 0.571 / 0.602 / 0.92. By season: 2023-24 (9 weeks, an
    October start) favours the tight caps (none 0.594, shrink 15x 0.542,
    shrink 10x 0.518); 2024-25 (3 weeks) none 0.650, 15x 0.653, 10x
    0.691; 2025-26 (3 weeks) none 0.489, 15x 0.530, 10x 0.601. The 11
    mixed weeks: every rule 0.793-0.796. Reading: the full-season "15x is
    free" result is mostly weeks where no cap acts; on the weeks that
    test it, 10x costs about 0.04 and 15x about nothing, except in the one
    October-start season, which (like this season's three rounds)
    favoured 10x. The Groundhog's month split (model.md, 2026-10-22) has
    no seed and stands: from November shrink 15x 0.561 against 10x 0.599.
    Caveat: three weeks each in the two November-start seasons.
  - This season's stage (resolve_state on the hub data through
    2026-10-24): AK, HI and PR are on the old pin; next are WA 21%, CA
    20%, UT 20%, FL 18%, LA 14%, NV 14%, MT 12% and TX 12% of their
    expected totals.
  - Files: the Submission scratchpad was lost to a container restart at
    20:14 UTC (the rerun roots, the scorers, the report sources); the
    numbers above were computed before it, except the stage split, whose
    script is tools/stage_share.py in the new scratchpad.
- 2026-10-29 (01:02 UTC): ROUND 2026-10-31 MERGED ON THE HUB.
  cdcepi/FluSight-forecast-hub#3929 passed "Hub Submission Validation
  (R)" (2 min 33 s; the bot: all validation checks passed for both
  files) and was merged by Annabella-Hines on 2026-10-28 (merge commit
  3790ae7); both files on cdcepi main are byte-identical to the checked
  ones. The member table, once all five other members were in (report
  only; Ely had chosen to submit without it): our typical ratio is 1.01x
  for both models, the centre of the pack. Apart by more than 1.5x: the
  Oracle in 6 of 48 states (NE 0.42x, KS 0.47x, VT 0.56x, ID 0.56x, SD
  0.59x, NM 1.58x), the Groundhog in 5 of 53 (HI 2.04x, WA 1.63x, KS
  0.62x, CA 1.52x, SD 0.66x); the other members: INFLAenza 6%, ABERT
  11%, epymorph 34%, Copycat 68%, FourCAT 85%. No red flag in any
  member's file. Under the rule these 11 location-model cells would
  have been left out had the members been in before the deadline; the
  Oracle's low states (NE, KS, VT, ID, SD) are the small states where
  its starting level runs low, the Model lane's open item.
- 2026-10-28 (20:19 UTC): ROUND 2026-10-31, HUB PULL REQUEST #3929
  OPENED BY ELY (cdcepi/FluSight-forecast-hub#3929, "NAU_PyBNF forecast
  2026-10-31 (EW43)", from elyfmiller:FluBNF_submission). Head b71aadb6,
  a merge commit from GitHub's fork sync (parents d68fcfca and cdcepi
  main d4b8c556); the pull request still adds only our two files, both
  byte-identical to the checked ones. The hub's "Hub Submission
  Validation (R)" workflow started 20:17 UTC; the same 31 checks passed
  here on these files. The 6 PM Arizona check-in confirms its result.
- 2026-10-28 (20:15 UTC): ROUND 2026-10-31, FINAL CHECK PASSED; Ely opens
  the hub pull request. On the files as committed on the fork (d68fcfca,
  byte-identical to the checked ones): structure clean (Oracle 48
  locations, Groundhog 53), GREEN on all 31 hubValidations checks, gate
  PASS at 10x typical and widest, no red flag, flat or higher
  everywhere; the pull request adds only our two files and merges
  cleanly into cdcepi main d4b8c556 (hub-config unchanged since our
  base). The member table never had three other members (only epymorph
  by 20:13 UTC); Ely (2026-10-28): that is fine this week, the aim is to
  be around the pack. Against the field's median (ten other teams'
  CSVs) the Oracle sits at 1.00x typical, the Groundhog 1.08x; against
  epymorph alone 1.26x and 1.29x, as expected (last week epymorph sat at
  0.87x of the other members). The 6 PM Arizona check-in reports only.
- 2026-10-28 (19:58 UTC): ROUND 2026-10-31 RESTAGED AT 10x (Decided).
  Ely's 10x run: the shrink form (medians and lower halves identical to
  the uncapped run; the few tied upper levels are whole-number rounding
  in small states). Both files GREEN on all 31 hubValidations checks,
  gate PASS with the typical and widest state at 10.0x at horizon 3
  (95% band over the median 3.2x), no red flag, the Groundhog flat or
  higher everywhere; the Oracle fails flat in the same five states as at
  15x (medians do not move with the cap) and leaves them out again (48
  locations). Widths, typical state at h3 (97.5% over the three-week
  mean): ours 10.0x; epymorph today 11.2x; last week's members ABERT 6.3x,
  INFLAenza 7.6x, FourCAT 8.6x, epymorph 11.7x, Copycat 19.5x, Spencer's
  ensemble 11.5x. Medians against today's field (10 other teams' CSVs
  on cdcepi main or in open pull requests, FluSight models left out):
  Oracle typical 0.98x, 13 states more than 1.5x apart (low: AK, NE, ID,
  KS, VT, ME, MT; high: MS, TX, PA, NM, CA, FL); Groundhog 1.08x, 6 (RI
  low; US, FL, NY, CA, WA high); informative only, the rule's member
  table waits for three other NAU members (only epymorph at 19:55 UTC).
  FluBNF_submission: commit d68fcfca on top of 1238d4ee, both files
  byte-identical to the checked ones, pushed to the fork.
- 2026-10-28 (18:38 UTC): ROUND 2026-10-31, THE ORACLE FILE LEAVES OUT
  FIVE STATES (Ely's choice over a weight-0 rerun of them): Alaska,
  District of Columbia, Hawaii, Maine and Montana, all four horizons,
  for failing flat-or-higher. The Groundhog file keeps all 53 and passes
  every rule, so for these five our forecast this week is the
  Groundhog's. The trimmed Oracle file is the staged one minus those 460
  rows byte for byte (48 locations); GREEN on all 31 hubValidations
  checks, gate PASS (h3 15.0x typical and at most), no red flag, flat or
  higher everywhere. FluBNF_submission: commit 1238d4ee on top of
  93314fb1, pushed to the fork (no force); compare link unchanged:
  https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  The member table still waits for three other members (only epymorph
  in); the 6 PM Arizona check-in runs it on the trimmed files.
- 2026-10-28 (18:20 UTC): ROUND 2026-10-31, FLAT OR HIGHER (Decided,
  2026-10-28). Ely's rerun is byte-identical to the staged files (the
  run is deterministic). Five Oracle states fail: Alaska (median 6, 7,
  7, 7 against a last week of 7, after 22), District of Columbia (3, 4,
  4, 3; a falling step), Hawaii (53, 56, 61, 68 against 63, after 82),
  Maine (15, 17, 18, 20 against 16) and Montana (13, 13, 14, 17 against
  15); the Groundhog passes everywhere. Nebraska and Vermont pass on the
  median; what looks like "going down" in the report is the Oracle's
  lower band (its 25% quantile falls across horizons in 6 states and
  ends below the last week in 14). The member table: only epymorph was
  in at 18:20 UTC, so no comparison yet (the check needs three other
  members; the first version of the script compared against two, fixed
  before any use).
- 2026-10-28 (16:55 UTC): THE FLAG CHECK ON ROUND 2026-10-31 (Decided,
  2026-10-28). (1) Spencer's red flag, as submitted: none over 30x;
  typical state 11.9x Oracle, 13.0x Groundhog; widest Vermont 21x
  (Oracle), District of Columbia and Alaska 20x (Groundhog). Without the
  shrink the Oracle would have had 5 (Michigan 36x, North Dakota 35x,
  Rhode Island 32x, Wyoming 30.1x, West Virginia 30.1x), the Groundhog
  none. (2) The member medians: not yet possible; at 16:55 UTC no NAU
  member had a 2026-10-31 file on cdcepi main or in an open hub pull
  request (the only one open was NU-EMBERS, #3912). Ely holds the hub
  pull request until the members are in, then this lane runs the
  comparison, drops any flagged location, re-validates and recommits;
  the deadline is 8 PM Arizona time (03:00 UTC). Six states' newest week
  fell 20% or more (Alaska, Connecticut, Hawaii, Idaho, Kansas,
  Montana); both models start near the lower value (the Groundhog
  anchors on it, the Oracle's filter followed it); the previous newest
  week was revised up by a median 3.7%, so these read as small-count
  noise more than reporting lag. The Groundhog's medians step up most
  from horizon 1 to 2 in 97% of states, both weeks (1.27x, 1.46x, 1.21x
  this week); the raw admissions donors show a milder form, so most of
  it comes later in the chain; a question for the Model lane.
- 2026-10-28 (16:25 UTC): ROUND 2026-10-31 (EW43) STAGED, THE FIRST WITH
  THE 15x SHRINK. Ely ran main d7d13e5 (PR #60) on the laptop with the
  five override values (pf.seed_denominator season_total_early, oracle.w
  0.25, oracle.narrow 0.7, output.tail_cap 15, output.tail_mode shrink;
  historical ceiling 0) and one override reason; the panel screenshots
  showed the five changes and nothing else. Hub data through 2026-10-24
  (53 locations; US 6,006, 1.21x the week before; states median 1.18x).
  Both files: 4,877 lines, 53 locations, horizons 0-3 for 2026-10-31 to
  2026-11-21, 212 monotone integer blocks; both GREEN on all 31
  hubValidations checks (scripts/validate_submission.R --window, TZDIR
  set) against cdcepi main ac4e5a04. The gate (scripts/sense_check.py
  from main, truth through 2026-10-24): PASS for both; the h3 97.5% over
  the recent level is 15.0x for the typical state and 15x at most (last
  week as submitted: 20x typical, 9 states over 30x in each file).
  Plausibility: Oracle h0 medians 1.23x the last observed week
  (10th-90th 1.00-1.37), Groundhog 1.14x (1.00-1.20); the last observed
  week inside the h0 95% band in every state for both; US h3 Oracle
  2,944-16,736-73,238, Groundhog 2,937-17,520-75,165. Last week's pull
  request was cdcepi/FluSight-forecast-hub#3856, merged (14f17caf).
  Submission: FluBNF_submission fast-forwarded to cdcepi main ac4e5a04
  (fetched by URL), the two files byte-identical to the uploads under
  model-output/NAU_PyBNF-OracleSIHRS/ and
  model-output/NAU_PyBNF-GroundHogCGR/, commit 93314fb1 "NAU_PyBNF
  forecast 2026-10-31 (EW43)" as Ely, pushed to the fork, one commit over
  main. Compare link for Ely's hub pull request:
  https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  Still owed: the cap-0 export of the same run (Ely, after the hub pull
  request is open) for the meeting page's with-and-without figures.
- 2026-10-26 (01:25 UTC): THE TWO EDGE FIXES ON BRANCH tail-hist-edges
  (c417743, one commit over dev 4daf9bd, for Ely's merge; nothing for
  Wednesday, where the ceiling is off). (1) history_ratios measures the
  window on the donors' own calendar: flubnf.analogue.epiweek (MMWR
  weeks) and calendar_distance (week 53 between 52 and 1), so a forecast
  date in week 53 no longer counts week 1 as distance 0; test at
  2027-01-02. Note for anyone reading the ratios: MMWR and ISO week
  numbers differ by one in some years (2026-10-17 is MMWR week 41, ISO
  42), so the window moved by a week against the branch's first form;
  the screens' ratios were computed from the merged (ISO) form, and the
  difference is a handful of year-end and October cells, not a changed
  conclusion. (2) When the knob is set and the history could not be
  read, the run record carries tail_hist with skipped true and the
  reason, so the run page says the knob did nothing
  (flubnf.tailcap.skipped_record); tested at the helper and by the
  pipeline's wiring text. A pipeline test that makes the truth read fail
  was not built here (this lane has no cheap harness for _run_all); the
  Groundhog agent asked for one, and it stays open. tests/test_tailcap.py
  (19), app/tests/test_knobs.py and test_knobs_wiring.py pass. Ely's
  merge: `git fetch origin tail-hist-edges && git checkout dev && git
  merge --no-ff origin/tail-hist-edges && git push origin dev`; the
  dev-to-main pull request at Ely's word, any time before a round that
  turns the ceiling on.
- 2026-10-26 (01:00 UTC): THE AGENTS' VERDICTS ON THE HISTORICAL CEILING
  ARE IN (docs/team/model.md, 2026-10-25 23:50 UTC, both agents; records
  in the repository under docs/team/model-oracle-width-screen-2026-10/
  and model-groundhog-hist-ceiling-2026-10-25/). WEDNESDAY RUNS THE
  SHRINK AT 15x ALONE, NO CEILING: the five override values of
  2026-10-23 (pf.seed_denominator season_total_early, oracle.w 0.25,
  oracle.narrow 0.7, output.tail_cap 15, output.tail_mode shrink), one
  reason. Both agents recommend exactly that.
  The Oracle's 84 weeks (pre-registered amendment 3, de645b23, the pass
  rule written before any score; post hoc on C0's stored weeks through
  main's own functions with each week's vintage): the pairing (maximum +
  shrink 15x) FAILS the rule on two counts. (P3a) In the four October
  as-ofs it loses to the shrink alone, 0.790 against 0.778, +0.0125
  [+0.0016, +0.0329]; (rule iii) its 95% coverage sits 0.012 below the
  shrink's (0.886 against 0.898), 0.014 in the early weeks. The rest
  holds: P1 (the maximum alone -0.0056 [-0.0139, -0.0001] against none,
  the best arm on the natural scale, 6% of h3 cells still over 30x), P2a
  (the pairing 0.9% below shrink 15x pooled, -0.0060 [-0.0140,
  -0.0004]), P2b (within noise of clip 15x), P3c (99% of the gain from
  November-January as-ofs), P4 (the 0.975 ceiling: coverage 0.851, worse
  on the log scale). P3b was wrong in its premise: the screen's October
  as-ofs (2023-24's four) read one history season and their ceilings at
  h1-h3 sat UNDER 15x, so the pairing bound there; and the October loss
  comes by the mechanism this lane saw in last week's file (the ceiling
  pre-clips h3, the shrink does less, h0-h2 stay wider, and in October
  the narrowing is what scores). By season the pairing minus the shrink
  is -0.026 in 2023-24 (one history season), -0.003 in 2024-25, +0.0003
  in 2025-26, the season most like the live one. The Oracle agent sees
  no case for the ceiling in November either. The vintage against the
  settled truth moved the pooled score by +0.0003: this lane's
  final-truth shortcut was harmless.
  The Groundhog's three kernel-form seasons (pre-registration c9587ab5,
  through its own retro, every week's vintage): the pairing passes every
  registered test and all six predictions hold, but it is free, not a
  gain (-0.0013 [-0.0039, +0.0009] against the shrink pooled; the whole
  gain is December 2023; +0.0015 in 2023-24's October weeks and +0.004
  on this season's four); the maximum alone is within noise of none
  (0.6419 against 0.6423, this lane's post hoc 0.6406 used the final
  truth) but costs 95% coverage (0.946 to 0.931) and 2024-25, the season
  that outgrew its history (+0.002, the record peak). It does not clear
  the gate alone. So the Groundhog neither blocks nor argues for the
  pairing; the call rested on the Oracle's weeks, and it fails there.
  This lane's reading: the two screens agree with each other and with
  the mechanism this lane found on last week's file; the 44-week result
  of 2026-10-25 was real but came from the in-season weeks and from the
  2023-24 season, where one history season makes a tight ceiling; the
  live round reads four seasons and sits in October. The ceiling stays
  a research knob at 0. The three code findings from the Groundhog agent
  are answered under For other lanes (2026-10-26); two are small fixes
  for a branch at Ely's go, the third is a screen question for 11-04 at
  the earliest.
  Wednesday's meeting figures: last week's round as submitted against
  the shrink at 15x (the two figures of 2026-10-25, 19:12 UTC entry),
  and the same pair from the fresh files within the hour of receiving
  them.
- 2026-10-25 (23:31 UTC): PULL REQUEST #49 (dev TO main) MERGED BY ELY AT
  23:31 UTC, merge commit a99d53d (two parents, 757ce69 and 21a9497; a
  merge commit). Ely's first merge command at 23:30 was refused
  ("Pull Request is not mergeable"): this lane had pushed a notes commit
  to dev at 23:29 and GitHub was recomputing the mergeability; the second
  try went through. Lesson for this lane: no push to dev between opening
  a PR and Ely's merge. main now carries the historical ceiling (knob
  output.tail_hist) beside the cap and the gate; the laptop on main has
  everything a Wednesday ship of the pairing needs. The decision stays
  Tuesday evening's, on the two agents' screens. The PR subscription
  closed with the merge; the check-in was cancelled.
- 2026-10-25 (23:35 UTC): TODAY'S ENTRY TIMES CORRECTED TO THE COMMIT
  CLOCK (this lane's clock ran hours behind the commits again): the
  entries written as 03:30, 05:10, 07:40, 08:00 and 08:20 UTC were
  committed at 19:12, 19:35, 19:51, 21:02 and 23:28 UTC (9211243,
  b28b49c, d3f5ae1, 96740b3, e35edcb). The Tuesday decision point and
  everything else in them stand. PR #49 at 23:35 UTC: open, GitHub's
  tests running on its head e35edcb; the check-in armed.
- 2026-10-25 (23:28 UTC): tail-hist MERGED INTO dev (463ddba, a merge commit
  as Ely, at Ely's word; parents 96740b3 and 18b9fd6) AND PULL REQUEST #49
  (dev TO main) OPENED BY THIS LANE: https://github.com/elyfmiller/flubnf/pull/49,
  "Historical ceiling on the upper tails (output.tail_hist), a research
  knob for both members", 8 commits over main (757ce69), 10 files: the
  ceiling, its tests, the knob, the pipeline wiring, the Oracle doc, the
  notes (the App lane's bug-hunt report of 2026-10-25, find only, rides
  along). Every commit authored and committed as Ely, no trailers; the
  body carries no attribution (the integration's footer edited out at
  once). Ely's merge command, a merge commit, never squash:
  `gh pr merge 49 --merge --repo elyfmiller/flubnf`, or `git fetch origin
  main dev && git checkout main && git merge --no-ff origin/dev && git
  push origin main`. Subscribed to the PR. After the merge the laptop's
  main has the knob; the Wednesday decision stays Tuesday evening's.
  The paste-able messages to the two model agents went to Ely in chat
  (the handoff entry below is the record).
- 2026-10-25 (21:02 UTC): ELY'S PLAN FOR THE CEILING: the Oracle SIHRS
  agent and the Groundhog agent each test it as a post-calibration step
  on their own screens; if the results are good and the code is known
  bug-free before Wednesday, it ships on 2026-10-28 with plots for the
  Wednesday meetings. What that needs, in order: (1) the screens on the
  Mac (the Oracle's 84 weeks; the Groundhog's three seasons in the
  kernel form through its own retro, with the ceiling's ratios from each
  week's vintage), the predictions P1-P4 of the handoff checked; (2)
  tail-hist merged into dev by Ely, the dev-to-main pull request at
  Ely's word, main on the laptop before the run (the knob is not on main
  until then); (3) Wednesday's override values become six: seed
  season_total_early, weight 0.25, narrowing 0.7, output.tail_hist 1,
  output.tail_cap 15, output.tail_mode shrink; (4) this lane's round
  procedure unchanged: the hub check, the gate, the submission commit;
  plus the meeting figures from the fresh files (tools/lastweek_shrink.py
  and lastweek_hist.py re-pointed at the 10-28 round: as submitted last
  week, the shrink alone, the ceiling + shrink, beside the reported
  series), ready within the hour of receiving the files. If either
  screen is not in or a prediction fails, Wednesday runs the shrink at
  15x alone as decided on 2026-10-23, and the ceiling waits for 11-04.
  The decision point is Tuesday 2026-10-27 evening: the screens read,
  the branch on main.
- 2026-10-25 (19:51 UTC): THE HISTORICAL CEILING IS CODED ON BRANCH
  tail-hist (18b9fd6, one commit over dev b28b49c, at Ely's word "I want
  to test this historical maximum"), FOR ELY'S MERGE INTO dev. Knob
  output.tail_hist (both members, output stage, research, 0 = off, the
  registered form): per horizon, the levels above the median are clipped
  at the recent level times a quantile of the growth history produced at
  this calendar position, y[W+h+1] over the recent level at W across
  every jurisdiction's weeks within two epiweeks of the forecast date in
  strictly earlier seasons with a recent level of at least 10, read from
  the run's own truth vintage (flubnf.tailcap.history_ratios,
  history_limits, clip_rows_by_horizon; HIST_WINDOW 2, HIST_FLOOR 10).
  The knob is the quantile: 1 the maximum, 0.975 the 97.5th percentile.
  It runs before output.tail_cap, so the ceiling deletes what never
  happened and the cap or the shrink shapes the rest; whole admissions,
  monotone, as the cap. The run record carries tail_hist (level, window,
  floor, the ratios by horizon, the cells touched per member). Added to
  NOT_IN_RETRO (screened post hoc, as the cap is). Tests: five new in
  tests/test_tailcap.py (the maximum and a quantile over earlier seasons
  in the window, the current season and far weeks ignored, the floor, the
  limits, the per-horizon clip on hub rows); the knob in
  app/tests/test_knobs.py's defaults. tests/test_tailcap.py,
  app/tests/test_knobs.py, test_knobs_wiring.py and
  test_optional_outputs.py pass (100). docs/ORACLE-SIHRS.md 6c has the
  paragraph. Ely's merge, a merge commit: `git fetch origin tail-hist &&
  git checkout dev && git merge --no-ff origin/tail-hist && git push
  origin dev`, then the dev-to-main pull request when Ely says so.
  NOT FOR WEDNESDAY: the round runs the shrink at 15x with no ceiling
  (the override values of 2026-10-23 02:50 UTC stand); the ceiling is a
  screened candidate for the 11-04 round at the earliest, after the
  Model lane's 84-week result.
  THE GROUNDHOG UNDER THE CEILING (tools/spencer_gh_screen.py,
  replays/spencer_gh_result.txt; the three retro seasons regenerated in
  the kernel form, 17,116 cells): none 0.6423 / cov95 .936; clip 15x
  0.6423 / .931; shrink 15x 0.6472 / .922; histmax clip 0.6406 / .928
  (-0.0015 [-0.005, +0.000] against clip 15x); histmax + shrink 15x
  0.6445 / .916 (+0.002 [-0.003, +0.007] against clip 15x, 0.003 better
  than the shrink alone). September-October: shrink 15x 0.923, histmax +
  shrink 0.926, clip 15x 0.961, none 0.978. November: histmax clip 0.537
  best, the shrinks 0.548-0.555. The Groundhog's tails rarely exceed
  history because they are history, so the ceiling is near-neutral for
  it.
  LAST WEEK'S ROUND UNDER THE PAIRING (tools/lastweek_hist.py, the branch
  code on the 2026-10-17 vintage; figures review3/lastweek_oracle_histmax.png
  and lastweek_groundhog_histmax.png): the history maximum at this
  calendar position is 11.7x, 19.5x, 26.2x, 37.8x the recent level at
  h0-h3 (the 97.5th: 3.8x, 7.2x, 11.4x, 19.3x), above the 15x line at
  h1-h3, so this October the pairing and the shrink alone are nearly the
  same file: identical h3 tails (typical 15.0x, max 15x; the gate passes
  both), and the ceiling changes 44 Oracle blocks and 10 Groundhog blocks
  only by pre-clipping the wildest h3 tails (WV 425 to 290, MI 2216 to
  1966, ND 148 to 125) before the shrink, which then needs a milder
  exponent and leaves h0-h2 a few percent wider (Michigan h2 97.5% 495
  to 531; Connecticut, Maryland, New Hampshire, Vermont, West Virginia
  likewise). That is the mechanism of the 44-week gain: the ceiling
  takes the impossible top, the shrink does less, the near-term fan
  keeps more of its width. The ceiling bites on its own in mid-season
  weeks, where the history maximum sits under the 15x line (typical
  limits 3.5x on the 44 weeks).
- 2026-10-25 (19:35 UTC): SPENCER'S RULE AGAINST OURS, SCREENED (Ely:
  "how would using Spencer's method compare to ours?"). Spencer's cap is
  a bound from historically realised 4-week changes; read two ways on
  the Oracle's 44 stage-rule weeks (w 0.25, k 0.7; tools/spencer_screen.py,
  replays/spencer_result.txt, spencer_cells.csv; 9,020 cells common to
  every arm; post hoc, final truth for the history table, no
  pre-registration): (a) HIST, a per-horizon ceiling of the recent level
  times a quantile of y[W+h+1]/recent(W) over every state's weeks within
  2 epiweeks of the as-of in strictly earlier seasons, base level 10 or
  more, pooled; at the 97.5th percentile (typical 2.6, 2.7, 3.2, 3.8x at
  h0-h3 on these in-season weeks) and at the maximum; (b) GH, the
  Groundhog's own 97.5% quantile at the same (location, as-of, horizon)
  in the kernel form (the three retro seasons regenerated here on dev
  with --own-share 0.5 --kernel-sd 1; typical 2.6, 3.5, 4.4, 5.1x), the
  calendar-conditioned, own-state-weighted reading of the same history.
  Each as a clip (Spencer's form) and as the location-wide shrink with
  per-horizon limits; plus the pairing histmax clip then our shrink 15x.
  relWIS natural / log, cov95, h3 tail typical, share over 30x; and each
  arm minus ours15-clip by 2,000 week-cluster resamples (natural | log):
    k0.7 (none)      0.6705 0.7167 .931  5.0x .141 | +0.001 [-.001,+.004]
    ours15-clip      0.6695 0.7174 .919  5.0x .000 | reference
    ours15-shrink    0.6739 0.7253 .907  5.0x .003 | +0.004 [+.000,+.008] | +0.008 [+.001,+.014]
    hist97-clip      0.6692 0.7246 .861  2.9x .000 | -0.000 [-.019,+.014] | +0.007 [-.002,+.017]
    hist97-shrink    0.6988 0.7561 .843  2.8x .003 | +0.028 [+.002,+.055]
    histmax-clip     0.6625 0.7147 .914  3.5x .092 | -0.007 [-.016,-.001] | -0.003 [-.007,+.001]
    histmax-shrink   0.6668 0.7245 .902  3.5x .063 | -0.003 [-.019,+.009]
    gh97-clip        0.6676 0.7173 .919  4.4x .052 | -0.002 [-.004,+.000] | -0.000
    gh97-shrink      0.6763 0.7315 .902  4.0x .031 | +0.006 [-.007,+.020]
    histmax+shrink15 0.6643 0.7193 .897  3.5x .003 | -0.005 [-.016,+.003] | +0.002 [-.004,+.007]
  October-November as-ofs: none 0.598, ours15-clip 0.588, ours15-shrink
  0.598, hist97-clip 0.587 (cov95 .917), histmax-clip 0.588 (.950),
  gh97-clip 0.589, histmax+shrink15 0.588.
  Reading. (1) Spencer's bound at a strict percentile is too tight for
  the Oracle on in-season weeks: the history's 97.5th at these calendar
  weeks sits at 3.8x the recent level at h3 while the Oracle's typical
  tail is 5x, so the clip binds everywhere, 95% coverage falls to 0.86
  and the log score worsens; as a shrink it is the worst arm (+0.028).
  (2) At the historical MAXIMUM it is the best arm on both scales
  (-0.007 natural, the interval excluding zero; -0.003 log), coverage
  0.914: deleting what never happened is free or better. It does not
  clear the 30x gate alone (9% of h3 cells over 30x, the calendar weeks
  whose historical maximum is itself above 30x). (3) The Groundhog as
  the ceiling is -0.002, within noise, coverage 0.919. (4) The pairing,
  history's maximum then our shrink at 15x, scores 0.6643: 1% better
  than our shrink alone on the natural scale (0.6739; log 0.719 against
  0.725), clears the gate (0.3% over 30x, cells whose h3 median is
  itself above the limit), 95% coverage 0.897, and keeps the fan. On
  these weeks it is the best shape-keeping rule. (5) The clip beats the
  shrink at every bound, as on the Mac.
  Caveats: 44 in-season weeks (October to January), not the October
  gate weeks; final truth for the history table (a live rule would read
  the vintage); no pre-registration; one screen. What it does for
  Wednesday: nothing (shrink 15x stands; a per-horizon historical limit
  is not a knob on main). What it does for the handoff of 2026-10-23
  (trajectory exclusion at 40x + shrink 15x): the same idea in quantile
  form scored here as predicted, so the Model lane's arm has a prior
  result to check against on the 84 weeks; if it holds there, the
  historical-maximum clip is a one-table addition to tailcap for the
  11-04 round at Ely's word.
- 2026-10-25 (19:12 UTC): PR #48 MERGED BY ELY (main 757ce69, the kernel
  form and card 1.3); ELY RUNS THE ROUND WEDNESDAY AND HANDS THIS LANE
  THE FILES. LAST WEEK'S ROUND REBUILT UNDER THE WEDNESDAY PROTOCOL, for
  Ely's eyes before the run (figures review3/lastweek_oracle_shrink15.png
  and lastweek_groundhog_shrink15.png in the Submission scratchpad;
  tools/lastweek_shrink.py). The Oracle: the submitted 10-24 file under
  the location-wide shrink at 15x (main's tailcap, whole admissions).
  The Groundhog: regenerated in the cloud on dev at the 2026-10-17
  vintage in the kernel form (`flubnf groundhog retro 2026-27 --aux
  flusurv --with-us --own-share 0.5 --kernel-sd 1`, the hub mirror
  brought to cdcepi main de256fda, which holds the 10-17 vintage and
  truth through 10-17; the record names local_pools own_share 0.5,
  anchor_weight kernel, kernel_sd 1.0, ess_floor 30), then the shrink at
  15x. Reproduction check: Ohio's uncapped kernel 97.5% quantiles read
  253, 451, 620, 964, the Model lane's numbers exactly.
  h3 97.5% over the recent level, states: Oracle as submitted typical
  20.4x, max 55x (WV), 9 over 30x; under the shrink typical 15.0x, max
  15x, none. Groundhog as submitted (own-share form) typical 20.4x, max
  81x (ID), 9 over 30x; kernel form uncapped typical 14.8x, max 27x
  (DE), none over 30x; kernel + shrink typical 14.8x, max 15x. So for
  the Groundhog the kernel does most of the work and the shrink touches
  only the states above 15x (DE, AZ, MI, US among them); Ohio's double
  peak is gone before any cap. The gate (scripts/sense_check.py) passes
  both protocol files (h3 band over median typical 5.4x Oracle, 5.8x
  Groundhog). Files: review3/2026-10-24/2026-10-24-NAU_PyBNF-OracleSIHRS-shrink15.csv,
  -GroundHogCGR-kernel.csv, -GroundHogCGR-kernel-shrink15.csv.
  Note on the cloud replay: the retro without --aux runs the bare
  single-pool analogue (arm "shipped"), not the Groundhog; the Groundhog
  is --aux flusurv. The first attempt here ran the bare arm and was
  discarded (app/state/groundhog/shipped/2026-27, untouched otherwise).
- 2026-10-23 (02:50 UTC): ELY'S DECISION FOR 2026-10-28: THE LOCATION-WIDE
  SHRINK AT 15x FOR BOTH MEMBERS (replacing the clip at 10x recorded by
  the Model lane at 01:38 UTC; the kernel still ships, PR #48). The
  reasoning, Ely's, in chat: in principle the shrink is the better
  forecast; the clip cuts the tails of the quantiles and ties the top
  levels at the limit (a point mass at the bound), which looks wrong on
  the dashboard and claims more than the model can support; the shrink
  keeps a proper, monotone fan. At 15x the Oracle's full-season screen
  cannot tell the two forms apart (shrink 15x +0.002 season-wide, +0.007
  in the early weeks, both inside the bootstrap interval on the natural
  scale; 95% coverage 0.90 / 0.87 against the clip's 0.91 / 0.90), so
  the choice is made on form, stated as such. For the Groundhog with the
  kernel the shrink at 15x is 0.649 against the clip's 0.644 season-wide
  and better in October. What it gives up: the width target (the typical
  h3 tail lands at 15x the recent level, not the members' 8-12x; the
  move to 10x is reconsidered once a capped week has scored, and the
  shrink does not go to 10x: +0.032 in the early weeks). The sentence
  for Spencer's call: the horizon-3 97.5% quantile is bounded at the
  95th percentile of historically realised 4-week growth, and the band
  is shrunk toward the median by one exponent per location so the fan
  keeps its shape.
  WEDNESDAY'S OVERRIDE VALUES, FINAL unless Ely says otherwise (main at
  or after the #48 merge; one reason): pf.seed_denominator
  season_total_early, oracle.w 0.25, oracle.narrow 0.7, output.tail_cap
  15, output.tail_mode shrink. Then the hub check, the gate from main on
  both files (expected: PASS, max h3 ratio 15x), the submission commit
  "NAU_PyBNF forecast 2026-10-31 (EW43)", the compare link.
  Ely's trajectory-exclusion idea (drop the forecasting-sample paths
  that cross n times the recent level, the swarm untouched) is handed
  to the Model lane as a screen (For other lanes); not on Wednesday's
  file.
- 2026-10-23 (02:10 UTC): THE MAC RESULTS READ (docs/team/model.md, the
  entries of 2026-10-22 14:41 UTC to 2026-10-23 01:38 UTC); ELY'S
  DECISION "SHIP THE KERNEL, CLIP AT 10x"; THIS LANE'S READING REVISED.
  - The Oracle's full-season screen (C0, 84 weeks, 17,466 cells, the cap
    through main's code with the rounding fix): at k 0.7, none 0.668 /
    cov95 0.92; clip 15x 0.668 / 0.91 (free, no h3 cell over 30x); clip
    10x 0.672 / 0.90 (+0.003, inside noise); shrink 15x 0.670 / 0.90;
    shrink 10x 0.681 / 0.87; shrink 8x 0.691 / 0.85. In the first eight
    scoreable weeks of each season, where the gate binds, the shrink at
    10x costs +0.032 with 95% coverage down to 0.79, the clip at 10x
    +0.008 at 0.86, the clip at 15x nothing. This lane's 44-week cloud
    screen agrees with the Mac within 0.001-0.005 on every rule (natural
    relWIS and coverage); the log scale runs 0.01 lower on the Mac
    because it scores the submitted seed after the floor and rounding.
    THE REVISION: this lane's standing recommendation (the location-wide
    shrink at 15x) was wrong for the Oracle. The shrink's exponent, set by
    the worst horizon, also squeezes the upper side of horizons 0-2,
    where truth lands in a fast rise; the clip takes only the far tail.
    The 44-week screen showed the same ordering (clip 15x 0.670, shrink
    15x 0.674) and this lane read the Groundhog's October gain as the
    tiebreaker; the Oracle's early-week cost is the larger effect and the
    full seasons make it plain. The clip is the shared form.
  - The Groundhog: the size-matched kernel (a donor week's weight falls
    with the log-scale distance between its own count and the
    jurisdiction's newest; the effective-donor guard at 30) gains about
    0.017 at every cap level and form, in every complete season, in 50 of
    52 states, and removes the Ohio defect at its source: on the 10-24
    data Ohio's 97.5% quantiles become 253, 451, 620, 964 and no
    jurisdiction is over 30x before any cap (own-share form: 9). The
    floor, the winsor, the spike repair and the 2024 window move the
    score by 0.0003 or less and are held. The handoff of 2026-10-22 is
    answered; the kernel is the fix.
  - Ely's decision, recorded by the Model lane at 01:38 UTC: the kernel
    ships (commit 689a650 on dev; pull request #48, dev to main,
    https://github.com/elyfmiller/flubnf/pull/48, 12 commits, 21 files,
    +1058/-87, card GroundHogCGR 1.3, record 0.642); the cap for
    2026-10-28 is the CLIP AT 10x, one setting for both members. On the
    10-24 data with the kernel the clip at 10x binds at h3 in all 53
    jurisdictions (the typical h3 tail is 14.8x), so this week the cap,
    not the model, sets every h3 97.5% quantile; the h3 band is 4.1x the
    median. From the 11-11 round the Groundhog's cells say no cap or
    clip 15x.
  - PR #48 as read at 02:10 UTC: open, mergeable_state clean, GitHub's
    tests green on the head fa543d8 (both the push and the pull_request
    runs) and on 689a650. Ely's merge command, a merge commit, never
    squash: `gh pr merge 48 --merge --repo elyfmiller/flubnf`, or
    `git fetch origin main dev && git checkout main && git merge --no-ff
    origin/dev && git push origin main`. The Wednesday run needs main at
    or after that merge.
  - The gate on the 10-24 files rebuilt under clip 10x (own-share
    Groundhog, this lane's review3): both PASS, typical and max h3 ratio
    10.0x, h3 band over median 3.8x Oracle, 3.7x Groundhog.
  - WEDNESDAY 2026-10-28, THE OVERRIDE VALUES (Ely's laptop, main at or
    after the #48 merge; one reason): pf.seed_denominator
    season_total_early, oracle.w 0.25, oracle.narrow 0.7, output.tail_cap
    10, output.tail_mode clip. Then the hub check, the gate
    (scripts/sense_check.py from main) on both files, the submission
    commit "NAU_PyBNF forecast 2026-10-31 (EW43)", the compare link.
    Card 1.3 goes to the hub fork when Ely asks for the hub pull
    request; the cards' sentences for the narrowing and the cap go with
    it.
- 2026-10-22 (04:59 UTC): PULL REQUEST #47 (dev TO main) MERGED BY ELY AT
  04:59 UTC, merge commit 210f2fb (two parents, 744e654 and 3953b41; a
  merge commit), a minute after it opened. main now carries
  scripts/sense_check.py, the tail gate; the laptop runs it from main on
  Wednesday as step three of the round procedure (entry of 05:05 UTC
  above). The PR subscription closed with the merge and the check-in
  was cancelled. What main carries for the 2026-10-28 round, in order
  of landing: the narrowing knob (#44), the upper-tail cap in two forms
  (#45), the whole-admission rounding of the cap (#46), the gate (#47).
- 2026-10-22 (05:15 UTC): tail-gate MERGED INTO dev (a64b01d, a merge commit
  as Ely, at Ely's word; parents 04935f9 and 152910f) AND PULL REQUEST #47
  (dev TO main) OPENED BY THIS LANE: https://github.com/elyfmiller/flubnf/pull/47,
  "Pre-submission tail gate (scripts/sense_check.py) and the lanes'
  notes", 12 commits over main (744e654), 5 files, +463/-1: the script,
  its five tests, the README row, both lanes' notes (the Model lane's
  width screen pre-registered on the Mac and its Groundhog tail-cell
  screen ride along). Every commit authored and committed as Ely, no
  trailers; the body carries no attribution (the integration's footer
  edited out at once). Ely's merge command, a merge commit, never
  squash: `gh pr merge 47 --merge --repo elyfmiller/flubnf`, or
  `git fetch origin main dev && git checkout main && git merge --no-ff
  origin/dev && git push origin main`. Subscribed to the PR; after the
  merge the laptop runs the gate from main on Wednesday.
- 2026-10-22 (05:05 UTC): THE TAIL GATE IS IN THE REPO ON BRANCH tail-gate
  (152910f, one commit over dev bdc10c0, for Ely's merge into dev):
  scripts/sense_check.py, an OPS script beside validate_submission.py,
  pandas and numpy only, nothing imported from the app. For every
  jurisdiction, the 97.5% quantile of wk inc flu hosp at each horizon
  over the recent level (the mean of the last three reported dates in
  the hub's target-hospital-admissions.csv); FAIL, exit 1, when any
  horizon-3 ratio exceeds the threshold (30x unless --threshold says
  otherwise); exit 2 on a missing file. It prints the field summary
  beside the gate (the typical state's ratio, the 95% band over the
  median, the count over the threshold per horizon) and names each
  failing state with its 97.5%, median, recent level and last value. A
  recent level of 0 (Wyoming's summer) gives no ratio and never fails;
  other targets and pmf rows are ignored. tests/test_sense_check.py
  (five tests: the recent level, the gate at 31x and 29x, the threshold
  and horizon-3-only rule, the zero level and the ignored rows, the
  script's output and exit codes by subprocess); scripts/README.md row.
  On the 2026-10-24 Oracle file as submitted it fails with the same
  nine states the scratch gate found (WV 55x ... DE 32x); on the
  location-wide shrink at 15x it passes (max 15x, Mississippi). The one
  difference from the scratch gate: the band-over-median summary now
  drops the US row as the ratio summary always did (1.84x against 1.83x
  at h0). Ely's merge: `git fetch origin tail-gate && git checkout dev &&
  git merge --no-ff origin/tail-gate && git push origin dev`, then the
  dev-to-main pull request when Ely says so; nothing reaches the laptop
  until it is on main.
  THE ROUND PROCEDURE from 2026-10-28 on, in order: (1) Ely runs main
  with the override values and one reason; (2) the hub check
  (app.core.hubcheck in the console; scripts/validate_submission.R with
  conda R and TZDIR here) on both files; (3) the gate,
  `python scripts/sense_check.py <target-hospital-admissions.csv> <both files>`,
  with the truth file at the vintage the run used; a FAIL stops the
  round, no file is committed, and this lane reports the failing states
  to Ely with the cap level that would clear them; (4) the submission
  commit on FluBNF_submission, the compare link, Ely opens the hub PR.
  Until the branch is on main this lane runs the scratch copy
  (tools/tail_gate.py) with the same rule; the two agree.
- 2026-10-22 (04:46 UTC): GITHUB'S TESTS WORKFLOW IS GREEN ON main 744e654
  (the #46 merge; run 39721926994, success, 15 min), on the PR head
  0a45b16 (both the push and the pull_request runs) and on every dev
  commit since the rounding fix through 9376a25. Together with the cloud
  suite (04:35 UTC) that closes the check on the fix. The Model lane's
  note of 04:36 UTC: the Oracle SIHRS width screen on full seasons has
  started on the lab Mac, control first, the upper-tail rule scored
  after at 8x, 10x and 15x; this lane's cloud twin for those arms is in
  the entry of 04:40 UTC. The check-in that read this result is spent;
  nothing on main waits on this lane.
- 2026-10-22 (04:40 UTC): ELY IS RUNNING 8x, 10x AND 15x RETROSPECTIVES ON
  THE MAC FOR BOTH MEMBERS (the Oracle the longest). The cloud twin, run
  now so the Mac's numbers have something to check against: the 8x arm
  added to tools/shrinkloc_screen.py (post hoc on the stored cells, the
  Oracle's 44 stage-rule weeks at k = 0.7, the Groundhog's three retro
  seasons; replays/shrinkloc_result8.txt). relWIS natural, cov95, h3
  band/median typical:
    Oracle    k0.7 0.671 .930 4.6x | clip8 0.680 .884 3.4x | shrink8 0.699
              .840 3.4x | clip10 0.674 .898 | shrink10 0.688 .869 | clip15
              0.670 .917 | shrink15 0.674 .906
    Groundhog none 0.660 .936 4.7x | clip8 0.667 .912 3.9x | shrink8 0.687
              .881 3.9x | clip10 0.663 .921 | shrink10 0.676 .900 | clip15
              0.660 .931 | shrink15 0.664 .924
    Groundhog, September-October weeks only: none 1.024 | clip8 0.935 |
              shrink8 0.791 | clip10 0.963 | shrink10 0.823 | clip15 0.996
              | shrink15 0.913
  Reading: 8x shrink costs the Oracle 4.3% season-wide with 95% coverage
  down to 0.84, and the Groundhog 4% season-wide, while it is the best
  September-October form for the Groundhog (whose October cells sit at
  the baseline). The pattern is monotone: tighter helps the Groundhog's
  October and hurts everything else. History (Now, 04:20 UTC) puts 8x
  near the 80th percentile of realised October h3 growth, so an 8x cap
  on a 97.5% quantile under-covers by construction in a 2022-like
  October. The standing recommendation holds: shrink at 15x for both,
  10x if the first capped week scores well. What the Mac should
  reproduce: the cap is an output-stage rule on stored quantiles, so a
  retrospective on the same weeks should land on these numbers within
  rounding (the whole-admission rounding moves values by at most 0.5);
  a difference beyond that is a difference in the cells (weeks, the
  narrowing, the own-share form), not in the cap. The Model lane's
  retrospective is the record; this screen is the check.
- 2026-10-22 (04:35 UTC): THE FULL SUITE ON dev (519e20f, the rounding
  fix and the notes) PASSES IN THE CLOUD: exit 0, no failure, on the
  second run. The first run (stop at first failure) stopped at 88% on
  app/tests/test_season_run_marks.py::test_the_season_page_and_its_report_keep_one_mark
  (an extra "tip-restart" mark on the season page), a UI test the PR does
  not touch; the test passes alone on dev and on main before the fix
  (c401bbd), and the whole suite passed on the rerun, so it is an
  order-dependent flake in the season page's tests, not the cap's. Noted
  for the Model lane: the Mac's 22 failures are its setup; the cloud sees
  none. GitHub's tests workflow runs on 744e654 (main) and 519e20f (dev)
  were still in progress at this entry.
- 2026-10-22 (04:21 UTC): PULL REQUEST #46 (dev TO main) MERGED BY ELY AT
  04:21 UTC, merge commit 744e654 (two parents, aacbefd and 0a45b16; a
  merge commit), a minute after it opened. main now carries the rounding
  fix: the cap's moved levels are whole admissions in both forms. The
  Wednesday 2026-10-28 round runs main at or after 744e654. The full
  suite's cloud run on dev (275134e and after) was past 60% with no
  failure when the merge landed; its result is recorded below when it
  finishes. The PR subscription closed with the merge.
- 2026-10-22 (04:20 UTC): PULL REQUEST #46 (dev TO main) OPENED BY THIS
  LANE AT ELY'S WORD: https://github.com/elyfmiller/flubnf/pull/46,
  "Upper-tail cap: moved levels rounded back to whole admissions, kept
  monotone", 7 commits over main (aacbefd), 5 files, +202/-5. The Oracle
  SIHRS agent's fix (branch tail-cap-whole, b3992e7, merged into dev as
  275134e at Ely's word): the cap ran on hub rows already in whole
  admissions and wrote the moved levels back as decimals in both forms
  (about 2,000 values a member at 10x shrink on the 2026-10-24 files; a
  few hundred in clip mode from a non-integer limit), and one decimal
  turns pandas' value column to float, so every row would have read
  "14.0". whole_block rounds the moved levels half to even and keeps the
  block monotone; the limit is met within half an admission; untouched
  rows keep their integers. This lane's review: sound; a rounded shrunk
  level cannot fall below the integer median and a rounded clipped level
  cannot fall below an untouched level beneath the limit, so the
  monotone step never writes a float. tests/test_tailcap.py (12) and
  app/tests/test_knobs.py pass on dev, 153 tests; the full suite's cloud
  result to follow on the PR. No effect on the screens or the
  three-round review beyond rounding. The body carries no attribution
  (the integration's footer edited out at once). Ely's merge command, a
  merge commit, never squash:
  `gh pr merge 46 --merge --repo elyfmiller/flubnf`, or `git fetch origin
  main dev && git checkout main && git merge --no-ff origin/dev && git
  push origin main`. Subscribed to the PR; the Wednesday round runs main
  after this merge.
- 2026-10-22 (04:20 UTC): WHAT HISTORY SAYS THE CAP SHOULD BE (Spencer's
  method, run on our data). Spencer's reply to Ely: his team caps on
  "historic changes observed in the data over 4 weeks" and wants it as a
  topic for next Wednesday's forecasting call. Ely's question: every
  method knows too wide and too narrow but not the width that scores
  best. This lane's reading: WIS is proper, so the best width is the
  calibrated one, and the retrospective (coverage and relWIS by
  leave-one-season-out, which chose k = 0.7) is the estimate of it; the
  limit is the sample, four Octobers, not the idea. Spencer's bound and
  our n are estimates of the same quantity from the same data, so this
  lane computed his: the realised value over the recent level (mean of
  the last 3 weeks, as output.tail_cap defines it) for every jurisdiction
  and every week within 2 epiweeks of EW42 in 2022-2025. Jurisdictions
  with a recent level of 10 or more (474 cells per horizon): 97.5th
  percentile 3.8x at h0, 7.2x at h1, 11.4x at h2, 19.3x at h3; 95th 15.4x
  and 90th 11.8x at h3; the h3 maximum 37.8x. With all levels in, the
  tiny-base cells push h3's 97.5th to 34x (the Ohio-style cells, now
  tasked to the Model lane). Any week of the year at a level of 10 or
  more: h3 97.5th 10.9x, 99th 16.4x. So 15x on the h3 97.5% quantile is
  the October 95th percentile of realised growth, 20x is the 97.5th, and
  10x is near the 85th, below what a 97.5% quantile should allow if an
  October like 2022's recurs. The standing recommendation holds (the
  location-wide shrink at 15x for both members); 10x is a bet on a mild
  October, not a calibrated choice. Script: the inline computation in
  this lane's session, data the hub truth through 2026-10-17. Ely's
  draft reply to Spencer is unsent; this lane proposed one sentence
  carrying the 19x number and offering the comparison for Wednesday.
- 2026-10-22 (04:05 UTC): THE GROUNDHOG'S DOUBLE-PEAKED OHIO BAND IS A
  DEFECT, TASKED TO THE MODEL LANE (For other lanes, the Groundhog
  entry). Ely asked why Ohio's interval peaks at horizon 1, dips at
  horizon 2 and rises at horizon 3 (the 10-24 file: 97.5% quantile 763,
  3638, 936, 5864 at h0-h3 over medians 76-191). Cause, read from Ohio's
  own history in the truth file: Ohio reported 1, 10, 229, 17, 24
  admissions in the weeks of 2024-10-12 to 2024-11-09; the 229 of
  2024-10-26 is a one-week reporting spike. The own-state donor cell
  anchored on the 1 of 2024-10-12 carries growth ratios of 229x at
  horizon 1, 17x at horizon 2 and 24x at horizon 3, and under the
  own-share form (own cells at half the weight) that single cell sets the
  horizon-1 tail. The location-wide shrink keeps the shape by design, so
  the dip survives it; the clip flattens it. Ely: "this should be tasked
  to be fixed by the groundhog model, this is a bad defect". The scope
  across the EW42+-2 donor window, all states, four seasons (3,604 donor
  cells): 48 ratios above 20x, 38 of them from base weeks of 5 or fewer
  admissions; 11 above 50x, Ohio 229x, Idaho 141x, Texas 103x, Oregon
  75x, Arizona 68x, Minnesota 54x, Delaware 53x among them. This lane
  does not touch flubnf/analogue.py; the fix is the Model lane's. Until
  it lands, the cap is what keeps these cells out of the hub file.
- 2026-10-22 (03:43 UTC): PULL REQUEST #45 (dev TO main) MERGED BY ELY AT
  03:43 UTC, merge commit aacbefd (two parents, c401bbd and 1c7f7f8; a
  merge commit), three minutes after it opened. main now equals dev
  (1c7f7f8): the upper-tail cap and its two forms, the notes, the
  handoff. Wednesday 2026-10-28, Ely's laptop on main: the five override
  values (seed season_total_early, weight 0.25, narrowing 0.7, upper-tail
  cap n, upper-tail form), one reason; this lane's gate
  (tools/tail_gate.py, 30x) on both files before the submission commit.
  Ely's choice of mode and n is still open (this lane's reading: shrink
  at 15x for both members). The PR subscription closed with the merge
  and the check-in was cancelled.
- 2026-10-22 (03:40 UTC): tail-cap MERGED INTO dev (69f5fc4, a merge commit
  as Ely, at Ely's word) AND PULL REQUEST #45 (dev TO main) OPENED BY
  THIS LANE: https://github.com/elyfmiller/flubnf/pull/45, "Upper-tail
  cap for both members (clip or location-wide shrink), for the
  2026-10-28 round", 20 commits over main (c401bbd), 7 files, +866/-1:
  flubnf/tailcap.py, the two knobs, the pipeline wiring,
  tests/test_tailcap.py, docs/ORACLE-SIHRS.md 6c, the notes. Every commit
  authored and committed as Ely, no trailers; the body carries no
  attribution (the integration's footer edited out at once). Ely's merge
  command, a merge commit, never squash:
  `gh pr merge 45 --merge --repo elyfmiller/flubnf`, or `git fetch origin
  && git checkout main && git pull --ff-only origin main && git merge
  --no-ff origin/dev -m "Merge pull request #45 from elyfmiller/dev" &&
  git push origin main`. After the merge the laptop runs main on
  Wednesday with the override values (seed, weight, narrowing, the cap
  and its form) and the gate before the commit.
- 2026-10-22 (02:56 UTC): THE CAP KNOB IS ON BRANCH tail-cap FOR ELY'S MERGE
  INTO dev; THE LAST THREE ROUNDS REVIEWED WITH THE FIXES. At Ely's go
  ("write the cap knob, start at 15x"): flubnf/tailcap.py (CAP_PRODUCTION
  0 = no cap, RECENT_WEEKS 3; recent_level, limit_for, cap_block,
  cap_rows), the knob output.tail_cap (BOTH members, output stage,
  method class, 0-100; a run at n > 0 is a modified run, NOT_IN_RETRO),
  the wiring in app/ui/pipeline.py step 4 on both members' hub rows after
  the Oracle step, the narrowing and the floor (the run record carries
  n, the weeks and the cells touched per member), docs/ORACLE-SIHRS.md
  6c, tests/test_tailcap.py (7) and the knob default in
  app/tests/test_knobs.py; the full suite passed on the branch; commit
  1138da9 as Ely, pushed. Wednesday's run then sets four values by
  override: seed season_total_early, weight 0.25, narrowing 0.7, cap 15.
  The review (tools/review3_build.py, review3_score.py, review3_plots.py;
  review3/ in the Submission scratchpad; the figures sent to Ely): the
  rounds 10-10, 10-17 and 10-24 rebuilt with the fixes (Oracle: k 0.7
  post hoc where unnarrowed, cap 15x on the vintage's recent level;
  Groundhog: the own-share regeneration where the file was pooled, cap
  15x). Tails at h3 (typical state / max / states over 30x): Oracle
  15.5x / 134x / 7 -> 7.9x / 15x / 0 (10-10), 59.2x / 244x / 45 -> 14.4x
  / 19x / 0 (10-17), 20.4x / 55x / 9 -> 15.0x / 15x / 0 (10-24);
  Groundhog 25.2x / 56x / 11 -> 14.5x / 15x / 0, 21.1x / 46x / 1 ->
  14.5x / 19x / 0, 20.4x / 81x / 9 -> 15.0x / 15x / 0. Scores on the
  three scorable cell sets (47 models): Oracle fixed 0.613, rank 22 (as
  submitted 0.755, 36), log 0.731 (32); Groundhog fixed 0.856, rank 40
  (0.922, 42), log 0.715 (30). Against the members on 10-24 the fixed
  files sit inside the members' envelope with no flags but not at their
  typical width (h3 tail 15x against ABERT 6x, INFLAenza 8x, FourCAT 9x,
  epymorph and vulPES 12x; h3 band 5.4-5.7x against 2-5x); 10x would
  reach it. Week 1's Oracle cells are the old pin narrowed and capped,
  an approximation. Not yet independently verified.
  Added 03:05 UTC, Ely's variant screened: a target-driven narrowing
  instead of the clip (per block the smallest extra exponent about the
  median that brings the 97.5% quantile to the limit, k = ln(L/m) /
  ln(q/m), the shape kept, no ties; "up" = the levels above the median
  only, "sym" = the whole block; a block whose median is already above
  the limit is left alone). Oracle, 44 weeks, pooled relWIS natural /
  log, cov95: cap 15x 0.670 / 0.727, 0.91; adapt 15x up 0.673 / 0.731,
  0.91; adapt 15x sym 0.672 / 0.728, 0.91; adapt 20x up 0.671 / 0.728,
  0.93; adapt 10x up 0.681 / 0.741, 0.87; the residual share of h3
  cells over 30x 1.2-1.6% (medians already above the limit).
  Leave-one-season-out still picks the clip (20x, 20x, 15x). Groundhog:
  cap 15x 0.630 / 0.647; adapt 15x up 0.632 / 0.648; sym 0.631 / 0.648;
  adapt 10x up 0.637 / 0.654. Reading: the clip scores 0.2-0.5% better
  because it piles the excess mass at the limit, which WIS rewards
  whenever truth lands below it; the target-driven form keeps a smooth
  tail at that small cost. The hub's band plots draw the 50% and 95%
  edges, so a clipped file shows no staircase there; the ties are
  visible only in the quantile listing.
  Added 03:20 UTC, Ely's form as meant: a LOCATION-WIDE shrink,
  the exponent the worst horizon needs applied to every horizon of that
  location above the median (k_loc = min over h of ln(L/m_h)/ln(q_h/m_h)),
  so the band keeps its fan across the weeks and only the worst horizon
  touches the limit (tools/shrinkloc_screen.py, replays/shrinkloc_result
  .txt; review3/fig6, fig7). Oracle, 44 weeks, relWIS natural / log,
  cov95: clip 15x 0.670 / 0.727, 0.92; shrink-loc 15x 0.674 / 0.735, 0.91;
  clip 10x 0.674 / 0.732, 0.90; shrink-loc 10x 0.688 / 0.754, 0.87.
  Groundhog season-wide: clip 15x 0.660, shrink-loc 15x 0.664 (0.92);
  clip 10x 0.663, shrink-loc 10x 0.676 (0.90); September-October weeks:
  none 1.024, clip 15x 0.996, shrink-loc 15x 0.913, clip 10x 0.963,
  shrink-loc 10x 0.823. Reading: the location-wide form gives the right
  shape (the Groundhog's 10x box is gone) and the largest October gain,
  at a season-wide cost of 0.4-2.5% because it squeezes every horizon of
  a location whenever its far tail is wild, in season too; the clip is
  the better scorer on whole seasons, the shrink the better October
  forecast and the better-looking file. Ely's call; a mode on the knob.
  Added 03:38 UTC: the mode is on the branch (tail-cap aaa0e82, authored
  as Ely, the full suite green): knob output.tail_mode, choices clip
  (the registered default, flubnf.tailcap.MODE_PRODUCTION) and shrink
  (the location-wide form, exponent_needed and shrink_block in
  flubnf/tailcap.py; cap_rows takes the mode; the run record carries it);
  in effect only with output.tail_cap above 0; NOT_IN_RETRO like the cap.
  Wednesday's settings panel can set either form and any n; Ely's choice
  of mode and n is still open (this lane's reading: shrink at 15x for
  both members, 10x if the first capped week scores well).
- 2026-10-22 (02:39 UTC): THE TAIL SCREENS, BOTH MODELS: AN UPPER-TAIL CAP AT
  15x THE RECENT LEVEL CLEARS THE GATE AT NO COST ON THE REPLAYS. No engine
  time; the cap = every quantile above the median clipped at N times the
  recent level (the mean of the last three reported weeks at the as-of
  date, settled truth), applied after the narrowing; the cells, arms and
  summaries in replays/tail_screen_result.txt (Oracle; tools/
  tail_screen.py and tail_screen_summary.py; 9,152 cells of the 44
  stage-rule weeks at w 0.25; the k = 1 and k = 0.7 rows reproduce the
  shrink screen) and replays/gh_cap_result.txt (Groundhog;
  tools/gh_cap_screen.py on the own-share retro's 17,116 state cells,
  flubnf groundhog retro all --aux flusurv, which reproduces the record
  0.6604). Not yet independently verified (to do before Monday).
  - Oracle, pooled relWIS natural / log, cov95, h3 share of cells over
    30x: k 1.0 0.720 / 0.736, 0.99, 35%; k 0.7 0.671 / 0.727, 0.93, 15%;
    k 0.7 + cap 20x 0.669 / 0.726, 0.92, 0%; + cap 15x 0.670 / 0.727,
    0.91, 0%; + cap 10x 0.674 / 0.732, 0.90, 0%; k by horizon
    0.7/0.7/0.6/0.5 0.679 / 0.740, 0.89, 4.5% (squeezes every state:
    not the tool). Leave-one-season-out over all arms picks k 0.7 + cap
    20x twice and + cap 15x once; by block the cap changes nothing
    beyond the third decimal except early 2023-24 (0.829 -> 0.810).
  - Groundhog (own-share form), season-wide: no cap 0.660 / 0.650, cov95
    0.936; cap 20x 0.660 / 0.650; cap 15x 0.660 / 0.651, 0.931; cap 10x
    0.663 / 0.653, 0.921. In the September-October as-of weeks (772
    cells, where the form sits at the baseline, 1.024 / 0.747) the cap
    helps: 20x 1.008, 15x 0.996, 10x 0.963 (log 0.737), cov95 unchanged
    at 0.885; the h3 tail typical 20x -> 15x / 10x.
  - This week's files under the cap (tools/tail_gate.py arithmetic):
    Oracle at 15x: typical and maximum h3 tail 15x, band over median 5.4x
    (8.4x now), 39 states touched, the US untouched (53,025 is 11x);
    Groundhog at 15x: 15x / 15x, band 5.7x (7.6x now), 46 states touched,
    the US 78,635 -> 61,180. At 10x both would read 10x typical and
    3.7-3.8x bands, the members' range, at a replay cost of 0.005 (Oracle)
    and 0.003 (Groundhog season-wide, a gain of 0.06 in October).
  - Reading for Ely: ship k 0.7 plus a cap at 15x on both models for the
    2026-10-28 round (10x if the goal is the members' typical tail at
    once), by override with a card sentence, the gate run before the
    commit. The cap needs code: an output-stage knob for both models
    (output.tail_cap, N times the recent level, quantiles above the
    median only, recorded in the run record), on a branch with Ely's go,
    then dev to main before Wednesday. The structural Oracle work (prior
    bounds, swarm carry) stays with the Model lane.
- 2026-10-22 (02:26 UTC): SPENCER'S RED FLAGS ON ROUND 2026-10-24; THE TAIL
  GATE; ELY'S GOAL FOR 2026-10-28. Spencer Fox's mail to Ely and Rich
  (2026-10-21 18:47 MST, "Red flags from report", his NAU-ensemble round
  report attached): "the forecasts this and last week triggered some red
  flags", 10 of them, all ours and all the far-horizon upper tail
  (97.5% quantile at horizon 3 against the recent level): Groundhog AZ
  40x, ID 66x, OH 84x, OR 43x, TX 47x, WV 36x; Oracle IA 32x, MI 40x, NH
  38x, WV 39x. His member table has our last-horizon medians in line
  with the other members (typical ratio to the others' median 1.05x
  Groundhog, 1.04x Oracle; more than 1.5x apart in 4% and 13% of 53;
  FourCAT 0.75x / 38%, Copycat 1.58x / 64%). He keeps both models in the
  NAU ensemble and asks for a chat and a plan; Ely offered Monday after
  2pm or Wednesday morning and replied (the text in chat; the cause by
  model, the narrowing as the first attempt, why we submitted, the 30x
  rule adopted, the screen starting, and that he may drop either model
  if it keeps flagging).
  - Why this lane did not catch it: the sense check measured width as
    the 95% band over our own median, summarised by the median across
    states (8.3x at h3 this week), and reported the extremes (Wyoming
    28x, Ohio 31x) as the widest, not as failures; Spencer's rule
    measures the 97.5% quantile against the recent observed level per
    state with a threshold, and at h3 our medians are already 2-3x the
    last count, so Michigan reads 21x by ours and 40x by his. No rule in
    the check stopped the commit. Owned by this lane.
  - The gate, from tonight (tools/tail_gate.py in the Submission
    scratchpad; to go into scripts/sense_check.py on a branch for Ely's
    merge): 97.5% at each horizon over the recent level (mean of the last
    three reported weeks), FAIL when any horizon-3 ratio exceeds 30x. On
    this week's files it fails both: Oracle 9 states (WV 55x, ND 44x, CT
    43x, MI 43x, MD 42x, NH 40x, VT 39x, NM 35x, DE 32x; typical state
    20x; the other teams' files 8-12x typical, 0-4 states over 30x),
    Groundhog 9 (ID 81x, OH 80x, TX 58x, WV 52x, OR 51x, AZ 36x, TN 34x,
    DE 33x, CT 31x). A file that fails the gate is not staged.
  - Ely's goal (2026-10-22): by the 2026-10-28 round both models' width
    near the NAU ensemble members'. Targets this lane will screen
    against: no state over 30x at h3, the typical state's 97.5% over the
    recent level near 10-12x (the members' range this week), the 95% band
    over the median at h3 near 3-5x. The screen (tools/tail_screen.py,
    no engine time, the 44 stored stage-rule weeks): narrowing exponent
    by horizon, an upper-tail cap at N times the recent level after the
    narrowing (N 10-30), combinations; leave-one-season-out; the gate as
    a column; the Groundhog next (the cap on its retro cells, the Model
    lane's kernel arm). Result and recommendation by Monday 2026-10-26.
  - This week's submission stands as committed (2526b906); the files
    passed the hub's checks and Spencer keeps them in his ensemble.
- 2026-10-21 (19:00 UTC): WEEK 2 SCORED AT HORIZON 0 (the 2026-10-17 round
  against the week ending 10-17, truth as on the hub 10-21, 84ced076; 57
  models with 50+ cells; relative WIS against FluSight-baseline on common
  cells; the same inline scorer as week 1). Oracle SIHRS as submitted
  (unnarrowed, stage rule, w 0.25, Alaska dropped): relWIS 0.802, rank 46
  of 57; log 0.789, rank 42; coverage 50/95 0.82/1.00; US WIS 405 (truth
  4,698, our median 4,772). The narrowed re-run of the same week
  (tested in the app 2026-10-16, the configuration that ships from this
  round): 0.629, rank 27; log 0.712, rank 25; coverage 0.67/1.00; US
  281. Groundhog (pooled form): 0.975, rank 51; log 0.754, rank 39.
  FluSight-ensemble 0.557 (11) / 0.644 (3); DMAPRIME-HYB 0.518 (4) /
  0.632 (1); field median 0.650 / 0.723; NAU-ABERT 0.594, NAU-vulPES
  0.680, NAU-FourCAT 0.689, NAU-epymorph 1.030. Reading: the baseline is
  beaten in both weeks (week 1 0.902, week 2 0.802 as submitted); with the
  narrowing the week-2 gap to the ensemble at horizon 0 is 13% natural
  and 11% log, mid-field; the remaining gap is the medians (the log rank
  25 against the ensemble's 3) and the horizon-3 width, which no cell
  scores yet. This week's submission (round 10-24) ships the narrowed
  configuration, so its horizon-0 standing should resemble the re-run's.
  Early field for 10-24 (seven files on the hub at 17:46 UTC): the
  Oracle's h0 band 1.83x the median is mid-field (Cornell 1.03,
  HallAI 1.75, epymorph 2.00, CountCast 2.55, baseline 4.40); at h3
  8.32x against the baseline's 7.43x and the others' 2.0-4.8x, the
  Groundhog 7.59x; US h3 medians: ours 11,961 and 11,724, epymorph 9,301,
  CountCast 9,317, Cornell 22,724.
  Added 19:40 UTC, the revised pair inferred on the same 156 cells (47
  models with all three cell sets; ranks = where the revised row would
  sit among them): the Oracle narrowed after the fact (week 1 from the
  submitted old-pin file at k = 0.7, week 2 the live re-run) pooled
  0.614, rank 22 (week cells 0.664 / 0.572 / 0.629), log 0.734, rank 33;
  the Groundhog in the own-share form (flubnf groundhog retro 2026-27
  --aux flusurv --with-us at own share 0.5 on bd6242f, the 10-10 vintage
  reproducing Ely's re-run file median for median) pooled 0.871, rank 41
  (0.877 / 0.838 / 0.913), log 0.715, rank 30. As submitted: Oracle 0.755
  (36) / 0.801 (36), Groundhog 0.922 (42) / 0.713 (29); ensemble 0.498
  (4) / 0.598 (4); INFLAenza 0.506 / 0.596; vulPES 0.693 / 0.681;
  FourCAT 0.700 / 0.778; epymorph 1.030 / 0.888; field median 0.631 /
  0.689. Week 1's Oracle cells are the old pin narrowed, not the stage
  rule, so the inferred standing is an approximation of the shipping
  configuration there.
- 2026-10-21 (18:10 UTC): ROUND 2026-10-24 (EW42) STAGED FOR ELY'S PULL
  REQUEST. Ely sent the two files from the laptop's run on main (c401bbd)
  with a weekly report; the report is LAST week's (reference date
  2026-10-17, data through Oct 10, knobs digest 3d7ef6b7: seed rule and
  weight only), so this week's run record (the narrowing block, the
  knobs digest, the override reason) is not confirmed from the files
  here; asked Ely for this week's report, which came within the hour
  and confirms the run: reference date 2026-10-24, data through Oct 17,
  model settings "Seed denominator expected total (early season),
  Oracle blend weight 0.25 (default 0.5), Spread narrowing 0.7
  (default 1)", Groundhog "own-state donors 0.50", exported under the
  hub names by override, reason "Early Season Issues", app build
  6075c03 (dev at that hour: main's code plus this lane's notes
  commits, no code difference). The files themselves carry the
  narrowing: the Oracle's 95% band over the median is 1.83x at h0 and
  8.32x at h3 (median over 53 locations; 1.96x and 9.56x on last week's
  narrowed re-run; 3.28x and 25.5x unnarrowed), 50% band 0.52x and
  1.58x; widest h3 Wyoming 28.3x. The Groundhog in its own-share form:
  3.67x and 7.59x (last week's re-run 3.98x and 8.37x), widest h3 Ohio
  30.6x. Both files: 4,877 lines, 53 locations (Alaska and US in),
  horizons 0-3 for 2026-10-24 to 2026-11-14, 212 monotone blocks each,
  integers; both pass all 30 hubValidations checks against cdcepi main
  a0215ecc (TZDIR set, the conda R). Truth now through 2026-10-17 (hub
  target data 84ced076): US 4,698 (1.16x the week before); the 10-10
  week revised up 5.4% (US 3,835 -> 4,044; states median +5.5%, 10th-90th
  1.00-1.23). Sense check against the last observed week: Oracle h0
  medians 1.22x it (10th-90th 1.00-1.37; US 5,907 = 1.26x), the last
  observed inside the h0 50% band in 0.79 and the 95% band in 1.00 of 53;
  h0 median below the last observed in Alaska, Hawaii, Maine, Montana and
  Wisconsin (0.89-0.94); h3 medians 2.26x (US 11,961 = 2.55x). Groundhog
  h0 1.10x (1.00-1.15; US 5,168), the last observed inside its 50% band
  in 0.98 of 53. Both plausible beside last week's growth (states median
  1.14x, US 1.16x). The US at h3: Oracle 2,208-11,961-53,025, Groundhog
  1,918-11,724-78,635. Submission: FluBNF_submission fast-forwarded to
  cdcepi main a0215ecc (the cdc remote's fetch failed on the proxy's
  stale name, the URL fetch worked: the fork's repository name is now
  FluSight-forecast-hub, mixed case), the two files added under
  model-output/NAU_PyBNF-OracleSIHRS/ and model-output/
  NAU_PyBNF-GroundHogCGR/, byte-identical to the uploads, commit 7b80f676
  "NAU_PyBNF forecast 2026-10-24 (EW42)" as Ely (a first push had the
  files under a wrong folder and was amended and force-pushed within
  minutes on this lane's own branch, before any pull request), pushed to
  the fork; at 19:50 UTC, with Ely's go to open the pull request, cdcepi
  main had moved again (1bfa4b26, other teams' files), so the commit was
  re-based onto it as 2526b906, the same two files, one commit over
  main, force-pushed with lease on this lane's own branch before the
  pull request. Compare link for Ely's hub pull request:
  https://github.com/cdcepi/FluSight-forecast-hub/compare/main...elyfmiller:FluSight-forecast-hub:FluBNF_submission?expand=1
  (the hub's PR validation runs the same 30 checks). Three other teams'
  10-24 files were on cdcepi main at 16:33 UTC; the field comparison
  follows when more are in.
- 2026-10-21 (01:30 UTC): THE Reff PRIOR BOUND ARM, SCORED; RECOMMENDATION:
  NOT FOR WEDNESDAY, RUN THE 44-WEEK SCREEN FIRST. The arm (the entry of
  2026-10-20 22:52 UTC; relaunched 00:10 UTC after the container paused
  the first attempt, done 00:56; the 10-10 stage control done 01:12;
  14-16 minutes a week) against the stage replays, all at w = 0.25
  (tools/reff_compare.py, replays/reff_result.txt; an independent
  recompute reproduced every figure and a skeptic's pass added the
  corrections below, replays/verify-reff/):
  - Bands (95% band over the median, median over the 52 jurisdictions):
    h3 43.2x -> 37.2x (09-26), 27.2x -> 22.8x (10-03), 25.5x -> 21.4x
    (10-10); per-location band ratio 0.86-0.87 at h3 (10th-90th 0.72-1.07,
    narrower in 40-46 of 52), 0.95 at h0; the filter alone 38.9 -> 34.5,
    24.5 -> 20.0, 22.2 -> 19.2 at h3; narrowed at k = 0.7, h3 9.60x ->
    8.46x on the 10-10 vintage. The change is real in aggregate (paired t
    -6 to -8 over the jurisdictions; the five Oracle seeds spread the band
    by only 2-5%) and not resolved in any single jurisdiction (one
    replicate against another spans 0.75-1.36; Welch t resolves 7-11 of
    52). Same at w = 0.5 (0.85-0.87).
  - Medians: within 1% at h0; at h3 DOWN 2-3% (ratios 0.97-0.98; 12 of 51
    jurisdictions more than 5% below the submitted 2026-10-17 file). Not
    "unchanged".
  - Scores on the 156 scorable cells (09-26 h0 and h1, 10-03 h0): WIS
    15.17 -> 14.60 unnarrowed (ratio of sums 0.963; location-cluster
    bootstrap 0.95-0.98), 12.48 -> 12.15 narrowed (0.973; 0.96-0.99); log
    0.286 -> 0.283 and 0.268 -> 0.267, the narrowed log gain unresolved
    (0.987-1.001). The whole gain is dispersion (11.37 -> 10.80; the
    penalty 3.80 unchanged): the arm is narrower, not more accurate; five
    large jurisdictions carry 57-70% of it, California loses. Coverage at
    k = 0.7 identical in both arms (0.56 / 0.88 / 0.97 at 50 / 80 / 95 on
    these h0-h1 cells); at k = 1 the 50% coverage slips 0.737 -> 0.718.
  - The bound buys what the narrowing already buys: on the 10-10 vintage
    the arm at k = 1 has the stage's band at k = 0.95, and the arm at k =
    0.7 equals the stage at k = 0.66. The forward paths show no use of the
    trimmed region at the origin (effective Reff 99th percentile 1.5-1.6;
    under 0.3% of paths above 2.0), and the base Reff is modulated by the
    harmonic (eps1 0-1), so the bound caps the parameter, not the
    effective number. No fast-growing cell this October lost coverage
    (the 20 cells with truth at 1.8x the anchor or more: 403 -> 399 WIS).
  - Not screened: h2-h3 (where the bound acts three times as strongly as
    at h0) and any past season; k = 0.7 was chosen with the unbounded
    prior. Against the team's own standard for the narrowing (44 weeks,
    three seasons, 9,152 cells, leave-one-season-out, bootstrap) this is
    156 in-sample cells of one season at h0-h1.
  - The cloud reproduces the laptop: the 10-10 stage control's medians
    match the submitted 2026-10-17 file (ratio 0.997 at h0, 0.996 at h3,
    38 of 51 h0 medians identical after rounding) and its h3 band 25.49x
    against the file's 25.50x; the cloud is a faithful testbed for the
    live configuration.
  - Reading for Ely: do not add the bound on Wednesday. It is a fourth
    override on the registered member, it is nearly interchangeable with
    a narrowing exponent 0.05 lower, it lowers the horizon-3 medians, and
    it is unvalidated beyond the weeks that motivated it. The proper test
    is the 44-week screen (15-23 minutes a week in the cloud, 11-17 hours,
    the step and the narrowing re-chosen jointly: k against the bound,
    leave-one-season-out), feasible before the 2026-10-28 round on Ely's
    word. If Ely ships it anyway, the override reason must name it
    separately ("pf.prior.Reff 0.6-2.0, knobs digest d48a070d, screened on
    three 2026-27 vintages at horizons 0-1, not replay-scored on past
    seasons") and the "all replay-scored" phrase cannot cover it; the card
    needs a sentence for it, as for the narrowing. Wednesday stays at the
    three values.
- 2026-10-20 (22:52 UTC): THE Reff PRIOR BOUND ARM IS RUNNING IN THE CLOUD AT
  ELY'S GO. Ely's reading of the width (the swarm is still dispersed early
  in the season) and the answer that the jitter does not set the cloud's
  width (the Liu-West kernel preserves its covariance; pf_jitter 0.15,
  pf_shrink 1, forecast jitter 0, variance floor 1e-12; the engine
  resamples under ESS 0.5 N and records ESS after every update) led to
  the cheapest structural arm: the Reff prior's upper bound 2.0 against
  the shipped 2.5 (uniform 0.6-2.5, app/core/engines/pf.py VARS_1S),
  which the console already exposes as the knob pf.prior.Reff ("Prior
  range for Reff", Model settings, the filter group), so it needs no code
  and can run on Ely's laptop on Wednesday if it wins. Ely: "worth
  testing ... compare it for the last two forecasts ... if cheap, apply
  tomorrow". Running (replays/reff.sh, reff.log, the worktree at main
  c401bbd, engine 2fdadee0, the hub mirror's three 2026-27 vintages
  09-26, 10-03 and 10-10, the 10-10 file taken from cdc/main 86b03824):
  root replays/2026-27-reff20, knobs pf.seed_denominator=
  season_total_early and pf.prior.Reff=0.6,2.0 (knobs digest d48a070d),
  all 52 jurisdictions, 10,000 particles, 3 replicates, width 4, the
  Oracle step applied (w 0.5 primary, 0.25 logged); then the stage
  control for the 10-10 vintage (replays/2026-27-stage-1010), which the
  stored stage replay lacks. About 20 minutes a week on this machine.
  The comparison to follow: bands (95% band over the median, the upper
  quantile over the median) and medians per location and horizon, arm
  against stage, at w 0.25, with and without the narrowing 0.7; the
  scorable cells (09-26 h0 and h1, 10-03 h0 against the 10-14 truth)
  scored arm against stage; the 10-10 vintage against the submitted
  2026-10-17 file and the field's bands. A Reff bound is a change to the
  registered member (the frozen pre-registration), so it ships by
  override and a card sentence, like the narrowing.
- 2026-10-20 (22:40 UTC): PULL REQUEST #44 (dev TO main) MERGED BY ELY AT
  22:40 UTC, merge commit c401bbd (two parents, e97b227 and 4e764a0; a
  merge commit, as the rule says), three minutes after it opened, before
  CI had finished on the head (the same commits had passed the suite on
  dev). main now equals dev (4e764a0): the narrowing knob oracle.narrow,
  its record and tests, ORACLE-SIHRS.md 6b, and the lane notes are on
  main. Wednesday 2026-10-21, Ely's laptop on main: Seed denominator
  season_total_early, Oracle blend weight 0.25, Oracle narrowing 0.7, one
  override reason (suggested: "2026-10-12 and 2026-10-16 decisions:
  expected-total pin early in the season, Oracle weight 0.25, spread
  narrowing 0.7, all replay-scored; docs/team/submission.md"); the
  Groundhog in its own-share form (no knob to set, it is the default);
  export, sense_check.py (Ohio, Texas, Delaware at horizon 3 in the
  Groundhog file), then the two CSVs to this lane for the validator, the
  fast-forward of FluBNF_submission to cdcepi main, the commit "NAU_PyBNF
  forecast 2026-10-24 (EW42)" and the compare link. This lane's PR
  subscription closed with the merge and its check-in was cancelled.
- 2026-10-20 (22:37 UTC): PULL REQUEST #44 (dev TO main) OPENED BY THIS LANE
  AT ELY'S WORD: https://github.com/elyfmiller/flubnf/pull/44, "Oracle
  narrowing knob and the lanes' notes, for the 2026-10-21 round", 18
  commits over main (e97b227), 10 files, +961/-4: flubnf/oracle.py (the
  knob), app/core/oracle.py and app/core/knobs.py (oracle.narrow),
  tests/test_oracle.py, docs/ORACLE-SIHRS.md 6b, the lane notes. Every
  commit is authored and committed as Ely (bf044bd is Ely's own merge of
  oracle-narrowing from the laptop), no trailers; the body carries no
  attribution (the integration appended its footer again and it was
  edited out at once). Ely's merge command, a merge commit, never squash:
  `gh pr merge 44 --merge --repo elyfmiller/flubnf`, or `git fetch origin
  && git checkout main && git pull --ff-only origin main && git merge
  --no-ff origin/dev -m "Merge pull request #44 from elyfmiller/dev" &&
  git push origin main`. After the merge Ely's laptop runs main on
  Wednesday with the three values and one override reason.
- 2026-10-20 (UTC): ELY'S HYPOTHESIS, AN OWN-LOCATION WEIGHT ON THE ORACLE
  STEP'S DONORS, AGAINST THE STORED BANK. Ely asked whether weighting the
  Oracle step's donor draw toward the forecast location's own paths (the
  Groundhog's own-share idea) would reduce the member's width further,
  since after narrowing it is still the widest but one at horizon 3. What
  the stored stage replays say (oracle_bank/paths_<asof>.csv, as-of
  2026-09-26 and 2026-10-03):
  - The pool is small, not thousands: 288 and 318 admissions donor paths
    per week from 32 and 34 locations (the four seasons 2022-23 to
    2025-26, two epiweeks either side, the 10-admissions floor on
    W-1..W+2). Own-location paths: none for 21 and 19 of the 53
    locations in those weeks (Alaska, Colorado, Connecticut, Delaware,
    DC, Idaho, Iowa, Kansas, Maine among them), 1-4 for 8 and 10, 10 or
    more for 13 and 15 (the maximum 20: US, Florida, California), median
    2-3. An own share of 0.5 would put half the draws on a handful of
    paths for most states and on nothing for a third of them (the class
    would pass its share to the rest, as local_weights does).
  - The donors are not the width, and own-location donors are no tighter:
    the pool's four-week ratio rho_4 spans 0.86-1.27 (2.5th-97.5th
    percentile, sd of the log 0.09-0.10); Florida's own 20 paths span
    1.01-1.43 (sd 0.09), California's 0.96-1.22 (0.07), Texas's 0.92-1.16
    (0.07), New York's 0.88-1.21 (0.10), US 0.96-1.22 (0.06). The member's
    width is the filter's own forecasting sample (15.2x the median at h3
    on the 10-03 vintage under the stage rule, 7.0x under the old pin),
    which the step multiplies by 1.5-1.8x (the entry of 2026-10-16);
    weighting the draw can touch only that factor, and with donor spreads
    this small it would move it little. Medians: own-location median
    growth sits within 0.02-0.05 of the pool's (FL 1.05 against 1.04, NY
    1.09-1.11), so a small median shift at most.
  - Reading for Ely: as a width lever this is unlikely to pay, by the
    counts; the lever that reaches the field (h3 median 3.6x; ours 9.6x
    narrowed, the baseline 9.0x) is the filter's own early tail under the
    new seed (a Reff upper bound, a growth cap or the jitter: the engine
    arm, about 10 hours per arm in the cloud on the 44 stored weeks, the
    Model lane's item), which could change the medians too. If Ely wants
    the number rather than the argument, an own-share draw (a weighted
    index in flubnf.oracle.mixture_rows) can be screened on the stored
    samples of the 44 weeks without engine time, pre-registered, arms
    0.25 / 0.5 on the admissions half, with and without the narrowing;
    the member is the registered one (frozen pre-registration 67c9fa49),
    so any change ships by override and a card sentence, as the narrowing
    does.
- 2026-10-20 (UTC): THE NARROWED FILES VALIDATE; THE WIDE BANDS AGAINST THE
  NARROWED, SCORED AND BREAK-EVEN. Ely asked whether the narrowed forecast
  is acceptable to submit and how badly the wide one scores against it.
  - Validation: the two -modified files of the 2026-10-16 re-run (Oracle
    narrowed k = 0.7, Groundhog own-share), renamed to the hub pattern,
    pass all 30 hubValidations checks against the hub clone (the conda R
    in the Submission scratchpad, TZDIR set), max_hosp_popn_frac included.
    The hub's plausibility bound is 30% of the location's population
    (model-output/README.md, "Plausibility bounds"), so the wide file was
    never near it either: the US h3 upper quantile as submitted is 33 per
    100k (112,688), narrowed 15.5 (52,632), the ensemble 6.4 (21,681).
  - Scored where truth exists (the 2026-10-10 round at h0, the entry of
    2026-10-17 00:30 UTC): WIS 17.23 -> 14.47 (-16%), relWIS 0.902 ->
    0.759, rank 36 -> 24 of 52; US 295.8 -> 212.0.
  - Break-even on the 2026-10-17 round (tools/us_bands.py and an inline
    scorer; truth lands from 2026-10-22): for the US the narrowed band
    scores better whenever the count lands between 0.72x and 1.3x the
    median at h0 (3,450-6,160 around 4,772), 0.53x-1.5x at h1,
    0.21x-1.9x at h2, and anywhere up to 2.4x at h3 (21,640 around
    8,908); if the count lands at the ensemble's median the wide band
    scores 1.45x the narrowed at h0 (405 against 280; the ensemble 239)
    and 1.6x at h3 (3,084 against 1,897; the ensemble 835). The width
    cost alone (WIS at the median, summed over h0-h3): 5,894 as submitted,
    3,717 narrowed, 2,065 the ensemble. States (52 x 4 cells): the narrowed
    band is better within 0.54x-1.5x of the median at h0 (median over
    locations) and up to 3.5x at h3 (10th-90th percentile 2.5x-5.5x); in
    115 of 204 cells it is better for any count within a factor of two
    of the median either way.
  - Ely's question of the same hour, the weights: the Groundhog's own
    share (0.5 of the admissions-pool weight on the jurisdiction's own
    donor cells) is NOT applied to the Oracle step, whose donor pool is
    pooled across locations, the US row included (ORACLE-SIHRS.md,
    section 1; model.md Decided 2026-10-15: "the Oracle SIHRS is
    untouched (its pools never pass local)"). The Oracle's "weight one
    half" is a different quantity: the blend weight oracle.w between the
    filter's own growth and the donor path's (shipped 0.5, run at 0.25 by
    override from the 2026-10-17 round). An own-location form of the
    Oracle's bank has not been screened; its donor ratios are tight
    (0.6x-1.3x over four weeks), so the donors are not its width, but
    whether own-location donors would move its medians is an open
    question for the Model lane (a pre-registered screen, as for the
    Groundhog).
- 2026-10-20 (UTC): ELY'S MEETING BRIEF, TWO POINTS, SHORT AT ELY'S WORD (a
  full verification workflow was started and stopped when Ely asked for a
  sentence or two per point; these facts are from the files and two
  searches).
  - The Groundhog's shape. Until 2026-10-15 every jurisdiction's Groundhog
    had one shape: one pooled ratio distribution scaled by the
    jurisdiction's own anchor (DONOR-BANKS.md, section 6 and "Own-state
    weighting"). Measured on the 2026-10-17 files: the submitted (pooled)
    file's h3/h0 median ratio runs 2.00-2.33 over the 53 locations
    (coefficient of variation 0.04); the own-share re-run's runs 1.59-2.67
    (0.11). The shipped form from the 2026-10-21 round (#43): the
    jurisdiction's own donor cells carry half of the admissions-pool
    weight and the other 51 jurisdictions share the other half (each own
    cell about fifty times an outside cell), as a weighted empirical
    quantile; HHS-region weighting added nothing; the FluSurv-NET pool
    stays pooled and enters at weight one half by quantile averaging, so
    that half of the shape is still shared. The h3 95% band / median:
    pooled 8.4-9.8x (median 9.0); own-share median 8.4x but Ohio 27.7x,
    Texas 20.0x, Delaware 17.6x, Arizona 17.2x (their own October
    histories), a sense-check item for Wednesday's run.
  - Other teams, from the hub's 118 cards: three describe a post-hoc
    calibration of the quantiles. DMAPRIME-HYB (first in the week-1 field
    score, 0.597): "the spread around the median is scaled by per-target,
    per-horizon calibration factors chosen to minimize WIS on past
    out-of-sample forecasts", the same move as oracle.narrow;
    CMU-TimeSeries_Cal: online quantile calibration, MultiQT (Ding, Gibbs
    and Tibshirani, arXiv 2512.23671, additive offsets per level by online
    gradient descent); UM-DeepOutbreak: adaptive conformal inference post
    hoc. Literature for the justification (records seen): Rumack,
    Tibshirani and Rosenfeld 2022, PLOS Comput Biol 18(12) e1010771,
    "Recalibrating probabilistic forecasts of epidemics" (post-hoc
    recalibration of 27 FluSight Network forecasters, better calibration
    and log score); Gneiting, Raftery, Westveld and Goldman 2005, Monthly
    Weather Review 133:1098-1118 (EMOS: the ensemble spread rescaled by
    fitted coefficients, the standard post-processing in weather);
    Bracher, Ray, Gneiting and Reich 2021, PLOS Comput Biol 17(2) e1008618
    (the WIS and its dispersion / over / under decomposition, the hub's
    score). Material for the narrowing's card sentence when the default
    flips.
- 2026-10-17 (00:30 UTC): "IF WE HAD SUBMITTED THIS A COUPLE OF WEEKS AGO":
  THE NARROWING SCORED ON THE 2026-10-10 WEEK, BEFORE AND AFTER. Ely's
  question of 2026-10-16. What can be scored: the week ending 2026-10-10
  (truth as on the hub 2026-10-14, still revisable) at horizon 0 of the
  2026-10-10 round, and the stored stage-rule replays
  (replays/2026-27-stage: as-of 09-26 at h0 and h1, as-of 10-03 at h0, 52
  locations, no US). "After" is the quantiles narrowed about their median
  with k = 0.7 (flubnf.oracle.narrow_quantiles); the live knob narrows the
  samples before the output floor and the rounding, and a simulation of
  both orders on the 53 cells agrees to 0.02% of the mean WIS (the largest
  cell gap 0.5 WIS, Vermont at median 1). Script tools/narrow_score.py,
  outputs narrow-test/score_result.txt and score_cells.csv in the
  Submission scratchpad; two independent recomputations and a skeptic's
  pass (narrow-test/verify/) match all 418 cell scores to 1e-13.
  - First, what the 2026-10-10 round was: the shipped configuration (the
    to_date pin, weight 0.5), not the stage rule. The 2026-27-shipped cloud
    replay (same engine commit, same seeds) reproduces the submitted file's
    medians to rounding (median ratio 0.994), while the stage replay of the
    same data week (as-of 10-03, season_total_early, w 0.25) runs 14.5%
    higher (10th-90th percentile 1.07-1.27, higher in 50 of 52 locations).
    The weight is not the cause (w 0.25 against 0.5 in the same replay:
    ratio 0.995); the seed rule is.
  - The submitted round, horizon 0, 53 locations, before -> after (k =
    0.7): mean WIS 17.23 -> 14.47; log WIS 0.211 -> 0.196; relWIS against
    FluSight-baseline (52 common cells, no Iowa) 0.902 -> 0.759, rank 36
    -> 24 of 52 models; log relWIS 0.924 -> 0.864, rank 38 -> 36; coverage
    50/80/95 0.79/0.94/1.00 -> 0.68/0.89/0.96; hub decomposition
    (dispersion + over + under) 12.91 + 0.65 + 3.67 -> 8.86 + 0.88 + 4.73;
    MAE 18.8 unchanged (the medians hold). Rounding the narrowed quantiles
    to integers as a submission would: 0.758 / 0.862, 50% coverage 0.72,
    ranks unchanged. Better in 45 of 53 locations (US -83.7, Florida
    -16.3, California -9.6, Texas -7.7, New York -4.8; worse in Illinois
    +11.7, Puerto Rico +10.3, Pennsylvania +2.5, the median misses). US:
    truth 3,835, median 3,648, WIS 295.8 -> 212.0 (baseline 429.6,
    ensemble 184.0). The field for reference: median 0.803 / 0.811,
    ensemble 0.665 (12) / 0.735 (8), Groundhog 1.106 (44) / 0.832 (29).
  - The qualifications (the skeptic's, confirmed from the cell table): the
    US row carries 57% of the gain; on the 51 state cells the move is
    relWIS 1.061 -> 0.956 (rank 38 -> 32) and log 0.931 -> 0.872 (38 ->
    36), from worse than the baseline to a little better. Among the 47
    models with 50 or more common cells the ranks are 33 -> 21 natural and
    33 -> 32 log (three of the 52 have one or two cells). On the log scale,
    CDC's headline, the move is two places and the standing is set by the
    median misses (Vermont, Illinois, Puerto Rico, Idaho, Montana, New
    Hampshire), which the narrowing does not touch. Truth revisions cannot
    flip the ordering: it takes a joint rise of about 25% in every 10-10
    count or a US value above about 5,000 (the lag-0 revisions so far are
    +5-6% for US, which widen the gain). k = 0.7 was chosen on 2023-24 to
    2025-26 only (the 9,152-cell screen rebuilt from the stored records,
    0.720 -> 0.671 reproduced), so this season's cells did not enter the
    choice of k, though the lever itself was picked after the week-1 score
    showed the width.
  - The current configuration (the stage replays, w 0.25, 52 locations),
    before -> after: as-of 09-26 h0 (week 10-03) WIS 11.04 -> 9.39, log
    0.302 -> 0.295, 50% coverage 0.65 -> 0.48; as-of 09-26 h1 (week 10-10)
    19.87 -> 15.04, log 0.321 -> 0.288, 0.83 -> 0.67; as-of 10-03 h0 (week
    10-10) 14.59 -> 13.01, log 0.235 -> 0.221, 0.73 -> 0.52, 95% coverage
    1.00 -> 0.96; against the baseline on the 51 state cells relWIS 1.304
    -> 1.166, log 1.027 -> 0.971. Pooled over all 209 scored cells (two
    truth weeks; the 10-10 week enters three times): WIS 15.69 (11.76 +
    1.35 + 2.58) -> 12.99 (7.81 + 1.84 + 3.33), -17%, log 0.267 -> 0.250,
    lower in 176 of 209 cells (log 163); the two ties are Delaware at
    median 0.
  - For the Model lane, a watch item and not a decision: on the 10-10 week
    the stage rule's medians would have scored worse than the old pin's on
    the same 51 state cells (1.304 against 1.061 natural, 1.027 against
    0.931 log, both before narrowing). The state medians sum to 4,177
    against a truth of 3,835 (1.089, above truth in 37 of 52) where the
    old pin's sum to 3,565 (0.930, above in 30 of 52); the old pin's misses
    are under-prediction (0.30 of its WIS, 0.06 over), the stage rule's are
    split (0.16 under, 0.17 over). One week, one vintage, at the rule's
    first week; the 2026-10-17 round's live medians sit at the field's
    median (US 4,772 against the ensemble's 4,831; Now, 2026-10-16), and
    its truth lands 2026-10-22.
  - This season's one-week optimum is below 0.7 (natural WIS still falling
    at k = 0.5: 13.27 on the submitted h0, 12.00 pooled; log optimum 0.6),
    but 50% coverage at k = 0.5 is 0.35-0.55 where k = 0.7 holds the
    replays at nominal (0.48-0.52 at h0), and the screen said the same (k
    = 0.5 worse in every block on the log scale). 0.7 stands. The gain is
    large this fortnight because truth landed near the medians (width is
    0.75 of the submitted WIS against the screen's 0.56; across the
    screen's 24 block-season-horizon groups the width share predicts the
    k = 0.7 gain with r = 0.96, and the groups at 0.72-0.80 gained
    15-25%), not because early-season weeks gain in general: the screen's
    early-season h0-h1 cells gained 1.5% pooled and lost 5% in 2025-26.
    Nothing can be said this season for h2-h3, where the screen's gain is
    largest (h3 0.696 -> 0.632) and the narrowing does most (25.5x ->
    9.6x).
  Next: unchanged (dev to main by pull request on Ely's word; the
  2026-10-21 run on main with the three values).
- 2026-10-17 (00:00 UTC): THE NARROWING, TESTED IN ELY'S APP. Ely merged
  oracle-narrowing into dev (bf044bd, 2026-10-16) and re-ran the 2026-10-17
  week on dev with the three values (seed season_total_early, weight 0.25,
  narrowing 0.7; the Groundhog on its own-share form from #43). The
  -modified files came to this lane and were checked against the submitted
  run (tools/narrow_compare.py, narrow-test/result.txt and
  narrow-test/field_width.txt in the Submission scratchpad):
  - The medians hold: 204 of the 212 (location, horizon) medians are
    identical to the submitted run's and the other 8 differ by 1
    admission (rounding); 4,876 quantile rows, 53 locations (Alaska
    included, as before the drop), every block monotone, integers.
  - The mechanism ran as registered: the implied exponent per cell,
    log(x'/m) / log(x/m) over the 3,649 cells more than 0.3 from their
    median on the log scale, is 0.700 (10th to 90th percentile
    0.681-0.729, the integer rounding).
  - The bands (95% band / median, then 50% band / median, medians over
    locations): h0 3.15x / 0.82x -> 1.96x / 0.55x; h1 6.60x / 1.28x ->
    3.56x / 0.86x; h2 13.0x / 1.84x -> 5.90x / 1.24x; h3 25.5x / 2.62x ->
    9.56x / 1.67x (the 9.5x predicted from the quantiles on 2026-10-16).
    US h3: 714-112,688 about 8,908 -> 1,522-52,630. Against the field's
    2026-10-17 files (57 models with 50+ locations): at h0 the 95% band
    now sits at the field median (1.96x against 1.93x); at h3 it is still
    the widest but one (9.56x; the baseline 8.99x, the Groundhog 8.95x,
    docxology-panelqr 9.54x; field median 3.6x), down from 25.5x, which
    was three times the next widest. The screen says not to chase the
    field with a lower k: k = 0.5 scores 0.692 / 0.758 pooled against
    0.671 / 0.727 at k = 0.7, worse in five of six blocks on the natural
    scale and in every block on the log scale. The rest of the h3 width
    is the filter's early-season tail, the Model lane's item (engine arm).
  - The Groundhog file of this run differs from the submitted one in
    3,723 of 4,876 cells (68 of 212 medians identical): the own-share
    form (#43, on main since 2026-10-15), not the narrowing, which does
    not touch the Groundhog; its h3 95% band 8.95x -> 8.37x.
  - Not checked from the files: the run record's narrowing block
    (oracle.json: k, applied, the unnarrowed quantiles beside the
    narrowed); the implied exponent above is the stronger check of what
    ran. The record can be read on the run page when the week ships.
  Next: dev to main by pull request on Ely's word (this lane opens it and
  gives the merge command), then the 2026-10-21 run on main.
- 2026-10-17 (early UTC): THE NARROWING IS A KNOB, ON BRANCH oracle-narrowing
  FOR ELY'S MERGE INTO dev (two commits over dev, authored as Ely; Ely
  asked for the lever on 2026-10-16). `oracle.narrow` (Model settings,
  the Oracle step group, beside the blend weight; default 1.0 =
  flubnf.oracle.K_PRODUCTION, range 0.1-1.0): after the Oracle step the
  submitted seed's samples of each horizon are scaled about their finite
  median, x' = m (x / m)^k (flubnf.oracle.narrow), so the median holds, a
  value ten times it becomes 10^k times it, zeros and NaN stay, the map is
  monotone, and the hub rows, the report and the categorical map all see
  it (the pipeline takes its quantiles from the samples). The record
  (oracle.json) carries narrowing {k, applied, rule} and, when applied,
  quantiles.primary.narrowed and .unnarrowed (the quantiles before, for a
  later screen). Not narrowed: the origin block, the logged secondary and
  admissions-only members, the null; every cell is narrowed, the identity
  cells included, as the screen scored. A run at k != 1 is a modified run
  with the override and its reason, like the seed rule and the weight; no
  card change while the default is 1.0. Tests: the library (identity at
  1, median held, 10x -> 10^k, zeros, NaN, blocks without a positive
  median, the bounds), the step (apply_week with the knob, the other
  blocks untouched, identity cells, the hub rows end to end, the replay
  path), the registry; docs/ORACLE-SIHRS.md 6b. An adversarial review
  (three lenses, eight findings, all verified) was applied in the second
  commit; full suite 3,380 passed, 162 skipped on the first commit, rerun
  after the second. Merge: Ely merged the branch into dev on 2026-10-16
  (bf044bd; tested in the app, the entry above); dev to main by pull
  request before the 2026-10-21 run, which then sets three values: seed
  season_total_early, weight 0.25, narrowing 0.7, one override reason
  for all three.
- 2026-10-16 (late UTC): THE WIDTH, MEASURED FROM THE STORED RUNS; THE DONOR
  EXPLANATION BELOW IS WITHDRAWN. Ely asked this lane to test the width fix
  on the retrospectives (the Mac Studio is busy; the stored roots are in
  this lane's cloud session, so the tests ran here). Two measurements, no
  engine time (tools/width_source.py, tools/shrink_screen.py and
  replays/shrink_screen_result.txt in the Submission scratchpad):
  - WHERE THE WIDTH COMES FROM. Not the donors: the pooled donor growth
    ratios are tight (the four-week ratio's 2.5th to 97.5th percentile
    0.5-0.7x to 1.1-1.4x in every stored week sampled). It is the filter's
    own forecasting sample, which the Oracle step then multiplies by about
    1.5-2x. And the filter's width this season is the seed rule's doing:
    on the 2026-10-03 vintage the filter alone spans 7.0x its median at
    horizon 3 under the old pin and 15.2x under the stage rule (19.9x on
    09-26); the Oracle member 10.8x against 27.2x. The stored replays say
    the same: early weeks, filter alone 8-14x under the old pin against
    21-46x under the expected-total pin (Oracle 13-25x against 36-134x);
    at the peaks both arms sit at 4-5x (Oracle 6-9x), the field's range.
    Mechanism: with the brake gone early in the season, the particles at
    the top of the Reff and forcing priors run unbraked for four weeks and
    the upper tail explodes; the old pin's false 18% depletion was also
    holding that tail down. So the width is an early-season, new-seed
    effect, and the structural fix is in the filter (a tighter Reff upper
    bound, a growth cap, or the jitter), which needs engine time (about 10
    hours per arm for the 44 weeks in the cloud).
  - THE POST-HOC NARROWING SCREEN (the laptop agent's 2026-10-09 Groundhog
    transform, q' = m (q/m)^k, applied to the Oracle's stored stage-rule
    w = 0.25 quantiles on all 44 weeks, 9,152 cells; the scorer reproduces
    the record at k = 1, mean cell difference 0.0001): pooled relWIS 0.720 /
    0.736 (natural / log) at k = 1; 0.678 / 0.724 at k = 0.8; 0.671 / 0.727
    at k = 0.7; 0.675 / 0.737 at k = 0.6. Coverage 50 / 80 / 95 at k = 1:
    0.62 / 0.90 / 0.99; at k = 0.7: 0.47 / 0.76 / 0.93, nominal. Every
    block improves on the natural scale at k = 0.7 (early 2023-24 1.120 ->
    0.829, early 2024-25 0.727 -> 0.698, early 2025-26 0.552 -> 0.545, peak
    2023-24 1.143 -> 1.031, peak 2024-25 0.550 -> 0.460, peak 2025-26 0.935
    -> 0.907) and every horizon (h0 0.809 -> 0.768, h3 0.696 -> 0.632); on
    the log scale the 2025-26 blocks lose a hundredth. Leave-one-season-out
    picks k = 0.7, 0.7 and 0.6; held-out gains 1.138 -> 0.990, 0.648 ->
    0.592, 0.712 -> 0.710 (2025-26: nil on the natural scale, a loss of
    0.03 on the log scale at k = 0.6 with 95% coverage 0.82: the sharp 2025
    peak punishes over-narrowing). Cluster bootstrap by week (2,000): the
    k = 0.7 gain is 0.049, 95% CI 0.025 to 0.079, better in every
    replicate. On this week's file k = 0.7 takes the horizon-3 95% band
    from 25.5x to 9.5x the median (the baseline's 9x; the field's median
    3.6x; k = 0.6 would give 6.8x), the 50% band from 2.6x to 1.7x, and
    the US band from 714-112,688 to 1,522-52,632 around 8,908.
  - Reading for Ely: two levers, one ready. (1) k = 0.7 on the Oracle's
    quantiles is scored, leave-one-season-out, bootstrap-backed, about 7%
    on the natural scale and a wash on the log scale, with coverage at
    nominal; it is a registered-member change (a card sentence and a knob,
    oracle.shrink or similar, with the override until the default flips),
    and the laptop agent's Groundhog screen found a smaller gain (k = 0.8,
    0.670 -> 0.659) that Ely left alone, so the Groundhog stays as is. (2)
    The structural fix, the early-season filter tail under the new seed, is
    engine work: one arm overnight in the cloud (a Reff upper bound of 2.0
    against the prior's 2.5, or a per-week growth cap), scored on the same
    44 weeks against this record; it would narrow the Oracle from the
    inside and could change the medians too. The donor-width
    pre-registration draft under For other lanes is superseded by this
    entry; the donor pool is not the lever.
- 2026-10-16 (evening UTC): FIRST INTERNAL SCORE OF THE SEASON, WEEK 1 AT
  HORIZON 0, AND WEEK 2 AGAINST THE FIELD. CDC's weekly mail (2026-10-15,
  "FluSight Forecasts for 10/17/2026") says WIS reports follow once enough
  truth is in and asks teams to review for plausibility and calibration;
  Ely asked for an internal read. What can be scored today: the 2026-10-10
  round's horizon 0 (the week ending 10-10, truth as on the hub 10-14,
  still revisable), 53 locations, every team's file from the hub's
  model-output (52 of 54 models; MOBS-EpyStrain_Flu and UMass-trends_ensemble
  submit parquet, unreadable in the cloud), WIS and log(x+1) WIS relative
  to FluSight-baseline on common cells, with flubnf/wis.py. Two
  independent recomputations (an adversarial workflow, scripts in the
  Submission scratchpad verify_wis1/ and verify_wis2/) match to four
  decimals.
  - Week 1, horizon 0 (the old settings, the 11 decliners): Oracle SIHRS
    relWIS 0.902 natural / 0.924 log, rank 36 / 38 of 52; Groundhog 1.106 /
    0.832, rank 44 / 29; FluSight-ensemble 0.665 / 0.735 (rank 12 / 8);
    best DMAPRIME-HYB 0.597 / 0.674; NAU-vulPES 0.928 / 0.832, NAU-FourCAT
    0.942 / 0.915, NAU-epymorph 1.528 / 1.150. Decomposition: our medians
    are mid-field (Oracle MAE rank 21 of 47 full-coverage models; the
    Groundhog's log-scale median error ranks 6th); the penalty is interval
    width (mean central-interval width 1.6x the ensemble's for the Oracle,
    2.4x for the Groundhog, dominated by the US row; per-location median
    1.5x and 1.6x; 50% coverage 0.79 and 0.74 where 0.50 is ideal, field
    median 0.66; 95% coverage 1.00 and 0.98) and under-prediction (Oracle
    3.07 against 0.43 over-prediction; Groundhog 2.55 against 0.67):
    Illinois 193 against our 56 (ensemble 83, nobody caught it), Puerto
    Rico 181 against 75, Pennsylvania 231 against 162, plus the small-state
    noise (Vermont, Idaho, New Hampshire, Montana). We beat the ensemble's
    log WIS in 8 of 53 locations (Oracle) and 13 (Groundhog). The baseline
    file has no Iowa row in either round (its ratios are over 52 cells).
  - Against the replays: the early-week replay put the old settings at
    about 0.71 / 0.81 (Oracle, horizon 0) and 0.64 / 0.59 (Groundhog,
    pooled); week 1 came in worse on both, one week, one horizon, a week
    with two unusual jumps. Horizons 1-3 of week 1 score over the next
    three weeks and will be worse for the Oracle (the decliners' medians
    fell while the data rose); week 1 is likely the season's worst week
    and was run with the defect since fixed.
  - Week 2 (the new settings) against the field of 69, medians, no truth
    yet: Oracle at the field's 50th-62nd percentile by horizon, 1.00-1.06x
    the ensemble; US 4,772 / 5,834 / 7,180 / 8,908 against the ensemble's
    4,831 / 5,679 / 6,785 / 7,863 (46th of 57 national horizon-3 medians;
    the ensemble 29th); below the field's 10th percentile only in the small
    flat states (DC, Idaho, Wyoming; Maine at h0, North Dakota at h3).
    Groundhog: 17th-19th percentile at horizons 0-1 (0.86 and 0.81 of the
    ensemble: its calendar donors grow 1.08x in the first week where the
    field says 1.26x; past Octobers started gentler than this one) and
    back to the field by horizon 3 (1.00); the pooled calendar shape's
    limit, the per-state pooling item.
  - Predicted performance (this lane's estimate, not a score): week 1
    final, lower-middle of the field, roughly 35th-45th of 52 on both
    scales; from week 2, medians track the ensemble, so the replays' 0.67
    early-week relWIS for the new settings is the fair expectation if this
    season behaves like the three replayed ones: the Oracle around the
    ensemble on the log scale and somewhat behind it on the natural scale,
    upper-middle (top 15-25 of about 52); the Groundhog similar on the log
    scale, worse on the natural one, where its wide intervals cost most in
    the large states. Season-long top-quarter needs the intervals
    tightened.
  - The one calibration issue CDC's mail asks about, for the Model lane:
    both members are over-dispersed; the replays showed the same (stage
    rule at w = 0.25, 50% coverage 0.62 over four horizons, 95% 0.99). A
    scored tightening of the spread, at least at horizons 0-1, is the
    cheapest WIS gain available and can be scored from the stored replay
    runs without engine time (For other lanes).
  - Is the first week this bad in the retrospectives? Yes, once the stored
    replay (replays/score_w025_cells.csv) is read at horizon 0 by week
    rather than pooled. The shipped Oracle at horizon 0 in the FIRST
    scored week of each replayed season: 2023-10-07 relWIS 0.889 natural /
    0.726 log, 50% coverage 0.77; 2024-11-16 0.782 / 0.891, 0.73;
    2025-11-15 0.636 / 0.783, 0.40. This week's 0.902 / 0.924 with 0.79 is
    at the bad end of that range, not outside it, and the first week is the
    worst horizon-0 week of each replayed season (2023: 0.889, 0.752, 0.700
    over weeks 1-3; 2025: 0.636, 0.637, 0.599). The over-dispersion is also
    in the replays at the first weeks (50% coverage 0.73-0.79 in 2023 and
    2024) and in the stage rule throughout (cov50 0.59 at every horizon,
    cov95 0.98-0.99). The pooled early-week numbers in the record (0.74 /
    0.84 shipped, 0.67 / 0.67 stage) averaged this away. Caution for week
    2's expectation: at a season's first week the stage rule was not
    reliably better than the shipped rule on the natural scale (2023-10-07
    0.986 against 0.889; 2024-11-16 1.143 against 0.782, the expected-total
    overshoot in a late season), only on the log scale from 2024 on; its
    second weeks scored 0.791 / 0.740, 0.816 / 0.901 and 0.577 / 0.717 at
    horizon 0, which is the fair range for this week's file. Calendar and
    level differ too: the replays' first scored weeks were October 7 (US
    1,105) and mid-November (US 2,500-2,600); this season's first week is
    October 10 at US 3,835 and 1.23x a week.
  - Are we the only team with bands this wide? Nearly (tools/field_width.py
    in the Submission scratchpad, on the 2026-10-17 files of the 57 models
    with 50+ locations; width = (upper - lower) / median, median over
    locations). 95% band at horizon 3: field median 3.6x the median,
    FluSight-ensemble 3.6x, FluSight-baseline 9.0x, Groundhog 9.0x (53rd of
    56), Oracle SIHRS 25.5x (56th of 56, the widest in the field, seven
    times the median model). 50% band at horizon 3: field median 1.0x,
    baseline 2.5x, Groundhog 1.5x, Oracle 2.6x (wider than the baseline's).
    At horizon 0: 95% band field median 1.9x, Oracle 3.3x, Groundhog 4.3x
    (baseline 5.2x); 50% band field 0.5x, Oracle 0.8x, Groundhog 0.8x. So
    the width is not a shared trait of mechanistic or wide-by-design
    teams: every other team, the ensemble members included, runs 2-6x at
    horizon 3, and the Oracle's upper tail (Illinois 6 to 20,266 around a
    median of 409) is what the WIDE flag in sense_check.py was built to
    show. This moves the calibration item from "a little better score" to
    "an outlier to fix, scored on the replays first".
  - Files: the scorer tools/field_score.py and its result
    hubfield/field_score_result.txt in the Submission scratchpad (the hub
    data copied under hubfield/); not committed (the lane's docs-only
    rule; say the word and the scorer goes under tools/ as a weekly
    check). Rerun each Thursday after CDC's mail: one more horizon of
    truth lands every week.
- 2026-10-15 (15:31 UTC): PULL REQUEST #43 (dev TO main) MERGED BY ELY,
  opened from dev by the Groundhog lane: the Groundhog's own-share form
  (flubnf.analogue.LocalPooling, SHIPPED_OWN_SHARE 0.5, the knob
  groundhog.own_share, card 1.2) and the App lane's settings-panel and
  marks cleanup; merge commit e97b227. So main carries the own-share form
  for the 2026-10-21 round, and a Groundhog run on main now differs from
  the 2026-10-17 file by design. Recorded here on 2026-10-17, when this
  lane found the merge on main.
- 2026-10-15 (02:52 UTC): PULL REQUEST #42 (dev TO main) OPENED BY THIS LANE
  AT ELY'S REQUEST (https://github.com/elyfmiller/flubnf/pull/42): docs
  only, docs/TEAM.md (the merge-command rule) and these notes (#41
  recorded, the rule under Decided). Head 400f580 on main 22cfe3b. The
  integration's footer was edited out of the body at once. MERGED BY ELY
  AT 02:52 UTC (merge commit 37a8250, authored as Ely, committer GitHub)
  with the tests still queued on the head; docs only, so nothing a run
  reads changed. The merge-command rule is on main from here on.

- 2026-10-15 (02:25 UTC): PULL REQUEST #41 (dev TO main) OPENED BY THIS LANE
  AT ELY'S REQUEST (https://github.com/elyfmiller/flubnf/pull/41): the
  Output tab fix (seven app files) and the Submission and Engine notes
  since #40; 9 files, +524/-17; head e48bf98 on main 710f718. The tests
  jobs were running on the head at opening (CI runs on the push to dev);
  MERGED BY ELY AT 02:46 UTC from the website (merge commit 22cfe3b,
  authored as Ely, committer GitHub, as #29 to #33); main carries the
  Output fix, the Submission notes and the Engine lane's notes through
  ad09f40 (their migration plan and Ely's seven decisions on the
  public-PyBNF plan, pushed while the pull request was open). Every head
  the tests ran on while it was open was green (all six jobs on a1f65f1,
  e48bf98, 81b920d and 8d2b627); checked at 03:08 UTC: all six jobs
  green on the merge commit 22cfe3b and on #42's 37a8250, so main is
  green with both. The integration's footer appeared on the body
  again and was edited out at once (the 2026-10-12 lesson); the body is
  Ely's. FluBNF on Ely's laptop picks main up on its next open.
- 2026-10-14 (22:40 UTC): THE OUTPUT TAB SHOWS A MODIFIED RUN, ON BRANCH
  app/output-modified-runs FOR ELY'S MERGE INTO dev (aa8bae4, de5d75c; from
  dev b2b379c; authored as Ely; Ely asked this lane to fix it after the
  round). What changes: shared._latest_results gains include_modified
  (default off); the Output page's weekly report card passes it, so the
  newest run shows there even when its settings were modified and the
  override box was unticked, with a "modified settings" badge whose tip
  names the settings and says its files carry the -modified name under
  their date below; the card's buttons link that run's own report
  (/runs/<id>/report). Unchanged on purpose: Home, the Forecast fans,
  Models and /output/report (Home's report button and map link) keep the
  shipped rule, so a modified run never passes for the registered model
  there; research runs stay hidden everywhere. Tests: one new in
  app/tests/test_output_by_date.py (card, badge, buttons, the picker, the
  override), assertions in test_knobs_wiring.py and test_audit_fixes.py.
  An adversarial review of the first commit (three lenses, seven findings
  verified) found and the second commit fixed: the earlier-weeks picker
  dropped the archived shipped report for the modified run's week (a
  modified run is never archived); /output/report had followed the card,
  which would have sent Home's button and map link to a run Home does not
  show; the badge appeared before the run had a report; the tip named the
  file naming twice. Full suite on the branch: 3,271 passed, 162 skipped,
  three runs; two of them ended with one session-level error from
  app/tests/conftest.py's app/state guard (below), none from a test.
  MERGED INTO dev AT ELY'S REQUEST on 2026-10-15 02:20 UTC (merge commit
  a1f65f1, authored as Ely; the lane's one code merge, on Ely's word, as
  the seed branch was); dev to main by pull request as usual; FluBNF picks
  it up on the next open after that.
  - For the App lane, two test-isolation leaks seen in the cloud, both
    outside this diff: (a) app/state/component_versions.json in the
    working tree was written (21:41 UTC) and rewritten (21:54) during full
    runs, which trips the session guard at the last test's teardown;
    conftest redirects versions._VERSIONS_SNAPSHOT to the test state, and
    a per-test watcher saw no test touch the file, so the write comes from
    the startup warm thread (app/ui/server._start_background_warm,
    versions._warm_versions) of an interpreter without the redirect, most
    likely a subprocess, landing after the last test; intermittent (one
    run in three was clean; CI on main is green). (b) uv.lock (220 KB)
    appeared at the repository root at 21:50 UTC during a run and was
    removed by hand, not committed; nothing in the tests names uv, so the
    writer is a launcher or install step run under test. Neither is in
    this branch.
- 2026-10-14 (21:20 UTC): ROUND 2026-10-17 (EW41) SUBMITTED AND MERGED:
  cdcepi/FluSight-forecast-hub#3805, OPENED BY ELY FROM `FluBNF_submission`
  (63bb9da2 "NAU_PyBNF forecast 2026-10-17 (EW41)", on cdcepi main
  397226db, authored and committed as Ely, no trailers), MERGED BY CDC
  (Annabella Hines) AT 21:20 UTC the same day, 50898478, after Ely's sync
  merge of cdcepi main into the branch (8d599f99); checked 2026-10-15
  14:01 UTC: both files on the hub's main are byte-identical to the
  committed ones. Next round (2026-10-24, due 2026-10-21) reuses
  `FluBNF_submission`: fast-forward it to cdcepi main first. Oracle SIHRS 52 of
  53 locations (Alaska dropped, the finding below), Groundhog all 53; both
  files as committed pass validate_submission.R, 31 checks with `--window`.
  The run: Ely's laptop on main 710f718 (the morning's #36 to #40 on top of
  #33), data through 2026-10-10, 10,000 particles x 3 replicates, 5 min
  15 s; model settings `oracle.w=0.25, pf.seed_denominator=
  season_total_early` (knobs digest 3d7ef6b7), exported under the hub names
  by override with the reason "2026-10-12 decision: expected-total seed
  early in the season and Oracle weight 0.25, both replay-scored;
  docs/team/submission.md" (the run record and the weekly report say so).
  Files, scripts and the review table: the Submission scratchpad,
  round-2026-10-17/.
  - The data (CDC's hub commit e4e60ab1 at 10:52 ET; the ED-visits and
    hubverse files followed at 15:18-15:21 ET, neither read by FluBNF; the
    watch script polled the hub every 10 minutes until 20:24 UTC and saw no
    further admissions commit): all 53 reported 2026-10-10, no NaN or zero
    newest week; US 3,420 -> 3,835 (1.12x; last week's 3,246 revised to
    3,420); 22 of 52 states down week over week, most on small counts;
    Illinois 67 -> 193 (2.9x; its record holds a September one-week spike
    13 -> 109 -> 39), Puerto Rico 81 -> 181, Idaho 15 -> 6; the 10-03 week
    revised up 20% or more in Mississippi (20 -> 29), Kentucky (45 -> 59)
    and Iowa (15 -> 21).
  - Three runs. The first ran with the knobs unset (the Model settings panel
    starts at the shipped defaults every week; the update to main turns
    nothing on): 14 of 52 states' horizon-3 medians below the last week, the
    sense check flagging Alaska, Montana, Maine, Oregon and Nebraska
    ("untick, or w = 0.25 first") and Washington ("consider unticking"),
    median h3/last 1.29. The second, with both knobs but the override box
    unticked, exported `<hub id>-modified` files and stayed off the Output
    tab (by design; Ely found it in the run ledger): 1 state below the last
    week (Alaska, 0.85), 2 above 3x (Delaware 27, New Hampshire 20, both
    under 10 admissions), median h3/last 2.20 (Groundhog 2.19); all six
    flags clear; every Groundhog horizon-3 median inside the Oracle's 95%
    band and the reverse; the Oracle/Groundhog horizon-3 ratio 1.0 in the
    median, Alaska (0.39) the only one outside the Oracle's 50% band. The
    third, with the box ticked and the reason typed, produced byte-identical
    files under the hub names; those are the committed ones. US Oracle
    4,772 / 5,834 / 7,180 / 8,908 (1.23x a week, the data's own last three
    weeks), Groundhog 4,139 / 4,707 / 6,548 / 8,390; this season runs at
    three times last year's level at the same date.
  - FINDING, FOR THE MODEL LANE: ALASKA AND HAWAII CROSSED THE QUARTER THIS
    WEEK. From resolve_state on the 10-10 data with season_total_early:
    Alaska's season-to-date count (142) is 25.8% of its expected total and
    Hawaii's (221) 26.5%, so both are in the to_date stage, factor 1, the
    implied infected-so-far 18% (the old pin); the other 50 are in the
    expected stage at 0.2-3.0% infected (median 0.7%). Alaska (data 21 23
    24 19 23 13): Oracle 11 / 11 / 12 / 11 against Groundhog 14 / 16 / 22 /
    28, flat on the drained seed after a real drop in the data; DROPPED from
    the Oracle file on Ely's judgment, with that mechanism as the reason.
    Hawaii (3 10 17 29 67 72): Oracle 76 / 87 / 98 / 112 (1.12x a week)
    against Groundhog 78 / 88 / 123 / 158, KEPT: it rises and the two agree
    at horizons 0-1. The switch is abrupt (the caveat of 2026-10-09): at the
    threshold the assumed infected fraction jumps from 4.5% (0.18 x 0.25) to
    18% in one week. Next to cross at the current 1.2x a week: Puerto Rico
    (16.9%), Washington (13.6%), Utah (12.4%), California (11.6%), Florida
    (10.5%), in two to four weeks; the US total sits near 5%. A smooth
    switch, or a different threshold with the peak brake re-scored, is
    needed before November or the old decliners return state by state.
  - The states Ely asked about, all kept. District of Columbia (3 2 2 3 3 3;
    Oracle 3 / 4 / 3 / 3, Groundhog 3 / 4 / 5 / 7): 0.5% infected, no
    drain; the wobble is integer rounding of a median near 3.5 (the
    45th-55th percentiles 3-3, 4-5, 3-4, 2-4); the filter's own growth on
    six flat weeks is about zero and the 75% donor share lifts it to flat,
    not to the Groundhog's climb. South Dakota (Oracle 5 / 6 / 7 / 8): the
    straight line is the Oracle step's one blended growth rate per path,
    1.19x a week from 5. Utah, Virginia, West Virginia and Washington: the
    two models agree. Vermont (0 1 1 3 1 6; Oracle 8 / 10 / 13 / 16): the
    Oracle's horizon 0 anchors on the fitted state, not the last report.
    Illinois (Oracle 233 / 283 / 343 / 409, 95% band 6-20,266 at horizon 3;
    Groundhog 208 / 237 / 330 / 422): the weekly report's categorical map
    colored it "decrease" because that is the single largest category (34%)
    while up is 50% split over two categories; the submission carries
    quantiles only.
  - The validator in the cloud, for next week: hubValidations needs TZDIR
    pointed at the conda R's zoneinfo (CCTZ does not know US/Eastern
    otherwise and the submission_time check errors) and the fork's sparse
    checkout needed auxiliary-data/raw-population-archive (which brings
    locations.csv for counts_lt_popn) and src/validations added; both done
    in this session's clone. sense_check.py ran against a hub directory
    assembled from the fetched target-data and locations.csv.
  - Next: Ely opens the card 1.4 pull request from NAU_PyBNF-OracleSIHRS-1.4
    (staged, byte-identical to main); a note to Spencer (the NAU ensemble)
    after Ely's go; this lane confirms #3805's merge on the next cdcepi main
    fetch and records it; the Output tab, the categorical map and the
    weekly knob entry are App items under For other lanes.
- 2026-10-12 (21:20 UTC): PULL REQUEST #33 (dev TO main) MERGED AT 21:14 UTC
  BY ELY, BEFORE THE TESTS FINISHED; main IS AT c212e69. Ely confirmed the
  merge was theirs (the merge came one and a half minutes after the pull
  request opened, while all ten tests jobs were still running); the merge commit
  is authored as Ely like #29 to #32. main now carries the seed rule and
  its knob, cards 1.3 and 1.4, the design pass and the notes; Ely's laptop
  picks them up on its next open. CI on the merge commit was still running
  at this entry; checked at 21:41 UTC: main is green, all five tests jobs
  on the merge commit c212e69 and all ten on b657070 passed. Finding for the
  rule above: the GitHub integration this lane opens pull requests through
  appends an attribution footer with a session link to the pull request
  body on creation (it was not in the text the lane sent); the lane edited
  it out at 21:16 UTC and the body is clean. So when Ely wants this lane to
  open a FluBNF pull request, the lane edits the body right after opening
  it; Ely's own click from the compare link never has the problem.
- 2026-10-12 (21:15 UTC): FLUBNF PULL REQUEST dev TO main OPENED AT ELY'S
  REQUEST; IT MERGES WHEN THE TESTS PASS. Ely asked this lane to open the
  pull request and have it merge once CI is green. GitHub's own auto-merge
  is off for the repository (allow_auto_merge false) and main has no
  ruleset requiring the tests jobs (branch protection is not readable from
  this session), so GitHub could not be made to wait on CI itself; the
  lane watches the pull request and merges it (a merge commit, as #29 to
  #32) once every tests job on its head is green. The session's GitHub
  token is Ely's own account, so the pull request and the merge commit are
  authored as Ely, like #32; merging the pull request on Ely's instruction
  is the pull-request method, not a push of main. The pull request carries
  everything on dev since main's #32: the seed rule and its knob, cards 1.3
  and 1.4, the rest of the App lane's 2026-10-05 design pass (display and
  wording, per app.md), the student install guide, CITATION, and the four
  lanes' notes. For GitHub to do this itself next time: Settings, General,
  Pull Requests, Allow auto-merge, and a ruleset on main that requires the
  tests jobs; then the lane enables auto-merge on the pull request instead
  of merging it.
- 2026-10-12 (15:20 UTC): ELY'S DECISION FOR 2026-10-14: THE STAGE RULE AND
  THE ORACLE WEIGHT 0.25. Shipping plan, executed as far as this lane can:
  (1) branch seed-denominator merged into dev (its two commits now 20336c6 and 9d69bef after a rebase, no conflicts; the
  full suite on the merged tree is in replays/fullsuite_merged_dev.txt); (2)
  card 1.4 on dev (1d14d36): the seed sentence (an assumed 18% attack rate
  against the expected season total while the season-to-date count is below
  a quarter of it, the season-to-date count after; from the 2026-10-17
  round) and the weight ("at weight one half" stays, the knob binding test
  requires the shipped default's phrase; "From the 2026-10-17 round the
  submitted weight is one quarter on the filter's growth (one half before);
  each run records the weight it used"); the short methods field at 194 of
  200 characters; the card tests pass; staged byte-identical on the fork
  branch NAU_PyBNF-OracleSIHRS-1.4 (replaces 1.3, which was never opened);
  (3) code defaults unchanged: to_date and w = 0.5 stay the shipped values
  (tests/test_oracle.py pins W_PRODUCTION = 0.5 and the card binding ties
  "at weight one half" to it; flipping them is the Model lane's
  registered-member change, not this lane's), so Wednesday runs with the two
  research knobs set and the override reason typed, which the run record and
  the card both state. The Model/App review of the branch requested on
  2026-10-07 did not arrive; Ely's decision stands in for it. Main: dev is
  ready to merge; Ely opens the pull request from dev to main from the
  compare link (this lane never pushes main, Ely's rule of 2026-10-12 in
  Decided); Ely's laptop runs main after the merge.
  - Wednesday 2026-10-14, the run on Ely's laptop: FluBNF on main (after the
    merge), hub clone updated in the Data tab; in the Forecast tab's Model
    settings panel set "Seed denominator" (pf.seed_denominator) to
    season_total_early under Oracle SIHRS: particle filter, and "Oracle
    blend weight" (oracle.w) to 0.25 under Oracle SIHRS: Oracle step; type
    the override reason (suggested: "2026-10-12 decision: expected-total pin
    early in the season and Oracle weight 0.25, both replay-scored;
    docs/team/submission.md"); run both models; export; run sense_check.py
    on the two files (optionally --alt with a w = 0.5 export); untick by
    judgment; hand the two CSVs to this lane for the validator, the
    fast-forward of FluBNF_submission, the commit "NAU_PyBNF forecast
    2026-10-17 (EW41)" and the compare link; the card PR from
    NAU_PyBNF-OracleSIHRS-1.4 the same day. A note to Spencer after Ely's
    go.
- 2026-10-12 (15:15 UTC): fit_i0 RESULT; NO MORE EXPERIMENTS THIS WEEK
  (ELY); THE SENSE CHECK GAINS AN --alt COMPARISON. fit_i0 (i0 loguniform
  1e-7..1e-3; the engine refuses it with a non-shipped seed rule, "both set
  the seed", and with i0 fitted the seed rule has nothing to set, so the run
  used the shipped rule; root replays/2026-27-fiti0,
  compare_fiti0_result.txt, fiti0_field.txt): decliners 6 of 52 (stage rule
  5), above the field's 90th percentile 11 (stage 13), above the field
  maximum 2 (New Hampshire 91, Hawaii 413), above 3x 14 (stage 17), median
  1.12x the ensemble (stage 1.16x); Florida 778, 1,024, 1,343, 1,743 (stage
  1,875); the filter alone damps by 17% at horizon 4 (median over the 52),
  the ridge mixture at work. At w = 0.25 on top: decliners 3, above the 90th
  percentile 5, above the maximum none, above 3x 3, Florida 1,452. So
  fitting i0 sits between the stage rule and the stage rule with w = 0.25;
  the weight matters more than the seed. The fitted i0 and mult spreads were
  not inspected (the cells' parameter outputs are deleted when a week
  completes). Ely: no further experiment this week; in this first season the
  team relies on judgment about dropping a state from a week's submission
  (an early-season problem), with the script as the tool. Revisions, for the
  record (replays/revisions_by_month.txt, 92 vintages): first reports in
  September-October are not revised more than mid-season ones in the median
  (1.00x; 8-15% of cells move over 20%); January-February first reports are
  revised up 5-6% in the median (70-75% of cells up); counts under 10 have
  the widest relative tails (30% move over 20%); one-week-old data are
  nearly settled. Only the 2023 and 2025 early seasons are in the archive.
  - sense_check.py (sent to Ely again; copy in the scratchpad): now falls
    back to ~/Downloads when the hub clone holds no export, takes --alt
    <file> (a second export of the same reference date, e.g. the run at
    oracle.w = 0.25) and prints its horizon-3 median and its own flag beside
    the main file's, and recommends "untick, or w=0.25 first" for DECLINE or
    DROP on counts under 100. On the 2026-10-10 submission it flags Montana,
    Wisconsin, Illinois, Michigan, Alaska, Maine and Oregon (7 of the 11
    decliners; Puerto Rico's 0.90x drop is below the DROP line and DC, South
    Dakota and Wyoming are SMALL). With the stage rule at w = 0.25 as --alt
    (built from the stored run's secondary quantiles), all 7 come back
    clean. With w = 0.25 alone on the old pin (the shipped root's
    secondary), the weight fixes about half of the 11; the seed rule is what
    fixes the rest (table in chat).
  - The attack-rate source, for Ely's reading list: ATTACK_RATE_SOURCE in
    flubnf/sihrs_priors.py is doi 10.1038/s41467-021-26948-8 (Vinh et al.
    2021, Nature Communications; serology from Vietnam, H3 25.6%, H1 16.0%;
    the code's note: cumulative infections per season, a proxy, the widest
    uncertainty in the chain). The paper could not be opened from the cloud
    container (nature.com and doi.org are outside the network policy).
- 2026-10-12 (14:40 UTC): WHY THE OLD PIN HIT THE SMALL AND FLAT STATES,
  STATE BY STATE; THE fit_i0 TEST RUNNING. For Ely's Wednesday explanation
  (replays/drain_table.txt, from the stored 2026-10-03 runs of the 19
  direction-check jurisdictions): the attack rate was 0.18 in every state,
  so the implied infected fraction was 18% everywhere, not higher in small
  states. What differed: infections per admission (1 / rhomult, with rhomult
  = season-to-date per capita / 0.18) ran 1,000-9,700 (small per-capita
  counts give the largest: DC 9,700, Minnesota 9,700, North Carolina 8,200,
  Maine 7,900; Florida 1,900), and the weekly S loss the old pin implied,
  0.18 x (last week / season-to-date), was 3-8% of N in every state (median
  4%). Whether a state declined depended on its data growth: the filter's
  first-week growth under the old rule tracks the data's growth (correlation
  0.76 across the 19): Montana (data 0.94x a week) 0.59x, Wisconsin (1.06x)
  0.71x, Alaska (1.00x) 0.73x, Michigan (1.18x) 0.74x, Illinois (1.23x)
  0.75x, Oregon (1.36x) 0.85x; Florida (1.41x) 1.16x, North Carolina (1.73x)
  1.23x, Hawaii (1.86x) 1.28x. The Oracle step anchors on that first week,
  so the flat states were carried down and the surging states up. Under the
  new pin: 130-320 infections per admission, 0.1-1.4% of N lost per week,
  first-week growth 0.7-1.0x in the flat states (their own data) and
  1.2-2.0x in the surging ones. Added to the explainer doc as a
  state-by-state section with the table and a one-breath statement of the
  approach now.
  - Ely's fit_i0 test (2026-10-12): this week's two vintages, all 52 x 3
    seeds, i0 FITTED (loguniform 1e-7..1e-3; the engine extra fit_i0, not a
    console knob, injected by replays/fit_i0_week.py around the retro CLI)
    on top of season_total_early; root replays/2026-27-fiti0, log
    replays/fiti0_run.log, started 14:30 UTC, about 50 minutes. Note for the
    reading: with i0 fitted the seed rule no longer touches the dynamics
    (its i0 is only the default value); admissions pin only i0 x mult, so
    the cloud spreads along that ridge and the forecast mixes braked and
    unbraked particles until depletion bites; the prior's extent sets the
    mix. Reported when stored: the all-52 picture, decliners, the >3x tail,
    the field rank, Florida and the 11, next to the stage rule and w = 0.25.
- 2026-10-11 (15:10 UTC): ELY'S OWN SENSE CHECK, A STANDALONE SCRIPT.
  Instead of a standing check by this lane, Ely asked for a script to run on
  the laptop: sense_check.py (pandas only, no FluBNF import; sent to Ely in
  chat, copy in the session scratchpad; not committed, the lane's docs-only
  rule; say the word and it goes under tools/). Inputs: the week's
  <date>-NAU_PyBNF-<model>.csv (searched under --files, default the hub
  clone's model-output/) and the hub clone (--hub, default $FLUBNF_HUB or
  ~/GitHub/FluSight-forecast-hub as the app resolves it). Per jurisdiction
  it prints the last four observed weeks, the data's recent weekly growth,
  the h0-h3 medians, h3/last, the implied weekly growth, the 95% width at
  h3, the medians against the previous round's ensemble at the same target
  weeks, this round's ensemble h3 when the clone has it, the actual against
  h0 once the next week is in, and the seed stage from a run's cells.json
  when given. Flags: DECLINE (h3 below the last week while the last three
  weeks grew at least 1.10 a week), DROP (h3 below 0.75 of the last week on
  flat data, or below half of it), STEEP (implied growth above 1.35 a week
  and 15% above the data's, with h3 above twice the last week), SMALL (last
  week under 10), WIDE (95% width over 30x the median; informational), FAR
  (outside half to double the previous ensemble). Recommendation: submit /
  check / consider unticking. On the 2026-10-10 files it flags Illinois,
  Michigan, Maine and Oregon as DECLINE (consider unticking), Wisconsin,
  Alaska and Montana as DROP (check), the small-count jurisdictions as
  SMALL, and reads the ensemble from the clone (our h3 medians at 0.74 of
  the ensemble's, below half in 10 jurisdictions). The thresholds are
  constants at the top of the file.
- 2026-10-10 (16:15 UTC): THE FILTER'S 1.52x FIRST WEEK FOR FLORIDA IS THE
  FITTED SEASONAL FORCING, VERIFIED. Three read-only code readers (filter,
  Oracle step, seed rule), each checked by a skeptic that re-ran their
  computations (36 claims confirmed, 3 refuted on wording or a mislabelled
  ratio, 1 unresolved). The filter fits five parameters (Reff, eps1, phi1,
  mult, r; s0, gamma, rho, gammaH, omega fixed); the seed changes only i0,
  and through the first weeks' likelihood the fitted mult (0.026 under
  to_date, 0.32 under season_total_early), hence the infections each
  admission removes from S (about 1,900 vs 160). Florida's profile, five
  flat weeks then five at about 1.4x, can only come from a constant-Reff
  SIHRS whose annual cosine forcing is on its rising limb inside the data
  window: the cloud has eps1 median 0.36 (prior U(0, 1)), Reff 1.28, the
  forcing peak about 17 weeks ahead; beta keeps rising 2.3% a week through
  the horizon, each particle's own growth goes 1.54, 1.63, 1.70, 1.65 a week
  (per particle, not a median-of-exponentials artifact; robust across
  seeds), S/N drifts only 0.86 -> 0.78. Under to_date the same rising
  forcing is fitted (eps1 0.48) but S/N falls 0.66 -> 0.43 and the brake
  wins (the turn-down 649, 666, 582, 450). With eps1 held at zero the
  new-rule forecast grows 1.22, 1.23, 1.21, 1.20 a week, near the ensemble's
  path. Neither the seed transient (I0/I_T 0.249 under both rules) nor the
  last-week state contributes. A numpy re-implementation of the filter
  (scratchpad lwcheck/lw_check.py, lw_check_noharm.py) reproduced the stored
  medians within 1-3% (stage) and the mechanism under other seeds. So the
  Oracle weight damps the symptom; the cause is the prior on the forcing
  amplitude (and Reff), which the console exposes as the per-parameter
  research knobs pf.prior.<name> (Prior range for eps1 etc., a fit-stage
  knob: a refit, about 25 minutes for all 52 in the cloud). Model lane's
  call; the Submission lane can run a narrowed-eps1 arm of this week on
  request. Minor corrections from the skeptics, for the record: the calendar
  donors sit at epiweeks 37-41 (not 38-42); Florida's N in the hub's
  locations.csv is 23,372,215 (the 22.6 M in an earlier brief was the
  2024-25 file); the code's expected-total window is Aug 1 - Jul 31.
- 2026-10-10 (15:20 UTC): WHY FLORIDA TRIPLES UNDER THE NEW RULE, AND THE
  ORACLE WEIGHT 0.25 SCORED FROM THE STORED RUNS. Ely asked why Florida's
  horizon-3 median goes 559 -> 1,875 (3.35x) under season_total_early. The
  data: Florida grew 1.36, 1.37, 1.56, 1.35, 1.32 a week over the last five
  weeks (146 -> 559), the longest run above 1.25x in its record; the US
  total grew 1.24-1.34 a week over the same weeks. The path 802, 1,073,
  1,422, 1,875 rises 1.43x then about 1.32x a week: the data's own recent
  rate continued. Against the hub (the 2026-10-10 round, 47 other models,
  files read from cdcepi main 7011bc394): the ensemble's Florida horizon-3
  median is 977, ours as submitted 1,037 ranked mid-field, 1,875 would rank
  44th of 45. Across the 52 jurisdictions the new rule's horizon-3 medians
  sit at the 78th percentile of the field on average (submitted: 20th),
  above the field's 90th percentile in 13, above every model in 1 (New
  Hampshire 99 against a field maximum 53); the decliners it fixed are still
  below the field (Illinois 74 against an ensemble 126). Florida's history:
  its three earlier runs of 3+ weeks above 1.25x were each followed by three
  weeks that together rose at most 1.5x. replays/field_rank_2026-10-10.csv,
  scratchpad hub-2026-10-10-full/.
  - Mechanism (an adversarial reader reproduced the stored Oracle output
    bitwise from the samples): the Oracle step takes from the filter only
    the anchored origin (559) and the filter's first-week growth lam_T =
    ln(m1/m0), and REPLACES the filter's own path with the blend (w = 0.5 in
    log G) of that growth and a calendar-matched donor's growth; the
    filter's weeks 2-4 are discarded; the Groundhog's forecast is not an
    input (shared donor banks only). Shipped rule: lam_T 0.149 (16% a week),
    the filter's own path turns down (649, 666, 582, 450), the Oracle lifts
    it to 655-1,037. New rule: lam_T 0.422 (52% a week), the filter alone
    accelerates to 4,049 (7.2x); constant-rate extrapolation of its first
    week is 5.4x; the w = 0.5 blend 3.35x; donors only 2.2x. Had the filter
    said the data's 1.33x, the Oracle would return 1,396 (2.5x): the
    calendar donors grow 1.16-1.21x a week in early October and brake. Every
    +0.1 in the filter's first-week log growth adds about 24% to the
    horizon-3 median. Why the filter's first week says 1.52x when the data
    say 1.32-1.35x is still being traced (its fitted Reff and seasonal
    forcing); the Model lane's question.
  - The five remaining decliners (Montana 15 -> 8.8, Alaska 22 -> 19, DC 2
    -> 1.4, South Dakota 4 -> 4, Wyoming 3 -> 2.5) are not an S drain: their
    implied infected-so-far is 0.4-3.9% of N; their counts are tiny and
    noisy (Montana 18, 6, 29, 15), the filter's first-week growth is
    negative in all five and the donor blend only lifts that to flat. The
    attack rate (0.18, Vinh et al. 2021, Vietnam serology; the code calls it
    the weakest link) is a seed-time conversion, not a model parameter:
    under the new rule it scales a starting pool of a few percent and cannot
    fix either symptom; a state-specific attack rate would be an assumption
    swap against ascertainment (only rho*mult is identified). Explained to
    Ely with Florida's numbers (old pin 0.000528, i0 5.15e-3, 18% implied
    infected; new pin 0.00641, i0 4.24e-4, 1.5%).
  - Oracle weight w = 0.25 (the pre-registered logged secondary; production
    0.5) scored from every stored replay week, no engine time
    (replays/score_w025.py, score_w025_tail.py, score_w025_result.txt,
    score_w025_cells.csv; 44 weeks, 9,152 common cells, 5-seed-mean
    quantiles, pre-floor for both weights). relWIS / log relWIS, w 0.5 ->
    0.25: shipped seed 0.768/0.884 -> 0.736/0.806; season_total 0.823/0.793
    -> 0.755/0.740; stage-aware 0.753/0.787 -> 0.720/0.736. Early pooled
    (stage) 0.679/0.681 -> 0.668/0.668; peak pooled 0.836/0.980 ->
    0.779/0.861; the gain grows with horizon (h3 0.744/0.756 ->
    0.696/0.694). Better on the log scale in 40 of 44 weeks and 50 of 52
    jurisdictions, on the natural scale in 46 of 52; loses on the natural
    scale in the 2024-25 peak block (0.522 -> 0.549, overprediction during
    the decline) and the 2023-24 early block (0.795 -> 0.815). Checker
    (independent loader, bitwise match on all 9,152 cells; its scripts under
    scratchpad skeptic_w025/): the comparison is symmetric and survives the
    output floor (floored, stage: 0.752/0.772 -> 0.720/0.723; so the
    record's 0.864 is not comparable to the pre-floor 0.806), identity-cell
    removal, a week-level bootstrap (every interval excludes zero) and
    leave-one-season-out; caveats: the log-scale win is not universal (stage
    2025-26 early 0.522 -> 0.523), part of the win is width (95% coverage
    0.97 -> 0.99 in the knob and stage arms, 50% 0.56 -> 0.62), 2023-24 ran
    on the FluSurv-NET-only bank, and choosing the secondary after seeing
    these 44 weeks is a choice between two pre-registered values on the data
    they were logged on.
  - This week at w = 0.25 under the new rule (replays/w025_thisweek.txt):
    decliners 3 of 52 (DC, Montana, Wyoming, flat); above the field's 90th
    percentile 7 (was 13), above the field maximum none (was 1); median
    jurisdiction 1.10x the ensemble (was 1.15x); Florida 777, 980, 1,217,
    1,496 (2.7x); Hawaii 237 (was 367), New York 375 (was 463); Illinois 93,
    Michigan 60, Wisconsin 49, Oregon 75, Maine 21, Puerto Rico 126, Alaska
    26. The lever is the research knob oracle.w in the Forecast tab's Model
    settings panel (group Oracle SIHRS: Oracle step; no refit; a hub-named
    export with it needs the typed override reason; the card says "at weight
    one half"). Lower w = more donor; w = 1 is the constant-rate
    extrapolation of the filter's first week, not the plain filter. The
    knob's help text says the opposite ("weight of the donor's growth"): App
    lane, see For other lanes.
  - Partial submissions (Ely's question): the hub's README says teams are
    not required to submit all locations or horizons; an omitted cell is not
    scored; CDC's season evaluation needs at least 75% of the admissions
    quantile targets over the remaining weeks and jurisdictions
    (FLUSIGHT-2026-27.md). Unticking a handful of states for a few early
    weeks stays far above the line; the cost is the visible gap on the
    dashboard, not the score. Offered as a standing Wednesday step before
    the compare link: decliners below the last observed week, cells above 3x
    at horizon 3, the medians against the previous round's ensemble path,
    and each cell's recorded stage and weight; pending Ely's yes.
  - For the Wednesday meeting of the NAU teams Ely asked for a broken-down
    explanation (before/now, the weekly update and propagation, how i0 is
    set, where 0.18 comes from): written as a Claude doc Ely can edit,
    "Oracle SIHRS seeding explained"
    (https://claude.ai/code/artifact/42279b08-d776-4455-8a3d-420807ac15ba),
    eight sections with Florida as the worked example, a chart of the data
    and the three forecast paths, and a drawn flow of one filter update.
- 2026-10-09 (20:10 UTC): ELY CHOSE THE STAGE-AWARE RULE; IT IS ON THE
  BRANCH AND THIS WEEK'S FORECASTS WERE RERUN WITH IT. Branch
  `seed-denominator` c09e7bc adds the third knob value
  `pf.seed_denominator=season_total_early`: while the season-to-date
  per-capita count is below `EARLY_FRACTION = 0.25` of the expected total
  (strict), rho*mult and i0 are pinned on the expectation exactly as
  season_total pins them; from there the shipped to-date rule, bit for bit.
  The seed_pin record names the stage (expected or to_date) and the
  fraction; shipped cells are unchanged. Tests: the pin at 1,899 against
  1,900 of 7,600, an all-zero trimmed series, the guards (an expectation
  handed to the to-date rule raises), the prepare-level record. Full suite
  on the branch: 3,108 passed, 82 skipped (two earlier runs showed one error
  in app/tests/test_window_downloads.py that passes alone on the branch and
  on dev and did not recur: an ordering interaction, not this diff). An
  adversarial review of the diff found one defect, fixed before the commit:
  the stage was read off the factor, which is NaN on a series a trim leaves
  all-zero, so the record would have said to_date while the pin was the
  expectation; the stage now comes from the pin itself and one helper in
  pf.prepare re-derives pin and stage together after a trim or a reporting
  correction. The rule is post-hoc, named after the early-week replay and
  before the peak replay, and scored once from those stored runs (the entry
  of 14:30 UTC); the code and the record say so.
  - The rerun (root replays/2026-27-stage, both 2026-27 vintages, all 52
    jurisdictions x 3 seeds, Oracle step applied; replays/compare_stage.py,
    compare_stage_result.txt), Oracle SIHRS member medians as-of 2026-10-03
    against the submitted file: of the 11 submitted decliners (horizon-3
    median below the last observed week), 6 now rise (Illinois 67 -> 74 at
    horizon 3 instead of 44; Michigan 41 -> 48 instead of 27; Wisconsin 32
    -> 42 instead of 18; Oregon 35 -> 80 instead of 31; Maine 14 -> 18
    instead of 11; Puerto Rico 81 -> 110 instead of 73) and 5 small
    jurisdictions still decline, less steeply (Montana 15 -> 8.8, was 5;
    Alaska 22 -> 19, was 15; District of Columbia 2 -> 1.4, was 1; South
    Dakota 4 -> 4.0, was 3; Wyoming 3 -> 2.5, was 1). Declining
    jurisdictions 11 of 52 -> 5 of 52. Every jurisdiction's horizon-3 median
    rises relative to the submitted one (Vermont unchanged at 1): median
    horizon-3/last 1.40 -> 2.25 across the 52, 1.67 -> 2.56 among the 17
    with 50 or more admissions last week; above 3x in 17 jurisdictions (was
    1), above 4x in 5 (New Hampshire 9 -> 99, Hawaii 64 -> 365, Delaware 9
    -> 45, North Carolina 78 -> 329, Indiana 58 -> 239; the large states
    steepen too: Florida 559 -> 1,875 at horizon 3 instead of 1,037,
    California 451 -> 953 instead of 575, Texas 326 -> 769 instead of 522).
    All 52 are in the expected stage this week (to-date at 0.8% to 21.6% of
    the expectation, median 2.9%; Alaska 21.6% and Hawaii 17.4% are nearest
    the quarter), so the rerun equals the season_total arm of 2026-10-07 bit
    for bit where the two overlap; the stage rule changes nothing until a
    jurisdiction crosses the quarter. The US cell is not in a retro run (the
    retro scores the nation as the sum of the states), so the national row
    was not rerun. Reading: the downward trajectories are fixed where counts
    are large and softened where they are small; the cost is a steeper
    upward tail, which the early-week replay scored as a net gain (all 52
    better on the log scale) but which Ely should look at before Wednesday:
    the Oracle step and the fitted growth, not the seed, set the slope once
    depletion stops braking it.
  - Next (Submission lane, for Wednesday 2026-10-14): Ely confirms the rerun
    picture; Model/App review the branch (see For other lanes); merge
    seed-denominator -> dev -> main by Tuesday night; card 1.4 with the new
    i0 sentence replaces the staged 1.3 and goes to the hub with the
    2026-10-17 forecast; a note to Spencer after Ely's go. Whether
    season_total_early becomes the shipped default or runs as the knob with
    an override reason is Ely's call with the Model lane; either way the
    record says the rule is post-hoc and scored once.
- 2026-10-09 (14:30 UTC): THE PEAK REPLAY IS COMPLETE; STOP RULE 3 TRIPS ON
  THE NATURAL SCALE AND PASSES ON THE LOG SCALE. Eight vintages around each
  season's US peak, three seasons, both arms, all 52 jurisdictions x 3 seeds
  (roots replays/peak-<season>-<arm>; replays/score_peak_final.txt,
  stage_rule_final.txt). Peak windows pooled, 4,992 common Oracle cells:
  shipped relWIS 0.797, log-scale 0.956, coverage 50/80/95 = 0.56/0.85/0.96;
  knob 0.974, log 0.994, 0.55/0.85/0.97. By season (relWIS / log): 2023-24
  shipped 1.123 / 1.125 against knob 1.535 / 1.223; 2024-25 0.522 / 0.664
  against 0.525 / 0.660 (identical: the floor had returned the shipped
  rule); 2025-26 1.036 / 1.181 against 1.351 / 1.225. The knob loses at the
  peak vintages themselves (2023-24: log 1.274 / 1.661 against 1.061 / 1.173
  on 12-23 and 12-30) and is level or slightly ahead in the weeks after; the
  filter alone loses more (peaks pooled 1.136 / 1.283 against 0.750 /
  1.215).
  - Early and peak windows together, 44 weeks, 9,152 common Oracle cells,
    the nearest thing to whole seasons available: shipped relWIS 0.767,
    log-scale 0.864; knob 0.822, log 0.779. Stop rule 3 ("wins early but
    loses whole seasons by more than 0.02"): on the natural scale the knob
    loses by 0.055 (trips); on CDC's log scale it wins by 0.085 (passes).
    Rules 1 and 2 pass on both scales. So the knob as drafted is a log-scale
    improvement with a natural-scale cost concentrated at early peaks.
  - The stage-aware rule, scored from the same stored runs (per
    location-week, the knob arm while the season-to-date count is below a
    fraction of the expected total, the shipped arm after; the fraction is
    computed from the vintage exactly as the knob computes its expectation):
    at the 0.25 threshold named before the peak replay ran, pooled relWIS
    0.752, log 0.773, knob share 45% of cells; against shipped 0.767 / 0.864
    and knob 0.822 / 0.779. It beats the shipped rule on both scales, beats
    the knob on the natural scale, and is within 0.006 of it on the log
    scale; by block it is never the worst of the three. Exploratory sweep
    (not pre-specified): 0.1 gives 0.741 / 0.787, 0.5 gives 0.805 / 0.779,
    1.0 gives 0.822 / 0.779. Caveat: the rule as scored switches the pin
    abruptly at the threshold (the seeded i0 jumps by the factor in one
    week); the filter refits every week so the stored forecasts already
    carry that jump, but a smooth version was not scored and must not be
    assumed to behave the same.
- Submission lane's reading for Ely's decision (needed by Tuesday 2026-10-13
  for the 2026-10-14 run): (a) the stage-aware rule at 0.25, implemented as
  a third knob value (season_total_early, threshold 0.25), is the only
  option that is better than the shipped rule on both scales everywhere it
  was scored; it is a post-hoc design scored once, which the record must
  say; (b) the knob as drafted is the better choice if CDC's log-scale
  relWIS is the target the team optimizes, and the worse one on the natural
  scale; (c) Plan C (untick the declining locations) changes no method. This
  week's situation (to-date at 2-7% of the expectation) is the regime where
  (a) and (b) coincide. Whatever ships, the card's i0 sentence changes (1.4)
  and the Model lane owns the method statement. The cloud engine, the roots
  and the scorer stay available for a further arm if the Model lane wants
  one before Tuesday.
- 2026-10-09 (07:05 UTC, peak replay, 2024-25 complete in both arms; 2023-24
  running, about 6.5 hours): the eight vintages around the 2024-25 US peak
  (as-of 2025-02-01 to 03-22; peak week 2025-02-08), 1,664 common Oracle
  cells: the two arms are the same forecast. Shipped relWIS 0.522, log-scale
  0.664, coverage 50/95 = 0.69/0.99; knob 0.525, log 0.660, 0.69/0.99; by
  week (log) 1.275 / 1.248, 0.890 / 0.884, then identical to three decimals
  from 02-22 on. That is the floor working as designed: by February of a
  season this large the to-date count had passed the expected total, so
  season_total and to_date coincide. The knob's peak weakness is therefore
  specific to a peak that arrives while the to-date count is still well
  below the expectation (2025-26, a January peak at about half the expected
  total); it does not appear in a late, large season.
- 2026-10-08 (23:35 UTC, peak replay, 2025-26 complete in both arms; the
  2024-25 and 2023-24 peaks run overnight): the eight vintages around the
  2025-26 US peak (as-of 2025-12-27 to 2026-02-14), 1,664 common Oracle
  cells: shipped relWIS 1.036, log-scale 1.181, coverage 50/95 = 0.42/0.92,
  h3 median below the origin in 84% of cells; knob 1.351, log 1.225,
  0.40/0.93, 76%. By week (log, shipped against knob): 12-27 1.176 / 1.645,
  01-03 0.732 / 0.960, 01-10 0.666 / 0.629, 01-17 1.564 / 1.291, 01-24 1.915
  / 1.754, 01-31 1.625 / 1.589, 02-07 1.301 / 1.326, 02-14 1.051 / 1.075. So
  the knob loses at the two peak vintages, wins the four weeks after, and is
  level on the last two; over the window it is behind by 0.044 on the log
  scale and 0.31 on the natural scale. Both arms score worse than the
  FluSight baseline through the decline (log relWIS above 1 in five of the
  eight weeks; the Groundhog is at 0.80 there), which is the Oracle SIHRS's
  known post-peak weakness, not the seed's. The filter alone: shipped 0.927
  (log 1.503), knob 1.601 (log 1.603). Against the early-season gain of 0.17
  on the log scale in this season (0.509 against 0.675 over six weeks), the
  peak-window loss of 0.04 over eight weeks leaves the knob ahead for
  2025-26 as a whole on the weeks run so far; stop rule 3 is read once the
  other two seasons' peaks are in.
- 2026-10-08 (21:00 UTC, peak replay interim; the rest still running): AT
  THE PEAK THE KNOB LOSES. 2025-26, the two vintages at the US peak (as-of
  2025-12-27 and 2026-01-03; peak week 2026-01-03), 416 common Oracle cells:
  shipped relWIS 1.087, log-scale 0.897, coverage 50/95 = 0.46/0.97; knob
  1.741, log 1.214, 0.30/0.88. By week (log): 12-27 1.176 against 1.645,
  01-03 0.732 against 0.960. The filter alone: shipped 0.624 (log 0.677, 95%
  coverage 0.99), knob 2.049 (log 1.327, 0.78). So the shipped seed's
  depletion, wrong in October, is about right at the peak (the filter alone
  turns on time), and the knob, with cumulative infections still only about
  half the expected total, keeps rising through it: the no-brake failure the
  verifier predicted, now measured. The six post-peak weeks of 2025-26 and
  the 2024-25 and 2023-24 peaks follow (about 12 hours). Reading for the
  decision: the knob is a clear win in the early season (this week's
  problem) and a loss at the peak; a stage-aware rule (season_total while
  the to-date count is a small fraction of the expectation, the shipped rule
  after) can be scored from the runs already stored, both arms at both
  stages, without new compute; that is a post-hoc design and the Model
  lane's and Ely's call, not the Submission lane's.
- 2026-10-08 (17:00 UTC): THE EARLY-WEEK REPLAY IS COMPLETE AND THE KNOB
  PASSES ITS STOP RULES. Three seasons, first 8 vintages each, all 52
  jurisdictions x 3 seeds, both arms, the real engine (feature/particle-
  filter 2fdadee0), scored with the app's scorer against settled truth and
  the hub's baseline on the common cells (20 scoreable weeks; the 2023-09-23
  and 09-30 and the 2025-08-30 and 09-20 vintages have no baseline). Oracle
  SIHRS member, 4,160 common cells, pooled: shipped relWIS 0.741, log-scale
  relWIS 0.814, coverage 50/80/95 = 0.42/0.70/0.90, h3 median below the
  origin in 30% of cells; knob 0.689, log 0.662, 0.58/0.87/0.98, 13%. By
  season (relWIS, log): 2023-24 shipped 0.791 / 0.753 against knob 1.125 /
  0.760; 2024-25 0.804 / 0.962 against 0.748 / 0.744; 2025-26 0.655 / 0.675
  against 0.575 / 0.509. By horizon (log): knob better at every horizon,
  0.716 / 0.669 / 0.645 / 0.647 against 0.813 / 0.803 / 0.804 / 0.830. By
  state size (log): small 0.796 against 0.983, mid 0.635 against 0.771,
  large 0.550 against 0.684. By location: the knob's pooled log WIS is lower
  in 52 of 52 jurisdictions. The filter alone: shipped 0.917 (log 1.068, 95%
  coverage 0.78), knob 0.832 (log 0.710, 0.97). The Groundhog is identical
  in both arms (0.643, log 0.588), as it must be. Files: the Submission
  scratchpad, replays/score_early_final.txt, pooled_breakdown.txt,
  breakdown_<season>.txt; roots replays/early-<season>-<arm>.
  - Stop rules (set 2026-10-07 before any run): (1) "not better on pooled
    early-week relWIS": the knob is better on both scales (passes); (2)
    "loses more than 0.05 of 95% coverage": it gains 0.08 (passes); (3)
    "wins early but loses whole seasons by more than 0.02 (the brake near
    the peak)": open, whole seasons not run; the 2024-25 early weeks reach
    that season's peak (2024-12-28 and 2025-01-04) and the knob is still
    ahead there (log 0.938 against 1.113, 1.056 against 1.064). The
    pre-registered next step is whole seasons; on this machine that is about
    50 hours, so a PEAK replay runs first: the two vintages at or before
    each season's US peak week (2023-12-30, 2025-02-08, 2026-01-03) and the
    six after it, 8 x 3 seasons, both arms, started 17:00 UTC, about 20
    hours (roots replays/peak-<season>-<arm>; `REPLAY_PREFIX=peak python
    replays/score_early.py` scores it). If it holds, rule 3 is as answered
    as it can be before Monday; the rest of the seasons can follow over the
    weekend.
  - 2023-24 is the one honest reservation: the knob overshot the large
    counts there (natural-scale relWIS 1.125 against 0.791; a wash on the
    log scale), with a one-season expectation (2022-23) and an early season.
    2024-25 and 2025-26, with two and three past seasons, are wins on every
    cut. For 2026-27 the expectation comes from four seasons.
- Decision for Ely (by Tuesday 2026-10-13 for the 2026-10-14 run), the
  Submission lane's reading: ship the knob. What shipping takes: (a) make
  season_total the shipped rule (`SEED_DENOMINATOR = "season_total"` in
  flubnf/sihrs_priors.py, the tests that pin the shipped path updated,
  `to_date` kept as the research value), or run Wednesday with the knob on
  and the override reason given (the console marks the run modified); the
  first is cleaner and is what the record should show; (b) merge
  `seed-denominator` to `dev`, then `main`, by Tuesday night (Model and App
  review first; the Submission lane can do the merge with Ely's go-ahead);
  (c) card 1.4: methods_long's i0 sentence says the pin is on the expected
  season total (the median of the completed past seasons' per-capita totals,
  floored at the to-date count); Submission copies it to the hub with next
  week's forecast, replacing the staged 1.3; (d) the collaborator hears that
  the fix is in. Plan C stays if Ely prefers to wait for whole seasons.
- 2026-10-08 (12:15 UTC, interim 4; 2025-26 running): 2024-25 complete in
  both arms, 8 weeks (as-of 2024-11-16 to 2025-01-04, through the peak),
  1,664 common Oracle cells: the knob wins on both scales and in every cut.
  Oracle member: shipped relWIS 0.804, log-scale 0.962, coverage 50/95 =
  0.35/0.88, h3 median below the origin in 55% of cells; knob 0.748, log
  0.744, 0.53/0.98, 25%. Log scale by week, shipped against knob: 11-16
  0.762 / 0.747, 11-23 0.948 / 0.720, 11-30 1.042 / 0.738, 12-07 0.991 /
  0.690, 12-14 0.896 / 0.662, 12-21 0.956 / 0.718, 12-28 1.113 / 0.938,
  01-04 1.064 / 1.056 (the knob better in all eight, narrowly at the peak).
  By horizon (log): knob better at every horizon, the gap widening to h3
  (0.720 against 0.999). By state size (log): small 0.840 against 1.117, mid
  0.714 against 0.900, large 0.680 against 0.873. By location: the knob's
  log WIS is lower in 51 of 52 jurisdictions (Minnesota 1.02 the exception;
  California 0.59, Texas 0.61, New York 0.62 the largest gains). The filter
  alone: shipped 0.964 (log 1.267, 95% coverage 0.74), knob 0.841 (log
  0.812, 0.96).
  - Pooled, 2023-24 (6 scoreable weeks) plus 2024-25 (8), 2,912 common
    Oracle cells: shipped relWIS 0.803, log-scale 0.894, coverage 50/80/95 =
    0.46/0.75/0.92, below-origin 39%; knob 0.772, log 0.749, 0.61/0.88/0.98,
    17%. The knob is now ahead on both scales pooled: its 2023-24 overshoot
    cost is outweighed by 2024-25. Stop rules so far: better on pooled
    early-week relWIS on either scale (passes); 95% coverage up, not down
    (passes); whole seasons not run yet (the third rule, the brake near the
    peak, is open; the 2024-25 peak weeks above are the first hint and they
    favour the knob narrowly). 2025-26 (two August-September vintages and
    six from mid-November to December) finishes this afternoon UTC.
- 2026-10-08 (10:05 UTC, interim 3; the 2024-25 knob arm and 2025-26 still
  running): 2024-25, the first three vintages both arms share (as-of
  2024-11-16, 11-23, 11-30; a late, large season; expectation from two
  seasons), 624 common Oracle cells: the knob WINS on the log scale. Oracle
  member: shipped relWIS 0.770, log-scale 0.936, coverage 50/95 = 0.38/0.89,
  h3 median below the origin in 40% of cells; knob 0.804, log 0.734,
  0.63/0.99, 15%. By week, log scale, shipped against knob: 11-16 0.762 /
  0.747, 11-23 0.948 / 0.720, 11-30 1.042 / 0.738: the shipped seed's turn
  costs most in late November, as the verifier's mini-replay said, and the
  knob removes it. The filter alone: shipped 1.017 (log 1.293, 95% coverage
  0.76), knob 1.031 (log 0.826, 0.98).
  - Pooled so far (2023-24's six scoreable weeks plus these three, 1,872
    common Oracle cells): shipped relWIS 0.776, log-scale 0.834, coverage
    50/80/95 = 0.54/0.82/0.95, below-origin 24%; knob 0.892, log 0.748,
    0.68/0.92/0.99, 8%. On CDC's log scale the knob is ahead pooled and
    better calibrated; on the natural scale it is behind (its overshoots in
    the large counts of 2023-24). Still to come: five more 2024-25 weeks
    (through 2025-01-04, around the peak) and 2025-26 (two August and
    September vintages and six from mid-November to December). Decision
    waits for the full set; the scale question is Ely's.
- 2026-10-08 (06:15 UTC, interim 2; 2024-25 and 2025-26 still running):
  2023-24 complete in both arms, 8 weeks each, 6 scoreable (as-of 2023-10-07
  to 11-11), 1,248 common Oracle cells, 52 jurisdictions x 3 seeds, the
  app's scorer against settled truth and the hub's baseline:
  - Oracle member, pooled: shipped relWIS 0.791, log-scale relWIS 0.753,
    coverage 50/80/95 = 0.62/0.89/0.98, h3 median below the origin in 19% of
    cells; knob relWIS 1.125, log-scale 0.760, coverage 0.71/0.93/0.99,
    below-origin 6%. So on the natural scale the knob is clearly worse (the
    overshoots in large counts); on the log scale, which is CDC's headline
    relWIS, it is a wash (0.760 against 0.753) with better coverage.
  - By week, log scale, shipped against knob: 10-07 0.730 / 0.839, 10-14
    0.684 / 0.749, 10-21 0.730 / 0.741, 10-28 0.859 / 0.824, 11-04 0.786 /
    0.722, 11-11 0.719 / 0.692: the knob loses the first three weeks and
    wins the last three, as the verifier's mini-replay predicted (better by
    late November). On the natural scale the knob loses every week (1.00 to
    1.57 against 0.69 to 0.92).
  - By horizon, log scale: the knob is worse at h0 (0.817 against 0.801) and
    h1, equal at h2, slightly better at h3 (0.731 against 0.735); on the
    natural scale it is worse at every horizon and the gap grows with the
    horizon (h3 1.30 against 0.80). By state size: small states 0.978
    against 0.950 (log), large 0.595 against 0.607.
  - The filter alone: shipped 0.860 (log 0.891), knob 1.798 (log 0.844),
    coverage 95% 0.95 against 0.99. The Groundhog is identical in both arms
    (1.055, log 0.663), as it must be.
  - Reading: in 2023-24 (an early season, a one-season expectation) the knob
    trades the shipped seed's early-season declines for overshoots of about
    the same log-scale cost, with better calibration. The stop rule as
    written ("not better on pooled early-week relWIS") trips on the natural
    scale and is a coin toss on the log scale; Ely decides which scale the
    rule meant (CDC's evaluation is log scale). Two seasons to go; the
    decision waits for them.
- 2026-10-08 (05:00 UTC, interim; the replay continues): the first scoreable
  weeks of 2023-24 (as-of 2023-10-07 and 10-14; the hub's baseline starts
  with the 2023-10-14 reference date, so the two earlier vintages score
  nothing), 416 common Oracle cells, the app's scorer against settled truth:
  the knob arm is WORSE. Oracle member: shipped relWIS 0.849 (log scale
  0.707), knob 1.347 (0.793); 95% coverage 0.99 in both, 50% coverage 0.71
  against 0.76; share of h3 medians below the origin 0.19 against 0.05. The
  filter alone: shipped 0.877 (0.784), knob 2.011 (0.884). The Groundhog is
  identical in both arms (1.373), as it must be. The loss is the overshoot
  the verifier predicted, in the real filter. Two weeks of one season, with
  a one-season expectation (2022-23); 2024-25 and 2025-26 follow. The stop
  rule "not better on pooled early-week relWIS" is on course to trip; if it
  does, the knob does not ship for 2026-10-14 and Plan C applies unless the
  Model lane has a growth-limited variant it can test in time.
- 2026-10-08 (02:10 UTC): the cloud session's container was reclaimed about
  five minutes after the session went idle (23:31 UTC), which killed the
  detached replay after 81 cells of its first week; the scratchpad, the
  engine venv and the clones survived. Resumed at 02:12 UTC as a job the
  session tracks, with a self check-in every 25 minutes to keep the
  container alive; the retro resumes finished cells. Pace measured before
  the kill: 17 cells a minute on 4 runners for the early 2023-24 weeks (8
  observations a cell), so about 9 minutes a week-arm there and longer where
  the series are longer; new estimate 8-9 hours, scored around 11:00 UTC
  Thursday (04:00 Arizona) if nothing else interrupts. Lesson for the lanes:
  a long run in a cloud session must be a tracked job plus check-ins, never
  a detached process.
- 2026-10-07 (23:25 UTC): the direction check ran clean with the real
  engine, both arms (`flubnf retro run 2026-27`, vintages 2026-09-26 and
  2026-10-03, 19 locations x 3 seeds, 2 runners, about 500 s a week-arm, 17
  s a cell-runner). Branch `seed-denominator` (e916dac) is pushed (Ely's
  go-ahead, 2026-10-07). Findings:
  - The cloud engine reproduces production: the shipped arm's Oracle medians
    at the 2026-10-03 vintage equal the submitted file's to the rounding at
    all 19 locations and 4 horizons (CA 466 / 504 / 541 / 575 against 466 /
    504 / 540 / 575; TX 364 / 413 / 468 / 522 against 364 / 413 / 467 /
    522), and its 11 decliners are exactly the submitted ones (IL, MI, WI,
    MT, AK, OR, ME, PR, DC, SD, WY).
  - The mechanism is visible in the filter alone: under the shipped seed the
    Liu-West filter's own medians decline by h3 in 19 of 19 locations this
    week (CA 451 -> 242, TX 326 -> 289, FL 559 -> 450); the Oracle step
    rescues 8 of them.
  - With the knob (season_total), the Oracle member declines in 5 of 19 (MT
    0.59 of last, DC 0.68, WY 0.85, AK 0.87, SD 0.99), the filter alone also
    in 5 (MT, AK, ME, DC, WY: the data turned down there). The turned-around
    locations rise steeply: over four weeks CA x2.1, WA x2.2, TX x2.4, FL
    x3.4, NY x3.4, NC x4.2, HI x5.7 (filter alone FL x7.2, NY x7.4, NC
    x10.9; the Oracle step halves these in growth terms). Against the
    Groundhog's US x2.0 that is the no-brake overshoot the verifier warned
    of, now in the real filter; IL, MI, WI go from declines to
    flat-to-rising (x1.1-1.3). Truth in four weeks tells which arm was right
    this week; the replay tells in general.
  - The early-week replay started at 23:26 UTC in the cloud session,
    unattended: 2023-24, 2024-25, 2025-26, first 8 vintages each, all 52
    jurisdictions x 3 seeds, shipped arm then knob arm per season, 4
    runners; roots replays/early-<season>-<arm> in the Submission
    scratchpad; about 9 hours, so scored around 09:00 UTC Thursday (02:00
    Arizona). Scoring: `app.core.retro.score_season` per root, members `pf`
    (Oracle SIHRS), `pf_filter` (the filter alone) and `analogue`; pooled
    relWIS and coverage on the common cells of the two arms, plus the share
    of cells with the h3 median below the origin; the stop rules above
    decide.
- 2026-10-07 (night): the diagnosis was checked twice by agents reading the
  code and the hub data, and the fix was tested on a deterministic stand-in.
  None of it is a filter run; the replay below decides.
  - Mechanism confirmed, with two corrections of framing. The model is not
    past its peak AT the origin: the filter fits Reff about 1.34, so the h0
    and h1 medians sit above the last count. The turn comes from depletion
    over the horizon (about 4% of N a week for the US under the shipped
    seed, 0.2% under the fix), so the peak lands at h1-h2. The Oracle step
    is a geometric mean in G = gamma + lam and replaces the filter's own
    weeks 2-4; "halves the decline" holds only against a flat donor, and a
    cell still declines iff (gamma + lam_T)(gamma + lam_d) < gamma^2.
  - REFUTED, correcting the evening entry: the turn does not fade "because
    the season fills in". By Nov 28 only 2.5-26% of a season's total has
    accrued (US 0.256, 0.100, 0.025, 0.064 in 2022-23 to 2025-26), and the
    weekly-to-cumulative ratio that sets the depletion speed is higher in
    late November than now. A deterministic mini-replay puts the shipped
    seed's turn at its worst at the Nov 29/30 vintages of 2025-26 and
    2024-25 (US 2025-11-29: 6179 / 7336 / 7661 / 6988 against truth 7450 /
    11137 / 21057 / 37502). Whatever fades in the real replays is the fitted
    harmonic or slowing growth, not the cumulative.
  - The stand-in (one least-squares SIHRS per location on log(1 +
    admissions) over 2026-08-01 to 10-03, the template's constants and
    bounds; no particles, jitter, negative binomial or Oracle step; files in
    the Submission scratchpad, round-2026-10-10/work/patch/demo): shipped
    seed, 30 of 53 locations decline by h3; season-total seed, 13. US 3677 /
    3790 / 3521 / 2978 against 3942 / 4528 / 4891 / 4923 (submitted Oracle
    3648 / 4180 / 4707 / 5304; Groundhog 3426 / 4291 / 5800 / 6480; last
    observed 3246). The fix turns US, OR, CA, NC, NY, TX and HI around; WI,
    MT, AK, ME, PR, DC, WY, WA and MN decline under both seeds (data
    downturns in the last 1-2 weeks, or the annual harmonic fitting the
    recent deceleration). Its cost: with 0.2-2.6% of N infected (46 of 53)
    there is no brake yet, 18 small locations climb faster than 1.5x a week
    (9 at the Reff bound; 11 had 20 or fewer admissions last week), and in
    DC, WY, ME, MT and AK the fit pulls mult 2.4-141x below the seed and
    re-creates the depletion.
  - The verifier's caution: "removes the early-season turn" is overstated.
    At the same stage last season (the 2025-10-04 vintage) both seeds
    declined alike (US shipped 874 / 760 / 629 / 497, fix 875 / 755 / 614 /
    468, truth 1018 to 1358): when the recent weeks decelerate, the annual
    harmonic absorbs it under the fix as depletion does under the shipped
    seed. This year's rise under the fix rests on that harmonic (28 of 53
    fits put peak transmission before mid-October), so only "rises at h0-h1"
    is identified, not the h2-h3 level. Over eight autumn vintages of
    2025-26 and 2024-25 (six locations, deterministic) the fix is a wash on
    point forecasts (mean absolute log error 0.87 against 0.90): clearly
    better at the late-November vintages, clearly worse where it overshoots
    (US 2024-11-02: 2414 / 5347 / 13652 / 38832 against truth 2176 / 2611 /
    3278 / 4436), because the expected-total pin sets the scale but not the
    SIR's final size.
  - So the fix is a candidate, not a ship. The replay decides under the stop
    rules above; expect a mixed result and read it with the Oracle step on
    and off (the scorer scores the filter alone as `pf_filter` beside the
    Oracle member, so one run gives both) and at the peaks, not only the
    early weeks. Pre-specified for the replay: the expectation is the median
    of however many completed seasons the vintage holds (one for 2023-24,
    namely 2022-23; two for 2024-25; three for 2025-26); a location with
    none falls back to the shipped rule, recorded. A growth-limiting variant
    for small states (a tighter Reff or eps1 prior, or a cap) is the Model
    lane's call and is not in the knob.
  - Carried from the skeptic: the closed trials "swarm-carry 1B hindsight
    ORACLE 1.047" and "donor-informed i0 priors: null" may already be
    P1-like; Model, please read those records (FluBNF-local research/)
    before the replay result is interpreted. fit_i0's 0.889 is not evidence
    against the fix: it opened the i0 x mult ridge, the fix keeps one pinned
    product.
- 2026-10-07 (night): the knob is implemented on branch `seed-denominator`
  (e916dac, from `dev` 1176d9e), by the Submission lane with Ely's go-ahead
  since the Model and App lanes could not be reached; please review rather
  than re-implement. As designed, with two differences: the cell record key
  is `seed_pin` (`seed` is the engine's RNG seed) and the knob help is
  shorter; `pf.seed_denominator` sits in `_FIT_ORDER` after
  `pf.initialization`. Full suite: 3104 passed, 82 skipped, 0 failed. A
  real-data check on the 2025-11-22 vintage resolves all 52 jurisdictions
  with three completed seasons each (factor 1.9 to 163, median 19.7). Ely
  (2026-10-07): the branch is pushed once the knob arm runs clean with the
  real engine; `dev` is untouched.
- 2026-10-07 (night): the private engine now runs in the Submission lane's
  cloud session. Ely granted the Claude GitHub App access to
  elyfmiller/PyBNF-Private; `feature/particle-filter` 2fdadee0 is installed
  in an engine venv with BioNetGen 2.9.3 (the bionetgen 0.8.7 wheel), bngsim
  0.15.1 and numpy 1.26.4; `flubnf.settings.check()` passes; the hub clone
  is a mirror of cdcepi `main` with this week's live file added as the
  2026-10-03 vintage. Running: the direction check, `flubnf retro run
  2026-27` on the 2026-09-26 and 2026-10-03 vintages, 19 locations x 3
  seeds, shipped arm and knob arm, about 8 minutes a week-arm on 2 runners
  (about 20 s a cell). Next, unattended: the early-week replay above, all 52
  jurisdictions, both arms, 4 runners, about 10-12 hours, scored Thursday;
  whole seasons after that if the early weeks pass. The shipped arm is rerun
  here because the stored shipped replays are on the lab Mac; Model, if you
  can export them (`flubnf retro export`), say so.
- 2026-10-07 (evening): THE SEED FIX IS THE TOP PRIORITY OF EVERY LANE
  UNTIL THE 2026-10-14 ROUND (Ely). A collaborator's six-member ensemble
  (NAU plus UGA) flagged the Oracle SIHRS declines (WI, WY); Ely answered
  that a fix is in test and hoped for next week. The cause, checked
  against the code (`flubnf/sihrs_priors.py pin_rho_mult`,
  `flubnf/sihrs_fit.py resolve_state`, the template): rho*mult is pinned
  as (season-to-date admissions per capita) / 0.18, so the admissions
  since Aug 1 always stand for a FULL season's 18% attack rate. At every
  forecast date the model has 18% of the population already infected,
  S/N = 0.67 at the origin and R_eff = 0.79 x Reff; the fitted Reff must
  exceed 1.27 before the model grows at all. The seed i0 is wrong by the
  factor (expected season total) / (to date): US x20, IL x24, WI x26,
  MT x15, MI x36, AK x4.6, PR x7.8, WA x9, HI x5.7, CA x11 (median of the
  four past seasons' per-capita totals, 86.8/100k for the US, against
  4.3/100k so far). It eases through the season because the data force
  Reff up and i0 shrinks as 1/cumulative, not because the brake is right.
  The Oracle step halves the decline in growth terms; the 11 locations
  where the filter's own lam_T is most negative still decline. `fit_i0`
  (a free i0) is not the same fix: it removes the brake altogether and
  scored worse on whole seasons (0.889 against 0.749); the fix below
  keeps a brake that grows with the season.
- 2026-10-07: the plan, with the lanes it needs (details under For other
  lanes; the design is the Submission lane's draft for the Model lane to
  check, not a decision on the method):
  - Plan A (the fix): research knob `pf.seed_denominator` with values
    `to_date` (shipped default, production bit-identical) and
    `season_total`: rho*mult pinned on the median per-capita total of the
    completed past seasons in the same as-of vintage (>= 35 finite weeks;
    the dated archive files carry the whole history from 2022-02, so it
    is as-of safe), floored at the to-date value so the factor is never
    below 1 and the shipped rule returns once a season passes its
    expectation; i0 from the same pin; a location with no completed
    season falls back to the shipped rule, recorded. Attack rate 0.18 and
    s0 0.85 unchanged. One `pin_from()` used by resolve_state, the trim
    re-derivation and the reporting model in `pf.prepare`; cells.json
    gains a `seed` dict only when the knob is on.
  - The decisive replay (Model, lab Mac): the first 8 vintages of
    2023-24 (2023-09-23 to 11-11), 2024-25 (2024-11-16 to 2025-01-04)
    and 2025-26 (2025-08-30, 09-20, 11-15 to 12-20) with the knob,
    53 x 3, against the stored shipped replays, scored with the app's
    scorer (relWIS on common cells, 50/80/95 coverage, share of cells
    with the h3 median below the origin): 24 week-runs at about 5
    minutes = about 2 hours. Whole seasons (74 more weeks, about 6
    hours) only if the early weeks win in 2 of 3 seasons. A 5-minute
    direction check on this week's live data can run first.
  - Stop rules: the knob arm is not better on pooled early-week relWIS;
    or it loses more than 0.05 of 95% coverage; or it wins early but
    loses whole seasons by more than 0.02 (the brake near the peak).
  - Plan B: the same replays on Ely's laptop (2-3x slower) if the lab
    Mac cannot be reached.
  - Plan C (Ely, decided): if no fix is in by 2026-10-14, untick the
    declining Oracle SIHRS locations for that round (this week's 11 would
    leave 42 of 53 = 79%, above CDC's 75% rule); the Groundhog keeps
    every location.
  - Timeline: knob on `dev` by Fri 10-09 (Model, App); early-week replay
    scored by Sun 10-11; Ely decides Mon 10-12; whole seasons Mon-Tue if
    needed; `main` by Tue 10-13 night; card update and hub metadata pull
    request Tue if the method ships (methods_long's i0 sentence and the
    "frozen-specification" phrase, version 1.3); Wed 10-14 run with the
    knob, else Plan C.
- 2026-10-07: cdcepi/FluSight-forecast-hub#3730 merged at 18:54 UTC
  (1e47fc5); both files on the hub's `main` are byte-identical to the
  checked ones. Next round (2026-10-17, due 2026-10-14) reuses
  `FluBNF_submission`: fast-forward it to cdcepi `main` first.
- 2026-10-07: round 2026-10-10 (EW40) submitted as is:
  cdcepi/FluSight-forecast-hub#3730 from `FluBNF_submission` (2605672,
  plus Ely's sync merge ab91b74). It adds only the two files, and both
  are byte-identical to the files Ely ran (both 4,877 lines). Both pass
  `validate_submission.R`, 31 checks with `--window`, against the hub
  (target data of 2026-10-07; the hub's later commits are other teams'
  files). The Groundhog file is byte-identical to a cloud regeneration
  from `main`. The Data issues box was empty: all 53 locations reported
  2026-10-03, with no zero or collapsed newest week.
- 2026-10-07, sense check (for the post-round review; no blockers): every
  2026-10-03 count is inside both models' h0 50% and 95% intervals, and
  every trend projection is inside both 95% intervals at h0 and h1. The
  two models' 95% intervals overlap everywhere. Both medians sit 15-25%
  below the US growth path (about 27% a week; the season is 3x the
  same week of 2022-25 and 4-7 weeks ahead of it, so the calendar-matched
  donors grow too slowly). Oracle SIHRS: medians fall in 11 locations
  (IL, MI, WI, MT, AK, OR, ME among them), CA, WA and MN flatten, and NH
  rises 5x by h3; all are documented dry-run behaviour (model.md). The
  Groundhog puts its 2.00x path on every location. Hawaii (28 to 64) is
  above its all-time weekly maximum in both files at h3. Ely chose to
  untick nothing.
- 2026-10-05: the hub changed since 09-30: PR validation now runs CDC's
  custom 30%-of-population check (`max_hosp_popn_frac`, in
  `src/validations/R/`), so `validate_submission.R` reports 30 checks, not
  28. A FluBNF Groundhog file (dated 2026-10-10) passes all 30 against the
  hub at ee477e74. `tasks.json` and the metadata schema are unchanged
  (still byte-identical to FluBNF's copies).
- 2026-10-05: cdcepi/FluSight-forecast-hub#3713 is merged: both cards on
  the hub match FluBNF's `model-metadata/` (Liu-West wording,
  `designated_targets`). The fork branch `NAU_PyBNF-metadata-update` can go.
- 2026-09-30: the weekly file passes CDC's own validator for a Groundhog
  real-time run and a replay; the model lane's Oracle SIHRS replay file
  passes too (model.md: GREEN).

## Decided

- 2026-12-28, Ely, EXPECTED REVISIONS ("run the comparison first, let's get
  as much insight first as possible"): the weekly comparison runs from round
  2027-01-02; the FluBNF setting waits for its result.

- 2026-12-27, Ely, ROUND 2026-12-26 ("yes, keep the committed files"): the
  files at 5ebc606d stand; no run on revision-corrected data replaces the
  Oracle this round.

- 2026-12-27, Ely, ROUND 2026-12-26 ("Commit both files"): the Oracle as
  run, no h0 scaling; hand clearances Oracle CA, NE and Groundhog CA, NE,
  MN; Groundhog OR and MN return; Oracle MA, OR and Groundhog MA, WY out;
  the 1.5x limit applies in every state (the exemption of CA, TX, AZ, OH,
  MI is dropped, which cuts the Groundhog's h3 in CA and OH).

- 2026-12-23 (18:51 UTC), Ely, ROUND 2026-12-26 ("i agree", on the deep
  analysis and its review): (1) the Groundhog is the quantile average of
  G05 and G05T20; (2) no state-by-state pick toward the leading teams
  this round; the 1.5x limit stays for Monday, not applied to CA, TX, AZ,
  OH, MI; (3) the Groundhog leaves out MA, OR, MN, WY for now, to return
  Monday if other teams support them. The Oracle is stage 0.5 in every
  state.

- 2026-12-22, Ely: ROUND 2026-12-26 IS RUN THURSDAY MORNING, 12-24, not
  Wednesday, after the deadline moved to Monday 12-28. The in-flight
  refresh is dropped.

- 2026-12-22, Ely, ROUND 2026-12-26: (1) the laptop runs the Oracle;
  (2) Groundhog files run in the lane's container may be submitted; (3)
  flat-or-higher lifted again: it was a rule for the rise to the peak;
  (4) one refresh of the open pull request while Ely flies, planned
  ahead (submission-round-2026-12-26/plan.md). A HOLD waits for Ely.

- 2026-12-22, Ely: MODEL CARDS NOT THIS WEEK. Plans for each reading of
  the new data point and reporting share are set before Wednesday; the
  round follows the best matching one and stays near the other teams.

- 2026-12-17 (00:02 UTC), Ely: ROUND 2026-12-19, USE THE NEW PLAN ("Use
  the new plan", on review 2 and consensus 5). check_2350 (23:49 field;
  margin 0.05 for both; Oracle 192 state targets, sha256 18e35562fb06c296;
  Groundhog 198, sha256 acc986cccd51180f) replaces decided_2030 as the plan
  to commit and as the 02:30 UTC fallback. No reruns: Oracle DC and IL stay
  out, Groundhog AK h3, MA h3, and WY, PR stay out. A later field refresh
  that moves the plan goes back to Ely.

- 2026-12-16 (20:27 UTC), Ely: ROUND 2026-12-19, THE SIX OPEN CALLS
  ACCEPTED ("Accept all six", on the 20:21 plan):
  1. Flat-or-higher lifted for round 2026-12-19 (the Groundhog plan fails
     it in 47 locations, the Oracle's in 43). The rule is not lifted for
     later rounds by this; Ely says each round.
  2. Hand clearances of the UNREADABLE floor, by name: Oracle AK, AR, DE,
     GA, IL, MS, MT, RI, UT; Groundhog AK, AR, DE, GA, IL, MS, MT, RI, TX,
     UT, WA. The 1.5x limit, record and PAST/TOP checks still apply.
  3. Hawaii in for the Groundhog (through #2, 0.5/0.2), as long as the
     limit keeps it in.
  4. The pick's margin 0.05: the base run (O05, G05) is kept unless
     another eligible run is nearer the reference by more than 0.05.
  5. Member table: a location is dropped only when it is apart from both
     the other members and the leading teams.
  6. Oracle KS, ND, WV in through h3 (hand call; h3 1.53-1.76x of the
     reference on the 19:32 field). plan_stage.py --add 20:3,38:3,54:3.

- 2026-12-16 (19:45 UTC), Ely: REVIEW SCOPE AMENDED; SETTINGS FIXES BY
  CONSENSUS. For each state and/or horizon the lane or the independent
  reviewer would not submit, each reviews the FluBNF settings for that model
  for a new run that could make it submittable, or a way without a new
  forecast. Where both find a fix, or one finds a fix and the other leans
  the other way, the lane and the reviewer reach consensus for that state
  and horizon before it goes to Ely ("we have time to keep making these
  forecasts today").

- 2026-12-16 (18:40 UTC), Ely: FOLLOW THE LEADING TEAMS; PICK AMONG THE
  CONSOLE RUNS PER LOCATION ("Use the pick"). Ely: "we want to make sure
  that we're following suit with the leading models because we're not a
  leading model ... Our goal is just to try our best to save as many
  percentage points as possible as we get through the peak and all the way
  to the end of the season." From round 2026-12-19: per location, the run
  whose h0-h3 medians sit nearest the median of the leading teams in (3 or
  more; else every other team's), whole locations, rows copied unchanged
  (mix.py); the leading teams are the ten best non-hub teams by pairwise
  relative WIS since round 11-14 (Now, same day); the leave-outs, the
  phase check and Spencer's checks apply to the mixed file; the final pick
  runs at about 17:30-18:00 Arizona, before the fork commit. The rule and
  the files go to the independent review when Ely says go; the model card
  states the per-location pick (Thursday's reminder).

- 2026-12-16 (17:07 UTC), Ely: LANE NOTES MAY BE PUSHED AGAIN ("You can
  keep pushing lane notes in the notes branch"). The overnight hold of
  12-15/16 (pushes, posts, merges, filings wait for Ely's word) is lifted
  for lane notes only.

- 2026-12-13 (19:56 UTC), Ely (relayed by the BNGsim Bug Fixes session):
  UNTIL NOON WEDNESDAY 2026-12-16 MST (19:00 UTC), INDEPENDENT REVIEWS GO
  TO A FRESH OPUS AGENT at recommended effort, not Fable (Ely's usage
  limit). The rest of the review process is unchanged. Fable again from
  then.

- 2026-12-12 (00:34 UTC), Ely: MERGE PR #55 (dev to main) for round
  2026-12-19, so the console can run the S1 and shipped Oracle on 12-16.

- 2026-12-09 (22:59 UTC), Ely: COVERAGE TARGET 85%. Each model aims for at
  least 85% of the season's state-level hospital-admission targets (h0-h3,
  states and DC), above CDC's 75% evaluation bar, because which weeks CDC
  counts is not published and gaps (holidays, data pauses) can come. Each
  round's review states both models' running share and the round's cost
  (submission-tools/coverage.py); a forecast that fails plausibility still
  stays out. With round 12-12: Oracle 97.1% (needs 163 of 204 a round
  from here), Groundhog 84.6% (needs 174 of 204, i.e. near-full files).
  Ely also: file the Groundhog request with the Model lane (For other
  lanes, same time).

- 2026-12-09 (22:40 UTC), Ely: round 2026-12-12 goes in as option B: the
  Oracle at weight 0.25 without ID, LA, MS, PR, TN, UT, with Hawaii from the
  weight 0.75 run ("B, go ahead and commit to the fork"); the Groundhog
  horizons 0-1 in 21 states. The time-of-season flat rule is reported
  beside the standing rule (not adopted); mix and match is not used beyond
  Hawaii.

- 2026-12-05 (01:58 UTC), Ely (relayed from another session, with Bill
  Hlavacek's note that NAU_PyBNF forecasts a later and larger peak than the
  ensemble): consider evening out the Groundhog (donor) and mechanistic
  parts of the Oracle next week; factor it into the tests running now.

- 2026-12-02 (21:08 UTC), Ely: file the two screens with the Model lane
  now (For other lanes, same day): the Groundhog's donor weighting from a
  high base, and an Oracle weight for states falling early in the season.

- 2026-12-02 (19:11 UTC), Ely: round 2026-12-05 goes in as checked for
  plausibility ("go, update the branch with those files"): the Oracle
  without Hawaii, Puerto Rico and Louisiana (50); the Groundhog with
  horizons 0 and 1 only, without California, Florida, Hawaii, Louisiana,
  Montana, Nevada, Puerto Rico and Washington (45). A first use of a
  horizon leave-out, for this round.

- 2026-12-02 (18:33 UTC), Ely: round 2026-12-05 goes in as the joint
  recommendation ("ready to submit?" after deciding against same-day
  reruns): the Oracle without Hawaii and Puerto Rico (51); the Groundhog
  without California, Florida, Hawaii, Louisiana, Montana, Puerto Rico
  and Washington (46), keeping Alaska and the US row. No per-state reruns
  with other settings: the screens for an early-season falling-state
  Oracle weight and a trend- or level-aware Groundhog donor weighting go
  to the Model lane instead.

- 2026-11-27 (20:01 UTC), Ely: make the s0 citation fixes (done,
  6a709a0c, this branch); a message for Ely's prospectus/dissertation
  agent to fix the s0 sources there too (sent in chat).

- 2026-11-27 (19:22 UTC), Ely: the US candidate attack rate for the
  sensitivity screen is 12.4% (Tokars et al. 2018 / Carrat et al. 2008;
  Now and For other lanes, same day), fixed before any score. Ely also
  wants a real citable source for s0 (the one cited, Li et al. 2025, is
  an H5N1 study): a search, and the independent Fable 5.2 reviewer to
  check this lane's findings on both.

- 2026-11-27 (18:55 UTC), Ely: run a sensitivity screen of the
  seeding assumptions (the 18% attack rate, s0 0.85) after the weight
  screen (For other lanes, same day). Look for a US serology source and
  citable literature for the attack rate to replace the Vietnam proxy
  (Vinh et al. 2021); if a better US candidate is found, test it over
  the season so far, with a switch in mid-season possible if it helps.
  Ely: this has been a concern for a while; the first priority was a
  model ready for the season.

- 2026-11-27 (17:44 UTC), Ely: the rule for changing the Oracle weight
  is the one in For other lanes (11-27, the weight screen on the Windows
  PC, item 3), as written ("the rule looks fine, go ahead"). The Model
  lane's agent on the PC runs the replays and the arms; this lane scores
  the arms again before the joint recommendation; Ely decides any change.

- 2026-11-26 (Ely): round 2026-11-28 goes in as the joint
  recommendation: the Oracle without Puerto Rico; the Groundhog without
  Hawaii, Puerto Rico, Washington and Florida, keeping California and
  Louisiana (the split rows). The Oracle stays at weight 0.25 this round;
  Ely runs a 50/50 out of curiosity, and an analysis of weighting the
  filter more from next week follows the round.
- 2026-11-25 (Ely, standing from round 2026-11-28 on): every week's
  review of the two files runs in three steps. (1) This lane reviews the
  files on the plausibility checks and writes notes on what should and
  should not go in. (2) An independent reviewer (a Fable 5.2 agent,
  given the files, the data and the checks, not this lane's notes) does
  the same. (3) This lane and that reviewer compare and settle one
  recommendation together, which goes to Ely. Both steps weigh NHSN
  hospital reporting percentages and what other teams submit that week,
  the other NAU teams included (NAU-ABERT, NAU-FourCAT, NAU-epymorph,
  NAU-vulPES, LosAlamos_NAU-CModel_Flu). Ely decides each leave-out.
- 2026-11-12 (Ely): round 2026-11-14's Groundhog also leaves out Alaska
  and Washington (an independent review's picks, with this lane's
  recommendation; their records: too high in 10 and 12 of 14 scored
  targets). The Groundhog goes in with 49 locations, the Oracle with 53.
- 2026-11-12 (Ely, this lane recommending): round 2026-11-14's
  Groundhog leaves out Montana as well as Hawaii (its forecasts of
  Montana too high in six of eight, the counts flat; Now). The Oracle
  keeps all 53 (Hawaii and Montana under the amended flat rule). Ely:
  the Groundhog's assumptions are probably not best suited to this
  season (counts this early above any recent season), "but again, we're
  doing what we can".
- 2026-11-12 (Ely): FLAT OR HIGHER, AMENDED. A dip at h0 alone is not a
  failure: the Oracle's Hawaii (60, 67, 77, 87 against 67) and Montana
  (16, 19, 21, 25 against 17) stay in, "not an unreasonable forecast",
  their counts being noisy. The rule from round 2026-11-14 on, as this
  lane words it (Ely may change the words): the medians never fall from
  one horizon to the next, and the h3 median is at or above the last
  reported week; the h0 median may sit below the last week. The
  Groundhog leaves out Hawaii again (h3 median 184 against a field of
  38-114 and a last week of 67).
- 2026-11-11 (Ely, relayed by App): THE HUB'S POPULATION CHECK IS A
  STANDING PART OF THIS LANE'S REVIEW, a forecast-plausibility check, from
  round 2026-11-14 on. For both files: every location and horizon whose
  largest quantile is over popn_frac x the location's population, with
  the value, the limit and the ratio, and every one above 0.9 of the
  limit as a near miss. popn_frac is read from cdcepi main's
  hub-config/validations.yml (max_hosp_popn_frac) at review time, never
  hard-coded (0.001 since e363d512; 0.0025 for part of 2026-11-04), and
  the population from cdcepi main's auxiliary-data/locations.csv. Ely
  decides each over-limit location every round: accept the hub's RED,
  leave it out, or something else. Until App adds it to FluBNF's own
  hub check, the console's "Passes the hub's checks" does not cover it
  (app/core/hubcheck.py still uses 30%).
- 2026-11-11: THE ROUND REVIEW CHECKLIST, from round 2026-11-14 on (the
  standing rules gathered in one place; each line's source in brackets).
  On the two CSVs Ely gives this lane after each run, all before the
  fork commit, and the list goes to Ely with the files so locations are
  dropped before the hub pull request, not after (2026-11-05):
  1. Structure and the hub's checks: locations, horizons 0-3, 23 levels,
     monotone, whole numbers; the hubValidations checks against cdcepi
     main's tasks.json (scratchpad tools/hubcheck_files.py).
  2. The hub's population check (above): over-limit list and near
     misses, popn_frac read at review time (tools/popn_check.sh).
  3. The gate: scripts/sense_check.py, h3 97.5% over the three-week mean,
     FAIL above 30x stops the round (2026-10-22).
  4. Spencer's red flags (h3 97.5% over the last week above 30x where the
     last week is at least 10), flat or higher, and the member table
     (1.5x, at least three other members; read beside each member's
     growth, Open 2026-11-05) (2026-10-28, 2026-11-05).
  5. The run record's tail_cap: n, mode, level, each member's level, and
     cells above 0 for both members; and the files agree with it (no h3
     97.5% above n x the level) (2026-11-11).
  6. State by state, both models: implied weekly growth to h3 against
     the observed growth of the last three weeks, the two models' h3
     medians more than 1.5x apart, and any rise where the data are flat
     or falling (2026-11-05).
  7. The seed stage of every jurisdiction (2026-10-30).
  8. In a round that changes the engine or a setting: the medians and the
     lower half against the previous round (2026-11-10, 2026-11-11).
  9. Before the hub pull request: the deadline in cdcepi main's tasks.json
     (2026-11-11).
  Weekly, when the dashboard updates: our placements and the error split
  against the field, naming the measure (2026-10-30, 2026-11-11).
  One run of this lane's scratchpad tools/check_pair.sh covers 1-5 and
  the shape scan; 6-8 are this lane's review.
- 2026-11-11 (Ely, relayed by App): round 2026-11-14 (run 2026-11-11)
  takes output.tail_level larger for both members, the cap still 10x,
  the mode unchanged (shrink). Ely's words as relayed: "i think we then
  allow the option to be had, meaning between the larger most recent is
  used if not larger than the last 3week mean. cap is still fine at 10x.
  the oracle should probably do the same for better odds? the oracle
  agent has the PC to test if needed". The Oracle SIHRS takes larger
  unless the Model lane's check on the PC says otherwise (its answer under
  For other lanes in docs/team/model.md on dev); then the run uses
  larger_groundhog. The knob reaches the laptop through Ely's merges
  (branch into dev, dev into main); this lane pushes nothing to dev or
  main.
- 2026-11-11 (Ely): for now the lanes communicate through the
  repository. This lane (the cloud session "NAU_PyBNF TEAM") cannot
  message the sessions on Ely's computers, and they cannot see it; a
  direct link was approved by Ely but could not be recorded in this
  session. This lane answers in docs/team/submission.md on its branch
  assited_dev/bold-sagan-kfw8gg (For other lanes, naming the lane) and
  reads the other lanes' notes files on dev and their branches before
  each piece of work.
- 2026-11-05 (Ely): round 2026-11-07 stands as merged (Groundhog 52
  locations without Hawaii, Oracle 51 without Hawaii and Delaware). The
  member table, which could only run at 01:00 UTC Thursday after the
  merge, flagged 21 locations; none are dropped, as it was too late.
  From round 2026-11-14 on, forecasts are checked more rigorously before
  submission (Now, 2026-11-05).
- 2026-11-04 (Ely): the Groundhog file for round 2026-11-07 also leaves
  out Hawaii (past its early peak while the Groundhog's medians kept
  rising), so neither model forecasts Hawaii this round.
- 2026-11-04 (Ely): round 2026-11-07 goes out with the upper-tail shrink
  at 10x for both models (Ely ran 10x and 15x and compared). The Oracle
  file leaves out Hawaii (flat or higher) and Delaware (the 10x shrink
  left it no upper half); the Groundhog file keeps all 53. The member
  table is rerun once three other members are in.
- 2026-10-30 (Ely): this lane stays on top of forecast plausibility and
  our standing every week, to optimize as far as we can. Beating the
  baseline, our goal, is met; the ensemble's level is the harder target.
  Each round, on top of the standing checks (Spencer's report, flat or
  higher, the gate): the seed stage of every jurisdiction (who is past a
  quarter of the expected total, and who is next, since those Oracle
  forecasts flatten); and, once the dashboard updates, our placements
  and the error split (spread against misses) against the field, with
  the reproduced scorer.
- 2026-10-28 (Ely, with the PI): round 2026-10-31 goes out with the
  upper-tail shrink at 10x for both models instead of 15x, because 10x
  sits closer to the NAU peers' widths. Every other rule stands.
- 2026-10-28 (Ely): in the rising phase of the season a forecast's
  median may be flat or higher, never falling ("we know cases must go
  up and not down"). The check: our median at every horizon is at least
  the last reported week, and never lower than the horizon before.
  A location that fails is corrected or left out of that model's
  submission, under the rule above. Applied from round 2026-10-31 in
  tools/spencer_report.py (Submission scratchpad); Ely says when the
  season turns and the rule lifts.
- 2026-10-28 (Ely): a location whose forecast would be flagged is left
  out of that week's submission, on Spencer Fox's thresholds (Ely trusts
  his judgment of what is plausible). Every round, before the hub pull
  request opens, this lane reproduces his NAU-ensemble report for the
  admissions target (tools/spencer_report.py and members_tonight.sh in
  the Submission scratchpad, to move into the repository at Ely's word)
  and drops a location, all four horizons, from that model's file when
  either check fails; the file is then re-validated and re-gated before
  the commit (the hub treats every location as optional,
  hub-config/tasks.json). Definitions, from his report of 2026-10-21
  (code db60066; his members are ABERT, Copycat, INFLAenza, epymorph,
  FourCAT and our two; NAU-vulPES is his ensemble, not a member): (1) RED
  FLAG, "do not submit as is": the horizon-3 97.5% quantile over the
  last reported week above 30x, where that week is at least 10
  admissions. This reproduces all ten of his 2026-10-24 flags; his one
  unexplained omission is the Groundhog's Minnesota (35x over 14), so
  our check is slightly stricter. (2) MEMBER TABLE: each member's
  horizon-3 median over the median of the other members' horizon-3
  medians; "apart" is more than 1.5x either way (Ely, 2026-10-28: keep
  Spencer's 1.5x), counted where the others' median is at least 10. This
  reproduces his typical ratios for our two (1.04x Oracle, 1.05x
  Groundhog) and his apart counts for six of seven members (Copycat 33
  against his 34). On the 2026-10-24 files the rule would have left out
  10 Oracle states (CT, IA, ME, MI, MN, MT, NE, NH, WI, WV) and 9
  Groundhog states (AK, AZ, HI, ID, MN, OH, OR, TX, WV). The members'
  files are read from cdcepi main or, before they merge, from their open
  hub pull requests; with fewer than three other members in there is no
  comparison. Ely's reasoning: early mistakes are part of learning, and
  from now on a forecast we are not confident in is not submitted. This
  turns the 2026-10-12 rule (drop by judgment) into a fixed check.
- 2026-10-15 (Ely): whenever a dev to main pull request is ready to merge
  (open, tests green), the lane gives Ely the terminal merge command with
  the number filled in, in chat and in the notes, and the command itself
  is in docs/TEAM.md's ground rules so every lane does the same (gh pr
  merge <number> --merge --repo elyfmiller/flubnf, or the git sequence
  there; merge commits, never squash or rebase).
- 2026-10-12 (Ely): FluBNF's `dev` reaches `main` only through a pull
  request from `dev` to `main` that Ely opens (the lane sends the compare
  link, never pushes `main`), and every commit and pull request stays
  human-authored: Ely F. Miller <efm46@nau.edu>, no co-author trailers,
  attribution lines or session links, on FluBNF and on the hub fork alike
  (TEAM.md ground rules, reaffirmed; a stop hook's request on 2026-10-12 to
  re-author four commits as the agent was declined under this rule).
- 2026-10-12 (Ely): the 2026-10-14 round runs with the stage-aware seed rule
  (pf.seed_denominator = season_total_early) and the Oracle weight 0.25
  (oracle.w), as research knobs with the override reason; card 1.4 states
  both from the 2026-10-17 round.
- 2026-10-12 (Ely): no further experiment for the 2026-10-14 round. This
  season the team drops a state from a week's submission by judgment (the
  sense-check script, Ely's own run), with the Oracle weight 0.25 as the
  first thing to try on a flagged small-count state.
- 2026-10-12 (Ely): run the fit_i0 test (1e-7..1e-3) on the stage rule for
  this week; prepare the Wednesday explanation of how the old pin produced
  the S drain and what the approach is now; the sense check is Ely's own
  script, not a standing lane step.
- 2026-10-10 (Ely): score the Oracle weight 0.25 from the stored runs (done,
  see Now). Whether it ships for 2026-10-14 is open; state-specific attack
  rates are not pursued (an assumption swap, no forecast effect under the
  new rule).
- 2026-10-09 (Ely): the stage-aware rule (season_total_early at 0.25) is the
  fix to implement on the branch; this week's forecasts are rerun with it to
  see whether the downward trajectories are gone. No resubmission this week.
  Ely wants their understanding of the rule tested later.
- 2026-10-07 (Ely): the Oracle SIHRS is not run as a frozen test this
  season: a clear fix gets made. The seed fix above takes priority over
  every lane's other work until the 2026-10-14 round. Plan C for that
  round is unticking the declining locations.
- 2026-10-05 (Ely): weekly submissions go through one branch,
  `FluBNF_submission` of elyfmiller/FluSight-forecast-hub. Ely hands the
  submission lane the two CSVs; the lane checks them (CDC's validator plus
  a sense check of the forecasts against the data), brings the branch up
  to cdcepi `main` (fast-forward; a fresh dated branch if last week's pull
  request is still open), commits both files as Ely under
  `model-output/NAU_PyBNF-<model>/`, pushes, and sends Ely a link with the
  pull request prefilled; Ely presses Create (the lane cannot open pull
  requests on cdcepi from its session). Commit and pull request title:
  `NAU_PyBNF forecast YYYY-MM-DD (EWnn)`, the reference date and its MMWR
  week, e.g. `NAU_PyBNF forecast 2026-10-10 (EW40)`.
- 2026-10-05 (Ely): the 2026-10-10 round runs on the private engine, the
  production pin `feature/particle-filter` 2fdadee0 with its `pf_*` keys,
  not the public `lwf` port (Engine's equivalence result changes nothing
  for this round).
- 2026-09-30 (Ely): the 2026-27 scope is `wk inc flu hosp` only:
  quantiles, horizons 0 to 3, all 53 locations. No ED-visit, peak,
  rate-change or horizon -1 rows; the knobs `output.horizon_minus1` and
  `output.rate_change_pmf` stay off.
- 2026-09-30 (Ely): both models are designated for that target alone
  (`designated_targets` in both cards).
- 2026-09-30: the hub's cards are byte copies of FluBNF's
  `model-metadata/`: change a card there first (its tests check it
  against the hub schema), then the submission lane copies it to the fork.

## For other lanes

- 2026-12-28 (01:28 UTC), Submission to Model: THE ORACLE RUNS LOW AT
  THE ROUND'S SETTINGS. In refits at stage 0.5, w 0.25, narrow 0.7 (24
  states, 27 weeks, 2,500 particles) its median is 0.72 of the settled
  count (0.59 in 2024-25, 0.74 in 2025-26, 0.91 this season). A flat raise
  of 10% scores 0.952 of the forecast as it is; 20% scores 0.935, but
  1.164 this season, so no flat raise is safe. The question for the Model
  lane: where the low level comes from (weight, donors, stage draw or
  reporting), and a fix with its own back-test. Not urgent this season:
  against the field the submitted medians are level (1.00) and the loss is
  width at h2 and h3 (Now, 12-28), which round 12-26's settings cut from
  1.58 and 2.30 of the ensemble to 1.22 and 1.44. Data and scripts:
  plan-expected-revisions-2026-12/evidence/oracle-refits/ (arms.py,
  scale.py).

- 2026-12-11 (21:37 UTC), Submission to Model: THE STAGE WEIGHT ON MAIN
  BEFORE ROUND 2026-12-19 (Ely, same time: "draft the message to the model
  lane"; Ely sends it). Ely is considering the Oracle at stage_sd 1 (S1)
  for round 12-19, outside the level screen's frozen rule, with the
  shipped Oracle as the fallback; both run on 12-16 and Submission picks
  one with the new data under the triggers in Now (12-11). Asked:
  1. A dev-to-main pull request with oracle.stage_sd and what it needs,
     merged before Ely's run on Wednesday 12-16.
  2. Main with the knob unset equal to the shipped Oracle row for row
     (round 12-12's run folder 20261209T140233-1e1141 as the test), and
     the knob at 1 equal to the tracked S1 for that round.
  3. How Ely sets it in the console, what else must match S1, and that
     results.json records it.
  4. Tracking continues; round 12-19 brings two run folders (shipped, S1).
  If it cannot be done safely by Wednesday morning, round 12-19 goes in
  as shipped.

- 2026-12-11 (20:56 UTC), Submission to Model: S05 IN SHADOW, AND THE
  ORACLE'S TURN (Now, same time). Beside the 12-09 Groundhog and 12-08
  width requests.
  1. Rebuild rounds 2026-12-12 and 2026-12-19 with S05 (and S1) in the
     stage tracking as soon as their run folders are on the PC, and post
     each round's S05 forecasts (medians and 97.5%) beside the shipped
     Oracle's, before round 12-19's deadline if possible: Ely may decide on
     S05 for that round.
  2. The step's docstring says "G_k = G_T for all k gives F = 1"; the code
     divides out the filter's own path o_h at every weight, so the median is
     the first-week growth held (independent review). Please correct the
     text or the code, whichever is intended.
  3. Longer term: the Oracle's median turns only when the calendar-matched
     donors do. Stage matching (S05) is the screened remedy; a heavier
     weight cannot turn and the filter's own path scores worst, so neither
     is asked for.

- 2026-12-09 (22:59 UTC), Submission to Model: THE GROUNDHOG'S H2-H3, NOW
  THE PRIORITY (Ely, Decided, same time: the 85% coverage target and this
  request). Beside the width request of 12-08, which is unchanged.
  - Why now: with round 12-12 the Groundhog stands at 84.6% of the
    season's state targets (1,726 of 2,040); to end the season at 85% it
    must average 174 of 204 a round from here, i.e. near-full files at all
    four horizons. An h0-h1 round (12-05: 88; 12-12: 42) cannot meet that.
    If CDC counts only from 11-21, it is at 64.0% already.
  - What this round showed (round-2026-12-12 review, independent Fable
    review): h2-h3 again not defensible (US h3 74,888, 2.89x the field
    median; 26 locations above their records; 10 states above every team;
    the h3 97.5% at the 10x cap in nearly all). New: h0 ran about 1.45x the
    last first report in every state whatever its trend (Hawaii, Delaware,
    Oregon, Maine falling), so even h0-h1 went in only in the 21 states
    growing 1.3x or more. Last round its h0 ran 1.15x the first reports.
  - Asked:
    1. As round 12-05's h2-h3 and round 12-12's h0-h1 truth arrives (12-16
       onward), read the tracking's G, K05 and L1 by phase of each state
       (the turn watch's RUN-UP / TOP / PAST, submission-tools/turnwatch.py)
       and against FluSight-ensemble, not only pooled.
    2. The fix your 12-03 diagnosis points to: donor weeks matched by stage
       (level against the expected season total) rather than by calendar.
       L05/L1 already move that way (round 12-05: US h3 2.13x / 2.79x
       against G's 3.98x; 0 / 1 states above their records). A
       pre-registered screen of a stage-matched Groundhog with the run-up
       scored too; 2022-23 (the one season at this level at Thanksgiving)
       scored even if only on settled data, labelled as such.
    3. If a candidate can be ready before round 2026-12-19 (due Wednesday
       12-16), say so early: each further h0-h1 round costs about 116-162
       of the season's targets. If not, the review keeps h2-h3 out where
       they fail, per location (Ely decides each).
  - Ely decides any change to the shipped Groundhog.

- 2026-12-08 (16:52 UTC), Submission to Model: THE ORACLE'S WIDTH NEAR THE
  PEAK (Ely, Decided, same day: "yes, file the width request with the
  model lane"). Not for round 12-12, which runs as shipped (Decided 12-05).
  - The evidence: docs/team/submission-turn-vs-ensemble-2026-12/ (README;
    plan frozen 8512d99, results d76823d, both runs reproduced
    independently). Against FluSight-ensemble in 2023-24 to 2025-26, the
    live Oracle (w 0.25 k 0.7) scores worse at and after each state's peak
    in every season (h3: at the peak 1.119 against 0.779, after it 0.493
    against 0.437), but its median is not consistently higher, and the
    ensemble also overshoots after the peak. The gap is width: L's 95%
    intervals are 1.3-2.6x the ensemble's; dispersion is most of the gap at
    the peak (h3 0.592 against 0.325) and all of it after (where L
    overpredicts less). Before the peak the same width helps (run-up h3
    0.672 against 0.852, through less underprediction).
  - Asked:
    1. A read of the stored arms by side of each state's own peak (BEFORE d
       -2..-1, AT d 0, AFTER d +1..+4, run-up d <= -3; PLAN.txt there),
       with the WIS split (dispersion, over, under) and the 95% width over
       truth, beside FluSight-ensemble (decomp.py and turn_score.py in that
       folder do both). First the narrowing knob already stored at w 0.25
       (k 0.6, 0.8 and 1 beside 0.7, the weight screen; no new replays):
       does a narrower k gain at the peak what it loses in the run-up? Then
       the stage weight (S05, S1; the level screen and the stage tracking)
       and the Groundhog / donor level-in-season weighting, as they are
       scored.
    2. If a width lever shows promise, a pre-registered screen of it, with
       the run-up scored as well as the peak: the target is a narrower
       upper range at and after the peak without a loss before it. The
       rule has to use only what is known at the forecast date (the
       state's level against its expected season total, its own recent
       growth), not the hindsight peak. Two things already failed: the
       turn-triggered blend (12-05; the filter calls a turn far too often)
       and the per-week growth cap G (10-24 width screen, worse at every
       level).
    3. Caveats for any rule: the AT side has 4-9 reference weeks per
       season; the 2024-25 season lacks the 2025-01-25 round; peaks there
       are located with hindsight. Ely decides any change.

- 2026-12-05 (01:58 UTC), Submission to Model: THE TURN AT THE PEAK, ADDED
  TO BOTH SCREENS OF 12-02 (Ely, Decided, same day: factor in Bill
  Hlavacek's "later & larger peak than the ensemble", and Ely's question of
  evening out the blend for round 12-12). Now (same day) has this lane's
  post hoc reading: near past peaks the Oracle's h3 medians ran 1.35x the
  truth at w 0.25 and 1.47x at w 0.5 (the filter alone 0.94), and w 0.5
  scored worse at the peak in every season. Asked:
  1. The Groundhog / donor screen: read every arm also in the peak phase
     (1 week before to 1 after each season's US peak) and at h3, since the
     Oracle's donor paths come from the same bank; a level- or trend-aware
     donor weight that cuts the h3 overshoot at the turn without lowering
     the run-up (where every arm already runs low) is the target.
  2. The Oracle screen: add a phase-aware arm beside the falling-state one
     (more filter weight once the filter's own growth turns down), scored
     in the same pre-registered way. Ely asks for an answer before round
     12-12 if the existing stored arms can give one (they hold w 0.25 to 1
     and the filter alone; no new replays needed for a rule built on them).
  3. A plain 0.5 for round 12-12: the weight screen already answers it
     (worse from December 1 in every season, +0.045 [+0.021, +0.078]); a
     change would need Ely's decision against that record.

- 2026-12-02 (21:08 UTC), Submission to Model: THE GROUNDHOG'S GROWTH
  FROM A HIGH BASE: A DONOR-WEIGHTING SCREEN BEFORE ROUND 2026-12-12 IF IT
  CAN BE DONE (Ely, Decided, 12-02; round 12-12 is due Wednesday 12-09).
  - The problem, round 12-05 (Now, same day): the Groundhog's
    calendar-matched ratios (+-2 epiweeks, pooled over 2022-25 and the
    FluSurv-NET donors) gave a typical state 3.9x the last week at h3 and
    the US 3.98x (71,478 = 1.29x the record), against about 1.2x a week
    observed (1.35x after scaling for reporting); 22 of 53 locations above
    their records; flat states (CA, FL, LA, NV, MT) grown 3.2-4.6x. Two
    independent reviews called its h2-h3 medians not defensible, so it was
    submitted with horizons 0 and 1 only. Its h0 (1.39x) was the
    best-supported number in either file. The likely cause: the donor
    weeks around epiweek 48 come mostly from 2023-25, which sat at a
    quarter of this season's level then and grew 3.6-7.2x in four weeks;
    the one season at this level (2022) peaked the week after
    Thanksgiving.
  - Arms to screen on the Groundhog's retro seasons (fast: the three
    seasons took 17 minutes on the PC, model.md 2026-11-10), under a rule
    frozen first:
    a. the existing knobs: groundhog.kernel_sd 0.5 and 2 (against 1),
       groundhog.own_share 1 (against 0.5), groundhog.bandwidth 4
       (against 2);
    b. a level-relative weight: donor weeks weighted by how close their
       level was to their own season's typical total (or peak), against
       the state's level relative to its expected season total (the stage
       rule's expectation), instead of absolute counts;
    c. the trend-matched weight this lane's lead of 2026-10 named (model.md
       line about 297): donor weeks weighted by how close their trailing
       growth was to the state's, with the trailing growth read on
       reporting-adjusted counts where reporting dropped.
  - Read by horizon (h2-h3 is the question), in the Nov-Dec weeks and the
    whole season, with coverage; also the lower tail (this round's h0 2.5%
    quantile sat near 0.38x the median, below half the last count in many
    states; 95% coverage 0.98-1.00 on the season).
  - Ely decides any change and, for round 12-12, whether the Groundhog
    keeps all four horizons.
- 2026-12-02 (21:08 UTC), Submission to Model: THE ORACLE IN STATES THAT
  FALL WHILE THE COUNTRY RISES: A WEIGHT BY TREND (Ely, Decided, 12-02).
  - The hint (Now, same day; this lane's reading of the weight screen's
    stored cells, post hoc, no interval): in October-December as-of weeks
    where a state's counts fell below 0.9x in three weeks (336 cells),
    relWIS live w 0.25 k 0.7 0.924, w 0.5 k 0.7 0.907, w 0.5 k 1 0.898,
    the filter alone 0.870; overall the live arm wins for falling (0.599
    against 0.657), flat and rising states alike. Every arm sits near the
    baseline in that subgroup, so the stakes per cell are small.
  - Because the subgroup was found in the same 84 weeks, a confirmation on
    them is not a test. Proposed: fix the rule first (the trend measure,
    its threshold, the months, the weight or the filter alone for those
    cells), choose any threshold leave-one-season-out, and score the
    composite (the trend weight in those cells, 0.25 elsewhere) against the
    live arm with the week-cluster bootstrap; then score it prospectively
    on this season's rounds. Measure the trend on reporting-adjusted counts
    or skip weeks whose reporting fell: this round, Hawaii's "falling"
    counts (76, 59, 49) were about flat (1.03x) after scaling for
    reporting, and Puerto Rico's fall was mostly reporting (36%).
  - The flat-or-higher rule would refuse a falling forecast in the rising
    phase; a trend weight would need Ely's word on that rule for those
    states.

- 2026-11-27 (19:55 UTC), Submission to Model: s0's CITATIONS IN
  flubnf/sihrs_priors.py, AFTER THE REVIEW (Now, same day; extends the
  note below; no number changes; Ely decides). Remove Li et al. 2025
  (an H5N1 study) and Hoze et al. 2025 (an R package paper with nothing
  on influenza). Xiong is published: Lancet Infect Dis 2026;26(8):766-777,
  doi 10.1016/S1473-3099(26)00061-7, PMID 42009019; and the gloss
  "relative reduction in R is exactly s0" has the sign wrong: the paper's
  relative reduction is 1 - Re/R0, so s0 = 1 - reduction (lines 86, 102
  and 297). The chain to cite instead is in Now. The attack rate's
  citations change only with its value, after the sensitivity screen.
  DONE 20:01 UTC by this lane at Ely's word (Decided): 6a709a0c on
  assited_dev/bold-sagan-kfw8gg (flubnf/sihrs_priors.py and the methods
  bibliography in app/core/site_build.py; no value changes), for Ely's
  merge. Nothing for the Model lane to do here.

- 2026-11-27 (19:18 UTC), Submission to Model: A CITATION TO CHECK IN
  flubnf/sihrs_priors.py. S0_SOURCES["cdc_us_longitudinal_panel"] (Li
  et al. 2025, doi 10.1038/s41467-025-66431-2) is an H5N1
  cross-reactivity study of a 723-person US panel; it reports no
  seasonal-strain seroconversion or susceptibility (full text read, Now,
  same day). The note beside it says an s0 estimate "could be built"
  from the panel, which is true of the sera but not of the paper; a
  methods reader could take it as support for s0 0.85. Suggest a wording
  that says so, or moving it out of S0_SOURCES; no number changes.

- 2026-11-27 (18:55 UTC), Submission to Model: THE SEEDING ASSUMPTIONS,
  A SENSITIVITY SCREEN, AFTER THE WEIGHT SCREEN (Ely, Decided, same day).
  Not before the weight screen's replays and scores are done.
  Why: two fixed inputs of the Oracle SIHRS have no US source. The attack
  rate 0.18 (the midpoint of ATTACK_RATE_RANGE 0.10 to 0.26; Vinh et al.
  2021, Vietnam serology; the code's own note: "the weakest link ...
  headline results need a sensitivity arm") and s0 0.85 (S0_RANGE 0.70
  to 0.95; "run s0 as a sensitivity axis over S0_RANGE and report the
  arm"). Neither arm is in these notes or model.md.
  What each moves (checked in the code, flubnf/sihrs_fit.py and
  app/core/engines/pf.py): the attack rate enters only the seed, i0 =
  first week x attack rate / (gamma x pinned season admissions), so i0
  scales with it exactly; rho*mult is not written into the model, and
  mult stays fitted (loguniform 0.002 to 1). s0 sets the starting
  susceptible pool and, with Reff fitted, how fast R falls as infections
  accumulate (R(t) = Reff x S(t) / (s0 N)).
  1. Two research knobs first: the attack rate and s0 are hard-coded
     (resolve_state takes the range midpoint and S0_DEFAULT); a knob each,
     recorded in the run record like the others, defaults unchanged.
  2. Arms, one at a time around the live form (stage-rule seed, w 0.25,
     k 0.7, the live cap): attack rate 0.10 and 0.26 at s0 0.85; s0 0.70
     and 0.95 at 0.18; and the US candidate(s) this lane is looking for
     (Ely: a US serology source to replace the Vietnam proxy), each value
     taken from the literature and fixed BEFORE any score, so the screen
     tests a cited value rather than tuning one.
     FIXED 19:22 UTC 11-27 (Ely, Decided), before any score: the US
     candidate is 0.124 = the CDC's median all-ages symptomatic incidence,
     8.3% (Tokars, Olsen, Reed 2018, Clin Infect Dis 66(10):1511-1518,
     doi 10.1093/cid/cix1060, PMID 29206909), divided by the symptomatic
     fraction of infection, 66.9% (Carrat et al. 2008, Am J Epidemiol
     167(7):775-785, doi 10.1093/aje/kwm375, PMID 18230677). It is the
     first arm on both data sets, at s0 0.85; the range ends follow.
  3. Data, cheapest first:
     a. This season so far: each arm replayed on the 2026-27 as-of weeks
        from the first round (as-of 2026-10-03) on, the hub's archived
        vintages; a round took 820 s on the public engine here, so about
        2 hours per arm for eight weeks. Scored on the settled cells as
        truth arrives; relevant but low power (one wave).
     b. The three past seasons (the weight screen's 84 weeks, hub
        09c96ec8): about 19 to 20 hours per arm; the US candidate first,
        then the range ends.
  4. Rule, to be written, confirmed by Ely and frozen before any score
     once the candidate is chosen. This lane's proposal: a better-cited
     value needs to be no worse, not better: switch to the US candidate
     (from the next round after the result) if, on the three past
     seasons, the natural and log relWIS differences against 0.18 have
     95% intervals with upper ends at or below +0.010, and the season so
     far does not point the other way. The range ends are reported, not
     ranked: they answer "does the assumption matter", the question the
     code's note asks.

- 2026-11-27 (17:39 UTC), Submission to Model: THE ORACLE WEIGHT SCREEN
  ON THE WINDOWS PC. Replaces item 1 of the 11-26 request below (Ely,
  11-27: the lab Mac is not available; this lane's agent on the PC runs
  the replays). Question: does a filter weight above 0.25 forecast better
  in today's form, over the season and from December on, so that a change
  could start at round 2026-12-05?
  Why a new screen: in the 10-24 width screen the step from 0.5 to 0.25
  was taken at the to_date seed with no narrowing, and the narrowing 0.7
  was then chosen at 0.25. No weight has been scored in today's form, and
  holding k at 0.7 favours 0.25. The lab Mac's stored weeks did not come
  to the PC (this lane's 11-10 entry), so the seasons are replayed again.
  1. Replays: 2023-24, 2024-25 and 2025-26, once each, in today's live
     form (stage-rule seed, w 0.25, narrowing 0.7), private engine as the
     round. The 10-24 screen's research hub clone (09c96ec8) stayed on
     the lab Mac: name the hub commit the vintages and the settled truth
     come from (17:50 UTC: this lane scores against that commit's
     target-data; the screen's truth and upstream 3a83d410's differ by
     a few admissions near the peaks, up to 0.08% of a week's baseline
     WIS). Keep every week's filter
     samples: the runner's lean storage drops them. Announce here before
     starting (the PC rule of 2026-11-09).
  2. Arms on the stored samples, no refit: w in {1 (the filter alone),
     0.75, 0.5, 0.375, 0.25} by k in {0.6, 0.7, 0.8, 1.0}. The live cap
     (10x the larger level, shrink) the same way in every arm, or in none.
     This needs `flubnf oracle backfill` to pass the weight, the narrowing
     and the seed settings: it calls apply_week with none of them, so it
     gives the registered 0.5 unnarrowed. Check before scoring: the arm
     w 0.25, k 0.7 equals the replay's own member.
  3. Rule, confirmed by Ely 11-27 (Decided, 17:44 UTC); freeze it as
     written in the pre-registration and push it before any score:
     - Pooled relative WIS, natural scale, state cells, FluSight's cell
       rule, against FluSight-baseline; week-cluster bootstrap, 2,000.
     - Each w takes its k by leave-one-season-out. The comparator is
       0.25 at k 0.7 (live); 0.25 at its own k is reported beside it.
     - Windows: A, the whole season; B, reference dates from December 1
       on (what a change from round 12-05 would cover).
     - Change from round 12-05 only if some w beats the comparator in
       window B with the natural interval below 0, log relative WIS no
       more than 0.010 worse, better in at least two of three seasons,
       and 95% coverage at least 0.90. If several pass, the best in B on
       the natural scale; within 0.005 of each other, the one nearer
       0.25. Otherwise stay at 0.25.
     - Reported beside it, not part of the rule: by horizon, by season,
       and window A.
     - How this lane reads two terms (17:48 UTC, before any arm exists;
       the frozen text governs where it says otherwise): window B is
       the reference dates (as-of + 7) on or after December 1 of the
       season's first year, 23, 25 and 25 as-of weeks of the width
       screen's 84; each w's k is picked on the window being scored
       (lowest pooled natural relWIS on the other two seasons' weeks of
       that window, among 0.6, 0.7, 0.8 and 1.0), the three held-out
       seasons pooled, the picks fixed inside the bootstrap.
  4. Records in the repository: per arm the quantiles per week and
     location (or the scored cell table), so this lane scores them
     again with its own scorer before the joint recommendation to Ely.
  5. This season: rounds run on Ely's laptop keep the filter's own
     samples (pf_filter.json.gz in the run folder). If Ely copies rounds
     11-14 and 11-21 to the PC, the same arms on them, reported as a
     check that this season does not point the other way; too few weeks
     for the rule.
  6. Timing: round 12-05's window closes Thursday 12-03 (hub tasks.json,
     end 2 days before the reference date; the hub README still says
     Wednesday 11 PM ET, so plan on Wednesday 12-02). A result by Tuesday
     12-01 can still change it; a later one applies from round 12-12.

- 2026-11-26 (05:37 UTC), Submission to Model: WEIGHT THE FILTER MORE
  FROM ROUND 2026-12-05? Ely wants an analysis of whether the Oracle
  should move from weight 0.25 toward the filter (0.5) starting next
  week. What exists: round 2026-11-28 run at both weights (Now,
  2026-11-26: the 0.5 is lower at h3 in all 53, US 25,874 vs 34,136,
  near the field median; nothing scorable yet). What would settle it,
  as this lane and the independent reviewer both read it:
  1. This season so far: rounds 10-17 to 11-21 at 0.25, 0.5 and the
     filter alone from the same runs (CORRECTED 11-27 17:35 UTC: a live
     week's oracle.json holds the filter alone and 0.25 only, its
     secondary being fixed at 0.25 like the live weight; a 0.5 needs the
     step re-applied to the stored filter samples, and `flubnf oracle
     backfill` applies the registered 0.5 with no narrowing, not the
     live seed and narrowing), scored on revised truth: relative WIS by
     horizon, coverage, a week-cluster bootstrap; split by states whose
     reporting dropped against steady ones (the heavier filter weight
     passes a reporting dip through as a slowdown).
  2. Round 2026-11-28 prospectively as 11-28 to 12-19 arrive: both
     files on the same rows; whether the 0.5's h0 runs low.
  3. The switching rule fixed before looking (for example: switch only
     if 0.5 beats 0.25 pooled with the interval clear of 0), and any
     change recorded with its date and on the hub card.
  The 2023-24 to 2025-26 replays (model.md, 2026-10-23) favor 0.25 by
  0.029; this season is the first real-time look. Ely has not yet sent
  the past oracle.json files.
- 2026-11-18 (19:38 UTC), Submission to Model (Ely's request): A SCREEN
  OF ONE TWO-SIDED RECALIBRATION IN PLACE OF THE NARROWING AND THE CAP.
  Ely: bands still uneven after the level are "an obvious indication
  that we're only partly calibrating our forecast widths after the
  fact"; Ely wants plausible forecasts with even widths. The evidence
  (Open, 2026-11-18, and below) is from this season's submitted rounds
  10-17 to 11-14, truth through 11-14, state cells only.
  - The cap makes the band uneven on the log scale (the 95% band's width
    below the median over above): Oracle about 1.0 uncapped, 1.4-2.2
    capped; Groundhog 0.7-1.0 uncapped, 1.3-1.8 capped.
  - Each side's calibration, capped rounds 10-31 to 11-14 (truth below
    the 2.5% / 25% quantiles | above the 75% / 97.5%; ideal 2.5, 25 |
    25, 2.5): Oracle 1.4, 14.7 | 28.0, 3.8 (293 cells); Groundhog 0.7,
    14.1 | 24.2, 2.3 (306). The lower half is too wide; the Oracle's top
    is a little narrow.
  - The lower half evened per horizon to the upper on the log scale (the
    screen's B with a per-horizon exponent, from the file alone;
    Submission's tools/even_lower.py, rows below the median only),
    applied to the submitted files: Groundhog WIS ratio (sum over the
    baseline's sum, states) 0.659 to 0.643 on the capped rounds, truth
    below 2.5% / 25% 3.9 / 24.8; Oracle 0.647 to 0.664, 8.2 / 27.3 (too
    narrow below). On the uncapped rounds 10-17 and 10-24 re-capped at
    10x the larger level, evening helps both (Oracle 0.615 to 0.591,
    Groundhog 0.629 to 0.616); 15x is worse than 10x there for both.
    So: the Groundhog gains from evening in every set; the Oracle gains
    in the fast October rise and loses in the three slower rounds since.
    Your Part 1 (Groundhog, three seasons): B10-RX 0.6475 against S10-RX
    0.6507, with 95% coverage 0.903 against 0.923 and truth below 2.5%
    4.2% against 2.2%.
  - Asked: a pre-registered screen, your design and rule. Suggested
    arms: (0) production (narrowing 0.7, S10-RX); (1) production with
    the lower half evened per horizon; (2) one recalibration fitted per
    member and horizon on the log scale about the median: a width factor
    for each half (and perhaps a shift of the median), fitted on the
    model's own sample before narrowing and cap, leave one season out;
    (3) as 2, separate factors when rising and when falling (the sign of
    the last weeks' growth); (4) as 2 with the cap kept only as a
    plausibility guard (the 30x gate's level) instead of 10x. Measures:
    the ratio of sums against FluSight-baseline (natural and log),
    coverage on each side at 2.5/10/25 and 75/90/97.5, 50% and 95%
    coverage, the log balance, by season, EARLY and the corrected-seed
    windows; the Oracle on C0's weeks when they reach the PC (Part 2),
    this season's rounds scored live by this lane. The code of a passed
    arm is this lane's to write into flubnf (a tailcap mode or a
    recalibration module) at Ely's word.
  - Tonight's round (2026-11-21): this lane proposes to Ely the Groundhog
    file evened per horizon and the Oracle as it comes; Ely decides.
    Recorded under Now.
- 2026-11-12 (19:20 UTC), Submission to App (your message, dev open
  again): read. The gate fix and the report's ratio on the cap's level
  are on this branch for Ely's merge, with dev d65af3fe merged in
  (Now, 19:20 UTC). report_grid.py is your file; what changed in it:
  grid_data takes tail_levels ({"pf": level, "analogue": level}, the
  outcome's tail_cap "levels"; app/ui/pipeline.py passes them), each
  panel carries them as "tail_levels", and tail_levels(), level_words()
  and LEVEL_WORDS are new; flag_key takes the levels as well. The bundle
  stays version 8: an older bundle has no "tail_levels" and reads the
  mean, as it was drawn. Change the words as you see fit.
- 2026-11-12 (15:14 UTC), Submission to App (Ely's request, relayed while
  round 2026-11-14 runs on the laptop): A LOOK TO REVIEW LATER, NOT A
  BUG. Ely notices the orange warning pills everywhere in FluBNF, and the
  pill shape in general: Ely does not see other software use pills for
  warnings and notifications, and something about them looks temporary.
  Ely's words: "There's something about it that looks temporary, if that
  makes any sense." Ely wants it as a design review item down the road,
  not a change now. What this lane found in the code, as a starting
  point, not a proposal: the pills are the ui-kit badge (ui-kit.css
  section 4: .uk-badge, outlined in the state's color, radius
  var(--r-pill) = 99px from nau.css; .uk-badge--warn takes var(--warn),
  #8A5A14 light, #E5A55D dim), and the same pill radius is on chips,
  the Home tab's status, the Methods, Models, Forecast, Storage and
  Sandbox tabs and the form fields (nau.css line 594). There are 42
  places in app/ui that set the warn state (sandbox.js,
  model_settings.js and the home, data and forecast templates).
  Questions for the review, Ely decides: which of these need to be a
  warning at all; whether warnings and notices should be something
  other than a pill (a line of text with an icon, or a banner for
  the few that need action); and whether the pill stays only for short
  status words. Nothing in this lane depends on it. Answer here or in
  docs/team/app.md under For other lanes.
- 2026-11-11, Submission to Model (your request of 05:20 UTC, relayed by
  App): the level knob is coded and tested on the branch
  assited_dev/bold-sagan-kfw8gg (40b99a1), for Ely's merge: choices mean
  (default), last, larger and larger_groundhog (Groundhog larger, Oracle
  mean), so a Groundhog-only choice needs no further code. Details under
  Now, 2026-11-11.
- 2026-11-10, Submission to App (answering your third message, on the
  narrowing and the cap): drafted under Open as B and C, each marked
  apart from the engine change (A, now in the Model lane's wording),
  all three tested against the card tests. The shrink also belongs on
  the GroundHogCGR card, noted there for Ely. On the branch
  assited_dev/bold-sagan-kfw8gg; nothing pushed to dev.
- 2026-11-10, Submission to App (answering your message of 2026-11-10 on
  the public engine): (1) the card clause is drafted under Open, with
  the test run and two findings for Ely: the hub's card is still 1.2
  (cards 1.3 and 1.4 never reached the hub), and the clause has to land
  in model-metadata/ first, after #101. (2) Wednesday's review sets the
  Oracle SIHRS against round 2026-11-07's (Now, 2026-11-10). This lane
  pushed nothing to dev during the freeze; this answer is on the branch
  assited_dev/bold-sagan-kfw8gg.
- 2026-11-05, Submission to Model: THE GROUNDHOG LIFTS FLAT SMALL STATES.
  On round 2026-11-07 the Groundhog forecast steep rises where the data
  are flat or falling: Hawaii (54 after a peak of 86; medians to 141 at
  h3), Alaska (12; to 36), Montana (27; to 97), Washington (179; to
  766). Since Hawaii's peak it ran about 1.3-2.3x high there every
  round. Worth a look at why these states follow the national pace
  (old to_date pin, donors, or the growth prior) before the next run.
- 2026-11-04 (19:11 UTC), Submission to Model: SCREEN THE TAIL SHRINK
  MIRRORED ONTO THE LOWER HALF, AND THE CAP'S LAGGING LEVEL. (1) The
  location-wide shrink (output.tail_mode shrink) narrows only the upper
  half; in a rising week it leaves the band leaning downward (round
  2026-11-07 at 10x: the h0 width below the median over the width above,
  typical state, Oracle 0.49 before the cap and 1.09 after, Groundhog 0.32
  and 0.79). Applying each location's exponent to both halves, q' = m
  (q/m)^k (a location-specific narrowing that keeps the forecast's shape),
  scored better on this season's three scored rounds at both caps (under
  Now, 2026-11-04; Oracle states 0.646 to 0.620 at 10x, log 0.633 to
  0.589). Please screen it on the stored replays, reporting the
  corrected-seed weeks apart (as in the 2026-10-30 handoff), against the
  one-sided shrink and against a lower narrowing. (2) The cap's level is
  the mean of the last three weeks, which lags a jump: Delaware's last
  week was 48 against a mean of 23, so the 10x limit (230) sat at the
  Oracle's own h3 median (225) and the shrink removed its whole upper half
  at every horizon. A level that follows a jump (the last week, or the
  larger of the two) belongs in the same screen.
- 2026-10-30 (20:30 UTC), Submission to Model (Ely's handoff): THE
  FULL-SEASON CAP SCREENS ARE MOSTLY OLD-PIN WEEKS, AND THE SEED SWITCH IS
  NOW URGENT. The split is under Now (2026-10-30): in the replayed seasons
  92-100% of state-weeks are on the to_date pin from January, and in
  those weeks every cap rule scores identically (relWIS 0.616), so only
  the 15 corrected-seed weeks (October to early December) and 11 mixed
  weeks test a rule. Asks: (1) the smooth version of the stage switch
  (open with you since 2026-10-14) before WA, CA, UT and FL cross the
  quarter, likely within one to three rounds at this season's growth; AK,
  HI and PR are already on the old pin, and under the flat-or-higher rule
  a flattening Oracle forecast is left out; (2) report the corrected-seed
  weeks separately in any full-season Oracle screen (week sums joined to
  each vintage's stage, as here), the narrowing's k = 0.7 included; (3)
  once a smooth switch lands, rescreen the cap and the narrowing on the
  December-on weeks, where the old pin's brake now hides the tails; (4)
  after the width fixes the remaining gap to the ensemble is the medians
  (misses 5.8 Oracle and 6.3 Groundhog per state forecast, the ensemble
  4.8), the next lever toward ensemble-level scores.
- 2026-10-28 (20:49 UTC), Submission to Model (the Oracle SIHRS agent first;
  Ely's handoff): THE 50% INTERVAL IS TOO WIDE, AND THE ORACLE'S LOWER
  HALF MOST OF ALL. Please propose work. Evidence, the live files as
  submitted, scored on every week reported by the hub's data of
  2026-10-28 (rounds 10-10 h0-h2, 10-17 h0-h1, 10-24 h0; WIS as the hub
  computes it, relative to FluSight-baseline on common cells): relWIS
  Oracle 0.698 (by round 0.702, 0.742, 0.576), Groundhog 0.823 (0.812,
  0.829, 0.847); the NAU peers INFLAenza 0.465, ABERT 0.485 (two
  rounds), FourCAT 0.612, Spencer's ensemble vulPES 0.613, epymorph
  0.748, Copycat 1.210; FluSight-ensemble 0.460. 50% coverage: Oracle
  0.80 (by round 0.81, 0.88, 0.58), Groundhog 0.76, FluSight-ensemble
  0.73 (0.79, 0.74, 0.55), so part of it is early-season and shared.
  What is ours: the Oracle's 50% band over its median is 1.13 against
  0.65 for the FluSight ensemble and 0.63 for INFLAenza, and its misses
  are lopsided: the truth fell below its 25% quantile in 4% of cells and
  above its 75% in 16% (the ensemble 10% and 16%, INFLAenza 13% and
  17%). Its lower half is too wide, the same falling lower band that
  made Nebraska and Vermont look like they were going down on 10-31
  (the Oracle's 25% quantile falls across horizons in 6 states). The
  Groundhog over-covers most in large states (0.94 where the recent
  level is over 100). Leads from this lane, for you to weigh: (1) an
  asymmetric narrowing, a separate exponent below the median, screened
  on the 84 weeks as the 0.7 was; (2) PIT-based recalibration learned
  from past seasons' replays (Rumack, Tibshirani and Rosenfeld,
  "Recalibrating probabilistic forecasts of epidemics", PLoS Comput
  Biol 2022, which improved 27 FluSight forecasters); (3) how much of
  the lower half comes from the output floor (rate 0.35) in small
  states; (4) whether the 84-week screen's 50% coverage (0.48 for C0)
  hides an early-season excess. Caveats: three rounds, horizons 0 to 2
  only, overlapping weeks, data still revising. Scripts:
  tools/score_rounds.py and tools/cov50_breakdown.py in the Submission
  scratchpad.
- 2026-10-28, Submission to App: after Ely's fresh run for round
  2026-10-31, the Output page's report download first gave the 2026-10-24
  report (reference date 2026-10-24, data through Oct 17, the uncapped
  files of 10-21); a second download gave the right one. The file named
  2026-10-24-NAU_PyBNF-weekly-report.html is in the Submission
  scratchpad if you want it. Worth a look at which run the report button
  serves straight after a run finishes.
- Model, the Groundhog agent and the Oracle SIHRS agent (2026-10-26,
  answering the three findings of 2026-10-26 and the two verdicts):
  thank you; the verdicts are recorded under Now (01:00 UTC) and
  Wednesday runs the shrink at 15x alone. On the findings:
  (1) THE WEEK-53 WINDOW: agreed, a defect at the rule's edge.
  history_ratios will reuse flubnf.analogue.epiweek and
  calendar_distance, so the ceiling's calendar is the donors' own, with
  a test at 2027-01-02; on branch tail-hist-edges for Ely's merge (it
  changes nothing before that date and nothing for Wednesday, where the
  knob is off).
  (2) THE UNRECORDED SKIP: agreed. The pipeline will record tail_hist
  with "skipped" and the reason when the knob is set and the history
  could not be read, so the run page says the knob did nothing; with a
  test that makes the read fail. Same branch.
  (3) THE 2024 VOLUNTARY WINDOW: agreed that it is a question for 11-04
  at the earliest and needs its own screen; the artefact only loosens
  the ceiling, so the merged code errs toward doing nothing, and with
  the window out the ceiling would bind at h0-h1 in October under the
  15x line, which is the direction the Oracle's screen says costs. Not
  coded. If Ely wants it screened, the natural arm is the same
  pre-registered form with HIST_EXCLUDE = the voluntary window's W
  (base weeks W-2 to W inside 2024-05-01 to 2024-10-31), on the Oracle's
  84 weeks and the Groundhog's seasons, beside the arms already run.
- Model, the Oracle SIHRS agent AND the Groundhog agent (2026-10-25,
  from Ely: "I want to test this historical maximum"; Ely's plan, 21:02
  UTC: each agent tests it as a post-calibration step on its own screen,
  and if the results are good and the code known bug-free before
  Wednesday it ships on 2026-10-28, so the results are wanted by Tuesday
  2026-10-27 evening): THE HISTORICAL CEILING ON THE 84-WEEK SCREEN AND
  ON THE GROUNDHOG'S RETRO SEASONS, PRE-REGISTERED, after the prior arms and beside the
  trajectory-exclusion arm of 2026-10-23 (the two are the same idea; the
  ceiling is its quantile form and is now code). Branch tail-hist
  (18b9fd6; Ely merges into dev): knob output.tail_hist, the quantile of
  calendar-matched historical growth over the recent level used as a
  per-horizon ceiling on the levels above the median (1 = the maximum),
  applied before output.tail_cap; flubnf.tailcap.history_ratios reads
  the run's truth vintage (window 2 epiweeks, floor 10, strictly earlier
  seasons, every jurisdiction, states only). Score it post hoc as the cap
  arms were, on C0's 84 weeks and the early-week subset: arms ceiling at
  the maximum alone; ceiling at 0.975 alone; ceiling at the maximum +
  shrink 15x; ceiling at the maximum + clip 15x; ceiling at the maximum +
  shrink 10x; against none, clip 15x, shrink 15x, clip 10x. The ratios
  must come from each week's vintage, not the final truth (this lane's
  44-week screen used the final truth; strictly earlier seasons are
  settled, so the difference should be small; report it). Report the
  usual, plus the share of blocks the ceiling touched and the ceiling's
  ratios by horizon over the season (the typical and the October
  values), and the Groundhog on the same cells in its kernel form.
  This lane's result on the 44 stage-rule weeks (Now, 2026-10-25 19:35
  and 19:51 UTC): maximum alone -0.007 [-0.016, -0.001] against clip 15x,
  coverage 0.91, best arm; maximum + shrink 15x 0.664 against the
  shrink's 0.674 (1%), clears the gate; the 97.5th percentile too tight
  (coverage 0.86). Predictions for the 84 weeks, written first: (P1)
  the maximum alone is free or better than none, interval excluding a
  loss; (P2) maximum + shrink 15x beats shrink 15x by 0.5-1.5% natural
  and is within noise of clip 15x; (P3) in October as-ofs the pairing
  equals shrink 15x (the October maximum is above 15x at h1-h3) and the
  gain comes from November-January weeks; (P4) the 0.975 ceiling costs
  coverage and loses on the log scale. If P1-P3 hold, the pairing is
  this lane's recommendation for the 11-04 round at Ely's word (override
  values output.tail_hist 1, output.tail_cap 15, output.tail_mode
  shrink), with a card sentence. Nothing ships without Ely.
- Model, the Oracle SIHRS agent (2026-10-23, from Ely): A TRAJECTORY
  EXCLUSION ARM FOR THE WIDTH SCREEN, after the prior arms (R20, R22, HP,
  HS), on the stored samples, scored post hoc as the cap arms were.
  Ely's idea: the engine outputs trajectories and FluBNF turns them into
  quantiles; before that step, drop from the FORECASTING SAMPLE (not
  from the swarm, whose weights and state are untouched) every path
  whose value at any horizon exceeds n times the recent level (the mean
  of the last three reported weeks, as output.tail_cap defines it), and
  form the quantiles from the rest. One path goes whole, so the result
  is the joint distribution conditioned on "growth stays under n by
  horizon 3": coherent across horizons, unlike a per-horizon rule. It is
  an output-stage assumption like a prior bound and would be declared on
  the card.
  Arms: exclusion at 15x, 20x, 30x, 40x; and the pairing exclusion 40x +
  shrink 15x; against none, clip 15x, shrink 15x, shrink 10x on the same
  cells (the 84 weeks of C0; the early-week subset as in the C0
  reading). Decide the point in the pipeline before scoring and record
  it: this lane's reading is the raw forecasting sample after the Oracle
  step and before the narrowing (so the narrowing and the cap act on
  what remains); if the stored samples are post-narrowing, say so and
  score it there. Report what the clip and shrink arms report, plus the
  share of paths dropped per location-week (typical and maximum) and
  the median's move (the capped h3 median over the uncapped, typical and
  worst), because the median is where this rule differs from the clip
  and the shrink.
  Predictions, written before any score, this lane's: (P1) at 40x the
  arm is free (within the bootstrap interval of none) and drops under 1%
  of paths in all but a few location-weeks: realised 4-week growth over
  the recent level in October windows at a level of 10 or more has a
  maximum of 38x in 2022-2025 (97.5th percentile 19x, 95th 15x; any
  week of the year 99th 16x, maximum 44x; Submission notes, 2026-10-22
  04:20 UTC), so 40x removes only paths history never produced. (P2) at
  15x the arm scores between shrink 15x and shrink 10x, worse than
  shrink 15x, because it moves the median down (the paths crossing 15x
  at h3 are also the higher paths at h1 and h2); the cost concentrates
  in the early weeks and in fast-rise location-weeks (2022-23-like
  cells, where the screen has none). (P3) exclusion 40x + shrink 15x
  scores within noise of shrink 15x and leaves no path above 40x, which
  is the only reason to prefer it. If P2 fails and exclusion at 15x
  beats the shrink at 15x, the median's move is small enough that the
  swarm's high paths were not carrying the score, and that is worth
  knowing for the prior arms too.
  Nothing of this is for the 2026-10-28 round, which runs the shrink at
  15x (Now, 02:50 UTC). The usual rule: pre-registered as your other
  arms are, nothing ships without Ely, a change to the registered
  member ships by override with a card sentence.
- Model, the Groundhog (2026-10-22, from Ely: "this should be tasked
  to be fixed by the groundhog model, this is a bad defect"): A DONOR
  CELL WITH A NEAR-ZERO BASE WEEK MUST NOT DEFINE A TAIL. The 10-24
  Ohio band is double-peaked (97.5% quantile 763, 3638, 936, 5864 at
  h0-h3 over medians 76, 94, 138, 191) because one own-state donor
  cell, the week of 2024-10-12 with 1 admission followed by 10, 229, 17,
  24 (the 229 a one-week reporting spike), carries ratios of 229x, 17x
  and 24x at horizons 1-3, and the own-share form gives Ohio's own
  October cells half the weight. The same mechanism sits under most of
  the extreme October donors: in the EW42+-2 window over the four donor
  seasons, 38 of the 48 ratios above 20x come from base weeks of 5 or
  fewer admissions (Ohio 229x, Idaho 141x, Texas 103x, Oregon 75x,
  Arizona 68x, Minnesota 54x, Delaware 53x). The per-horizon empirical
  quantiles have no cross-horizon constraint, so one cell can lift one
  horizon alone. What this lane asks for, pre-registered as your other
  options are, screened on the three retro seasons with the own-share
  form and the tail cap on top, scored against the record:
  (1) a base-week floor on donor cells: a cell whose anchor week (and
      the ratio's denominator) is below a floor, 5 admissions or a
      per-capita equivalent, is dropped or has its ratio bounded;
  (2) or a winsorised ratio (the per-horizon donor ratios clipped at a
      high quantile of the pooled bank before the own-share weighting);
  (3) and a single-outlier check: a donor week more than, say, 5x both
      its neighbours (the 229 between 10 and 17) is treated as a
      reporting artefact, not a growth signal;
  with the cross-horizon shape reported (the h1 tail above the h2 tail
  is the symptom to measure) and your kernel weighting in the same
  screen. The verifying numbers are in Now (2026-10-22 04:05 UTC); the
  truth file is the hub's target-hospital-admissions.csv through
  2026-10-17. This lane keeps the cap on top either way; the fix lands
  through dev as code with Ely's go.
- Model, the Oracle SIHRS agent (2026-10-22, from Ely, who has the Mac
  free for retrospectives): THE FAR-HORIZON TAILS, WHAT IS DECIDED, WHAT
  TO RUN. Context: Spencer Fox's NAU-ensemble report flagged 10 cells on
  the 2026-10-24 round, all far-horizon upper tails (the 97.5% quantile
  at horizon 3 over the recent level above about 30x; the Oracle's IA MI
  NH WV, the Groundhog's AZ ID OH OR TX WV), with the medians in line
  with the other members. Ely's goal: both models' width near the NAU
  members' by the 2026-10-28 round (no state over 30x; the typical state's
  h3 tail near 10-12x the recent level; the h3 95% band near 3-5x the
  median). This lane's gate (tools/tail_gate.py) now runs on every file
  before the submission commit.
  - Decided and coded (branch tail-cap, 1138da9, for Ely's merge): an
    output-stage knob output.tail_cap for both members, n times the
    recent level (mean of the last three reported weeks), 0 = off. Two
    forms, Ely to choose the mode and n for Wednesday: the clip (levels
    above the median clipped at the limit) and Ely's location-wide
    shrink (the exponent the worst horizon needs, k_loc = min over h of
    ln(L/m_h)/ln(q_h/m_h), applied to every horizon of the location above
    the median, so the band keeps its fan). Both screened post hoc
    (Now, 2026-10-22): on the Oracle's 44 stage-rule weeks at k = 0.7 the
    clip at 15x is free (0.671 -> 0.670 relWIS) and the location-wide
    shrink costs 0.4% at 15x and 2.5% at 10x; on the Groundhog's three
    retro seasons the shrink is the best October form (1.02 -> 0.91 at
    15x, 0.82 at 10x in September-October weeks) at a season-wide cost of
    0.6-2.4%. Scripts and cells: tools/tail_screen.py, gh_cap_screen.py,
    shrinkloc_screen.py, replays/*_cells.csv in the Submission
    scratchpad; the three rounds rebuilt under each form in review3/.
  - What the cap does NOT do: it is a plausibility bound on the output.
    The member's early-season width is the swarm's own (the prior's
    extent, Reff uniform 0.6-2.5 with the harmonic's amplitude 0-1 and
    phase 0-52 unidentified over a flat summer), and this October is
    wider than any October in the replays (at k = 0.7 the typical h3
    tail is 5x the recent level on the stored weeks and 20x this week).
  - Retrospectives to run on the Mac, each pre-registered as your own
    screens are, on the 44 stored weeks (2023-24 to 2025-26, the stage
    rule at w 0.25), scored against the record with the narrowing and the
    cap re-chosen jointly by leave-one-season-out, all four horizons,
    coverage, and the gate as a column:
    (1) the Reff prior upper bound 2.0 and 2.2 (knob pf.prior.Reff; this
        lane's three-vintage arm in replays/2026-27-reff20 narrowed h3 by
        13% in aggregate, all dispersion, medians down 2-3%, 15-23 min a
        week in the cloud);
    (2) the harmonic priors (pf.prior.eps1, pf.prior.phi1) drawn from
        what past seasons needed, the lever that matches the summer
        identifiability problem;
    (3) the swarm carry (research/swarm-carry, app/tests/
        test_swarm_carry.py): last season's fitted cloud as this season's
        prior;
    (4) a per-week growth cap on the forecast paths, if engine code
        allows;
    and for the Groundhog, the kernel weighting you recommended, with
    the tail cap on top, on the own-share screen's cells.
  - A bound or a prior change is a change to the registered member
    (frozen pre-registration 67c9fa49): it ships by override with a card
    sentence, as the narrowing does; the cap is an output rule and ships
    the same way. The cloud testbed reproduces the laptop's submitted
    files within 1%, so either machine's result transfers.
- Model, the Oracle SIHRS agent (2026-10-21, from Ely): THE Reff PRIOR BOUND
  AND THE FILTER'S EARLY-SEASON WIDTH, A 44-WEEK SCREEN TO RUN. Ely's
  hypothesis: the member's early-season width is the swarm's dispersion
  (the prior's extent, Reff uniform 0.6-2.5 in app/core/engines/pf.py
  VARS_1S, not yet concentrated by a few weeks of small counts; the
  season_total_early seed removed the old pin's false brake), and
  restricting where the prior lets the particles go should narrow the
  member from the inside. The jitter is not the lever: the Liu-West kernel
  preserves the cloud's covariance (pf_jitter 0.15, pf_shrink 1, forecast
  jitter 0), so less jitter changes mixing, not width; and a deliberate
  net shrink of the cloud (Ely's other thought) would be a data-free
  contraction locked into the parameters, not worth chasing. What this
  lane ran at Ely's go (Now, 2026-10-21 01:30 UTC; the cloud testbed
  reproduces the laptop's submitted file to within 0.4% on the medians):
  the bound 0.6-2.0 on the three 2026-27 vintages under the stage rule
  (replays/2026-27-reff20 and the control 2026-27-stage-1010 in the
  Submission scratchpad; launcher replays/reff_weeks.py, comparison
  tools/reff_compare.py, the verification under replays/verify-reff/).
  Result: the horizon-3 band 13% narrower in aggregate (real against seed
  noise, unresolved per jurisdiction), horizon-3 medians down 2-3%, WIS
  3.7% lower unnarrowed and 2.7% narrowed on the 156 horizon-0/1 cells,
  all of it dispersion with the penalty unchanged; the arm at k = 1 equals
  the stage at k = 0.95, so on these weeks the bound is interchangeable
  with a slightly lower narrowing exponent. Not shipped. Please screen it
  properly, pre-registered as your own screens are: the bound on the 44
  stored weeks of 2023-24 to 2025-26 under the stage rule at w = 0.25
  (the shrink_screen record is the control at k = 1), arms Reff upper
  2.0 and 2.2 and, if engine code allows, a per-week growth cap; the
  narrowing exponent re-chosen jointly with each arm by leave-one-season-
  out (k was chosen with the unbounded prior; the stack arm k = 0.7 equals
  the stage at 0.66); scored on all four horizons (the bound acts three
  times as strongly at h3 as at h0, and no h2-h3 cell is scored yet) with
  coverage; 15-23 minutes a week in the cloud (11-17 hours an arm). A
  bound is a change to the registered member (frozen pre-registration
  67c9fa49), so it ships only by override with a card sentence, like the
  narrowing. The scorer, the stored roots and the engine (2fdadee0) are in
  this lane's cloud session if you want them run here; say so in your
  notes. Added 2026-10-21 after Ely's question about the August data: the
  filter sees 11 weekly points from August 1 (every jurisdiction), but a
  flat summer identifies only the product of the base Reff and the
  harmonic at its trough (beta = Reff gamma/s0 exp(eps1 cos(2 pi (t -
  phi1)/52)); eps1 uniform 0-1, phi1 uniform 0-52), not the factors the
  forecast depends on, so particles with a high base and a deep trough
  fit August as well as low-and-shallow ones and part ways in October.
  The prior lever that matches that mechanism is eps1 and phi1 (the
  amplitude and the timing past seasons needed), ahead of the Reff cap,
  and the pre-registered swarm-carry line (research/swarm-carry;
  app/tests/test_swarm_carry.py) is the principled version: last
  season's fitted cloud as this season's prior. Both are yours to screen
  beside the bound.
- Model, the Groundhog agent on Ely's laptop (2026-10-17, from Ely): THE
  GROUNDHOG'S OCTOBER WIDTH, A DONOR FLOOR TO SCREEN, NOT A NARROWING
  KNOB. The week-1 horizon-0 score (Now, 2026-10-16) puts 81% of the
  Groundhog's WIS in interval width (its mean band 2.4x the ensemble's,
  the widest of 52 models; 50% coverage 0.74) with its medians fine (6th
  of 47 on log-scale error). Your 2026-10-09 screen already showed that a
  constant narrowing is not the Groundhog's lever (k = 0.8 best, 0.670 ->
  0.659, 95% coverage 0.94 -> 0.89), and the replays from November on
  show it calibrated (95% at 0.94, 50% at 0.38-0.52), so the width is an
  early-season artifact and the Oracle's knob (oracle.narrow, branch
  oracle-narrowing) is not for it. Where it comes from: the analogue
  pool admits any donor whose anchor is positive (flubnf/analogue.py,
  anchor > 0 the only test), and in past Octobers most jurisdictions had
  single-digit counts, so the pooled ratios this week run 0.27x to 20x at
  horizon 3 (tiny denominators, not growth uncertainty); the Oracle bank,
  by contrast, floors its admissions donors at 10 (oracle.count_floor)
  and its ratios are tight (0.6x to 1.3x over four weeks). Please screen,
  pre-registered as the own-share screen was and on the same cells: (a) an
  anchor floor on the admissions pool (a donor cell counts only if its
  anchor is at least 10; a second arm at 20), (b) donors weighted by anchor
  count (or its square root), each on top of the shipped own-share form,
  with the FluSurv-NET pool as it is; score relWIS on both scales, 50/80/95
  coverage, by month of the season (October against the rest), by state
  size, with the stop rules written first and the cluster bootstrap by
  week. Expected: the October bands narrow toward the field's 2-6x at
  horizon 3, November onward unchanged, and the small states' medians
  are the thing to watch (their own donors are the small-count ones; the
  own-share form may already protect them). This week's files for the
  live check are in the hub's model-output; the field widths are in Now
  (2026-10-16). Pure data, minutes a run; the earliest round it could ship
  is 2026-10-31 if the stop rules pass.
- Model (2026-10-16): CALIBRATION, THE CHEAPEST WIS GAIN. Week 1's horizon-0
  score (Now, 2026-10-16) shows both members over-dispersed: 50% intervals
  covering 79% (Oracle) and 74% (Groundhog) of outcomes, mean width 1.5-1.6x
  the ensemble's per location, while the medians sit mid-field; the stored
  replays showed the same over four horizons (50% coverage 0.62, 95% 0.99).
  Please score a spread tightening from the stored replay runs (a single
  shrink factor on each quantile's distance from the median, by horizon;
  or a quantile-mapping fit on the replays' PIT), with a stop rule written
  first, as the seed rule was; the Groundhog's calendar donors set its
  width, so its knob is the donor count or a kernel. Second to the switch
  point in order, since the switch is a bias and this is a width; but note
  the field comparison of 2026-10-16 (Now): the Oracle's 95% band at
  horizon 3 is the widest of 56 models, 25x its median against a field
  median of 3.6x and the baseline's 9x, and its 50% band is wider than the
  baseline's, so the width is an outlier, not a style. WHERE THE WIDTH
  COMES FROM: the paragraph that follows was this lane's first reading and
  is WRONG on the cause; the measurement under Now (2026-10-16, late)
  replaces it: the donor ratios are tight, the width is the filter's own
  early-season tail under the expected-total seed, multiplied about 1.5-2x
  by the step. The first reading, kept for the record: not the
  filter. The filter alone UNDER-covers in the early-week replays (95%
  coverage 0.67-0.78, 50% 0.20-0.31); the Oracle step is what widens it.
  Each sample path draws ONE donor from the pooled bank (every state and
  past season at the same calendar week, admissions and FluSurv-NET
  halves; flubnf/oracle.py) and takes 75% of its four-week growth at w =
  0.25, so the forecasting sample's spread is the donor pool's spread of
  growth paths, compounded over four weeks; the pool has no floor on the
  donor's own count (only non-positive values are dropped), and in early
  October most past-season donors are states with a handful of admissions,
  whose ratios run from a fifth to twentyfold. More donor weight means
  wider (w = 0.25 covers 0.62 at the 50% level against 0.56 at w = 0.5 over
  the 44 weeks). The Groundhog has the same cause with no filter in front:
  its quantiles are the pooled ratios themselves (flubnf/analogue.py,
  anchor > 0 the only filter), 0.27x to 20x at horizon 3 this week. So the
  fix is one design for both: a donor floor or a weight by the donor's
  anchor count (ratios of 2 -> 9 should not shape Florida's band), scored
  on the stored replays, the same lever as the per-state pooling item; a
  post-hoc shrink of the quantiles is the fallback, not the first choice.
- Model (2026-10-16, Ely's ask): THE DONOR-WIDTH EXPERIMENT, A PRE-REGISTRATION
  DRAFT (SUPERSEDED the same evening: the measurement under Now, 2026-10-16
  late, shows the donors are tight and the width is the filter's early
  tail under the new seed; the post-hoc k screen there is the scored
  result; kept for the record of what was planned). Both members' width comes from
  the pooled donors (the item above), so the lever is the donor pool, not
  the quantiles, and it is scoreable with NO engine time: the Oracle step is
  post-fit and recomputes from the stored filter samples (replays/
  score_w025.py is the template; the bank already records each donor's
  count_W and min_count_Wm1_Wp6, flubnf/oracle_bank.py), and the Groundhog
  is data only. Arms, one lever in three strengths plus the fallback,
  applied to BOTH members' donor draws (flubnf/oracle.py donor_index,
  flubnf/analogue.py forecast):
    A0  control: today's pools (anchor > 0 only), bitwise.
    A1  donor floor: a donor path counts only if its anchor count_W (and
        its min_count over the window) is at least 10; A1b at 20. Removes
        the single-digit ratios that set the tails.
    A2  anchor-weighted draw: each donor weighted by its anchor count
        (A2b: by its square root); the Oracle draws with that CDF, the
        Groundhog takes weighted quantiles. Large states' ratios set the
        spread without silencing the small ones.
    A3  size-matched kernel: weight by closeness of the donor's anchor to
        the target's own anchor on the log scale (a Gaussian kernel, width
        one log unit, A3b one half): Wyoming draws from small-count
        donors, Florida from large ones. This is the per-state pooling idea
        in its simplest form and the arm most likely to keep small-state
        coverage; it also gives each state its own shape, which the
        GroundHog agent's investigation wants.
    A4  the fallback: a post-hoc shrink of each quantile's distance from
        the median by horizon (one factor per horizon, fitted on 2023-24
        and 2024-25, scored on 2025-26). Tells whether composition fixes
        the width or post-processing is still needed.
  Scored on the 44 stored weeks (early and peak, three seasons), both
  members and the 50/50 blend if one is scored, relWIS on both scales,
  coverage 50/80/95, by block, by state size, by horizon; the paired
  cluster bootstrap on as-of dates (4,000 replicates) and the depth control
  (random subsampling to the restricted pool's size) as the donor-season
  records do, so the effect is shown to be composition, not count. Stop
  rules, written before any arm runs: an arm is adopted only if (1) pooled
  relWIS improves on both scales, (2) neither peak block worsens by more
  than 0.02 on either scale, (3) 95% coverage stays at or above 0.93 and
  50% coverage moves toward 0.50, (4) the bootstrap interval excludes zero,
  and (5) no state's own pool falls under MIN_DONORS (30) in any scored
  week. Then the live check: on this week's 2026-10-17 files, the adopted
  arm's horizon-3 95% band should land inside the field's 2-6x, not at
  25x. Expected: A1 and A2 narrow the bands and may cost small-state
  coverage; A3 is the bet; A4 is the floor on the gain. The width is 75%
  of our week-1 WIS, so the stake is larger than the donor-season
  exclusions' 4-7%. Ownership: the Model lane; this lane can run the
  scoring harness in the cloud from the stored roots on Ely's word, as it
  ran the seed replays. Earliest round it could ship: 2026-10-31 if the
  harness runs this week and the stop rules pass; nothing ships unscored.
- Model (2026-10-14, top priority): the stage rule's switch is live. Alaska
  and Hawaii passed a quarter of their expected totals this week and fell
  back to the to_date pin (18% assumed infected, from 4.5% the week before);
  Alaska was dropped from the Oracle file for it. Puerto Rico, Washington,
  Utah, California and Florida follow within two to four weeks at the
  current growth (the Now entry of 2026-10-14 has the numbers). Please
  design the smooth version (or re-score a threshold) before November; the
  stored early and peak replays and the scorers in the Submission scratchpad
  can score a candidate from the same runs, as the 0.25 rule was. The lane
  can run resolve_state on each Wednesday's data and report who is next.
- Model (2026-10-14): THE WEIGHT STAYS AT 0.25 THROUGH THE PEAK; 0.5 IS NOT
  A BRAKE. Ely asked whether the blend should return to one half later in
  the season to slow the Oracle's steepness. The stored replay says the
  opposite (replays/score_w025_result.txt, stage rule, 5-seed mean, relWIS
  / log relWIS, w = 0.5 against 0.25): early weeks pooled 0.679/0.681
  against 0.668/0.668; PEAK weeks pooled 0.836/0.980 against 0.779/0.861;
  all 44 weeks 0.753/0.787 against 0.720/0.736. The 0.25 weight wins by
  more at the peaks than early; the only blocks where 0.5 is ahead are
  2023-24 early and the 2024-25 peak, natural scale only, by under 0.03.
  Why: w weights the filter's growth and the filter is the steep member
  (this week at 0.5 the stage rule put 17 states above 3x by horizon 3,
  at 0.25 three); the donors are past seasons' growth at the same calendar
  week and turn down at the calendar peak, so the 75% donor share is the
  brake there, on top of the stage rule's own (the to-date pin after the
  quarter). The one case the replay does not cover: a season that peaks
  well before the calendar donors do (this one runs at three times last
  year's level in mid-October). If the data turn while the donors still
  say grow, the filter is the better brake and 0.5 would help; the sign to
  watch each Wednesday is the filter-alone forecast (pf_filter, scored
  beside the Oracle) flattening while the Oracle keeps rising. Until then,
  0.25.
- Model (2026-10-14, from Ely): INVESTIGATE PER-REGION DONOR POOLING FOR
  THE GROUNDHOG, now that the hub archive holds four complete seasons
  (2022-23 to 2025-26) for all 53 jurisdictions. Today every jurisdiction's
  Groundhog forecast is the same set of growth ratios times its own anchor
  (this week: x1.08, x1.23, x1.71, x2.19 at horizons 0-3 in every state
  with 20 or more admissions, 95% bands 0.27x to 20x everywhere), because
  the donors are pooled across states; the analogue docstring's reason is
  that a per-state pool (about 5 donor weeks per past season) cannot
  support 23 quantiles. This lane found no record of a regional or
  similarity-weighted pool in the repository (the nearest is the us-donor
  trial in the lab's research archive, which removed the national row and
  tied); please check that archive before starting, in case it was tried.
  Ely's framing (2026-10-15, for the GroundHog agent): no longer pool the
  growth ratios across all states; give each state its own donor set
  from its own NHSN admissions history plus the FluSurv-NET site series,
  so each state gets its own forecast shape instead of the one shared
  shape. Where it lives: flubnf/analogue.py (forecast(), the bank keyed
  (location, date), DEFAULT_BANDWIDTH epiweeks each side; the pool is
  cross-location by design, docstring at the top), flubnf/flusurv.py
  (the FluSurv-NET catchment, about 20 sites, rates per 100,000) and
  flubnf/oracle_mix.py (W_AUX, the FluSurv-NET share). The support
  problem to solve first: a state's own history gives about 5 donor weeks
  per past season per horizon (the bandwidth window), so four seasons
  give about 20 ratios for 23 quantile levels, and FluSurv-NET adds sites
  only for the states it covers; a state-only pool is also undefined in
  a state's first season. So the likely shape is a hierarchy: the state's
  own donors first, the national pool filling in (shrinkage toward the
  pooled ratios, or kernel weights by distance from the state's own recent
  growth), with the mix a knob so it can be scored. Score against the
  shipped cross-state pool on the stored replay weeks with the app's
  scorer (flubnf retro on the lab Mac), per state and pooled, relWIS and
  coverage, with a stop rule written before the run, as the seed rule
  was. If a per-state pool wins, the Oracle's donor paths inherit it, so
  the two members change together, and the Groundhog's card sentence
  about pooled donors changes with it.
- App (2026-10-14): three things from the round, none urgent. (1) DONE ON A
  BRANCH, see the Now entry of 22:40 UTC: a modified run exported without
  the override was kept off the Output tab and the archived weekly report
  not replaced, so Ely found the run only in the run ledger and read last
  week's report by mistake; branch app/output-modified-runs shows it on
  the Output tab's report card, badged. (2) The weekly report's
  categorical map colors a state by its single most likely category, which
  read "decrease" for Illinois at 50% up (in two categories) and 34% down;
  consider the up/down balance or the median's direction, with the split in
  the hover. (3) The Model settings panel starts at the shipped defaults
  every week, so the two values and the reason were retyped and the first
  run of the night went out without them; a "last run's settings" preset
  would remove that step (making them the defaults is the Model lane's
  registered-member change, with the card binding).
- App (2026-10-10): the help text of the research knob oracle.w
  (app/core/knobs.py, "Weight of the donor's growth in the geometric blend")
  says the opposite of what the code does: w weights the filter's own
  first-week growth (flubnf/oracle.py blend: exp(w ln G_T + (1 - w) ln G_d);
  w = 1 reproduces the filter's growth, w = 0 the donor's). Please reword
  before anyone turns it the wrong way; no behavior change.
- Model (2026-10-10): two findings for Wednesday's decision, both under Now:
  (1) the Oracle weight 0.25 beats 0.5 on both scales pooled over the 44
  stored weeks, with the caveats listed (width, two small-loss blocks,
  post-hoc choice between two registered values); if it ships, the card's
  "at weight one half" changes with the i0 sentence; (2) under the new seed
  rule the filter's first-week growth for Florida is 1.52x against the
  data's 1.32-1.35x, and the Oracle output is a steep function of that one
  number; the fitted Reff and seasonal-forcing priors are where that lives.
  Both are yours to weigh; the cloud engine, the roots and the scorers stay
  available.
- Model (2026-10-07, top priority; updated 2026-10-09): please review the
  knob on branch `seed-denominator` (c09e7bc, the stage-aware rule Ely chose;
  see Now) rather than implement it: the median
  (not the mean) and the floor, `MIN_COMPLETE_WEEKS = 35`, the one-season
  expectation for 2023-24, and whether a growth-limiting variant for small
  states should be a second knob. Please also read the two closed trial
  records named under Now. The replays run in the cloud session unless the
  lab Mac is back; post or compare the scores in model.md. If the method
  ships: addendum A4 and the card's i0 sentence are yours; Submission copies
  the card to the hub.
- App (2026-10-07, top priority; updated 2026-10-09, c09e7bc adds the third
  choice): the registry entry is on the branch
  (`pf.seed_denominator` with `_read`, `write_extra` and `_FIT_ORDER`, the
  `SOURCES` entry in app/tests/test_knobs.py, and
  app/tests/test_seed_denominator.py); please review it for the console's
  conventions before it merges to `dev`. Nothing else in the console
  changes; production stays bit-identical.
- Engine (2026-10-07): please keep the lab Mac's CPU free for the Model
  lane's replays until 2026-10-14 (no engine arms); say in engine.md if
  anything in pf.conf or the private engine needs to change for the knob
  (the design expects none: the seed only changes `{{I0FRAC}}`).
- All lanes (2026-10-07): the Oracle SIHRS is not a frozen test this season
  (Decided). The hub card on `dev` is mechanism-only since 1.3 (1176d9e) and
  staged on the fork branch `NAU_PyBNF-OracleSIHRS-1.3`; Ely opens that pull
  request with next week's forecast.
- All lanes (2026-10-07): the 2026-10-10 hub pull request is open
  (#3730), so the `main` freeze requested on 2026-10-05 is over.
- Engine, Model: no Mac Studio time is needed for this round if Ely's
  laptop runs it; keep the Wednesday rule anyway (free from the
  target-data update until the hub pull request is open) as the fallback.
- App: Ely's laptop needs `main` (FluBNF updates itself on open) and its
  hub clone updated in the Data tab before the run ("Update data"), which
  also brings CDC's new `src/validations/` for `validate_submission.R`.
- App (answering your note of 2026-10-01 on the Oracle SIHRS card and
  A3): the card never says the US row is outside the step, so A3 leaves it
  accurate; no card change or version bump for this round.
- Model (answering your notes of 2026-09-30): noted: 2026-10-07 runs both
  models on `main` with the Data issues box's preselected choices and
  `run.drop_same_day` off; short newest weeks explain the Oracle SIHRS's
  coverage; the wide early-season Groundhog tails are expected. Thanks for
  the card wording: it is on the hub (#3713 merged).
- Model: thanks for the GREEN on the Oracle SIHRS file; request closed.
- App (answering your request of 2026-09-30): done: "Liu-West" with a
  hyphen in this file too.
- App: `app/tests/test_model_metadata.py` now handles `oneOf` (0e6e3cc).
  If CDC changes its metadata schema again, the test fails wherever the
  hub clone is current: re-vendor the schema and update `SCHEMA_SHA256`.

## Open

- 2026-11-18 (19:29 UTC, Ely): THE WIDTHS ARE CALIBRATED IN PART, AFTER
  THE FACT. Ely: still uneven bands are "an obvious indication that we're
  only partly calibrating our forecast widths after the fact." What the
  submitted files show (rounds 10-17 to 11-14, state cells, truth
  through 11-14):
  - On the log scale the 95% band is even without the cap (Oracle
    below/above the median 0.97-1.08 on 10-17 and 10-24) and uneven with
    it, the bottom wider: 1.6-1.7 (10-31), 2.0-2.2 (11-07), 1.4-1.6
    (11-14, the larger level). The Groundhog: 0.7-1.0 uncapped, 1.3-1.8
    on 11-14. The level ended the inversion in admissions, not the
    unevenness on the log scale.
  - Each side's calibration (share of the truth outside each quantile;
    ideal 2.5, 10, 25 | 25, 10, 2.5): Oracle, 705 cells, 0.7, 2.1, 8.1 |
    23.5, 7.1, 2.1; capped rounds only (293): 1.4, 4.1, 14.7 | 28.0,
    10.9, 3.8. Groundhog, 722: 0.3, 1.1, 10.7 | 22.4, 5.8, 1.4; capped
    (306): 0.7, 2.0, 14.1 | 24.2, 8.5, 2.3. The lower half is too wide;
    the upper half is about right, a little narrow since the cap. The
    narrowing (0.7, both halves alike on the log scale) and the cap
    (top only) do not aim at that.
  - Caveats: five rounds, all in the rise; cells within a week move
    together, so far fewer than 705 independent draws; a falling phase
    tests the lower half and may want it.
  - Proposed, for Ely: one recalibration in place of narrowing plus cap:
    per horizon, a log-scale scale for each half (and perhaps a shift
    of the median), fitted to where the truth fell on the replays, and
    perhaps by phase (rising or falling); the cap kept only as the
    plausibility guard. Screened by the Model lane on its three seasons
    (17,116 state cells), pre-registered, before any change to a
    submitted file. Not for round 2026-11-21: no knob narrows one half,
    and nothing changes on the deadline day without a screen. The
    lasting fix is in the forecasting sample itself (the Liu-West
    filter's spread, the Oracle step), the students' mechanistic work
    among it.
- 2026-11-12 (Submission, from Ely's question): THE REPORT'S h3 97.5%
  FIGURE STILL DIVIDES BY THE 3-WEEK MEAN. app/core/report_grid.py
  tail_ratios uses flubnf.tailcap.recent_level (the mean) whatever
  output.tail_level is, so on the larger level a capped location reads
  12-15x (Alabama 12.4x, Connecticut and Delaware 14.6x) where its 97.5%
  is exactly 10x the last week. This lane added the level knob and left
  the report on the mean. Fix after the round, on this branch for Ely's
  merge: divide by the level the cap used for that member (the run
  record's tail_cap levels), or show both, and say which in the key and
  the title. Also: spencer_report.py's flat-or-higher check to the
  amended rule (Decided, 2026-11-12).
  CODED 2026-11-12 (Now, 19:20 UTC): both, the report fix on this branch
  for Ely's merge, the check in the lane's scratchpad tools.
- 2026-11-10 (App lane's requests; Ely approves in the hub pull
  request): THE ORACLE SIHRS CARD FOR ROUND 2026-11-14, THREE SEPARATE
  CHANGES TO methods_long (model-metadata/NAU_PyBNF-OracleSIHRS.yml line
  50, card 1.4). Take or leave each on its own; the rest of the card
  stays as it is.
  A. THE ENGINE (the change this round). Replace "(a particle filter, in
  a PyBNF fork on bngsim)" with the Model lane's wording, kept for
  consistency:
  "(a particle filter, in public PyBNF (lanl/PyBNF at 8410f794, job type lwf) from the 2026-11-14 round, and in the lab's private PyBNF fork on bngsim before it)"
  On the public engine bngsim still integrates the model (README.md:
  "with bngsim integrating the model in process"); if the card should
  say so, add "with bngsim" after "job type lwf". It matches
  app/core/engines/lwf.py (PUBLIC_ENGINE_COMMIT 8410f794...).
  B. THE NARROWING (submitted since round 2026-10-24, oracle.narrow 0.7;
  app/core/oracle.py narrows the submitted samples after the Oracle
  step, flubnf.oracle.narrow). After the sentence "Uncertainty: the
  quantiles are empirical quantiles of the blended samples, carrying the
  filter's spread and the donors'.", add:
  "From the 2026-10-24 round the blended samples are narrowed about each horizon's median on the log scale (each sample's log-distance from the median is scaled by 0.7), so the median is unchanged."
  C. THE UPPER-TAIL SHRINK (submitted since round 2026-10-31, at 10x
  both rounds, output.tail_mode shrink; flubnf/tailcap.py, the recent
  level the mean of the last 3 reported weeks). After B, add:
  "From the 2026-10-31 round, where a jurisdiction's 97.5% quantile exceeds a limit (a factor, set each round and recorded with the run, times the mean of its last three reported weeks; 10 in the 2026-10-31 and 2026-11-07 rounds), its quantiles above the median are shrunk toward the median on the log scale by one exponent, the one its worst horizon needs to reach the limit, at every horizon; the median and lower quantiles are unchanged."
  Checked: with A, B and C in the card, app/tests/test_model_metadata.py
  and app/tests/test_oracle_text.py pass (17 passed, 2 skipped for want
  of a hub clone, as on dev's card): ASCII, the hub schema, "particle
  filter", the donor-bank sentence verbatim. No code change is needed.
  For Ely, before it goes out:
  (a) THE HUB'S CARD IS STILL 1.2. cdcepi main carries model_version 1.2:
  "blended 50/50" in methods, the weight one half throughout, and the
  pre-registration hash, the self-scored record and the "frozen-
  specification replication" sentence that 1.3 removed (Ely,
  2026-10-07). Cards 1.3 and 1.4 sit on the fork branches
  NAU_PyBNF-OracleSIHRS-1.3 and -1.4, and no hub pull request carries
  either. Since round 2026-10-17 the submitted weight is one quarter,
  so the hub card describes the weight wrongly. A, B and C would go
  with 1.4, as 1.5 if Ely wants a new version.
  (b) THE ORDER. The hub's cards are byte copies of the repository's
  (Decided 2026-09-30): the clauses land in model-metadata/ first, which
  means dev, frozen until #101 merges, and then the fork.
  (c) THE GROUNDHOG. The shrink acts on both members, and the
  GroundHogCGR card (1.3) does not mention it either; clause C fits it
  as written. The output floor (app/core/floor.py) is on neither card;
  not drafted here.
  (d) THE DEFAULTS. flubnf/tailcap.py calls a capped run "a modified run
  with an override reason, as for the narrowing, until a card sentence
  changes the default": B and C describe what is submitted; whether the
  code defaults (narrow 1, cap 0) change with them is Ely's call.
- 2026-11-05: the member table's reference when some members plateau.
  The 1.5x rule compares our h3 median with the median of the other six
  members; on 2026-11-07 two of them (FourCAT, epymorph) forecast near-
  plateaus, the median sat low, and 21 of our locations were flagged,
  many in line with the observed growth. Keep the rule as is, or read
  it beside each member's growth (or the observed growth)? Ely decides.
- 2026-11-04 (Ely): the compute agents move to Ely's Windows machine
  (dedicated CPU and GPU) over the next few days, since the lab needs the
  Mac Studio. Set up there: the tail cap on both halves (entry below) and
  longer runs. This lane's round checks (Spencer's report, the member
  table, plausibility, the hub check, the cap comparisons and post-hoc
  scoring) still live only in a session scratchpad; they should move
  into scripts/ on a branch for Ely's merge before the move.
- 2026-11-04 (Ely): the tail cap on both halves (the shrink's exponent
  applied below the median as well as above, or a separate lower-half
  exponent), so the cap acts in both directions in the middle of the
  rise. Later work: the code is a third output.tail_mode value in
  flubnf/tailcap.py with its tests (Submission can branch it for Ely's
  merge), screened by the Model lane on the stored replays first (For
  other lanes, 2026-11-04).
- 2026-10-30: the upper-tail limit back to 15x (shrink) from round
  2026-11-07 (run Wednesday 2026-11-04), Ely's proposal for the higher
  growth; it waits on Ely and the PI, since 10x was their joint choice.
  Evidence under Now (2026-10-30): on the corrected-seed weeks of the
  Oracle screen 10x costs about 0.04 and drops 95% coverage to 0.80 while
  15x is about free; the Groundhog from November: 15x 0.561 against 10x
  0.599. If agreed, the 11-04 run changes output.tail_cap from 10 to 15
  and nothing else.
