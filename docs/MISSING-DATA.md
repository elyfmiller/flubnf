# Missing data in the NHSN hub series

The question: when a state does not report, should the models fill the gap (a spline between the two
neighbouring weeks) instead of treating it as absent or as a 0? This page answers it from the hub's own
record: the 90 archived vintages (2023-09-23 to 2026-07-04, `auxiliary-data/target-data-archive/`) and the
settled `target-data/target-hospital-admissions.csv`. The survey scripts are not part of the app; every
number below comes from the hub files as published. (The eight scored weeks the archive skipped, shipped
since as `data/vintages/`, are not in these counts; see [data/README.md](../data/README.md).)

## What the models do today

The policy is "dropped, never imputed" (`app/core/data.py`).

- **Groundhog.** NaN rows are dropped. If the newest reported count is 0 the forecast is a ratio times 0,
  so the location abstains (`flubnf/analogue.py`, anchor <= 0 returns None). Zeros are also never donors.
- **Oracle SIHRS (particle filter).** NaN weeks are dropped with their true week offsets kept, so a gap is
  simply an absent `.exp` row: the filter propagates through it with no likelihood term. A 0 is a real
  observation and enters the negative-binomial likelihood as 0.
- **Oracle bank.** `_fill_loglinear` (interior NaN, log-linear on log(y+0.5), at most 2% of cells) is used
  only by convention C, which no arm reads.

## How missing data actually appears

"Large neighbour" means the larger of the two neighbouring weeks is 10 or more.

| Case | Settled target-data | 90 vintages |
|---|---|---|
| Absent rows (week missing from the file) | 0 | 0 |
| NA weeks | 36: MA 17, MN 14, WV 5, all 2024-05-18 to 2024-10-05 | interior only, the same 2024 weeks, in 58 vintages; run lengths 1, 5, 6, 11 |
| NA at the newest week (the real-time case) | 0 | 0 |
| Interior NA gaps of 1 or 2 weeks | 2 (MN 2024-09-21 and 2024-10-05, both between zeros) | the same two |
| Interior zero runs, small neighbours | 447 runs, 964 weeks (VT, DE, RI, NH, MT, ND lead) | |
| Interior zero runs, large neighbours | 14 runs, 23 weeks: 11 in the 2024 voluntary-reporting months (NC 8 weeks before 77; LA, MS, NJ, MN around 2024-10-12) | 1 to 2-week ones inside a fit window: LA, MS (2), NJ, MN, in the 30 vintages of 2024-25 |
| Newest week reads 0 | | 119 location-weeks in 35 vintages; every one after a week of 7 or fewer, none after 10 or more |
| Newest week collapses (under a fifth of a prior week of 20 or more) | | 17 location-weeks; 9 were later revised to at least twice the reported value (PR 3, AL 2, NJ, ID, AZ, HI) |

**Is 0 really missing?** Not at the newest week. Of the 119 newest-week zeros, 93 (78%) are still 0 in
settled data; 26 were revised up, to at most 5 (mean settled value 0.35). Newest-week counts of 1 to 3 are
revised up about as often (90 of 344, 26%, mean +0.72). A newest-week 0 in this archive is a genuine low
count in a small state, not a non-report. The hub signals a non-report with NA (only in the 2024 pause) or,
in real time, with a **collapsed partial count**, not with 0.

## Replay (Groundhog, every archived vintage, settled truth)

Scored with the project's WIS (`flubnf/wis.py`) against the validated FluSight-baseline construction
(`flubnf/baseline.py`); "cells" are location x horizon. The Groundhog runs for real here; the particle
filter does not (the engine is not installable in this environment), so no PF replay was possible.

| Rule (newest week treated as unreported, anchor moved back, horizons as-of-aligned) | Location-weeks | Cells | Current / baseline | Rule / baseline | Rule / current |
|---|---|---|---|---|---|
| Newest week 0, carry back up to 2 weeks | 96 (+18 longer runs kept, +5 without settled truth) | 168 | abstains | 1.022 (0.937 on 136 cells with truth > 0) | not comparable |
| Newest week under 0.2 x a prior week of 20+ | 15 scorable of 17 | 60 | 1.174 | 0.383 | 0.326 (8 of 15 better) |

The partial-week result is thin and concentrated: without Puerto Rico and Alabama the ratio is 0.768.
It is also threshold-sensitive: with 0.35 instead of 0.2 (50 location-weeks) the rule is worse than the
current forecast outside PR and AL (1.661), and at 0.5 it is worse overall (1.195, 169 location-weeks).
Only a severe collapse looks like a non-report; a moderate drop is usually real.

## What is not worth building

- **Interior fill (log-linear or PCHIP on log(y+0.5)).** The hub has two interior 1-week NA gaps and both
  sit between zeros, so either fill returns 0. Longer gaps (5 to 11 weeks) are the 2024 pause, where a
  spline has nothing to interpolate from. The PF already handles a dropped week natively; filling it only
  invents a likelihood term. No knob was added.
- **Longer than 2 weeks.** Two weeks either side is already a guess across a quarter of a wave's rise.
- **Trailing interpolation.** Impossible in real time: there is no right-hand neighbour.

## What ships (both off by default)

Two model settings in the Fit window group (`app/core/knobs.py`, rules in `app/core/missing.py`):

- `data.trailing_zero`: keep (default) or missing. Missing: 1 or 2 newest weeks of 0 after a positive week
  are treated as unreported. The Groundhog then forecasts instead of abstaining, at about baseline skill;
  the PF fits without those weeks. It buys coverage, not accuracy.
- `data.partial_week`: keep (default) or missing. Missing: a newest week under a fifth of a prior week of
  20 or more is treated as unreported. The strongest replay result, but 15 events; it needs a
  pre-registered season replay with the PF before anyone turns it on for a submission.

Both members trim a flagged week exactly as `weeks_to_drop` does (horizon h reads h + k weeks from the
moved anchor, so labels stay as-of-relative), a modified run is marked and exported under the non-hub name
unless overridden, and every flagged week is listed in the run record (`data_flags` in the outcome, one
line under "Missing-data rules" on the run page; the PF also records it per cell in `cells.json`). With both
at keep, the engines take exactly their shipped path.

A replay records the same rows per replayed week (`data_flags` in its `run_meta.json`, keyed by the as-of
date; the FluSight replay and the own-data replay alike) and shows a "flagged weeks" count in its settings.

`data.partial_week` is not offered on a custom dataset: its floor (a prior week of 20 or more) assumes
hospital admission counts. The dataset panels hide it and a dataset run or replay refuses it
(`missing.HUB_ONLY_KEYS`); `data.trailing_zero` stays available everywhere.

## The Groundhog's zero-anchor rule

The Groundhog is anchor x donor ratio, so a newest week reading 0 gives it nothing to scale and it abstained.
In the 85 archived vintages of 2023-24 to 2025-26 that happened in 93 of 4,420 location-weeks; the runs of
trailing zeros were 1 week in 63 of them, 2 in 19, 3 in 4, 4 in 4, 6 in 2 and 7 in 1. Donor depth is not
the constraint. The particle filter is unaffected (a 0 is an observation).

Four rules were scored on those 93 location-weeks (172 cells with a FluSight-baseline; WIS ratio to the
baseline, 95% interval), `app/core/engines/analogue.py zero_anchor`:

| Rule (`groundhog.zero_anchor`) | What it forecasts from | Rule / baseline |
|---|---|---|
| `abstain` | nothing: no forecast (what every run did before) | not scored |
| `level` | the mean of the last 4 reported weeks, zeros included, at the 0 week; all 0: Poisson(clip(mean, 0.35, 5)) | 0.874 [0.72, 1.00] |
| `extend` | the last positive week at its own date, the ratio spanning the 1 or 2 zeros; longer runs: the same Poisson | 1.007 [0.73, 1.33]; wins season onsets (0.61), loses on true low counts (1.62) |
| `blend` | level and extend averaged level by level | 0.875 [0.72, 1.02] with a 3-week level arm (the shipped one uses 4); best at onsets (0.71) and in coverage |

A Poisson floor alone scored 1.124. Widening the donor window (-2..+3 weeks) did not help (1.018) and hurt
the low non-zero anchors (1.021 [1.010, 1.031]), so the window is unchanged. The rule has NO default: a
live run asks per state (below), a replay asks on its form, and a season replayed before the rule existed
is read as `abstain`. The choice is recorded with the run and never marks it modified: the model cards
state that it is the forecaster's.

## A target file that is not whole

On 2026-11-04 the hub's live target file repeated 724 rows of 17 locations and lacked 491 others for seven
minutes, until the hub replaced it. `app/core/target_file.py` reads the file before anything is judged on it.

- **Refused:** a repeated location and week, a date that is not a Saturday, a value that is neither a number
  nor blank, or a file that cannot be read. Update data, the Data tab and the Forecast tab say so, no run
  starts on it, and a run whose own copy has such a fault stops. None of the 111 archived and shipped files
  has one.
- **Confirmed first:** values the newest whole earlier archived file held and this one lacks. A run on the newest
  week needs Run anyway ticked on the Forecast tab, for that file and those values, and records it
  (`outcome["data_source"]["confirmed"]`, "data check" on the run page). No archived file has lost a value.
- **A check that fails** says "Could not check which states reported" and its reason, and asks for the same
  confirmation; it never refuses a run. So does a comparison with the earlier file that fails, and the states
  found are kept. A failure of this file check inside a run is recorded
  (`outcome["data_source"]["unchecked"]`) and the run goes on.

## What a run records of its data

A run copies the hub's target file and `auxiliary-data/locations.csv` into its folder (`observed/`) before it
reads either, and copies a file again if Update data rewrites it meanwhile (`app/core/data.py copy_whole`).
The filter, the Groundhog, the Oracle step and the reported counts all read those copies. The run's record
(`outcome["data_source"]`: `sha256`, `newest_week`, `git_blob`, `locations_sha256`) is taken from the copies;
`path` and `snapshot_commit` name the file they were made from. A real-time run stops when its copy ends at
another week than its as-of, or when Run anyway was ticked, or Data issues choices made, on an earlier file. It
also stops when a file that is there cannot be copied. State names on a run's pages still come from the hub's
own table, which feeds no forecast value.

A re-run reads the hub's file as it is now. When that differs from the file the first run read, it says how
many values changed, or, once the first run's copy is deleted, only that it is another file. On the newest
week it then does not start if the first run carried Data issues choices, or if Data issues now asks about one
of its states: choose on the Forecast tab.

## Per-state choices (the Data issues box)

The Data tab flags every newest week that reads 0 (of the hub's newest-week zeros since 2023, about three
quarters stayed 0 once settled and none rose above 5), every collapsed week (under a fifth of a week of 20
or more; 9 of the 17 in the archive were later revised to at least twice the reported value) and every
unreported one. Some collapses are partial reports (Alabama 8 after 194 on 2026-01-24, settled at 250) and
some are real drops (2026-03-28: Delaware 4 after 24, Hawaii 1 after 21, Maryland 9 after 52, Utah 8 after
49, all settled where they were), so no global rule fits: the forecaster decides per state, in the Data
issues box under the Forecast tab's anchor line, for the real-time week. Each state's select is preset to
a recommendation (`app/core/reported.py recommend`, below) and the forecaster can pick another.

| Newest week | Choices |
|---|---|
| reads 0 | `abstain`, `level`, `extend`, `blend` (the Groundhog's rule for this state; the Oracle SIHRS keeps the 0); `set_aside` (both models from the week before, the 0 counted as unreported; offered for 1 or 2 trailing zeros after a positive week); `omit` (the state is left out of both files) |
| collapsed | `keep` (as reported), `set_aside` (both models from the week before), `omit` |
| fell (under 0.8 of a week of 10 or more, not collapsed) | `keep` (as reported), `set_aside`, `omit`, as for a collapse |
| no row or blank | `carry` (the engines' own walk), `omit` |

The recommendation, in order (the first line that fits):

- reads 0, 1 or 2 trailing zeros after a positive week, and the largest of the 3 weeks before them is 10 or
  more: `set_aside`. A count that size does not fall to 0 in a week; a missed report is likely (every
  newest-week 0 in the hub followed a week of 7 or fewer, so this is rare).
- reads 0, 1 or 2 trailing zeros, those weeks all under 10: `level`. Level scored best on such weeks (the
  table above).
- reads 0 for 3 weeks or more: `level`, which falls back to its Poisson floor.
- collapsed, and the two weeks before already fell by more than half each: `keep`. The drop may be real
  (the 2026-03-28 cases above).
- collapsed otherwise: `set_aside`. A partial report is likely (9 of 17 were revised up).
- fell: `keep`, the default and not a recommendation: a fall and a partial report look the same before the
  run (below).
- no row or blank: `carry`.

### A newest week that fell

A partial report above the collapse line cannot be told from a real fall before the run, so the box only
lists such states, in a closed fold, the steepest fall first, kept unless one is changed. The line is a newest
week under 0.8 of the last reported week, that one 10 or more. In the hub's archive (102 snapshots, 2023-09-23
to 2026-12-19), each week as first reported against the 2026-12-19 file, for weeks at least 14 days older than
that file (a season starts on August 1; US is one of the locations; the states of one week are not
independent of each other):

| Season | Fell | Later revised up by over 25% | by over 50% | Did not fall (week before 10 or more) | Later revised up by over 25% |
|---|---|---|---|---|---|
| 2023-24 | 354 | 15 (4%) | 5 | 1,065 | 25 (2%) |
| 2024-25 | 629 | 176 (28%) | 98 | 689 | 89 (13%) |
| 2025-26 | 510 | 130 (25%) | 54 | 637 | 84 (13%) |
| 2026-27, to 12-05 | 52 | 24 (46%) | 16 | 416 | 42 (10%) |
| All | 1,545 | 345 (22%) | 173 | 2,807 | 240 (9%) |

The rate depends on the month and on the depth of the fall. A fall in November or December, when admissions
usually rise, was later revised up by over 25% more often than not:

| Newest weeks | Fell | Later revised up by over 25% | Did not fall | Later revised up by over 25% |
|---|---|---|---|---|
| November and December, 2023 | 26 | 5 (19%) | 361 | 15 (4%) |
| November and December, 2024 to 2026 | 54 | 33 (61%) | 593 | 77 (13%) |
| The other months, all seasons | 1,465 | 307 (21%) | 1,853 | 148 (8%) |

| Newest week over the one before | Weeks | Later revised up by over 25% |
|---|---|---|
| under 0.6 (a fall of over 40%) | 536 | 202 (38%) |
| 0.6 to 0.8 | 1,009 | 143 (14%) |

The 54 come from 12 weeks, so 61% is a rough rate.

The list is long after a peak: half the weeks list 12 states or fewer, the longest 46. A state kept here is
not in the run's record; one set aside or left out is, like any other choice.

After the fit, the run page, Output and the weekly report flag a state whose forecasting sample was moved to the
newest report by a factor outside 0.8 to 1.25 (`app/core/rescale.py`). That compares the report with the
filter's own median for the week, and changes no number.

The choices are recorded in the run's spec (`extra["data_choices"]`: the week, the data file's sha256 and
each listed state's issue, reported weeks, choice, the recommendation and whether it was followed;
`app/core/missing.py`), so a run whose week had no such state has an unchanged spec, and the run page says
"5 states, 4 recommended, 1 changed". A set-aside is matched by date and value against the data the run reads: when the data
changed since (Update data was pressed), nothing is trimmed and the run page says "not applied". A state
left out is listed on the Output page as requested and left out, with the reason. None of this marks a
run modified or changes its file names.

The box is judged with the form's own settings: weeks to drop and the same-day rule drop a state's newest
weeks first, so it is judged on the newest week the run uses, and a newest week is compared with the last
reported week before it, as the engines' "Collapsed newest week" setting compares them. The page posts the two
trims it was judged with: a run whose trims have changed since is refused once, with the box shown again for the
week it now uses, when a listed state's choice would rest on a week the page never showed. One case is not
listed: with a week dropped, a state that reported the newest week but not the one before it. Both models
forecast it from the week before that, and the run page says so.

## An unreported newest week (own data)

The hub never has one (the table above: no NA and no absent row at the newest week), but a user's dataset
can leave its newest week out. Both members then read the week like a dropped one, so every horizon still
counts from the as-of date: the Groundhog's anchor moves back (`app/core/engines/analogue.py`, `_walk`), and
the particle filter's fit origin moves back with its forecast extended by the same number of weeks
(`pf_forecast_intervals = 4 + lag`, and `collect()` shifts by `weeks_dropped = lag`). Beyond 2 such weeks
past the requested trims (`MAX_ANCHOR_LAG`) the location abstains with the reason recorded. Each location
whose anchor moved is noted in the run record (`analogue_anchor_notes`, `pf_anchor_notes`) and summed on the
run page in one "Unreported newest weeks" row.
