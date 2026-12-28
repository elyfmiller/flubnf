# Review of plan.md (Expected revisions) and spec.md sections 1, 2, 6

2026-12-27. Reviewer did not write the plan. Code read: devtree, main 05c239a. No suite and no fit was run.
Small checks run: A/estimator.py on the 12-19 archive, the ratchet's own counter, hub git log, F1/check_tests.py.
Paths are relative to devtree unless they start with A/, B/, C/ or F1/.

## What holds (checked in the code)

- Readers of the run's file through `spec_source`: exactly four calls. pipeline.py:669 (record and pin),
  engines/pf.py:999 (filter), pf.py:1102 (`anchor_asof`, research), engines/analogue.py:524 (Groundhog), plus
  retro.py:775 (replays). Command: `grep -rn "spec_source\|observed_source" app flubnf`. The plan changes 669 and 524
  to ask for the reported file, refuses `anchor_asof`, and keeps the setting out of replays. No fifth caller exists.
- Readers that do not go through `spec_source` and must stay reported do stay reported with no edit:
  `obs` and `hist_series` (pipeline.py:690-717, read from the pinned reported copy), floor (791), ceiling (956-959),
  tail cap (975), `_optional_rows` (934, `vintage=src_path`), results.json "observed" (1108), reported.py:408,
  routes/forecast.py:243, 403, 1044, 1445, routes/data.py:174, 520. Scoring and the site never read the pin.
- The plain attribute is sound. `RunSpec` is an ordinary dataclass, not frozen, no slots (runs.py:1143). POST /run
  builds one spec (routes/forecast.py:1612) and hands that same object to `_run_all` (1626). `pf_engine.prepare(spec, ...)`
  (pipeline.py:728) reads the file in this process; the worker processes started by `execute(workroot)` read the
  per-cell files prepare wrote, not the spec. There is no console resume (forecast.py:56: a re-run is a fresh run,
  rebuilt at 967). The ledger stores `asdict(spec)` (runs.py:791, 1088), so the attribute never reaches it.
  The only copy between pin and fit is the two-strain member (`_dc_replace`, pipeline.py:813), which the plan refuses.
- Task 1's constants match A/estimator.py line for line (4 weeks, 4 pairs, 3 minimum, 8 week window, 40 locations,
  500 admissions in the older release, 1.00 to 1.25, floor(x * f + 0.5), US left out of the links and raised on its
  own row). Ran `python A/estimator.py <archive> 2026-12-19`: factors 1.10984, 1.02352, 1.01121, 1.00301; US 24,541 /
  21,889 / 24,177 / 19,578. These equal Task 1 step 5 and the spec's worked example.
- On Wednesday 17:15 the estimator needs the live file as the as-of release and archive copies for the four weeks
  before it; those are in the clone by then (archive commits land Wednesdays about 21:34, hub log). Task 2's
  `releases()` takes the run's own file as the as-of release even after the archive catches up, so the copy is the
  same before and after 21:30 when the two files are equal (they are for 12-19: `cmp` says identical).
- Line references checked and right: data.py:291, analogue.py:524, oracle.py:263-270, pipeline.py:669-683, 768, 1108,
  1284, 186-240, 338-351, knobs.py 262 / 889 / 696 / 955, datasets_ui.py:836, 1126, 1645, routes/forecast.py:1387-1417
  and 1500, forecast_aids.py:26, forecast.html:137-140, home.py:90-125, site_build.py:489-526, report_v2.py:353-365,
  runs.py:108, test_methods_polish.py:368 (12 notes), test_knobs.py SOURCES (line 37, 86). The help text is 97
  characters (limit 100, test_knobs.py:130). The note passes the one-sentence, 45-word rule.

## Findings

### 1. The plan's own page text breaks the model-name ratchet, and the plan names only one of its two ceilings (must fix)

Evidence: the ratchet counts lines holding "Oracle SIHRS", "Groundhog", 'pf' or 'analogue' in .py, .html, .js, .css
under app/ and flubnf/ (app/tests/test_model_name_ratchet.py:39-41). Running its own `name_counts()` on main gives
**89 files and 840 lines; the ceilings are MAX_FILES = 89 and MAX_LINES = 840**. Both are full. The plan mentions only
the 840 lines.
- Task 5's exact note ends "... charts, scores and the Groundhog keep the reported counts." That is one new line in
  knobs.py: 841.
- Task 6's "?" text holds "Charts, scores and the Groundhog keep the reported counts." in forecast.html: 842.
- data.py and forecast_aids.py hold no model name today (count None). `app/core/revisions.py` is new. One comment or
  docstring that says "Groundhog" or "Oracle SIHRS" in any of the three makes 90 files.
An implementer who follows the text exactly fails a required check.

Smallest fix: reword both sentences without the name ("charts, scores and the other model keep the reported
counts"), and add to Global Constraints: "89 files is also the ceiling: revisions.py, data.py and forecast_aids.py
must not name either model, in code or comments." "the Oracle" alone is not counted and may stay.

### 2. Task 4 cannot pass before Task 5: a run carrying the key dies before the fit (must fix)

Evidence: `_run_all` calls `_knobs.modified(spec)` then `_knobs.write_record` and `_knobs.summary`
(pipeline.py:650-654). `summary` calls `from_record`, which raises `KnobError("unknown knob ...")` for any key not in
the registry (knobs.py:966-973). The registry entry is Task 5. Task 4's `run_on` fixture needs
`extra["knobs"]["data.expected_revision"] = "add"`, so every Task 4 test that uses it fails for the wrong reason, and
"Tasks 1 to 5 run in order ... run (pass), commit" cannot be followed.

Smallest fix: move the registry entry, its `SOURCES` line, the `CHOICE_WORDS` line, `NOT_IN_RETRO` and the 12-to-13
note count into Task 3 (or a new Task 3a before Task 4). Leave the refusals and the memory rule in Task 5.

### 3. The Oracle step's guard does not cover the one call the console makes (must fix)

Evidence: the plan's guard is "apply_week(extra asks, vintage=None): RevisionError". The console never passes None:
pipeline.py:766-768 passes `vintage=src_path`, and `src_path` is the pinned reported copy. So if the edit at 768 is
missed, mistyped or later reverted, the filter starts from the estimate (through `spec_source`) and the Oracle step
reads y_T and the stage target from the reported file. Nothing raises; `oracle.json` says kind "live". This is the
"filter reads one file, Oracle step another" path asked about. Only one Task 4 test stands in its way, and it is
written as a one-line comment.

Smallest fix: in `apply_week`, when `revisions.wanted(extra)`, raise `RevisionError` unless
`source_kind == "estimated"` (one condition beside the planned one at oracle.py:266-270). Add one test:
apply_week with the setting on and the reported path raises.

### 4. "Off is exact: no new key in any output" is false for the round's own runs (should fix)

Evidence: `knobs.write_record` writes `effective(spec)`, one row per registry entry (knobs.py:815-833, 1140-1150),
for every run that is already modified. The weekly runs are modified (weight 0.25, narrowing 0.7, stage 0.5, cap).
So with the setting off, their knobs.json gains a row with key `data.expected_revision`. B saw this (B/findings.md
section 7, "One unavoidable difference"). The plan's constraint and `test_off_writes_nothing` ("no expected_revision
key anywhere") contradict it; a test written on a modified run fails, one written on a shipped run hides it.

Smallest fix: state the one exception in Global Constraints and in Task 8 ("knobs.json's settings table gains one
row, value off"), and have the test use a modified run and allow exactly that row.

### 5. Two Task 1 tests do not test what their names say (should fix)

Evidence, F1/check_tests.py on A/estimator.py with ten synthetic releases:
- `test_a_missing_release_uses_an_older_pair` ("drop 2026-11-07: on, 4 pairs at lag 0"). At as-of 12-19 the newest
  four pairs are 12-12, 12-05, 11-28, 11-21 with or without 11-07 (output: same pairs, `True`). The test passes
  without the bridging code. Fix: drop 2026-12-05, or use as-of 2026-11-28.
- `test_factors_stay_in_range` ("a week restated to a tenth: factor 1.0; a week tripled: 1.25"). One restated week
  touches one ratio of four; the median does not move (output: links 1.08, 1.02, 1.01, 1.005 unchanged, factors
  1.118, 1.035, 1.015, 1.005). The test as described cannot pass. Fix: restate in three of the four pairs, or test
  the limit on a fixture whose every release gains 40%.
- Also: the test uses `keep={("2026-12-19", "17")}` (week, fips); `estimator.correct` tests `(location, week)`
  (A/estimator.py:77). Say in step 3 that the order is swapped on purpose.

### 6. Several "failing tests" pass before the code exists; they are guards, not red tests (should fix)

Evidence: before Task 3, `analogue._source(spec)` already returns the reported file (analogue.py:524 through
observed_source), and reported.py's walk uses a bare spec with no setting (reported.py:346-350), so
`test_the_groundhog_reads_the_reported_file` and `test_the_forecast_tab_is_not_affected_by_a_live_run` pass or fail
only on a missing import. In Task 4, `test_off_writes_nothing`, `test_limits_stay_on_reported_counts` and
`test_the_groundhogs_file_is_identical` are the same kind.

Smallest fix: mark them "guard: passes before and after" so nobody spends time making them red, and make the
Groundhog test bite by first calling `use_estimated` and setting the pin, then asserting the reported path.

### 7. Tasks 4 to 7 cannot be done from the text alone (should fix)

Evidence: Tasks 1 to 3 give interfaces. Tasks 4 to 7 give a list of line numbers, tests whose bodies are "...", and
"Steps 2 to 4: run (fail), implement, run (pass)". Fixtures `run_on`, `run_off`, `opened`, `hub`, `hub_two_pairs`
are named and never defined; "the suite's stand-in fits" is not located (eleven test files call `_run_all`, none is
named). Task 7 lists seven files and fourteen line ranges with one sentence of behaviour each.

Smallest fix: per task, one line each for (a) which existing test file to copy the stand-in run from
(for example test_data_source.py or test_knobs_wiring.py), (b) where the file-open log comes from (B/harness.py and
B/trace.py already do it), (c) which hunks of B/prototype.diff and C/trial.patch are the starting point. For Task 5
say how "its own week only" is stored: the value lives inside `_last_form["knobs"]` (routes/forecast.py:1395), not
at the top level that `_NOT_KEPT` filters (forecast_aids.py:26), and the in-memory form of a console left open for a
week keeps it too.

### 8. The "refreshed week" refusal: the reason given is overstated, the test is under-defined, the advice is wrong (should fix)

Evidence, hub clone git log of target-data/target-hospital-admissions.csv: 115 weeks; 98 have one commit, 14 two,
3 three; 116 commits on a Wednesday, 8 Thursday, 7 Friday, 3 Tuesday, 1 Monday. So the hub does not refresh
mid-week as a habit; it happens in a few weeks a season (for example 2025-11-14 Fri, 2024-11-21 Thu). The "Friday
counts" in the panel notes are CDC's own file, not the hub's (delphi/r1_p4.md:13). The refusal is still worth
keeping, but:
- Can it fire wrongly on a normal Wednesday or Thursday? Not on Wednesday before about 21:34 UTC (no archive copy
  of the as-of week exists). After that it fires only when the clone's live file and the clone's archive copy of
  the same week differ, which a single pull makes true only if the hub changed the live file after archiving. That
  is the intended case. I found no normal-day path to a wrong refusal.
- It cannot see a refresh when the archive has no copy of the week (the hub skipped 2026-11-07 entirely, and any
  run before Update data). Say so in the spec's risk row; it reads as complete today.
- "a different newest-week total" is not defined: US row, sum of states, or all rows. Define it (sum over
  non-US rows of the as-of week), or simply compare the two files' as-of-week rows.
- Task 5 appends "Update data on the Data tab, or set Expected revisions to not used" to every refusal. For this
  one Update data cannot help. Give this refusal its own ending.
- Global Constraints say no release dated on or after the as-of week is opened; this check opens the archive's
  as-of file. Add it to the stated exception.

### 9. Task 8 and the schedule do not fit the time (should fix)

Evidence: today is Sunday evening. Monday holds Ely's go plus Tasks 1 to 5 (each needs the 12 minute app suite at
least once; C/findings.md section 3). Tuesday by 18:00 UTC holds Tasks 6 to 9, where Task 8 alone asks for three
full 53-location console fits with the round's settings (branch off, main, branch on), a replay "row for row"
against a back-test that used 24 states, 2,500 particles and three raised weeks (spec section 3, Limits), both
suites, and a review "until it returns no finding" (no stop rule). Then two CI passes of six checks at 15 to 25
minutes each, one of which failed and was repeated last time (C/findings.md section 5), and a merge only Ely makes.
Also unstated: the "on" proof and the rehearsal on 12-19 only work while the live file's newest week is 12-19.
After Wednesday 17:15 UTC that run is backdated, which Task 5 refuses.

Smallest fix: in Task 8 keep "off is main" (CSV bytes) and "on, a real fit" on 6 locations (5 states and the US, as
C proposed), drop the replay match, set the review's stop rule to "no must-fix finding", and write the realtime
condition beside the proof and the rehearsal. The 03:00 cut-off already fails safe; keep it.

### 10. A mislabelled or short release refuses the whole run for up to eight weeks (should fix)

Evidence: Task 2 `test_a_mislabelled_release_is_refused`. One bad archive file inside the window then blocks the
setting until it ages out, and nothing the forecaster can do clears it. The estimator already skips a missing
release and still needs three pairs (A/estimator.py:44-46, 55).

Smallest fix: treat a release whose newest week is not its date as missing, name it in the record, and let the
three-pair rule decide. Keep the refusal only for the run's own as-of file.

### 11. `spec_source` with another as-of must not return the copy (should fix)

Evidence: pf.py:1102 calls `spec_source(spec, anchor, ...)` with a different week. The plan's guard text is "with
reported=False and wanted: the estimated copy or RevisionError", with no word on `asof`. Returning the as-of
week's copy for another week would be a silent wrong file. `anchor_asof` is refused on the form, but the guard is
the last line of defence for CLI and research specs.

Smallest fix: one sentence in Task 3: "when `asof` is given and is not the forecast date, a run that asks gets
RevisionError." One test line.

### 12. `data.py` and `revisions.py` import each other (should fix)

Evidence: `revisions.py` uses `data.vintages()` and `data.use_estimated`; `data.spec_source` calls
`revisions.wanted`. data.py is imported by nearly everything at start.

Smallest fix: say it in Task 3: the guard reads the two constants itself or imports `revisions` inside the
function.

### 13. Two fallbacks can still show an estimate as "latest" or an Oracle outlook from such a run (should fix)

Evidence: (a) `_last_obs` falls back to cells.json `last_observed` when `obs` is empty (pipeline.py:186-193); on
such a run that number is the estimate, printed as "latest" on the Groundhog's cards too. (b) Home builds cards
from results.json for every model when the bundle has none (home.py:96-118), so removing the Oracle's cards from
the bundle in Task 4 is not enough for "no Oracle outlook".

Smallest fix: in Task 4, skip the cells.json fallback when the run has an `expected_revision` record; in Task 7,
make the Home rule act on the results record, not on the bundle, and test the no-bundle path.

### 14. The form line's cache key is too narrow (optional)

Evidence: Task 6 caches "on the file as `reported._check_cached` does" (path, mtime, size of the reported file,
300 s; reported.py:376-378). The line also depends on the archive files and on the Data issues choices.
Fix: add `tuple(data.vintages()[-9:])` and the kept weeks to the key, or do not cache (C measured 0.1 s).

### 15. Small text points (optional)

- The exact entry in Task 5 has no `kind` ("choice") and no `source` string; `test_knobs.py:86-91` needs a constant
  to point at (`app.core.revisions:OFF`).
- The refusal sentence "... 2 were found" does not say which age's count is shown when ages differ. Use the smallest.
- Task 2 writes the copy and the record but does not say into which folder; the reported copy is
  `workroot/observed/<hub file name>` (pipeline.py:676). Say `workroot/observed/estimated_<asof>.csv` so the two can
  never share a path, and so the Data tab's path-keyed cache stays safe.
- Spec section 2 says the Data issues box reads the reported file; true today with no edit (reported.py:408). Good.

## What can be dropped without losing safety (cut in this order)

1. **Task 7's diamonds and fan joins** in forecast.html, model.html, report_v2.py, report_grid.py. With no chart
   edit the observed line and the "latest" point are still the reported counts (report_v2.py:352-365), so nothing
   false is shown; the Oracle's fan simply starts higher. Keep from Task 7 only: the run page row, the
   `_newest_run_source` skip, the Home rule and the wording test. The plan's own fallback (no join) still edits
   four renderers; it is not needed for safety either.
2. **Task 8's replay match** and the full 53-location fits (finding 9).
3. **Task 6 as a whole, with `preview`'s display half and the per-week memory.** Simpler and safer: never remember
   the setting (drop the key from `_last_form["knobs"]` after every post), so it is off whenever the form opens.
   The refusal before the run can stay as a plain call; the run-time refusal is already tested in Task 4.
   If Task 6 stays, drop its "Low reports the estimate does not repair" line: the Data issues box already lists
   collapsed weeks.
4. **`weekly_rate` on changed rows** (Task 2): no model reads that column (A/findings.md section 5). Leave it as
   reported and say so in the record.
5. **Most of Task 9 before the round**: keep the MISSING-DATA section, the two docstrings and the README row;
   ORACLE-SIHRS, FLUSIGHT and completeness.py can follow after the files are in.
Do not drop: the two files, the guard in `spec_source` and in the Oracle step, the record with both digests, the
set-aside rule, the refusals, no trend cards and no Home or site outlook for the Oracle from such a run.

## Verdict

Not ready to build as written: the design and the single door are sound and every reader is covered, but three points must be fixed first (ratchet text and file ceiling, Task 4 before the registry entry, an Oracle-step guard that covers the real call), and the Tuesday schedule only holds if Task 7's charts and Task 8's replay match are cut.
