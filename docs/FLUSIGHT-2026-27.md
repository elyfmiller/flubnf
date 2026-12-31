# FluSight 2026-27: the season at a glance

What the team needs for the weekly CDC FluSight rounds with FluBNF: the
hub's rules, the NAU_PyBNF models, the weekly routine, the pitfalls and the
open decisions. Checked against this repository and cdcepi/FluSight-forecast-hub
(README.md, hub-config/tasks.json, admin.json, model-output, model-metadata and
target-data READMEs) on 2026-09-30. Update it when CDC or the team changes
something; say what changed and when.

## The season (from the hub's README, admin.json and tasks.json)

| Item | Value |
|---|---|
| First due date | Wed 2026-10-07, 11 PM US/Eastern (reference_date 2026-10-10) |
| Last round | reference_date 2027-05-29 (34 rounds); dates may shift with activity |
| Due window | Sunday to Wednesday before the reference date; no late files |
| reference_date | the Saturday after the due Wednesday (end of that MMWR week) |
| target_end_date | reference_date + 7 x horizon |
| Horizons | -1 (unscored hindcast), 0, 1, 2, 3 |
| Locations | "US", 50 states, "11" (DC), "72" (PR): 53 FIPS strings |
| Quantiles | 0.01, 0.025, 0.05 to 0.95 by 0.05, 0.975, 0.99 (23 levels) |
| Ensemble | built Thursday mornings from valid files received by the deadline |
| Evaluation | at least 75% of hospital-admission quantile targets (h0-h3); WIS, relative WIS (log scale), 50/95% coverage; scored on end-of-season data. CDC's season evaluation leaves out national forecasts (2024-25 and 2025-26) and, in 2025-26, Puerto Rico, and the 75% rule counts over the weeks and jurisdictions that remain; the US row still counts in real time (the FluSight ensemble is the per-location median, and its national forecast is the one CDC publishes) |

### Targets (all optional; the first is the primary one)

1. `wk inc flu hosp`: weekly NHSN flu admissions. Quantiles, integers from
   this season. Optional `sample` output: 100 trajectories per task.
2. `wk inc flu prop ed visits`: NSSP proportion of ED visits due to flu,
   0 to 1. Quantiles (plus optional samples). CDC's first priority among the
   optional targets; kept ready in case CDC switches its headline target.
3. `wk flu hosp rate change`: pmf over large_decrease, decrease, stable,
   increase, large_increase against the week before reference_date.
   Stable / large cut-offs per 100k: h0 0.3/1.7, h1 0.5/3, h2 0.7/4, h3 1/5.
   A change of fewer than 10 admissions is stable.
4. `peak week inc flu hosp`: pmf over the 34 Saturdays of the season;
   horizon and target_end_date blank.
5. `peak inc flu hosp`: quantiles of the season's peak weekly admissions.
   Keep submitting both peak targets after the peak.

New this season (per the 2026-27 docs): integer values for the two admission
targets; plausibility checks (admissions quantiles at most 30% of population
in the README, ED at most 25%); optional metadata fields `baseline_model` and
`designated_targets`. The pull-request validation's own admissions bound is
the share in `hub-config/validations.yml` (`max_hosp_popn_frac`): 0.5% of the
location's population since 2026-11-12, after 0.1% from 2026-10-29.

### File rules

- `model-output/<team>-<model>/<reference_date>-<team>-<model>.csv`; one file
  per week holds every target.
- Exactly these columns: reference_date, target, horizon, target_end_date,
  location, output_type, output_type_id, value.
- Submit by pull request to cdcepi/FluSight-forecast-hub; GitHub Actions runs
  hubValidations and comments on the PR.

### Ensemble designation (CDC email, 2026-09-30)

- Up to two designated models per target per team; e.g. two for the
  hospital-admission quantiles and two for the ED target.
- More than two methodologically distinct models for one target: email
  flusight@cdc.gov with out-of-sample evidence and/or a description of the
  methodological differences.
- Extra non-designated models are welcome; baseline models must not be
  designated. `designated_targets` in the metadata limits which targets a
  designated model counts for.

### Target data

- Admissions: NHSN Weekly Hospital Respiratory Data, `totalconfflunewadm`.
  Preliminary release Wednesday (data.cdc.gov mpgq-jmmr), official Friday
  (ua7e-t2fy). Recent weeks are revised; treat the newest week with care.
- ED visits: NSSP (data.cdc.gov rdmq-nq56), `percent_visits_influenza` / 100,
  state rows; hub file updated Wednesday by midday.
- Hub files: `target-data/target-hospital-admissions.csv`,
  `target-data/target-ed-visits-prop.csv`, plus hubverse `time-series.csv`
  and `oracle-output.csv`. Past vintages: `auxiliary-data/target-data-archive/`
  and Delphi Epidata.
- CDC said on 2026-09-30 that it has started updating the target data.

## The team and its models

These are this team's names. Another team registers its own with the hub and
types them once under **Hub names** on Output; until then a FluSight run writes
export files, which the hub does not take.

Team `NAU_PyBNF` (registered 2026-09-22; the old `LosAlamos_NAU` team is
retired). Both models are `designated_model: true`, which is within the
two-per-target limit for the admissions target.

| Model id | Key | Method |
|---|---|---|
| `NAU_PyBNF-OracleSIHRS` | `pf` | SIHRS compartment model (BNGL) fitted weekly by the Liu-West filter (10,000 particles per jurisdiction from Aug 1) in public PyBNF (lanl/PyBNF at 8410f794, `job_type = lwf`) since the switch to the public engine (the round of 2026-11-14; before it, in the lab's private PyBNF fork at 2fdadee0, kept as the fallback), whose output is a forecasting sample, then the "Oracle step": each path's growth combined, by a weighted geometric mean, with a donor growth path from an earlier season at the same calendar week (within 2 epiweeks), at weight one quarter on the filter's growth from the 2026-10-17 round (one half before); donors half NHSN, half FluSurv-NET |
| `NAU_PyBNF-GroundHogCGR` | `analogue` | last observed count x empirical quantiles of growth ratios at the same epiweek in earlier seasons, pooled across jurisdictions with the jurisdiction's own past weeks carrying half of the weight (since 2026-10-15) and donor weeks whose count is near the jurisdiction's newest weighted most (since 2026-10-23, size-matched donors; [DONOR-BANKS.md](DONOR-BANKS.md)), with a FluSurv-NET donor bank pooled across sites; no fitting, no engine needed |

Recorded pooled relative WIS (ratio of sums vs FluSight-baseline, replays of
2023-24 to 2025-26, not real-time): Oracle SIHRS 0.738 under its registered
form (weight one half, the season-to-date seed, no narrowing or cap, on the
private fork; 15,300 cells, the earlier cell rule; the settings submitted
since October have not been scored on those cells), Groundhog 0.642
(0.680 / 0.627 / 0.645 by season; 17,116 cells, FluSight's cell rule).
That is the shipped form since
2026-10-23, own-state weighting with size-matched donors (`flubnf groundhog
retro all --aux flusurv`, hub at 3a83d410). On the same cells the own-state
form without the size weighting, shipped 2026-10-15 to 2026-10-23, scores
0.660, and the pooled form submitted 2026-10-10 and 2026-10-17 scores
0.670. The Oracle SIHRS and the Groundhog are on different cells and are
not read across (README, Measured record). These are the pre-registration
screens' figures; in-app replays on build 2132f15 gave the Oracle SIHRS
0.767 / 0.702 / 0.782 by season (see [team/model.md](team/model.md)). Every Oracle SIHRS figure here
was made on the private engine, before the switch to the public engine.
The 2026-27 season is the Oracle SIHRS model's first prospective test.

### What FluBNF produces

- By default: `wk inc flu hosp` quantiles, horizons 0-3, all 53 locations
  (US fitted directly; can be unticked), whole numbers kept monotone.
- Optional knobs: `output.horizon_minus1` (adds h -1) and
  `output.rate_change_pmf` (adds the rate-change pmf). The rate-change rows
  are read from each model's forecast before its upper tail is moved, so
  they are refused with `output.tail_cap` or `output.tail_hist`.
- Not produced: the ED-visit target, both peak targets, sample output.
  For 2026-27 the team submits the weekly admissions target only (below).

## Weekly routine (Sunday to Wednesday)

1. Open FluBNF (FluBNF.command / FluBNF.app on Mac, FluBNF.bat or the Start
   menu entry on Windows). It updates itself on open, and checks the engine:
   the public engine against its lock, or, on a copy switched to the
   fallback, the private checkout against its pin. The console is at
   http://127.0.0.1:8710. The first time, set the header's switch to
   FluSight: a console opens on Your data, and keeps the source last used.
2. Data tab: "check for new data", then "Update data" (fast-forwards the hub
   clone, and leaves out `target-data/time-series.csv`, which FluBNF does not
   read and a sparse clone fetches too slowly). Hub clone: `~/GitHub/FluSight-forecast-hub` (Mac/Linux) or
   `%LOCALAPPDATA%\FluBNF\FluSight-forecast-hub` (Windows); override with
   `FLUBNF_HUB`. Wednesday's preliminary NHSN release is the one that counts.
   If it says the hub's target file cannot be used (repeated rows, for
   one), no run starts on it: update again in a few minutes.
3. Forecast tab: the date defaults to the newest Saturday in the data (the
   as-of week); reference_date = as-of + 7 days. Review the Data issues box
   (per-state choices for gaps, zeros, partial weeks) before running.
4. Run both models. The form opens on this install's FluSight preset (its
   locations and model settings, for both models), whatever was run last;
   the line beside Run models says when the form differs from it. To send
   other settings, set the form and press Save as FluSight preset in Model
   settings before the run: a run made before the save does not count as
   on the preset. Real-time runs read the live file only when its newest
   week equals the as-of; otherwise they use a dated vintage.
5. Output tab: open the weekly report and scroll to "All locations": every
   location's two forecasts beside last season's same weeks, with flags on
   the panels worth a second look (a horizon-3 median below the latest
   count, or two models outside each other's 95% bands). Beside each name,
   each model's own horizon-3 97.5% quantile (before any upper-tail cap)
   as a multiple of a recent level, then the submitted file's where the
   cap moved it (21x -> 10x). On a run with a cap the level is the one
   that model's cap multiplies (Upper-tail level: the three-week mean,
   the last week or the larger) and red is above the run's own cap (10x),
   where the cap acts; the arrow and a "cap applied" link show where it
   changed the file (rounding to whole admissions, a median already
   above the cap, or the smallest exponent allowed can leave a red
   figure's file over the cap). On a run with
   no cap the level is the mean of the last three weeks and red is above
   15x. One line under the
   legend says which. The report opens on what was submitted. The
   "Charts: Submitted / Before cap" switch at the top shows every
   location's own forecast instead, to review how much the output stage
   narrows the width; a location the cap changed carries a "cap applied"
   link that shows that one before the cap, with its h3 97.5% before and
   after (the panel, the US panel and the detail move together). On
   screen each panel opens
   with the whole 95% band in view (drag to zoom); the header picks the
   theme, and Hide map folds the map. Print, Save as PDF gives
   four pages of 3 by 5 panels. A run's report saves as
   `<reference_date>-NAU_PyBNF-weekly-report-<run id>.html`, beside the
   CSVs; the week's archived report (Output, Archived weeks) as
   `<reference_date>-NAU_PyBNF-weekly-report.html`.
   The other pages draw the run's files too, after the cap or the
   historical ceiling and in whole admissions: the Forecast tab's chart,
   the model pages, and the categories on Home's map, the report's map and
   its locations' pages, which say what narrowed the files. Where a file
   has no row for a location the page draws the model's own forecast and
   says so (a map, when the state is hovered). A file edited or removed
   later shows at once, and the stored report is rebuilt. The run page's
   table of medians and `results.json` keep the
   models' own.
   Then check the hub-check mark and the round's line: due (with the time
   left), or closed.
   Files land in `app/state/archive/<forecast_date>/`. Home, its Weekly
   report, Output's report card and the model pages show the newest
   real-time run whatever its settings; a run with modified settings is
   marked as modified there and in Archived weeks, and is archived
   like any other, its files and report under their `-modified` names.
   Which run a week keeps: once the hub holds NAU's files for the round
   (read from the hub clone on each Update data, which also puts the
   week's archive on that run), the run whose rows equal them stands
   first, a run that matches every file ahead of one that matches a
   file. Among those, or while the hub holds no file, a later run
   replaces the one held unless the held run is ahead on the first of
   these that differs: it wrote
   files; it was made in the round's own week (a later backtest never
   replaces it); it covers all 53 locations (a state left out on the
   Forecast tab counts as covered), complete or not, so a rerun of a few
   states never replaces a run on all 53; it is complete (each file
   whole: no location dropped or missing a horizon, and the Oracle SIHRS
   file holds every location asked for); its files are for more models;
   while the hub holds no file for the round, it ran on the FluSight
   preset as it stood when the run started; its files
   carry the hub names where the later run's carry the
   `-modified` ones. The archive holds one run's files;
   Output picks each model's file by the same order, judging each file
   by itself, so a week on Output can show one model's file from one run
   and the other model's from another. A run of one model alone is never
   the week's run, on Output or in the archive; its files stay on its
   run page. Archived weeks also lists a past week with no archive
   folder (the weeks run with modified settings before such runs were
   archived) by the run the archive would hold for it. The hub's files
   protect a week only once the hub holds them and Update data has read
   them: until then a later run can still replace the run submitted.
   After that, while a stored run matches the hub's files, a later run
   (a corrected one too) stays on its run page, off Output and out of
   the archive, until the hub holds its files and Update data has read
   them; Output's card for the date names the newest such run (made in
   the round's own week, with a complete file) and links its run page.
   Output marks a round whose hub files no stored run matches, match
   different runs, match several runs, or could not be read.
   Output and the run pages check a `-modified` file's contents as the
   hub checks a file, under its hub name, and say that its name is not a
   hub name; a hub-named file from a run made with modified settings
   (the hub names by override) is marked so. A run's page says how many
   of its files Output shows, and whose file Output shows for each of
   the others. A file the hub's file matches says, on Output and its
   run's page, what the hub holds of it: how many of its locations, and
   the horizons left out. The weekly report calls each file "this run's
   file": it is written before the hub holds anything.
   Each run keeps a copy of its ledger row in its folder (`close.json`),
   written when the run closes and again by Storage's Clear ledger, so a
   cleared ledger changes neither which file Output shows nor what a
   run's page says of how it ended. A workroot that holds the only copy
   of a week's forecast (no archive folder holds it, or the archive
   holds another run than the one the hub's file matches) is marked
   "only copy of week X" in Storage; Delete all leaves it out, and its
   own Delete says so.
6. The final files. FluBNF only writes files; what the hub receives is a
   copy, often renamed and trimmed by hand, so check the copy:
   - Take the files of the run meant for the round, by its run id. Work on
     copies outside `app/state`.
   - Rename: a run with changed model settings writes
     `<reference_date>-<model id>-modified.csv`, which the hub refuses. Take
     `-modified` out of the copy's name.
   - Trim: to leave a location or a horizon out, delete all of its rows and
     change nothing else. Write down the run id and what was left out of each
     file; once the hub holds the file, Output says the same from the hub.
   - Check each final file, after the last edit:
     `python scripts/sense_check.py <hub_clone>/target-data/target-hospital-admissions.csv <file.csv>`
     for the upper tail, on a hub clone pulled this week (it reads the weeks
     to the as-of, the date in the file's name minus 7 days, and judges a
     location at the highest horizon left in the file), then the hub's own
     checks, the authoritative ones:
     `Rscript scripts/validate_submission.R <file.csv> <hub_clone> --window`
     (or `python scripts/validate_submission.py ...`). GREEN means every
     check passed. `--window` reads the hub's window rule, which the hub
     moves and which can close later than the deadline, so GREEN does not
     say that the file is on time.
   - To check a `-modified` file before renaming it, add `--as-hub-name`:
     the script checks its contents under the hub name. The file still has
     to be renamed.

   The hub clone can be the sparse one that setup makes: the script reads the
   hub's rules from the clone's own commit and leaves the clone as it was. So
   bring the clone up to date first (the Data tab's Update data): an old clone
   checks against old rules.
7. Upload: put each final file in `model-output/NAU_PyBNF-<model>/` in a fork
   of the hub and open a PR before 11 PM Eastern Wednesday; fix anything the
   validation comment flags.

### Useful commands

- `flubnf doctor`: environment and engine check.
- `flubnf engine-update`: move a clean private engine checkout (the
  fallback) to its pinned build, 2fdadee0. The public engine changes
  only when its lock does.
- `flubnf knobs ...`: settings; changed settings without an override write
  `<model_id>-modified` files, which are not hub names.
- `flubnf retro <season>` / `flubnf groundhog retro all --aux flusurv`: replays.
- `flubnf runner`: the student experiment queue, on the students' Mac Studio
  only (docs/SANDBOX.md section 7).
- There is no CLI for the weekly run or the submission; use the console.

### Engine

- Since the switch to the public engine (the round of 2026-11-14), the rounds run
  on public PyBNF: lanl/PyBNF at the merge commit 8410f794
  (`job_type = lwf`) with bngsim 0.15.1 on Python 3.12, from
  `engine-requirements.txt` by hash, in a venv of its own. It needs no
  GitHub access and no lab file; the first open installs it
  ([ENGINE.md](ENGINE.md#the-public-engine-the-default)). Without the
  engine only Groundhog runs.
- The switch is Ely's decision of 2026-11-09, made before stage 2 ran:
  there was no full-grid comparison through the console, no shadow
  Wednesday, no install by someone outside the lab, and no fit on native
  Windows. The evidence is in-house and retrospective: fed the private
  engine's random inputs, the public engine gives the same forecast draws
  on 144 of 144 cells; with its own random streams, the total WIS ratio is
  1.0013 (95% 0.986 to 1.016).
- A cell takes 2.07 times as long at the median, 2.21 at most, and the
  time budgets are 2.4 times as long. On the lab Mac a weekly grid of 5
  to 14 minutes becomes about 10 to 30; the laptops are not measured.
- The fallback, for two rounds after the switch: the private fork,
  `feature/particle-filter` at `2fdadee0` (bngsim 0.15.1), pinned in
  `app/core/engine_build.py`. It stays installed where it was. A different
  build of either engine only warns.
- To run a Wednesday on the fallback: in the FluBNF folder,
  `./setup_engine.sh --private` (on Windows, `setup.ps1 -Engine private`,
  typed as [ENGINE.md](ENGINE.md#choosing-the-engine) gives it), then
  reopen FluBNF. Either one records the choice before anything else. With
  the private engine installed and loading, that is all it does: seconds,
  no network (on Windows, once the console's `.venv` is made). Otherwise
  the install follows (on Windows, a whole setup run, then the engine on
  the next open), which needs the network. The run records the 2fdadee0
  build.
  `./setup_engine.sh --public` (on Windows, `setup.ps1 -Engine public`)
  returns to the default. Switch before the round starts, never halfway
  through it.
- A retrospective resumes only on the engine and build it was fitted with:
  a season begun on the private engine is refused on the public one, and
  the refusal names the switch back.

### Naming and the public PyBNF port (agreed 2026-09-30)

- The PyBNF maintainer (Bill Hlavacek) agreed that the Liu-West filter goes
  into public lanl/PyBNF as `job_type = lwf` ("Liu-West Particle Filter", its
  own `filter` family, settings prefixed `lwf_`), beside an exact sampler,
  IBIS (lanl/PyBNF#973), to be built later. The Liu-West filter is the fast
  real-time option; IBIS will give the exact fixed-parameter posterior.
- Wording: "The Oracle SIHRS is fitted weekly by the Liu-West filter." Its
  output is a forecasting sample of drifting parameters, never a posterior.
  Once IBIS exists, do not say "particle filter" unqualified.
- Production SIHRS fits five parameters (Reff, eps1, phi1, mult, r); notes
  listing seven (with eps2, phi2) are stale.
- The port is merged: lanl/PyBNF#985, merge commit 8410f794 on public
  `main` (2026-10-15). There is no PyBNF release with it yet, so the public
  route installs a wheel built from that commit.

What does not change at the switch (decision 4, 2026-10-15): the console
keeps its `pf.*` knob and ledger names on both engines; the public engine's
conf writer maps them. Rename nothing in FluBNF (model ids, the `pf` key,
the knobs) to `lwf_*`.

The migration followed plan v2 (2026-10-15,
[team/engine.md](team/engine.md)):
- Python 3.12 and bngsim 0.15.1, both held all season; a separate venv.
- Conf writer, public engine only: `lwf_*` keys in the conf; edition-2
  confs (`experiment:` and
  `noise_model <obs> = neg_bin, dispersion = fit r, location = mean,
  cumulative` in place of `objfunc = neg_bin_dynamic` and
  `pf_cumulative_observable`); `pf_seed` becomes `random_seed`;
  `pf_start_time` and `pf_sampling_interval` are retired (gaps need explicit
  NaN rows); `wall_time_fit` exists, off by default.
- Output readers, public engine: `Results/LWF/forecasts.txt`,
  `predicted_counts.txt`, `parameters.txt`, `weight_ess.txt`.
- Results are not byte-identical (another random-number source): the
  engine lane's replay found the same forecast draws given the same random
  inputs, and no score difference with its own (in-house, retrospective).
- The plan had stage 2 repeat that comparison through the console, on the
  full grid, with a shadow Wednesday, before any switch. Stage 2 did not
  run: the switch came first, by Ely's decision of 2026-11-09. No
  acceptance result exists.

Engine findings to respect:
- Choosing the jitter automatically by one-week-ahead predictive score was
  tested and rejected (six-state panel: PF relWIS 0.814 vs 0.773 for a fixed
  0.15, worse at the hard phases, narrower bands). Do not propose it again.
- A private branch (`pf/forecast-fixes-noauto`) adds per-parameter jitter,
  never moves parameters that only set the initial state, and says in the
  run log that the output is a forecasting sample. Not in production.
  Planned: per-parameter jitters for SIHRS against a single 0.15.
- The private engine's `pf_continue` silently ignores revised earlier rows.
  Production refits from scratch each week so it is unaffected, but no
  carried-swarm feature may rely on `pf_continue` with revised data
  (upstream `lwf` refuses a revised row instead).

## Pitfalls to check first

- Writer gates: all 23 quantiles, monotone, no negatives, no zero-width
  distribution. A defect in one location drops that location (listed in
  `submission_dropped`); a file-level defect refuses the whole file. Width
  is judged before the values are rounded: a horizon that only the rounding
  to whole admissions, the historical ceiling or the upper-tail cap left at
  one value stays, and the run page and Output flag it (`submission_flat`).
  A range under 1% of the count is no width: 500 to 500.3 is dropped. A
  defect in a location's horizon -1 or rate-change rows leaves out those
  rows alone (`submission_cut`).
- Missing data is dropped, never imputed. A newest week of 0 makes Groundhog
  abstain unless a per-state zero-anchor choice is made.
- Holiday weeks: the hub often skips archiving a vintage; backdated runs then
  need the nearest earlier vintage. There is no holiday calendar in FluBNF.
- Revisions: the newest NHSN weeks move; compare Wednesday preliminary with
  Friday official when a state jumps.
- The hub clone must be its own git repository or updates are refused.
- Plausibility flags are new; the FluSight team can override a flagged value
  if it is real. The validation's admissions share has moved this season
  (30%, then 0.1% from 2026-10-29, briefly 0.25% on 2026-11-04, 0.5% from
  2026-11-12). Output's file badge ("Above the hub's population limit", a
  warning while the round is open, a quiet mark once it has closed) and
  `scripts/sense_check.py` name each location over the share, read from the
  hub clone's `hub-config/validations.yml` when it has one, else FluBNF's
  copy (setup's sparse clone has no `hub-config`); the file keeps the
  location, as decided 2026-11-11.
- Timezone: the deadline is 11 PM Eastern and Arizona keeps no daylight
  saving time: that is 8 PM in Flagstaff while the East is on daylight time
  (through 2026-10-28 and from 2027-03-17), 9 PM from 2026-11-04 to
  2027-03-10.

## Decided for 2026-27, and what is still open

Decided by Ely on 2026-09-30 and 2026-10-01 (see
[team/submission.md](team/submission.md) and [team/model.md](team/model.md)):

- Scope: `wk inc flu hosp` only: quantiles, horizons 0 to 3, all 53
  locations. No ED-visit, peak, rate-change or horizon -1 rows; the knobs
  `output.horizon_minus1` and `output.rate_change_pmf` stay off.
- Both models are designated for that target alone
  (`designated_targets: ["wk inc flu hosp"]` in both cards).
- Both NAU_PyBNF cards are on the hub (cdcepi/FluSight-forecast-hub#3705,
  merged 2026-09-24), one version behind FluBNF's; bringing them up to date
  is not needed for 2026-10-07.
- Both models' weekly files pass CDC's validator (28 of 28 checks): the
  Groundhog on a real-time and a replay run, the Oracle SIHRS on a vintage
  run of 2026-01-10. `scripts/validate_submission.R` runs on the Mac Studio
  (hubValidations 2.1.1) on every Oracle SIHRS file before it goes to the
  hub (see [team/model.md](team/model.md)).
- The Retrospective scores the Liu-West filter alone beside the Oracle
  SIHRS, from each replay week's `oracle.json` (its US figure only for
  weeks stored since addendum A3); it is never submitted.
- From the 2026-10-07 round the Oracle SIHRS US row carries the Oracle
  step like the states (addendum A3, Ely 2026-10-01, PR #27). On the dry
  run (as of 2026-09-26) the US medians were 2,704 / 2,645 / 2,311 /
  1,872 before and are 2,786 / 3,189 / 3,542 / 3,858 with the step
  (`results.json`: 2,785.7 / 3,189.5 / 3,542.3 / 3,858.1). Detail in
  [ORACLE-SIHRS.md](ORACLE-SIHRS.md) section 5c and
  [team/model.md](team/model.md).

Decided by Ely on 2026-11-09: the public engine is the default, and the
private engine is the fallback for two rounds. The last round on the
private engine is 2026-11-07; the first on the public engine is
2026-11-14 (docs/MODEL-PROVENANCE.md, section 9).

Still open:

- Keep the Liu-West naming consistent in anything written for the team;
  the code's `pf` names stay, on both engines (decision 4). The Oracle SIHRS
  card on `dev` names the Liu-West filter (b41fc92); the hub's copy changes
  with the submission lane's cards pull request.
- Windows laptops: the launcher fixes (engine updates on open, the Start
  menu entry) are on `main` since 2026-09-30 (elyfmiller/flubnf PR #25);
  students should open FluBNF.bat once to pick them up.

## Contacts and sources

- flusight@cdc.gov (Rebecca Borchering, Sarabeth Mathis, Annabella Hines).
- CDC's 2025-26 evaluation (published 2026-09-30):
  https://www.cdc.gov/flu-forecasting/evaluation/2025-2026-report.html.
  Its scoring leaves out national forecasts (their scale) and Puerto Rico
  (data availability); the headline is the season's average relative WIS
  over the jurisdictions, national excluded, as in 2024-25, and the 75%
  rule counts over the weeks and jurisdictions that remain. The US row
  still counts in real time: the FluSight ensemble is the per-location
  median of the designated models, and its national forecast is the one
  CDC publishes.
- https://github.com/cdcepi/FluSight-forecast-hub (README.md,
  hub-config/tasks.json, model-output/README.md, model-metadata/README.md,
  target-data/README.md).
- FluBNF: [README](../README.md), [docs index](README.md),
  [ORACLE-SIHRS.md](ORACLE-SIHRS.md), [MISSING-DATA.md](MISSING-DATA.md),
  [ENGINE.md](ENGINE.md), [WINDOWS.md](WINDOWS.md),
  [model-metadata/README.md](../model-metadata/README.md),
  [scripts/README.md](../scripts/README.md), and [TEAM.md](TEAM.md) for who
  works on what.
