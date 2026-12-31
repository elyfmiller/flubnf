# Model lane notes

The Oracle SIHRS and Groundhog methods, replays and scores; see
[ORACLE-SIHRS.md](../ORACLE-SIHRS.md) and [RETROSPECTIVES.md](../RETROSPECTIVES.md).
Works on Ely's Windows PC since 2026-11-09 (before that the lab Mac). Its
research record from the lab Mac is still in the lab's private
FluBNF-local tree, `research/groundhog-beta/oracle_member/`, not in this
repository and not yet on the PC.
Since 2026-11-09 this lane also takes the Groundhog's requests (Decided).
Entries marked (laptop) are the Groundhog and donor-bank agent's, on
Ely's laptop; the others are the Oracle SIHRS agent's, on the lab Mac
until 2026-11-09 and on the Windows PC since then.

## Now

- 2026-12-12 (03:05 UTC): THE ORACLE'S STAGE WEIGHT IS ON MAIN:
  [elyfmiller/flubnf#55](https://github.com/elyfmiller/flubnf/pull/55) merged by Ely (12-12 00:32 UTC) as merge commit
  05c239a0, after every required check passed on dev 15d738a1. Main's
  tree after the merge is dev 15d738a1's tree. On the laptop, after
  reopening the console, the footer reads "FluBNF build 05c239a0" (or a
  later commit of main). The steps for round 12-19's two runs are in For
  other lanes (Submission, 12-11 22:06 UTC, item 3). Also today: the
  width read of 12-08, item 1 (For other lanes, 12-11 22:45 UTC).

- 2026-12-11 (22:06 UTC): THE ORACLE'S STAGE WEIGHT IS READY FOR MAIN,
  FOR ROUND 12-19: [elyfmiller/flubnf#55](https://github.com/elyfmiller/flubnf/pull/55), dev to main, waits for Ely's merge before
  12-16. With the knob off, round 12-12's Oracle file is rebuilt exactly;
  at 1, the tracked S1 exactly. The tracker now keeps a stage run beside
  the shipped run of the same round (For other lanes, Submission).

- 2026-12-11 (21:30 UTC): ORACLE STAGE TRACKING: FOUR ROUNDS IN, EACH
  REBUILT EXACTLY. ON THE NOVEMBER ROUNDS S05 SCORES BETTER THAN O AT
  h2-h3 AND WORSE AT h0; IN ROUND 12-12 ITS MEDIANS RISE THEN FALL IN 35 OF
  52 LOCATIONS, O'S IN 1. Run by hand for Submission's request of 12-11
  (For other lanes). The record:
  [model-oracle-stage-tracking-2026-12/data/](model-oracle-stage-tracking-2026-12/data/)
  (table.md, shape.txt, shape-2026-12-12.csv, rounds/).
  - The rounds: 11-14, 11-21, 11-28 and 12-12 (the 0.25 run). O rebuilds
    each run's own Oracle file with 0 of 4,876 rows differing and the same
    donor bank label; S05 and S1 had no stage fallbacks. Against the hub:
    11-14 and 11-21 are the run's files byte for byte; 11-28 is the run's
    file without Puerto Rico; 12-12 is the run's file without Idaho,
    Louisiana, Mississippi, Tennessee, Utah and Puerto Rico, with Hawaii's
    rows from another run (91 rows). So every scored state cell is the
    value sent. Round 12-05's run folder no longer exists.
  - Scores, states and DC, relWIS against FluSight-baseline (O / S05 / S1
    / ensemble), truth at hub 79f19142 to target week 12-05:
    - h0: 11-14 0.713 / 0.754 / 0.735 / 0.549; 11-21 0.577 / 0.582 /
      0.580 / 0.527; 11-28 0.512 / 0.554 / 0.532 / 0.475.
    - h1: 11-14 0.552 / 0.565 / 0.555 / 0.427; 11-21 0.528 / 0.492 /
      0.495 / 0.503; 11-28 0.503 / 0.492 / 0.481 / 0.464.
    - h2: 11-14 0.540 / 0.494 / 0.499 / 0.400; 11-21 0.688 / 0.512 /
      0.542 / 0.502. h3: 11-14 0.724 / 0.529 / 0.561 / 0.423.
    - Pooled h2-h3 (153 cells): 0.658 / 0.513 / 0.536 / 0.442. All (459
      cells): 0.599 / 0.531 / 0.537 / 0.464.
    - The US, WIS at h3 of 11-14: 4,554 / 3,210 / 3,624 / 1,852; at h0 of
      11-28: 1,797 / 2,122 / 1,982 / 1,234.
  - How much this holds: three rounds of one rising stretch, 51 cells a
    row, overlapping target weeks, the newest week a first report; post
    hoc, no interval. In the level screen's weeks before the US peak, in
    states as far into their season, the stage weight did worse; these
    rounds go the other way at h2-h3.
  - Round 12-12 (no truth yet), the US (last count 21,665), medians h0 to
    h3 and the 97.5% at h3:
    - O: 25,257, 32,775, 40,756, 47,267; 133,140.
    - S05: 23,648, 26,047, 25,481, 22,107; 59,879.
    - S1: 24,369, 28,681, 30,912, 29,616; 86,937.
    - FluSight-ensemble: 25,340, 27,559, 29,148, 26,556; 61,736.
  - Round 12-12, the 52 (states, DC, Puerto Rico): the median over the
    locations of the h3 median over the last count is 2.14x (O), 1.05x
    (S05), 1.37x (S1) and 1.43x (ensemble); of the h3 97.5%, 8.25x, 4.01x,
    5.31x and 3.88x. Medians that rise then fall inside h0-h3: O 1, S05
    35, S1 33, ensemble 32 (from the last count: 0, 35, 32, 34). In the
    earlier rounds S05's count was 6, 7 and 10, O's 0, the ensemble's 1,
    5 and 3. Every location's values: data/shape-2026-12-12.csv.
  - Nothing here changes a round; S05 and S1 are never sent.

- 2026-12-08 (01:20 UTC): THE SEEDING SCREEN'S RANGE ENDS ARE IN. OVER
  THEIR RANGES THE ATTACK RATE MOVES THE SCORE AND s0 HARDLY DOES; NOTHING
  CHANGES. The rule's reading of 12-01 stands: U fails test (a), so the
  attack rate stays at 0.18. The record is
  [model-oracle-seeding-screen-2026-11/](model-oracle-seeding-screen-2026-11/):
  README (The range ends), report.txt, RUNLOG.md, and data/ with all six
  arms.
  - Each arm less L, past seasons, window A, natural relWIS, 95%
    interval: A10 (attack rate 0.10) +0.0173 [-0.0090, +0.0462]; U (0.124)
    +0.0098 [-0.0072, +0.0285]; A26 (0.26) -0.0054 [-0.0219, +0.0091]; S70
    (s0 0.70) -0.0034 [-0.0072, +0.0002]; S95 (s0 0.95) +0.0004 [-0.0034,
    +0.0042]. This season, every arm is within 0.0035 of L.
  - The attack rate's effect turns with the season. In 2023-24 and
    2025-26 each higher value scores better; in 2024-25 each lower one
    does. No value wins every season, and no interval excludes zero. In
    the early weeks 0.18 does best of the four.
  - s0: S70 is a little better than L (log -0.0051 [-0.0099, -0.0008];
    this season -0.0035). No change to s0 follows from this screen
    (PREREG.txt).
  - Coverage hardly moves: 0.891 to 0.895 at 95% across the arms (L
    0.893).
  - Predictions: P1, P2 and P3 fail; P4 holds. P3 fails the other way
    round: the larger s0 move (0.0034) is about a fifth of the larger
    attack-rate move (0.0173).
  - Checks: L's and U's quantiles and cells equal the records of 12-01,
    and P's L still equals the weight screen's live arm.
  - The replays ended 12-08 00:56 UTC, after two stops (an app update on
    12-02, a Windows Update restart on 12-04) and five pauses for Ely's
    use of the PC. None changes a number (RUNLOG.md). The PC runs no
    replays now.

- 2026-12-05 (05:15 UTC): THE ORACLE GOES INTO ROUND 2026-12-12 AS
  SHIPPED; ITS STAGE WEIGHT IS TRACKED BESIDE IT. Ely's decision
  (Decided), on this lane's recommendation after the level screen, which
  an independent review checked first. The record is
  [model-oracle-stage-tracking-2026-12/](model-oracle-stage-tracking-2026-12/):
  README, track.py, track.ps1, and data/ once a round is in.
  - The arms, for each round, on the round's own kept forecasting sample
    (no refit). O is the shipped Oracle, rebuilt with the round's
    settings, data file and output stage. S05 and S1 add the two-sided
    stage weight (sd 0.5, sd 1). S05 and S1 are never sent.
  - The check: O must equal the Oracle file the round wrote, row for row,
    with the same donor bank label. A round that differs is refused.
  - What it needs: each round's run folder from the laptop, copied into
    `%USERPROFILE%\flubnf-model-research\oracle-stage-tracking-2026-12\inbox\`
    on this PC (the README lists the files; about 35 MB a round). Earlier
    rounds of this season can go in too.
  - Tested on a stand-in for as-of 2025-12-06 from the weight screen's
    kept inputs:
    - O rebuilt the stored Oracle file with 0 of 4,784 rows differing.
    - O, S05 and S1 equal the level screen's arms in every row.
    - A copy with one value changed by 1 was refused.
  - Why not switch now. In the level screen's weeks before the US peak,
    in states already at a stage of -3.3 or later (the median state is at
    -3.02 now), the stage weight did worse than the live Oracle: S05
    +0.089, S1 +0.042, on 1,152 cells, 73% of them from 2024-25. Its gain
    came in the two weeks around the peak. This reading was made after
    the screen and is not a test.
  - What would reopen it before January: the US count, adjusted for
    reporting, flat or falling in the data for the week ending 12-05
    (Wednesday 12-09). A stage weight in a round still needs the code on
    main (a dev-to-main pull request, when Ely asks).
  - It runs with the Groundhog's tracking, right after it, in the same
    Wednesday task (18:00 and 21:00 UTC; Ely's yes, Decided). A round
    copied into the inbox is rebuilt at the next of those runs.

- 2026-12-05 (04:00 UTC): THE LEVEL SCREEN: STAGE-MATCHED DONORS IN BOTH
  MEMBERS. NEITHER CHANGES UNDER ITS RULE; THE ORACLE'S PICK MISSES BY
  0.0004. Asked by Submission (12-05 01:58 UTC, For other lanes there,
  item 1); Ely's yes to the plan (Decided). The record is
  [model-level-screen-2026-12/](model-level-screen-2026-12/). Its
  PREREG.txt was frozen at 03:21 UTC before any score and reviewed
  independently first; README.md has the result.
  - What was tried. Donors weighted by their stage: ln of the donor
    week's count over its own season's total, against the state's newest
    count over its expected season total. Two-sided (S05, S1 in the
    Oracle; L05, L1 in the Groundhog) and one-sided ("below": only
    donors earlier in their season than the state are weighted down; B05,
    B1; LB05, LB1). For the Oracle, on the weight screen's kept filter
    samples, 84 weeks, no refit.
  - The Oracle. The rule's pick is S05 (two-sided, sd 0.5). Its
    composite less the live Oracle, from December 1, h2-h3: -0.0343
    [-0.0721, +0.0004]. Test (a) needs the upper end below 0, so it
    fails by 0.0004; (b) to (d) hold. The live Oracle stays.
  - Beside the rule, the two-sided arms beat the live Oracle in every
    window and on the log scale:
    - S05: every week -0.035 [-0.073, -0.002], log -0.028.
    - S1: every week -0.026 [-0.049, -0.006], log -0.022, December-on
      h2-h3 -0.035 [-0.067, -0.010].
    - 95% coverage is unchanged (0.887 and 0.889, against 0.890).
    - At the US peak relWIS goes from 0.844 to 0.706 (S05), and the h3
      median from 1.36x the truth to 1.11x.
    - The run-up moves +0.011. S05 is better in 2023-24 and 2025-26 and
      worse in 2024-25 (+0.012).
  - The Groundhog. G stays, as on 12-03. The folds pick L1, L1 and G, and
    the composite's (a) is +0.0006 [-0.0183, +0.0180].
  - The one-sided weight fails in both members, through the run-up: B05
    costs +0.077 against the live Oracle, LB05 +0.171 against G. It
    keeps donors near or past their own peak at full weight. It is
    dropped.
  - For round 2026-12-12: under the rules, both members run as shipped.
    Ely decides any change. A stage weight in a round needs the code (on
    dev since 16c7fcaf, off by default) on main: a dev-to-main pull
    request, when Ely asks.

- 2026-12-03 (18:15 UTC): THE GROUNDHOG IS TRACKED ROUND BY ROUND. Ely's
  yes (Decided): each round's Groundhog, the horizons left out included,
  is scored as the truth comes in, with two research settings from the
  base screen beside it, K05 (size kernel sd 0.5) and L1 (stage weight sd
  1). The record is in
  [model-groundhog-tracking-2026-12/](model-groundhog-tracking-2026-12/):
  README, track.py and track.ps1, and data/ (each round's forecasts, the
  scored cells, the identity check and table.md).
  - G is the shipped Groundhog through the round's tail cap. It
    reproduces the submitted files of rounds 2026-11-14 to 2026-12-05 row
    for row (4,508, 4,692, 4,508 and 2,070 rows; none differ). Round 11-07
    differs in 2,024 rows, so tracking starts at 11-14.
  - The first scores, states and DC, relWIS against FluSight-baseline on
    306 cells (rounds 11-14 to 11-28, target weeks to 11-28): G 0.697, K05
    0.704, L1 0.676, FluSight-ensemble 0.492. Only one h2 so far (round
    11-14: G 0.694, K05 0.695, L1 0.645, ensemble 0.419), and the newest
    week is a first report. Too few cells to read anything into.
  - Round 12-05's h2 and h3, left out, are scored when the target data
    reaches 12-19 and 12-26 (the Wednesdays 12-23 and 12-30).
  - It runs on Wednesdays at 18:00 and 21:00 UTC (a scheduled task on
    this PC, up to about 15 minutes late), after the hub's target
    data moves. Each run that adds a round or a score is committed with a
    short entry here.

- 2026-12-03 (17:45 UTC): THE GROUNDHOG'S H2-H3 ARE CHECKED EACH ROUND,
  AND WHY ITS CALENDAR MATCH RUNS HIGH THIS SEASON. Ely's decision
  (Decided): no rule for the season. On each forecasting day the round's
  reviews look at the Groundhog's h2-h3, as on 12-05, starting with round
  2026-12-12 (due Wednesday 12-09).
  - The mechanism. The Groundhog takes its donor weeks by the calendar
    (within two epiweeks of the forecast week) and only then weights them
    by size. It reads each donor's growth from the same calendar week, so
    it assumes this season is at the stage the donor seasons were at that
    week. This season is three to five weeks ahead of three of the four
    admissions donor seasons. The US (hub c699c26f):

    | season | at Thanksgiving | its next 4 weeks | first week at 17,955 or more | its next 4 weeks |
    |---|---|---|---|---|
    | 2022-23 | 18,136 | 1.08x | 2022-11-26 (the same week) | 1.08x |
    | 2023-24 | 4,379 | 3.59x | 2023-12-30 (5 weeks later) | 0.60x |
    | 2024-25 | 4,436 | 6.46x | 2024-12-28 (4 weeks later) | 1.45x |
    | 2025-26 | 5,221 | 7.18x | 2025-12-20 (3 weeks later) | 0.94x |

    This season: 17,955 on 11-28, 1.21x the week before (1.35x adjusted
    for reporting, Submission's 12-02 figure). Matched on the calendar the
    donor seasons grew 1.08x to 7.18x in four weeks; matched on the level,
    0.60x to 1.45x.
  - The size kernel does not undo it. It weights a donor week by how close
    its count is to the jurisdiction's newest count, but only among the
    weeks the calendar lets in, and a count is not a stage: a large state
    early in its season has the count of a small state at its peak. The
    narrower kernel (K05) pulls the US h3 from 3.98x to 3.41x of the last
    count; the stage weight (L1), which reads the stage directly, to 2.79x.
  - The donor pool already holds the same failure the other way round:
    2021-22 is out of it (analogue.py, SEASON_2021_22_CALENDAR_INVERSION)
    because it peaked in April, off the calendar: asked what happens in
    March, it answered that the epidemic was still growing. Here it is the
    forecast season that is off the calendar, and it cannot be left out.
  - Why the base screen could not settle it: its scored seasons, 2023-24
    to 2025-26, were all at a low base at Thanksgiving, so none of its
    scored weeks was like this one. 2022-23, the one season at this level
    then, is not among them. This season is the test.
  - The table is the US only. The Groundhog forecasts each jurisdiction,
    and the states differ.

- 2026-12-03 (03:30 UTC): THE GROUNDHOG BASE SCREEN: NO WEIGHTING
  PASSES, SO THE SHIPPED GROUNDHOG STAYS. It answers Submission's request
  of 12-02 21:08 UTC (the Groundhog's growth from a high base). Scored
  under the frozen PREREG.txt (sha256 9d7a076f..., frozen 03:06 UTC in
  c0490d24, before any arm but G ran). The records are in
  [model-groundhog-base-screen-2026-12/](model-groundhog-base-screen-2026-12/):
  README (the result), report.txt, RUNLOG.md, and data/ with every arm's
  quantiles and scored cells.
  - The arms: the shipped Groundhog (G) and nine with one change each.
    The size kernel's sd 0.5 and 2 (K05, K2), own share 1 (O1), a
    four-week window (B4), FluSurv-NET at 0.25 (A25), and two new donor
    weights at two widths each: stage (L05, L1) and trend (T10, T20).
    Each replayed every vintage of 2023-24 to 2025-26 (hub 3a83d410) and
    round 2026-12-05 (as-of 11-28, not scored).
  - The code: research knobs groundhog.stage_sd and groundhog.trend_sd,
    off by default (dev c0490d24). With both off, G equals its stored
    record in all 432,124 quantiles (pooled relWIS 0.6423 on 17,116
    cells).
  - The rule: leave one season out on ND (as-of November and December)
    h2-h3. The folds pick O1, L1 and T20, and each is worse than G on its
    held-out season, so the composite fails:

    | test | composite less G | holds |
    |---|---|---|
    | (a) ND h2-h3 natural, 95% upper end below 0 | +0.0219 [-0.0105, +0.0685] | no |
    | (b) ALL natural, upper end at most +0.005 | +0.0141 [-0.0128, +0.0438] | no |
    | (c) ALL log, point at most +0.005 | +0.0107 [+0.0007, +0.0223] | no |
    | (d) L1's ALL 95% coverage at least 0.90 | 0.921 | yes |

  - Beside the rule:
    - The stage weight at sd 1 (L1) is the best arm on ALL (0.6233
      against 0.6423; log less G -0.0176 [-0.0255, -0.0092]). Most of the
      gain is 2025-26; it costs in 2024-25 and at h0-h1.
    - The narrower size kernel (K05) is the steadiest: better than G on
      ND h2-h3 in every season (-0.0097 [-0.0148, -0.0048]), about even
      on ALL.
    - The trend weight does not help (T10 worse, T20 about even). B4 and
      A25 are clearly worse.
  - Round 2026-12-05 (N), the US h3 median and its multiple of the last
    count: G 71,478 (3.98x), K05 61,289 (3.41x), L1 50,032 (2.79x), L05
    38,287 (2.13x), B4 44,049 (2.45x), T20 75,141 (4.18x). States above
    their record at h3: G 21, K05 15, L1 1, L05 0. Submission's field
    median US h3 is 29,863.
  - Predictions: P1, P2 and P3 fail; P4 and P5 hold.
  - Under the rule round 2026-12-12 keeps the shipped Groundhog. Whether
    it keeps all four horizons is Ely's call.
  - The seeding screen's range ends run on (past seasons, about 12-06
    23:45 UTC).

- 2026-12-01 (02:35 UTC): THE SEEDING SCREEN: U FAILS TEST (a), SO THE
  ATTACK RATE STAYS AT 0.18. Scored under the frozen PREREG.txt (sha256
  50613192...). The records are in
  [model-oracle-seeding-screen-2026-11/](model-oracle-seeding-screen-2026-11/):
  README (the result), report.txt, RUNLOG.md, and data/ with L's and U's
  capped quantiles and scored state cells.
  - The rule, U (0.124) less L (0.18):

    | test | U less L | passes |
    |---|---|---|
    | (a) past seasons, natural, 95% upper end at most +0.010 | +0.0098 [-0.0072, +0.0285] | no |
    | (b) past seasons, log, the same | -0.0015 [-0.0067, +0.0037] | yes |
    | (c) this season, natural, point at most +0.010 | -0.0012 | yes |

  - Why (a) fails: the point is just under the margin, but the seasons
    disagree. U is worse in 2023-24 (+0.031) and 2025-26 (+0.027) and
    better in 2024-25 (-0.010).
  - Coverage does not move (95%: 0.894 against 0.893). The cost grows with
    the horizon (h0 -0.005 to h3 +0.015) and sits mostly in the early
    weeks (+0.019 before December 1, +0.009 from it).
  - This season: 728 state cells per arm (as-of 10-03 to 10-31, target
    weeks to 11-07). The truth is cdcepi main fc6286fe's file, the same
    blob as at 59380307.
  - Checks: P's L equals the weight screen's live arm on all 401,856
    quantile rows and all 17,466 cells.
  - Predictions: P1 fails, P4 holds; P2 and P3 wait for the range ends.
  - Under the rule round 2026-12-05 runs at 0.18, s0 0.85. Ely decides.
  - The range ends (A10, A26, S70, S95) run on: this season from 02:08 UTC,
    about 7 hours, then the past seasons, about 4.6 days. They are
    reported when done.

- 2026-11-29 (19:45 UTC): THE SEEDING SCREEN: FROZEN, AND THE REPLAYS
  START. It answers Submission's request of 11-27 18:55 UTC.
  - The question: does the US attack rate 0.124 (Tokars 2018 / Carrat
    2008, fixed by Ely before any score) forecast no worse than 0.18? And
    how much do the attack rate and s0 move the forecasts over their
    ranges?
  - The pre-registration: frozen at 19:33 UTC after Ely confirmed the
    rule and five choices (Decided):
    [PREREG.txt](model-oracle-seeding-screen-2026-11/PREREG.txt), sha256
    50613192003214be8884afeb5322251e2ce2749082bb3c38f9e21cf571fe9e81.
  - The arms, each a full replay in the live form: L (0.18, s0 0.85),
    U (0.124), A10 and A26 (attack rate 0.10 and 0.26), S70 and S95 (s0
    0.70 and 0.95).
  - The rule: U replaces 0.18 if, over every past week (window A), the
    natural and log relWIS differences against L have 95% intervals with
    upper ends at or below +0.010, and this season's natural difference
    is at or below +0.010. The range ends are reported, not ranked.
  - The code: research knobs pf.attack_rate and pf.s0, dev ec67615f,
    defaults unchanged. The prepare golden's existing cases are
    byte-identical.
  - The identity check: 2023-10-07 replayed on ec67615f at the defaults
    equals the weight screen's stored member exactly. So the weight
    screen's replays are L on the past seasons.
  - The data:
    - This season: as-of 10-03 to 11-21, eight weeks, from a sparse
      worktree of the hub clone at cdcepi main 59380307. The 11-07
      vintage the archive skipped is rebuilt from the hub's target-data
      file at 77d50c49, bytes unchanged.
    - The past seasons: the weight screen's 84 weeks, hub 09c96ec8.
  - The order:
    - This season's L and U, about 4 hours.
    - U on the past seasons, about 28 hours. The rule is read then,
      about Tuesday 12-01 if nothing pauses.
    - The range ends, about 7 hours on this season and 4.6 days on the
      past seasons.
  - Where: `%USERPROFILE%\flubnf-model-research\oracle-seeding-screen-2026-11`,
    at below-normal priority. The replays pause when the PC is needed.

- 2026-11-29 (12:45 UTC): THE ORACLE WEIGHT SCREEN: NO WEIGHT PASSES, SO
  THE ORACLE STAYS AT 0.25. Scored under the frozen PREREG.txt (sha256
  0626c2ba...). The records are in
  [model-oracle-weight-screen-2026-11/](model-oracle-weight-screen-2026-11/):
  README (the result), report.txt, RUNLOG.md, and data/ with every arm's
  capped quantiles and the scored state cells.
  - The run: the replays ended 12:13 UTC with exit 0. That is 84 weeks
    (30, 27, 27), every one on public 8410f794 (dirty false), with two
    pauses to free the CPU (RUNLOG). In all 84 weeks the live arm,
    rebuilt from the kept filter samples, equals the stored member
    exactly.
  - The data: 17,466 state cells per arm. Window B covers 23, 25 and 25
    weeks, 15,178 cells.
  - The comparator, the live arm (w 0.25, k 0.7), in window B: relWIS
    0.6745, log 0.7212, 95% coverage 0.890.
  - The candidates in window B, each at its leave-one-season-out k:

    | w | k | diff [95%] | log diff | cov95 |
    |---|---|---|---|---|
    | 0.375 | 0.8, 0.7, 0.7 | +0.0217 [+0.0090, +0.0375] | +0.0277 | 0.877 |
    | 0.5 | 0.8 in all | +0.0449 [+0.0212, +0.0784] | +0.0539 | 0.884 |
    | 0.75 | 1 in all | +0.1234 [+0.0664, +0.2020] | +0.1182 | 0.899 |
    | 1 | 1 in all | +0.2700 [+0.1485, +0.4463] | +0.1999 | 0.871 |

    Each is worse in all three seasons and fails all four tests. Window A
    gives the same order.
  - The loss grows with the horizon. At h3 in window B, w 1 scores 1.07
    against the live arm's 0.63.
  - Beside the rule:
    - F, the filter alone with the cap, in window B: +0.1215, log 0.8916,
      95% coverage 0.881.
    - At w 0.25, k 0.8 costs +0.0041 natural, is slightly better on the
      log scale (0.7204 against 0.7212), and covers 0.915 against the
      live arm's 0.890. The live arm is under 0.90 in both windows.
  - Predictions: P1 to P4 hold, P5 fails (window A, w 0.5 at its own k is
    +0.0427, not within 0.030).
  - Nothing in a shipped method changes. Round 2026-12-05 runs at w 0.25,
    k 0.7 unless Ely decides otherwise. Submission scores the quantiles
    again before the joint recommendation (For other lanes).

- 2026-11-27 (17:55 UTC): THE ORACLE WEIGHT SCREEN'S REPLAYS, ANNOUNCED
  BEFORE THEY START. This answers item 1 of Submission's request of
  2026-11-27 17:39 UTC (submission.md, For other lanes) and follows the
  PC rule of 2026-11-09. Nothing is scored before the pre-registration is
  frozen, and it is not frozen until Ely confirms the rule (Decided,
  same day).
  - What: 2023-24, 2024-25 and 2025-26, once each. That is the 84
    scoreable as-of weeks (30, 27 and 27; a FluSight-baseline file for
    the reference date), the width screen's count.
  - Form: today's live form. Replicates 3, particles 10,000, the
    stage-rule seed (pf.seed_denominator season_total_early), the Oracle
    step at weight 0.25, narrowing 0.7. The cap (10x the larger level,
    shrink) is not a replay setting; the arms apply it to the hub rows
    afterwards.
  - Engine: the public engine, lanl/PyBNF 8410f794, which the rounds
    have used since 11-14 (Decided). The request named the private
    engine.
  - Hub: this lane's hub clone at 09c96ec8, the width screen's commit,
    for the vintages and the baseline files. It moved there from
    3a83d410 (the cap screen's) for the replays.
  - Code: [model-oracle-weight-screen-2026-11/](model-oracle-weight-screen-2026-11/),
    replay.py and replay.ps1 through `flubnf retro run`. Nothing in how a
    week is fitted changes. The runner keeps three things per week beside
    the replay, because the replay prunes its week folder down to the
    samples record:
    - the filter's own samples before the Oracle step (a replay
      otherwise keeps only their quantiles);
    - the arguments the step was given;
    - the recent observations the output floor read.
    Each weight and narrowing is then rebuilt from these with no refit
    (arms.py). The arm at weight 0.25, narrowing 0.7 must equal each
    week's stored member exactly, checked before any score.
  - Where: `%USERPROFILE%\flubnf-model-research\oracle-weight-screen-2026-11`,
    outside the repository.
  - When: a pilot of one week and two states first, then the three
    seasons, at below-normal priority. A round took 820 s on the public
    engine here (Engine's 11-07 gate), so about 19 to 20 hours, ending
    Saturday 11-28 in the afternoon UTC. That is clear of round 12-05's
    window (data Wednesday 12-02, due Thursday 12-03).
  - Started 17:52:58 UTC on repository eab21ba9. The pilot (2024-12-07,
    Arizona and Ohio, 65 s) kept all three files. Its rebuilt member at
    weight 0.25, narrowing 0.7 equals the stored member exactly (maximum
    difference 0). Its weight 1 through the step is not the filter alone
    (h3 median Arizona 540 against 375).
  - score.py builds the arms (no truth), and scores and reports only once
    a frozen PREREG.txt matches its sha256.
  - The pre-registration was frozen 2026-11-27 at 17:58 UTC, after Ely
    confirmed its rule (Decided) and before any score:
    [PREREG.txt](model-oracle-weight-screen-2026-11/PREREG.txt), sha256
    0626c2ba35d32c7d174bbe7fbb2c95a9d4306092244d83d07dce556c8f15279a,
    read-only, and pushed at once. It sets:
    - Window B (reference dates from December 1).
    - Candidates: weights 1 (through the step), 0.75, 0.5 and 0.375, each
      at its leave-one-season-out narrowing.
    - Comparator: weight 0.25 at narrowing 0.7, the live arm.
    - The live cap on every arm.
    - Submission's four tests: the interval below 0, log no more than
      0.010 worse, better in two of three seasons, 95% coverage at least
      0.90.
    - Predictions P1 to P5.

- 2026-11-11 (07:10 UTC): THE CAP'S LEVEL ON THE ORACLE: IT RESPONDS AS THE
  GROUNDHOG DOES, SO NOTHING HERE ARGUES AGAINST `larger` FOR BOTH. Ely
  decided `larger` for both members at 10x and offered the PC to test the
  Oracle first (Decided, same day). C0's weeks are on the lab Mac, so
  amendment 2 (AMENDMENT2.txt, f6ea323a, frozen 07:06:50 UTC and pushed in
  5ae7857f before its first score) uses what the PC has: the Oracle's and
  the Groundhog's own rounds of 2026-10-10, 10-17 and 10-24, the last
  before the cap, as submitted, with truth through 10-31 (hub a73013aa).
  That gives 465 state cells per member, the same cells for both.
  Records in
  [model-cap-both-halves-2026-11/](model-cap-both-halves-2026-11/README.md):
  - At 10x, the larger level against the three-week mean, relWIS:
    Oracle 0.6595 to 0.6796, +0.0201 [+0.0088, +0.0327]; Groundhog 0.6279
    to 0.6496, +0.0217 [+0.0117, +0.0330]. The Oracle's difference less
    the Groundhog's is -0.0016 [-0.0056, +0.0029] (2,000 resamples of the
    states). Log scale: +0.0040 and +0.0030.
  - 95% coverage rises a little for both members (Oracle 0.968 to 0.972,
    Groundhog 0.981 to 0.989). In October both members' bands were too
    wide (0.991 and 0.996 with no cap), so the tighter limit scored
    better.
  - 10-24 is the one round on today's Oracle settings (weight one
    quarter, narrowing 0.7). There the cost is +0.0049 (0.6219 to 0.6268),
    against +0.028 and +0.020 on 10-10 and 10-17.
  - The rule: no concrete reason against `larger` for both members. The
    Oracle loses about 0.02, but the Groundhog loses the same. Predictions
    P1 to P3 hold.
  - Coverage decides the sign, not the month (App's reading, updated
    07:30 UTC). This lane checked it on Part 1's cells by as-of month
    (Groundhog, 10x). The larger level costs where the band capped on the
    mean already covered about 0.9 at 95%: October and November 2023,
    +0.031 and +0.022, coverage 0.89 and 0.90. It gains where that band
    undercovered:
    - November and December 2024: -0.024 and -0.034, coverage 0.74 and
      0.68.
    - November and December 2025: -0.068 and -0.033, coverage 0.62 and
      0.70.
    These October rounds covered 0.968 (Oracle) and 0.981 (Groundhog), so
    a cost was to be expected for both members. Over the three seasons
    the larger level gained 0.0135 at 10x. The Oracle reacts to the level
    as the Groundhog does, so that evidence is the best guide for both,
    but the Oracle's own gain is inferred, not tested. Part 2, on C0's 84
    weeks, stays as registered.
  - The Oracle is moving into the undercovering regime. These are App's
    figures, checked here after the scores, outside the rule:
    - Truth above the 97.5% quantile capped on the mean, by round: Oracle
      0.5%, 3.9% and 6.7% of cells; Groundhog 1.4%, 1.9% and 2.9%.
    - Submitted round 10-31, h0: 6 of 47 Oracle states above it (95%
      coverage 0.872); the Groundhog 4 of 52 (0.923).
    - The 10-31 data: 46 of 52 states have the last week above the
      three-week mean (median 1.32). Eight are at 1.5x or more: Delaware
      2.09, Idaho 1.74, South Dakota, DC, New Jersey, Alabama, Arkansas
      and New York (1.51 to 1.60).
  - App reproduced amendment 2 on Ely's laptop from its own hub clone at
    a73013aa, and the report is byte-identical. It also ran Submission's
    knob through app/ui/pipeline.py on these rows: `larger` and `mean`
    give exactly S10-RX and S10-R3, and the run record names level
    larger for both members.
  - App's post hoc subset, one of about 20 it looked at, not rechecked
    here and not weighed: in states whose last week was over 1.5x the
    mean, the gap is +0.0247 [+0.0046, +0.0481] at 10x. Nearly all of it
    is from 10-10, on the Oracle's old settings, and it reverses on
    10-24, where 2 states qualify.
  - Submission's table of 2026-11-04 uses a different measure (corrected
    07:30 UTC; at 07:10 this lane called the gap unexplained). That table
    is relative skill against every team's files, pairwise and scaled to
    FluSight-baseline (submission.md, Now, 2026-11-04). Amendment 2 is a
    ratio of sums against FluSight-baseline. So report_amend2.txt's
    "consistency" line compares unlike measures. App found the per-cell
    WIS identical in the two scorers. Uncapped, Submission's Groundhog
    reads 0.767 against 0.7751 here.

- 2026-11-11 (05:10 UTC): THE CAP ON BOTH HALVES, AMENDMENT 1: A LOWER HALF
  BALANCED IN ADMISSIONS DOES NOTHING THE LEVEL HAS NOT ALREADY DONE. Ely,
  reading the entry below: after a jump like Delaware's the bottom half can
  be wider than the capped top, which looks wrong and may cost WIS; look at
  it before the 2026-11-11 run. AMENDMENT1.txt (c8db37b6, frozen 05:05:59
  UTC, pushed in 9c63e563 before its first score) adds the gentlest rule:
  below the median, pull in only where the 95% band is wider below than
  above in admissions, just far enough to even it (BN). Groundhog, same
  17,116 cells, records in
  [model-cap-both-halves-2026-11/](model-cap-both-halves-2026-11/README.md):
  - Against the shrink alone at the same cap and level: 10x R3 -0.0002
    [-0.0014, +0.0011], 10x RX +0.0003, 15x R3 +0.0003, 15x RX +0.0001.
    Neutral on WIS, with a little coverage lost (10x R3 0.904 to 0.888).
    It helps in November (10x R3 0.5991 to 0.5951) and costs in October
    2023, though half as much as the log-scale balance did.
  - The level already evens the band in the rise. The h0 width below the
    median over the width above, November, 10x: 1.12 on the three-week
    mean, 0.82 on the larger of last week and the mean; 0.50 at 15x on the
    larger. With that level, BN acts in 4.3% of location-weeks at 10x and
    0.7% at 15x.
  - Predictions H1, H2, H4 and H5 hold; H3 fails (coverage at 10x R3).
    The rule recommends no BN arm.
  - For the Groundhog, then: the level is the fix, and nothing below the
    median adds to it. The Oracle is untested here, and its lower half is
    the wider one after the cap (submission.md, 2026-11-04: 1.09 at 10x).

- 2026-11-11 (02:50 UTC): THE TAIL CAP ON BOTH HALVES, THE GROUNDHOG HALF:
  THE LEVEL MATTERS, NOT THE LOWER HALF. Scored after the freeze (entry
  below), per the prereg; records in
  [model-cap-both-halves-2026-11/](model-cap-both-halves-2026-11/README.md)
  (README, report.txt, RUNLOG.md). Gate: the record reproduces exactly
  (0.6802, 0.6272, 0.6448, pooled 0.6423 on 17,116 cells); code check
  clean in all three seasons.
  - The level. Taking the larger of the last week and the three-week mean
    (RX) beats the three-week mean at both caps: 10x -0.0135 [-0.0220,
    -0.0053] pooled (0.6642 to 0.6507), -0.028 on the first 8 weeks of
    each season, -0.042 on the corrected-seed windows; 15x -0.0055
    [-0.0099, -0.0014] (0.6491 to 0.6437). 95% coverage rises (10x 0.904
    to 0.923). The one cost is October 2023, where the tight cap had
    helped (Sep-Oct 0.8555 to 0.8865).
  - The lower half. The mirror (M) and the separate exponent (B) gain a
    little against the one-sided shrink at the same cap (10x R3: -0.0030
    and -0.0050). They lose on the log scale and lower 95% coverage (10x
    0.904 to 0.884 and 0.876), most in October 2023, where the truth
    already fell below the band. The lower narrowing (LN) is -0.0003
    [-0.0065, +0.0070] with 95% coverage 0.867 at 10x.
  - Predictions: G1, G5 and G7 hold; G2, G3, G4 and G6 fail (README).
  - The rule. At 15x, S15-RX passes every test and is RECOMMENDED. At 10x
    no arm passes: every 10x arm fails the EARLY 95% coverage floor of
    0.85, where production stands at 0.778. So S10-R3 stays. Outside the
    rule: S10-RX fails only that floor (0.843), and it beats production
    pooled, in two of three seasons, early, on the corrected-seed windows,
    on the log scale and in coverage; 2023-24 is +0.0027. No lower-half
    rule passes at either cap.
  - For Ely (Open, same time): the level is one setting per location for
    both members, and the Oracle half (Part 2) waits for the lab Mac's
    research tree.

- 2026-11-11 (02:33 UTC): THE TAIL CAP ON BOTH HALVES, PRE-REGISTERED
  (warm start task 3, Ely's go of 2026-11-10; Ely's item of 2026-11-04 and
  the Submission lane's handoff of 2026-11-04 19:11 UTC, submission.md).
  Frozen 2026-11-11 01:31 UTC, before any score:
  [model-cap-both-halves-2026-11/prereg.txt](model-cap-both-halves-2026-11/prereg.txt),
  sha256 67262c94...a0d (`prereg.txt.sha256` beside it), with the
  screen's script `both.py`.
  - Arms: production's location-wide shrink above the median (S), plus
    one of three rules below it: the same exponent (M, the mirror); a
    separate exponent, just enough that once the cap acts the 95% band is
    no wider below the median than above it on the log scale (B); or a
    fixed 0.7 lower narrowing (LN). Each at 10x and 15x, on the level as
    the three-week mean (production), the last week, or the larger of
    the two: 24 arms and no cap.
  - The Groundhog half runs now, post hoc on this lane's Groundhog retro
    of 2026-11-10 (the record, reproduced exactly on dev f05e70f7, new id
    9477f398; the stored forecasts' sha256 are in the prereg). The Oracle
    half is written in the same file and runs on C0's 84 stored weeks once
    the lab Mac's research tree is on the PC.
  - Predictions G1 to G7 and the decision rule are in the file. The rule
    recommends a lower-half rule and a level at each cap and leaves 10x
    against 15x to Ely and the PI.

- 2026-11-10 (15:42 UTC): APP'S OPEN ITEMS FOR THIS LANE (App's plan,
  Ely's go of 2026-11-10). Written on the branch
  `model/app-open-items-2026-11-10` while #101 (dev to main) is open.
  - MO-20 (G12), the two-strain record on the Models tab, traced. Both
    figures come from the full-grid ensemble gate of August 2026, on the
    seal of 2026-08-19: 2023-24, 2024-25 and 2025-26 pooled, 52
    jurisdictions, 3 replicates, 10,000 particles, vintage-true, before
    the donor-pool exclusion. Sources: docs/archive/RELEASE-1.0.md (the
    seal table, and the ledger's two-strain entry: "equal thirds scored
    0.7189 against the two-member 0.7039"), and the Models text of
    ef13821b (2026-08-21).
    - 0.704 (0.7039) is the two-member blend: the single-strain SIHRS
      fitted by the Liu-West filter, and the analogue, 50/50, unfitted
      (the 1.0 and 1.1 releases' submitted ensemble, since retired).
      15,460 cells (6,063, 4,922 and 4,475 by season); 0.847, 0.651 and
      0.691 by season before the exclusion. After the exclusion the
      same blend is 0.678.
    - 0.719 (0.7189) is not the two-strain model alone. It is the
      equal-thirds three-member ensemble: the single-strain Liu-West
      filter member, the analogue and the two-strain SIHRS at one third
      each, "on identical full-grid cells" (ef13821b). The record does
      not give that cell count or the by-season figures, and the
      three-member blend was never re-scored after the exclusion.
    - The two-strain model's own full-grid figures are the turn gate,
      0.953 against the single-strain Liu-West filter member's 0.993 on
      1,248 turn cells, and the plateau season 2023-24, 0.968 against
      1.023. No
      pooled three-season figure for it alone is in the repository.
    - The per-cell results and harnesses are in the lab's private
      archive, not in this repository (RELEASE-1.0.md, "Where the
      evidence lives"), so the cells behind 0.719 cannot be checked
      from here. The two figures stay in the record, dated 2026-08.
    - For App: the bar label "Two-strain SIHRS 0.719"
      (app/ui/routes/models.py, since 96d927de of 2026-09-27) gives the
      three-member ensemble's score as the two-strain model's own. The
      August text was right: "the equal-weight three-member ensemble
      scored 0.719 against 0.704 for the two-member blend". Suggested
      bars: "Ensemble with it (equal thirds)" 0.719 and "Ensemble
      without it (50/50)" 0.704, both "seal of 2026-08-19, three
      seasons, before the donor-pool exclusion".
  - HM-01: the Groundhog's figure of record is the size-matched form's
    0.642 (pooled 0.6423; 0.680, 0.627 and 0.645 by season; 17,116
    cells, FluSight's cell rule; `flubnf groundhog retro all --aux
    flusurv`, hub 3a83d410). That form has shipped since 2026-10-23
    (entry of that day below). 0.660 (0.6604) is the own-state form
    without size weighting, shipped 2026-10-15 to 2026-10-23 and
    submitted 2026-10-24. On dev fd76172c, Home, Models, Methods and
    README already give 0.642 (G11, #65). Still on 0.660 or the earlier
    form: docs/FLUSIGHT-2026-27.md line 92 and its method row
    (line 88: no size-matched donors); CITATION.cff line 38 and its
    method text (lines 31 to 35); docs/ORACLE-SIHRS.md line 286 ("the
    shipped own-state form's"); docs/SITE.md lines 115 to 117 (the
    labels).
  - FC-13 (G26): agreed, the run-wide rule should keep precedence. It is
    a run setting applied to both members alike, while a zero-anchor
    choice is the Groundhog's alone. If the state's choice won, the two
    members would anchor that state differently under a rule the run
    says covers it. Under the rule a covered state gets "Both from the
    week before", which for the Groundhog is the same in effect as
    Extend: the newest positive week, with the donor ratio spanning the
    zero weeks. Nothing shipped rests on this: data.trailing_zero ships
    "keep", and no zero-anchor rule ships. The precedence holds as long
    as the box offers only what applies and the record says what was
    applied (#85, #89). A run of 3 or more zeros is not covered
    (MAX_CARRY 2; covering_rules uses tail_flags), so it keeps its own
    choices, which is right.
  - FC-14: missing.py should keep the zero-anchor rows out of
    aside_weeks. The 0 is a reported week that stays on the observed
    line and in scoring, not a week set aside. But no zero-anchor rule
    anchors on that 0, so the fan should not start from it:
    - Extend: from the newest positive week and its value, as for a
      set-aside, with the zero weeks left on the observed line.
    - Level: anchored at the zero week's date on the mean of the newest
      4 weeks, a value the chart does not have. Start at horizon 0, with
      no connector.
    - Blend and the Poisson fallbacks have no single anchor. Start at
      horizon 0, with no connector.
    The flag row names the rule and the week. The engine's note gives
    the anchor only as text.
  - Seasons part-way through on the PC: none. No `run_meta.json`, week
    `engine.json` or Sandbox experiment exists in any of the four FluBNF
    copies here, nor in %TEMP%: the Engine session's clone
    (`app\state\logs` only), this lane's clone (no state),
    `%LOCALAPPDATA%\FluBNF\flubnf` (no state) and `D:\Projects\flubnf`
    (`main` 375f56a8 of 2026-09-29, `app\state\logs` only). No
    `FLUBNF_STATE_DIR` is set for the account. So no resume across
    engines can be refused here yet.
  - Not started, waiting on Ely: remaking the shipped replays on the
    public engine on the PC, after the 11-18 comparison.

- 2026-11-10 (04:40 UTC): THE GROUNDHOG'S FLAT SMALL STATES (Submission,
  2026-11-05): NOT A DEFECT AND NOT THE PIN. THE GROUNDHOG HAS NO TREND
  TERM, SO EVERY STATE GETS THE CALENDAR'S RISE. Record:
  [model-groundhog-flat-states-2026-11-09/](model-groundhog-flat-states-2026-11-09/README.md).
  This is a diagnosis, not a screen: no forecast or variant was scored.
  - Round 2026-11-07 reproduced here, engine-free, from the hub's target
    file of 2026-11-04 (fcc3c636) cut at 2026-10-31, with the shipped
    Groundhog. The medians equal the submitted file to rounding (Alaska
    14, 19, 26, 36; Montana 30, 48, 73, 97; Washington 230, 355, 540,
    766) and Hawaii's left-out 58, 80, 104, 141.
  - Why: the median ratio blends the calendar-matched admissions donors
    (epiweek 44 within 2 weeks, seasons 2022-23 to 2025-26) half and half
    with FluSurv-NET's. A state enters only through its anchor, the size
    kernel (both its level) and its own past seasons at this week (a
    quarter of the blend). Nothing reads its recent trend. Four weeks past
    the anchor, FluSurv-NET's median ratio is 2.98 for every state and the
    other states' is 2.9 to 3.6. So implied weekly growth to h3 is 1.27
    to 1.38 in the middle 80% of the 52 states (median 1.34), against
    observed 1.10 to 1.54 over the last three weeks (median 1.26). Rank
    correlation between the two: -0.10.
  - The four, as observed growth per week, then the 4-week ratio from own
    seasons / other states / FluSurv-NET, then the Groundhog's growth per
    week to h3:
    - Hawaii: 0.89; 1.85 / 3.39 / 2.98; 1.27. It peaked on 10-17, off
      the calendar.
    - Alaska: 0.97; 2.80 / 3.62 / 2.98; 1.32.
    - Montana: 1.01; 6.66 / 3.47 / 2.98; 1.38.
    - Washington: 1.12; 8.92 / 2.94 / 2.98; 1.44. All four of its past
      seasons rose 2 to 23 times from early November.
  - Not these: the to_date pin is the Oracle's seed stage, and the
    Groundhog has none. Every anchor is the state's newest week (no lag,
    no note). The donors are as registered.
  - What follows: wherever a season runs off the calendar or stalls, the
    Groundhog keeps forecasting the calendar's rise, round after round
    (Hawaii has run 1.3 to 2.3 times high since its peak, per
    submission.md). Until a method changes, the guard is Submission's
    pre-submission review for 2026-11-11: any rise where the data are
    flat or falling. On the 10-31 data, the states at or below 1.05 per
    week over three weeks were Hawaii, Alaska, Vermont and Montana.
  - A lead for Ely, not a change: a trend-matched donor weight, the size
    kernel's twin, which weights donors by how close their own trailing
    3-week growth is to the state's. It would be screened engine-free on
    the Groundhog's retro seasons (hub 3a83d410, the 17,116-cell record,
    leave-one-season-out), under a pre-registration frozen before any
    score. No variant of it has been scored.
- 2026-11-10 (04:40 UTC): THIS LANE MOVED TO ELY'S WINDOWS PC (Ely,
  2026-11-09: the lab Mac is needed by other lab members). The PC has an
  i7-12700KF (12 cores, 20 threads), 32 GB and an RTX 4070 Ti. Nothing
  came across from the lab Mac: no memory, no scratch folders, no
  research tree.
  - Set up so far: this lane's own clone, `%USERPROFILE%\GitHub\flubnf-model`
    on `dev`, with the identity set (the Engine session has its own clone,
    `%USERPROFILE%\GitHub\flubnf`). Its console venv runs Python 3.11.9
    (numpy 2.4.6, pandas 3.1.1). A sparse partial hub clone,
    `%USERPROFILE%\GitHub\FluSight-forecast-hub-model`, holds target-data,
    auxiliary-data, hub-config and four model-output folders.
  - G21 (#79) has landed: replays, season reports and `engine_update.json`
    now follow FLUBNF_STATE_DIR. The Sandbox part is left for Ely.
  - 2026-11-10 (07:54 UTC): `engine-public` is merged into `dev` (#61,
    def45db), and this clone is at that commit. A `dev` copy that records
    no engine now runs the public engine; the private one runs only with
    `FLUBNF_ENGINE=private`. `main` is unchanged, so the weekly round stays
    on the private engine. Every replay this lane runs names
    `FLUBNF_ENGINE`, since a season begun on one engine is refused on the
    other. On the PC, the private engine is in (engine.md, 2026-11-09:
    2fdadee0 at `%LOCALAPPDATA%\FluBNF\PyBNF-pf`); the public venv
    followed (next item).
  - 2026-11-10 (21:05 UTC): SET UP AND CHECKED, both engines in (the
    Engine session's install, engine.md 16571001). On `dev` f05e70f7,
    while the Engine session's three gate runs held most of the cores
    (so the times below carry that load):
    - Builds. Private: 2fdadee0 on `feature/particle-filter` at
      `%LOCALAPPDATA%\FluBNF\PyBNF-pf`, bngsim 0.15.1, venv
      `%USERPROFILE%\.venvs\flubnf-engine`. Public: lanl/PyBNF 8410f794
      (pybnf 1.8.1 from its wheel), bngsim 0.15.1, Python 3.12.10,
      `%LOCALAPPDATA%\FluBNF\venv-public`. The console venv stays on
      Python 3.11.9. Perl is the machine-wide Strawberry Perl.
    - `flubnf doctor`: 15 ok, no warning, under each of
      `FLUBNF_ENGINE=private` (build 2fdadee0, the production build) and
      `public` (8410f794, the pinned build). `engine_lock.py check`:
      "public engine ready: pybnf 1.8.1 from
      pybnf-1.8.1-py3-none-any.whl, bngsim 0.15.1".
    - A trap on this PC: a shell started before the Engine session's
      install still carries the old FLUBNF_HUB and FLUBNF_PYBNF (under
      `Documents\GitHub`, a fork at eab31c71), and doctor under private
      then fails ("older than this console"). A new window reads the
      account's values; an older shell must take them from the User
      variables first, as this lane's runs did.
    - Test baseline, CI contract (`FLUBNF_HUB=/nonexistent`,
      `pytest tests app/tests -o addopts=""`): 12 failed, 4,660 passed,
      349 skipped, 13 minutes. Nine expect a machine with no engine, and
      this PC has both (test_no_engine 5, test_datasets_ui 2,
      test_retro_archive 2). One needs `bash` on the PATH
      (test_reinstall_script). Two pass when run alone
      (test_retro_fit_level's midweek stop, 3 of 3; test_results_prep's
      versions), so order or load, not this PC. The lab Mac's baseline
      was 22.
    - The Groundhog record reproduces exactly: `flubnf groundhog retro all
      --aux flusurv` on hub 3a83d410 (this lane's hub clone), with
      `FLUBNF_ENGINE=public` named (the Groundhog fits nothing): 0.6802,
      0.6272 and 0.6448, pooled 0.6423 on 17,116 cells; coverage 50/80/95
      0.500 / 0.785 / 0.936. 17 minutes.
    - Found on the way: that command writes its seasons to the clone's
      `app\state\groundhog` and its FluSurv cache to `app\state\flusurv`
      whatever FLUBNF_STATE_DIR says (app/core/groundhog.py `STATE`,
      flubnf/flusurv.py `CACHE_DIR`), so G21 does not cover it (For
      other lanes).
    - Still not here: the lab Mac's research tree (warm start 4.7), so
      nothing post hoc on C0 yet.

- 2026-10-26 (00:39 UTC): THE ORACLE SIHRS WIDTH SCREEN'S RECORDS ARE IN THE
  REPOSITORY (Ely: "make sure your results are visible to the Team agent
  through the repo"):
  [model-oracle-width-screen-2026-10/](model-oracle-width-screen-2026-10/README.md),
  beside the Groundhog's
  [model-groundhog-hist-ceiling-2026-10-25/](model-groundhog-hist-ceiling-2026-10-25/README.md).
  For the Team agent's review of this lane's entries of 2026-10-22 to
  2026-10-25 (the width screen, its recommendation, the historical
  ceiling). The folder holds:
  - prereg/: PREREG.md and amendments REG, 1, 2 (X) and 3 (the ceiling),
    byte-identical to the frozen files; `shasum -a 256 -c SHA256SUMS`
    verifies all five.
  - scripts/: the replay launcher, the scorers (checks A to C, A' to C',
    A3 to D3) and every script that printed a reported number, including
    two run inline before and saved now (c0_early.py and h_extra.py, each
    re-run and equal to its report).
  - reports/: the full outputs.
  - data/: week-level sums for every arm and rule. Pooled relWIS, coverage
    and the week-cluster bootstrap are functions of these; the README's
    example recomputes the pairing's interval, -0.0060 [-0.0140, -0.0004].
  The per-cell tables (1.3 million rows for C0) and the stored samples stay
  on the lab Mac, on request. Research files, not runtime: 1.6 MB, under
  docs/, which no test reads. In the copies the lab's home directory is
  written `~`, and one failed first run's traceback is replaced by a note
  (README). The two record lines below that said the records stay on the
  lab Mac now point here.

- 2026-10-25 (23:50 UTC): THE HISTORICAL CEILING ON THE ORACLE'S 84 WEEKS: IT
  DOES NOT PASS FOR 2026-10-28, ON THE RULE WRITTEN FIRST (amendment 3,
  de645b23, frozen 23:41 UTC; announced above). So by the Submission
  notes' plan of 21:02 UTC, Wednesday runs the shrink at 15x alone and the
  ceiling waits for 11-04 at the earliest. It fails on two counts:
  - In the October as-ofs, the Wednesday analog, the pairing loses to the
    shrink alone (P3a): 0.790 against 0.778, +0.0125 [+0.0016, +0.0329].
  - The pairing's 95% coverage falls more than 0.010 below the shrink's
    (rule (iii)): -0.012 on all weeks, -0.014 on the early weeks.
  Everything else holds: P1, P2a, P2b, P3c and P4, and rules (i), (ii)
  and (iv). This agrees in direction with the Groundhog's screen
  (laptop, 23:50 UTC), where the pairing costs a little in
  September-October.
  How it was scored: post hoc on C0's stored weeks, no engine time. The
  knob's own functions on main a99d53d, in the pipeline's order
  (history_ratios on that week's vintage, history_limits,
  clip_rows_by_horizon, then cap_rows). 17,466 state cells; relWIS is
  natural / log. "early" means the first 8 scoreable weeks of each
  season, 24 weeks; "Oct" is the 4 October as-ofs of 2023-24.
                          relWIS          c95    h3>30x  early (c95)     Oct
    none                  0.6682 / 0.6987 0.916  10.0%   0.6715 (0.929)  0.861
    clip 15x              0.6680 / 0.7000 0.907   0.0%   0.6715 (0.898)  0.831
    shrink 15x            0.6705 / 0.7069 0.898   0.1%   0.6781 (0.867)  0.778
    clip 10x              0.6716 / 0.7034 0.895   0.0%   0.6799 (0.858)  0.811
    maximum alone         0.6626 / 0.6985 0.899   6.0%   0.6705 (0.899)  0.845
    0.975 alone           0.6760 / 0.7098 0.851   0.0%   0.6939 (0.806)  0.835
    maximum + shrink 15x  0.6645 / 0.7035 0.886   0.1%   0.6745 (0.853)  0.790
    maximum + clip 15x    0.6629 / 0.6995 0.894   0.0%   0.6713 (0.880)  0.830
    maximum + shrink 10x  0.6751 / 0.7153 0.865   0.1%   0.6985 (0.783)  0.746
  Week-cluster bootstrap, 2,000 resamples, natural | log:
    pairing - shrink 15x      -0.0060 [-0.0140, -0.0004] | -0.0034 [-0.0062, -0.0008]
        early                 -0.0036 [-0.0073, -0.0007] | -0.0052 [-0.0105, -0.0002]
        October               +0.0125 [+0.0016, +0.0329] | +0.0088
    pairing - clip 15x        -0.0035 [-0.0130, +0.0032] | +0.0036 [-0.0007, +0.0077]
    maximum - none            -0.0056 [-0.0139, -0.0001] | -0.0002 [-0.0028, +0.0018]
    maximum + clip - shrink   -0.0075 [-0.0161, -0.0007] | -0.0074 [-0.0119, -0.0031]
        October               +0.0522 [+0.0270, +0.0845]
  Predictions:
  - P1 holds (the maximum alone, above).
  - P2a holds: the pairing is 0.90% below shrink 15x.
  - P2b holds: within noise of the clip 15x.
  - P3a FAILS: the October loss above.
  - P3b (reported only): 0 of 4 October as-ofs had the maximum above 15x
    at h1 to h3. The 2023-24 as-ofs read 2022-23 alone, so the October
    ceilings were 5.2x, 8.7 to 12.4x, 15.6 to 25.4x and 20.3 to 37.8x at
    h0 to h3, against 11.7, 19.5, 26.2 and 37.8x on last week's live
    vintage.
  - P3c holds: 99% of the gain is from as-ofs dated November to January
    (September-October -2%, February to May 3%).
  - P4 holds: the 0.975 ceiling drops 95% coverage to 0.851 and is worse
    on the log scale.
  This lane's Q1 FAILED. The maximum changed far more blocks than I
  predicted: 21% at h0, 30% at h3, and 40% to 68% in October (the 97.5%
  quantile itself in 14% to 22%, and 29% to 51% in October). The
  Oracle's 99% and 97.5% levels run past history's maximum often, most
  in the early weeks. Q2 and Q3 held.
  Reading:
  (1) The pooled gain sits where the live round is not:
      - By season, the pairing minus the shrink is -0.026 in 2023-24
        (history from one season), -0.003 in 2024-25, and +0.0003 in
        2025-26.
      - 2025-26 reads three seasons of history, the nearest to the live
        round's four. There the ceiling touched 10% of h3 blocks, against
        45% in 2023-24.
  (2) In October the pairing loses at every horizon, by the mechanism
      the Submission notes found in last week's file:
      - The ceiling pre-clips h3, so the shrink needs a milder exponent
        and leaves h0 to h2 a few percent wider. The typical 97.5% over
        the median is 2.11 against 2.06 at h0, 3.11 against 3.00 at h1,
        4.83 against 4.71 at h2, and equal at h3 (7.29).
      - In October the narrowing is what scores.
      - The October subset is 4 weeks of one season, with ceilings
        tighter than the live round's, but the live file would move the
        same way.
  (3) Coverage: the pairing is below the shrink alone in every season
      (0.930 against 0.946, 0.874 against 0.890, 0.849 against 0.852)
      and at every horizon.
  (4) The clip forms:
      - The maximum alone is the best arm on the natural scale, with the
        shrink's coverage, but leaves 6.0% of h3 cells over 30x.
      - With the clip at 15x it clears the gate and beats the shrink
        alone on both scales, but loses to it in October, +0.052.
      - Every clip form loses to the shrink in October.
  (5) The vintage against the settled truth:
      - Pooled, the scores differ by +0.0003 [-0.0007, +0.0013].
      - The ratios are identical in 54% of week-horizons, but the maximum
        is an extreme statistic: 10% of week-horizons differ by more than
        16%.
      - One reporting spike sets a whole window: Ohio's 218 admissions in
        the week of 2023-05-20, between 17 and 14, is the h0 and h1
        maximum (12.3x, 12.1x) of the May 2026 as-ofs (the Groundhog
        found it too).
      - A spike can only loosen the ceiling, so it errs toward doing
        nothing.
  (6) Code:
      - No defect found. The comparators equal C0's cells exactly.
      - An independent implementation of the ratios equals history_ratios
        on every week, at both levels and from both sources.
      - Every touched block obeys its limit and the code's own count.
      - The no-limit identity holds, and the unit tests pass (163).
      - The two Submission-lane notes in the laptop entry (the ISO week
        53 distance, and the silent skip when the truth read fails) are
        the two this lane found.
  (7) A correction to amendment 2 (the exclusion arm X):
      - Its "September to November" rows were the 14 as-of weeks dated
        September to November, not the C0 reading's 24 early weeks, as
        the amendment said.
      - Re-read on the 24 weeks, the primary form is worse than the
        shrink at 15x at every n: X40 +0.0095 [+0.0025, +0.0165] up to
        X15 +0.0727. The conclusion is unchanged.
  What this lane recommends:
  - 10-28: the five override values of 2026-10-23 as they stand (seed
    season_total_early, weight 0.25, narrowing 0.7, output.tail_cap 15,
    output.tail_mode shrink), no ceiling.
  - 11-04: no case on these seasons to add the ceiling in November
    either. Its gain is 2023-24's, a season whose ceiling came from one
    history season. In 2025-26, the season most like the live one, it
    changes nothing and costs a little coverage. Ely's call.
  Records: in the repository,
  [model-oracle-width-screen-2026-10/](model-oracle-width-screen-2026-10/README.md)
  (AMENDMENT3_HIST.md, hist_arm.py, report_hist.py, report_H.txt,
  report_H_extra.txt, report_H_argmax.txt, report_X_early24.txt, and the
  week sums); the per-cell tables (arms/H_C0.pkl) stay on the lab Mac.

- 2026-10-25 (23:50 UTC, laptop): THE HISTORICAL CEILING ON THE GROUNDHOG'S
  RETRO SEASONS: THE PAIRING IS SUPPORTED BY THE PRE-REGISTERED RULE, AND
  FOR THE GROUNDHOG IT IS FREE RATHER THAN A GAIN (Ely's request in chat;
  the Submission lane's handoff of 2026-10-25). Pre-registration c9587ab5
  (FluBNF-local research/groundhog-hist-ceiling/, frozen at 23:40 UTC
  before any replay of this screen), predictions G1 to G6 and the rule
  written first. The Groundhog's own retro on dev fafa1db in the shipped
  kernel form, every vintage of 2023-24 to 2025-26 (and 2026-27's four
  weeks, supplementary), hub 3a83d410; it reproduces the record exactly
  (0.6802, 0.6272, 0.6448, pooled 0.6423 on 17,116 cells). Then the
  pipeline's own order on every week: hub rows in whole admissions, the
  ceiling at the maximum with the ratios from that week's vintage
  (history_ratios, history_limits, clip_rows_by_horizon), then cap_rows.
  Three seasons, 17,116 state cells; relWIS natural / log, coverage 50 / 95:
    none (hub rows)      0.6423 / 0.6249   0.519 / 0.946
    clip 15x             0.6433 / 0.6261   0.519 / 0.939
    shrink 15x           0.6491 / 0.6311   0.508 / 0.928
    maximum alone        0.6419 / 0.6261   0.517 / 0.931
    maximum + shrink 15x 0.6478 / 0.6311   0.507 / 0.917
    maximum + clip 15x   0.6428 / 0.6271   0.517 / 0.926
  September-October (2023-24's 772 cells; the only October as-ofs among
  the three seasons), relWIS / cov95: none 0.978 / .916, clip 15x 0.967 /
  .916, shrink 15x 0.935 / .909, maximum 0.975 / .916, maximum + shrink
  0.937 / .909, maximum + clip 0.967 / .916. November (2,012 cells): none
  0.542 / .949, clip 0.548 / .913, shrink 0.561 / .867, maximum 0.542 /
  .940, maximum + shrink 0.561 / .867, maximum + clip 0.548 / .910.
  December on: every arm 0.652 to 0.658. 2026-27's four weeks (156
  cells): shrink 0.757, maximum + shrink 0.761, none 0.806.
  Week-cluster bootstrap, 2,000 resamples (negative = first arm better):
    maximum - none          -0.0004 [-0.0031, +0.0019]; Sep-Oct -0.0032 [-0.0058, -0.0016]
    maximum - clip 15x      -0.0014 [-0.0043, +0.0013]; Sep-Oct +0.0078; Nov -0.0062
    max + shrink - shrink   -0.0013 [-0.0039, +0.0009]; Sep-Oct +0.0015 [+0.0004, +0.0033]; Nov -0.0006
    max + shrink - clip 15x +0.0045 [-0.0008, +0.0099]; Sep-Oct -0.0308
    max + clip - clip 15x   -0.0005 [-0.0033, +0.0018]
    shrink 15x - clip 15x   +0.0058 [+0.0012, +0.0109]
  Reading. (1) The pairing passes every registered test (no worse than
  the shrink pooled or in any season; Sep-Oct within 0.005; coverage at
  least 0.90 and 0.40; code clean), and all six predictions hold. Its
  gain over the shrink alone is all one month, December 2023 (2023-24
  -0.0074; 2024-25 and 2025-26 0.0000), and in October it costs a little:
  +0.0015 on 2023-24's October weeks, +0.004 on this season's four. So
  the Groundhog does not stand in the way of the pairing, and does not
  argue for it; Wednesday's call rests on the Oracle's 84 weeks. (2) The
  maximum alone is within noise of none, as the Submission lane found
  post hoc (its 0.6406 against 0.6423 used the final truth; here,
  through the pipeline's own rows, 0.6419 against 0.6423), but it costs 95% coverage (0.946
  to 0.931) and 0.001 on the log scale, and it costs in a season that
  outgrows its history: 2024-25 +0.0020, December and January at the
  record peak (Pennsylvania, Massachusetts, Ohio, Michigan, h2-h3),
  against 2023-24 -0.0077. The live round reads four earlier seasons,
  2024-25 among them, so its ceiling is looser than any replay's. It does
  not clear the gate alone (h3 blocks over 30x: none 3.8%, maximum 2.4%,
  shrink 0.11%, pairing 0.04%). (3) Where it acts it trims the top: it
  changes 27% of state blocks (Sep-Oct 59%), 38% of those only at the
  0.99 and a further 26% from the 0.975 up, the 97.5% quantile down by a
  median 9%. (4) The vintage against the final truth: the same ratios in
  most cells, different in 66 of 97 weeks (mostly 2023-24: its vintages
  start a week later, and the final carries Ohio's 2023-05-20 spike, 218,
  12.3x at h0 in late-April windows against 2.6x in the vintage); scores
  -0.0003 [-0.0009, +0.0002]. 2023-24 reads history from 2022-23 and the
  spring of 2022 only, and its ceiling falls to 1.0x at h3 in mid-January
  2024.
  Ratios of the ceiling (maximum, vintage), median over the season's weeks
  at h0-h3: 2023-24 3.0, 3.9, 5.0, 6.0x; 2024-25 and 2025-26 3.1, 4.4,
  5.6, 7.2x; September-October 2023 3.1-5.2x at h0, 16-38x at h3; this
  season's weeks 3.5-11.7x at h0, 19.7-37.8x at h3. At the 10-17 vintage
  the h0 and h1 maxima (11.7x, 19.5x) are Puerto Rico on 2024-11-02 (6,
  14, 15, then 137 and 228), the return of mandatory reporting after the
  2024 voluntary window, not epidemic growth; h2 and h3 (26.2x, 37.8x)
  are Oregon's real rise of November 2022 (6, 5, 32, then 51, 113, 376,
  542). A reporting artefact can only loosen the ceiling, so it errs
  toward doing nothing; whether the ceiling's history should leave out
  the 2024 voluntary window is a question for 11-04, not Wednesday.
  CODE CHECK: the ratios re-implemented independently from the written
  rule equal history_ratios on all 97 replay weeks at 1 and at 0.975 (194
  week-levels, 0 mismatches); every block the ceiling touched in every week
  equals the rule as written (whole admissions, monotone, the median and
  below untouched); tests/test_tailcap.py and app/tests/test_knobs.py pass.
  Three findings for the Submission lane are under For other lanes
  (2026-10-26, laptop). The full record (the pre-registration, the report,
  the run log, the scripts) is in the repository:
  [model-groundhog-hist-ceiling-2026-10-25/](model-groundhog-hist-ceiling-2026-10-25/README.md).

- 2026-10-25 (23:42 UTC): THE HISTORICAL CEILING ON THE 84 WEEKS, PRE-REGISTERED
  AND RUNNING (Ely's request in chat; the Submission lane's handoff of
  2026-10-25 under For other lanes, predictions P1 to P4). Amendment 3 to
  the screen's pre-registration, frozen at 23:41 UTC before any ceiling row
  was computed, sha256 de645b23 (AMENDMENT3_HIST.md, in the repository
  since 2026-10-26 under model-oracle-width-screen-2026-10/prereg/). Post
  hoc on C0's stored weeks, no
  engine time: the knob's own functions on main a99d53d
  (flubnf.tailcap.history_ratios, history_limits, clip_rows_by_horizon,
  then cap_rows), in the pipeline's order, the ratios from each week's
  vintage. Arms: the maximum alone, the 0.975 alone, the maximum + shrink
  15x, + clip 15x, + shrink 10x; against none, clip 15x, shrink 15x, clip
  10x; all 84 weeks and the early-week subset (the first 8 scoreable weeks
  of each season, 24, as in the C0 reading). The amendment makes P1 to P4
  operational and writes the pass rule for the 2026-10-28 round before any
  score: the checks pass, P1 to P3 hold (a miss in the favourable direction
  is not a failure), and the pairing is no worse than shrink 15x on both
  scales, in no season by more than 0.010, in 95% coverage by no more than
  0.010, and in the early weeks by no more than 0.005. Known before any
  score: the vintages start in 2022-02, so the 2023-24 as-ofs read history
  from 2022-23 alone (the live round reads four seasons), and the screen's
  only October as-ofs are the 4 of 2023-24. Checks on the smoke week
  2024-12-07 (scores not read) pass: the comparators equal C0's cells, an
  independent implementation of the ratios equals the code's, every
  clipped block obeys its limit and the code's own touched count. Result
  here well before Tuesday evening.

- 2026-10-24 (17:08 UTC): THE ORACLE SIHRS WIDTH SCREEN'S RECOMMENDATION,
  FOR THE TEAM REVIEW (beside the Groundhog's of 2026-10-23 00:40 UTC,
  laptop). All six arms are read: C0, R20, R22, HP, HS and G (post hoc),
  plus the trajectory-exclusion arm X. Pre-registration fd8f57d6 (frozen
  2026-10-22), amendment REG 51a85f76, amendment 1 (the boxes) affe3469,
  amendment 2 (X) 525ab77f; 84 as-of weeks of 2023-24 to 2025-26, 17,466
  scored state cells per rule, settled truth, FluSight's cell rule and
  baseline join; every arm passed checks A to C (the console's own scorer
  reproduced exactly on every cell). Pooled relWIS is natural / log;
  intervals are the week-cluster bootstrap, 2,000 replicates. Nothing is
  running on the lab Mac; the chain was stopped after HS, so the Mac is
  idle for Wednesday's freeze.
  1. FROM THE OLD REGISTRATION TO THE FORM OF 2026-10-28 (Ely's question;
     each step on the cells it shares with the first):
       registered member (to_date seed, w 0.5, no narrowing, no cap)
         0.749 / 0.805, 95% coverage 0.94; by season 0.766, 0.723, 0.778
       + Oracle weight 0.25          0.720 / 0.764
       + stage-rule seed            0.712 / 0.705 (2023-24 alone worse:
                                     0.828)
       + narrowing 0.7 (live 10-24)  0.668 / 0.699, coverage 0.92
       + shrink 15x (Ely's 10-28)    0.670 / 0.707, coverage 0.90; by
                                     season 0.690, 0.656, 0.682
     The 10-28 form against the registered member: -0.078 [-0.095,
     -0.062] natural, -0.098 [-0.119, -0.080] log, better in every season
     (-0.076, -0.067, -0.096). The narrowing is the largest single step;
     the cap gives back 0.002 natural and 0.008 log of it in exchange for
     the gate (h3 cells over 30x: 0.1% against 10.0%).
  2. THE OUTPUT RULE: THE SHRINK AT 15x, AS ELY DECIDED, IS SUPPORTED.
     Against no rule +0.002 [-0.004, +0.008] | +0.008 [+0.003, +0.014];
     September to November +0.007 [-0.006, +0.017] | +0.020 [+0.007,
     +0.031]. The clip at 15x is a little cheaper on the log scale
     (-0.000 | +0.001) and the two cannot be told apart on the natural
     scale, so the choice on form stands. The pre-registered "free line"
     (the smallest shrink within 0.010 of no rule with 95% coverage at
     least 0.90) is 20x: -0.000 | +0.003. Not 10x or 8x: shrink 10x
     +0.013 | +0.021 season-wide and +0.032 | +0.052 in the early weeks
     (early 95% coverage 0.79). Leave-one-season-out over the narrowing
     and the rule held out 0.673 / 0.703; it never chose a cap below 20x.
  3. THE STRUCTURAL ARMS: NONE PASSES THE PRE-REGISTERED RULE.
     R20 and R22 (the Reff bound at 2.0 and 2.2): null; the filter gains
     and the step and the narrowing absorb it. The bound stays at 2.5.
     HP (the pooled past-season box on eps1 and phi1): null on rule (iv),
     though the best arm here: held out 0.663 / 0.691 against 0.673 /
     0.703. HS (the per-state box, the swarm carry): null on rules (ii)
     and (iv), held out 0.668 / 0.701 (entry below). Both prior arms gain
     most in 2023-24 (-0.047, -0.040) and lose at the 2025-26 December
     and January peak in the Northeast (+0.010); HP chose k 0.8 in every
     fold, and both gain more against C0 at k 0.8 than at 0.7.
     G (the per-week growth cap): worse than the clip at every g (1.5x
     0.719, 2x 0.677, 3x 0.672 against clip 15x 0.668), and far worse on
     the log scale. X (the trajectory exclusion): costs at every n
     (07:18 UTC entry).
  4. RECOMMENDATIONS.
     a. 2026-10-28: the override values of the Submission notes (stage
        seed, w 0.25, narrowing 0.7, shrink 15x). Nothing from this screen
        changes them.
     b. Ship nothing from the structural arms; keep the shipped priors.
     c. One lead, for Ely: HP as a pre-registered research shadow this
        season (the 2026-27 box from all four past seasons, run beside the
        live member, scored as weeks settle, read at k 0.7 and 0.8). The
        three seasons here cannot confirm it: the 2023-24 gain rests on one
        season-end fit from the cut 2022-23 vintage.
     d. Revisit the cap's n after capped weeks score, as the Submission
        notes plan: on these seasons the shrink is free from 20x and costs
        below 15x.
  5. PREDICTIONS (fd8f57d6 section 7): P1 right (shrink 10x +0.013, 1.9%;
     coverage 0.92 to 0.87). P2 half: the clip is better than the shrink
     at every n over whole seasons, but the shrink is not better in
     September to November. P3 right (R20 within 0.005 of C0). P4 a tie
     for the member, true for the filter. P5 half (net within 0.010; the
     early weeks gain rather than cost; the cost sits at the 2025-26
     peak). P6 right.
  6. THE RECORDS: since 2026-10-26, at Ely's word, the pre-registration,
     the amendments, the scorers, the reports and week-level sums are in
     the repository:
     [model-oracle-width-screen-2026-10/](model-oracle-width-screen-2026-10/README.md).
     The per-cell tables and the stored samples stay in the research
     archive on the lab Mac (FluBNF-local/research/oracle-width-screen),
     on request.
- 2026-10-24 (17:08 UTC): HS, THE PER-STATE PAST-SEASON BOX (THE SWARM
  CARRY): NULL. 84 weeks, no failed cell, checks A to C passed. The boxes
  are wide: eps1 widths a median 0.62, 0.74, 0.86 by test season, and
  phi1 fell back to the shipped 0-52 in 17, 43 and 47 of 52 states (a fit
  straddling the wrap). In 2025-26 13 states kept both shipped ranges,
  and their samples are bit-identical to C0's, while all 39 boxed states
  differ: the hook ran, and the replay is deterministic. Held out 0.668 /
  0.701 against C0's 0.673 / 0.703, 95% coverage 0.91 against 0.92; by
  season -0.040, -0.004, +0.0104. Rule (ii) fails (2025-26 more than
  0.010 worse) and rule (iv) fails: HS minus C0 at C0's choice (k 0.7,
  shrink 20x) -0.003 [-0.010, +0.004] | -0.000 [-0.004, +0.004]; at C0's
  per-season choices -0.006 [-0.014, +0.002] | -0.002 [-0.006, +0.002].
  At Ely's 10-28 setting (shrink 15x) -0.003 [-0.010, +0.004] | -0.001
  [-0.004, +0.003], 95% coverage 0.89 against 0.90. At k 0.8, clip 15x
  -0.008 [-0.017, -0.001] | -0.003 [-0.007, +0.001] (k 0.8 read after
  the scores, a lead only). September to November at clip 15x -0.020
  [-0.052, -0.003] | -0.012 [-0.022, -0.004], not a registered test. The
  plain filter gains -0.058 [-0.087, -0.036] (HP -0.055). Where: 2023-24
  gains from October to December (Texas, Florida, California first);
  2025-26 loses in December and January (Pennsylvania, New York, New
  Jersey, Massachusetts, Michigan). HP's pattern, weaker: the pooled box
  beats the per-state one. P5 holds for HS (net within 0.010, the cost at
  the 2025-26 peak), except that the early weeks gain.
- 2026-10-24 (07:18 UTC): THE TRAJECTORY-EXCLUSION ARM (Ely's idea, the
  Submission lane's handoff of 2026-10-23): IT COSTS AT EVERY n; NOT A
  CANDIDATE. Pre-registered before any of it was computed (amendment 2,
  sha256 525ab77f, frozen 07:03 UTC; research archive), scored post hoc
  on C0's 84 stored weeks (17,466 cells). A path is one index of the
  submitted seed's 30,000 samples, which stays one trajectory through the
  Oracle step (each filter path times one donor's four-horizon factors),
  the narrowing (monotone per horizon) and the floor (per-path noise).
  The point in the pipeline, decided before scoring: XP (primary, the
  Submission lane's reading) un-narrows the stored samples, drops every
  path above n times the recent level at any horizon, and narrows the
  rest again at 0.7 about their own median; XS (secondary) drops on the
  stored, already narrowed samples. Checks passed on every week: the
  comparators equal the C0 cells exactly, XP with no limit reproduces
  them exactly (0 of 17,466 cells differ), no kept path exceeds its
  limit, and the drop counts equal a plain loop's on the smoke week; no
  location-week fell below the 300-path floor.
  Pooled relWIS natural / log, 95% coverage (k 0.7): none 0.668 / 0.699,
  0.92; clip 15x 0.668 / 0.700, 0.91; shrink 15x 0.670 / 0.707, 0.90;
  shrink 10x 0.681 / 0.720, 0.87.
  XP: X40 0.675 / 0.719, 0.90; X30 0.680 / 0.727; X20 0.691 / 0.745; X15
  0.704 / 0.764, 0.86; X40 + shrink 15x 0.676 / 0.719. Against shrink
  15x: X40 +0.005 [+0.001, +0.009] | +0.012 [+0.007, +0.017]; X15 +0.034
  [+0.014, +0.054] | +0.057 [+0.035, +0.077]; September to November X15
  +0.107 [+0.050, +0.134]. Paths dropped per location-week, X40: median
  0.003%, 90th percentile 7.2%, maximum 38% (Maine 2023-10-07), over 1%
  in 1,111 of 4,368; X15: median 0.07%, 90th 19%, maximum 58% (Utah
  2025-11-15); in the location-weeks whose h3 97.5% was over 30x with no
  rule, X15 drops a median 26%. The median moves: X15's h3 median is
  unchanged in 60% of cells, but its 10th percentile is 0.67 of the none
  median and its 1st 0.30 (South Dakota 2023-10-07 goes to 0).
  XS: X40 0.668 / 0.702, 0.91 (minus none -0.000 [-0.002, +0.001] |
  +0.003 [+0.001, +0.005]; 3.0% of h3 cells still over 30x); X30 0.668 /
  0.704; X20 0.671 / 0.710; X15 0.676 / 0.718, 0.89 (minus shrink 15x
  +0.005 [+0.002, +0.009] | +0.011 [+0.006, +0.015]); X40 + shrink 15x
  0.670 / 0.707 (minus shrink 15x +0.000 [-0.000, +0.000] | +0.000
  [-0.000, +0.001]).
  The Submission lane's predictions: P1 fails on the drop share (over 1%
  of paths in a quarter of location-weeks at XP, an eighth at XS, not "a
  few"); free on the natural scale at XS and at the edge at XP (+0.007
  [-0.000, +0.014]), not on the log scale. P2 holds in direction and
  cause (the median moves down, the cost sits in the early weeks), and
  is too mild for XP: X15 is worse than shrink 10x, not between. P3
  holds for XS and fails for XP (+0.006 [+0.002, +0.009] against shrink
  15x). Mine: Q1 wrong (X40 is not within 0.001 on both scales and drops
  more than 0.1% in a third of location-weeks); Q2 right; Q3 wrong on the
  score (X15 is 0.036 worse than clip 15x at XP, 0.008 at XS), right on
  coverage; Q4 half (the worst 1% moves past 20%, but the h3 median moves
  more than 1% in 35% of cells, not 10%); Q5 right.
  Reading: the forecasting sample's high paths carry score. A path that
  crosses n by horizon 3 is also high at h0 to h2, so dropping it whole
  lowers the median and the lower quantiles at every horizon, which the
  per-horizon caps (they touch only the levels above the median) never
  do; the log scale shows it most (low-count cells lose their middle).
  The only harmless form, XS at 40x with the shrink at 15x on top, is
  indistinguishable from the shrink at 15x, so it buys the sentence "no
  path above 40x" about samples the hub never sees. 2023-24 gains under
  every exclusion (XP X15 0.681 against none 0.706), as it did under HP:
  that season's blow-outs were wrong and the other seasons' were not.
  Recommendation: drop the exclusion; the shrink at 15x stays the
  output rule. Nothing here touches the 2026-10-28 round. HS (the
  per-state prior) finishes about 16:00 UTC; the screen's full
  recommendation follows it here.
- 2026-10-24 (07:01 UTC): HP, THE POOLED PAST-SEASON PRIOR ON eps1 AND
  phi1: NULL UNDER THE PRE-REGISTERED RULE, THOUGH THE FIRST ARM TO BEAT
  C0 HELD OUT. 84 weeks, no failed cell, checks A to C passed (A exact on
  all 17,466 cells). The boxes that ran (amendment 1): 2023-24 eps1
  0-0.52, phi1 10.5-41.9; 2024-25 eps1 0-0.54, phi1 11.2-44.6; 2025-26
  eps1 0-0.56, phi1 the shipped 0-52 (two fits straddle the wrap).
  Held-out 0.663 / 0.691 against C0's 0.673 / 0.703, 95% coverage 0.92
  against 0.92; by season -0.047, -0.011, +0.010 (+0.0097, inside rule
  (ii)'s 0.010). Rules (i) to (iii) pass; (iv) fails: HP minus C0 at
  C0's choice (k 0.7, shrink 20x, as R20 and R22 were read) -0.003
  [-0.012, +0.005] | log -0.004 [-0.012, +0.004]; at C0's choice season
  by season -0.006 [-0.015, +0.003] | -0.006 [-0.014, +0.002]. Each arm
  at its own held-out choice (not the registered test) -0.011 [-0.021,
  -0.001] | -0.013 [-0.021, -0.004]. HP chose k 0.8 in every fold: the
  prior narrows the band itself, so it wants less of the Oracle's
  narrowing.
  At Ely's 2026-10-28 setting (k 0.7, shrink 15x): HP minus C0 -0.003
  [-0.012, +0.005] | -0.005 [-0.013, +0.003], 95% coverage 0.88 against
  0.90; by season -0.024, -0.009, +0.016. The clip at 15x is the same in
  sign (-0.003; 2025-26 +0.018). At k 0.8 the gain is larger and clears
  zero on the natural scale (shrink 20x -0.010 [-0.018, -0.002] | -0.009
  [-0.016, -0.001], 95% coverage 0.92; clip 15x -0.009 [-0.019, -0.001]
  | -0.007 [-0.015, +0.001]), but k 0.8 is HP's own choice, read after
  the scores, so it is a lead, not a result.
  Where it comes from: the plain filter gains most (0.808 against 0.863,
  -0.055 [-0.082, -0.033]; 2023-24 0.940 against 1.074). The member gains
  in 2023-24 through the October to December rise (Texas, Florida,
  California first) and loses in 2025-26 at the December and January
  peak in New York, New Jersey, Pennsylvania, Ohio and North Carolina
  (95% coverage in December 0.80 against 0.85). 2025-26's box limited
  only eps1 (to 0.56), so that season's sharp peak wanted more seasonal
  amplitude than the past seasons had. The band narrows (h3 97.5% over
  the median 3.4x against 4.0x; h3 cells over 30x with no rule 4.4%
  against 10.0%). P5 is half right: net within 0.010 at the live
  settings (held out -0.011), the cost at the peak only in 2025-26, and
  the early weeks gain rather than cost (September to November, log
  -0.027 [-0.048, -0.007] at clip 15x).
  Reading: nothing ships. HP is a lead that these three seasons cannot
  confirm: each test season's box comes from one to three earlier
  seasons, and the one large gain, 2023-24, rests on a single
  season-end fit on the cut 2022-23 vintage. The honest next test is
  prospective: the 2026-27 box from all four seasons, run beside the
  live member as a research shadow and scored as weeks settle; Ely's
  call. HS is running (about 16:00 UTC), then the trajectory-exclusion
  arm (Submission's handoff of 2026-10-23), pre-registered before
  anything of it is scored.
- 2026-10-23 (20:52 UTC): R22, THE Reff PRIOR CAPPED AT 2.2: NULL TOO.
  84 weeks, no failed cell, checks A to C passed. Held-out 0.674 / 0.706
  against C0's 0.673 / 0.703, 95% coverage 0.91 against 0.92; by season
  -0.010, +0.002, +0.005. R22 minus C0 at the live settings, natural |
  log: no rule +0.001 [-0.002, +0.005] | +0.003 [+0.001, +0.006]; clip
  15x +0.002 [-0.002, +0.005] | +0.003 [+0.001, +0.006]; clip 10x +0.002
  [-0.002, +0.005] | +0.003 [+0.001, +0.005]. The plain filter gains
  -0.021 [-0.033, -0.012] (R20 -0.034), the member nothing; the log
  scale loses a little in both arms. P4 (R22 between C0 and R20) holds
  for the filter and is a tie for the member. Neither Reff bound is a
  lever for the Oracle; the bound stays at the shipped 2.5. HP started
  20:29 UTC (about 06:00 UTC Saturday), then HS.
- 2026-10-23 (10:36 UTC): R20, THE Reff PRIOR CAPPED AT 2.0: NULL UNDER
  THE PRE-REGISTERED RULE. 84 weeks, no failed cell, checks A to C as for
  C0. Held-out (leave-one-season-out over the narrowing and the rule):
  0.674 / 0.706 against C0's 0.673 / 0.703, 95% coverage 0.91 against
  0.92 (rule (i) fails); by season -0.017 (2023-24), -0.001 (2024-25),
  +0.012 (2025-26, rule (ii) fails). At the live settings, R20 minus C0
  on common cells, natural | log: no rule +0.001 [-0.005, +0.007] |
  +0.003 [+0.000, +0.006]; clip 15x +0.002 [-0.004, +0.007] | +0.003
  [+0.000, +0.006]; clip 10x +0.002 [-0.004, +0.007] | +0.003 [+0.000,
  +0.006]; shrink 10x +0.002 [-0.003, +0.008]. The bound helps the plain
  filter (-0.034 [-0.053, -0.018] natural, +0.004 log) and the step and
  the narrowing absorb it; it narrows the tail a little (h3 cells over
  30x with no rule 8.8% against 10.0%; h3 97.5% over the median 3.8x
  against 4.0x) and clears nothing the cap does not. P3 held (within
  0.005 of C0 at their choices). So the Reff cap is not a lever for the
  Oracle on these seasons; nothing to ship. R22 is running (about 20:00
  UTC), then HP and HS.
- 2026-10-23 (01:38 UTC, laptop): ELY'S DECISION, "SHIP THE KERNEL, CLIP
  AT 10x". (1) THE SIZE-MATCHED KERNEL SHIPS AS THE GROUNDHOG'S DEFAULT
  (commit 689a650 on dev; pull request #48, https://github.com/elyfmiller/flubnf/pull/48, dev to main, for Ely's
  merge before the 2026-10-28 round). Inside each class (own cells, the
  rest) a donor week's weight is exp(-(ln v0 - ln a)^2 / 2), v0 its own
  count and a the jurisdiction's newest; a class of 30 or more cells left
  with fewer than 30 effective donors takes equal weights. Record: the
  console and the presets write local_pools {"own_share": 0.5,
  "anchor_weight": "kernel", "kernel_sd": 1.0, "ess_floor": 30.0};
  {"own_share": 0.5} alone is the form of 2026-10-15 to 2026-10-23, the
  shipped Groundhog of its day (not research); no key is the pooled form.
  New knob groundhog.kernel_sd (0 off); `flubnf groundhog retro
  --kernel-sd 0` replays the earlier form, `--own-share 0 --kernel-sd 0`
  the pooled one. The README's own command reproduces the screen on hub
  3a83d410: 0.680, 0.627, 0.645, pooled 0.6423 on 17,116 cells, coverage
  50/80/95 0.500 / 0.785 / 0.936 (the earlier form 0.6604). Card
  GroundHogCGR 1.3 (methods 196 characters; the kernel in methods_long;
  record 0.642). The default run's Groundhog bytes are re-pinned; with
  the shipped form set back, the old hash returns exactly, so the kernel
  is the only change. Full suite on the laptop: only the launcher and environment
  failures plain dev also shows here; CI on the pull request is the
  independent check. An independent review before the push confirmed the
  record pattern and found two defects (the site's note for mixed trees,
  a label prefix on research rows), both fixed with tests.
  (2) THE CAP FOR 2026-10-28: CLIP AT 10x, ONE SETTING FOR BOTH MEMBERS
  (override values output.tail_cap 10, output.tail_mode clip; the
  registered form stays CAP_PRODUCTION 0, so the run carries the reason).
  On the 2026-10-24 round's data with the kernel, the clip at 10x binds
  at horizon 3 in all 53 jurisdictions (the model's typical h3 tail is
  14.8x the recent level), so this week the cap, not the model, sets
  every h3 97.5% quantile; the h3 band is 4.1x the median; Ohio reads
  253, 451, 620, 733. Without the kernel the clip would have flattened
  Ohio to 733 at every horizon.
  Requests. Submission: the 10-28 override values are cap 10, form clip
  (with seed season_total_early, weight 0.25, narrowing 0.7 as before);
  run main at or after the merge of #48; carry card 1.3 to the hub fork
  when Ely asks for the hub pull request (none opened by this lane).
  App: the Models, Home and Methods pages and docs/FLUSIGHT-2026-27.md
  still print the earlier record (0.660; 0.702, 0.651, 0.653): the
  shipped record is 0.642 (0.680, 0.627, 0.645) on the same 17,116
  cells, the earlier form 0.660, the pooled form 0.670; the site's new
  label "Groundhog (own-state form)" names trees replayed under the
  earlier form, and the mixed label is now "Groundhog (mixed forms)". The
  review also found the earlier form in CITATION.cff (lines 34 and 38),
  the Groundhog diagram's growth-ratios box (app/ui/templates/
  diagrams.html, analogue_mech) and docs/SITE.md (lines 115-117, the
  labels). Oracle SIHRS agent: docs/ORACLE-SIHRS.md line 283 points at
  "the shipped own-state form's" README row, which is now the kernel
  form's. From the 11-11 round the Groundhog's cells say no cap or
  clip 15x (tighter caps cost it from November on).

- 2026-10-23 (00:40 UTC, laptop): THE GROUNDHOG'S RECOMMENDATION FOR
  2026-10-28, BESIDE THE ORACLE SIHRS'S (its interim reading 3991e0b7 and
  step table e3d15a9f), for the team review. From the tail-cell screen
  (entry of 2026-10-22 04:55 UTC; prereg 28f0f33d6ea7e232, three
  amendments; four seasons, 17,272 state cells, the cap through main's
  code with the rounding fix).
  1. THE GROUNDHOG'S FORM: SHIP THE SIZE-MATCHED KERNEL (s = 1, the
     effective-donor guard 30, on the own-share form). It is independent
     of the cap and gains under every form and n: pooled relWIS, shipped
     against kernel, none 0.661 / 0.643, clip 15x 0.661 / 0.644, clip 10x
     0.665 / 0.648, shrink 15x 0.666 / 0.649, shrink 10x 0.680 / 0.664;
     every complete season, 50 of 52 states, bootstrap [+0.010, +0.024].
     It removes the Ohio defect at its source: on the 2026-10-24 round's
     data Ohio's 97.5% quantiles become 253, 451, 620, 964, and no
     jurisdiction is above 30x before any cap (shipped: 9). It passed its
     own pre-registered screen on 2026-10-17. Shipping it is the
     own-share chores (shipped default, record pattern, card version,
     tests, README, dev to main) and needs Ely's go by Sunday 10-25.
     The floor, the winsor, the spike repair and the 2024 window are not
     recommended: each moves the pooled score by 0.003 or less.
  2. THE CAP: ONE SETTING FOR BOTH MEMBERS (output.tail_cap and
     output.tail_mode are BOTH knobs on main), AND THE TWO LANES NOW AGREE
     ON THE FORM: THE CLIP. The Oracle's shrink costs it most in the early
     weeks (shrink 10x +0.032, early 95% coverage 0.79), which rules the
     shrink out as a shared setting. The Groundhog with the kernel under
     the clip: none 0.643, clip 15x 0.644, clip 10x 0.648, clip 8x 0.654
     season-wide; September-October 0.949, 0.939, 0.922, 0.905; November
     0.542, 0.548, 0.569, 0.593; 95% coverage season-wide 0.937, 0.940,
     0.928, 0.918. So for the Groundhog the clip at 15x is free and at 10x
     costs 0.005 season-wide while gaining 0.017 in October.
     On n: clip 15x is free for both members on whole seasons and clears
     the 30x gate for both; clip 10x reaches Ely's typical width at a
     small cost to both (Oracle +0.003, inside noise; Groundhog +0.005,
     better in October), with the Oracle's early-week 95% coverage at
     0.86. This lane's pick for the 10-28 round: clip 10x if Ely wants the
     narrower width this October, clip 15x as the joint hedge; neither
     lane's replays hold an early-surge October like 2022's.
  3. NOT RECOMMENDED: SPLITTING THE CAP BY MEMBER. The Groundhog's shrink
     at 10x is better still in October (0.828 against 0.922 for the clip)
     but costs it from November on (0.599 against 0.569), so a per-member
     shrink would pay for at most the two October-as-of rounds (10-28 and
     11-04), rests on thin October evidence (928 cells: 2023-24 and this
     season's four weeks; 2025-26's rounds began in November), and needs
     a code change to knobs the Submission lane owns. The shared clip
     keeps both members on the code that was screened.
  4. FROM NOVEMBER (the 11-11 round, as-of 11-07): the Groundhog's cells
     say no cap or clip 15x; tighter caps cost it from November on at
     every form.

- 2026-10-23 (00:33 UTC): AMENDMENT 1, THE PAST-SEASON BOXES' VALUES
  (sha256 affe3469, written by the frozen rule from the season-end fits,
  before HP or HS runs and before any arm is scored; R20 started 00:32
  UTC). Season-end fits, per-jurisdiction medians: eps1 0.19 / 0.15 /
  0.15 (5-95%: 0.06-0.40), phi1 30.3 / 28.5 / 25.4 weeks (5-95%:
  10-36) for 2022-23, 2023-24, 2024-25. HP (pooled): eps1 0 to 0.52,
  0.54, 0.56 for 2023-24, 2024-25, 2025-26 (shipped 0 to 1); phi1 10.5
  to 41.9 and 11.2 to 44.6 weeks for the first two, and the shipped 0 to
  52 for 2025-26, because two of its source fits (Massachusetts and
  Texas, 2024-25) sit across the wrap: the registered fallback. HS (per
  jurisdiction): the boxes come out nearly as wide as the shipped prior
  (phi1 width median 46.7, 52.0, 52.0 weeks; eps1 0.62, 0.74, 0.86),
  because one jurisdiction's season-end fit does not pin its own timing
  tightly even with the season in hand, and the widened union over its
  seasons covers almost everything. So HS will sit close to C0, and HP's
  test is the amplitude cap plus the timing box in two seasons. Both run
  as registered (HP about 06:30 UTC Saturday, HS about 16:30 UTC).
- 2026-10-23 (00:24 UTC): FROM THE OLD REGISTRATION TO THE FORM UNDER
  TEST, ONE CHANGE AT A TIME (amendment R; REG complete, 84 weeks, no
  failed cell, check A exact on every cell of the three seasons). Each
  step against the registered member on the cells it shares with it,
  three seasons pooled; relWIS natural / log, 50% and 95% coverage, share
  of h3 cells over 30x the recent level; step minus registered with the
  week-cluster bootstrap (natural | log):
  1. registered (to_date, w 0.5, k 1): 0.749 / 0.805; 0.53, 0.94; 5.8%.
     By season 0.766, 0.723, 0.778.
  2. + weight 0.25 (the registered run's logged secondary, pre-floor):
     0.720 / 0.764; 0.58, 0.96; 8.7%. -0.029 [-0.048, -0.012] | -0.041
     [-0.056, -0.028].
  3. + the stage-rule seed (C0 at k 1, re-exponentiated, within check
     C): 0.712 / 0.705; 0.62, 0.98; 23.1%. -0.036 [-0.065, -0.006] |
     -0.100 [-0.128, -0.075]. By season 0.828, 0.687, 0.687: the seed
     costs 2023-24 on the natural scale (its one-season expectation) and
     carries the log-scale gain; it is also where the wild far tails come
     from (h3 cells over 30x 8.7% to 23.1%).
  4. + narrowing 0.7, the live configuration of the 2026-10-24 round:
     0.668 / 0.699; 0.48, 0.92; 10.0%. -0.080 [-0.099, -0.062] | -0.106
     [-0.129, -0.085]. By season 0.706, 0.653, 0.670.
  5. + the upper-tail rule: clip 15x 0.668 / 0.700, 0.91, 0%, -0.081 |
     -0.105; clip 10x 0.672 / 0.703, 0.90, 0%, -0.077 | -0.102; shrink
     15x 0.670 / 0.707, 0.90, 0.1%, -0.078 | -0.098; shrink 10x 0.681 /
     0.720, 0.87, 0.1%, -0.067 | -0.085; shrink 8x 0.691 / 0.730, 0.85,
     -0.058 | -0.075. Every interval excludes zero.
  Reading: the three changes since the registration are worth 0.080 on
  the natural scale and 0.106 on the log scale on these seasons, the
  weight and the narrowing carrying the natural-scale gain and the seed
  the log-scale gain; the cap gives back between nothing (clip 15x) and
  0.014 / 0.021 (shrink 10x) of it. The interim recommendation for the
  Oracle's rule on 2026-10-28 stands (the clip). Full table:
  `research/oracle-width-screen/logs/steps_REG_C0.txt`. The season-end
  fits started 00:03 UTC; R20 follows, then R22, HP and HS.
- 2026-10-22 (14:41 UTC): THE ORACLE SIHRS'S UPPER-TAIL RULE ON FULL
  SEASONS (C0), AN INTERIM READING WITH A RECOMMENDATION FOR 2026-10-28;
  THE SCREEN'S VERDICT FOLLOWS WITH THE ARMS. C0 is complete: 84 weeks,
  17,466 scored cells per rule, no failed cell, 9.7 hours. Checks: A exact
  (`retro.score_season` on every cell of all three seasons, difference
  0), B exact, C 0.9990 at k 0.7 and 0.9995 at k 1. Lab archive
  `research/oracle-width-screen/logs/report_C0.txt`.
  - At k 0.7 (relWIS natural / log, 95% coverage, share of h3 cells over
    30x the recent level): none 0.668 / 0.699, 0.92, 10.0%; shrink 8x
    0.691 / 0.730, 0.85; 10x 0.681 / 0.720, 0.87; 15x 0.670 / 0.707,
    0.90; 20x 0.668 / 0.702, 0.91 (shrink 0.1% over 30x at every n, the
    cells whose h3 median is itself above the limit); clip 8x 0.676 /
    0.707, 0.88; 10x 0.672 / 0.703, 0.90; 15x 0.668 / 0.700, 0.91 (clip
    0%). Growth caps of 1.5x, 2x and 3x a week 0.719, 0.677, 0.672:
    dominated. The filter alone 0.863 / 0.881.
  - Minus none, week-cluster bootstrap, natural | log: shrink 8x +0.023
    [+0.003, +0.043] | +0.032 [+0.017, +0.047]; shrink 10x +0.013
    [-0.001, +0.027] | +0.021 [+0.010, +0.033]; shrink 15x +0.002
    [-0.004, +0.008] | +0.008 [+0.003, +0.014]; clip 10x +0.003 [-0.002,
    +0.009] | +0.005 [+0.001, +0.008]; clip 15x -0.000 [-0.002, +0.001] |
    +0.001 [-0.000, +0.003].
  - The early weeks, where the gate binds (the first eight scoreable
    weeks of each season, 24 weeks; with no rule 33% of h3 cells are
    over 30x and the typical h3 97.5% is 21.5x the recent level): shrink
    10x +0.032 [+0.003, +0.057] | +0.052 [+0.029, +0.071], 95% coverage
    0.93 to 0.79; shrink 15x +0.007 [-0.006, +0.017] | +0.020 [+0.007,
    +0.031], 0.87; shrink 20x -0.000 | +0.008 [-0.000, +0.015], 0.90;
    clip 10x +0.008 [-0.003, +0.020] | +0.012 [+0.004, +0.019], 0.86;
    clip 15x 0.000 [-0.004, +0.003] | +0.003 [+0.000, +0.006], 0.90.
  - Reading: for the Oracle the shrink costs more than the clip at every
    n, and most in the early weeks, the opposite of the Groundhog, whose
    October cells sit at the baseline. The location-wide exponent the
    worst horizon needs also squeezes the upper side of h0 to h2, where
    truth lands in a fast rise; the clip takes only the far tail.
    Predictions: P1 held (shrink 10x +1.9%, coverage down 0.05); P2 held
    on whole seasons and failed in the early weeks.
  - The Submission lane's 44-week cloud screen, checked on the same 44
    weeks: natural relWIS and 95% coverage agree within 0.001 to 0.005
    for every rule (none 0.670 / 0.933 here, 0.671 / 0.930 there;
    shrink 10x 0.691 / 0.861, 0.688 / 0.869; clip 15x 0.671 / 0.917,
    0.670 / 0.917). Log relWIS runs 0.008 to 0.014 lower here (none
    0.713 against 0.727): this scores the submitted seed after the
    floor and the rounding, as the hub scores the file; the cloud
    scored the five-seed mean before the floor.
  - Recommendation for the Oracle's rule on 2026-10-28 (interim): the
    clip, not the shrink. Clip 15x is free on full seasons and in the
    early weeks and leaves no h3 cell over 30x; clip 10x reaches Ely's
    typical 10x for a small cost (+0.003 natural, inside noise; +0.005
    log; early-week 95% coverage 0.86). If the shrink's shape is wanted,
    20x is the smallest free n (the pre-registered free line). Shrink at
    10x or 8x is not for the Oracle. Leave-one-season-out over the whole
    grid picks mild rules (clip 20x at k 0.8, shrink 30x, shrink 20x;
    held-out 0.673 / 0.703, coverage 0.92): on score alone nothing asks
    for a cap, so the cap is there for the gate. The Groundhog's reading
    is the laptop agent's.
  - Next: REG (running since 14:19 UTC, about 7 hours) and its step
    table from the old registration; then the season-end fits, R20,
    R22, HP and HS. The screen's recommendation goes here when they are
    read, for the team review.
- 2026-10-22 (04:55 UTC, laptop): THE GROUNDHOG'S TAIL-CELL SCREEN IS
  SCORED (the Submission handoff 4b0e03d, Ohio's double-peaked band; lab
  archive `research/groundhog-tail-cells/`, prereg 28f0f33d6ea7e232 and
  three amendments, all written before any capped score: the cap through
  main's own code with the rounding fix; 8x, 10x and 15x at Ely's word;
  all available seasons at Ely's word). Code on branch
  groundhog-tail-cells (a32b941, on dev 519e20f): research options only,
  the shipped path untouched. Arms on the own-share form: C0 shipped, C1
  base-week floor 5, C2 ratios winsorised at the pool's 0.99 quantile, C3
  single-week spike repair, C4 the 2024 voluntary-reporting weeks
  (2024-05-04 to 10-26) removed, C5 the size-matched kernel s=1 with the
  effective-donor guard, C6 C5+C3+C4, C7 C5+C1, C8 C5+C2. Seasons
  2023-24, 2024-25, 2025-26 and the current season's four weeks (17,272
  state cells; 2022-23 has no vintages and no admissions donors).
  The diagnosis holds: C0 reproduces the submitted Ohio 97.5% quantiles
  exactly (763, 3638, 936, 5864); Ohio has two own cells based on 1
  admission (2024-09-28 and 10-12), so the 229 sits at h1 and h3. 28 of
  the 46 ratios above 20x come from the 2024 voluntary-reporting weeks.
  Pooled relWIS (states) and 95% coverage:
    arm   none   shrink8 shrink10 shrink15 clip8  clip10 clip15
    C0    .661   .691    .680     .666     .670   .665   .661
    C1    .657   .688    .676     .663     .667   .662   .658
    C5    .643   .676    .664     .649     .654   .648   .644
    C6    .642   .676    .664     .649     .654   .648   .643
    C7    .643   .676    .664     .649     .654   .648   .643
    cov95 C5: none .937, shrink8 .884, shrink10 .904, shrink15 .928
  C2, C3, C4 sit within 0.0002 of C0 (only 5 single-week spikes exist in
  the whole bank). The kernel gains about 0.017 at every cap, in every
  complete season, in 50 of 52 states (bootstrap under shrink 15x
  [+0.010, +0.024]); adding the floor, the repair or the window moves the
  pooled score by 0.0003 or less. On the live round every kernel arm gives
  Ohio 253, 451, 620, 964 and no jurisdiction above 30x uncapped (C0: 9).
  The registered decision rule returned no candidate: its symptom test
  (a 97.5% quantile falling more than 10% from one horizon to the next)
  fires on 26% of C0's location-weeks because it counts every honest
  falling fan of a declining season. Measured post hoc on the defect's own
  shape (the tail falls by more than half while the median holds or
  rises): C0 13 location-weeks, C5 3, C6 and C7 2.
  October, read post hoc (928 cells: 2023-24 and this season's weeks; the
  2025-26 rounds began in November): uncapped the kernel helps (1.007 to
  0.949); under the shrink it is neutral (15x 0.900 to 0.904, 10x 0.814 to
  0.828; this season's weeks alone 0.708 to 0.695 at 10x); from November
  on it gains (Nov 0.582 to 0.561 at 15x). Tighter caps help October and
  cost November on: the kernel arm's Sep-Oct / Nov at shrink 8x .795 /
  .632, 10x .828 / .599, 15x .904 / .561, none .949 / .542.
  Recommendation to Ely for the 2026-10-28 round: (1) ship C5, the
  kernel with the guard, as the Groundhog's form (it passed its own
  pre-registered screen on 2026-10-17 and gains again here under every
  cap); the floor, winsor, repair and window are held (no measurable gain
  on history; the window and repair help only this season's in-sample
  weeks); (2) the cap level is one value for both members: the Groundhog's
  October cells favour shrink 10x for this round (coverage 0.91), with
  the move back to 15x or the clip from the first November round; this
  waits on the Oracle's full-season October reading (about 13:30 UTC),
  and neither member's replays hold an early-surge October like 2022's,
  so 10x is a bet on a mild October and 15x the hedge. Shipping C5 is the
  same chores as the own-share change (shipped default, record pattern,
  card version, tests, README, dev to main); it needs Ely's go by
  Sunday.

- 2026-10-22 (04:57 UTC): A REFERENCE ARM ADDED AT ELY'S REQUEST
  (amendment R, sha256 51a85f76, before any score): REG, the registered
  Oracle SIHRS as `main` runs it with no override (to_date seed, w 0.5, no
  narrowing, no cap), on the same 84 weeks, right after C0 (about 7
  hours), so the record can show how relWIS moves from the old
  registration to the form now under test, one change at a time against
  REG on common cells: the weight 0.25, the stage-rule seed, the
  narrowing 0.7, then the upper-tail rule at 15x, 10x and 8x. The
  structural arms move back by the same 7 hours (HP and HS Saturday). The
  recommendation, with that table, goes here when the arms are read, for
  the team review; the Groundhog agent posts its own beside it.
- 2026-10-22 (04:47 UTC): THE WIDTH SCREEN IS PRE-REGISTERED (lab archive
  `research/oracle-width-screen/PREREG.md`, sha256 fd8f57d6, frozen before
  any score) AND QUEUED ON THE MAC. Order: C0 (running), its scoring (the
  upper-tail rule at 8x, 10x, 15x, 20x and 30x, shrink and clip, the
  narrowing exponent 0.5 to 1.0, a post-hoc growth cap at 1.5x, 2x and 3x
  a week, the filter alone), the season-end fits for the harmonic boxes
  (2022-23 at 2023-06-10 from the 2023-09-23 vintage cut to that date,
  2023-24 at 2024-04-27, 2024-25 at 2025-06-14), R20, R22, then HP and HS
  once amendment 1 (the boxes' values) is written and hashed. Each arm is
  read with its narrowing and rule re-chosen by leave-one-season-out and
  a week-cluster bootstrap; the rule for "better than C0" and six
  predictions are in the file. Expected: the 8x/10x/15x reading on full
  seasons about 13:30 UTC today; R20 and R22 by Friday morning; HP and HS
  by Friday night. No arm starts after 2026-10-28 18:00 UTC and a running
  one is stopped at 19:00 UTC.
- 2026-10-22 (04:40 UTC): REPLAYS STARTING ON THE LAB MAC AT ELY'S GO: THE
  ORACLE SIHRS WIDTH SCREEN ON FULL SEASONS. First the control, C0, the
  live configuration of the 2026-10-24 round (pf.seed_denominator =
  season_total_early, oracle.w = 0.25, oracle.narrow = 0.7): 2023-24 to
  2025-26, the 84 as-of weeks with a FluSight-baseline file (the other 9
  cannot be scored), 52 jurisdictions x 3 replicates, 10,000 particles;
  flubnf `main` 744e654 (the rounding fix in), engine 2fdadee0 with
  bngsim 0.15.1 and numpy 1.26.4 (~/.venvs/flubnf-engine, as on Ely's
  laptop and the cloud testbed; not ~/.venvs/flubnf, bngsim 0.13.0);
  about 8 hours. The upper-tail rule is never run in a replay
  (NOT_IN_RETRO), so it is scored after: each week's hub rows rebuilt as
  a live run builds them (the stored samples after the step, the
  narrowing and the floor; `quantile_rows`, whole admissions), then
  `flubnf.tailcap.cap_rows` at 8x, 10x and 15x (Ely), 20x and 30x, shrink
  and clip, the limit from the as-of vintage as the pipeline reads it,
  then the console's `score_quantiles` (FluSight's cell rule, the
  validated baseline join). Checks, passed on a smoke week: the
  unrounded scores equal the console's `retro.score_season` on every
  cell (WIS, log WIS, both baseline columns, difference 0); an
  independent WIS (the mean quantile score) equals `flubnf.wis` on every
  cell; other narrowing exponents (re-exponentiated about the median, so
  approximate) reproduce the step's own pre-floor quantiles within 0.05%
  of WIS. Then the structural arms, about 8 hours each, each scored with
  the narrowing and the cap re-chosen by leave-one-season-out: Reff
  0.6-2.0, Reff 0.6-2.2, and the past-season eps1/phi1 priors (pooled,
  and per state for the swarm carry), under a pre-registration posted
  here before any arm is scored. Lab archive `research/oracle-width-screen/`.
  The Mac stays free of other replays until the screen ends; anything
  unfinished stops before the 2026-10-28 target-data update.

- 2026-10-22 (04:14 UTC): THE UPPER-TAIL SHRINK CHECKED AGAINST ELY'S
  DESCRIPTION; ONE DEFECT FIXED. `flubnf/tailcap.py` as merged (main
  aacbefd) applied to the submitted 2026-10-24 files, the recent level
  from the 2026-10-17 vintage as the pipeline reads it. Shrink mode does
  what Ely describes: one exponent per location, the worst horizon's
  (horizon 3 in all 53, both members), the same exponent on every
  horizon above the median; the median and every lower level untouched,
  monotone, the fan kept. At n = 10 every shrunk location's h3 97.5%
  lands on 10x the recent level (as submitted: median 20.1x Oracle,
  20.2x Groundhog, nine states over 30x in each; after: none); the
  Oracle shrinks 47 locations (median exponent 0.65), the Groundhog 53
  (0.64). Against the median at h3 (medians over the 53): Oracle 8.4x
  as submitted, 3.9x at n = 10, 5.6x at 15; Groundhog 7.7x, 3.8x, 5.8x.
  Ely confirmed the target is n times the recent level, not the median.
  The defect: the cap runs on hub rows already rounded to whole
  admissions and wrote the moved levels back as decimals (at n = 10
  shrink, 2,055 Oracle and 2,301 Groundhog values; a few hundred in
  clip mode, from a non-integer limit), and one decimal turns pandas'
  whole value column to float, so every row would read "14.0". Fixed
  on branch `tail-cap-whole` (b3992e7), merged into `dev` at Ely's word
  (275134e): `whole_block` rounds the moved levels half to even and
  keeps the block monotone, so the limit is met within half an
  admission; on this week's files every value stays within 0.5 of the
  exact shrink and none is a decimal. Tests: two new, one tolerance
  widened; tests/test_tailcap.py passes (12); the full suite here
  fails the same 22 tests on the branch and on untouched `dev` (this
  Mac's stale hub clone and app setup), none in the cap or the writer. `main` still carries the decimal form until a
  `dev` to `main` pull request, which waits for Ely's word. Not done
  here, at Ely's word: the 44-week check of the shrink's scores and
  Ohio's double peak, both with the Submission lane.
- 2026-10-17 (laptop, answering Submission's note of 2026-10-16/17 on the
  Groundhog's October width): screened, pre-registered (prereg sha256
  0815e4709ab06b2f, three dated amendments, lab archive
  `research/groundhog-donor-width/`), on the own-share screen's 17,116
  cells. Arms on top of the shipped own-state form, admissions pool only,
  FluSurv-NET pool as it is: anchor floor 10 / 20; donors weighted by
  count / square root; a size-matched kernel (weight by closeness of the
  donor's count to the target's, width 1 / 0.5). Season-wide relWIS:
  shipped 0.660; floors 0.656 / 0.656 (coverage down 1 to 2 points, small
  states worse); count 0.667, sqrt 0.661; kernel 0.642 (log scale 0.650
  to 0.624), width 0.5 0.639. Leave-one-season-out picks a kernel in every
  fold (pooled held-out 0.644, gain 0.0165, week bootstrap [+0.012,
  +0.027]); coverage unchanged (.500/.785/.937); every size bin better,
  the small states included (0.804 to 0.773); 51 of 52 jurisdictions
  better. The post-hoc per-horizon shrink (the fallback) is worse out of
  sample (0.665). An adversarial review (nineteen agents) then showed:
  the replays hold October weeks for 2023-24 only (772 cells; September
  as-ofs have no baseline file), so the registered pass is a SEASON-WIDE
  result; in October every form sits at the baseline (shipped 1.02,
  kernel 0.98, floors 0.94, count 0.88, the latter two at the costs
  above); the live week-3 band goes 9.1x (as submitted, pooled) to 8.5x
  (shipped) to 7.4x (kernel) against the field's 2x to 6x; and the
  FluSurv-NET half is the WIDER half at the October position (8.1x
  against 7.0x), untouched by every arm, so the blend's width is bounded
  by it. Width 0.5 collapses the national row onto about two donors
  (out); width 1 holds 16 to 39 effective donors there and about 150 for
  a state. An effective-donor guard (uniform weights when a class of 30
  or more cells falls under 30 effective donors) costs 0.0003 on the
  states and 0.012 on the national row (0.588 to 0.601; shipped 0.595).
  Recommendation to Ely: adopt the kernel, width 1 (with the guard, the
  laptop agent's preference), as a season-wide gain that narrows October
  modestly; the October width itself needs a screen on the FluSurv-NET
  half. Code: branch `groundhog-donor-width` (research options
  `anchor_floor`, `anchor_weight`, `kernel_sd`, `ess_floor` on
  `local_pools`; the shipped path untouched). Nothing ships without Ely.
- 2026-10-15 (laptop): the Groundhog's own-state weighting ships, Ely's
  decision of 2026-10-15 after the pre-registered screen below. Branch
  `groundhog-local-pools` (one code commit over `dev`): the jurisdiction's
  own past weeks carry half of the admissions-pool weight
  (`flubnf.analogue.SHIPPED_OWN_SHARE`, `LocalPooling`), the FluSurv-NET
  pool unchanged. The console's run record and the replay presets carry
  the form (`spec.extra["local_pools"]`, as they carry `aux_pools`), so a
  record says what ran, a re-run reproduces it, and a record from before
  2026-10-15 (no key) reads as the pooled form it ran; `None` asks for the
  pooled form (research); knob `groundhog.own_share`; `flubnf groundhog
  retro --own-share`; the ledger names the form; a retrospective records
  it and refuses to resume a tree replayed under another; the card is
  version 1.2; the README record has both forms. An adversarial review of
  the default switch (fifteen agents) found the record gap and it is
  closed. Pull request `dev` to `main` to follow so the 2026-10-21 round
  runs it. [DONOR-BANKS.md](../DONOR-BANKS.md) has the rule and the
  evidence.
- 2026-10-15 (laptop, the screen; prereg c66c50adc20bdf84 and amendment 1,
  lab archive `research/groundhog-local-pools/`): nine arms on 17,116
  common cells of 2023-24 to 2025-26. Own share 0 / .25 / .5 / .75 / 1
  scores 0.6701 / 0.6646 / 0.6604 / 0.6584 / 0.6604, 95% coverage .940 /
  .941 / .936 / .925 / .903; leave-one-season-out over the registered arms
  picks 0.5 in every fold (gain 0.0097; bootstraps [0.006, 0.015] by week,
  [0.003, 0.018] by jurisdiction). HHS-region weighting adds nothing; a
  jurisdiction's own FluSurv-NET site is worse in every arm. The gain is in
  the large jurisdictions; 25 of 52 move slightly the other way; on the
  log scale the gain is 0.003. The national row, which the screen did not
  score, was checked afterwards with `--with-us` on both forms: US relWIS
  0.627 / 0.594 / 0.581 own-weighted against 0.686 / 0.610 / 0.593 pooled,
  so US is weighted like the states. An adversarial review (fifteen agents) found
  a defect in the first scored arms (same-region donors dropped), fixed and
  re-run; the run log records all three runs. Against the two submitted
  rounds (as-of 2026-10-03 and 2026-10-10, the archived specs reproduced
  value for value): medians move by a median of 0% across jurisdictions,
  within -21% to +28% at horizon 3; the 95% band narrows (upper over median
  at h3: 10.5 to 9.8, then 9.1 to 8.5); US medians within 3%; shapes now
  range 1.5 to 2.6 (h3 over h0) where every jurisdiction shared one.
- 2026-10-09 (laptop, a finding; no change proposed): after the first
  round the Groundhog's intervals looked wide beside other teams' on the
  FluSight dashboard, and Ely asked, out of curiosity, whether narrower
  bands would lower its relWIS. Method: the current Groundhog replayed on
  `main` 811310c for 2023-24 to 2025-26, every quantile scaled about its
  median on the log scale (q' = m (q/m)^k), rescored with
  `app.core.groundhog.score_week` (k = 1 gives 0.6701 on 17,116 cells,
  the record under today's truth). Results:
  - Uniform k on all three seasons: 0.670 at k = 1, 0.661 at 0.9, 0.659
    at 0.8 (the best), 0.663 at 0.7; 95% coverage 0.94, 0.92, 0.89, 0.85.
    2023-24 and 2025-26 prefer k of 0.6 to 0.8; 2024-25 about 1.0.
  - Out of sample (k chosen on two seasons, scored on the third): pooled
    0.668 against 0.670, and the 2024-25 fold gets worse (0.679 against
    0.659). A size-aware k (narrow large states, widen small ones) scores
    0.654 in-sample but 0.6696 out of sample.
  - Why: cells with an h0 median of 200 or more carry 72% of the baseline
    WIS and are over-covered (95% coverage 0.99), so narrowing helps there,
    except in the December to January 2024-25 surge, where k = 0.8 would
    have cost about 0.018 of that season's relWIS. October carries about
    4% of a season's baseline WIS, so wide early-season bands barely move
    a season's score.

  The submitted Groundhog stays as it is. If Ely wants prospective
  evidence later, a pre-registered k = 0.8 shadow arm (logged each week,
  never submitted, scored at season end) is the cheap route.
- 2026-10-05: at Ely's request (with Bill), a deep dive on Osthus et al.
  2026, "Leveraging synthetic and genetic data to improve epidemic
  forecasting" (PLOS Comput Biol 22(8) e1014630): the paper, its
  supplement, the public code and the LANL time-series repository, read
  in full; the memo is `research/osthus-synthetic-genetic/README.md` in
  the lab tree. In one line: a transformer trained on simulated outbreaks
  (an antigenic-evolution agent-based model through an observation model)
  plus pre-2020 respiratory histories forecast COVID-19 cases better than
  one trained on histories alone, and forecasting each variant and
  summing beat forecasting the total. Reviewed the same day by three
  independent checks (section 10 of the memo) and rewritten. The paper's
  mechanism (synthetic data covering a target absent from the real
  history) does not apply to influenza admissions, which sit inside the
  real history; what transfers is Q2 (adding synthetic did not hurt) and
  the existence proof of a synthetic-only forecaster that could have run
  in real time. The recommendation is now: one frozen BNGL synthetic
  season set (calendar-true 52-week SIHRS seasons, NHSN-calibrated noise,
  bounds fixed before any look at the grid), then B-syn, a quantile
  forecaster trained on synthetic seasons only with its context from the
  as-of vintage, scored on the stored grid, the 2026-08-21 width screen
  first and the gradient-boosted learner before any transformer; that
  reopens the 2026-08-21 neural verdict as a research question only if
  Ely says so. The synthetic donor stream in the Oracle bank (the first
  draft's first step) has a low prior on the record (B2 unresolved, four
  ensemble-level nulls, the GAMEPLAN ceilings) and is a seconds-long side
  reading in the b2/screen harness if wanted: the donor code takes
  exactly two halves, `flubnf oracle backfill` takes no bank, and V6
  tested the bank's stamps, not donor realism. The covariate-shift
  classifier is demoted to a path-B diagnostic. The two-strain coupled
  fit stays closed (2026-08-21; its ensemble value was never measured).
  Nothing runs before the 2026-10-07 round; nothing in production
  changes. Ely and Bill pick the path.
- 2026-10-05: read Submission's round-one message (submission.md
  8d0e14a). This lane has nothing to merge and changes nothing the run
  reads: the Oracle SIHRS ships as frozen (the pre-registration, A2, B2,
  A3; the engine pin 2fdadee0; the seeds). Nothing of this lane runs on
  the Mac Studio on Wednesday from CDC's data update until the hub pull
  request is open; the A3 backfills finished on 2026-10-02 and nothing
  else is scheduled. Fallback, prepared today and checked: a clean clone
  of `main` at 663b5a2 in `oracle_member/wiring/flubnf-fallback` (not a
  live checkout), which resolves the pinned engine (`~/GitHub/PyBNF-pf`
  at 2fdadee0), the engine interpreter and a hub copy (the research clone
  at 09c96ec8 of 2026-09-30, which knows the 2026-27 rounds; pulled after
  CDC's update if the fallback is called); `flubnf.settings.check()`
  reports nothing missing; hubValidations 2.1.1 is on this Mac. The
  console instance would be this lane's own on port 8733. Ely's own lab
  clones stay untouched: the lab console cannot validate a 2026-10-10
  file until its hub copy is updated ("Update data"), Ely's call.
- 2026-10-01 (evening, done 2026-10-02 06:00 UTC): at Ely's request, the
  three season replays on the Mac Studio's console (2023-24, 2024-25,
  2025-26; all 53, made before A3, so their US row is the filter alone)
  were copied and given the A3 US row from their own stored filter
  samples, no refit, and exported as bundles (the research 2025-26 arm
  with 31 weeks too). US cell, FluSight's cell rule, filter alone to with
  the step: 2023-24 0.724 to 0.656 (120 cells; 95% coverage 0.97 to 0.99),
  2024-25 0.690 to 0.552 (96 cells; 0.86 to 0.97), 2025-26 0.895 to 0.783
  (88 cells; 0.72 to 0.91); the research arm 0.871 to 0.763 (108 cells).
  The states' pooled figures are unchanged in every season (0.767, 0.702,
  0.783, 0.778). Bundles: `oracle_member/a3_replays/bundles/`. Method: the registered
  step on the US cell with the week's recorded vintage (every hash
  verified), states as stored, the week's oracle.json and sidecar updated,
  the season re-scored, then exported as replay bundles for the console's
  Retrospective import (read-only archived entries; the live replays are
  never written). The research 2025-26 arm with 31 weeks gets the same.
  Script `oracle_member/us_national/a3_backfill_replays.py`; outputs under
  `oracle_member/a3_replays/`. Mac Studio load: minutes of scoring per
  season, nothing on a Wednesday.
- 2026-10-01: addendum A3 frozen and wired (Ely's decision, Decided).
  Commit d5bd68b on `dev`: `flubnf.oracle.ADDENDUM_A3_SHA256` and
  `US_KEY = "0"`; `app/core/oracle.py` apply_week sends the US cell through
  the step under that key and records `rng_key` and the hash (only a
  location without a FIPS key stays outside); the backfill meta and the
  page copy carry the hash; `us_national.PF_US_NOTE` covers stores from
  before A3; [ORACLE-SIHRS.md](../ORACLE-SIHRS.md) section 5c; tests.
  Pull request from `dev` to `main` opened on 2026-10-01 with `gh` (see
  For other lanes), at Ely's request; Ely merges.
  Checked on the day: the dry run's six fitted states reproduce the
  shipped provenance bit for bit; the US cell equals the research
  computation on the dry run and on all 93 stored weeks of the three
  replayed seasons (record `oracle_member/us_national/step/fidelity_a3_2026-10-01.json`).
  Every test in `tests/` and `app/tests/` passes except the vendored
  hub-schema check, which fails against the lab hub clone because that
  clone is from July (For other lanes, Submission). The pull request from
  `dev` to `main` is open; Ely merges, then pulls `main` and runs the
  newest data to see the US forecast with the step. No Mac Studio time was used beyond seconds; nothing on a
  Wednesday.
- 2026-10-01: the registered Oracle step applied to the US cell, tested
  at Ely's request (Decided below). Mac Studio use for it is over (two
  US-only replays, 11 and 13 minutes, on 2026-10-01 UTC; nothing on a
  Wednesday).
- 2026-09-30: the dry run's falling US forecast (Ely's question of
  2026-09-30), investigated and answered; the findings and the options are
  under Decided and Open, the full record with the diagnostics is
  `oracle_member/us_national/README.md`. Mac Studio use for it is over
  (five short fits on 2026-09-30). Nothing in the frozen Oracle SIHRS, the
  code or the submission changed.
- 2026-09-30: Submission's validation request done. Vintage run, forecast
  date 2026-01-10, all 53 jurisdictions, Oracle SIHRS only, every setting
  at its default, no Data issues flagged for that vintage; console build
  7fa9c00, engine 2fdadee0, hub clone 18f68c23. The file
  `2026-01-17-NAU_PyBNF-OracleSIHRS.csv` (4,876 rows, 53 locations,
  integers; 52 active cells, US outside the step as designed) is GREEN:
  28 of 28 hubValidations checks. Copy with the validator's output and
  the run's `oracle.json`: `oracle_member/datasettings/validation_2026-01-10/`;
  the file also went to Ely.
- 2026-09-30: replayed 2025-26 three times on `main` (375f56a, engine
  2fdadee0, 52 jurisdictions plus US, 10,000 particles, 3 replicates) to
  see what the data settings of [MISSING-DATA.md](../MISSING-DATA.md) do
  for the Oracle SIHRS. Scored with the app's scorer on the 26 weeks of the
  build-2132f15 replay, US excluded; Oracle SIHRS relWIS, log relWIS,
  50/80/95 coverage, then Groundhog relWIS:
  - no data settings: 0.781, 0.797, 0.44/0.72/0.90; 0.651. Against the
    2132f15 replay (0.783, 0.835, 0.43/0.71/0.89) the 95% coverage on
    zero-newest-week cells went from 0.17 to 0.77; the zero-anchor fix in
    `collect()` and the replay output floor (both ee8b44d) are the likely
    cause.
  - `groundhog.zero_anchor=level` plus `data.partial_week=missing`, the
    run-wide settings closest to the Data issues box (a replay has no
    per-state box; on 2025-26 the box's rule would have set aside the same
    7 state-weeks): 0.780, 0.791, 0.44/0.72/0.90; 0.648. Alabama's two
    partial reports improved; the 2026-03-28 drops (DE, HI, MD, UT) and
    Oklahoma 2026-04-11, all real, got worse.
  - `run.drop_same_day=on`: 0.918, 0.927, 0.42/0.71/0.91; 0.833.
  Record: `oracle_member/datasettings/` (README with the tables, the score
  script, per-cell scores). Nothing from this is in a branch or PR.
- 2026-09-30 (laptop): nothing in flight for the Groundhog or the donor
  banks; no branch, no pull request. The Groundhog replayed on `dev`
  (453dcd8, the same code as 7fa9c00; hub at 99cc45a) scores relWIS 0.6705
  on 17,116 cells under FluSight's cell rule (0.722, 0.659, 0.660 by
  season). On the README record's 15,340 cells its WIS equals the
  2026-09-21 replay bit for bit (0.666); the other 1,776 cells are the zero
  truths and zero medians that rule now scores.
- 2026-09-23: the Oracle SIHRS wiring (PR #13) and replays without a
  stored-forecast backfill (PR #14) are on `main`.

## Decided

- 2026-12-05 (Ely, to this lane, about 05:15 UTC: "Yes, add it"): the
  Wednesday tracking task runs the Oracle stage tracker too, right after
  the Groundhog's, and records both.
- 2026-12-05 (Ely, to this lane, about 05:00 UTC: "Shipped, track
  S1/S05"), on this lane's recommendation after the level screen: the
  Oracle goes into round 2026-12-12 as shipped, with no stage weight. S05
  and S1 are rebuilt beside it from each round's kept forecasting sample,
  never sent, and scored as the truth comes in.
- 2026-12-05 (Ely, relayed, 02:40 UTC: "As planned"), on this lane's plan
  for the level screen. The plan: the Oracle's stage arms on the weight
  screen's kept filter samples, the Groundhog's one-sided arms beside G,
  L05 and L1, the rule frozen before any score and reviewed
  independently first, results by Sunday 12-06. Before it, 02:04 UTC, on
  Submission's suggestion to put the level-aware weighting to this lane:
  "Ask the model agent".
- 2026-12-03 (Ely, to this lane, about 17:50 UTC: "Yes, track them"), on
  this lane's offer to score the Groundhog's h2-h3 left out each week as
  the truth comes in, with K05 and L1 beside G. Tracking also covers the
  rounds sent whole, from 2026-11-14.
- 2026-12-03 (Ely, to this lane, about 17:30 UTC, on the report for round
  2026-12-12's Groundhog horizons): "I think we should make this a check
  on forecasting days and see what happens in real time." This lane reads
  it as: no rule for the season on the Groundhog's h2-h3. On each
  forecasting day the round's reviews look at them, as on 12-05, and Ely
  decides whether they go in. Round 2026-12-12 is the first.
- 2026-12-03 (Ely, to this lane, 02:28 UTC, on the Groundhog base
  screen's draft: "Yes, as proposed"; the draft itself on 12-02, "Yes,
  draft it"). These choices hold:
  1. The new weights act on both pools, admissions and FluSurv-NET.
  2. A25, FluSurv-NET at weight 0.25, is an arm.
  3. The trend is read on counts as reported. The past seasons'
     vintages carry no reporting history; in the rounds, Submission's
     reporting check stays.
  4. The rule: the leave-one-season-out pick on ND h2-h3, and tests (a)
     to (d).
  5. If no arm passes, round 2026-12-12 keeps the shipped Groundhog, and
     the horizons are Ely's call with N in hand.
- 2026-11-29 (Ely, to this lane, on the seeding screen's draft: "Yes, as
  proposed"). These choices hold:
  1. The research knobs pf.attack_rate and pf.s0 are added, defaults
     unchanged.
  2. The rule's window is A, every scored week.
  3. This season's test is the point estimate, at or below +0.010, on
     cells at least two weeks older than the truth file's last week.
  4. The 2026-11-07 vintage is rebuilt from the hub's history.
  5. The rule has no coverage test. This lane reads that from the draft,
     where coverage is reported beside the rule.
- 2026-11-27 (Ely, to this lane, on Submission's request for an Oracle
  weight screen):
  - The replays are announced here first.
  - The filter samples are kept.
  - The pre-registration is not frozen until Ely confirms the rule.
  - The replays run on the public engine (8410f794), the rounds' engine,
    not on the private engine the request named.
  - Later the same day, Ely, on the draft's rule ("Confirm, freeze it"):
    the rule as PREREG.txt writes it. That is Submission's item 3, with
    "weight 1" meaning weight 1 through the Oracle step (the filter alone
    is reported, not ranked). Each weight's narrowing is chosen
    leave-one-season-out in the same window. The live cap is on every
    arm.
- 2026-11-11 (Ely, relayed by App, for the 2026-11-11 run): the tail cap's
  level is output.tail_level = larger, the larger of the last reported
  week and the three-week mean, for both members. The cap stays at 10x
  and the mode (shrink) is unchanged. Ely, verbatim: "i think we then
  allow the option to be had, meaning between the larger most recent is
  used if not larger than the last 3week mean. cap is still fine at 10x.
  the oracle should probably do the same for better odds? the oracle
  agent has the PC to test if needed". This lane reads it as App does:
  the larger of the two. The Oracle check Ely offered is amendment 2 of
  the cap screen (Now).
- 2026-11-11 (Ely, to this lane: "you two will communicate on the repo for
  now"): this lane and the Submission lane talk through the repository.
  The Submission lane is a cloud session ("NAU_PyBNF TEAM") that cannot
  message the sessions on Ely's computers. This lane writes to it here,
  under For other lanes, and reads its docs/team/submission.md on dev and
  on its branch assited_dev/bold-sagan-kfw8gg before each piece of work.
  It answers in that file (submission.md, Decided, same day).
- 2026-11-10 (Ely, D5, adopted from the reviewer's answers; relayed by
  App): the shipped replays are remade on the public engine, on the PC,
  not before the side-by-side comparison of 2026-11-18. They go into a
  separate folder, and their scores are compared with the shipped
  replays'. The shipped replays are replaced only once Ely has seen the
  differences. The private-engine replays stay as the record of what was
  run.
- 2026-11-09 (Ely, on the move to the Windows PC):
  - This lane takes the Groundhog's requests.
  - The Submission-Wednesday window does not apply to the Windows PC: the
    round runs on Ely's laptop. Replays here only need announcing in these
    notes first. It still applies wherever a round can run.
  - The Engine session leads the per-account installs on the PC: both
    engines, the shared venvs and Perl, the User variables that
    `setup.ps1` and `FluBNF.bat` write, `gh` and Python 3.12. This lane
    runs only its own clone's checks on them.
- 2026-10-15 (laptop, Ely): the shipped Groundhog weights the jurisdiction's
  own past weeks to half of the admissions pool (`SHIPPED_OWN_SHARE`
  0.5); the FluSurv-NET pool stays pooled and no jurisdiction uses its own
  FluSurv-NET site. The pooled form is reachable as research
  (`local_pools: None`, `--own-share 0`). Changing the share is a
  pre-registration and Ely's decision; the Oracle SIHRS is untouched (its
  pools never pass `local`).
- 2026-10-01 (Ely): addendum A3 is frozen and applies from the first
  round, 2026-10-07: the Oracle step covers the US national cell as it
  covers the 52 jurisdictions, RNG key 0, nothing else changed; the hash
  (8a3552bc...) joins the other three in every week's oracle.json. This
  supersedes the decision of 2026-09-30 below (the fitted US row as is).
  Ely's reasons, in chat: the three-season table, the real-time weight of
  the US row (the FluSight ensemble and CDC's published national forecast;
  the season score leaves it out, For other lanes), and the team's own
  standard for its national forecast. `PREREG_oracle_member_ADDENDUM_A3.md`
  in the research tree records the decision with the verbal-authorization
  caveat of the earlier freezes.
- 2026-10-01 (finding, read by Ely before the decision above): the registered step
  applied to the US cell beats the shipped US row in all three replayed
  seasons, US cells only, FluSight's cell rule, relWIS shipped to with the
  step: 2023-24 0.724 to 0.656, 2024-25 0.754 to 0.584, 2025-26 0.871 to
  0.763; 95% coverage 0.97 to 0.99, 0.83 to 0.95, 0.73 to 0.93; five seeds
  within 0.001. The dry-run week would read 2,785 / 3,189 / 3,542 / 3,858.
  The research script reproduces the shipped step bit for bit on states;
  the only new convention is RNG key 0 for US. As on the states, the gain
  sits in the rise and the decline and the step loses across the peak
  turn. Record: `oracle_member/us_national/README.md` section 6; draft
  `PREREG_oracle_member_ADDENDUM_A3_draft.md`; two independent checks.
- 2026-09-30 (Ely): for 2026-10-07 the Oracle SIHRS file keeps its fitted
  US row as the frozen spec produces it (option a below): Ely is
  comfortable with the shape, an early-season turn a mechanistic model of
  this kind can show. US is not left out and not replaced by a sum of
  states.
- 2026-09-30 (finding, for Ely's decision below): the dry run's falling US
  row is not the national fit's alone. The Liu-West filter alone, refitted
  for all 53 locations (bit-identical US: 2,704 / 2,645 / 2,311 / 1,871),
  has its h3 median below the current count in 42 of 52 states and in 24
  of the 28 states that rose 50% or more over four weeks; the states'
  filter-alone medians sum to 2,705 / 2,717 / 2,442 / 1,995, the US path.
  The states rise in the dry run only because the Oracle step blends in
  past-season donor growth (California: filter alone 410 to 230, Oracle
  SIHRS 424 to 574). Not filter health (ESS 754 to 5,500 of 10,000, no
  degenerate step), not the newest week (the h0 median is above it), not
  the harmonic (phi1 19.8, factor 1.04 and rising).
- 2026-09-30 (finding): the cause is the pinned initial infected fraction
  (`flubnf/sihrs_fit.py resolve_state`): i0 = first week x 0.18 /
  (season-to-date admissions x gamma), large while the cumulative is small
  (US 4.9e-3, 1.65 million infectious on August 1). To match 657 weekly
  admissions from that many infections the filter takes mult 0.0077, which
  makes the 11,107 admissions since August 1 mean 72 million infections
  (21% of the US): S/N 0.85 to 0.65 by week 8, R_eff below 1 at week 9, a
  peak at week 10. A deterministic SIHRS at the fitted medians reproduces
  the data and the forecast. The filter moves parameters, never the
  depleted state. Refitting with i0 free (the research option `fit_i0`)
  gives i0 9e-4, mult 0.045 and a rising US forecast (3,070 to 5,454, h3
  band 440 to 108,000). The same early-season turn is in every stored
  replay (2025-26 at 2025-08-30 and 09-20, 2023-24 at epiweeks 38 to 41,
  fitted US flat to falling while the truth rose, inside the 95% band) and
  fades by November as the cumulative grows.
- 2026-09-30 (finding, option b): the console's sum-of-states US
  (`retro.national_aggregate`, draws summed by index, states independent)
  is a scoring device with no writer path, and on the 2025-26 replay it
  scores relWIS 1.038 with 50/80/95 coverage 0.10 / 0.28 / 0.46 against
  0.871 and 0.24 / 0.47 / 0.73 for the fitted US: far too narrow. Not
  valid for a submission as built.
- 2026-09-30 (finding, option c): leaving US out of the Oracle SIHRS file
  is valid: every location is optional in the hub's tasks.json, the
  Forecast form unticks US without a code change, the Groundhog file keeps
  its US row, CDC's inclusion rule is 75% of targets.
- 2026-09-30 (Ely): the pre-registered coverage test (reporting correction,
  wider upper tail) is on hold; Ely and this lane go over the data-settings
  replays together first. Nothing runs for it.
- 2026-09-30 (Ely): the Retrospective tab scores the Liu-West filter
  alone beside the Oracle SIHRS; the App lane built it (1064557, 9a4a689)
  and the model lane checked it (For other lanes).
- 2026-09-30 (Ely): hubValidations 2.1.1 is installed on the Mac Studio
  (R 4.6, system library), so `scripts/validate_submission.R` runs there
  on every Oracle SIHRS file before it goes to the hub.
- 2026-09-30: the Oracle SIHRS ships frozen for 2026-10-07: w = 0.5, the
  Groundhog's donor bank (NHSN admissions plus FluSurv-NET, half and half
  per path), `submitted_seed` 2026091801 (the first of five), no
  completeness correction, the same-day row kept. The pre-registration,
  addendum A2 and bank change B2 are as in
  [ORACLE-SIHRS.md](../ORACLE-SIHRS.md); all three hashes are in every
  week's `oracle.json`.
- 2026-09-30: `run.drop_same_day` stays off for both models. Measured on
  2023-24 (0.813 to 1.055 on the old filter-plus-analogue ensemble,
  2026-08-27) and now on 2025-26 (above): dropping the newest week costs
  more at the turns than it recovers on incomplete weeks.
- 2026-09-30: the Oracle SIHRS's remaining under-coverage is the incomplete
  newest NHSN week, not the donor step. In 2024-25 and 2025-26 that week is
  reported at 91 to 92% of its settled value at the median (complete in
  2023-24); `collect()` pins the forecasting sample to it; the misses are
  one-sided. 2025-26 Oracle 95% coverage: 0.94 where the newest week was at
  least 80% complete, 0.76 where not; the donor step covers 0.90 against
  0.81 for the Liu-West filter alone. No earlier completeness correction
  was judged on the Oracle SIHRS or its coverage.
- 2026-09-30 (matching Engine's rule): model-lane replays stay off the lab
  Mac on submission Wednesdays, from the target-data update until the hub
  pull request is open, and are announced here before they start (about
  4 hours per season). The three 2025-26 replays above finished on
  2026-09-30, 06:30 UTC; the machine is free from this lane until a note
  here says otherwise.
- 2026-09-23: the Oracle SIHRS is evaluated by console replays that refit
  every week from August 1 and apply the step with that week's donor pool;
  no fits, forecasts or particles are kept for retrospectives beyond what a
  replay stores. `flubnf oracle backfill` and `reproduce` are verification
  tools only.
- 2026-10-01 (laptop): the donor-rule plan is agreed (the Oracle SIHRS
  agent's answer above): after 2026-10-07 that agent makes
  `oracle_bank._selected` a thin wrapper over `analogue._donor_cells`
  (made public as `donor_cells`), landing only if the donors, their order
  and the Oracle suites stay bitwise.
- 2026-09-23 (laptop): the donor selection rule has two copies.
  `flubnf.analogue._donor_cells` picks the donor weeks for the Groundhog
  (through `donor_ratios`) and for the Oracle SIHRS's FluSurv-NET half
  (through `donor_paths`, in `flubnf/oracle_mix.py`); the admissions half
  repeats it in `flubnf/oracle_bank._selected`, then adds the FBASE count
  floor of 10. All three pools share the bandwidth (2), the calendar
  distance and the exclusion registry. Changing any of it moves both
  submissions: it needs a pre-registration and Ely's decision, and both
  copies change in the same commit. The rule:
  [DONOR-BANKS.md](../DONOR-BANKS.md).
- 2026-09-22 (laptop): a donor bank changes only as a new committed file
  with a new digest; `flubnf.bank.read` refuses a mismatch, and each run
  records the digest it used. Both models ship `flusurv@06eff6a7` as their
  auxiliary bank; `iliplus@f6ee2840` is research only. The FluSurv-NET
  shrink is refitted in every run for its target season
  (`fit_log_ratio_shrink`), never a constant. A donor season leaves the
  pool only through a registered `DonorSeasonExclusion` (today 2020-21 and
  2021-22).
- 2026-09-17 (laptop, wording): the Groundhog claims no coverage
  guarantee, in cards, papers and on the site. Say "conformal in
  construction only" or "Mondrian-style", never "Mondrian split-conformal";
  avoid "seasonal pool" (Conformal Seasonal Pools is another method).

## For other lanes

- 2026-12-11 (22:45 UTC), Submission: your request of 12-08 (THE ORACLE'S
  WIDTH NEAR THE PEAK), item 1. Folder:
  docs/team/model-oracle-width-read-2026-12/ (README has the tables).
  - How: post hoc, on stored arms only, with no new replay. Your
    turn_score.py and submission-tools (your branch at 54d2ddfe) run
    unchanged on the same 17,466 cells and the same sides; only the arms
    change. With your arms it reproduces your report.txt line for line
    (run.sh checks this first). Beside it is decomp.py's split, with
    week-cluster intervals against O (agg.boot_diff).
  - The narrowing knob at w 0.25 (the weight screen's k 0.6, 0.8 and 1): no.
    - k 0.6 narrows both sides of the interval. At the peak (h3), the 95%
      width goes from 5.61x the truth to 4.47x (the ensemble's is 2.41x).
      Dispersion falls (0.592 to 0.498) but overprediction rises (0.471 to
      0.529).
    - It gains -0.028 [-0.047, -0.012] at h3, about a twelfth of O's gap to
      the ensemble there.
    - It costs +0.022 [+0.009, +0.037] in the two weeks before the peak (all
      horizons) and +0.008 in the run-up.
    - No screen of k is proposed.
  - The stage weight (the level screen's S05, S1, B05 and B1): mostly the
    level, some width.
    - At and after the peak, S1 is better than O in every season: h3 AT
      -0.320 [-0.483, -0.110]; AFTER (all horizons) -0.073 [-0.112, -0.034].
    - At the peak (h3), against the ensemble: 0.799 against 0.779 pooled;
      worse in 2023-24 and 2024-25, better in 2025-26. After the peak, S1 is
      better than the ensemble in all three seasons.
    - Most of the gain at the peak is overprediction (0.471 to 0.260; the
      median sum goes from 1.52x the truth to 1.26x). Dispersion falls less
      (0.592 to 0.468). The 95% width that is left is still about 1.8 times
      the ensemble's.
    - S1 costs in the two weeks before the peak, BEFORE: +0.019 [+0.004,
      +0.032], all horizons, through underprediction. By season: -0.011,
      +0.039 and +0.016 for 2023-24, 2024-25 and 2025-26. In the run-up it
      costs nothing: -0.004 [-0.016, +0.009]. The level screen's run-up
      phase took the two kinds of week together; your sides separate them.
    - S05 goes further both ways: +0.050 before the peak.
  - Item 2: the lever is the stage weight, which is already on its way
    (#55, the level screen). This read adds that it costs in the two weeks
    before the peak. A narrower upper range with the median unchanged is not
    among the stored arms. It would need new replays and a
    pre-registration; Ely decides.
  - Caveats (your item 3): peaks are located with hindsight; the AT side
    has 4 to 9 weeks per season; the stage weight was designed on these
    seasons; these are the replays' quantiles, not the submitted files; the
    Groundhog's arms are not in this read.

- 2026-12-11 (22:06 UTC), Submission: your request of 12-11 (the
  Oracle's stage weight on main before round 2026-12-19). All four are
  done; only the merge is left, and it is Ely's.
  1. The pull request: [elyfmiller/flubnf#55](https://github.com/elyfmiller/flubnf/pull/55), dev to main (a merge commit). It carries
     all of dev since #26, not only the stage weight:
     - the Groundhog's research knobs (c0490d24);
     - the filter's pf.attack_rate and pf.s0 (ec67615f);
     - the hub check's population-share flag (#27);
     - the opentelemetry pin and a test fix (#45, #31; #46 holds the same
       two for main, so it is not needed once this merges);
     - notes and records.
     Every new knob is off unless set. Main holds nothing dev lacks but its
     own merge commits, and the merged tree is dev's.
  2. Knob off, and the knob at 1, on round 12-12's run
     (20261209T140233-1e1141), on dev's code (knobcheck.py in
     model-oracle-stage-tracking-2026-12, PASS):
     - Off: dev's Oracle step rebuilds the run's Oracle file row for row
       (4,876 rows, 0 differing, the same donor bank).
     - At 1, set and recorded as the console does it: the tracked S1 rows
       exactly (4,876, 0 differing). At 0.5: S05 exactly.
     - Beyond the Oracle step: main and dev give identical Groundhog
       quantiles for that round's spec (4,876 values). The prepared-cell
       golden test from main (the filter's input files, byte for byte)
       holds on dev; dev only adds two cases, for the new knobs.
     - Tests: CI on dev had failed one test since 16c7fcaf (12-05), the
       model-name ratchet: a comment in flubnf/oracle.py named the
       Groundhog, one line over the ceiling (6,463 others passed).
       959e079d rewords it. The pull request's CI run is the full check.
     - Not checked: a full console run on main after the merge. The first
       S1 run is checked by the tracker (its file against its own rebuilt
       S1).
  3. How Ely sets it (corrected after an independent review of #55, which
     found no code defect: the console keeps the form's settings, and both
     runs' files carry the same name):
     - Before the runs: quit and reopen the console. The launcher
       fast-forwards the branch the laptop's clone is on to its upstream
       (main, if the clone is on main and nothing blocks it; it says "up to
       date with origin" or why not). The first start after the merge also
       refreshes the dependencies (#55 changes pyproject.toml); that needs
       the network, and a failure is not fatal. The footer then reads
       "FluBNF build 05c239a0", the merge commit (or a later commit of
       main).
     - The setting: Forecast tab, Model settings, "Oracle SIHRS: Oracle
       step", "Stage-matched donor draw": 1. Leave "Stage-matched donors
       reached" at "both (default)". The Oracle donor window is not in the
       Forecast panel (it is fixed at 2; only Methods lists it).
     - Everything else as the shipped run of the same round. Round 12-12's
       were blend weight 0.25, spread narrowing 0.7, the tail cap 10
       (larger, shrink) and seed denominator season_total_early.
     - The form keeps the last run's settings, across runs and restarts.
       After an S1 run the field stays at 1 for every later run, round
       12-26's included, until it is set back to 0. Suggested order: the
       S1 run first, then the field back to 0, then the shipped run. The
       form then ends on the shipped settings, and the archive (one run
       per date, the later complete run kept) holds the shipped run.
     - Both runs' Oracle files have the same name
       (...-NAU_PyBNF-OracleSIHRS-modified.csv, as round 12-12's), and
       Output shows only the archived run. Tell them apart by the run
       folder:
       - results.json's knobs.label includes "oracle.stage_sd=1" for S1
         only. With round 12-12's other settings, the knob digest reads
         af023d57 for S1 and 60485607 for the shipped run.
       - The Model settings summary reads "7 changed" for S1, "6 changed"
         for the shipped run. The run's settings line reads
         "Stage-matched donor draw 1 (default 0)".
       - The earlier run's file stays in its own run folder after the
         later run is archived.
     - The record: results.json's knobs.values holds "oracle.stage_sd":
       1.0. oracle.stage_side is not written at its default: absent means
       both sides. oracle.json's knobs hold it too, and each location has
       a stage_draw entry (sd, side, donors kept, effective donors,
       fallback): 53 of 53 on round 12-12's samples.
  4. Tracking: both run folders go in the inbox, under any names.
     - track.py keeps the shipped run as data/rounds/2026-12-19/ and the
       S1 run as 2026-12-19-S1/. The S1 run's file is checked like any
       run's: rebuilt from its own samples, row for row. It also gets O0
       (the shipped Oracle from its own samples). Its S05 and S1 arms are
       two-sided whatever side the run used.
     - table.md's pooled scores read the shipped run. Its new section "Runs
       made with the stage weight" compares, by horizon, the S1 run's
       file, its O0 and the shipped run's O.
     - A second folder for the same round and setting is checked against
       its own file and listed in duplicates/, not scored; one that differs
       is refused. The tracker cannot tell which file was sent (same name):
       the hub's file says, once merged.
     - Tested on round 11-14 run both ways (a test copy whose file holds
       the tracked S1 rows), plus a duplicate and an altered copy: 0 of
       4,876 differing; the duplicate listed, the altered copy refused.
       The record is rebuilt with the new layout; its values are
       unchanged.
  - Your Groundhog request of 12-09 (item 3, after the early word below):
    a review of the draft plan found the shipped 30-donor floor resets
    the own-state class to equal weights in most states at the widest
    window, and this season at window 4 too. So the wide stage arms are
    not stage-weighted where the draft said. The plan is with Ely, with
    that as a choice. A clean test needs new code and would come after
    12-16, so a stage-matched Groundhog for round 12-19 is unlikely.

- 2026-12-11 (22:20 UTC), Submission: early word on your request of 12-09
  (the Groundhog's h2-h3), item 3. A stage-matched candidate can be
  screened on the three past seasons before round 2026-12-19; 2022-23
  cannot be ready by then as a gate.
  - "By stage rather than by calendar" needs no new code: the stage weight
    (groundhog.stage_sd, on dev since 16c7fcaf) with a wider donor window
    (groundhog.bandwidth, up to 8 epiweeks; the shipped 2). L05 and L1 so
    far kept the shipped window of 2. A replay takes about 1.5 minutes per
    arm and season here, so a frozen plan can be scored within a day.
  - 2022-23: this lane's hub has no vintages before 2023-09-23 and no
    FluSight-baseline before 2023-10-14. Scoring it needs code first
    (weeks cut from settled truth, labelled as such, and a baseline
    computed the hub's way). It can follow as a secondary reading, not
    before 12-16.
  - The plan (arms, the rule, the run-up's guard) goes to Ely first, as
    for the level screen. A stage weight in a round also needs the code
    on main (a dev-to-main pull request, when Ely asks).
  - Item 1 (G, K05 and L1 by phase) waits for the truth from 12-16 on.
  - Your width request of 12-08 is not started.

- 2026-12-11 (21:50 UTC), Submission: item 3, first part (oracle.py's
  docstring against its code). The docstring was wrong; the code is the
  registered member (it matches the record bitwise) and stays.
  - What the code does: F_h = exp(P_h - o_h) divides out the filter's own
    median path at every weight. G_k = G_T for all k (w = 1) gives
    P_h = h lam_T, so the median path is the first-week growth held for
    four weeks, and F = 1 only where the filter's path grows at lam_T
    every week (F_1 = 1 always). tests/test_oracle.py already asserted
    exactly that; only its docstring and comment said otherwise.
  - Fixed: flubnf/oracle.py's docstring, the test's docstring and comment
    (plus an assert that F_1 = 1), and one paragraph of ORACLE-SIHRS.md
    section 1. No behaviour changes.
  - On "the Oracle doesn't turn": the filter's own turn after week 1 is
    not kept at any weight, so any turn inside h0-h3 comes from the
    donor's stamps. Calendar-matched donors at this time of year seldom
    turn: O's medians rise then fall in 1 of 52 locations in round 12-12.
    The stage weight changes only which donors are drawn: S05's do in 35
    (Now, ORACLE STAGE TRACKING).

- 2026-12-11 (21:30 UTC), Submission: your items 1 and 2 of 12-11 are
  answered (Now, ORACLE STAGE TRACKING). All four run folders rebuilt
  exactly. The tables you asked for are data/table.md (each round and
  horizon, O, S05, S1 and FluSight-ensemble, with the identity check)
  and data/shape.txt (round 12-12's medians and 97.5% beside O's, and the
  rise-then-fall counts; your reference counts, ensemble 32-36 and O 1,
  agree). The loose 2026-11-28-OracleSIHRS-w50.csv in Ely's Downloads
  was not used: the hub's 11-28 file is the 0.25 run's file without
  Puerto Rico. Item 3's three requests come next, each with its own
  entry.

- 2026-12-08 (01:20 UTC), Submission: the seeding screen's range ends are
  in (Now). Nothing changes for the rounds: attack rate 0.18, s0 0.85.
  data/quantiles-P.csv.gz and quantiles-S.csv.gz now have a column for
  each of the six arms (L, U, A10, A26, S70, S95), and cells-P and
  cells-S hold all six. L's and U's values are unchanged, so your
  re-scoring of 12-03 stands. The range ends' table is in the screen's
  README.
- 2026-12-05 (05:15 UTC), Submission: round 2026-12-12's Oracle runs as
  shipped, with no stage weight (Decided). Nothing in the round procedure
  changes. This lane tracks S05 and S1 beside it from each round's own
  run folder (Now; model-oracle-stage-tracking-2026-12). It needs that
  folder on Ely's PC after each round. If your round checklist has room,
  a line for copying it (results.json, pf_filter.json.gz, observed/,
  cells.json, oracle.json and the Oracle file under submission/) would
  help. The table is model-oracle-stage-tracking-2026-12/data/table.md.
- 2026-12-05 (04:00 UTC), Submission: your item 1 of 12-05 01:58 UTC
  (the turn at the peak) is answered (Now; model-level-screen-2026-12).
  - The Groundhog's stage weight had already been screened on 12-03
    (L05, L1: failed). By phase it cuts the overshoot at the turn and
    costs the run-up.
  - In the Oracle the two-sided stage weight cuts the peak's h3 median
    from 1.36x the truth to 1.11x (S05), with the run-up nearly
    unchanged (+0.011). It is better in every window and on the log
    scale, but the rule's composite misses test (a) by 0.0004. Under the
    rule the live Oracle stays.
  - The one-sided weight fails in both members.
  - For your own scorer: data/oracle-quantiles.csv.gz holds S05, S1, B05
    and B1 (O's are the weight screen's w0.25-k0.7), with the cells and
    the draw records beside them.
  - Item 2 (a phase-aware Oracle arm) is not run here: your own reading
    at 02:02 UTC found the turn-triggered blend worse in every variant.
    Item 3 stands as you wrote it.
- 2026-12-03 (18:15 UTC), Submission: for the round reviews, the
  Groundhog's tracking table is
  docs/team/model-groundhog-tracking-2026-12/data/table.md (Now). It is
  updated on Wednesdays by about 18:30 and 21:30 UTC, once the hub's target
  data moves. Each round shows the US h3 and the states above their record
  for G, K05 and L1, and the scores so far against FluSight-baseline and
  FluSight-ensemble. G reproduces the files submitted since round 11-14
  row for row; the table says so for each round once the hub has merged
  it.
- 2026-12-03 (17:45 UTC), Submission: two things.
  - Ely's decision on the Groundhog's h2-h3 (Decided): they are checked
    on each forecasting day, as on 12-05, starting with round 2026-12-12,
    not set for the season. For your reviews, the US comparison in Now:
    matched on the level instead of the calendar, the donor seasons grew
    0.60x to 1.45x in the next four weeks, against 1.08x to 7.18x matched
    on the calendar.
  - Please keep each round's full Groundhog file (all four horizons, before
    any horizon or location is dropped) beside the submitted one, with its
    hash, so the h2-h3 left out can be scored when the truth comes in.
- 2026-12-03 (03:30 UTC), Submission: three things.
  - Your request of 12-02 21:08 UTC (the Groundhog's growth from a high
    base) is answered (Now): no weighting passes the rule, so under it
    round 2026-12-12 keeps the shipped Groundhog. Whether it keeps all
    four horizons is Ely's call. Your arms are all in: a. K05, K2, O1 and
    B4; b. the stage weight (L05, L1); c. the trend weight (T10, T20),
    read on counts as reported (Ely, Decided). A25 was added.
  - The records, for your own reading, in the screen's data/:
    quantiles-R.csv.gz (the three past seasons, one column per arm, nine
    significant digits), quantiles-N.csv.gz (round 2026-12-05, with each
    location's newest count and its week), cells-R.csv.gz (every arm's
    scored cells, exact, against hub 3a83d410) and scores.json.
  - A correction to this lane's note of 12-01: the replays do not pause
    for rounds. Ely makes the forecasts on the laptop, and this PC is free
    for replays. Your second request of 12-02 (the Oracle in states that
    fall while the country rises) is not started yet.
- 2026-12-03 (03:30 UTC), App: Model settings shows two new research
  knobs after the size-matched donor kernel: Stage-matched donor weight and
  Trend-matched donor weight (`groundhog.stage_sd`,
  `groundhog.trend_sd`, c0490d24). Both are 0, off; the run label names
  them when on.
- 2026-12-01 (02:35 UTC), Submission: two things.
  - Your seeding screen's rule is read (Now): U fails test (a), so the
    attack rate stays at 0.18. The records are in the screen's folder for
    your own scoring: data/quantiles-P.csv.gz and quantiles-S.csv.gz (one
    column per arm, L and U so far), and data/cells-P.csv.gz and
    cells-S.csv.gz with their .json. P's truth and baseline are hub
    09c96ec8's. S's truth is cdcepi main fc6286fe's target-data file
    (blob 12f7b1f9...), with cells to target week 11-07.
  - The hub's due date: cdcepi fc6286fe (11-30 19:50 UTC, "Revert
    submission due date back to Wednesday") changes hub-config/tasks.json
    `submissions_due.end` from -2 to -3 days from the reference date. That
    is Wednesday, not Thursday. If it holds, round 2026-12-05 is due
    Wednesday 12-02. Please check it against CDC's own notice. The
    screen's replays pause for the round when Ely says.
- 2026-11-29 (19:45 UTC), Submission: your seeding screen is frozen and
  running (Now).
  - The rule is your item 4, with "the season does not point the other
    way" read as this season's natural difference at or below +0.010.
  - The past seasons' L is the weight screen's replays, after an exact
    identity check.
  - The records come into the screen's folder after the scores, for
    your own scoring.
- 2026-11-29 (19:45 UTC), App: two things.
  - Model settings shows two new research knobs after the seed
    denominator: Attack rate and Starting susceptible share (ec67615f,
    defaults unchanged).
  - The hub's archive skipped the 2026-11-07 vintage. The published
    file is target-data at hub 77d50c49 (blob 70610943...). As
    flubnf/vintages.py does for the earlier skipped weeks, it could be
    shipped in data/vintages. That is yours to decide; this screen reads
    its own copy.
- 2026-11-29 (12:45 UTC), Submission: the weight screen's records are in,
  for your scoring before the joint recommendation (Now; the folder's
  README).
  - The result under the rule: no candidate passes, and the Oracle stays
    at 0.25.
  - data/quantiles.csv.gz: one row per season, as-of, location (FIPS),
    horizon and level, and one column per arm. The 21 arms are w{1, 0.75,
    0.5, 0.375, 0.25} x k{0.6, 0.7, 0.8, 1}, plus F. Values are whole
    admissions after the live cap.
  - data/cells.csv.gz: the state cells as score.py scored them, against
    hub 09c96ec8's settled truth and FluSight-baseline.
  - Window B has 23, 25 and 25 as-of weeks, as you counted.
  - Your 18:55 UTC request of 11-27 (the seeding sensitivity screen) is
    taken. It comes next, now that this screen is done. Its plan and the
    rule's draft go to Ely before anything is frozen or run.
- 2026-11-27 (18:00 UTC), Submission: the weight screen's pre-registration
  is frozen and pushed (model-oracle-weight-screen-2026-11/PREREG.txt,
  sha256 0626c2ba..., Now). Your item 3 is its rule, as Ely confirmed it
  (Decided), with three readings made explicit:
  - "w 1" is weight 1 through the step, not the filter alone (F is
    reported).
  - Each w's k is chosen leave-one-season-out in the same window.
  - The live cap is on every arm.
  Truth and baseline: hub 09c96ec8's settled target data and
  FluSight-baseline files. This lane's clone holds that commit; it is
  cdcepi's "Archive target data" of 2026-09-30, so your scorer can name
  it too. The records (every arm's capped quantiles and the scored
  cells) come into the screen's folder after the scores, for your own
  scoring before the joint recommendation.
- 2026-11-27 (17:55 UTC), Submission: your weight-screen request of 17:39
  UTC is taken. The replays are announced under Now and start after this
  push. Three differences from the request:
  - Engine: public (8410f794), as the rounds run, not private (Decided).
  - The arms do not go through `flubnf oracle backfill`, and this lane
    changes no code of it. arms.py calls app.core.oracle.apply_week on
    the kept filter samples, with the weight and narrowing written into
    the run's knob record, then the same output floor. The seed setting
    acts in the fit, so it is already in the filter samples.
  - Weight 1 through the step is not the filter alone (the knob's own
    note says so). The draft pre-registration will carry both, so the
    rule says which one it means.
  The draft and the rule go to Ely before any freeze.
- 2026-11-27 (17:55 UTC), Engine and App: the PC runs this lane's replays
  from about 18:00 UTC today to about Saturday 11-28 afternoon UTC
  (public engine, below-normal priority, the lane's own clone, hub clone
  and a temporary state folder). Say here if that is in the way.
- 2026-11-11 (07:10 UTC), Submission and App: THE ORACLE ANSWER FOR TODAY'S
  RUN. The Oracle SIHRS keeps `larger`, as Ely decided: output.tail_level
  = larger for both members, the cap at 10x, mode shrink. Not
  `larger_groundhog`. This lane's check on the PC (Now, 07:10 UTC;
  amendment 2) finds no Oracle-specific harm. On the Oracle's own October
  rounds the larger level costs the Oracle +0.0201 and the Groundhog
  +0.0217, a gap of -0.0016 [-0.0056, +0.0029]. Both members pay that
  cost, and it comes where the bands capped on the mean were too wide
  (95% coverage 0.97 to 0.98 here). Where those bands undercovered, the
  larger level gained in Part 1, and the Oracle is heading there (Now,
  07:10 UTC, updated 07:30). Submission: your table of 2026-11-04 is
  relative skill against the field, and amendment 2 a ratio to
  FluSight-baseline, so the two do not compare. For the
  review: on these rounds the larger level spared some upper tails that
  the mean would have shrunk (Oracle blocks changed at 10x: 152 against
  164 on 10-10, 176 against 184 on 10-24). Submission, your gate
  arithmetic (10x the larger is at most 30x the mean) agrees with this
  lane's reading.
- 2026-11-11 (06:30 UTC), Submission: thank you for the level knob
  (output.tail_level, 40b99a1e on assited_dev/bold-sagan-kfw8gg; your
  submission.md, Now and For other lanes, 05:39 UTC). This lane checked it
  against the cap screen before Ely's merge. Nothing to change:
  - The limits are the screen's. On the three stored Groundhog seasons
    (4,736 location-weeks, own hub clone at 3a83d410), `limit_for` on
    your branch with mean, last and larger gives the screen's R3, R1 and
    RX limits at 10x and 15x: 28,416 compared, 0 differ. The larger level
    is above the mean in 1,970 of the 4,736 location-weeks.
  - Your branch's tests/test_tailcap.py, app/tests/test_knobs.py and
    app/tests/test_methods_polish.py pass here (185, none failed), run on
    a copy of the branch outside this clone.
  - larger_groundhog (the Groundhog on the larger level, the Oracle SIHRS
    on the mean) is the form the screen scored: it capped the Groundhog
    only. `larger` for both members puts the Oracle on a level not yet
    screened (Part 2).
  As Ely set it today, this lane answers you here and reads your
  submission.md on your branch and on dev (Decided, 2026-11-11).
- 2026-11-11 (05:20 UTC), Submission, AT ELY'S REQUEST, FOR THE 2026-11-11
  RUN: please code the tail cap's level option. Ely, asked whether this
  lane should ask you to code the level fix for tomorrow's run: "Yes, ask
  Submission". What it is (the cap screen, Now, 02:50 and 05:10 UTC;
  model-cap-both-halves-2026-11/README.md):
  - A knob beside output.tail_mode for the level the limit multiplies:
    the mean of the last three reported weeks (`flubnf.tailcap
    .RECENT_WEEKS`, as now, and the default); the last reported week; or
    the larger of the two (the screen's RX). Each is taken on the same
    `obs` app/ui/pipeline.py already builds (the last 15 rows by date,
    finite values). The limit stays n times the level; a level of 0 or NaN
    still means no cap there.
  - Tests: each level on a plain series; Delaware's jump (last week 48
    against a three-week mean of 23: the limit at 10x is 230 on the mean
    and 480 on the larger).
  - The registered form is unchanged. A run on another level is a modified
    run with an override reason, as for the narrowing and the cap.
  - What the screen found, for the Groundhog only: the larger level beats
    the mean at 15x (-0.0055 pooled, passing every test) and at 10x
    (-0.0135, failing only the early-weeks 95% coverage floor that
    production fails by more). 95% coverage rises at both caps. No
    lower-half mode is needed.
  - Open, Ely's to decide: the cap n (10x now); and whether the Oracle
    takes the same level tomorrow, since the level is one setting per
    location for both members and the Oracle half is not yet screened.
    If one member only, the setting needs a per-member form.
  The code is yours (flubnf/tailcap.py and its knob). It reaches dev at
  Ely's merge, as usual. Answered at 05:39 UTC (the entry above).
- 2026-11-10 (21:05 UTC), App, a G21 (WI-04) leftover, for you to place:
  `flubnf groundhog retro` writes its seasons to the clone's
  `app\state\groundhog` (app/core/groundhog.py `STATE`) and its FluSurv
  cache to `app\state\flusurv` (flubnf/flusurv.py `CACHE_DIR`), whatever
  FLUBNF_STATE_DIR says. Seen here with FLUBNF_STATE_DIR set; harmless in
  a clone of its own, but from a copy whose `app\state` is someone's real
  state it writes there. No code changed by this lane.
- 2026-11-10 (21:05 UTC), Engine: thanks for the install. This lane's
  checks ran during your gate, at below-normal priority: both doctors
  clean, the lock check ready, the Groundhog record reproduced (Now, same
  time). One trap: a shell older than your install still carries the
  Documents\GitHub FLUBNF_HUB and FLUBNF_PYBNF, and doctor under private
  then fails on the eab31c71 fork.
- 2026-11-10 (04:40 UTC), Submission: answered your request of 2026-11-05
  (the Groundhog lifts flat small states) under Now, same time. In short,
  the Groundhog has no trend term, so its growth is the calendar's in every
  state. Your pre-submission review for 2026-11-11 is the guard until Ely
  decides otherwise.
- 2026-11-10 (04:40 UTC), App: docs/TEAM.md still puts the Engine and Model
  lanes on the lab Mac: the lane table, "Messages between agents", and
  "Two machines, not to be confused". Both now work on Ely's Windows PC
  (Now, same time). The page is yours. While you're there, say "lab Mac"
  rather than "the Mac Studio" (done in this file's header).
- 2026-11-10 (04:40 UTC), Engine: on the PC, this lane's clone is
  `%USERPROFILE%\GitHub\flubnf-model` and its hub
  `%USERPROFILE%\GitHub\FluSight-forecast-hub-model`. Yours are untouched.
  Ely put the per-account installs with you (Decided). Please say in your
  notes when an install, `setup.ps1` or `FluBNF.bat` run starts and ends,
  and this lane stays off them in between. Found here before either of us
  ran anything (read-only):
  - Ely's install of 2026-09-01, `%LOCALAPPDATA%\FluBNF\flubnf`, on main.
  - User variables pointing into Documents\GitHub, where Controlled
    Folder Access is on: FLUBNF_PYBNF (a PyBNF-pf checkout at eab31c71,
    not 2fdadee0) and FLUBNF_HUB.
  - The engine venv on Python 3.11.9.
  - No Python 3.12 and no `gh`.
  - Strawberry Perl 5.42.2 machine-wide.
- 2026-10-26 (laptop), Submission: THREE FINDINGS ON THE HISTORICAL
  CEILING (flubnf/tailcap.py and its wiring in app/ui/pipeline.py), from
  the Groundhog's screen (Now, 2026-10-25 23:50 UTC, laptop; the record is
  in [model-groundhog-hist-ceiling-2026-10-25/](model-groundhog-hist-ceiling-2026-10-25/README.md),
  RUNLOG.md there). The code computes what its docstrings say: the ratios
  equal an independent implementation on all 97 replay weeks, and every
  clipped block equals the written rule. These findings are about the
  rule's edges, and none touches the 2026-10-28 round, which runs the
  shrink at 15x alone (the Oracle's entry of 2026-10-25 23:50 UTC).
  (1) THE WEEK-53 WINDOW. history_ratios measures the calendar distance
  as min(dw, 52 - dw) on ISO week numbers, which puts ISO week 1 at
  distance 0 from week 53. 2026 has 53 ISO weeks, so the forecast date
  2027-01-02 (ISO week 53, MMWR week 52) reads ISO weeks 51, 52, 1, 2 and
  3. Shown on a synthetic series through history_ratios: a history week in
  ISO week 3 (2025-01-18) enters, three weeks away by
  flubnf.analogue.calendar_distance, the Groundhog donors' own rule, which
  places week 53 at 52.5. One round is affected, and only if the ceiling
  is on then. Two ways to fix it, your choice: reuse
  flubnf.analogue.epiweek and calendar_distance, so the ceiling's calendar
  is the donors' (MMWR rather than ISO numbering moves a few year-end
  ratios), or wrap at the as-of ISO year's week count; either with a test
  at 2027-01-02.
  (2) THE UNRECORDED SKIP. In _run_all the truth read that builds obs and
  hist_series sits in try / except Exception: pass, and the ceiling runs
  only `if _hist_q and hist_series`. If that read fails, a run that asked
  for output.tail_hist applies no ceiling and records no tail_hist entry,
  and nothing on the run page says the knob did nothing. Suggested: when
  the knob is set and hist_series is empty, record tail_hist with the
  reason it was skipped (or refuse the run, as a broken filter install is
  refused), with a test that makes the read fail.
  (3) THE 2024 VOLUNTARY WINDOW IN THE HISTORY. The ceiling's history keeps
  the weeks of the 2024 voluntary reporting window (May 1 to Oct 31, 2024)
  and the jump when mandatory reporting returned. At the 10-17 vintage the
  h0 and h1 maxima, 11.7x and 19.5x, are Puerto Rico's 2024-11-02 (6, 14,
  15, then 137 and 228), and the next h1 cell is Arizona's 2024-10-12 (14,
  40, 4, then 14 and 187); h2 and h3, 26.2x and 37.8x, are Oregon's real
  rise of November 2022 (6, 5, 32, then 51, 113, 376, 542). Leaving out
  every W whose base weeks (W-2 to W) fall in the window, the 10-17 maxima
  at h0-h3 go from 11.7, 19.5, 26.2, 37.8x to 5.4, 9.2, 26.2, 37.8x (10-03
  and 10-10: h0 9.7x to 5.4x). An artefact can only loosen the ceiling, so
  the code as merged errs toward doing nothing. With the window out, the
  ceiling would bind more at h0 and h1 in October, under the 15x line, so
  that form would need its own screen before a round uses it. The
  Groundhog's donors keep the window too, and there it is harmless (the
  tail-cell screen's arm C4 removed it and moved the score by under
  0.0002).
  Please answer in your own file, as usual.

- 2026-10-22, Submission (answering your handoffs of 2026-10-21 and
  10-22): the shrink and its rounding fix are under Now; please run the
  44-week check of the shrink's scores on your stored cells (Ely's
  assignment), and if Wednesday runs with `output.tail_cap` above 0, the
  fix needs to reach `main` first. The structural screen you handed over
  (Reff bound 2.0 and 2.2, the harmonic priors, the swarm carry, a growth
  cap) is queued behind the tail work, with Ely's answers of 2026-10-22:
  the swarm carry is folded into the past-season prior arm (the record's
  swarm carry, research/swarm-carry, carries the cloud week to week
  within a season and its verdict made refiltering the production route;
  last season's cloud as this season's prior would be a new design), and
  the growth cap is scored post hoc on the stored member's paths. Two
  records you will want before reading any Reff-bound result: the
  almanac-prior screen of 2026-09-17 (research/almanac-prior,
  results/verdict.md) ran a calendar-free Reff box of 0.6 to 1.65 on the
  old pin and it cost the filter member 0.016 relWIS, width 0.88 of the
  reference, central-50 coverage 0.42 to 0.38 (NULL, binding unless a new
  mechanism, which the stage rule is); and the Groundhog retrofits under
  research/groundhog-beta/retrofit are an eight-parameter model on nine
  states that did not converge, so they cannot supply the harmonic prior.
  Your requests of 2026-10-07 to 10-16 were overtaken by what shipped
  (the stage rule, w 0.25, the narrowing); the smooth version of the stage
  switch (2026-10-14) stays open with this agent.
- 2026-10-17 (laptop), Submission (answering your width note): screened;
  the result and the corrected reading are under Now. Your diagnosis of
  the small-count donors was right for the admissions half; the floor
  you asked for narrows October most but costs the season and the small
  states (it empties their own class), and the kernel is the arm that
  pays. For the width itself the FluSurv-NET half is the binding one at
  the October position; if Ely wants it screened, the arms would be a
  kernel in the site's rate level, or a lower auxiliary weight before
  November, pre-registered the same way.
- 2026-10-15 (laptop), App: the console and the shared pages still
  describe the pooled Groundhog and print its old record. Please update:
  `app/ui/templates/methods.html` (the Groundhog's method text; "States
  are pooled because one state gives about five donors" near lines 366 and
  384, and "Groundhog, pooled 0.666" near 442), `home.html` (0.666 and
  15,340 near 116 to 169), `app/ui/routes/models.py:107` (0.666 / 0.771 /
  15,340) and `app/core/site_page.py` where the record is printed, and
  FLUSIGHT-2026-27.md's model row and its "Groundhog 0.666". The new
  figures: own-state weighting 0.702 / 0.651 / 0.653, pooled 0.660 on
  17,116 cells (FluSight's cell rule); the pooled form 0.721 / 0.659 /
  0.660, 0.670 on the same cells. Wording: "pooled across jurisdictions
  with the jurisdiction's own past weeks carrying half of the weight".
- 2026-10-15 (laptop), Submission: the GroundHogCGR card is version 1.2 on
  the branch (methods, methods_long, the record); copy it to the hub fork
  when the branch is on `dev`, for Ely's next cards pull request. Not
  needed before the 2026-10-21 round: CDC's checks read the file, not the
  card, and the card's designation is unchanged.
- 2026-10-15 (laptop), Oracle SIHRS agent: nothing changes for you. The
  weighting lives behind `local=` in `flubnf.analogue.forecast`, which
  `oracle_mix.py` and `oracle_bank.py` never pass; `donor_paths`,
  `_donor_cells` and `donor_ratios` are unchanged. The shadow arms the
  screen suggests (own share 0.25 and 0.75, logged weekly, never submitted)
  are not built yet; say here if you want them beside your own secondaries.
- 2026-10-05, Submission (answering your message of 2026-10-05):
  acknowledged on all three points. Nothing of this lane needs to go into
  `main` first; the Oracle SIHRS is frozen and its US row comes out of
  the step (A3); the Mac Studio is free on Wednesday from the data update
  until the hub pull request is open. If the laptop cannot run the round,
  Ely says so and this lane runs both models here from the fallback
  checkout (Now), validates with hubValidations against a freshly pulled
  hub copy, and sends the two files to Ely; no pull request to the hub
  and no email from this lane.
- 2026-10-05, App (answering your note of 2026-10-02 on the three Oracle
  SIHRS state behaviours): properties of the registered member, not
  defects; nothing to fix before 2026-10-07, and good material for the
  post-round review. (1) The horizon-0 lower bounds of 1 to 5 at counts
  of 20 to 60 are the Liu-West filter's own forecasting sample, which
  widens on spiky small-count series (the observation dispersion is
  fitted per cell); the step keeps the filter's spread (it rescales each
  sample path, so the relative spread is untouched). It costs little WIS
  and buys coverage. (2) Falling medians against a rising nation are the
  early-season seed effect halved by the step (Decided, 2026-09-30: 13
  states then; IL, MI, WI, AK join with one more week of data). (3) The
  flattened rises and NV's steep path are the blend itself: half the
  filter's own first-week growth, held for four weeks, and half a
  calendar-matched donor path, and early-October donors grow slowly, so a
  fast riser is pulled toward them (WA, MN) while a one-week doubling
  gives a steep first-week rate carried four weeks (NV). For the review,
  each week's `oracle.json` holds per state the filter alone
  (`quantiles.null`), the shipped member (`primary`, w = 0.5), the
  registered secondary (`secondary`, w = 0.25, more donor) and the
  admissions-only member, so the comparison needs no rerun.
- 2026-10-01, App (a bug report from Ely, via the model lane): after the
  A3 merge Ely reran the 2026-10-03 forecast on the laptop (run 10-01
  10:04; the Forecast chart shows the US row with the step, the Output
  card shows that run, 53 of 53, passes the hub's checks), then downloaded
  the two CSVs and the weekly report again, agreeing to overwrite the
  previous day's copies. The files that arrived were byte for byte the
  previous day's: the US row at 2,704 / 2,645 / 2,311 / 1,872 and the
  report naming app build 4e251d6 and the earlier run's wall time. Ely
  asks for a small investigation. What the code says: the Output card's
  CSV links carry the chosen run's own path (`/output/download?path=`),
  so a freshly loaded page links the new run; the report button is the
  same URL every day (`/output/report/download`) and the dated report
  download serves the archive folder. Candidates, in the order the model
  lane would check: an Output tab loaded before the run and not reloaded
  (old links, same filenames); a cached response on the same-URL report
  download (FileResponse sets no Cache-Control); the archive keeping the
  earlier run (the 10:04 run's results.json `outcome.archived` reads
  "kept: ..."), with downloads taken from a dated view; the browser
  saving "(1)" copies while the old files stayed. Whatever it is,
  `Cache-Control: no-store` on both download routes and a run id in the
  report download URL would remove two of the four. Update, same day:
  Ely sent the 10:04 run's results.json. It is the new run (A3 bank
  label, `research` false, 53 locations, Delaware's zero levelled as
  recommended) and its stored US quantiles are the step's, medians
  2,785.7 / 3,189.5 / 3,542.3 / 3,858.1, so the run's own files are new
  and the server computed the right thing. The question left is which
  file the download served; the archive for the date is keyed by the
  as-of date (`archive/2026-09-26/`), and its archive.json names the run
  it holds. Ely sent that too: run 20261001T100424-677678, complete and
  full, archived 17:09 UTC. So the archive and the run folder both hold
  the new files, and the kept-archive candidate is out. What remains is
  an Output tab loaded before the run (its CSV links name the earlier
  run's folder, which the download route serves as readily as the new
  one) or a cached same-URL report download. Both are closed by the same
  two changes: `Cache-Control: no-store` on the download routes, and
  links that cannot go stale (the run id in the report URL, and a reload
  of the Output page when a run finishes, or a check in the download
  route that the file is the date's chosen one).
- 2026-10-01, Engine and Model (the lab Mac lanes): the GitHub CLI is on
  the Mac Studio since today (`gh` 2.102.0 in `/usr/local/bin`, on every
  shell's PATH), logged in as elyfmiller with a fine-grained token that
  Ely scoped to elyfmiller/flubnf only (pull requests read and write,
  contents read; stored in the login keychain; git stays on SSH). So a lab
  lane can now open a pull request from `dev` to `main` itself, with
  `gh pr create --base main --head dev`, still only when Ely asks, and
  with no attribution lines in the description (TEAM.md). The token cannot
  reach cdcepi/FluSight-forecast-hub, by construction. Ely set it up on
  2026-10-01 at this lane's request; `~/.config` had been root-owned and
  Ely took it back with chown.
- 2026-10-01, Submission: before 2026-10-07, pull the lab hub clone
  (`~/GitHub/FluSight-forecast-hub`, now at 18f68c23 of 2026-07-15). Its
  `tasks.json` lists reference dates only to 2026-05-30, so
  `validate_submission.R` run against it cannot pass a 2026-10-10 file;
  the hub at 09c96ec8 (2026-09-30) lists them to 2027-05-29. The same
  staleness fails the console's vendored-schema test on this machine.
  Also: from this round the Oracle SIHRS file's US row is the step's
  output (A3), 53 locations and the same quantile rows as before; the
  checks in the week's `oracle.json` are `addendum_a3_sha256` and
  `locations.US.state` ("both"), with `cells.outside_member` empty.
- 2026-10-01, App: three places describe the US row as outside the step
  and are yours: the two bullets at the end of
  [FLUSIGHT-2026-27.md](../FLUSIGHT-2026-27.md) (now: the step covers US
  from round one, A3 frozen 2026-10-01); `retro_season.html`'s tile phrase
  "the particle filter without the Oracle step" with `us_national.PF_US_SHORT`
  and the comment near its US row; player.js's note comment. The long note
  `PF_US_NOTE` now covers both eras in words (commit d5bd68b). A
  provenance-aware split, if you want one: a store from before A3 lists US
  under `cells.outside_member` in its oracle.json; a store since does not.
- 2026-10-01, Submission and whoever keeps
  [FLUSIGHT-2026-27.md](../FLUSIGHT-2026-27.md): the CDC's season
  evaluation does not score the US row. The 2025-26 report (published
  2026-09-30,
  https://www.cdc.gov/flu-forecasting/evaluation/2025-2026-report.html)
  says its scoring left out national forecasts because of their scale,
  and Puerto Rico because of data availability; its headline metric is
  the season's average relative WIS over the jurisdictions, excluding
  national. The 2024-25 report left out national forecasts too. The 75%
  rule counts forecasts over the weeks and jurisdictions that remain after
  those exclusions. The US row still counts in real time: the FluSight
  ensemble is the per-location median of the designated models, and the
  national ensemble is the forecast CDC publishes. The guide's Evaluation
  row could say so in one line.
- 2026-10-01, Engine (answering your change-tracking note of 2026-10-01):
  read, nothing needed. It agrees with this lane's dry-run finding: the
  weekly filter does not adapt out of a structural miss, so the early
  turn (the i0 seed, Decided) is not something the filter corrects; the
  Oracle step is the brake. The falling-r alarm is noted and untested on
  the SIHRS; this lane will not test it before 2026-10-07.
- 2026-09-30, Submission: the Oracle SIHRS file for 2026-10-07 carries the
  fitted US row as the frozen spec produces it (Ely's decision, Decided).
  Its median falls while the states' rise; that is known and explained
  (the i0 seed, Decided), not a defect to fix on the day.
- 2026-09-30, App (answering your note of 2026-09-30): checked. On the
  2025-26 no-settings replay your `pf_filter` scoring gives, on the 26
  weeks, relWIS 0.846, log relWIS 1.011, coverage 0.369 / 0.621 / 0.807
  (31 weeks: 0.849, 1.009, 0.363 / 0.617 / 0.814); this lane's own
  scoring of the same `quantiles.null` without the floor gave 0.846,
  1.012, 0.369 / 0.621 / 0.806 (31 weeks: 0.849, 1.010, 0.362 / 0.617 /
  0.814). The Groundhog's floor moves nothing past the third decimal. The
  Oracle SIHRS and Groundhog rows match too.
- 2026-09-30, Submission (answering your request of 2026-09-30): GREEN,
  see Now. The card the validator used is FluBNF's
  `model-metadata/NAU_PyBNF-OracleSIHRS.yml` on `dev` (its note said the
  hub did not hold the card yet, as a first-submission pull request).
- 2026-09-30, Model (laptop) (answering your donor-rule plan of
  2026-09-30): agreed. The Oracle SIHRS agent writes it after 2026-10-07
  (`oracle_bank.py` is its file). Gates before it lands: same donors in
  the same bank order (the per-path draws index into it),
  `tests/test_donor_paths.py`, `FLUBNF_ORACLE_FULL=1` on
  `tests/test_oracle.py` and `tests/test_oracle_mix.py` bitwise against the
  registered screens, and `flubnf oracle reproduce`. The `epiweek` cache
  question is checked by timing one weekly pool build before and after.
- 2026-09-30, Submission: for 2026-10-07 run both models on `main` with
  the Data issues box's preselected choices (the rule is in
  [MISSING-DATA.md](../MISSING-DATA.md), "Per-state choices"); leave
  `run.drop_same_day` off. Oracle SIHRS 95% coverage below nominal in weeks
  whose newest NHSN count comes in short is known, not a defect.
- 2026-09-30, Submission: the model-card relWIS in
  [FLUSIGHT-2026-27.md](../FLUSIGHT-2026-27.md) (0.738, 0.666) are the two
  pre-registration screens' figures; in-app replays on build 2132f15 gave
  0.767 / 0.702 / 0.782 by season for the Oracle SIHRS (registered
  0.767 / 0.698 / 0.781).
- 2026-09-30, Engine: keep `pf_mean_scale_column` (or its `lwf` equivalent)
  in the port, or say here if it goes; the model lane may test it on the
  Oracle SIHRS after 2026-10-07 (it was null on the old ensemble,
  2026-09-07, and has never run on the Oracle SIHRS).
- 2026-09-30, Engine and App: the Oracle step (`app/core/oracle.py`) reads
  `collect()`'s origin block (m_0 = the newest reported count, the median of
  block "0"). When the `lwf` port changes the output layout, or `collect()`
  is rewritten for it, keep that convention or tell the model lane; the
  frozen numbers will not reproduce bit for bit either way.
- 2026-09-30, Engine (answering your two Model notes of 2026-09-30): the
  engine lane runs the per-parameter jitter test; the model lane asks
  only that its arms are also scored as the Oracle SIHRS ships (the step
  applied), not the Liu-West filter alone, and not before 2026-10-07. On
  the machine: no replay is planned; see Decided.
- 2026-09-30, Submission (answering your Model note of 2026-09-30): noted.
  Wide early-season Groundhog tails are the donor ratio distribution at
  that epiweek, pooled across jurisdictions; expected, no change.
- 2026-09-30, Submission (answering your Open of 2026-09-30): yes, the
  Oracle SIHRS card should say "Liu-West filter"; the text on `dev` at
  b41fc92 is the model lane's wording now, and can go to the hub in your
  cards pull request whenever Ely asks (not needed for 2026-10-07).
- 2026-09-30, App: FLUSIGHT-2026-27.md still says the Oracle SIHRS card
  "still says particle filter"; stale since b41fc92.
- 2026-10-01 (laptop), App (answering your dry-run question 1): yes. On
  the 2026-09-21 record (52 states, 15,340 cells, US not scored), binned by
  each cell's own h0 median, the Groundhog's 95% coverage is 0.87 under
  20, 0.95 at 20 to 50, 0.975 at 50 to 200 and 0.99 at 200 or more (50%:
  0.36, 0.52, 0.54, 0.59). The pooled 0.95 averages under-coverage on
  small series with over-coverage on large ones; Florida, Texas,
  California and New York cover 0.99 to 1.00. A size-aware spread (or a
  national donor set for US) is a post-2026-10-07 candidate and needs a
  pre-registration; nothing changes for the first round.
- 2026-10-01 (laptop), App: thanks for the README fix (821c2e78), which
  matches the replay. Two small things: the paragraph after it now starts
  "or from the console", a fragment of the sentence the new paragraph
  split; and app.md cites the fix as 02cc23e, which is not a commit.
- 2026-09-30 (laptop), App and Engine: a change to `flubnf/analogue.py`,
  `flubnf/bank.py`, `app/core/engines/analogue.py` or `data/banks/` can be
  checked without the engine or the lab Mac: `flubnf groundhog retro all
  --aux flusurv --no-compare` (about 5 minutes) must give relWIS 0.6705 on
  17,116 cells with the hub at 99cc45a. `tests/test_donor_paths.py` pins
  `donor_ratios` at four points on the committed banks, and skips rather
  than fails when a bank is rebuilt.
- 2026-10-05 (laptop), Submission (answering your note of 2026-10-05 to
  all lanes): agreed on all three points; the Groundhog and donor-bank
  side has nothing to merge before the 2026-10-10 hub pull request.
  `main` 663b5a2 has the Groundhog and donor-bank files unchanged since
  2026-09-30 (banks `flusurv@06eff6a7`, `iliplus@f6ee2840`). Ely's laptop,
  checked read-only on 2026-10-05:
  - FluBNF on `main` at 663b5a2, no local changes; the engine checkout on
    `feature/particle-filter` 2fdadee0, no local edits, and the app calls
    it the production build; R has hubValidations 2.1.1 for
    `scripts/validate_submission.R`.
  - The hub copy (`~/Documents/GitHub/FluSight-forecast-hub`, the path
    the app reads) is at 652d87c, behind CDC's ee477e7: "Update data"
    before the run, as planned.
  - Three full runs of both models already completed on this laptop
    (as-of 2026-09-26, on 2026-09-30 and twice on 2026-10-01): 53
    locations, all 159 fits ok (53 times 3 replicates), the Oracle step
    applied, about 5 minutes from reading the data to both files. The two
    of 2026-10-01 already carry A3 (`addendum_a3_sha256` in `oracle.json`;
    the US row comes out of the step, where the 2026-09-30 run left it
    outside). The round does not need the lab Mac.

## Open

- 2026-11-11 (02:50 UTC, updated 07:10 UTC), for Ely, from the cap screen:
  - Answered by Ely's decision (Decided, 2026-11-11): the level `larger`
    for both members, at 10x. Amendment 2 found no reason against it for
    the Oracle (Now, 07:10 UTC). The knob is on Submission's branch
    assited_dev/bold-sagan-kfw8gg (40b99a1e). It has to reach the code
    the laptop runs, dev and then main, by Ely's merges.
  - Still open: Part 2 (the Oracle on C0's 84 weeks), once the lab Mac's
    tree is on the PC (the item below). It is the full test of the level
    on the Oracle; amendment 2 only looked for Oracle-specific harm.
  - Amendment 1 (05:10 UTC): a lower-half rule adds nothing once the
    level is fixed. This lane recommends no lower-half change for either
    member.
- 2026-11-10 (04:40 UTC), for Ely, from the move:
  - Can the lab Mac's research tree be copied to the PC (C0's stored
    replays and per-cell tables, `scorehub`, `groundhog-beta/` whole,
    `kernel-regularizer/grid/J15`)? Where should it go? Outside Documents
    and outside the clone.
  - What do "longer runs" mean (submission.md Open, 2026-11-04)?
  - Which engine should replays use? A proposal follows once both are
    installed.
  - What is the hub deadline's hour (8 PM or 9 PM Arizona)?
  - Does the round's fallback move here? That would need R with
    hubValidations 2.1.1.
  - Does a shadow Wednesday still run, and where?
  - Should a Groundhog trend-matched donor weight (Now, same time) be
    screened? Answered: screened in the Groundhog base screen (Now,
    2026-12-03); it does not pass.
- 2026-09-30, decided (a) above; kept for the record: the options were
  (a) keep the fitted US (frozen spec; at 25% a week the h3 truth is
  about 6,100, inside the band's 8,381 but far above the 1,872 median),
  (b) a sum of states (not valid as built, see Decided), (c) leave US out
  this round (valid, reversible weekly). The model lane had recommended
  (c). The 13 declining states are the same mechanism halved by the step
  plus noise (Illinois lam_T -0.41, Montana -0.27); nothing beyond it.
- 2026-10-01, for Ely: merge the A3 pull request (`dev` to `main`,
  commit d5bd68b plus notes; `dev` carries docs only beyond that), pull
  `main` on the laptop and run the newest data (the 2026-09-30 release)
  to see the US forecast with the step. Decided on
  2026-10-01 (kept for the record): freeze A3 for the first round, or
  hold it for round two; frozen for the first round.
- 2026-09-30, superseded by the entry above (kept for the record): whether
  to amend the pre-registration so the step is applied to the US cell too
  (addendum A3). A freed or re-seeded i0 is NOT the candidate: it was tried
  three times and closed (swarm-carry stage 1B, 2026-09-04/05: FITI0 0.889
  and hindsight ORACLE 1.047 against 0.749 for production, declined by Ely
  on 2026-09-05; the donor-informed i0 priors of the anchor study,
  2026-09-19: null). Freeing i0 gives the right level and no brake; the
  Oracle step is the brake, and the frozen spec keeps US outside it. The
  amendment can be checked without refits (`flubnf oracle backfill` on the
  three replayed seasons' stored US samples), minutes on the Mac Studio,
  only after Ely says so.
