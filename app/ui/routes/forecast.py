"""Forecast (GET /forecast): the form, POST /run and the builders of its
spec, the stop button, the run pages and the forecast APIs.

POST /run (run_models) validates the form and the model settings, claims
the engine under _engine_lock and schedules pipeline._run_all. The run
pages (GET /runs/{id}, its report and download) read a run's files and
report through routes/output.py; POST /runs/{id}/rerun re-enters
run_models with the recorded spec. GET /api/series feeds the data panel,
GET /api/progress the progress bar. An APIRouter server.py includes after
storage's, so POST /runs/clear stays ahead of GET /runs/{run_id}.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core import runs as _runs
from app.core.runs import (Ledger, RunSpec, results_html, results_tip,
                           spec_settings, version_pairs)
from app.ui import pipeline, retro_seasons, shared, state, templating
from app.ui.forms import (_default_forecast_date, _gap_form, _int_field,
                          _knob_form, _knob_panel, _knob_raw, _knobs,
                          _refusal_words, _season_auto, _str_field,
                          resolve_anchor)
from app.ui.retro_seasons import _RETRO_ACTIVE, _season_status
from app.ui.routes import data as data_routes
from app.ui.routes import output as output_routes
from app.ui.shared import (_back, _console_elapsed, _flash,
                           _invalidate_scans, _run_label,
                           _sandbox_live_reason)
from app.ui.state import ENGINES, _engine_lock, _last_form, _status
from app.ui.templating import (_member_colors, _script_json, _season_colors,
                               templates)

router = APIRouter()

# Sections, in file order:
#   /forecast           RERUN_STATUSES, the Run row's time line (RUN_MODELS,
#                       GROUNDHOG_RUN_WORDS, run_words, _run_estimate),
#                       forecast_page
#   Data issues box     US_CHOICE, _source_sha, _data_issues_context,
#                       _data_choices, _location_list, _official_overlay,
#                       _fan_zero_rules
#   console controls    run_stop
#   run pages           run_page, _no_run_report, run_report,
#                       run_report_download, run_rerun
#   forecast APIs       api_series, api_week_info, api_progress, _abbreviations,
#                       _read_json, _location_progress
#   POST /run           _scope_label, _run_extra, _knob_run_parts, _spec_mode,
#                       _report_v2_retired, run_models


#: Statuses offered the one-click re-run. Console fits hold no checkpoint, so
#: it is a FRESH run with the recorded settings (never worded "resume").
RERUN_STATUSES = ("stopped", "error", "failed", "interrupted", "partial")

#: the Run row's time line names the models the form runs (run_words)
RUN_MODELS = {"all": " and ".join(_runs.HUB_MEMBER_NAMES.values()),
              **_runs.HUB_MEMBER_NAMES}
#: and with the Oracle step off, when the filter runs by its own name
RUN_MODELS_OFF = {k: v.replace(next(iter(_runs.HUB_MEMBER_NAMES.values())),
                               _runs.SIHRS_FILTER)
                  for k, v in RUN_MODELS.items()}
#: the Groundhog alone on the hub, said without a figure: the cost model
#: (app/core/estimates.py) prices fits only. Its donor search is a few
#: seconds or less for the 53 locations (UX review F1, F55), but a whole
#: run also reads the data, scores and writes the report, and no record
#: times that as one, so "about a minute", never "under a minute"
GROUNDHOG_RUN_WORDS = "about a minute"


#: what a browser's number box holds, and so posts: its text when that is
#: HTML's valid floating-point number, else blank (forecast_form.js
#: boxValue)
_HTML_FLOAT = r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"


def _whole_field(text, default):
    """A form value as the time line reads it (static/forecast_form.js
    whole): digits are their number, anything else (blank included) is
    `default`."""
    import re
    t = str(text if text is not None else "").strip()
    return int(t) if re.fullmatch(r"[0-9]+", t) else default


def run_words(engine: str, locations: int, replicates, particles,
              anchor: str, season_start: str = "", ratio=None,
              pf_state: str = "ready", oracle: str = "on") -> str:
    """The Run row's time line: the models, the locations and how long,
    "Oracle SIHRS and Groundhog, 53 locations: about 10 to 40 min"; with
    the Oracle step off (`oracle` "none") the filter goes by its own name.

    With the Liu-West filter: estimates.human of the span of `locations`
    x `replicates` fits (Independent Runs) of `particles` at `anchor`'s
    observed weeks from `season_start` (blank: August 1), at this
    computer's width (pf.shard_width); " here" when the span rests on
    this computer's recorded `ratio`. The Groundhog alone, or Both
    without the engine (`pf_state` "absent"), says GROUNDHOG_RUN_WORDS.
    "" for nothing to say: no location, no Independent Run, no usable
    date, a field the form lacks (None), or a model the engine cannot run
    here. static/forecast_form.js runWords is this rule in the page."""
    from app.core import estimates
    if engine not in RUN_MODELS or not locations or locations <= 0:
        return ""
    ready = pf_state == "ready"
    if engine == "pf" and not ready:
        return ""
    if engine == "all" and not ready and pf_state != "absent":
        return ""                 # a broken install fails Both at run time
    where = f"{locations} location{'' if locations == 1 else 's'}"
    if engine == "analogue" or not ready:
        return f"Groundhog, {where}: {GROUNDHOG_RUN_WORDS}"
    if replicates is None or particles is None:
        return ""
    try:
        n_obs = estimates.n_obs_for(anchor, season_start)
    except ValueError:
        return ""
    lo, hi = estimates.span(estimates.run_seconds(
        [n_obs], locations * replicates, particles), ratio)
    words = estimates.human(lo, hi)
    if not words:
        return ""
    models = RUN_MODELS_OFF if oracle == "none" else RUN_MODELS
    return f"{models[engine]}, {where}: {words}{' here' if ratio else ''}"


def _shown_engine(form: dict, pf_state: str) -> str:
    """The engine the Forecast tab's model select shows as it draws
    (forecast.html): the remembered one, or the first choice (Both) when
    that is unknown, or is the particle filter alone while the engine is
    not ready (that option is off)."""
    engine = form.get("engine")
    if engine not in ENGINES or (engine == "pf" and pf_state != "ready"):
        engine = "all"
    return engine


def _run_estimate(form: dict, all_locs: list, panel, anchor: str,
                  pf_state: str, us_checked: bool) -> dict:
    """The Run row's time line for the form as first shown (run_words),
    and what static/forecast_form.js needs to redo it on every change:
    the cost model's data-est-* attributes for the form
    (estimates.page_params at this computer's width), this computer's
    recorded pace (the Retrospective's: retro_seasons._own_cost_ratio),
    the count "all" stands for, the engine's state and the Groundhog's
    words. Display only: nothing here reaches a run."""
    from app.core import estimates
    ratio, _weeks = retro_seasons._own_cost_ratio()
    rows = {r["key"]: r for g in (panel or {}).get("groups", ())
            for r in g.get("rows", ())}

    def knob(key):
        # as the page's script reads the box (forecast_form.js knobWhole)
        # and the run's check reads what it posts (knobs._coerce): blank,
        # or a text a number box cannot hold, is the default; None, so no
        # line, for what the check refuses ("1e4", "2.5", "0"; review of
        # #93 at d160002b, finding 5)
        import re
        r = rows.get(key)
        if r is None:
            return None
        t = str(r.get("value") if r.get("value") is not None else "")
        if not re.fullmatch(_HTML_FLOAT, t):
            t = ""
        if not t:
            return _whole_field(r.get("default"), None)
        try:
            return int(_knobs._coerce(_knobs.BY_KEY[key], t, None))
        except _knobs.KnobError:
            return None
    locs = form.get("locations") or []
    n_all = len(all_locs) + 1 if all_locs else 53
    n = n_all if "all" in locs else (
        len({l for l in locs if l in all_locs}) + (1 if us_checked else 0))
    # as the select shows it
    engine = _shown_engine(form, pf_state)
    season = str((rows.get("run.season_start") or {}).get("value") or "")
    return {"est": estimates.page_params(None),
            "text": run_words(engine, n, knob("pf.replicates"),
                              knob("pf.particles"), anchor, season, ratio,
                              pf_state, form.get("oracle") or "on"),
            "models": RUN_MODELS, "models_off": RUN_MODELS_OFF,
            "ratio": ratio, "all": n_all, "pf": pf_state,
            "gh": GROUNDHOG_RUN_WORDS}


# === Forecast (/forecast) -> forecast.html ===
@router.get("/forecast", response_class=HTMLResponse)
def forecast_page(request: Request, source: str = "", tab: str = "",
                  settings: str = ""):
    # a custom dataset as the data source: opt-in per page (app/ui/datasets_ui.py).
    # tab=own opens the dataset last opened (source.pick), or with none
    # stored the way to the upload box; a dataset that cannot be opened
    # stays with your data too, said in a notice
    from app.ui import datasets_ui as _dsu, source as _source
    if source:
        ds = _dsu.get_dataset(source)
        why = _dsu.damaged(ds) if ds is not None else ""
        if ds is not None and not why:
            return _dsu.forecast_page(request, ds)
        _flash(why or "That dataset is not stored.", "warn")
    own_tab = tab == "own" or bool(source)
    if own_tab:
        first = _source.pick(i for i, _ in _dsu.choices())
        if first:
            return RedirectResponse(f"/forecast?source={first}",
                                    status_code=303)
    import pandas as pd
    from flubnf.settings import load_locations
    # a missing state list must be visible: without it runs cover all 52
    locations_error = ""
    try:
        _l = load_locations()
        all_locs = list(_l.location_name[(_l.location.str.len() == 2)
                                         & (_l.abbreviation != "US")])
    except Exception as e:
        all_locs = []
        locations_error = (f"State list unavailable ({type(e).__name__}); "
                           "runs will cover all 53 locations.")
    # the default run is the full hub submission: "all" is the 53, the 52
    # jurisdictions AND US national (US stays ticked with it, so a custom
    # pick starts with US in; the user unticks it to leave it out). The
    # form opens on this install's FluSight preset (app/core/preset), or
    # with settings=last on the newest run's settings; without a preset,
    # after a restart, the last form's non-date fields come back from
    # app/state/last_form.json (forecast_aids), dated the newest week
    from app.ui import forecast_aids as _fa
    # the live run, read once before the ledger: the Running card and the
    # Latest run card's status then agree, even when the run ends while
    # this page is built (its card's poll reloads the page)
    running = _status.get("running") or ""
    _fa.restore_last_form(_last_form, _default_forecast_date)
    form = _fa.opening_form(
        _last_form, _default_forecast_date,
        last_run=(_fa.last_run_values(Ledger().rows(1, hub_only=True))
                  if settings == "last" else None))
    # a refusal over the model settings opens the panel on this page only;
    # a later visit shows it as the user left it. The Oracle step a refused
    # run had off is shown off once, for the retry: a later visit has it on
    _last_form.pop("ms_refused", None)
    _last_form.pop("ms_lead", None)
    _last_form.pop("oracle", None)
    _fa.forget_typed(_last_form)
    # the fans draw the newest run, its settings modified or not (badged)
    # and whatever its week; Home and Output keep to the newest real-time one
    rid, res = shared._latest_results(newest=True)
    # data panel: latest-vintage series for the selected locations (visible
    # before any run); seeded with US national, the panel's default
    import json as _json
    from app.core import preset
    from app.core import us_national as _usn
    sel = [US_CHOICE] + [l for l in form["locations"]
                         if l != "all" and not _usn.is_us(l)]
    us_checked = any(_usn.is_us(l) or str(l).lower() == "all"
                     for l in form["locations"] or [])
    series = {}
    try:
        tdf = data_routes._vintage_frame(str(state.data_mod.newest_path()))
        n2f_ = dict(zip(_l.location_name, _l.location.str.zfill(2)))
        n2f_["US (national)"] = "US"
        for loc in sel[:8]:
            g = tdf[tdf.location == n2f_.get(loc, "")].sort_values("date")
            g = g[pd.to_numeric(g.value, errors="coerce").notna()]
            series[loc] = {"dates": [str(d)[:10] for d in g.date],
                           "values": [float(v) for v in g.value]}
    except Exception:
        pass
    fanq, fan_facts = {}, {}
    # fans: the latest STORED run's models (no session gate: they survive a
    # restart; the card title names the run's date)
    if res:
        from app.core.horizons import stored_models
        for mname, md in stored_models(res).items():
            good = {loc: qs for loc, qs in md.items()
                    if all(isinstance(v, dict) for v in qs.values())}
            if good:
                fanq[mname] = good
        # the shipped models only: a legacy run's retired blend is not drawn
        from app.core.report_v2 import toggle_models
        fanq = {m: fanq[m] for m in toggle_models(fanq)}
        # the 95% ranges from the run's own files (results.json keeps
        # 10% to 90%): the chart's overlay draws them
        from app.core.runs import APP_STATE as _state
        fanq = _fa.widen_fans(
            fanq, _fa.wide_levels(_state / "workroots" / rid if rid else ""),
            res.get("forecast_date", ""))
        # then the run's files, where they hold the location: after the
        # upper-tail cap and the rounding, as sent
        fanq, fan_facts = _fa.written_fans(fanq, rid,
                                           res.get("forecast_date", ""))
    # the FluSight hub's own forecasts for the same week (a vintage run's
    # comparison; none recorded = no toggle)
    official = _official_overlay(
        (res or {}).get("forecast_date", ""),
        sorted({l for qs in fanq.values() for l in qs}))
    # the hub view's latest-run card never shows a run on a custom dataset
    # (filtered in the query: many dataset runs never hide the hub's)
    ledger_rows = Ledger().rows(5, hub_only=True)
    from app.core.runs import APP_STATE
    for r in ledger_rows:
        r["label"] = _run_label(r["run_id"], r.get("spec", ""),
                                outcome=r.get("outcome"))
        # the run's name as the card shows it (tips.runname)
        r["name"] = shared._run_name(r["run_id"], r.get("spec", ""),
                                     r.get("outcome"))
        r["modified"] = _runs.is_modified(r.get("spec", ""))
        r["settings"] = spec_settings(r.get("spec", ""), r.get("outcome", ""),
                                      run_id=r["run_id"])
        r["files_deleted"] = output_routes._files_deleted(r["run_id"])
        # the latest-run card links the weekly report while its file is on
        # disk (Storage may have deleted the workroot), and a run that died
        # says why in its alert
        try:
            _o = _json.loads(r.get("outcome") or "{}")
            r["has_report"] = bool(_o.get("report")) and _runs.is_run_id(
                r["run_id"]) and (APP_STATE / "workroots" / r["run_id"]
                                  / "report.html").is_file()
            r["error"] = str(_o.get("error") or "")
        except Exception:
            r["has_report"], r["error"] = False, ""
        if r["status"] == "running" and not running.endswith(r["run_id"]):
            # a run that started after the read above is still running
            now = _status.get("running") or ""
            if now.endswith(r["run_id"]):
                running = now
            else:
                r["status"] = "interrupted"
    # archived Saturdays, newest first, for the form's picker (the native
    # date popup fails in some webviews); str() because the list is
    # serialised into the page and date objects would break the render
    try:
        vintage_dates = [str(v) for v in
                         reversed(state.data_mod.available_weeks())]
    except Exception:
        vintage_dates = []
    # the live file's newest week when the archive does not hold it yet: a
    # real-time run reads target-data directly (the anchor line says so)
    try:
        _vs = set(state.data_mod.vintages())
        live_only = next((v for v in vintage_dates[:1] if v not in _vs), "")
    except Exception:
        live_only = ""
    # ascending, as resolve_anchor reads it (the picker lists newest first);
    # the page shows the week as a labelled value (a "not archived" badge
    # while only the live file holds it), this sentence when there is none
    _anchor, _ = resolve_anchor(form.get("forecast_date", ""),
                                sorted(vintage_dates))
    anchor_note = (f"Anchor week: {_anchor}." if _anchor
                   else "No archived week on or before that date.")
    # the newest week's reporting, under the anchor line while the anchor
    # is that week (the Data tab's check, app/core/reported.py)
    from app.ui.routes.data import _newest_report
    # (with the settings the form shows: they move the week a state is
    # forecast from)
    newest_report = _newest_report(_box_settings(form))
    # the per-state choices for that week (the Data issues box)
    data_issues, data_issues_sha = _data_issues_context(newest_report, form)
    pf_state = pipeline._pf_engine_state()
    # the panel counts only what the page's script counts for the engine
    # the select shows
    knob_panel = _knob_panel("forecast", form, season_auto=_season_auto(
        form.get("forecast_date", ""), _anchor),
        engine=_shown_engine(form, pf_state))
    # the Run row's time line: display only, so a fault here leaves the
    # page without the line rather than without the page
    try:
        run_est = _run_estimate(form, all_locs, knob_panel, _anchor or "",
                                pf_state, us_checked)
    except Exception:
        run_est = None
    return templates.TemplateResponse(request, "forecast.html", {
        **_source.page(_source.OWN if own_tab else _source.HUB),
        "active": "Forecast", "engines": ENGINES, "status": _status,
        "ledger": ledger_rows, "all_locs": all_locs,
        "vintage_dates": vintage_dates, "anchor_note": anchor_note,
        "newest_report": newest_report, "anchor_week": _anchor or "",
        "data_issues": data_issues, "data_issues_sha": data_issues_sha,
        "data_confirm": _data_confirm(newest_report),
        "data_trims": _trims_mark(_box_settings(form)),
        "live_only": live_only, "live_running": running,
        # no hub clone: every run reads its data, so the page says so
        "hub_missing": state.data_mod.hub_missing(),
        # and the past weeks that ship with FluBNF, which still run
        "example_weeks": state.data_mod.example_weeks(),
        "default_date": _default_forecast_date(),
        "locations_error": locations_error, "form": form,
        # the particle-filter engine's state: without it the run refuses
        # Oracle SIHRS only, and Both runs the Groundhog alone (a broken
        # install fails Both at run time), which the form says
        "pf_state": pf_state,
        # the model rows: a broken install keeps the filter's tick, so its
        # run says what is broken; no engine turns it off
        "mr": _fa.member_rows(
            _shown_engine(form, pf_state), dataset=False,
            fits=pf_state != "absent", step=form.get("oracle") or "on",
            bank=_fa.panel_value(knob_panel, "groundhog.aux")),
        "preset_damaged": preset.damaged(),
        "preset_from": preset.origin(),
        # the page asked for the last run's settings: its link goes back
        "on_last_run": settings == "last" and preset.read() is not None,
        "us_choice": US_CHOICE, "us_checked": us_checked,
        "official_json": _script_json(official),
        "knob_panel": knob_panel,
        "run_est": run_est,
        "elapsed0": _console_elapsed(),
        "series_json": _script_json(series), "fanq_json": _script_json(fanq),
        # the chart's axis words, value kind, first location and drawing
        # order (forecast_aids.fan_chart)
        "fan_chart_json": _script_json(_fa.fan_chart(
            fanq, label=_fa.HUB_VALUE_LABEL, first_label=US_CHOICE,
            written=fan_facts)),
        # the fans' names, as the run that drew them ran its members
        "model_names_json": _script_json(shared._run_model_names(rid, res)),
        "member_colors_json": _script_json(_member_colors()),
        "season_colors_json": _script_json(_season_colors()),
        "run_obs_json": _script_json((res or {}).get("observed", {})),
        # the weeks each member set aside: the fan starts before them
        "run_aside_json": _script_json(shared._run_aside(rid)),
        "fc_date": (res or {}).get("forecast_date", ""),
        # display-only aids (app/ui/forecast_aids.py): the fans' run, the
        # next round, the location presets, the last run's values
        "aids": _fa.page_aids(ledger_rows, rid, all_locs, US_CHOICE,
                              _default_forecast_date()),
        "week_info": _fa.week_info(_anchor) if _anchor else {},
        "error_head": _fa.error_head,
        "dataset": None, "source_choices": _dsu.choices(), "own_tab": own_tab})


#: the national checkbox's value (the data panel's name for the series)
US_CHOICE = "US (national)"


# === The Data issues box (app/core/reported.py, app/core/missing.py) ===

#: the "All zero states:" select's labels, one per choice
_ALL_TEXT = {"abstain": "No forecast", "level": "Level", "extend": "Extend",
             "blend": "Blend", "set_aside": "Both from the week before",
             "omit": "Leave out"}


def _source_sha(week: str) -> str:
    """The sha256 of the file a real-time run anchored on `week` reads;
    "" when it cannot be read."""
    try:
        path, _kind = state.data_mod.observed_source(week, "realtime")
        return state.data_mod.file_sha256(path)
    except Exception:
        return ""


def _box_settings(form) -> dict:
    """The form's settings the Data issues box is judged with (by key:
    routes/data._newest_report): what the panel holds, the form's own
    fields standing in for a trim it does not."""
    f = form or {}
    knobs = f.get("knobs") if isinstance(f.get("knobs"), dict) else {}
    return {"run.weeks_to_drop": f.get("weeks_to_drop"),
            "run.drop_same_day": f.get("drop_same_day"), **knobs}


def _trims_mark(settings) -> str:
    """The two trims the newest week is judged with, as the page posts them
    back (gap._trims): "1|0" for one week to drop, the same-day week
    kept."""
    drop, same = data_routes.trims_of(settings)
    return f"{drop}|{int(same)}"


def _data_issues_context(rep, form) -> tuple:
    """(the Data issues box's context, the data file's sha256) for the
    Forecast form, or (None, "") when the newest week has no zero,
    collapsed, fallen or unreported state (the green line stays). Each row is
    preselected with its recommendation (reported.recommend); `form` (the
    last form) may hold data_choices = {week: {fips: choice}} to preselect
    instead."""
    if rep is None or not (rep.gaps or rep.fell):
        return None, ""
    from app.core import missing as MS
    from app.core import reported as _rep
    rows = _rep.box_rows(rep)
    prior = ((form or {}).get("data_choices") or {}).get(rep.week) or {}
    zero_opts = {v for r in rows if r["issue"] == "zero" for v, _ in r["options"]}
    all_options = [(c, _ALL_TEXT[c]) for c in MS.ZERO_CHOICES if c in zero_opts]
    return ({"week": rep.week, "rows": rows, "prior": prior,
             "all_options": all_options, "fell_fact": _rep.FELL_FACT},
            _source_sha(rep.week))


def _data_confirm(rep) -> dict | None:
    """What a run on the newest week asks the forecaster to confirm first
    (reported.Report.confirm), for the page: {"week", "words", "mark"}, the
    mark what its Run anyway box posts (gap._confirm); None for nothing."""
    words = rep.confirm if rep is not None else ""
    if not words:
        return None
    from app.core import target_file as _tf
    return {"week": rep.week, "words": words,
            "mark": _tf.mark(_source_sha(rep.week), rep.confirms)}


def _confirmed(forecast_date: str, newest, nd: dict, posted: str) -> tuple:
    """(the run's record of what was confirmed, or None; a refusal or "")
    for a run on the newest week; (None, "") on any other. `posted` is the
    Run anyway box's mark: one for another file or reason does not count,
    and the page the refusal returns to shows the box as it stands now."""
    if not newest or forecast_date != newest:
        return None, ""
    ask = _data_confirm(data_routes._newest_report(dict(nd)))
    if ask is None:
        return None, ""
    if posted != ask["mark"]:
        w = ask["words"]
        return None, (f"{w[0].lower() + w[1:]}. To go on, tick Run anyway "
                      "on the Forecast tab.")
    return {"week": ask["week"], "source_sha256": _source_sha(ask["week"]),
            "words": ask["words"], "mark": ask["mark"]}, ""


def _names_of(fips) -> list:
    """The hub's names of these location codes."""
    t = __import__("flubnf.settings", fromlist=["load_locations"]).load_locations()
    return [n for c, n in zip(t.location, t.location_name)
            if str(c).zfill(2) in fips]


def _data_choices(forecast_date: str, newest, engine: str, locs: list,
                  gap_fields: dict, nd: dict, prior=None) -> tuple:
    """The per-state choices of a run: (the data_choices record or None,
    the location list with the states left out removed, a refusal or "").

    `gap_fields` are the box's gap.<fips> values (gap._sha the file they
    were made on); `prior` a recorded data_choices (a re-run) whose states
    supply a choice where the form gives none; a state with neither takes
    the box's recommendation (reported.recommend), except a zero state
    under the run-wide rule (groundhog.zero_anchor), which the rule covers.
    Every listed state is recorded with its recommendation and whether it
    was followed, except one that only fell and is kept: the choice there
    is the run's own default. The real-time week only (v1): on an older
    week a prior record for that week passes through verbatim (the engines
    match its set-asides against the data) and the form's fields are
    ignored. Refuses when the data changed since the box was built, when
    the trims did (gap._trims) and a choice would rest on a week the page
    never showed or a state left out would come back, and when a choice is
    not one the state was offered; a recorded choice the run-wide setting
    now removes is dropped instead, so the setting covers the state (a
    re-run cannot choose again)."""
    from app.core import missing as MS
    from app.core import reported as _rep
    locs = list(locs)
    if not newest or forecast_date != newest:
        if isinstance(prior, dict) and prior.get("week") == forecast_date \
                and prior.get("states"):
            omitted = {l for l, st in prior["states"].items()
                       if str((st or {}).get("choice")) == "omit"}
            return prior, [l for l in locs if l not in omitted], ""
        return None, locs, ""
    gap_fields = dict(gap_fields or {})
    judged = gap_fields.pop("_trims", "")
    rep = data_routes._newest_report(dict(nd))
    if rep is None:
        return None, locs, ""
    omits = {f for f, c in gap_fields.items() if c == "omit"}
    if judged and judged != _trims_mark(nd) and (
            any(g.location in locs for g in rep.gaps)
            or any(g.location in locs
                   and gap_fields.get(g.fips, "keep") != "keep"
                   for g in rep.fell)
            or (omits and any(n in locs for n in _names_of(omits)))):
        return None, locs, (
            "Weeks to drop or Drop the same-day week changed since the tab "
            "loaded, which moves the week Data issues is judged on. The page "
            "now shows that week: check it and run again.")
    if not (rep.gaps or rep.fell):
        return None, locs, ""
    sha = _source_sha(rep.week)
    posted = gap_fields.pop("_sha", "")
    if posted and sha and posted != sha:
        return None, locs, (
            "the hub data changed since the tab loaded; reload it and "
            "choose again in Data issues.")
    prior_states = (prior or {}).get("states") if isinstance(prior, dict) else {}
    prior_states = prior_states if isinstance(prior_states, dict) else {}
    rows = {r["fips"]: r for r in _rep.box_rows(rep)}
    knob = MS.zero_anchor_of({"knobs": nd})
    rules = MS.rules_of({"knobs": nd})
    states = {}
    in_run = set(locs)
    for g in [*rep.gaps, *rep.fell]:
        if g.location not in in_run:
            continue
        r = rows[g.fips]
        offered = dict(r["options"])
        # a run-wide setting that counts the week as unreported moves both
        # models back a week (missing.tail_flags) whatever else is chosen:
        # only "Both from" and "Leave out" still apply (the box hides the
        # rest while the setting is on)
        ruled = [k for k in r["rules"] if k in rules]
        if ruled:
            offered = {c: t for c, t in offered.items()
                       if c in _rep.RULE_LEAVES}
        choice = gap_fields.get(g.fips)
        from_record = choice is None
        if from_record:
            choice = str((prior_states.get(g.location) or {}).get("choice")
                         or "")
        if choice and choice not in offered and ruled and from_record:
            # a re-run's recorded choice the run-wide setting now removes:
            # a re-run cannot choose again, so the setting covers the state
            # as it does a state with no choice (it keeps precedence)
            choice = ""
        if choice and choice not in offered:
            if ruled:
                k = _knobs.BY_KEY[ruled[0]]
                return None, locs, (
                    f"Data issues for {g.location}: "
                    f"{dict(r['options']).get(choice, choice)} does not "
                    f"apply while {k.label} is set to "
                    f"{_knobs.choice_word(k.key, 'missing')}; choose "
                    f"{' or '.join(offered.values())}.")
            return None, locs, (f"Data issues for {g.location}: '{choice}' "
                                f"is not one of {', '.join(offered)}.")
        if not choice:
            if ruled or (g.reason == "zero" and knob):
                continue             # the run-wide rule covers it
            choice = r["rec"]        # the box's preselection
        if g.reason == "fell" and choice == r["rec"]:
            continue                 # kept as reported, as with no box
        rec = "set_aside" if ruled else r["rec"]
        entry = {"issue": g.reason, "what": g.what(), "choice": choice,
                 "week": rep.week,
                 "reported": (r["aside"] if choice == "set_aside"
                              else r["reported"]),
                 "recommended": rec, "followed": choice == rec}
        if choice == "set_aside":
            aside = {w for w, _ in r["aside"]}
            before = [w for w, _ in r["reported"] if w not in aside]
            entry["from_week"] = before[-1] if before else ""
        elif choice in MS.ZERO_ANCHOR_RULES:
            # (the newest week the run uses: the trims' when one is on)
            entry["from_week"] = g.reported[-1][0]
        elif choice == "carry":
            # the week the engines' own walk forecasts from, as the box
            # offered it ("From 10-10"); "" when the walk found none, no
            # key when it failed
            if g.action != "unknown":
                entry["from_week"] = g.from_week or ""
        states[g.location] = entry
    omitted = {l for l, st in states.items() if st["choice"] == "omit"}
    kept = [l for l in locs if l not in omitted]
    if not states:
        return None, kept, ""
    return {"week": rep.week, "source_sha256": sha, "states": states}, kept, ""


def _location_list(locations: list) -> list:
    """The run's location names from the form's list: "all" is the hub's
    53 (the 52 jurisdictions and US national, fitted directly); a custom
    pick fits US only when it is ticked. A typed name (a model page's text
    field) takes the hub's spelling whatever its case, by name or two-letter
    code, once; a name the hub has no location for is refused (LookupError
    naming them), where it used to pass into the run and drop out unseen."""
    from app.core import us_national as _usn
    picked = _usn.state_names(locations)
    want_all = "all" in [l.lower() for l in picked]
    want_us = want_all or any(_usn.is_us(l) for l in locations)
    names, known = _hub_names()
    if want_all:
        locs_list = list(names)
    else:
        locs_list, unknown = [], []
        for l in picked:
            name = known.get(str(l).strip().casefold())
            if name is None:
                unknown.append(l)
            elif name not in locs_list:
                locs_list.append(name)
        if unknown:
            raise LookupError(", ".join(unknown))
    if want_us:
        # a re-run keeps its recorded spelling; the form's box becomes "US"
        spelled = ([l for l in locations if _usn.is_us(l)] or ["US"])[0]
        locs_list.append("US" if spelled == US_CHOICE else spelled)
    return locs_list


def _hub_names() -> tuple:
    """(the 52 jurisdictions' names, {a name or two-letter code, case
    folded: the hub's name}) from the hub's location table."""
    _l = __import__("flubnf.settings", fromlist=["load_locations"]).load_locations()
    _l = _l[(_l.location.str.len() == 2) & (_l.abbreviation != "US")]
    names = list(_l.location_name)
    known = {**{str(a).casefold(): n for a, n in zip(_l.abbreviation, names)},
             **{str(n).casefold(): n for n in names}}
    return names, known


def _form_locations(locations: list) -> list:
    """A run's location pick as the Forecast form's checklist holds it, for
    the remembered form: a model page's comma-separated text split, each
    name in the hub's spelling (one the hub has not stays as typed, for
    the model page to show back), US as the national box's value, and the
    52 with US (a re-run posts them by name) as "all"."""
    from app.core import us_national as _usn
    typed = [x.strip() for l in locations or []
             for x in str(l).split(",") if x.strip()]
    if any(t.lower() == "all" for t in typed):
        return ["all", US_CHOICE]
    try:
        names, known = _hub_names()
    except Exception:
        return typed
    out = []
    for t in typed:
        v = US_CHOICE if _usn.is_us(t) else known.get(t.casefold(), t)
        if v not in out:
            out.append(v)
    if US_CHOICE in out and set(names) <= set(out):
        return ["all", US_CHOICE]
    return out


def _from_forecast_tab(request: Request) -> bool:
    """Whether the posting page is the Forecast tab (its form shows the
    anchor week), read as shared._back reads the posting page."""
    from urllib.parse import urlsplit
    return urlsplit(request.headers.get("referer", "")).path == "/forecast"


def _official_overlay(fc_date: str, locs: list) -> dict:
    """{model: {loc: {h: {level: value}}}}: FluSight-ensemble's and
    FluSight-baseline's recorded forecasts for a run's forecast date, keyed
    like the run's own fans (physical horizons "1".."4", string levels).

    The Retrospective's reader (playback._official_quantiles, the frozen
    join reference_date = forecast date + 7); {} when the date has no hub
    file, the clone lacks model-output, or anything fails to parse."""
    if not fc_date or not locs:
        return {}
    try:
        from app.core import playback
        from app.core import us_national as _usn
        from flubnf.settings import load_locations
        present = playback._official_files_present(fc_date)
        if not present:
            return {}
        _l = load_locations()
        n2f = dict(zip(_l.location_name, _l.location.str.zfill(2)))
        f2n = {}
        for name in locs:
            fips = "US" if _usn.is_us(name) else n2f.get(name)
            if fips:
                f2n[fips] = name
        out = {}
        for model in present:
            q = playback._official_quantiles(model, fc_date, f2n) or {}
            got = {loc: {str(int(h) + 1): {str(lv): float(v)
                                          for lv, v in lvls.items()}
                         for h, lvls in hs.items()}
                   for loc, hs in q.items() if hs}
            if got:
                out[model] = got
        return out
    except Exception:
        return {}


def _fan_zero_rules(outcome) -> dict:
    """{member: {location: rule}}: the zero-anchor rule ("extend", "level",
    "blend", "abstain") each state of a run took for a newest week of 0,
    from its ledger outcome's data_flags (the rows missing.aside_weeks
    leaves out). The fan script's RZERO (forecast.html, the hub's Forecast
    tab and a dataset's): only these three fields reach the page, not the
    outcome record; {} for an unreadable one."""
    import json as _json
    from app.core import missing as _missing
    pre = _missing.ZERO_ANCHOR_NOTE + " "
    try:
        o = _json.loads(outcome) if isinstance(outcome, str) else outcome
        flags = (o or {}).get("data_flags") or {}
        out: dict = {}
        for m, rows in flags.items():
            for r in rows or ():
                if not isinstance(r, dict):
                    continue
                rule = str(r.get("rule") or "")
                if r.get("location") and rule.startswith(pre):
                    out.setdefault(str(m), {})[str(r["location"])] = \
                        rule[len(pre):]
        return out
    except Exception:
        return {}


templates.env.globals["fan_zero_rules"] = _fan_zero_rules


# === Console controls: /run/stop (the rest: routes/shell.py, data.py) ===
@router.post("/run/stop")
def run_stop():
    from app.ui import source as _source
    _invalidate_scans()
    # back to the Forecast page of what was running, or with nothing
    # running to the source last shown
    back = _source.tab_href("/forecast")
    with _engine_lock:
        w = _status.get("workroot")
        running = _status.get("running") or ""
        if running:
            ds_id = str(_status.get("dataset_id") or "")
            back = f"/forecast?source={ds_id}" if ds_id else "/forecast"
        back += "#results"
        if running.startswith("dataset-replay:"):
            # a dataset replay holds the claim: its own Stop (its STOP file),
            # which the replay reads between groups; the guard's Stop too
            from app.ui import datasets_ui as _dsu
            if _dsu.stop_replay(str(_status.get("dataset_id") or ""),
                                running.split(":", 1)[1]):
                _status["phase"] = "stopping…"
            return RedirectResponse(back, status_code=303)
        if running and not w:
            # still starting (no workroot yet): the worker reads this once
            # it has one and ends the run as stopped before any fit; the
            # claim is kept until the run really ends
            _status["stop_requested"] = True
            _status["phase"] = "stopping…"
    if w and running:
        (Path(w) / "STOP").touch()
        if (Path(w) / "pf2s").is_dir():        # the two-strain pass polls its
            (Path(w) / "pf2s" / "STOP").touch()  # own subdir for the flag
        _status["phase"] = "stopping…"
    return RedirectResponse(back, status_code=303)


# === Run pages (/runs/{id}, report, download, rerun) -> run.html ===
@router.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(request: Request, run_id: str):
    import json as _json

    from app.core.runs import APP_STATE, Ledger
    w = APP_STATE / "workroots" / run_id
    # an unknown id (no ledger row, no workroot) is a 404, never an empty
    # run page; "." and ".." never name a run
    if run_id in (".", "..") or not (Ledger().row(run_id) or w.is_dir()):
        # a page of the console (under Storage, which lists the runs)
        return output_routes._notice(
            request, 404, "empty", f"No run {run_id} is recorded here",
            tip="Storage lists the runs.",
            action=("/storage#ledgerfold", "Open Storage"),
            active="Storage", heading="Run")
    # its files: the workroot, or the archive that holds the run once
    # Storage deleted the workroot
    w = output_routes._run_folder(run_id)
    res, unreadable = {}, False
    if (w / "results.json").is_file():
        # a damaged file is said on the page, as Output skips it
        try:
            res = _json.loads((w / "results.json").read_text(encoding="utf-8"))
        except (ValueError, OSError):
            unreadable = True
        if not isinstance(res, dict):
            res, unreadable = {}, True
    subs = output_routes._submission_files(w, run_id)
    report = (w / "report.html").name if (w / "report.html").is_file() else None
    status, err, spec_json = "", "", ""
    o = {}
    sub_errors: dict = {}
    pf_failures: dict = {}
    step_errors: dict = {}
    row_sha, row_engine_versions = "", {}
    # the run's own row, however many runs came after it; once Clear
    # ledger removed it, the run's close record (runs.run_row)
    r = _runs.run_row(run_id)
    if r:
        status = r.get("status", "")
        spec_json = r.get("spec", "") or ""
        row_sha = r.get("flubnf_sha", "") or ""
        try:
            ev = _json.loads(r.get("engine_versions") or "{}")
            row_engine_versions = ev if isinstance(ev, dict) else {}
        except Exception:
            row_engine_versions = {}
        try:
            o = _json.loads(r.get("outcome") or "{}")
            err = o.get("error", "")
            sub_errors = o.get("submission_errors", {}) or {}
            # failures and step errors in full (the chips only count them)
            pf_failures = o.get("pf_failures", {}) or {}
            # a member's step that raised and was contained first (the
            # run went on without it: pipeline._STEP_FAILURES)
            step_errors = {k: str(o[k]) for k in
                           ("obs_error",
                            "pf_error", "oracle_error", "analogue_error",
                            "pf2s_error", "optional_rows_error",
                            "score_error", "analogue_score_error",
                            "archive_error", "report_inputs_error",
                            "report_error")
                           if o.get(k)}
        except Exception:
            err = ""
    # each file's location coverage and why any location is missing; a hub
    # run's exports too (a dataset run's page lists its own)
    from app.core import custom_run
    own_files = [] if res.get("dataset") else custom_run.export_files(w)
    if not res.get("dataset"):
        output_routes._attach_coverage(subs + own_files, o,
                                       spec_json or res.get("spec"))
    # a 'running' row with no live worker = the app was closed mid-run
    if status == "running" and not (_status.get("running") or "").endswith(run_id):
        status = "interrupted"
    # settings, build and engine versions all from the ledger row: "Produced
    # by" must never print this process's build. Names-only engine_versions
    # rows yield an app-build-only block (version_pairs omits unknowns).
    from app.core.runs import is_research
    dsx = {}
    if res.get("dataset"):
        # a run on a custom dataset: exports (never submissions) and fans;
        # (its data is the upload's; shared._same_host_guard keeps it local)
        from app.ui import datasets_ui as _dsu
        dsx = _dsu.run_page_extra(w, res)
    # a real-time hub run is the Forecast tab's work (its runs are opened
    # from there); research, retrospective-vintage and own-data runs sit
    # under Storage, whose ledger lists every run
    try:
        _sd = _json.loads(spec_json or "{}")
    except (ValueError, TypeError):
        _sd = {}
    _sd = _sd if isinstance(_sd, dict) else {}
    results = results_html(o, spec_json, heading=False,
                           deleted=not w.is_dir(), run_id=run_id)
    # what the run recorded about its own limits (a live run: nothing yet;
    # a damaged record: no list, as for a run that kept none)
    from app.core.coverage import to_check
    try:
        checks = to_check(o, str(_sd.get("engine") or "all"))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        checks = None
    if checks:
        # a run that ended early, or lost its rescale's record (or whose
        # results rows cannot read one), may have had more to say
        checks["partial"] = (status != "ok" or bool(o.get("rescale_error"))
                             or _runs.UNREADABLE in results)
    hub_live = bool(spec_json) and not dsx and not is_research(spec_json) \
        and _spec_mode(_sd) == "realtime"
    # the header shows the run's own source: its dataset's, or the hub; a
    # research run, or an address no run answers to, has neither
    from app.ui import source as _source
    from app.ui.datasets_ui import spec_dataset
    own_id = (str((res.get("dataset") or {}).get("id") or "")
              or spec_dataset(spec_json))
    src = (_source.page(_source.OWN, own_id) if own_id
           else _source.page(_source.HUB)
           if spec_json and not is_research(spec_json) else {})
    return templates.TemplateResponse(request, "run.html", {
        **dsx,
        **src,
        # a real-time run sits under the tab that made it, the hub's or
        # one on your own data
        "active": ("Forecast" if hub_live or (
            own_id and _spec_mode(_sd) == "realtime") else "Storage"),
        "run_id": run_id, "status": status, "error": err,
        # Clear ledger removed its row: the page reads the run's close
        # record, and says so
        "from_close_record": bool((r or {}).get("from_close_record")),
        # Storage deleted its files: the ledger row is all that is left
        "files_deleted": not w.is_dir(),
        "results_unreadable": unreadable,
        "results": results,
        # the mechanistic member as the results table and Storage name it
        # (its failed fits' heading)
        "pf_name": _runs.pf_member_name(o, run_id),
        # the medians' models, named the same way (a dataset run's are its
        # own page's, dataset_members)
        "run_members": {**templating._model_names(),
                        "pf": _runs.pf_member_name(o, run_id)},
        # the relWIS convention only beside a relWIS
        "results_tip": results_tip(spec_json, o),
        # the page shows a research badge, so the label stays untagged;
        # the heading names the run by its parts (shared._run_name)
        "label": _run_label(run_id, spec_json or res.get("spec", ""),
                            tag=False, outcome=o),
        "name": shared._run_name(run_id, spec_json or res.get("spec", ""),
                                 o),
        "research": _runs.badged_research(spec_json),
        "off_output": bool(spec_json) and is_research(spec_json),
        "modified": _runs.is_modified(spec_json),
        "override": _knobs.override_reason(spec_json),
        # the settings' digest, as knobs.json and results.json record it
        "modified_digest": (_knobs.digest(_knobs.record_of(spec_json))
                            if _runs.is_modified(spec_json) else ""),
        # a legacy run's retired blend is not shown
        # the horizons they were stored under
        "horizon_convention": res.get("horizon_convention"),
        # a model that fitted no location (the PF in a Groundhog-only run)
        # gets no empty table
        "models": {m: v for m, v in (res.get("models") or {}).items()
                   if v and m not in _report_v2_retired()},
        # the Modified model settings card says how its files were named:
        # the settings block does not say it again
        "settings": [(k, v) for k, v in spec_settings(spec_json, o,
                                                      run_id=run_id)
                     if not (k == "files" and _runs.is_modified(spec_json))],
        "versions": version_pairs(row_sha, row_engine_versions),
        "can_rerun": (bool(spec_json) and status in RERUN_STATUSES
                      and not dsx),
        "pf_failures": pf_failures, "step_errors": step_errors,
        "to_check": checks,
        "check_names": {_knobs.MEMBERS[0]: _runs.pf_member_name(o, run_id)},
        # a refusal recorded under a retired hub name reads as its model
        "subs": subs,
        "sub_errors": {output_routes.model_display(m, w): why
                       for m, why in sub_errors.items()},
        # how a modified run's files are named
        "file_marks": (marks := _knobs.file_marks(_sd, o)),
        "files_named": _knobs.files_named(marks, _knobs.override_reason(_sd)),
        "own_files": [] if dsx else own_files,
        "own_errors": {} if dsx else (o.get("export_errors") or {}),
        # the weeks the medians' h0 and h3 end on
        "med_weeks": _median_weeks(
            res.get("forecast_date") if dsx else _sd.get("forecast_date"),
            dataset=bool(dsx)),
        "report": report})


def _gap_weeks(earlier: str, later: str) -> int:
    """How many weekly snapshots an archive gap skips between two archived
    Saturdays ('2026-01-10', '2026-01-24' -> 1); 0 when unreadable."""
    import datetime as _dt
    try:
        d = (_dt.date.fromisoformat(later) - _dt.date.fromisoformat(earlier)).days
    except ValueError:
        return 0
    return max(d // 7 - 1, 0)


def _median_weeks(asof, dataset: bool = False) -> tuple:
    """The weeks a run's median table's h0 and h3 end on: the hub's
    reference date (one week after the newest data week) and three weeks
    after it; for a dataset run, one and four weeks after its forecast
    date. () when the date is unreadable."""
    import datetime as _dt
    try:
        d = _dt.date.fromisoformat(str(asof or "")[:10])
    except ValueError:
        return ()
    if dataset:
        h0 = d + _dt.timedelta(days=7)
    else:
        ref = output_routes._reference_date(d.isoformat())
        if not ref:
            return ()
        h0 = _dt.date.fromisoformat(ref)
    return (h0.isoformat(), (h0 + _dt.timedelta(days=21)).isoformat())


def _no_run_report(request: Request, run_id: str):
    """The run report's 404: a page of the console with the way back, as
    Output's notices, under Storage as the run page is (to Storage when
    the id is not a run id's shape)."""
    back = ((f"/runs/{run_id}", "Back to the run") if _runs.is_run_id(run_id)
            else ("/storage#ledgerfold", "Open Storage"))
    return output_routes._notice(
        request, 404, "empty", "No report for this run", action=back,
        active="Storage", heading="Run report")


@router.get("/runs/{run_id}/report", response_class=HTMLResponse)
def run_report(request: Request, run_id: str):
    # the id names a folder: only a run id's shape may (the Output page
    # links here by the run it shows); the archive's copy once its
    # workroot is deleted
    if not _runs.is_run_id(run_id):
        return _no_run_report(request, run_id)
    d = output_routes._run_folder(run_id)
    if not (d / "report.html").is_file():
        return _no_run_report(request, run_id)
    # rebuilt if stale, as /output/report
    return HTMLResponse(output_routes._report_for_serving(d))


@router.get("/runs/{run_id}/report/download")
def run_report_download(request: Request, run_id: str):
    """Save this run's weekly report, named for the run's forecast date."""
    if not _runs.is_run_id(run_id):
        return _no_run_report(request, run_id)
    d = output_routes._run_folder(run_id)
    date = ""
    try:
        import json as _json
        date = _json.loads((d / "results.json").read_text(encoding="utf-8")).get(
            "forecast_date", "")
    except Exception:
        pass                 # no results.json yet: fall back to the run id
    return output_routes._weekly_report_file(
        d, date or run_id, request,
        notice={"action": (f"/runs/{run_id}", "Back to the run"),
                "active": "Storage", "heading": "Run report"},
        route=f"/runs/{run_id}/report/download")


def _data_moved(run_id: str, row: dict, choices, week: str) -> str:
    """How the file a re-run of `week` would read differs from the one the
    run read, as a clause: how many of its values changed, or that it is
    another file when the run's own copy is gone (two files can hold the
    same values: the hub quotes the dates of its archived copies). "" when
    the values are the same, when the run recorded no file, and when there
    is none to read now."""
    import json as _json
    from app.core import target_file as _tf
    try:
        src = (_json.loads(row.get("outcome") or "{}") or {}).get(
            "data_source") or {}
    except (ValueError, AttributeError):
        src = {}
    was = str(src.get("sha256")
              or (choices or {}).get("source_sha256") or "")
    try:
        now, _ = state.data_mod.observed_source(
            week, "realtime" if week == state.data_mod.newest_week()
            else "vintage")
        if not was or state.data_mod.file_sha256(now) == was:
            return ""
        copy = (output_routes._run_folder(run_id) / "observed"
                / Path(str(src.get("path") or "x")).name)
        if not copy.is_file() or _tf.refusal(copy) or _tf.refusal(now):
            return ("the hub's file is not the one that run read, whose copy "
                    "is gone")
        n = _tf.changed(copy, now)
        return (f"the hub's data changed since that run ({n:,} "
                f"value{'s' if n != 1 else ''})" if n else "")
    except Exception as e:
        _status["log"].append(f"{run_id}: the hub's file was not compared "
                              f"with the one that run read ({e})")
        return ""


@router.post("/runs/{run_id}/rerun")
def run_rerun(request: Request, background: BackgroundTasks, run_id: str):
    """Re-run a recorded console run: a FRESH run (no checkpoint) with the
    row's exact spec through the /run path (its vintage and busy checks);
    refuses if that path cannot reproduce the spec verbatim."""
    import json as _json
    from dataclasses import asdict as _asdict
    from datetime import date as _date
    if shared._refuse_if_restart_pending("Not re-run"):
        return _back(request, "/forecast")
    row = _runs.run_row(run_id)
    try:
        d = _json.loads((row or {}).get("spec") or "")
    except (ValueError, TypeError):
        d = None
    if not isinstance(d, dict) or not d.get("forecast_date"):
        _flash("Not re-run: that run's settings were not recorded.", "warn",
               detail="Set the run up on the Forecast form instead.")
        return _back(request, "/forecast")
    members = 3 if (d.get("extra") or {}).get("members") == 3 else 2
    locs = [str(l) for l in (d.get("locations") or [])]
    # aux pools re-run their preset (name before the digest tag); none = bare
    _x = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    aux = (str(_x.get("analogue_aux") or "").split("+", 1)[0]
           if _x.get("aux_pools") else "")
    # likewise the Oracle step, as the row says it (one without the key
    # took it: oracle.wanted)
    oracle = str(_x.get("oracle") or "") or None
    # model knobs re-run from the row's own record; an override is never
    # inherited (a fresh decision each time), so it is left out of the
    # comparison and the re-run exports under the non-hub name
    _rec = _knobs.record_of(d)
    had_override = bool(_knobs.override_reason(d))
    if had_override:
        d["extra"].pop(_knobs.OVERRIDE_KEY, None)
    # a setting the run left at its default takes the form's default: one
    # that has moved since would change the forecast without a word
    _moved = _knobs.moved_defaults(d)
    if _moved:
        _flash("Not re-run: " + ", ".join(
            f"{name} was {_knobs._fmt(then)} by default and is "
            f"{_knobs._fmt(now)} now" for name, then, now in _moved[:3])
            + (f" and {len(_moved) - 3} more" if _moved[3:] else "") + ".",
            "warn", detail="Set it on the Forecast tab to run it as it ran.")
        return _back(request, "/forecast")
    # a pair of settings the form no longer takes: the run would leave the
    # rate-change rows out of its files
    _pair = _knobs.rate_change_conflict(_rec)
    if _pair:
        _flash(f"Not re-run: {_pair}.", "warn",
               detail="Set it up on the Forecast tab.")
        return _back(request, "/forecast")
    if _x:
        # the row's own settings table: the new run writes its own
        _x.pop(_knobs.TABLE_KEY, None)
    try:
        _nd = _knobs.from_record(_rec)
        _cx = _run_extra(members, _spec_mode(d),
                         _knobs.aux_choice(_nd, aux),
                         oracle)
        _knobs.write_extra(_nd, _cx)
        # the per-state data choices (app/core/missing.py) re-run as
        # recorded; the engines match each set-aside against the data
        _dc = _x.get("data_choices")
        if isinstance(_dc, dict) and _dc:
            _cx["data_choices"] = _dc
        # what was confirmed of the data: its mark stands for the same
        # file and matter only (_confirmed)
        from app.core import target_file as _tf
        _sure = _tf.confirmed(_x)
        if _sure:
            _cx[_tf.KEY] = _sure
    except ValueError:
        _flash("Not re-run: its recorded model settings are unreadable.",
               "warn")
        return _back(request, "/forecast")
    # what /run would build, compared field by field with the stored spec
    candidate = RunSpec(
        engine=str(d.get("engine") or ""),
        forecast_date=str(d.get("forecast_date") or ""),
        season_start=str(d.get("season_start") or ""),
        locations=locs,
        weeks_to_drop=int(d.get("weeks_to_drop") or 0),
        weeks_to_nowcast=int(d.get("weeks_to_nowcast") or 0),
        # pre-nowcast-rule rows kept the same-day week: reproduce, not default
        drop_same_day=bool(d.get("drop_same_day", False)),
        replicates=int(d.get("replicates") or 3),
        particles=int(d.get("particles") or 10_000),
        jitter=float(d.get("jitter", RunSpec.jitter)),
        extra=_cx)
    # a row recorded before the mode existed reads as a real-time run
    if isinstance(d.get("extra"), dict):
        d["extra"].setdefault("mode", "realtime")
    else:
        d["extra"] = {"mode": "realtime"}
    recon = _asdict(candidate)
    off = [k for k in sorted(d) if recon.get(k) != d[k]]
    try:
        if _date.fromisoformat(candidate.forecast_date).weekday() != 5:
            off.append("forecast_date")   # /run would snap it: not verbatim
    except ValueError:
        off.append("forecast_date")
    if not (1_000 <= candidate.particles <= 100_000):
        off.append("particles")           # /run would refuse it
    if (candidate.jitter != RunSpec.jitter
            and "pf.jitter" not in _rec):
        off.append("jitter")              # only the knob channel sets it
    if off:
        _flash("Not re-run: " + ", ".join(dict.fromkeys(off))
               + " differ from what the form would run.", "warn",
               detail="The console cannot reproduce this run's recorded "
               "settings. Re-run it from a script using its ledger row.")
        return _back(request, "/forecast")
    # the data as it stands now against the file that run read. On the
    # newest week a re-run starts only where nothing is to be chosen: the
    # earlier choices were made on other numbers, and one the changed file
    # calls for would be made for someone who never saw it
    _cc = _cx.get("data_choices")
    _wk = candidate.forecast_date
    moved = _data_moved(run_id, row, _cc, _wk)
    if moved and _wk == state.data_mod.newest_week():
        _why = ("its Data issues choices were made on the earlier file"
                if (_cc or {}).get("states") else "")
        if not _why:
            _asks = ((_data_choices(
                _wk, _wk, candidate.engine, locs, {},
                {**_nd, "run.weeks_to_drop": candidate.weeks_to_drop,
                 "run.drop_same_day": candidate.drop_same_day})[0]
                or {}).get("states") or {})
            if _asks:
                _who = sorted(_asks)
                _why = ("Data issues now asks about " + ", ".join(_who[:4])
                        + (f" and {len(_who) - 4} more" if _who[4:] else ""))
        if _why:
            _flash(f"Not re-run: {moved}, and {_why}.", "warn",
                   detail="Choose on the Forecast tab.")
            return _back(request, "/forecast")
    if moved:
        _flash(f"{moved[0].upper()}{moved[1:]}; this one reads the file as "
               "it is now.")
    if had_override:
        _flash("This re-run's files carry the non-hub name.",
               detail="The earlier run used the hub names by override; an "
               "override is never carried over.")
    return run_models(request, background,
                      forecast_date=candidate.forecast_date,
                      locations=locs,
                      weeks_to_drop=candidate.weeks_to_drop,
                      weeks_to_nowcast=candidate.weeks_to_nowcast,
                      replicates=candidate.replicates,
                      season_start=candidate.season_start,
                      engine=candidate.engine,
                      members=members,
                      particles=candidate.particles,
                      mode=_spec_mode(d),
                      drop_same_day=1 if candidate.drop_same_day else 0,
                      aux=aux, oracle=oracle,
                      knob_fields={},
                      knobs=(_json.dumps(_rec) if _rec else ""),
                      submit_modified="", modified_reason="",
                      gap_fields=({"_confirm": str(_sure.get("mark") or "")}
                                  if _sure else {}),
                      data_choices=(_json.dumps(_cx["data_choices"])
                                    if _cx.get("data_choices") else ""),
                      # a re-run leaves the Forecast form as it was
                      origin="rerun")


# === Forecast APIs: /api/series, /api/progress ===
@router.get("/api/series")
def api_series(request: Request, locs: str = "", source: str = ""):
    """Data-panel series for the checked locations (live, before any run);
    `source` = a custom dataset's id (its groups' newest data)."""
    if source:
        from app.ui import datasets_ui as _dsu
        ds = _dsu.get_dataset(source)
        return _dsu.api_series(ds, locs) if ds is not None else {}
    import pandas as pd
    sel = [l for l in locs.split("|") if l][:8] or ["Ohio"]
    out = {}
    try:
        _l = __import__("flubnf.settings", fromlist=["load_locations"]).load_locations()
        n2f_ = dict(zip(_l.location_name, _l.location.str.zfill(2)))
        n2f_["US (national)"] = "US"
        tdf = pd.read_csv(state.data_mod.newest_path(),
                          dtype={"location": str})
        tdf["location"] = tdf["location"].str.zfill(2)
        for loc in sel:
            g = tdf[tdf.location == n2f_.get(loc, "")].sort_values("date")
            g = g[pd.to_numeric(g.value, errors="coerce").notna()]
            out[loc] = {"dates": [str(d)[:10] for d in g.date],
                        "values": [float(v) for v in g.value]}
    except Exception:
        pass
    return out


@router.get("/api/forecast/week-info")
def api_week_info(week: str = ""):
    """The Forecast form's round row (read-only): a week's reference date
    and FluSight window (app/ui/forecast_aids.week_info)."""
    from app.ui import forecast_aids as _fa
    return _fa.week_info(week)


@router.post("/api/forecast/settings-digest")
def api_settings_digest(forecast_date: str = Form(""),
                        engine: str = Form("all"),
                        members: int = Form(2),
                        weeks_to_drop: str = Form("0"),
                        replicates: str = Form("3"),
                        particles: str = Form("10000"),
                        season_start: str = Form(""),
                        mode: str = Form("realtime"),
                        drop_same_day: int = Form(0),
                        aux: str | None = Form(None),
                        oracle: str | None = Form(None),
                        knob_fields: dict = Depends(_knob_form),
                        knobs: str = Form("")):
    """The settings digest a Run of the Forecast form as posted would
    record (the run page's: knobs.digest of the spec's knobs record),
    read by the Run row's digest line on every change. Read-only: the
    same fields, anchor and settings rules as POST /run (_form_anchor,
    _knob_raw, _knob_run_parts), and nothing kept, run or written.
    {"digest": None, "why": words} for a form with no date, an unknown
    model or settings the run refuses. The run's other refusals (no data
    for the week yet, no archived snapshot, an override with no reason, a
    run already going) are not repeated here: those settings would still
    record this digest, and the form says why it cannot run elsewhere.
    The override and its reason name the files and are no part of the
    digest."""
    import json as _json
    forecast_date, _typed, _d, season_start = _form_anchor(forecast_date,
                                                           season_start)
    if _d is None:
        return {"digest": None, "why": "Give a forecast date."}
    if engine not in ENGINES:
        return {"digest": None,
                "why": f"'{engine}' is not an available engine."}
    try:
        kraw = _knob_raw(knob_fields, knobs)
        _nd, extra = _knob_run_parts(
            kraw, engine, forecast_date, members,
            mode if mode in ("realtime", "vintage") else "realtime",
            aux, _form_step(oracle, engine),
            legacy={"particles": particles, "replicates": replicates,
                    "season_start": season_start,
                    "weeks_to_drop": weeks_to_drop,
                    "drop_same_day": bool(_int_field(drop_same_day))})
    except (ValueError, LookupError) as e:   # KnobError is a ValueError
        return {"digest": None, "why": _refusal_words(str(e))}
    # the record as the ledger keeps it: through JSON, as RunSpec stores it
    rec = _knobs.record_of(_json.loads(_json.dumps({"extra": extra})))
    return {"digest": _knobs.digest(rec), "why": ""}


@router.get("/api/progress")
def api_progress():
    import glob
    import json as _json
    import time as _time
    w = _status.get("workroot")
    out = {"running": bool(_status.get("running")),
           "phase": _status.get("phase", ""),
           "label": _status.get("run_label", ""),
           # anchors for the browser's own ticking clock
           "started_utc": _status.get("started_utc"),
           "elapsed_s": _console_elapsed(),
           # (label, value) pairs for a client that arrived mid-run
           "settings": list(_status.get("settings") or [])}
    if w:
        done = total = 0
        t0 = None
        # pf_status*.json.prog: the pre-shard merged name and per-shard files
        # (the workroot escaped: a Windows path may hold [ or ])
        ew = glob.escape(w)
        for f in (glob.glob(ew + "/pf_status*.json.prog")
                  + glob.glob(ew + "/pf2s/pf_status*.json.prog")):
            try:
                d = _json.loads(open(f, encoding="utf-8").read())
                done += d["done"]; total += d["total"]
                t0 = min(t0 or d["t0"], d["t0"])
            except Exception:
                pass
        # stable denominator from the claim; shard totals grow toward it
        total = max(total, int(_status.get("expected_total") or 0))
        out["done"], out["total"] = done, total
        if done and total and t0:
            rate = (_time.time() - t0) / done
            out["eta_s"] = int(rate * (total - done))
        out["locations"] = _location_progress(w)
    elif _status.get("expected_total"):
        # run claimed but workroot not created yet: report 0/N, not silence
        out["done"], out["total"] = 0, int(_status["expected_total"])
    return out


def _abbreviations() -> dict:
    """{location name: two-letter abbreviation} from the hub's locations
    file, read once it is readable; {} until then (the tiles show names)."""
    global _ABBR
    if not _ABBR:
        try:
            from flubnf.settings import load_locations
            _l = load_locations()
            _ABBR = {str(n): str(a) for n, a in
                     zip(_l.location_name, _l.abbreviation)}
        except (OSError, ValueError, KeyError, AttributeError, ImportError):
            return {}
    return _ABBR


_ABBR: dict | None = None


def _read_json(path):
    """A run file's JSON, or None while it is missing or half written."""
    import json as _json
    try:
        return _json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _location_progress(workroot) -> list:
    """The running page's per-location tiles, in run order, from the
    particle filter's own files: cells.json (every fit), each shard's
    pf_cells_<i>.json and pf_status_<i>.json (the fits it finished; the
    next one in its list is the fit it is on) and the merged pf_status.json.
    A research run's pf2s/ has the same layout and adds to the same tiles.
    [{"name", "abbr", "done", "total", "failed", "live"}]; [] before the
    cells exist or for a Groundhog-only run (no particle filter fits)."""
    abbr = _abbreviations()
    tiles: dict = {}
    for root in (Path(workroot), Path(workroot) / "pf2s"):
        cells = _read_json(root / "cells.json")
        loc_of = {}
        for c in cells if isinstance(cells, list) else []:
            if not isinstance(c, dict) or "key" not in c:
                continue
            name = str(c.get("location") or c["key"])
            loc_of[str(c["key"])] = name
            t = tiles.setdefault(name, {"name": name,
                                        "abbr": abbr.get(name, ""),
                                        "done": 0, "total": 0, "failed": 0,
                                        "live": False})
            t["total"] += 1
        if not loc_of:
            continue
        status: dict = {}
        for f in sorted(root.glob("pf_status*.json")):
            got = _read_json(f)
            got = got if isinstance(got, dict) else {}
            status.update(got)
            # the shard's fit in hand: the first of its cells not reported
            m = (f.name[len("pf_status_"):-len(".json")]
                 if f.name.startswith("pf_status_") else "")
            shard = _read_json(root / f"pf_cells_{m}.json") if m else None
            for c in shard if isinstance(shard, list) else []:
                k = str(c.get("key", "")) if isinstance(c, dict) else ""
                if k and k not in got:
                    if k in loc_of:
                        tiles[loc_of[k]]["live"] = True
                    break
        for k, v in status.items():
            name = loc_of.get(str(k))
            if name is None:
                continue
            tiles[name]["done"] += 1
            if v != "ok":
                tiles[name]["failed"] += 1
    for t in tiles.values():
        t["done"] = min(t["done"], t["total"])
        t["live"] = t["live"] and t["done"] < t["total"]
    return list(tiles.values())


def _scope_label(locs) -> str:
    """The progress label's scope: '3 states', '1 state + US',
    'all 53 locations' (the form's "all": the 52 jurisdictions and US) or
    'US only'."""
    from app.core import us_national as _usn
    n = len(_usn.state_names(locs))
    us = len(locs) > n
    if not n:
        return "US only" if us else "0 states"
    if n == 52 and us:
        return "all 53 locations"
    return f"{n} state{'s' if n != 1 else ''}" + (" + US" if us else "")


def _run_extra(members: int, mode: str, aux: str | None = None,
               oracle: str | None = None) -> dict:
    """spec.extra for a console run: form mode, members=3 research flag,
    Groundhog aux pools (recorded in the spec so it replays), Oracle switch.

    aux: None = shipped (analogue.SHIPPED_AUX, digests recorded), a preset
    name, or "" = bare analogue (research; file withheld).
    oracle: "none" = plain filter (research; its file an export); "on"
    (the Forecast form's), "" or None = the shipped step, with no key in
    the record, so a spec with no key has always taken it; "applied" = the
    same, recorded (a replay's, passed on by a re-run); anything else
    raises."""
    from app.core.engines import analogue as _an
    mode = mode if mode in ("realtime", "vintage") else "realtime"
    extra = {"mode": mode}
    if members == 3:
        extra["members"] = 3
    name = _an.SHIPPED_AUX if aux is None else str(aux)
    if name:
        fn = _an.aux_preset(name)                # unknown name raises here
        extra["aux_pools"] = fn(None, 0, None)["aux_pools"]
        extra["analogue_aux"] = fn.__name__.split(":", 1)[1]
        # the Groundhog's own-state weighting, recorded so a re-run
        # reproduces it and a row from before 2026-10-15 (no key) reads as
        # the pooled form it ran; the bare analogue stays the pooled form
        extra["local_pools"] = _an.shipped_local_pools()
    if oracle is not None and str(oracle) not in ("", "on"):
        if str(oracle) not in (_runs.ORACLE_APPLIED, "none"):
            raise ValueError(f"oracle must be 'on', "
                             f"{_runs.ORACLE_APPLIED!r}, "
                             f"'none' (the plain filter, a research run) or "
                             f"absent, not {oracle!r}")
        extra["oracle"] = str(oracle)
    return extra


def _form_step(oracle, engine: str):
    """The Forecast form's Oracle step control as a run takes it. It says
    nothing of a run without the filter, whose form hides it: "none" there
    would make the week's other model a research run."""
    runs_it = _knobs.ENGINE_MEMBERS.get(engine, _knobs.BOTH)
    return oracle if _knobs.MEMBERS[0] in runs_it else None


def _knob_run_parts(kraw: dict, engine: str, forecast_date: str,
                    members: int, mode: str, aux, oracle, *, legacy: dict,
                    override: bool = False, reason: str = "") -> tuple:
    """(non-default knob values, spec.extra) for a console run; raises
    KnobError/ValueError on anything refused. Knobs that do not apply to
    the engine (or the Oracle step when it is off) are dropped, never
    recorded. No knob off shipped -> exactly today's extra."""
    eng = engine if engine in _knobs.ENGINE_MEMBERS else "all"
    step = str(oracle or "") != "none"
    nd = _knobs.resolve(kraw, eng, scope="forecast",
                        forecast_date=forecast_date, oracle_step=step,
                        legacy=legacy, two_strain=(members == 3))
    if "groundhog.aux" in nd and aux is not None:
        want = _knobs.aux_choice(nd, None)
        if str(aux) != want:
            raise _knobs.KnobError(
                f"groundhog.aux: the form gives two donor banks "
                f"({aux or 'none'} and {want or 'none'}); give one")
    if override and nd and not reason:
        raise _knobs.KnobError(
            "exporting under the hub names needs a reason; type one, or "
            "untick the box to export under the non-hub name")
    extra = _run_extra(members, mode, _knobs.aux_choice(nd, aux), oracle)
    _knobs.write_extra(nd, extra, override=(reason if override else ""))
    return nd, extra


def _kept_settings(prev: dict, kraw: dict, sent, engine: str,
                   oracle) -> tuple:
    """What the last form held that this run neither posted nor can use,
    kept on the form for the next run: ({key: raw} knobs, {field: value}
    older fields). A Groundhog-only run from a model page posts none of
    the particle filter's settings; the Forecast tab's weekly ones stay.
    `sent`: the field names the form posted (None: a direct call, which
    passes every older field)."""
    prev = prev or {}
    members = _knobs.members_for(
        engine if engine in _knobs.ENGINE_MEMBERS else "all")
    step = str(oracle or "") != "none"

    def unused(key):
        knob = _knobs.BY_KEY.get(key)
        return knob is not None and not _knobs.applies(knob, members, step)
    knobs = {k: v for k, v in (prev.get("knobs") or {}).items()
             if k not in kraw and isinstance(v, str) and unused(k)}
    fields = {f: prev[f] for f, key in _knobs.LEGACY_FIELDS.items()
              if sent is not None and f not in sent and f in prev
              and unused(key)}
    return knobs, fields


def _keep_form(kraw: dict, sent, forecast_date: str, **fields) -> None:
    """The Forecast form as posted, into its memory (state._last_form):
    `fields` by name, the settings `kraw` posted, and what the form held
    but could not post (_kept_settings). `forecast_date` "": the last date
    stays."""
    from app.ui import forecast_aids as _fa
    engine, oracle = fields["engine"], fields.pop("oracle")
    kept, kept_fields = _kept_settings(
        _fa.opening_form(_last_form, _default_forecast_date), kraw, sent,
        engine, oracle)
    _last_form.update({
        **({"forecast_date": forecast_date} if forecast_date else {}),
        **fields,
        "knobs": {**kept, **{k: v for k, v in kraw.items()
                             if isinstance(v, str)}},
        "ms_refused": False,
        "oracle": "none" if str(oracle or "") == "none" else "on",
        **kept_fields})


def _keep_choices(gap_fields, forecast_date: str) -> None:
    """The Data issues choices of a posted form, into its memory, keyed by
    their week: from a form that carried the box for that week. Off the
    newest week (its fieldset disabled) and on a model page it posts
    nothing, and the choices stay."""
    try:
        newest = state.data_mod.newest_week()
    except Exception:
        return
    if (isinstance(gap_fields, dict) and "_sha" in gap_fields
            and newest and forecast_date == newest):
        _last_form["data_choices"] = {
            newest: {k: v for k, v in gap_fields.items()
                     if not k.startswith("_") and isinstance(v, str)
                     and v}}


def _spec_mode(d: dict) -> str:
    extra = d.get("extra") if isinstance(d.get("extra"), dict) else {}
    m = str(extra.get("mode") or "realtime")
    return m if m in ("realtime", "vintage") else "realtime"


def _report_v2_retired() -> tuple:
    """report_v2.RETIRED_MODELS, imported lazily (report_v2 pulls plotly)."""
    from app.core.report_v2 import RETIRED_MODELS
    return RETIRED_MODELS


# === Forecast: POST /run (form and rerun entry to _run_all) ===
#: who posted /run besides the Forecast form (which posts no origin): a
#: model page's Quick run, the research card, a re-run. None of them
#: writes the Forecast form's memory (_last_form, last_form.json)
RUN_ORIGINS = ("quick", "research", "rerun")


def _settings_refused(request: Request, e: Exception, own: bool = True,
                      said: str = "Not run") -> RedirectResponse:
    """A run refused over its model settings (`said`: what did not happen,
    "Not saved" for a preset): the Forecast tab's panel
    opens on it and says why under its head (ms_refused, one-shot), so
    the tab gets no second notice; a page without the panel (a model
    page's form) gets the one line, in the panel's words. A run the
    Forecast form did not post (own False) leaves the panel shut and is
    said in that one line wherever it lands."""
    from urllib.parse import urlsplit
    if own:
        _last_form["ms_refused"] = str(e) or True
        _last_form["ms_lead"] = f"{said}."
    back = _back(request, "/forecast")
    if not own or urlsplit(back.headers["location"]).path != "/forecast":
        _flash(f"{said}: {_refusal_words(str(e))}", "warn")
    return back


@router.post("/forecast/preset")
def save_preset(request: Request, forecast_date: str = Form(""),
                locations: list = Form([]), weeks_to_drop: str = Form("0"),
                replicates: str = Form("3"), engine: str = Form("all"),
                particles: str = Form("10000"), season_start: str = Form(""),
                drop_same_day: int = Form(0),
                oracle: str | None = Form(None),
                knob_fields: dict = Depends(_knob_form),
                submit_modified: str = Form(""),
                modified_reason: str = Form(""),
                gap_fields: dict = Depends(_gap_form)):
    """The Forecast form as it stands, saved as this install's FluSight
    preset (app/core/preset.save): its locations and model settings, for
    both models. The settings are read and refused as POST /run reads them;
    the date, the season start, the file names and the week's data choices
    are no part of it and stay on the page. A form that is refused comes
    back as typed. No stored run or archive changes."""
    from app.core import preset
    from app.ui import forecast_aids as _fa
    forecast_date, _typed, _d, season_start = _form_anchor(forecast_date,
                                                           season_start)
    places = _form_locations(locations)
    drop = _int_field(drop_same_day)
    try:
        kraw = _knob_raw(knob_fields, "")
    except ValueError as e:                  # KnobError is a ValueError
        return _settings_refused(request, e, said="Not saved")
    step = _form_step(oracle, engine)
    _keep_form(kraw, getattr(knob_fields, "sent", None),
               forecast_date if _d else "", locations=places,
               engine=engine if engine in ENGINES else "all", oracle=step,
               weeks_to_drop=weeks_to_drop, replicates=replicates,
               season_start=season_start, particles=particles,
               drop_same_day=drop,
               submit_modified=_str_field(submit_modified).lower() in (
                   "1", "on", "true", "yes"),
               modified_reason=_str_field(modified_reason).strip())
    _keep_choices(gap_fields, forecast_date)
    why = ("A FluSight preset is for both models: tick the two."
           if engine != "all" else
           "A FluSight preset has the Oracle donor step on: tick it."
           if str(step or "") == "none" else
           "Pick at least one location." if not places else "")
    if why:
        _flash(f"Not saved. {why}", "warn")
        return _back(request, "/forecast")
    try:
        changed = _knobs.resolve(
            kraw, "all", scope="forecast",
            forecast_date=forecast_date if _d else None,
            legacy={"particles": particles, "replicates": replicates,
                    "weeks_to_drop": weeks_to_drop,
                    "drop_same_day": bool(drop)})
        changed = {k: v for k, v in changed.items() if k in preset.keys()}
        preset.save(changed, places)
    except ValueError as e:                  # KnobError is a ValueError
        return _settings_refused(request, e, said="Not saved")
    except OSError as e:
        _flash("The FluSight preset could not be saved.", "error",
               detail=f"{type(e).__name__}: {e}")
        return _back(request, "/forecast")
    # what the preset leaves out is for the run about to start: shown once
    # more, as after a refusal
    once = {k: _last_form[k] for k in ("season_start", "submit_modified",
                                       "modified_reason")}
    _fa.forget_typed(_last_form)
    _last_form.update(once)
    n = len(changed)
    _flash("FluSight preset saved: the form opens on it from now on.", "ok",
           detail=(f"{n} setting{'s' if n != 1 else ''} off "
                   f"{'their' if n != 1 else 'its'} default"
                   f"{'s' if n != 1 else ''}" if n
                   else "Every setting at its default")
           + ". Runs already made are not changed: for this week's files to "
             "be on it, run it.")
    return RedirectResponse("/forecast?tab=hub", status_code=303)


def _form_anchor(forecast_date, season_start) -> tuple:
    """(anchor week, typed day, the typed day as a date or None, season
    start) as /run reads the form: a day that is not a Saturday snaps to
    its anchor week (resolve_anchor); a typed Saturday is kept, honoured
    or refused later, never re-aimed. The page fills Season start with
    August 1 of the TYPED day's season; when the day snapped back across
    August 1 (a September day anchors on July's data) that fill is not a
    choice, and the anchor's default applies (season start "")."""
    from datetime import date as _date
    from app.core.runs import default_season_start as _dss
    forecast_date = _str_field(forecast_date).strip()
    try:
        _d = _date.fromisoformat(forecast_date)
    except ValueError:
        _d = None
    typed_day = forecast_date
    if _d is not None and _d.weekday() != 5:
        _pick, _ = resolve_anchor(forecast_date)
        forecast_date = _pick or forecast_date
    # A direct call (rerun) may pass Form default objects: read them as blank
    season_start = _str_field(season_start).strip()
    if (_d is not None and season_start and typed_day != forecast_date
            and season_start == _dss(typed_day)
            and season_start != _dss(forecast_date)):
        season_start = ""
    return forecast_date, typed_day, _d, season_start


@router.post("/run")
def run_models(request: Request,
               background: BackgroundTasks,
               forecast_date: str = Form(""),
               locations: list = Form([]),
               # the panel's number fields arrive as typed: the knob parser
               # refuses what is not a whole number in words (1e4, which
               # the browser allows, gave a raw JSON 422 page)
               weeks_to_drop: str = Form("0"),
               weeks_to_nowcast: int = Form(0),
               replicates: str = Form("3"),
               engine: str = Form("all"),
               members: int = Form(2),
               particles: str = Form("10000"),
               season_start: str = Form(""),   # blank = Aug 1 of the season
               mode: str = Form("realtime"),   # recorded: vintage or real-time
               # re-run-only fields (not on the form): None/0 = today's
               # shipped config; /runs/{id}/rerun passes the row's values
               drop_same_day: int = Form(0),
               aux: str | None = Form(None),    # Groundhog donors; "" = bare
               # the Oracle step: "on" or "none" (the filter alone); a
               # post with no field has it on
               oracle: str | None = Form(None),
               # the Model settings panel (app/core/knobs.py): knob.<key>
               # fields, or one JSON dict (the re-run path); the override
               # exports a modified run under the hub names, with a reason
               knob_fields: dict = Depends(_knob_form),
               knobs: str = Form(""),
               submit_modified: str = Form(""),
               modified_reason: str = Form(""),
               # the Data issues box (templates/_data_issues.html): gap.<fips>
               # fields, or the recorded data_choices JSON (the re-run path)
               gap_fields: dict = Depends(_gap_form),
               data_choices: str = Form(""),
               # who posted (RUN_ORIGINS); blank, the Forecast form's own
               # Run, is the only post that writes the form's memory
               origin: str = Form("")):
    # a run already holds the console: refused first, and the form keeps
    # what that run was given (these settings never ran)
    if _status.get("running"):
        _flash("Not run: a run is already in progress.", "warn")
        return _back(request, "/forecast")
    # an origin outside RUN_ORIGINS is refused: a misspelt one must not
    # silently stop (or start) the form's memory
    who = _str_field(origin).strip()
    if who and who not in RUN_ORIGINS:
        _flash(f"Not run: '{who}' is not a form that can start a run.",
               "warn")
        return _back(request, "/forecast")
    own = not who
    # non-Saturdays snap via resolve_anchor (the Forecast form shows this
    # anchor; a model page's run says it once started, below); a typed
    # Saturday is honoured or refused below (never re-aimed)
    forecast_date, typed_day, _d, season_start = _form_anchor(forecast_date,
                                                              season_start)
    # refused before any notice about the anchor or the settings
    if engine not in ENGINES:
        _flash(f"Not run: '{engine}' is not an available engine.", "warn")
        return _back(request, "/forecast")
    # an unknown mode reads as the pill's default, so the anchor rule below
    # records what the run reads (never "realtime" on an archived week)
    mode = mode if mode in ("realtime", "vintage") else "realtime"
    try:
        kraw = _knob_raw(knob_fields, knobs)
    except ValueError as e:                  # KnobError is a ValueError
        return _settings_refused(request, e, own)
    override =_str_field(submit_modified).lower() in ("1", "on", "true", "yes")
    reason = _str_field(modified_reason).strip()
    from app.ui import forecast_aids as _fa
    if own:
        oracle = _form_step(oracle, engine)
        # the form as posted, kept BEFORE the date and data refusals
        # below: a refused date keeps the other choices (it used to take
        # the form back to the last run's); a date that is not one leaves
        # the last date
        _keep_form(kraw, getattr(knob_fields, "sent", None),
                   forecast_date if _d else "",
                   locations=_form_locations(locations), engine=engine,
                   oracle=oracle, weeks_to_drop=weeks_to_drop,
                   weeks_to_nowcast=weeks_to_nowcast,
                   replicates=replicates, members=members,
                   season_start=season_start, particles=particles,
                   drop_same_day=_int_field(drop_same_day),
                   submit_modified=override, modified_reason=reason)
        # kept across a restart (its non-date fields; display memory only)
        _fa.save_last_form(_last_form)
    # after the form is kept, so the reopened app has these settings
    if shared._refuse_if_restart_pending("Not run"):
        return _back(request, "/forecast")
    # the newest week any hub file holds: a run anchored there is real-time
    # and may read the live target file (app.core.data.observed_source)
    try:
        newest = state.data_mod.newest_week()
    except Exception:
        newest = None
    # the Data issues choices come back on the form
    if own:
        _keep_choices(gap_fields, forecast_date)
    # the particle filter's runs need its engine: refused up front, where
    # they used to run the Groundhog alone and end "ok" with no file (Both
    # runs the Groundhog alone without it, and the form says so)
    pf_state = (pipeline._pf_engine_state()
                if engine in ("all", "pf") or members == 3 else "absent")
    if (engine == "pf" or members == 3) and pf_state != "ready":
        what = "the research run" if members == 3 else "the Oracle SIHRS"
        _flash(f"Not run: {what} needs the particle-filter engine, "
               f"{pipeline._pf_engine_missing(pf_state)}."
               + (" The Groundhog runs without it." if members != 3 else ""), "warn")
        return _back(request, "/forecast")
    # every run reads the hub's data (the locations table, the truth):
    # refused here, where a missing clone used to end the run with a raw
    # file error. With no hub folder at all, a vintage run of a week that
    # ships with FluBNF reads the shipped files instead
    why = no_hub = state.data_mod.hub_missing()
    if why:
        examples = state.data_mod.example_weeks()
        if mode != "vintage" or forecast_date not in examples:
            also = (f" Without it, Forecast's Vintage runs the "
                    f"{len(examples)} past weeks that come with FluBNF."
                    if examples else "")
            _flash(f"Not run: no FluSight data ({why}).", "warn",
                   detail=f"To fetch it, {templating.hub_setup_text()}."
                          + also)
            return _back(request, "/forecast")
    if _d is None:
        # a blank or typed non-date (the model page's text field) is said
        # as such, never "no data for <text> yet"
        _flash(f"Not run: '{forecast_date}' is not a date (YYYY-MM-DD)."
               if forecast_date else "Not run: give a forecast date.",
               "warn")
        return _back(request, "/forecast")
    try:
        _src, _ = state.data_mod.observed_source(
            forecast_date,
            "realtime" if forecast_date == newest else "vintage")
    except Exception as _src_err:
        live_wk = None
        try:
            live_wk = state.data_mod.live_newest_week()
        except Exception:
            pass
        if live_wk and forecast_date > live_wk:
            # the as-of is past every week the hub holds: no data yet
            if own and _last_form:
                _last_form["forecast_date"] = newest or live_wk
            _flash(f"Not run: no data for {forecast_date} yet; the hub's "
                   f"data ends at {live_wk}.", "warn",
                   detail=f"Update data on the Data tab, or forecast from "
                   f"{live_wk}.")
            return _back(request, "/forecast")
        # archive gaps are real: suggest the nearest EARLIER
        # vintage only; a later one would leak hindsight
        vs = state.data_mod.vintages()
        earlier = [v for v in vs if v <= forecast_date]
        near = max(earlier) if earlier else (min(vs) if vs else None)
        if own and near and _last_form:
            _last_form["forecast_date"] = near
        if not vs:
            _flash(f"Not run: no archived data for {forecast_date}.", "warn",
                   detail="Pull the FluSight hub on the Data tab first.")
        elif earlier:
            # the gap as wide as it is, from the snapshot before to the one
            # after
            later = [v for v in vs if v > forecast_date]
            skipped = _gap_weeks(near, min(later)) if later else 0
            if skipped:
                gap = (f"The archive skips {skipped} week"
                       f"{'' if skipped == 1 else 's'} after {near}.")
            else:
                gap = f"The archive has nothing after {near} yet."
            _flash(f"Not run: the hub archived no snapshot dated "
                   f"{forecast_date}. Nearest earlier: {near}.", "warn",
                   detail=f"{gap} The graphs still show a point at that "
                   "date because they draw today's settled data. A later "
                   "snapshot would leak a week of hindsight, so it is not "
                   "offered.")
        else:
            _flash(f"Not run: no archived data for {forecast_date}; the "
                   f"archive starts at {near}.", "warn")
        return _back(request, "/forecast")
    # a file no run may read (a check that fails is said on the newest
    # week, where it asks for a confirmation: _confirmed; a file that is
    # gone is the engines' to refuse, in their own words)
    from app.core import target_file as _tf
    try:
        bad = _tf.refusal(_src) if Path(_src).is_file() else ""
    except Exception:
        bad = ""
    if bad:
        _flash(f"Not run: the hub's target file cannot be used: {bad}.",
               "warn", detail=_tf.ADVICE)
        return _back(request, "/forecast")
    # model settings, validated BEFORE the engine is claimed: a refusal
    # starts nothing. The legacy fields (season start, weeks to drop,
    # replicates, particles, same-day week) set their knob; a value outside
    # a knob's range is refused, never clamped.
    try:
        nd, extra = _knob_run_parts(
            kraw, engine, forecast_date, members, mode, aux, oracle,
            legacy={"particles": particles, "replicates": replicates,
                    "season_start": season_start,
                    "weeks_to_drop": weeks_to_drop,
                    "drop_same_day": bool(_int_field(drop_same_day))},
            override=override, reason=reason)
    except ValueError as e:                  # KnobError is a ValueError
        return _settings_refused(request, e, own)
    kspec = _knobs.spec_fields(nd)
    season_start = kspec.get("season_start", "")
    weeks_to_drop = int(kspec.get("weeks_to_drop", 0))
    replicates = int(kspec.get("replicates", RunSpec.replicates))
    particles = int(kspec.get("particles", RunSpec.particles))
    # checkboxes arrive as a list, text inputs as comma-separated strings
    locations = [x.strip() for l in locations
                 for x in str(l).split(",") if x.strip()]
    if not locations:
        _flash("Not run: select a location, or all 53 locations.",
               "warn")
        return _back(request, "/forecast")
    try:
        locs_list = _location_list(locations)
    except LookupError as e:
        unknown = str(e).split(", ")
        _flash(f"Not run: unknown location{'s' if len(unknown) > 1 else ''}: "
               f"{', '.join(unknown[:5])}.", "warn")
        return _back(request, "/forecast")
    except Exception as e:
        _flash(f"Not run: could not read the state list "
               f"({type(e).__name__}).", "error")
        return _back(request, "/forecast")
    # the per-state data choices (the Data issues box, or a re-run's
    # record): refused BEFORE the engine is claimed when a choice is not
    # one offered or when the data changed
    import json as _json
    try:
        _prior = (_json.loads(data_choices)
                  if _str_field(data_choices).strip() else None)
        if _prior is not None and not isinstance(_prior, dict):
            raise ValueError("not a dictionary")
    except ValueError:
        _flash("Not run: the recorded data choices are unreadable.",
               "error")
        return _back(request, "/forecast")
    _dc, locs_list, _why = _data_choices(forecast_date, newest, engine,
                                         locs_list, gap_fields, nd, _prior)
    if _why:
        _flash(f"Not run: {_why}", "warn")
        return _back(request, "/forecast")
    if _dc:
        extra["data_choices"] = _dc
    _sure, _why = _confirmed(
        forecast_date, newest, nd,
        str((gap_fields or {}).get("_confirm") or "")
        if isinstance(gap_fields, dict) else "")
    if _why:
        _flash(f"Not run: {_why}", "warn")
        return _back(request, "/forecast")
    if _sure:
        extra[_tf.KEY] = _sure
    if not locs_list:
        _flash("Not run: every selected location is left out in Data "
               "issues.", "warn")
        return _back(request, "/forecast")
    # busy check + claim under _engine_lock (see its comment)
    with _engine_lock:
        if _status.get("running"):
            # one that started since the check at the top
            _flash("Not run: a run is already in progress.", "warn")
            return _back(request, "/forecast")
        live_retro = sorted(x for x in retro_seasons._known_seasons()
                            if _season_status(x) in _RETRO_ACTIVE)
        if live_retro:
            _flash("Not run: a replay holds the engine ("
                   + ", ".join(live_retro) + ").", "warn",
                   detail="Stop or pause it from the Retrospective tab "
                   "first.")
            return _back(request, "/forecast")
        sb = _sandbox_live_reason()
        if sb:
            _flash(f"Not run: {sb}.", "warn",
                   detail="Stop it from the Sandbox first.")
            return _back(request, "/forecast")
        # background tasks fire after the redirect: claim NOW so the landing
        # page shows the run
        _status["running"] = "starting"
        _status.pop("stop_requested", None)
        _invalidate_scans()
        _status["started_utc"] = __import__("time").time()
        _status["run_label"] = f"{forecast_date} · queued"
    queued = False
    try:
        _status["run_label"] = f"{forecast_date} · {_scope_label(locs_list)} · queued"
        # progress denominator known now (shards grow toward it); clear the old
        # workroot so its .prog files never show. The analogue alone gets none.
        _status["workroot"] = None
        _status["expected_total"] = (len(locs_list) * int(replicates)
                                     * (2 if members == 3 else 1)
                                     if engine in ("all", "pf")
                                     and pf_state == "ready" else None)
        # particles, replicates and weeks to drop were range-checked as knobs
        # above (refused, never clamped: replicates = 0 once ran zero fits)
        # mode follows the anchor: real-time means the newest week the hub
        # holds (the live target file's, when the archive has not caught up)
        # the Forecast form shows the anchor beside the date; a model
        # page's quick run does not, so it says which week it took
        if typed_day != forecast_date and not _from_forecast_tab(request):
            _flash(f"Anchor week {forecast_date}: the newest week on or "
                   f"before {typed_day}.")
        if newest and mode == "realtime" and forecast_date != newest:
            mode = "vintage"
            extra["mode"] = mode
            _flash(f"Recorded as a vintage run: {forecast_date} is not the "
                   f"newest week ({newest}).")
        elif (newest and forecast_date == newest and mode != "realtime"
                and not no_hub):
            # the newest week IS real-time data whatever the pill said; recorded
            # so, which lets the run read the live file when it is not archived
            # (not so of the newest of the weeks that ship with FluBNF, which
            # is a past week)
            mode = "realtime"
            extra["mode"] = mode
        spec = RunSpec(engine=engine, forecast_date=forecast_date,
                       locations=locs_list,
                       season_start=season_start,
                       weeks_to_drop=weeks_to_drop,
                       weeks_to_nowcast=weeks_to_nowcast,
                       drop_same_day=bool(kspec.get("drop_same_day", False)),
                       replicates=replicates,
                       particles=particles,
                       **({"jitter": float(kspec["jitter"])}
                          if "jitter" in kspec else {}),
                       extra=extra)

        if engine in ("all", "pf", "analogue"):
            # 'analogue' = the same pipeline with the PF block skipped
            background.add_task(pipeline._run_all, spec)
            queued = True
            # the override and its reason, and the Oracle step turned off,
            # are this run's alone (a fresh decision each time, as a
            # re-run's): the form after it starts unticked and blank, with
            # the step on, and with a FluSight preset opens on that. A
            # refusal above keeps them for the retry (the step for the next
            # page only); a run the form did not post leaves the form's own
            if own:
                _last_form["submit_modified"] = False
                _last_form["modified_reason"] = ""
                _last_form.pop("oracle", None)
                _fa.forget_typed(_last_form)
        else:
            _flash(f"Not run: '{engine}' is not an available engine.",
                   "warn")
    finally:
        if not queued:
            # nothing will run (unknown engine, or a failure before the
            # task was queued): release the claim rather than wedge the
            # console; Stop does not release a "starting" claim
            _status["running"] = None
            _status["run_label"] = ""
            _status["expected_total"] = None
            _status["started_utc"] = None
    return RedirectResponse("/forecast#results", status_code=303)
