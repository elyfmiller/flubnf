# app/core/: the console's back end

One line per module, with the role tag its docstring opens with and its main callers (`server` is the console, `app/ui/`: its modules are listed in [app/ui/README.md](../ui/README.md)).

## Engines (`engines/`)

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `engines/pf.py` | SHIPPED | the Oracle SIHRS filter: writes `pf.conf`, runs the engine, sharded; engine preflight; a model named by reference (`spec.extra["model"]`: a shipped name, or a library version through `library.resolve` and `replay_conf`). On the public engine, the default, the cells run through `engines/lwf.py`; `fit_type=pf` runs in the private engine's venv only with `FLUBNF_ENGINE=private`, the fallback. The console's `pf.*` names stay on both ([docs/ENGINE.md](../../docs/ENGINE.md#the-public-engine-the-default)) | `retro`, `sandbox`, server, `flubnf/cli.py`, `flubnf/doctor.py` |
| `engines/lwf.py` | SHIPPED | the public engine, the default: lanl/PyBNF's `job_type = lwf` (the Liu-West filter) from the venv `engine-requirements.txt` pins. Translates each cell `pf.prepare` wrote into an lwf conf (the `pf.*` names mapped), runs one PyBNF process per cell, reads `Results/LWF` back; a key with no lwf counterpart is refused for that cell, never dropped | `engines/pf.py`, `retro`, `sandbox`, `experiments`, `engine_build`, server, `flubnf/doctor.py` |
| `engines/analogue.py` | SHIPPED | the Groundhog: `flubnf.analogue` with the committed FluSurv-NET bank spliced in (`SHIPPED_AUX`) | `retro`, `groundhog`, server |

## Storage and replay

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `retro.py` | PRODUCTION | season replay engine: calendar, sample store, run record, fit-level runner, scoring, finalize, archives; an experiment's frozen weeks (`run_season(weeks=)`) | server Retrospective tab, `flubnf retro`, `experiments` |
| `retro_store.py` | PRODUCTION | the replay samples store and quantile sidecars (re-exported by `retro`); the shared, locked LRU of parsed scores.json frames (`scores_frame`); `write_json_text`, the one-encode record writer; `writing_into`, around every cache write into a season tree: nothing is written into a tree the console's delete or move holds (`app/ui/retro_prep._writing_into`), and a writer with nothing to give without its write (the season report, the national aggregate) raises `TreeBusy` | `retro`, `playback`, `report_season`, `us_national`, `replay_bundle`, `oracle`, `app/ui/retro_prep`, `app/ui/season_export` |
| `retro_settings.py` | PRODUCTION | engine presets, floor record values, the resume-mismatch rules and the settings summary (re-exported by `retro`) | `retro`, server Retrospective tab |
| `retro_archive.py` | PRODUCTION | archived runs: stamps, archive folders, sizes, delete (re-exported by `retro`) | `retro`, server Retrospective and Storage tabs |
| `runs.py` | PRODUCTION | run ledger and each run's close record (`close.json`, its row's copy), workroot leasing, seeds, run-display helpers | server, engines, `retro` |
| `run_label.py` | PRODUCTION | one name for a run on every page, and in the weekly report with the year rule taken against the run's as-of: "Data through Nov 21 · forecasts for weeks ending Nov 28 to Dec 19", and for a hub run its round ("FluSight round 2026-11-28"); the data-through week from the run's record, else its stored series, else its as-of, and the newest week its forecasts use when that is earlier ("Data through Nov 14 (file through Nov 21)") | `report_v2`, server (`app/ui/shared._run_name`) |
| `engine_build.py` | PRODUCTION | which PyBNF build the engine is: the public engine's from pip's record of its wheel, compared with the lock; the private engine's from its folder (git or an archive's `VERSION`), compared with `PRODUCTION_ENGINE_COMMIT`, the fallback's pin; the warning and its fix text | `app/ui/versions.py`, `flubnf/doctor.py`, runs, `retro` |
| `engine_update.py` | PRODUCTION | keeps the private engine's checkout, the fallback, at its pin: a clean checkout on its branch is fast-forwarded to it, else leaves it and keeps the reason (`app/state/engine_update.json`) | `flubnf engine-update` (both launchers, every open), `app/ui/versions.py`, `flubnf/doctor.py` |
| `knobs.py` | REGISTRY | every model tunable: shipped value read from its constant, bounds, members affected, card phrase; parse, digest, label (not read at run time yet) | `flubnf knobs` |
| `data.py` | PRODUCTION | vintage registry and hub freshness | server Data tab, `retro`, `scoring`, engines |
| `datasets/` | RESEARCH | custom target data (grouped or hubverse CSV, or a folder of snapshot files, one per as_of): the one lenient reader (separators, encodings, header aliases and column mapping, any one weekday to Saturday; ambiguity refused), validate, store under `app/state/datasets/`, FluSight-shaped locations and vintage CSVs; `from_spec` for the engines. A package: `report` (problems), `parsing`, `reading` (`validate`), `checks`, `store` (`ingest`), `snapshots`, `dataset` (`Dataset`, `get`, `resolve`); `__init__` re-exports every public name | `flubnf dataset`, `app/ui/datasets_ui.py`, `sandbox.py` uploads, both engines |
| `hub_export.py` | RESEARCH | an own-data run's exports as a hub's files: one zip under the user's team and target, every forecast cell copied as text | `app/ui/routes/output.py`, `app/ui/datasets_ui.py` |
| `custom_run.py` | RESEARCH | one forecast on a custom dataset: Groundhog and SIHRS (Liu-West filter), hubverse exports under non-hub names, persistence-baseline scoring | `app/ui/datasets_ui.py` |
| `custom_retro.py` | RESEARCH | replay a week range on a custom dataset, stored under the dataset, with the Model settings knobs it was given recorded | `app/ui/datasets_ui.py` |
| `horizons.py` | PRODUCTION | canonical vs stored horizon translation | `retro`, engines, `playback`, server |
| `playback.py` | PRODUCTION | season-player payloads and their cache | server `/api/retro/...`, `report_season`, `site_build` |
| `reclaim.py` | PRODUCTION | storage-reclaim policy | server Storage tab, `retro` |
| `ensemble.py` | PRODUCTION | samples to the 23 quantiles (blends nothing, despite the name) | `retro`, `playback`, server |
| `proc.py` | PRODUCTION | reduced-priority subprocess helpers | `engines/pf.py`, retro runners |
| `estimates.py` | PRODUCTION | how long a run takes before it starts: the engine's cost model (`pf.cell_seconds`) over the weeks, ⌈fits/width⌉ waves a week (the width never above this computer's default, `pf.DEFAULT_SHARD_WIDTH`: `priced_width`), as a span (`sandbox.ETA_FIRST_SPAN` times the model before this computer has a ratio; its 1x end leaves out prepare, the Oracle step and the Groundhog) and in words (nothing for a figure too large to say); `page_params` gives a form's `data-est-*` attributes, which `static/estimate.js` reads to recompute in the browser | server Forecast, Retrospective and own-data Replay forms |
| `ttlcache.py` | PRODUCTION | short TTL cache for repeated filesystem scans | server |

## Scoring

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `scoring.py` | PRODUCTION | WIS, log-scale WIS and coverage per cell, and the scored-cell rule (FluSight's) | server, `retro`, `playback`, `site_build` |
| `relwis.py` | PRODUCTION | the two relWIS conventions and the convention note | server retro pages, `site_page`, `report_season` |
| `us_national.py` | PRODUCTION | US national resolution, labels, pooled-scope policy | every scoring surface |
| `categorical.py` | PRODUCTION | FluSight rate-change categories | `report`, server |
| `floor.py` | PRODUCTION | output floor on console-run samples and every stored replay week | server `pipeline._run_all`, `retro.run_week` |
| `completeness.py` | RESEARCH | reporting-completeness factors, reached only by research `spec.extra` keys | `engines/pf.py`, `engines/analogue.py` |

## Oracle step

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `oracle.py` | PRODUCTION | the Oracle step on the filter's samples (science in `flubnf/oracle*.py`) | `retro.run_week`, server `pipeline._run_all` |
| `oracle_text.py` | PAGE COPY | Oracle SIHRS sentences and record figures (Jinja global `oracle_text`) | server |
| `oracle_backfill.py` | VERIFICATION CLI ONLY | backfill a stored season into a new root, reproduce the screen | `flubnf oracle backfill` / `reproduce` |
| `submit.py` | PRODUCTION | hub submission CSVs and their validation; an invalid location is dropped, a file-level defect refuses the file | server `pipeline._run_all`, `oracle` |
| `coverage.py` | PRODUCTION | which locations a submission file covers and why the others are missing, from the run record | server Output and run pages |
| `submitted.py` | PRODUCTION | the submitted record (`app/state/submitted.json`): the files the hub's main branch holds under the two hub model ids, read with `git ls-tree` and `git cat-file` after Update data's fetch (the sparse clone is never widened; missing blobs are fetched by id), each matched block by block (location, target, horizon) against every stored run's file for its round; per round and file the path, blob, locations, horizons sent and the matching runs, and the runs that match every file; flags a round no run matches, one whose files match different runs, and one several runs match; `rank` for the archive rule and Output | server Update data (`routes/data._pull`), `pipeline.archive_submitted`, `archive_record`, Output page |
| `archive_record.py` | PRODUCTION | which run a forecast date's files come from: the archive's record and the rule of decision D12 (`held_reason`): a later run replaces the held one unless the held run is ahead on the first of these that differs: the hub's own files for the round match it (`submitted.rank`, once the hub holds a file for the round), it wrote a file, it is real-time, it covers the whole hub set (`scope_of`), it is complete (each file by itself, `file_complete` and `run_complete`), its files are for more models, it ran on the FluSight preset (`preset.marked`, as the run recorded at its start; while the hub holds no file for the round), its files carry the hub names; runs started in one second go by the ledger's order; whatever the run's model settings (a modified run's record says so, `modified_of`); a one-model run is never archived (`one_model`); `choose` picks Output's file per model by the same order, and `held_after` gives a week with no archive folder its run | server `pipeline._archive_run`, Output page, Storage |
| `preset.py` | PRODUCTION | the FluSight preset (`app/state/flusight_preset.json`): the locations and model settings this install sends, which the Forecast form opens on. Recorded at the first start of an install that holds files under `submit.HUB_IDS` (`ensure`, the settings of `FIRST`), else saved from the form (`save`, which keeps the ones before it); a run records at its start whether it is on it (`mark`, `on_preset` in its results.json), which a later preset never changes | server Forecast page, `pipeline._archive_run`, Output page |

## Reports

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `report_v2.py` | PRODUCTION | the weekly run report | server `pipeline._write_weekly_report`, `/runs/<id>/report`, `/output/report` |
| `report_grid.py` | PRODUCTION | the weekly report's "All locations" pages: a panel per location, both models, last season's same weeks; prints 3 by 5 per Letter page | `pipeline._write_weekly_report` (bundle v8 `grid`), `report_v2.build_report` |
| `report_season.py` | PRODUCTION | self-contained season HTML export | server `/retro/{season}/report` |
| `html_page.py` | PRODUCTION | what the page builders share: asset paths, the Plotly and chart scripts, `esc`, the embedded-JSON reader, theme tokens | `report_v2`, `report_season`, `site_page`, `site_build` |
| `usmap.py` | PRODUCTION | build-time US map | `report_v2`, server home outlook, `site_build` |
| `report.py` | LEGACY | v1 tile-grid report; kept for the categorical shims | server, `site_build` |
| `groundhog.py` | RESEARCH CLI ONLY | analogue-alone season replays with coverage and bootstrap | `flubnf groundhog retro` |

## Public site

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `site_build.py` | PUBLIC SITE | what the site says: harvests state into `site/` | `flubnf site build` |
| `site_page.py` | PUBLIC SITE | how the site looks: one page, three tabs | `site_build` |

See [docs/SITE.md](../../docs/SITE.md).

## Sandbox

| Module | Tag | Role | Main callers |
|---|---|---|---|
| `sandbox.py` | SANDBOX | user models through the PF engine in `sandbox/` (the production preflight, `check` without the engine, stop, delete, compare, zip downloads); examples from `flubnf/sandbox_examples/`; the Oracle SIHRS start (`from_shipped`, composed from `engines/pf.py` and `flubnf/sihrs_fit.py`) and the Oracle step on its runs (`oracle.apply_week`, inside the run folder); data from the hub, a `datasets.py` dataset or simulated from the model; the model at its written values in Check and a run's outcome in plain words (`fit_health`) | server `/sandbox` routes, `flubnf model`, `flubnf storage` |
| `sandbox_bngl.py`, `sandbox_check.py`, `sandbox_results.py`, `sandbox_data.py`, `sandbox_export.py` | SANDBOX | the sandbox by topic: the three files as text, Check, results and fit health, filling data.exp, compare and zips. `sandbox.py` keeps the runs and model folders and loads these on first use | `sandbox` |
| `contactmap.py` | SANDBOX | contact map and reaction network from BNG2.pl, as SVG and graph JSON | server `/api/sandbox/models/...` |
| `library.py` | SANDBOX | the model library: whether a Sandbox model is ready for replays (`validate`, placeholders kept), its replay normal form and sha256 fingerprint, `register` into `sandbox/library/<name>/<n>/` (written once, re-hashed on every `resolve`), `name@version` references and the shipped models composed from `engines/pf.py`; a version's cumulative output and priors written again for the engine (`replay_conf`) | `experiments`, `engines/pf.py`, `sandbox_check` (Ready for replays), `sandbox_data` (the fill), the Sandbox's Register route, `flubnf model` |
| `experiments.py` | SANDBOX | experiments: `experiment.json` (model and season; size and Oracle step defaulted), the derived id, the fingerprint, the size presets and their week rules, the shipped replay compared with (`reference`), `plan`, the replay itself (`replay`, into `sandbox/experiments/<id>/` through `retro.run_season`), `summary.json` (sums over the cells both sides scored), and on the runner a stored week made lean (`drop_samples`: its forecasting samples dropped once its quantiles are checked against them) | server `/sandbox/experiments` routes, `runner`, `flubnf experiment` |
| `runner.py` | SANDBOX | the runner on the students' Mac Studio (`flubnf runner`): one supervisor per computer works the queue of student experiments (`~/Students/<name>/sandbox/experiments/<id>/QUEUED`), first in, first out, one job at a time in a child process; the install check, the free-disk floor, estimates, per-job limits, lean weeks, tidy; `runner.json` for the consoles. Off the runner computer every function answers as if there were none | `flubnf runner`, `flubnf experiment`, `flubnf storage`, server `/sandbox/experiments` routes and Storage tab |
| `problem_codes.py` | REGISTRY | every problem code the student workspace says, its one tier (problem, warning, machine) and meaning; append-only, pinned by `app/tests/golden/problem_codes.json`; `finding`, `Refusal` | `sandbox_check` (Check's `codes`), `library`, `experiments`, server `/api/sandbox/models/.../check` |

`assets/states-albers-10m.json` is the US map geometry `usmap.py` draws.
