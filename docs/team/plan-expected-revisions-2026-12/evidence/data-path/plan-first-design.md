> The first design (a corrected data copy). Not chosen: see ../../spec.md, section 4. Kept for a later correction by state.

# Expected Revisions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An optional setting, off by default, that lets the Oracle SIHRS read an estimate of what the newest four weeks of admissions will be once revised, worked out from earlier hub releases.

**Architecture:** A new pure module works out one national factor per week from releases dated before the as-of week. A run that asks for it writes a marked second copy of its data file; only the Liu-West filter and the Oracle step read that copy, through one guarded function that answers with the copy or an error. The reported file stays the run's data for the Groundhog, limits, charts, scores and records.

**Tech Stack:** Python 3.11 and 3.12, pandas, the settings registry (`app/core/knobs.py`), Jinja templates, pytest. No new dependency.

**Spec:** [spec.md](spec.md) (method, evidence, decisions, rule for use). Reference code: `estimator.py` beside it. Trial code to start from: `evidence/data-path/prototype.diff`.

## Global Constraints

- Base: `origin/dev` (3656ee7; same code as `main` 05c239a). Branch `data/expected-revisions`. Never push to `main`; only Ely merges.
- Commits and pull requests: author Ely F. Miller <efm46@nau.edu>, no co-author, attribution or session lines; say what changed, why and how it was checked.
- Off is exact: with the setting off, no new file and no changed byte in any output, run times apart. One exception: `knobs.json`, written only for a run with modified settings, lists every setting and so gains one row, value `off`.
- An estimate is never called reported or observed, on any screen, file or record. Words: "estimated", "expected revisions". Say "Liu-West filter" and "forecasting sample".
- No release dated after the as-of week is opened. The as-of week's own archive file is opened only to check that the run's file was not refreshed (Task 3).
- Constants, exactly: 4 weeks changed; the newest 4 release pairs; at least 3 pairs; window 8 weeks; a pair counts with 40 or more locations and 500 or more admissions; factor limited to 1.00 to 1.25; `floor(value * factor + 0.5)`.
- `test_model_name_ratchet.py` is full on both counts: 89 files and 840 lines. `revisions.py`, `data.py` and `forecast_aids.py` must not hold "Oracle SIHRS", "Groundhog", `'pf'` or `'analogue'`, comments included; no other file may gain a line that does. "The Oracle" alone is not counted. Use `knobs.PF_ONLY` and `submit.MODEL_ABBR`.
- No new route (`golden/ui_routes.json`). No dashes in page text. ASCII in documents.
- Tests marked (guard) pass before and after the change. They protect today's behavior; do not try to make them fail first.

## Review Focus

1. **The archive is one release behind on the day** (Wednesday 17:15 UTC; the dated copy lands about 21:30): the run works from the live file plus the older releases, and gives the same copy when repeated after 21:30.
2. **The hub changes the newest week again after archiving it** (about 1 week in 7 since 2024): correcting a refreshed file counts part of the revision twice. Refuse when the two files differ on that week. With no archive copy the refresh cannot be seen; the record says "not checked".
3. **A state set aside in Data issues:** its weeks are matched by exact value (`missing.set_aside_flags`), so a raised value would silently cancel the choice. Those weeks are copied as reported.
4. **The setting left on from last week,** unseen in a closed panel: it is never remembered.
5. **A test run becoming the newest run:** Home and the public site show the newest run. A run with estimates must not replace the week's submitted run there.

## Files

| File | Responsibility |
|---|---|
| `app/core/revisions.py` (new, about 200 lines) | the factors, the copy, the record, the refusals. No engine imports |
| `app/core/data.py` | `use_estimated`, and the guard in `spec_source` |
| `app/core/engines/analogue.py`, `app/core/oracle.py` | one asks for the reported file by name; the other refuses any file but the estimate when the setting is on |
| `app/ui/pipeline.py` | makes the copy, passes it to the Oracle step, records it, leaves out that model's trend cards |
| `app/core/knobs.py`, `app/ui/datasets_ui.py`, `app/ui/routes/forecast.py`, `app/ui/forecast_aids.py` | the setting, where it is refused, never remembered |
| `app/core/runs.py`, `app/ui/routes/home.py`, `app/core/site_build.py` | the run page's row; no outlook from such a run |

Tasks 1 to 5 run in order. Tasks 6 and 7 can run side by side after Task 5. Task 8 needs all of them.

---

### Task 1: The estimator

**Files:** Create `app/core/revisions.py`; Test `app/tests/test_revisions.py`

**Interfaces:**
- Produces: `KEY = "data.expected_revision"`, `OFF = "off"`, `ADD = "add"`, `CHOICES = (OFF, ADD)`, `METHOD = "national-links/1"`
- `class RevisionError(RuntimeError)`; never an `OSError` (callers read that as "no such week")
- `wanted(extra) -> bool`: true when `extra["knobs"][KEY] == ADD`
- `link_factors(releases: Mapping[str, pd.DataFrame], asof: str) -> dict` with keys `asof, on, why, links, factors, pairs`, as `estimator.py`
- `estimated_cells(reported: pd.DataFrame, rec: dict, keep: set[tuple[str, str]]) -> dict[tuple[str, str], tuple[float, float]]`: `{(week, fips): (reported, estimated)}`, only cells that change. `keep` holds `(week, fips)`; `estimator.py` has the order reversed

- [ ] **Step 1: Write the failing tests.** Fixture `rel`: ten synthetic weekly releases to 2026-12-19, 45 locations plus US; every week gains exactly 8%, 2%, 1%, 0.5% over its next four releases.

```python
def test_factors_are_the_product_of_the_median_links(rel):
    r = R.link_factors(rel, "2026-12-19")
    assert r["on"] and r["links"] == pytest.approx([1.08, 1.02, 1.01, 1.005], abs=1e-3)
    assert r["factors"][0] == pytest.approx(1.08 * 1.02 * 1.01 * 1.005, abs=2e-3)

def test_later_releases_change_nothing(rel):
    a = R.link_factors(rel, "2026-12-05")
    for w in ("2026-12-12", "2026-12-19"):
        rel[w] = rel[w].assign(value=rel[w].value * 10)
    assert R.link_factors(rel, "2026-12-05") == a

def test_two_pairs_turn_it_off(rel): ...        # keep 3 releases: on is False, factors == [1.0] * 4, "fewer than 3" in why
def test_a_missing_release_uses_an_older_pair(rel): ...
    # drop 2026-12-05: on, 4 pairs at lag 0, none of them with 2026-12-05, the oldest older than 2026-11-21
def test_a_partial_release_sets_no_factor(rel): ...       # 2026-12-12 with 11 locations: no pair holds it
def test_one_odd_week_does_not_move_the_factor(rel): ...  # one pair of four tripled: factors within 0.01 of the first test
def test_factors_stay_in_range(rel_40): ...     # every release gains 40%: 1.25; every release loses 10%: 1.0
def test_zero_blank_and_missing_stay(rel): ...  # value 0, NaN and no row are not in estimated_cells
def test_us_row_takes_the_factor_itself(rel): ...         # US estimated == floor(US * F0 + 0.5), not the states' sum
def test_kept_weeks_stay_reported(rel): ...     # keep={("2026-12-19", "17")}: that cell absent, ("2026-12-12", "17") present
```

- [ ] **Step 2: Run them.** `FLUBNF_HUB=/nonexistent pytest app/tests/test_revisions.py -q`. Expected: import error.
- [ ] **Step 3: Implement** by moving `estimator.py`'s `link_factors` in unchanged and writing `estimated_cells` from its `correct`.
- [ ] **Step 4: Run them again.** Expected: all pass.
- [ ] **Step 5: Add one test on the real releases,** skipped without a hub clone: `link_factors` at 2026-12-19 gives 1.10984, 1.02352, 1.01121, 1.00301 (to 5 places) and US 24,541 / 21,889 / 24,177 / 19,578 from 22,112 / 21,386 / 23,909 / 19,519.
- [ ] **Step 6: Commit** "Expected revisions: national factors for the newest four weeks from earlier releases".

### Task 2: The setting's entry

It comes before the run uses it: `knobs.from_record` raises on a key the registry does not hold, so a run with the setting would stop before any fit.

**Files:** Modify `app/core/knobs.py` (entry after `data.partial_week`, 258-262; `NOT_IN_RETRO` 889; `CHOICE_WORDS` 696); Tests `app/tests/test_knobs.py` (`SOURCES`), `test_methods_polish.py:368` (12 notes become 13)

**Exact entry:** key `data.expected_revision`; label `Expected revisions`; `PF_ONLY`; stage `fit`; class `method`; kind `choice`; default `revisions.OFF`; source `app.core.revisions:OFF`; choices `revisions.CHOICES`, shown `not used` and `added to the newest weeks`; help (97 characters) "Raises the newest four weeks the Oracle reads by their usual later gain; estimated, not reported."; note "The filter reads a marked copy whose newest weeks are raised by what recent weeks gained after their first report; charts, scores and the other model keep the reported counts."

- [ ] **Step 1: Tests:** default off and the shipped digest unchanged; `modified()` true when `add`, and files named `-modified` without a reason; absent from the Retrospective form; `flubnf retro --knob data.expected_revision=add` answers "cannot be set for a retrospective".
- [ ] Steps 2 to 4: run (fail), implement, run (pass) with `test_knobs*.py`, `test_methods_polish.py`, `test_model_name_ratchet.py`.
- [ ] **Step 5: Commit** "Expected revisions: the setting, off by default".

### Task 3: The marked copy and its record

**Files:** Modify `app/core/revisions.py`; Test `app/tests/test_revisions.py`

**Interfaces:**
- `releases(asof: str, reported_path: Path) -> tuple[dict[str, pd.DataFrame], list[str]]`: the run's own reported file as `asof`, every `data.vintages()` date before it inside 9 weeks, each read once; and the dates left out because the file's newest week is not its date
- `kept_weeks(extra, name_to_fips) -> set[tuple[str, str]]`: the weeks of every state set aside in `extra["data_choices"]`
- `prepare(spec, reported_path: Path, out_dir: Path) -> dict`: writes `estimated_<asof>.csv` and `expected_revision.json` in `out_dir` (the run's `workroot/observed`), calls `data.use_estimated` (Task 4; a stub until then), returns the record
- `check(asof: str, extra) -> None`: raises what `prepare` would, writing nothing
- Record keys: `method, asof, links, factors, pairs, weeks, cells [[week, fips, reported, estimated]], kept, reported {path, sha256}, releases [{week, sha256}], left_out [week], refresh ("same" or "not checked"), estimated {path, sha256}`

**Refusals, exact words:**
- "Expected revisions needs at least 3 earlier pairs of weekly releases; 2 were found. Set it to not used." (the smallest count over the four ages)
- "Expected revisions cannot be used: the hub changed the week ending Dec 19 after its first release, so part of the revision is already in it. Set it to not used."
- "Expected revisions cannot be used: this run's data file does not end at Dec 19. Update data on the Data tab."

- [ ] **Step 1: Write the failing tests.** Fixture `hub`: `_hub(...)` from `app/tests/test_data_source.py:46`, extended to ten vintages.

```python
def test_only_the_newest_weeks_change(run): ...   # diff of the two files: only weeks in rec["weeks"]; every other line byte for byte
def test_the_reported_file_is_not_written(run): ...       # sha256 before == after, for the hub file and the run's copy
def test_same_copy_before_and_after_the_archive_catches_up(hub): ...  # without, then with, the archive's own as-of file: same sha256; refresh "not checked", then "same"
def test_a_refreshed_week_is_refused(hub): ...    # archive's as-of week differs in its total over locations, US left out
def test_a_mislabelled_release_is_left_out(hub): ...      # named in left_out, factors from the other pairs
def test_a_mislabelled_own_file_is_refused(hub): ...
def test_too_few_releases_is_refused(hub): ...    # the exact sentence
```

- [ ] Step 2: run (fail). Step 3: implement; re-emit only changed lines from the raw bytes, as `rewrite` in `prototype.diff`. `weekly_rate` stays as reported (no model reads it). Step 4: run (pass).
- [ ] **Step 5: Commit** "Expected revisions: the marked copy a run's model reads, and its record".

### Task 4: One door for the models

**Files:** Modify `app/core/data.py:291` (`spec_source`), `app/core/engines/analogue.py:524`, `app/core/oracle.py:263-270`; Test `app/tests/test_revisions_run.py` (new)

**Interfaces:**
- `use_estimated(spec, path, kind) -> None`: sets a plain attribute on the spec object. Not a dataclass field: never in the ledger, absent on a copied spec
- `spec_source(spec, asof=None, *, archive=None, reported=False) -> tuple[Path, str]`: with `reported=False` and `revisions.wanted(spec.extra)`, the estimated copy with kind `"estimated"`, or `RevisionError`. `RevisionError` too when `asof` is another week. Import `revisions` inside the function (it imports `data`)
- `oracle.apply_week(...)`: when `revisions.wanted(extra)`, `RevisionError` unless `source_kind == "estimated"`. This covers no file and the reported file alike

- [ ] **Step 1: Write the failing tests.**

```python
def test_a_run_that_asks_gets_its_copy_or_an_error(spec): ...  # before use_estimated: RevisionError; after: (copy, "estimated")
def test_a_copied_spec_is_refused(spec): ...                   # dataclasses.replace(spec) then spec_source: RevisionError
def test_another_week_is_refused(spec): ...                    # spec_source(spec, "2026-12-12"): RevisionError
def test_the_oracle_step_refuses_the_reported_file(): ...      # apply_week(extra asks, vintage=reported, source_kind="live"): RevisionError
def test_the_oracle_step_never_finds_its_own_file(): ...       # vintage=None: RevisionError
def test_the_groundhog_reads_the_reported_file(spec): ...      # after pin_source and use_estimated: analogue._source(spec)[0] is the pinned reported copy
def test_the_forecast_tab_is_not_affected(): ...               # (guard) reported.py's walk during such a run reads the reported count
```

- [ ] Steps 2 to 4: run (fail), implement, run (pass). Also `test_prepare_golden.py`, `test_oracle_step.py`, `test_dataset_engines.py`: unchanged.
- [ ] **Step 5: Commit** "Models read their data through one function that never swaps an estimate for a report".

### Task 5: The console run

**Files:** Modify `app/ui/pipeline.py`; Test `app/tests/test_revisions_run.py`

| Place | Change |
|---|---|
| 669 | `spec_source(spec, reported=True)`; `src_path` stays the reported copy for every other reader |
| after 682 | when wanted: `prepare`; `model_path, model_kind = spec_source(spec)`. A `RevisionError` ends the run |
| 768 | `vintage=model_path, source_kind=model_kind` |
| 186-193 | `_last_obs`: no fallback to `cells.json` on such a run (its number is the estimate) |
| 186-240, 338-351 | no trend cards for this model on such a run |
| 1108 | `results.json["expected_revision"]` |
| 1284 | the archive keeps `expected_revision.json` |

`prototype.diff` holds the first three. Do not take its `obs_model`: floor and caps stay on reported counts.

**Produces:** `outcome["expected_revision"]` (the record without `cells`); `results.json["expected_revision"]` = `{"weeks", "factors", "rows": {location: [[week, reported, estimated]]}, "kept"}`; `oracle.json["vintage"]["kind"] == "estimated"` plus `"reported_sha256"`.

- [ ] **Step 1: Write the failing tests.** Copy the stand-in run (`console`, `hubfiles`, `_run_all`) from `app/tests/test_data_source.py:142-173`. `run_on` and `run_off` use the round's settings; `opened` lists the data files opened per stage with `sys.addaudithook`.

```python
def test_only_the_filter_and_its_step_open_the_copy(run_on, opened): ...
def test_the_fit_starts_from_the_estimate(run_on): ...   # every cell's last_observed and oracle.json y_T equal the estimated count
def test_the_record_keeps_both(run_on): ...      # data_source sha256 is the reported file's; results["observed"] is reported
def test_no_trend_card_for_the_corrected_model(run_on): ...  # cards_by_model lacks it; the other model's cards equal the off run's
def test_a_refusal_ends_before_any_fit(hub_two_pairs): ...   # status "error", the sentence, no submission folder
def test_the_archive_keeps_the_record(run_on): ...       # and a modified-name run replaces no hub-named files
def test_off_writes_nothing(run_off): ...        # (guard) no estimated_*.csv, no "expected_revision" in results or outcome; knobs.json has the one row, "off"
def test_limits_stay_on_reported_counts(run_on): ...     # (guard) tail cap and floor levels equal the off run's
def test_the_groundhogs_file_is_identical(run_off, run_on): ...  # (guard) byte for byte
```

- [ ] Steps 2 to 4: run (fail), implement, run (pass).
- [ ] **Step 5: Commit** "A run can read expected revisions for its newest weeks; its record keeps the reported and the estimated counts".

### Task 6: The form

**Files:** Modify `app/ui/datasets_ui.py:836, 1126, 1645`, `app/ui/routes/forecast.py:1387-1417, 1500`, `app/ui/forecast_aids.py:26`; Tests `test_partial_week_datasets.py`, `test_remembered_form.py`, `app/tests/test_revisions_form.py` (new)

- **Refused before the engine is claimed, each naming the reason:** a dataset run; a backdated run; `data.partial_week = missing`; `output.rate_change_pmf` on; the research keys `reporting`, `analogue_completeness`, `anchor_asof`; `members = 3`; and whatever `revisions.check` raises.
- **Never remembered:** drop the key from `_last_form["knobs"]` on every post, in memory and in `last_form.json`. The form always opens with "not used". A re-run of such a run keeps it, without the reason.
- [ ] **Step 1: Tests:** one per refusal, with its words; hidden and refused on own data; `test_expected_revisions_are_never_remembered` (post, reload the page, restart); a re-run carries the setting and not the reason.
- [ ] Steps 2 to 4: run (fail), implement, run (pass).
- [ ] **Step 5: Commit** "Expected revisions: refused where it cannot be right, and never remembered".

### Task 7: What people see afterwards

**Files:** Modify `app/core/runs.py:108-183` (`spec_settings`), `app/ui/routes/home.py:90-125`, `app/core/site_build.py:489-526` (`_newest_run_source`); Tests `app/tests/test_revisions_words.py` (new), `test_which_run_shows.py`

- Run page and report settings row "newest weeks": "read as estimates by the Oracle: US Dec 19 24,541 (22,112 reported)".
- Home and site: a run whose `results.json` has `expected_revision` gives no outlook for this model. `_newest_run_source` skips it; Home acts on `results.json`, not on the bundle (it rebuilds missing cards at 96-118), and says "No Oracle outlook: this run read estimates for its newest weeks."
- No chart is edited. The observed line and the "latest" number are already the reported counts.
- [ ] **Step 1: Tests:** the row's exact words; the site picks the previous run; Home shows the sentence with and without a bundle; the observed series in the report equals the reported file (guard); no page or document says "corrected data" or "adjusted reported".
- [ ] Steps 2 to 4: run (fail), implement, run (pass).
- [ ] **Step 5: Commit** "Run page, Home and site say when a run read estimates".

### Task 8: Proof, documents, release

- [ ] **Off is main.** A console run on the 12-19 data, round settings, both models, 53 locations with the stand-in fits, on this branch and on `main`: every submission CSV and `results.json` identical; `knobs.json` differs by the one row.
- [ ] **On, a real fit.** The same with the setting on, real fits, US, CA, IL, NY, TX, WY: factors as Task 1 step 5; `last_observed` and `y_T` equal the estimates in all six; the Groundhog's file identical to the off run.
- [ ] Both suites, run in halves (`tests/` about 2 minutes, `app/tests/` about 12): no failure.
- [ ] Independent review of the whole branch with Review Focus as its checklist, repeated until it has no must-fix finding.
- [ ] Documents: `docs/MISSING-DATA.md`, a section "Expected revisions" (what it does; missing weeks are still never filled; the evidence by season; why it is off; the rule for use). `app/core/missing.py` and `data.py` docstrings: the one exception to "never imputed". `app/core/README.md`: a row for `revisions.py`. After the round: `docs/ORACLE-SIHRS.md` section 3, `docs/FLUSIGHT-2026-27.md`, `completeness.py`'s docstring.
- [ ] Push the branch, merge to `dev`, wait for the six checks. Open the pull request `dev` to `main` when Ely asks. Ely merges.
- [ ] On the laptop: quit and reopen FluBNF, read the build in the footer, and rehearse with the setting on.

The real fit and the rehearsal use the live file as the 12-19 week, so they work only until the new data arrive (Wednesday about 17:15 UTC); after that the run is backdated and refused.

## Schedule (UTC; Pacific is 8 hours earlier)

(not filled in: this design was dropped)

## Later, not in this version

- A line on the Forecast form with the numbers before the run, and hollow marks for the estimates on the charts.
- Replays and `flubnf retro` (the copy per week outside the week's folder, the digest in the fit manifest, `spec_source(..., reported=True)` in `retro.run_week`; weeks with too few pairs run as reported and are counted).
- The outlook map with the estimate as its baseline.
- Widening the forecast for the factor's own error.
- The skipped 2026-11-07 release as a shipped snapshot (hub commit 77d50c49).
- A Groundhog version, only if its own back-test passes.
