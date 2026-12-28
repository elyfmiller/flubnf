# Expected Revisions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An optional setting, off by default, that raises the Oracle SIHRS's forecast by what the newest week of admissions usually gains after its first report, worked out from earlier hub releases.

**Architecture:** A new pure module works out one national factor per week of age from hub releases. When a run asks for it, the console multiplies the Oracle's finished draws by each state's factor, between the Oracle step and the output floor, and records what it did. No data file is changed, no engine is touched, and such a run counts as research, so existing code keeps it off Home, Output, the site and the archive.

**Tech Stack:** Python 3.11 and 3.12, pandas, the settings registry (`app/core/knobs.py`), Jinja templates, pytest. No new dependency.

**Spec:** [spec.md](spec.md) (method, evidence, decisions, rule for use). Reference code: `estimator.py` beside it.

## Choose first (decided 2026-12-28: comparison first)

The rule for use (spec, section 5) does not let a raised file be submitted this season unless the weekly comparison passes, about 2027-03-20 at the earliest, and then only for some states. The setting below raises every state.

- **Comparison first (chosen):** `raise_file.py` runs each week from now on; it is finished and needs no FluBNF change. Build the setting if the comparison passes, and then with a choice of states.
- **Build now:** Tasks 1 to 6 as written, for use as a research run in the console. The panel voted 5 of 5 for this, before it was clear that the rule would allow only some states.

## Global Constraints

- Base: `origin/dev` (3656ee7; same code as `main` 05c239a). Branch `data/expected-revisions`. Never push to `main`; only Ely merges.
- Commits and pull requests: author Ely F. Miller <efm46@nau.edu>, no co-author, attribution or session lines; say what changed, why and how it was checked.
- Off is exact: with the setting off, no changed byte in any output, run times apart. One exception: `knobs.json`, written only for a run with modified settings, lists every setting and so gains one row, value `off`.
- The setting raises the forecast; it does not correct data. No screen, file or record says "corrected data", "adjusted reported" or that the Oracle read raised counts. Words: "expected revisions", "forecast raised", "estimated".
- No release dated after the as-of week is opened. The as-of week's own archive file is opened only for the refresh check (Task 2).
- Constants, exactly: 4 weeks of age; the newest 4 release pairs; at least 3 pairs; window 8 weeks; a pair counts with 40 or more locations and 500 or more admissions; factor limited to 1.00 to 1.25.
- `test_model_name_ratchet.py` is full on both counts: 89 files and 840 lines. `revisions.py` must not hold "Oracle SIHRS", "Groundhog", `'pf'` or `'analogue'`, comments included; no other file may gain a line that does. "The Oracle" alone is not counted. Use `knobs.PF_ONLY`.
- No new route (`golden/ui_routes.json`). No dashes in page text. ASCII in documents.
- Tests marked (guard) pass before and after the change. They protect today's behavior; do not try to make them fail first.

## Review Focus

1. **The archive is one release behind on the day** (Wednesday 17:15 UTC; the dated copy lands about 21:30): the factor comes from the live file plus the older releases, and is the same when the run is repeated after 21:30.
2. **The newest week is not the first report.** A later hub commit changed its total in 11 of 115 data weeks, mostly same-day repairs of a file short of states. Refuse when the archive's copy of the as-of week has another total. With no archive copy, or when the run's file is that copy, it cannot be seen; the record says "not checked".
3. **A state whose newest week is dropped or set aside** starts from an older week: it takes that week's factor, not the newest week's.
4. **The setting left on from last week,** unseen in a closed panel: it is never remembered.
5. **A test run becoming the newest run:** it must not replace the week's submitted run on Home, Output or the site.

## Files

| File | Responsibility |
|---|---|
| `app/core/revisions.py` (new, about 150 lines) | the releases, the factors, the raise, the refusals. No engine imports |
| `app/core/knobs.py` | the setting |
| `app/core/runs.py` | such a run is research; the run page's row |
| `app/ui/pipeline.py` | applies the raise, records it, leaves out the Oracle's trend cards |
| `app/ui/routes/forecast.py`, `app/ui/forecast_aids.py`, `app/ui/datasets_ui.py` | where it is refused; never remembered |

Tasks run in order.

---

### Task 1: The factors

**Files:** Create `app/core/revisions.py`; Test `app/tests/test_revisions.py` (new)

**Interfaces:**
- `KEY = "output.expected_revision"`, `OFF = "off"`, `ADD = "add"`, `CHOICES = (OFF, ADD)`, `METHOD = "national-links/1"`
- `class RevisionError(RuntimeError)`
- `wanted(extra) -> bool`: true when `extra["knobs"][KEY] == ADD`
- `link_factors(releases: Mapping[str, pd.DataFrame], asof: str) -> dict` with keys `asof, on, why, links, factors, pairs`, as `estimator.py`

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
def test_factors_stay_in_range(rel_40, rel_down): ...     # every release gains 40%: 1.25; every release loses 10%: 1.0
```

- [ ] **Step 2: Run them.** `FLUBNF_HUB=/nonexistent pytest app/tests/test_revisions.py -q`. Expected: import error.
- [ ] **Step 3: Implement** by moving `estimator.py`'s `link_factors` and its constants in unchanged.
- [ ] **Step 4: Run them again.** Expected: all pass.
- [ ] **Step 5: Add two tests:** at 2026-12-19 on the real releases the factors are 1.10984, 1.02352, 1.01121, 1.00301 to 5 places (skipped without a hub clone); and `link_factors` equals `estimator.py`'s on the synthetic releases, so the weekly script and the app cannot drift apart. Copy `estimator.py` into `app/tests/data/` for it, byte-identical to the one in docs/team.
- [ ] **Step 6: Commit** "Expected revisions: how much the newest weeks usually gain, from earlier hub releases".

### Task 2: From the run's data to each state's raise

**Files:** Modify `app/core/revisions.py`; Test `app/tests/test_revisions.py`

**Interfaces:**
- `for_run(asof: str, reported_path: Path) -> dict`: `link_factors`' record plus `method`, `releases` `[{week, sha256}]`, `left_out` `[week]` and `refresh` (`"same"` or `"not checked"`); or `RevisionError`. The as-of release is `reported_path`; the others are `data.vintages()` dates before it inside 9 weeks, each read once through `data.vintage_path`. A release whose newest week is not its date is left out and named
- `state_factors(rec: dict, cells: list[dict]) -> dict[str, float]`: per location, `rec["factors"][k]` for `k = cell["weeks_dropped"]` (`cells.json`); 1.0 for k of 4 or more
- `raise_draws(by_loc: dict, factors: dict[str, float]) -> dict`: a new dict with the draws of `horizons.HORIZONS` multiplied; `horizons.ORIGIN` untouched (it is the reported count); a location without a factor raises `RevisionError`

**Refusals, exact words:**
- "Expected revisions needs at least 3 earlier pairs of weekly releases; 2 were found. Set it to not used." (the smallest count over the four ages)
- "Expected revisions cannot be used: the hub changed the week ending Dec 19 after its first release, so this file is not the first report. Set it to not used."
- "Expected revisions cannot be used: this run's data file does not end at Dec 19. Update data on the Data tab."

- [ ] **Step 1: Write the failing tests.** Fixture `hub`: `_hub(...)` from `app/tests/test_data_source.py:46` with ten vintages and 45 locations of 100 or more admissions each (its two states would be refused: a pair needs 40 locations and 500 admissions).

```python
def test_same_factor_before_and_after_the_archive_catches_up(hub): ...  # refresh "not checked", then "same"; factors equal
def test_a_refreshed_week_is_refused(hub): ...    # archive's as-of week differs in its total over locations, US left out
def test_a_backdated_run_says_not_checked(hub): ...       # the run's file is the archive copy itself
def test_a_mislabelled_release_is_left_out(hub): ...      # named in left_out, factors from the other pairs
def test_a_mislabelled_own_file_is_refused(hub): ...
def test_too_few_releases_is_refused(hub): ...    # the exact sentence
def test_a_state_takes_the_factor_of_the_week_it_starts_from():
    f = R.state_factors({"factors": [1.11, 1.02, 1.01, 1.0]}, [{"location": "Ohio", "weeks_dropped": 0}, {"location": "Utah", "weeks_dropped": 1}, {"location": "Iowa", "weeks_dropped": 5}])
    assert f == {"Ohio": 1.11, "Utah": 1.02, "Iowa": 1.0}
def test_only_the_forecast_weeks_are_raised():
    d = {"Ohio": {"origin": [100.0], "0": [100.0, 200.0], "3": [50.0]}}
    assert R.raise_draws(d, {"Ohio": 1.1})["Ohio"] == {"origin": [100.0], "0": pytest.approx([110.0, 220.0]), "3": pytest.approx([55.0])}
    assert d["Ohio"]["0"] == [100.0, 200.0]
```

- [ ] Steps 2 to 4: run (fail), implement, run (pass).
- [ ] **Step 5: Commit** "Expected revisions: each state's raise, and when it is refused".

### Task 3: The setting

It comes before the run uses it: `knobs.from_record` raises on a key the registry does not hold, so a run with the setting would stop before any fit.

**Files:** Modify `app/core/knobs.py` (entry before `output.floor_lam`, 398; `NOT_IN_RETRO` 889; `CHOICE_WORDS` 696), `app/core/runs.py:435` (`is_research`); Tests `app/tests/test_knobs.py` (`SOURCES`), `test_methods_polish.py:368` (12 notes become 13), `app/tests/test_revisions_run.py` (new)

**Exact entry:** key `output.expected_revision`; label `Expected revisions`; `PF_ONLY`; stage `output`; class `method`; kind `choice`; default `revisions.OFF`; source `app.core.revisions:OFF`; choices `revisions.CHOICES`, shown `not used` and `added to the Oracle's forecast`; help (92 characters) "Raises the Oracle's forecast by its newest week's usual later gain; estimated, not reported."; note "Research, off: every state's forecast is multiplied by what recent weeks gained after their first report; the data, charts' counts and scores stay as reported, and the run stays off Home and Output."

- [ ] **Step 1: Tests:** default off and the shipped digest unchanged; `modified()` true when `add`, and files named `-modified`; `runs.is_research(spec)` true when `add` and unchanged otherwise (update its comment and `is_contained`'s docstring); absent from the Retrospective form; `flubnf retro --knob output.expected_revision=add` answers "cannot be set for a retrospective".
- [ ] Steps 2 to 4: run (fail), implement, run (pass) with `test_knobs*.py`, `test_methods_polish.py`, `test_model_name_ratchet.py`.
- [ ] **Step 5: Commit** "Expected revisions: the setting, off by default; a run that uses it counts as research".

### Task 4: The console run

**Files:** Modify `app/ui/pipeline.py`; Test `app/tests/test_revisions_run.py`

| Place | Change |
|---|---|
| after the data is pinned (679), when `wanted` | `rec = revisions.for_run(spec.forecast_date, src_path)`. A `RevisionError`, or no data file, ends the run before any fit |
| after the Oracle step and its kept filter record (779), before the floor (788) | `pf_samples = raise_draws(pf_samples, state_factors(rec, cells))`, the factors worked out right after `prepare` writes `cells.json`, so that the factors are known before the fits; a location with draws and no factor stops the run; phase text "raising the forecast by the expected revision" |
| `_write_weekly_report` 184 and 338 | no trend cards and no national card for the Oracle on such a run |
| results.json (about 1108) and `outcome` | `"expected_revision"`: the record plus `"states"`: `{location: [week it starts from, reported count, factor]}`, and `"note"`: "oracle.json keeps the quantiles before the raise" |

- [ ] **Step 1: Write the failing tests.** Copy the stand-in run (`console`, `hubfiles`, `_run_all`) from `app/tests/test_data_source.py:142-173`, on Task 2's `hub`. `run_on` and `run_off` use the 12-26 round's settings and the same stand-in draws.

```python
def test_every_forecast_draw_is_raised_before_the_floor(run_on, run_off): ...
    # capture what floor_samples receives: run_on == run_off * factor at the four horizons, equal at the origin
def test_a_state_set_aside_takes_its_own_factor(run_aside): ...
def test_the_record_names_every_state(run_on): ...
def test_no_trend_card_for_the_raised_model(run_on): ...     # the other model's cards equal the off run's
def test_a_refusal_ends_before_any_fit(hub_two_pairs): ...   # status "error", the sentence, no submission folder
def test_the_run_is_kept_apart(run_on): ...     # files "-modified"; not archived; Home and the site show the previous run
def test_off_changes_nothing(run_off): ...      # (guard) no "expected_revision" in results or outcome; knobs.json has the one row, "off"
def test_limits_stay_on_reported_counts(run_on): ...     # (guard) floor's recent counts and the cap's limits equal the off run's
def test_the_other_models_file_is_identical(run_off, run_on): ...  # (guard) byte for byte
```

- [ ] Steps 2 to 4: run (fail), implement, run (pass). Also `test_optional_outputs.py`, `test_oracle_step.py`, `test_which_run_shows.py`: unchanged.
- [ ] **Step 5: Commit** "A run can raise the Oracle's forecast by the expected revision, and records each state's factor".

### Task 5: The form and the run page

**Files:** Modify `app/ui/routes/forecast.py:1387-1417, 1500`, `app/ui/forecast_aids.py:26`, `app/ui/datasets_ui.py:836, 1126, 1645`, `app/core/runs.py:108-183` (`spec_settings`); Tests `app/tests/test_revisions_form.py` (new), `test_remembered_form.py`

- **Refused before the engine is claimed, each naming the reason:** a dataset run; either optional hub row (`output.horizon_minus1`, `output.rate_change_pmf`); the research keys `reporting` and `analogue_completeness`; `members = 3`; the plain filter (`oracle = none`); the hub-names box with its reason (lifted when the rule for use passes); and whatever `revisions.for_run` raises on the file the run would read.
- **Never remembered:** drop the key from `_last_form["knobs"]` on every post, in memory and in `last_form.json`. The form always opens with "not used". A re-run of such a run keeps it.
- **Settings row, run page and report,** label "forecast raised", for 12-19: "by the expected revision, US 11.0% over four weeks; an estimate. The last four weeks gained 8.4%, 9.5%, 7.0% and 8.5% in their first week". These are lag 0's four pair ratios, newest first.
- [ ] **Step 1: Tests:** one per refusal, with its words; hidden and refused on own data; `test_expected_revisions_are_never_remembered` (post, reload the page, restart); a re-run carries the setting; the row's exact words; no page or document says "corrected data" or "adjusted reported".
- [ ] Steps 2 to 4: run (fail), implement, run (pass).
- [ ] **Step 5: Commit** "Expected revisions: refused where it cannot be right, never remembered, and named on the run page".

### Task 6: Proof, documents, release

- [ ] **Off is main.** A console run on the 12-19 data, round settings, both models, 53 locations with the stand-in fits, on this branch and on `main`: every submission CSV and `results.json` identical; `knobs.json` differs by the one row.
- [ ] **On, a real fit.** US, CA, IL, NY, TX, WY with real fits, the setting off and on: factors as Task 1 step 5; each of the Oracle's submitted values within 2 of off times the factor in cells the cap did not touch (the floor adds a few hundredths of an admission); the other model's file identical.
- [ ] Both use a hub folder held at hub commit 6757d7b6 through `FLUBNF_HUB`, so they do not depend on the day.
- [ ] Both suites, run in halves (`tests/` about 2 minutes, `app/tests/` about 12): no failure.
- [ ] Independent review of the whole branch with Review Focus as its checklist, repeated until it has no must-fix finding.
- [ ] Documents: `docs/ORACLE-SIHRS.md`, a section "Expected revisions" (what it does, the evidence by season, why it is off, the rule for use); `app/core/README.md`, a row for `revisions.py`; `app/core/completeness.py`'s docstring, one line pointing here. The public model card is not changed until a raised file is to be submitted.
- [ ] Push the branch, merge to `dev`, wait for the six checks. Open the pull request `dev` to `main` when Ely asks. Ely merges.

## The weekly comparison (needs no FluBNF change)

Ready and tested on round 2026-12-26 (4 states counted). `docs/team/submission-tools/raise_file.py` makes the raised copy of the submitted Oracle with the same factors, then applies the cap again. From round 2027-01-02 on, each week, after the submitted file is final and before the next data:

```bash
python raise_file.py <submitted oracle.csv> <hub clone> <asof> <repo checkout> <out folder> [--cells cells.json]
```

It writes the raised file and a record (factors, each state's start week, estimated high and its age, whether the round counts, the refresh check, the cap's form and level, both sha256). Commit both to the notes branch. Differences from the app: it raises rounded values instead of draws, and a cell the cap had already touched is capped twice; the record lists cells capped again.

## Schedule

| When (Pacific) | What |
|---|---|
| Mon 12-28 on | if Ely chooses to build now: Tasks 1 to 6 on the branch, at a normal pace |
| Wed 12-30 | new data; the round is run and submitted without the setting; the raised copy is made and stored |
| Mon 01-04 | the round is due |
| after that | pull request to `main`; Ely merges |

The panel advised 5 of 5 against a merge before Wednesday's run. If Ely still wants it, everything in Task 6 must be done by Tuesday 12-29, 7 PM Pacific; otherwise it waits.

## Later, not in this version

- Raising only the states the rule names, and letting such a run's file reach Output: needed before any raised file is submitted from the app.
- Replays and `flubnf retro`: the same two functions after the Oracle step in `retro.run_week`, with releases up to each week; weeks with too few pairs run as reported and are counted.
- Trend cards with the estimated count as their baseline; a preview line on the form; a mark on the charts.
- A factor for each state. Raising and refitting could then differ: repeat the comparison first.
- Widening the forecast for the factor's own error.
- The skipped 2026-11-07 release as a shipped snapshot (hub commit 77d50c49).
