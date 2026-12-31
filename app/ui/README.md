# app/ui/: the console (FastAPI server, Jinja pages, static assets)

The console is one FastAPI app, rendered on the server from the Jinja templates in `templates/` (no build chain). `server.py` assembles it and is what uvicorn serves (`app.ui.server:app`, which `flubnf app` runs). Each nav tab's routes live in its own module in `routes/`, the custom-dataset routes in `datasets_ui.py`, and what two or more tabs share in the support modules beside `server.py`. This page lists the modules and the rules between them, then maps each route to its module, handler, template and caller.

## Modules

One line per module. "Imports" names the app/ui modules a module imports at top level: they form layers, from `state.py` (stdlib only) up to `server.py`, with no cycles.

| Module | Holds | Imports |
|---|---|---|
| **Assembly** | | |
| `server.py` | builds the app, in this order: `app` and the `/static` mount; the middleware (the same-host guard, then the sandbox engine guard, which wraps it, then the no-store header around both, then the slow-request log, outermost); the tab routers, in the order of the **Tabs** rows below; the `sandbox_storage` Jinja global; `datasets_ui.py`'s router, last, and the `dataset_upload_mb` global; then the startup warm thread (`_start_background_warm`: version probe, home template and outlook, latest vintage frame, report modules), started last. Its public names are `app`, `templates`, `VERSIONS` and `RUNNING_SHA` (`app/core/site_build.py` reads the last three there) | every module here |
| **Support** (`app/ui/`) | | |
| `state.py` | `REPO` and `UI_DIR`; the startup trace (`_trace`, on `FLUBNF_STARTUP_TRACE`); `ENGINES`; `_status` (flash, log, phase, the run claim), `_last_form`, `_engine_lock`, `_WARM_DONE`, `_sandbox_status`; `data_mod` (`app.core.data`, loaded on first use) | none (stdlib only) |
| `source.py` | which data the console shows, your own or the FluSight hub: the header's switch and tab links (`header`), the source and dataset last shown (`app/state/last_source.json`), and what a console opens on before either was shown (`default`: your own) | none |
| `versions.py` | the build SHA (`RUNNING_SHA`) and restart banner; component versions (`VERSIONS`, probed by `_warm_versions`); the engine versions a run records | none |
| `templating.py` | `templates`, the one Jinja env, with its globals and filters; model names and colors; the season month axis; the harmonic figure | `source`, `state`, `versions` |
| `shared.py` | the same-host (CSRF) guard; the cache headers (`_no_store`: `Cache-Control: no-store` on every response but `/static/`'s, `no-cache` on `/static/`'s with their ETag and 304s, a route's own header kept); request helpers (`_flash`, `_back`, `_phase`, `_console_elapsed`); the cached disk scans and their one invalidation hook; run labels, a run's outcome facts (`_outcome_chips`, `_outcome_items`), `_latest_results`; the readers of the sandbox's engine claim | `state` |
| `forms.py` | the model-settings (knob) form channel and field coercions; anchor dates (`resolve_anchor`) | `state` |
| `perflog.py` | the slow-request log (`app/state/logs/slow_requests.log`, middleware `slow_request_log` and `POST /api/perf`), and `append`, the rolling append both logs here use | none |
| `downloadlog.py` | the download log (`app/state/logs/downloads.log`): one line per file served as a download from a run (`/output/download`, the weekly report downloads): local time, route, run, size, sha256 prefix, path | `perflog` |
| `retro_seasons.py` | the retro roots (`RETRO_ROOT`, `RETRO_RESEAL`, `RETRO_SEAL`) and season claims; the season registry and status; completed weeks; live progress and ETA | `templating` |
| `retro_prep.py` | season results preparation (one finalize job per root); the relWIS figures' LRU (the parsed scores' LRU is `app/core/retro_store.scores_frame`, which `_SCORES_FRAMES` names here); week map cards, and their warm: once a job is done, every week's, newest first, until a forecast run, a Sandbox fit or experiment, or any season's replay starts; the removal mark (`_removing`): while a delete or a move holds a tree, no finalize starts on it and no cache is written into it (`_writing_into`), and the season page's APIs answer 503 with Retry-After | `state`, `shared`, `retro_seasons` |
| `pipeline.py` | the forecast pipeline `_run_all` (engines, submissions, scoring, weekly report, forecast archive); the OS sleep guard | `state`, `shared`, `forms`, `versions` |
| **Tabs** (`routes/`, each an APIRouter, included in this order) | | |
| `routes/shell.py` | no tab: the endpoints `base.html` itself uses (versions poller, favicon, busy guard) | support modules |
| `routes/home.py` | Home: the outlook and its cache, cold-start readiness (`home.html`); your data's Home (`home_own.html`) | support modules |
| `routes/data.py` | Data: the TTL-cached vintage readers, `_data_context` (also `datasets_ui.py`'s), hub pull, freshness (`data.html`) | support modules |
| `routes/storage.py` | Storage: the disk inventory, the ledger, delete, clear and reclaim (`runs.html`); on the runner computer's main console only, the students' experiments by folder, outside the total (`app/core/runner.py`) | support modules |
| `routes/forecast.py` | Forecast: POST `/run` and the builders of its spec, stop, the progress and series APIs, the run pages (`forecast.html`, `run.html`) | support modules, `routes/data.py`, `routes/output.py` |
| `routes/output.py` | Output: the forecasts by date with each model's file, the own-data exports, their download rules, the weekly report, served as stored or rebuilt, and the page's reload check (`output_stamp`) (`output.html`) | support modules |
| `routes/sandbox.py` | Sandbox (`sandbox.html`) and its experiments (`sandbox_experiment.html`: start, the compare page and its JSON, delete, and the scoring job each folder runs; in a student's folder on the runner computer Start queues for `app/core/runner.py` and the page shows the queue), with the sandbox engine guard (middleware) and the Storage panel's sandbox line (`sandbox_storage`) | support modules, `routes/data.py` |
| `routes/models.py` | Models (`model.html`) | support modules |
| `routes/methods.py` | Methods (`methods.html`) | support modules |
| `routes/retro.py` | Retrospective: the index and its APIs, the run controls and the season worker (`_retro_bg`), the season page with its playback, map swap and report APIs (`retro.html`, `retro_season.html`) | support modules |
| **Custom datasets** | | |
| `datasets_ui.py` | upload, browse, forecast and replay a dataset; an APIRouter included last. Data, Forecast and `/api/series` hand it `?source=<id>`, `/retro` `?dataset=<id>` | support modules, `routes/data.py`, `routes/storage.py` |
| `dataset_upload.py` | the upload box: capped form reading, file picking, kind and column mapping, the result box | `datasets_ui.py` |

## Rules between the modules

`app/tests/test_ui_layout.py` checks each of these.

- **One home per name.** Every object is defined in exactly one module. Containers, locks and events (`_status`, `_engine_lock`, `VERSIONS`, `templates`, ...) are changed in place, never rebound, so another module may import them by name (`from app.ui.state import _status`) and holds the same object.
- **A patched or rebound name is read through its owner.** `data_mod` rebinds itself on first use, and the tests patch the retro roots, `_known_seasons`, `_latest_results`, `_run_all`, `_sleep_guard` and others. Every module but the owner reads such a name as `owner.X` at call time (`state.data_mod`, `retro_seasons.RETRO_ROOT`, `pipeline._run_all`), never through a from-import, whose copy a patch would miss. The tests patch the owner, with `raising` left on: `monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp)`.
- **Imports point down the layers.** No module imports `server.py` or `datasets_ui.py` at top level: a tab that hands a request to `datasets_ui.py` imports it inside the function. No tab module imports another, except `routes/forecast.py`, which reads a run's vintage, files and report from `routes/data.py` and `routes/output.py`, and `routes/sandbox.py`, which takes `_wants_json` from `routes/data.py`. `server.py` imports with `from ... import x as x_routes` only: `import app.ui.x` would rebind its name `app` to the package.
- **No alias is shadowed.** No module alias is rebound in its file: `datasets_ui.py` imports `state` as `ui_state`, because its workers bind a local `state`.
- **Paths.** The support modules sit in `app/ui/` and compute their paths from `__file__`; the tab modules sit one directory deeper, so they use `state.REPO` and `state.UI_DIR` and never their own `__file__`.
- **Order.** The same-host guard is added first, the sandbox guard second, the no-store header third and the slow-request log last (Starlette puts the last one outermost). No two routes serve one concrete path with the same method, but the first route a path matches names the `Allow` header of a wrong-method request: so `routes/storage.py` is included before `routes/forecast.py` (POST `/runs/clear` before GET `/runs/{run_id}`), `routes/retro.py` keeps POST `/retro/stop` and `/retro/run` above GET `/retro/{season}`, and `datasets_ui.py` comes last. The warm thread starts at import, last, and only from `server.py`.
- **Annotations.** Every module has `from __future__ import annotations`, so FastAPI resolves a handler's `Request`, `Form` or `BackgroundTasks` from the module's globals: each module imports what its handlers name (`ruff check --select F821` flags a missing one).

## Routes by console tab

"Caller" is the template or script that fetches, posts or links to the route. `base.html` is the shell every page extends.

| Method | Path | Module | Handler | Template | Caller |
|---|---|---|---|---|---|
| **Home** | | | | | |
| GET | `/` | `routes/home.py` | `home` (the source last shown; `?tab=own` or `?tab=hub` names one) | `home.html`, `home_own.html` | nav; the header's switch |
| GET | `/api/outlook-ready` | `routes/home.py` | `api_outlook_ready` | | `home.html` poll |
| **Data** | | | | | |
| GET | `/data` | `routes/data.py` | `data_page` (the FluSight hub; `?tab=own` your data on the dataset last opened, `?source=<dataset>` on that one, `?update=<dataset>` the upload box with its name: `datasets_ui.data_context`) | `data.html` | nav; `data.html` vintage form |
| POST | `/data/datasets/check` | `datasets_ui.py` | `check` | JSON: the result box's HTML (`_dataset_check.html`), the inferred kind, the targets | `static/dataset_upload.js` |
| POST | `/data/datasets` | `datasets_ui.py` | `upload` | `data.html` (problems) or redirect to Data, Forecast or Retrospective (`next`) | `_dataset_upload.html` form (Data, Forecast, Retrospective) |
| POST | `/data/datasets/{id}/delete` | `datasets_ui.py` | `delete` | redirect | `_datasets_card.html` form |
| POST | `/data/pull` | `routes/data.py` | `data_pull` | redirect | `data.html` form |
| POST | `/freshness` | `routes/data.py` | `freshness` | `data.html` | `data.html` form |
| **Forecast** | | | | | |
| GET | `/forecast` | `routes/forecast.py` | `forecast_page` (`?tab=own`, `?source=<dataset>`: `datasets_ui.forecast_page`) | `forecast.html` | nav |
| POST | `/run/dataset` | `datasets_ui.py` | `run_dataset` | redirect | `forecast.html` `#fcform` with a dataset |
| POST | `/run` | `routes/forecast.py` | `run_models` (only the Forecast form's own post writes the remembered form; the others post `origin`, one of `RUN_ORIGINS`; any other origin is refused) | redirect | `forecast.html` `#fcform`, `model.html` form, `research_run.html` |
| POST | `/forecast/preset` | `routes/forecast.py` | `save_preset` (the form's locations and model settings into `core/preset.py`; no run, archive or ledger row changes) | redirect | `_model_settings.html` "Save as FluSight preset" |
| POST | `/run/stop` | `routes/forecast.py` | `run_stop` | redirect | `forecast.html` form, `base.html` guard modal |
| GET | `/api/progress` | `routes/forecast.py` | `api_progress` | | `forecast.html` progress poll |
| GET | `/api/series` | `routes/forecast.py` | `api_series` (`source=<dataset>`: `datasets_ui.api_series`) | | `forecast.html`, `model.html` charts |
| GET | `/api/forecast/week-info` | `routes/forecast.py` | `api_week_info` (the anchor week's round, its window and close) | | `forecast.html` round row |
| POST | `/api/forecast/settings-digest` | `routes/forecast.py` | `api_settings_digest` (read-only: the settings digest a Run of the posted form records) | JSON | `static/forecast_form.js` digest line |
| GET | `/runs/{run_id}` | `routes/forecast.py` | `run_page` | `run.html` | links in `forecast.html`, `runs.html` |
| GET | `/runs/{run_id}/report` | `routes/forecast.py` | `run_report` (a run id's shape only, else the 404 notice) | the run's `report.html` | `forecast.html`, `run.html`, `output.html` (the latest report, by its run) |
| GET | `/runs/{run_id}/report/download` | `routes/forecast.py` | `run_report_download` (as `run_report`) | | `run.html`, `output.html` |
| POST | `/runs/{run_id}/rerun` | `routes/forecast.py` | `run_rerun` | | `forecast.html`, `run.html` forms |
| **Output** | | | | | |
| GET | `/output` | `routes/output.py` | `output_page` (the FluSight files; `?tab=own` your data's) | `output.html` | nav |
| GET | `/api/output/stamp` | `routes/output.py` | `api_output_stamp` (`output_stamp`: the newest run with a `results.json`, and whether a run is on) | | `output.html` reload check |
| GET | `/output/download` | `routes/output.py` | `output_download` | file | `output.html`, `run.html`, `_dataset_run.html` |
| POST | `/runs/{run_id}/hub-names` | `routes/output.py` | `run_hub_names` (the team, models and target a hub knows an own-data run's files by: `app/core/hub_export.py`) | redirect | `_dataset_run.html` Files for a hub |
| GET | `/runs/{run_id}/hub-files` | `routes/output.py` | `run_hub_files` (the run's exports under those names, one zip) | file | `_dataset_run.html`, `output.html` (your data) |
| POST | `/output/reveal` | `routes/output.py` | `output_reveal` | redirect | `output.html` form, `retro_season.html` fetch |
| GET | `/output/report` | `routes/output.py` | `output_report` (no date: the newest run's) | weekly report | `output.html` date picker; Home's Weekly report button (`home.html`) and map link (`home.py` MAP_LINK) |
| GET | `/output/report/download` | `routes/output.py` | `output_report_download` (no date: as `output_report`) | | `output.html` date picker |
| **Retrospective** | | | | | |
| GET | `/retro` | `routes/retro.py` | `retro_index` (the FluSight hub, or your data: `?tab=own` opens the dataset last opened, `?dataset=<id>` that one) | `retro.html` | nav; the upload box's "Replay this" |
| POST | `/retro/run` | `routes/retro.py` | `retro_run` | redirect | `retro.html` start and resume forms |
| POST | `/retro/stop` | `routes/retro.py` | `retro_stop` | redirect | `base.html` guard modal |
| POST | `/retro/{season}/stop`, `/pause`, `/resume` | `routes/retro.py` | `retro_season_stop`, `_pause`, `_resume` | | `retro.html`, `retro_season.html` forms |
| POST | `/retro/{season}/archive/{stamp}/delete` | `routes/retro.py` | `retro_archive_delete` | | `retro.html` form |
| GET | `/api/retro/progress` | `routes/retro.py` | `api_retro_progress` | | `static/retro_progress.js` |
| GET | `/api/retro/startover` | `routes/retro.py` | `api_retro_startover` | | `base.html` start-over modal |
| GET | `/retro/{season}` | `routes/retro.py` | `retro_results` | `retro_season.html` | `retro.html` links |
| GET | `/api/retro/{season}/results_status` | `routes/retro.py` | `api_retro_results_status` | | `retro_season.html` preparing poll |
| GET | `/api/retro/{season}/playback/{asof}` | `routes/retro.py` | `api_retro_playback` | | `retro_season.html` player host (`static/player.js`) |
| GET | `/api/retro/{season}/mapswap/{asof}` | `routes/retro.py` | `api_retro_mapswap` | | `retro_season.html` map swap |
| GET | `/retro/{season}/report` | `routes/retro.py` | `retro_season_report` | file (`app/core/report_season.py`) | `retro_season.html` download link |
| GET | `/api/retro/{season}/report_path` | `routes/retro.py` | `api_retro_report_path` | | `retro_season.html` reveal button |
| POST | `/retro/dataset/run` | `datasets_ui.py` | `replay_start` | redirect | `_dataset_replay.html` form |
| GET | `/retro/dataset/{id}/{stamp}` | `datasets_ui.py` | `replay_page` | `retro_dataset.html` | `_dataset_replay.html` links |
| POST | `/retro/dataset/{id}/{stamp}/stop` | `datasets_ui.py` | `replay_stop` | redirect | `retro_dataset.html` form |
| **Storage** | | | | | |
| GET | `/storage` | `routes/storage.py` | `runs_page` | `runs.html` | nav, every "Open Storage" |
| GET | `/runs` | `routes/storage.py` | `runs_alias` | redirect to `/storage` | older pages and bookmarks |
| GET | `/api/storage/reclaim` | `routes/storage.py` | `api_storage_reclaim` | | `runs.html` fetch |
| POST | `/storage/reclaim` | `routes/storage.py` | `storage_reclaim` | | `runs.html` `#reclaim-form` |
| POST | `/storage/delete` (`kind=experiment`, `ident=<name>/<id>`: a student experiment, on the runner computer's main console only) | `routes/storage.py` | `storage_delete` | | `runs.html` forms |
| POST | `/storage/clear-workroots` | `routes/storage.py` | `storage_clear_workroots` | | `runs.html` `#clear-workroots` |
| POST | `/storage/datasets/{id}/delete` | `datasets_ui.py` | `storage_delete` (the dataset, its replays and its runs' workroots; the name confirms) | redirect | `runs.html` Your datasets forms |
| POST | `/runs/clear` | `routes/storage.py` | `runs_clear` | | `runs.html` `#clear-ledger` |
| **Models** | | | | | |
| GET | `/models` | `routes/models.py` | `models_page` (calls `model_page`) | `model.html` | nav |
| GET | `/model/{name}` | `routes/models.py` | `model_page` | `model.html` | `methods.html` links; `pf2s` is research only |
| **Methods** | | | | | |
| GET | `/methods` | `routes/methods.py` | `methods_page` | `methods.html` | nav |
| **Sandbox** | | | | | |
| GET | `/sandbox` (`?model=`, `?run=`, `?dataset=`, `?compare=`) | `routes/sandbox.py` | `sandbox_page` | `sandbox.html` (gallery, or one model's workbench) | nav |
| POST | `/sandbox/new` (`start=skeleton\|example:<n>\|copy:<m>\|shipped:sihrs\|shipped:dataset:<id>\|template:sihrs`), `/sandbox/add-example` (alias) | `routes/sandbox.py` | `sandbox_new`, `sandbox_add_example` | redirect | `sandbox.html` forms |
| POST | `/sandbox/models/{name}/save`, `/run` (save, then run), `/register` (save, then register for replays; the exact name only), `/delete` | `routes/sandbox.py` | `sandbox_save`, `sandbox_model_run`, `sandbox_register`, `sandbox_delete_model` | redirect | `sandbox.html` workbench form (Register: Check's Ready for replays line, `static/sandbox.js`) |
| POST | `/sandbox/models/{name}/fill-data`, `/upload-data` (multipart, size-capped) | `routes/sandbox.py` | `sandbox_fill_data`, `sandbox_upload_data` | redirect | `sandbox_data.html` (`formaction`) |
| POST | `/sandbox/run` (alias) | `routes/sandbox.py` | `sandbox_run` | redirect | scripts |
| POST | `/sandbox/runs/{run_id}/stop`, `/delete`; `/sandbox/stop` (`experiment=`: an experiment's Stop; in a student's folder on the runner computer it takes a queued one out of the queue) | `routes/sandbox.py` | `sandbox_run_stop`, `sandbox_delete_run`, `sandbox_stop` | redirect (`experiment=` with `Accept: application/json`: JSON) | results card; the guard modal; `sandbox_experiment.html` |
| POST | `/sandbox/runs/{run_id}/oracle` (the Oracle step on an unedited Oracle SIHRS start; sandbox only) | `routes/sandbox.py` | `sandbox_run_oracle` | redirect | results card |
| GET | `/sandbox/models/{name}/download`, `/sandbox/runs/{run_id}/download` (localhost Host only) | `routes/sandbox.py` | `sandbox_model_download`, `sandbox_run_download` | zip | workbench |
| POST | `/api/sandbox/models/{name}/check` | `routes/sandbox.py` | `api_sandbox_check` | JSON | `static/sandbox.js` |
| GET | `/api/sandbox/models/{name}/contactmap`, `/network` | `routes/sandbox.py` | `api_sandbox_contactmap`, `api_sandbox_network` | | `sandbox_views.html` (drawn by `static/model-views.js`; cached by the model text) |
| GET | `/api/sandbox/runs/{run_id}` | `routes/sandbox.py` | `api_sandbox_run` | | `static/sandbox.js` poll |
| POST | `/sandbox/experiments` (`model`, `season`, `size`, `oracle`: the four choices, no other field; in a student's folder on the runner computer it queues, and the JSON adds `queued`) | `routes/sandbox.py` | `sandbox_experiment_start` | redirect, or JSON with `Accept: application/json` | `sandbox.html` Experiments card; Resume on `sandbox_experiment.html` |
| GET | `/sandbox/experiments/{eid}` | `routes/sandbox.py` | `sandbox_experiment_page` | `sandbox_experiment.html` | the Experiments card's list |
| GET | `/api/sandbox/experiments/{eid}` (`queued`: its place in the runner's queue, or null) | `routes/sandbox.py` | `api_sandbox_experiment` | | `static/sandbox.js` poll; scripts |
| POST | `/sandbox/experiments/{eid}/delete` (`confirm=<eid>`) | `routes/sandbox.py` | `sandbox_experiment_delete` | redirect, or JSON | `sandbox_experiment.html` |
| **Shell** (no tab: the endpoints `base.html` itself uses) | | | | | |
| GET | `/api/versions` | `routes/shell.py` | `api_versions` | | `base.html` versions poller |
| GET | `/favicon.ico` | `routes/shell.py` | `favicon` | | `base.html` |
| GET | `/api/busy` | `routes/shell.py` | `api_busy` | | `base.html` guard modal |

## Partials and macros (not pages)

| Template | Included by |
|---|---|
| `base.html` | extended by every page: nav, the Display menu (text size, theme, a11y modes, zoom; see **Display settings**), guard and start-over modals |
| `diagrams.html` | imported as `dg` by `home.html`, `methods.html`, `model.html`, and `app/core/site_build.py` |
| `research_run.html` | `base.html`, only on `/model/pf2s` (`research_panel`) |
| `sandbox_views.html` | `sandbox.html`; loads `static/model-views.js` and `.css` |
| `sandbox_data.html` | `sandbox.html`, inside the editor's save form |
| `_datasets_card.html` | `data.html` (Your datasets: the upload box and the list) |
| `_dataset_upload.html` | the upload box: `_datasets_card.html`, `forecast.html`, `_dataset_replay.html`; loads `static/dataset_upload.js` |
| `_dataset_check.html` | the upload box's result (problems, column mapping, preview): `_dataset_upload.html`, and `datasets_ui.render_check` for `/data/datasets/check` |
| `_dataset_run.html` | `run.html`, for a run on a custom dataset (fans, export files) |
| `_dataset_replay.html` | `retro.html` (your data's view: the upload box, or a dataset's replay settings and its replays); loads `static/dataset_replay.js` |
| `_model_settings.html` | the Model settings panel: `forecast.html`, `retro.html`, and `_dataset_replay.html` (your data's view: `datasets_ui.dataset_panel`, ids prefixed `dsr-`); loads `static/model_settings.js` |
| `_tips.html` | macros for the "?" tips, imported by most pages (`base.html` loads `static/tips.js`) |

Template names that differ from their tab: `runs.html` is Storage, `run.html` is one run's page, `model.html` is Models.

## Static (`static/`)

| File | Loaded by |
|---|---|
| `nau.css` | `base.html` (every page); its token blocks are embedded by `app/core/report_v2.py` and `report_season.py` |
| `player.js` | `retro_season.html`; inlined by `report_season.py`; its name and color maps are parsed by `templating.py` and the reports |
| `retro_progress.js` | `retro.html`, `retro_season.html` |
| `estimate.js` | `retro.html`, in both views (the Settings form's Oracle option prices the replay through `retro_progress.js` FluBNFRetroCost; your data's Replay time line through `dataset_replay.js`), and `forecast.html` (the Run row's time line, through `forecast_form.js`); the browser's copy of `app/core/estimates.py`, reading the `data-est-*` attributes `estimates.page_params()` puts on a run form |
| `forecast_form.js` | `forecast.html` (the form's two read-only lines, redone on every change of the form: the Run row's time line on the hub form, whose rule on the server is `routes/forecast.run_words`, and a dataset's line when the Groundhog has too little history for the anchor week) |
| `dataset_replay.js` | `_dataset_replay.html` (beside Replay: the Groundhog donor badge and the Replay time line, redone on every change of the form; `datasets_ui.donor_line` and `replay_estimate` are the same rules on the server) |
| `plotly.min.js` | `data.html`, `forecast.html`, `model.html`, `retro_season.html`, `retro_dataset.html`, `run.html` (dataset runs), `sandbox.html` |
| `dataset-template-hubverse.csv` | `_dataset_upload.html` download link (the same weeks and numbers as a hub's `target-data/time-series.csv` holds them) |
| `dataset-template.csv` | `_dataset_upload.html` download link (FluBNF's synthetic grouped-CSV template: three groups, Overall the sum, with populations) |
| `dataset_upload.js` | `_dataset_upload.html` (drop or choose one file, several or a folder of snapshots, check at once, recheck on kind/target/column changes) |
| `model_settings.js` | `_model_settings.html` (every panel on the page, each set up once: badge, each group's count of changed rows, engine and kind filters, reset, the override's reason, a refused value inside a closed fold, the panel brought into view when opened at the window's foot); the server draws the first paint by the same rule for a changed row (`knobs.mark_changed`) |
| `bngl-editor.js`, `bngl-editor.css`, `sandbox.js` | `sandbox.html`; `sandbox.js` also `sandbox_experiment.html` |
| `model-views.js`, `model-views.css` | `sandbox_views.html` |
| `brand/`, `fonts/` | `base.html`, `home.html`, `/favicon.ico` (icons); `base.html` (DM Sans) |
| `brand/logos.css`, `brand/themes/` | `base.html`: the header mark per theme (see **Display settings**) |

## Display settings

The header's Display menu (`base.html`) holds four sections: **Text size**, **Theme**, **Accessibility** and **Zoom** (the native window only). Each is a heading with its "?"; every control is a native one, so it works by keyboard and screen reader, and Escape, a click outside or Tab past the last control closes the menu. A script at the top of `base.html` applies the stored choices before the first paint, so a page never flashes the wrong look. The choices live in the window's `localStorage`: `theme`, `contrast` (`high` or `normal`), `vision` (`cvd` or `normal`), `fontsize` and `zoom`.

**Text size** is a slider from 80% to 160% of the standard size in 5% steps (the root font size; every size in the console is in `rem`, `em` or the `--fs-*` tokens). The small and large A are step buttons, Reset returns to 100%. `fontsize` is stored as a number; the old three-step values (`s`, `m`, `l`) read as 87.5, 100 and 115 and are rewritten as numbers. The page dispatches `fontsizechange` once the slider rests, and the charts redraw on it.

**Themes.** Eight, in the menu's order: on light grounds Light (the default), Paper, GitHub Light and Solarized Light; on dark grounds Dim, Dark, Nord and Dracula. Light, Paper, Dim and Dark carry the PyBNF brand; the other four take their colors from the code-editor palettes credited (with their MIT licenses) above their blocks in `nau.css`. A theme is one token block, `[data-theme="<id>"]{...}`, in `static/nau.css`, where every token is a literal color; the light block is also `:root`. The list of themes lives once in `base.html` (`THEMES`: the first-paint check and the picker render from it). Adding a theme is a token block in `nau.css`, a line in `static/brand/logos.css` and an entry in `THEMES`; `app/tests/test_display_themes.py` holds the three equal and measures the new block.

What a rule, a chart or a map reaches for:

| Tokens | Meaning |
|---|---|
| `--ink`, `--mut`, `--bg`, `--card`, `--line`, `--field-line` | text, muted text, the page ground, a raised card, a rule, a field's boundary (3:1 on both grounds) |
| `--ok`, `--warn`, `--bad` | status: good, a warning, a problem (words, badges, alerts, values that judge) |
| `--season-1` .. `--season-6` | chart series, one per line or bar, in order |
| `--cat-large-decrease` .. `--cat-large-increase`, `--map-nodata` | the outlook map's scale |
| `--gold`, `--gold-bright`, `--accent-ink`, `--slate` | links and the highlighted series; a primary fill; the accent as text or a boundary; the data accent |
| `--btn-ink`, `--on-accent`, `--on-bad` | outline buttons; the text on a primary fill and on a `--bad` fill |
| `--scheme` | `light` or `dark`, for native controls (`color-scheme`) |

The shared controls (buttons, link buttons, the "?") read tokens that each theme sets, so a control that looks different on dark grounds needs no rule per theme. Style with the tokens, never a theme selector.

**Accessibility modes** compose with every theme. High contrast (`data-contrast="high"`, on by itself when the system asks for more contrast) remaps text, boundaries and the status colors onto each theme's `-hc` literals. Color-blind safe colors (`data-vision="cvd"`) moves the status triad, the series and the map scale together onto each theme's `-cvd` literals, based on the Okabe and Ito palette: good in blue, warnings in gold or yellow, problems in a deep red or vermillion, the map from blue to red through orange; the series take the safe set in the order that keeps neighbours apart. `app/tests/test_display_themes.py` measures every theme in all four combinations (text 4.5:1, 7:1 with high contrast; boundaries and series 3:1) and simulates deuteranopia and protanopia (Machado, Oliveira and Fernandes 2009; Vienot 1999) on the status colors, the series and the map. A status never rests on color alone: a badge in a state's color (a warning, a failure, work under way) carries an icon and a word, a quiet badge is a muted word in no state's color, and an alert carries an icon and a word.

**The header mark per theme.** The mark is `--logo`, set once per theme in `static/brand/logos.css` and drawn by `base.html`'s brand link and by the theme previews in the menu. Light, Paper, Dim and Dark use the brand kit's `brand/pybnf_icon.svg`; GitHub Light, Solarized Light, Nord and Dracula use a recolor of it in their palettes, `brand/themes/<theme>.svg`. To use a brand-kit variant for a theme, put the file at `static/brand/themes/<theme>.svg` (a square SVG or PNG of 512 px or more) and point that theme's line in `logos.css` at it. The line lives there, not in `nau.css`, because the reports embed `nau.css`'s token blocks. The favicon (`brand/favicon.ico`, `brand/favicon-32.png`) and the app icon (`FluBNF.app`) stay the brand kit's own in every theme.
