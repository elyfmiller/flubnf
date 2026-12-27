# C. The console, records, tests and release

Line numbers are main 05c239a (`$S/devtree`). "Trial" is a throwaway version I built in my own copy to see what breaks
(`C/proto/tree`, patch `C/trial.patch` plus the new file `C/proto/tree/app/core/revisions.py`, test
`C/proto/tree/app/tests/test_trial_revisions.py`). It uses a toy factor and is evidence, not code to merge.

## Decisions

1. **One Model settings entry, `data.expected_revision`, off by default**, in the Fit window group beside "Newest weeks reading 0" and
   "Collapsed newest week". Class `method`, both members. It marks the run modified under the existing rule. No new naming rule.
2. **Two files per run.** The reported file stays the run's data (`observed/`, `data_source`, `results.json` "observed", charts, scores).
   The models read a second, marked copy (`estimated/`). Estimates are stored and drawn apart. This is the one design choice that keeps the rule
   "no estimate shown as reported"; correcting the pinned file in place would break it on every screen.
3. **Three traps that a quick version would fall into**, each checked here:
   - The outlook map compares the forecast with the newest reported count. If only the forecast moves, the map changes: at a flat 10%,
     **31 of 51 locations change their most likely category at h0 (Oracle), and the US goes from "decrease" to "increase"** (table below).
   - A state set aside in Data issues is matched by value; on the estimated copy it silently stops applying
     (`set-aside not applied: 2026-12-19 now reads 33`).
   - `oracle.json` would record the estimated copy as kind "live", with the estimate as `y_T`: an estimate recorded as reported data.
4. **First version: console runs only.** Not for replays, `flubnf retro`, own data. Those can wait.
5. **Latest point for this round: merged to main by Wednesday 2026-12-30 03:00 UTC** (Tuesday 8 PM Arizona) with a rehearsal done. Later than that,
   the switch stays off for the round. Files are due Monday 2027-01-04 (hub `tasks.json`: end +2 days), but main should not move during a round.

## 1. The switch

**Entry** (goes after `app/core/knobs.py:259-262`; copy the shape of `data.trailing_zero`, 255-258):

| Field | Value |
|---|---|
| key | `data.expected_revision` |
| label | Expected revisions |
| choices (stored) | `off`, `add` |
| choices (shown, `CHOICE_WORDS` knobs.py:696) | "not used" (default), "added to the newest weeks" |
| class, stage, members | `method`, `fit`, both |
| help (92 characters, limit 100, `test_knobs.py:130`) | "The newest weeks are first reported low; this raises them by what recent weeks gained later." |
| note (Methods only; one sentence, at most 45 words, `test_methods_polish.py:368`) | "The models read a marked copy whose newest weeks are raised by the usual later gain; the reported counts stay in the charts, the report and the run's record, and the estimates are marked apart." |

- It reads well in the run's settings (tried): "Expected revisions added to the newest weeks, Oracle blend weight 0.25 (default 0.5)".
- `run` or `decision` class would be wrong: `decision` never marks a run modified (knobs.py:459, 1043-1068) and is for per-state choices the cards describe;
  this moves every state.
- `NOT_IN_RETRO` (knobs.py:889): the row is then absent from the Retrospective tab, and `flubnf retro --knob data.expected_revision=add` answers
  "data.expected_revision cannot be set for a retrospective" (knobs.py:955, checked). `flubnf knobs` lists it with no work.
- Own data: hide and refuse it. `missing.HUB_ONLY_KEYS` (missing.py:65) hides a row (datasets_ui.py:836), but the refusal (missing.py:119-127) only reads
  keys in `missing.KEYS`, so it needs its own check. In the trial, without this, the own-data form did offer it.
- Refuse together with "Collapsed newest week: counted as unreported" (the rule compares two weeks that the copy scales differently: a week of 38 after 200 is
  flagged as reported, not on the copy), and with the research keys `reporting` and `analogue_completeness`.
- **Kept for the same data week only.** The form keeps settings across restarts (forecast_aids.py:53-110), so the switch would stay on next week unseen in a closed fold.
  Store it with its week, as the Data issues choices are (routes/forecast.py:1413-1417).

**Before the run**, one line under "All 53 reported" (template spot: forecast.html:137-140), hidden while the setting is off and off the newest week:

> Models will read estimates for 2 weeks. US week ending Dec 19: 22,112 reported, 24,220 estimated (+10%). Dec 12: 21,386 reported, 21,812 estimated (+2%).

"?" beside it:

> The gain is the middle one of what the last 4 weeks gained after their first report (US: +8%, +10%, +9%, +12%). Every location takes the same percentage, except one with a choice in
> Data issues, which stays as reported. Charts, the report and scores keep the reported counts.

(Numbers are the trial's toy factor on the 12-19 data. If A chooses a by-state form, the second sentence changes.) Cost: 0.1 s for all releases, so it can be worked out as the page loads,
cached on the file like `reported._check_cached` (reported.py:377). That avoids a new route, which `golden/ui_routes.json` pins.

**Refusal** (before the engine is claimed, as other settings are, routes/forecast.py:1494-1509):
"Not run: Expected revisions needs the first reports of at least 3 earlier weeks this season; 2 were found. Update data on the Data tab, or set it to not used." Never run uncorrected in silence.

**Patterns to copy**
1. Entry and constants: `data.trailing_zero` / `data.partial_week`, knobs.py:255-262 with missing.py:43-46.
2. The line that follows a setting: `_newest.html` `check` (forecast.html:137) and `follow()` in `_data_issues.html:84-132`, which listens to `knob.data.*` and to Reset.
3. Run record, results and report carrying a setting's effect: `output.tail_cap`, pipeline.py:967-990 (record), 438-440 (report bundle).
   For marks on a chart: the "set aside" crosses, forecast.html:1411-1418, model.html:332-336.

## 2. What a person sees afterwards

| Where | Today | Change |
|---|---|---|
| Data read by the run | pipeline.py:669-679 records, copies and pins one file | keep `src_path` for the reported file; write the copy; pin the copy; record `outcome["expected_revision"]` = factors with the weeks behind them, `rows` {location: [week, reported, estimate]}, locations left as reported, sha256 of the copy |
| Readers of the pin | Liu-West filter pf.py:999, Groundhog analogue.py:524 | none |
| Oracle step | gets `vintage=src_path` directly, pipeline.py:768 | pass the copy, with kind "estimated" and the reported file's sha256 (oracle.py:435); `y_T` (334, 366) is then an estimate and the record says so |
| Rate-change rows (off) | pipeline.py:934, optional_outputs.py:49 `reported_counts` | pass the copy; same reason as the map |
| Floor, tail cap, 30x gate | reported counts: pipeline.py:791, 959, 975; scripts/sense_check.py:48 | **none on purpose**: limits stay on reported counts, so the cap and the gate are slightly stricter, never looser |
| `results.json` | "observed" pipeline.py:1108 | unchanged; add "expected_revision" beside it. It is copied to the archive (1284), so the archive holds the record too |
| Map cards, category bars | baseline is the newest reported count: pipeline.py:186-193, 204-215, 232-240, 338; Home's fallback home.py:109-116 | baseline becomes the estimate; hover says "latest: 22,112 reported, 24,220 estimated". Line 190-192's fallback reads cells.json `last_observed` (pf.py:1439), which would be an estimate: say so |
| Forecast tab fan | observed trace forecast.html:1371; fan starts at the last reported point 1354-1385, hover "observed N" | observed trace unchanged; hollow diamonds "estimated (read by the models)"; the fan starts at the estimate and its hover says "estimated" |
| Model pages fan | model.html:309-336 | the same |
| Weekly report, state page | report_v2.py:353 (fan start), 365 (observed) | the same, from a new `estimated` field in the bundle (no version bump: `tail_cap` was added that way). Drawn in the trial: `C/shot/fan.png` (test numbers) |
| Weekly report, All locations | report_grid.py: panel 227, flag "below the latest count" 268, fan start in the SVG and at 1180-1205 | the same; the flag compares with the estimate |
| Run page and report settings | runs.py:183 gives "model settings" already | add a row "newest weeks": "read as estimates: US Dec 19 24,220 (22,112 reported), Dec 12 21,812 (21,386)" (spec_settings runs.py:108, so page, card and report agree) |
| Run page results table | runs.py:871-951 | add a row "Expected revisions": "2 weeks, 52 locations; 1 as reported (Massachusetts)" |
| Output, data fact | output.py:611, 898: "live target-data through 2026-12-19" | still true; add "; newest 2 weeks estimated for the models" |
| Run label | "Data through Dec 19", run_label.py:166 | none; still true |
| Modified badge, `-modified` names | runs.py:325, knobs.py:1065-1096, pipeline.py:919 | none: works in the trial |
| Hub names with a reason | forecast.py:1250-1254, 1631 | none. The weekly runs already use it (weight 0.25, narrowing 0.7, stage 0.5, cap 10x are all off their defaults), so the cost is one clause in the reason |
| Archive | pipeline.py:1236, archive_record.py:216-257 | none. A `-modified` run never replaces a week's hub-named files, so a test run is safe |
| Re-run | forecast.py:920-1052 re-posts the recorded settings | setting carries over by itself; factors are worked out again. Show both if they differ; do not promise the same file if the archive gained a week since |
| Storage list | shared.py:421-428 "modified settings" | none |

- **The CSV cannot say it.** The hub format has no comment field. Under the hub names the only marks are the run page, the report, `knobs.json` and the pull request text, so the submission's
  text must say "the newest 2 weeks were raised by expected revisions before the fit".
- Suggested reason: "Round settings (weight 0.25, narrowing 0.7, stage 0.5, cap 10x), newest 2 weeks raised by expected revisions."
- Data issues: any location with a recorded choice stays as reported in the copy (missing.py:214-242 matches by value).
- `corrected_console.py` (cloud branch) is not a fallback for a submission: its run records and charts show the raised counts as "live target-data" and "observed". It also only accepts the 12-23 file.

**Map check** (submitted 12-26 files times one flat factor, category against the reported count or the equally raised one; a stand-in, one week):

| File, horizon | n | x1.05: most likely category differs | x1.10 | Extra P(increase or more) at x1.10 | US at x1.10 |
|---|---|---|---|---|---|
| Oracle h0 | 51 | 15 | **31** | +0.12 | increase 0.58, should read decrease (0.41) |
| Oracle h1 | 50 | 9 | 14 | +0.08 | increase, should read decrease |
| Groundhog h0 | 51 | 2 | 6 | +0.09 | large increase either way |
| Groundhog h1 | 51 | 7 | 13 | +0.06 | large increase, should read decrease |

Script: `C/category_shift.py`.

## 3. Tests

**Baseline**, my copy, `FLUBNF_HUB=/nonexistent`, Python 3.11, two processes on this shared 4-core box:

| Suite | Result | Time |
|---|---|---|
| `tests/` | 1,142 passed, 145 skipped | 92 s |
| `app/tests/` | 5,294 passed, 87 skipped | 12 min |

Skips are Windows-only, no hub clone, no engine. Nothing failed.

**Which break on purpose** (full suites on the trial: `tests/` 1,142 passed, none failed; `app/tests/` 5,295 passed, exactly the first two below failed):

| Test | Why | Fix |
|---|---|---|
| `app/tests/test_knobs.py:85` `test_every_knob_has_a_source_test` | every entry needs its constant listed | one line in `SOURCES` |
| `app/tests/test_methods_polish.py:368` | counts 12 notes | 13 |
| `test_knobs.py:134-138` | only if the class were `run` | none with `method` |

**Guards that must stay untouched** (all pass on the trial): prepared cells `test_prepare_golden.py` (off path byte for byte); setting digests `test_knobs.py:300-306`;
`test_knobs_wiring.py:96, 121` (an untouched form gives the same spec and files); route list `test_ui_layout.py:307` (no new route);
model-name count `test_model_name_ratchet.py` (**already at its ceiling, 840 lines**: new code may not write 'pf', 'analogue', "Oracle SIHRS" or "Groundhog"; use `knobs.BOTH`);
panel tests `test_knobs_panel.py:106, 310`; Methods list `test_fewer_marks.py:447`; one-home rule for patched names `test_ui_layout.py:618`.

**New tests**

| File | Name | Asserts |
|---|---|---|
| `app/tests/test_revisions.py` (new) | `test_factors_read_only_earlier_releases` | changing any release dated on or after the as-of changes nothing |
| | `test_a_week_the_archive_skipped_is_left_out` | 2026-11-07 is missing this season; no guess, no shift of lags |
| | `test_too_few_releases_is_refused` | the exact refusal; nothing starts |
| | `test_only_the_newest_weeks_of_the_copy_change` | every other row equal; whole numbers; 0 stays 0; never below the report; `weekly_rate` blank on changed rows |
| | `test_the_reported_file_is_never_written` | sha256 of hub file and `observed/` copy unchanged |
| `app/tests/test_revisions_run.py` (new) | `test_off_writes_nothing` | no key, no folder, same results.json keys and report |
| | `test_every_model_step_reads_the_copy` | filter, Groundhog, Oracle step and rate-change rows all get the copy |
| | `test_the_record_keeps_both` | `data_source` sha = reported; `observed` = reported; rows hold both; oracle.json kind "estimated" |
| | `test_categories_are_read_from_the_estimate` | card probabilities equal the function of the estimate |
| | `test_names_and_archive` | `-modified` without a reason; hub names with one; never replaces the week's hub-named files |
| | `test_a_rerun_carries_it` | the re-posted spec has the setting, not the override |
| `app/tests/test_data_issues.py` | `test_a_set_aside_still_applies_with_estimates` | the location is as reported in the copy and its week is trimmed |
| `app/tests/test_partial_week_datasets.py` | extend | hidden on own-data forms, refused if posted |
| `app/tests/test_remembered_form.py` | `test_expected_revisions_do_not_carry_to_a_new_week` | kept for the same week, gone when the newest week moves |
| `app/tests/test_revisions_form.py` (new) | line hidden when off, right words when on, hidden off the newest week | page and script (node), as `test_forecast_runrow.py` does |
| `app/tests/test_fan_estimated_weeks.py` (new) | both chart pages | observed trace equals the reported file; diamonds equal the estimates; the fan starts at the estimate; hover says "estimated" (node, as `test_fan_zero_anchor_start.py`) |
| `app/tests/test_report_weekly.py`, `test_report_grid.py` | extend | diamonds present; "observed" unchanged; an older bundle renders the same |
| `app/tests/test_revisions_words.py` (new) | wording | no page or doc says "corrected data" or "adjusted reported" for this; every label for the estimates contains "estimate" |

## 4. Documents

| File | Change |
|---|---|
| docs/MISSING-DATA.md | line 12 states the policy "dropped, never imputed"; "What ships" (68) says two settings. Add a section "Expected revisions": what it does, that missing weeks are still never filled, the evidence by season with n, why it is off |
| app/core/missing.py:9, 29; app/core/data.py:10-15 (rule 9), 348 | same policy in the code: name the one exception (a marked copy the models read) |
| docs/FLUSIGHT-2026-27.md | step 3-4 of the weekly routine (when to look at the line; run without first), pitfall "Missing data is dropped, never imputed" (296), "Revisions" pitfall |
| docs/ORACLE-SIHRS.md section 3 | what kind "estimated" and `y_T` mean in oracle.json; a short 6d like 6c |
| app/ui/templates/methods.html | settings table fills itself; add one sentence to "A newest week that reads 0..." (689) and one Glossary line "Expected revisions" (needs a key in app/core/glossary.py:28) |
| app/core/README.md | a row for `revisions.py` |
| docs/README.md | the MISSING-DATA row's wording |
| model-metadata, both cards, `methods_long` | one sentence: "From the 2027-01-02 round the newest reported weeks may first be raised by the later revision estimated from the hub's earlier releases; each run records whether they were." Only if the round uses it. `methods` is at 194 and 196 of its 200 characters: leave it. The hub's copy is Ely's decision and need not block the round |
| docs/team/model.md, app.md, submission.md | each lane its own file only |

Wording: "estimated" or "expected revisions" for the raised counts; "reported" or "observed" only for the hub's; "Liu-West filter", "forecasting sample"; no dashes in page text
(`test_forecast_runrow.py:842`); facts as labels and values, a mark only where the reader must look (docs/UI-KIT.md:3).

## 5. Road to Wednesday

**Facts**: today is Sunday 12-27, 21:40 UTC. The hub archives the first release the same day (12-23 at 21:33 UTC), so on 12-30 a clone holds first releases from 10-17 to 12-19 except 11-07.
dev differs from main in notes only. Six checks are required on main (Python 3.11 and 3.12 on Ubuntu and Windows, `windows-own-perl`, `windows-setup-script`); a full run took 15 to 25 minutes on 12-11 and 12-12, and one
of that day's pull request runs failed and had to be repeated. Only Ely merges, and pull requests are opened when Ely asks (TEAM.md). Precedent: `output.tail_level` was coded 11-11 05:39 UTC and on main 20:18 the same day (7 files, +192 lines);
the trial here is 216 lines in 10 files before its tests and documents.

**Order of work** (agent sessions; the trial's 140 changed lines plus the new file took minutes to write, so a session is mostly test runs, review and CI: count about an hour each)

| # | Session | Needs | Done when |
|---|---|---|---|
| 0 | Choose the estimator, which weeks and which model(s), and write down the rule for using it in the round (from A, B, D) | A, B, D | one page, reviewed; by Mon 12-28 18:00 UTC |
| 1 | Core: `revisions.py`, entry, the copy, records, refusals, map baseline, tests `test_revisions*.py` | 0; the record's shape above is fixed first | both suites green |
| 2 | Screens: form line, settings and results rows, four charts, tests. Can run beside 1 against the fixed record | record shape | page tests green |
| 3 | Documents and lane notes | 1, 2 | links and wording tests green |
| 4 | Independent review with the three traps as its checklist, plus: off path identical to main on a real past week (compare every CSV byte) | 1-3 | no open finding; repeat as needed |
| 5 | Branch `data/expected-revisions` from origin/dev, merge to dev, CI; pull request dev to main when Ely asks; Ely merges | 4 | main green; aim Tue 12-29 18:00 UTC |
| 6 | Laptop: quit and reopen FluBNF (it fast-forwards main), check the build in the footer. **Rehearsal on the 12-19 data, without the hub-names box**: Groundhog on all 53, on and off; Oracle on 5 states and the US, on and off | 5 | off run equals the earlier files; line, run page and report read right |
| 7 | Wednesday: Update data; run **off** first with the hub names, as every week; then **on** without the box (its files are `-modified` and cannot replace the first) ; compare; use the rule from session 0. If "on" is chosen, run it again with the box and the reason: seeds depend only on location, date and replicate (runs.py:1121), so it repeats the same numbers and the off and on runs differ by the data alone | data | files checked as usual |

Rehearsal note: Home and Output show the newest real-time run, so the rehearsal is what they show until Wednesday's run; the 12-19 archive is not touched.

**Leave the switch off for the round when any of these holds**
- not on main with six green checks by Wed 12-30 03:00 UTC, or no rehearsal;
- the off run differs from main's in any file;
- fewer than 3 usable earlier releases, or the newest week's gain is outside what this season has shown (US 1.04 to 1.10 one week on, 1.07 to 1.13 settled, n = 9 to 11 weeks, deep/A);
- the console's US estimate and the Submission lane's own revision figure differ by more than 3 points;
- the rule from session 0 is not met. Known so far (not mine): scaling hurt at and before a state's peak (1.18, 1.22) and helped after it (0.90 to 0.96), two seasons; this season's h1-h3 1.07 worse. A console switch does not change that evidence.

**Smallest honest first version**: sessions 1 to 4 as listed, national factor, newest two weeks, console runs only. If time runs short, drop in this order: Glossary line, results-table row, Output's added words, hover text on the map.
**Never drop**: the two files, the record, the refusal, the map baseline, the Data issues rule, estimates marked on the two chart pages and in the report. If the charts are not ready, start the fans at the first horizon with no join (as the zero-anchor rules do, forecast.html:1343-1366), not from the reported point.

**Can wait**: replays (needs the copy per week in `retro.run_week`, retro.py:818, and `vintage=` passed at 886: without it the Oracle step reads the dated file itself, oracle.py:270, and ignores the pin); own data; a per-state choice; the public site; the hub's cards; both versions in one run.

## Not checked
- No real fit was run: the trial's filter and Groundhog are the test suite's stand-ins. Whether the filter behaves on raised counts is B's question.
- Windows and Python 3.12: CI only. The laptop's own state was not seen.
- `scripts/validate_submission.R` on a file from the switch (the format is unchanged, so no change is expected).
