"""Retrospective (GET /retro, GET /retro/{season}): the season index and
its APIs, the run controls and the season worker, and the season page with
its playback, map swap and report APIs.

The season registry, live progress and ETA live in app/ui/retro_seasons.py,
the results preparation (finalize jobs, score caches, week map cards) in
app/ui/retro_prep.py. POST /retro/stop and POST /retro/run stay above GET
/retro/{season}: the first route a path matches names the Allow header of
a wrong-method request. An APIRouter server.py includes last of the tabs.

Sections (in order): the index and its APIs (retro_index,
api_retro_progress, api_retro_startover, retro_archive_delete) | results
status (api_retro_results_status, _RESULTS_GRACE_S) | the season worker and
run controls (_retro_bg, _refused, retro_stop, retro_season_stop/pause/
resume, retro_run) | bundle import (retro_import) | the season page, its
rescore (a POST) and its APIs (retro_results, retro_rescore,
api_retro_playback, api_retro_mapswap, _season_report)
| bundle export (_export_bundle, retro_season_export).
"""
from __future__ import annotations

import re
import time
from contextlib import ExitStack
from datetime import date
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import (FileResponse, HTMLResponse,
                               PlainTextResponse, RedirectResponse)

from app.core.runs import RunSpec, fmt_hms
from app.ui import (pipeline, retro_prep, retro_seasons, run_marker, source,
                    templating)
from app.ui.forms import (_knob_form, _knob_panel, _knob_raw, _knobs,
                          _str_field)
from app.ui.retro_prep import (_job_covered, _relwis_figures, _results_jobs,
                               _retro_map_models,
                               _scores_df, _scores_scoreable_fast,
                               _week_map_cards_by_model)
from app.ui.retro_seasons import (_RETRO_ACTIVE, _archive_progress,
                                  _is_sealed_root, _live_root,
                                  _retro_claim_at, _retro_status, _retro_stop,
                                  _sealed_label, _season_status,
                                  _valid_archive, _valid_season, _valid_view)
from app.ui.shared import (_back, _flash, _invalidate_scans,
                           _refuse_if_restart_pending, _sandbox_live_reason)
from app.ui.state import REPO, _engine_lock, _status
from app.ui.templating import (_member_colors, _name_fn, _names_for_root,
                               templates)
from app.ui.versions import RUNNING_SHA, VERSIONS

router = APIRouter()


# === Retrospective (season registry and progress: retro_seasons.py) ===
class _RetroStopRequested(Exception):
    """Raised inside the season worker between weeks when a stop was asked."""


# === Retrospective index (/retro) and its APIs -> retro.html ===
def _from_locations_table(pick, default):
    """`pick(frame)` on the hub's locations table, then on the packaged copy
    (for a hub not cloned yet); `default` when neither parses or yields."""
    import pandas as pd
    from flubnf.settings import LOCATIONS
    for src in (LOCATIONS, REPO / "flubnf/data/locations.csv"):
        try:
            v = pick(pd.read_csv(src, dtype=str))
            if v is not None:
                return v
        except Exception:
            continue
    return default


def _retro_state_names() -> list:
    """State list for the retro form; packaged locations table when the hub
    is not cloned yet."""
    return _from_locations_table(
        lambda locs: list(locs.location_name[(locs.location.str.len() == 2)
                                             & (locs.abbreviation != "US")]),
        [])


def _retro_national_name() -> str:
    """The hub's location_name for the national row (as truth and the
    forecast path name it); falls back to the FIPS code."""
    from app.core import us_national as usn

    def pick(locs):
        hit = locs.location_name[locs.abbreviation == "US"]
        return str(hit.iloc[0]) if len(hit) else None
    return _from_locations_table(pick, usn.US_FIPS)


def _panel6_label() -> str:
    """The panel scope's option: its states' abbreviations, sorted for
    reading (the run itself keeps PANEL6's order)."""
    from app.core.retro_settings import PANEL6

    def pick(locs):
        hit = sorted(locs.abbreviation[locs.location_name.isin(PANEL6)])
        return hit if len(hit) == len(PANEL6) else None
    abbrs = _from_locations_table(pick, None)
    return "6-state panel" + (f" ({', '.join(abbrs)})" if abbrs else "")


def _whole(text, default: int) -> int:
    """A form field as the cost line reads it (retro_progress.js
    FluBNFRetroCost): digits are their number, anything else (blank
    included) is `default`."""
    import re
    t = str(text if text is not None else "").strip()
    return int(t) if re.fullmatch(r"[0-9]+", t) else default


#: what a browser's number box holds, and so posts: its text when that is
#: HTML's valid floating-point number, else blank (retro_progress.js
#: boxValue)
_HTML_FLOAT = r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"


def _runners(text, default: int):
    """The runners box as the run's POST reads what the box posts
    (retro_run; retro_progress.js runners): stripped, commas dropped,
    blank is `default`, else Python's int(); None for what the POST
    refuses ("2e0", "2.0", "1e1": not a whole number), so the option gets
    no figure for a run that will not start. A text the box cannot hold
    ("abc") is blank there, and so posts blank: the default (review of
    #93 at d160002b, finding 5)."""
    import re
    t = str(text if text is not None else "")
    if not re.fullmatch(_HTML_FLOAT, t):
        t = ""
    t = t.strip().replace(",", "")
    if not t:
        return default
    try:
        return int(t)
    except ValueError:
        return None


def _priced_start(typed, cost: dict) -> str | None:
    """The season start the Settings form's cost counts weeks from, as the
    page's script reads the box (retro_progress.js startOf): a typed date,
    or the season's own for a box that is blank (as a date box is when
    given anything but a date); None, so no figure, for a date the run
    refuses (not before the first week, or before the season's floor).
    `cost`: the season's entry in _form_costs."""
    t = str(typed or "").strip()
    if not re.fullmatch(r"\d{4,}-\d{2}-\d{2}", t, re.ASCII):
        return cost.get("start", "")
    try:
        if len(t) == 10:
            date.fromisoformat(t)
    except ValueError:
        return cost.get("start", "")
    weeks = cost.get("weeks") or []
    return t if weeks and cost["floor"] <= t < weeks[0] else None


def _form_costs(seasons: list, form: dict, state_names: list,
                knob_panel: dict) -> dict:
    """What the Settings form needs to price the Oracle preset (F53):
    estimates.page_params for static/estimate.js; per season its start,
    the earliest Season start it takes ("floor"), its weeks and, when the
    live tree holds part of an Oracle replay that can be resumed, the weeks
    a resume would run ("left"); this computer's recorded ratio; the
    option's words for the form as first shown (the page's script recomputes
    them on every change, by the same rule); and the panel's size, which the
    script counts for it."""
    from app.core import estimates
    from app.core import retro as _retro
    from app.core.engines.pf import DEFAULT_SHARD_WIDTH, SHARD_WIDTH_CAP
    from app.core.retro_settings import PANEL6
    ratio, _n = retro_seasons._own_cost_ratio()
    costs = {}
    for s in seasons:
        name = s["name"]
        weeks = list(_retro.season_vintages(name))
        live, left = _live_root(name), None
        if (weeks and not s.get("resume_refused")
                and retro_seasons._weeks_done(live)
                and retro_seasons._oracle_settings(_retro.read_meta(live))):
            rest = [w for w in weeks if not _retro.week_done(live, w)]
            if 0 < len(rest) < len(weeks):
                left = rest
        costs[name] = {"start": _retro.season_bounds(name)[0],
                       "floor": _retro.season_start_floor(
                           name, live if left else None),
                       "weeks": weeks, "left": left}
    # the form as the page first shows it (retro.html)
    names = [s["name"] for s in seasons]
    season = form.get("season") if form.get("season") in names else (
        names[0] if names else "")
    scope = form.get("locations")
    if scope == "all":
        n = len(state_names)
    elif scope == "custom":
        picked = set(form.get("custom_locations") or ())
        n = sum(1 for l in state_names if l in picked)
    else:
        n = len(PANEL6)
    if n and str(form.get("national", "1")) != "0":
        n += 1
    rows = {r["key"]: r for g in (knob_panel or {}).get("groups", ())
            for r in g.get("rows", ())}

    def knob(key, fallback):
        # as the page's script reads it (retro_progress.js knobWhole) and
        # the server's check does (knobs._coerce): blank is the default;
        # None, so no figure, for what the check refuses (review 3 of #93,
        # re-check R5)
        import re
        r = rows.get(key) or {}
        t = str(r.get("value") if r.get("value") is not None else "").strip()
        if not t:
            return _whole(r.get("default"), fallback)
        if not re.fullmatch(r"[+-]?[0-9]+",
                            t.replace(",", "").replace("_", "").strip()):
            return None
        try:
            return int(_knobs._coerce(_knobs.BY_KEY[key], t, None))
        except _knobs.KnobError:
            return None
    # the runners as the POST would start them (1 to the cap), None for a
    # width it refuses
    width = _runners(form.get("width"), DEFAULT_SHARD_WIDTH)
    if width is not None:
        width = max(1, min(width, SHARD_WIDTH_CAP))
    c = costs.get(season) or {}
    weeks = c.get("left") or c.get("weeks") or []
    start = _priced_start(
        (rows.get("run.season_start") or {}).get("value"), c)
    reps = knob("pf.replicates", RunSpec.replicates)
    particles = knob("pf.particles", RunSpec.particles)
    words = "" if None in (reps, particles, width, start) else (
        retro_seasons._cost_words(
            weeks, start, n * reps, particles, width, ratio,
            len(c["left"]) if c.get("left") else 0))
    return {"est": estimates.page_params(DEFAULT_SHARD_WIDTH),
            "rt_costs": costs, "rt_ratio": ratio, "pf_cost": words,
            "panel6_n": len(PANEL6)}


@router.get("/retro", response_class=HTMLResponse)
def retro_index(request: Request, dataset: str = "", tab: str = ""):
    """Two views (retro.html): the FluSight hub's seasons, or your data's
    (tab=own, or dataset=<id>): the replay of a stored dataset. tab=own
    opens the dataset last opened, or with none the way to the upload
    box."""
    from app.core import retro as _retro
    from app.core.retro import available_seasons, season_vintages
    # the own-data replays: their own tab, never beside the hub seasons
    from app.ui import datasets_ui as _dsu, source as _source
    own_tab = bool(dataset) or tab == "own"
    if own_tab:
        # a dataset whose files are incomplete: said, and a whole one
        # opened (choices() leaves it out)
        ds = _dsu.get_dataset(dataset) if dataset else None
        why = _dsu.damaged(ds) if ds is not None else ""
        if why or (dataset and ds is None):
            _flash(why or "That dataset is not stored.", "warn")
        ids = [i for i, _ in _dsu.choices()]
        # tab=own, or a dataset since deleted: the one last opened, else
        # the first stored
        if ids and dataset not in ids:
            return RedirectResponse(f"/retro?dataset={_source.pick(ids)}",
                                    status_code=303)
        if dataset and not ids:
            return RedirectResponse("/retro?tab=own", status_code=303)
    if own_tab:
        return templates.TemplateResponse(request, "retro.html", {
            **_dsu.retro_context(dataset),
            **_source.page(_source.OWN, dataset), "active": "Retrospective",
            "own_tab": True, "seasons": []})
    seasons = []
    # newest first: the season list and the Settings form's select (whose
    # first option is the one selected)
    for s in sorted(available_seasons(), reverse=True):
        total = len(season_vintages(s))
        prog = retro_seasons._retro_progress(s)
        status = prog["status"]
        # the live replay's tree while it runs or has weeks, else the
        # season's best (a sealed record): its facts, never a mix
        root, is_seal = retro_seasons._card_root(s, status)
        done = retro_seasons._weeks_done(root)
        # head scores: one relWIS per scored model
        _summ = _retro.run_summary(root)
        rel = _summ.get("headline_rel")
        rels = _summ.get("headline_rels") or ({"": rel} if rel is not None
                                              else {})
        # weeks the season gained after this replay finished (hub archive
        # or shipped snapshots): Resume runs them (retro_seasons._retro_progress)
        added = list(prog.get("added") or [])
        # one-click resume from the LIVE root's record (never the seal's):
        # a stopped or interrupted replay, or a finished one that gained weeks
        # and only one the server would take
        resume_fields = refused = None
        if status in ("stopped", "interrupted") or (status == "done"
                                                    and added):
            refused = None if is_seal else _resume_refusal(s)
            resume_fields = None if refused else _retro.resume_form_fields(
                _retro.read_meta(_live_root(s)))
        seasons.append({"name": s, "total": max(total, int(prog.get("total") or 0)),
                        "done": done,
                        "added": added, "added_n": len(added),
                        "seal": is_seal,
                        "seal_label": _sealed_label(root) if is_seal else "",
                        "rel": rel, "rels": rels,
                        # this tree's: a sealed record stores the bare
                        # filter under pf, a modified replay says so
                        "names": _names_for_root(root),
                        "scored_weeks": _summ.get("scored_weeks") or 0,
                        "scores_as_of": (retro_prep.scores_as_of(root)
                                         if rels else ""),
                        "resume_fields": resume_fields,
                        "resume_refused": refused,
                        # why a season stopped on its own (an engine build
                        # changed mid-replay); "" for a user's Stop
                        "stop_reason": (str(_retro.read_meta(_live_root(s))
                                            .get("stop_reason") or "")
                                        if status == "stopped" else ""),
                        "settings": prog["settings"],
                        "archives": retro_seasons._archive_entries(s),
                        "status": status,
                        "running": status in ("running", "stopping"),
                        "paused": status == "paused",
                        "active": status in _RETRO_ACTIVE,
                        "elapsed_s": prog["elapsed_s"],
                        "mean_s": prog["mean_s"],
                        "weeks_measured": prog["weeks_measured"],
                        "eta_s": prog["eta_s"],
                        "finished_utc": prog["finished_utc"],
                        "scored": (root / "scores.json").exists()})
    from app.core.engines.pf import DEFAULT_SHARD_WIDTH, SHARD_WIDTH_CAP
    # the form as last posted; its panel opens once after its own refusal
    form = dict(_last_retro_form)
    _last_retro_form.pop("ms_refused", None)
    state_names = _retro_state_names()
    # a half-installed engine cannot run the Oracle preset either
    engine_ok = pipeline._pf_engine_state() == "ready"
    # the panel counts only what the page's script counts for the engine
    # the select shows (retro.html): the analogue alone when remembered,
    # or when the engine is not ready and the Oracle preset was not asked
    # for; else the Oracle preset, which runs both members
    asked = _knobs.ENGINE_MEMBERS.get(form.get("engine"))
    shown = (_knobs.GH_ONLY if asked == _knobs.GH_ONLY
             or (not engine_ok and asked != _knobs.PF_ONLY) else _knobs.BOTH)
    knob_panel = _knob_panel("retro", form, engine=shown)
    # the Oracle option's cost: display only, so a fault here (a posted
    # form is remembered before it is checked, and can carry any number)
    # leaves the option without its figure rather than the page without
    # its form, as the Forecast page's time line does
    try:
        costs = _form_costs(seasons, form, state_names, knob_panel)
    except Exception:
        costs = {}
    return templates.TemplateResponse(request, "retro.html",
                                      {**_source.page(_source.HUB),
                                       "active": "Retrospective",
                                       "own_tab": False, "seasons": seasons,
                                       "state_names": state_names,
                                       "default_width": DEFAULT_SHARD_WIDTH,
                                       "width_cap": SHARD_WIDTH_CAP,
                                       "form": form,
                                       "knob_panel": knob_panel,
                                       "panel6_label": _panel6_label(),
                                       # the Oracle preset's cost (F53)
                                       **costs,
                                       # nothing replayed, running, kept or
                                       # imported here yet (F46)
                                       "no_replays": not any(
                                           s["done"] > 0 or s["active"]
                                           or s["status"] or s["archives"]
                                           for s in seasons),
                                       "engine_ok": engine_ok,
                                       # the switch to the private engine
                                       # when the default is missing and
                                       # the fallback is installed here
                                       "engine_fallback":
                                       templating._engine_fallback_hint()})


@router.get("/api/retro/progress")
def api_retro_progress(season: str = ""):
    """Live retro progress for the tickers: one season, or every season
    with a record or claim (polled, so a guard modal is not wiped)."""
    from app.core.retro import available_seasons
    if season:
        if not _valid_season(season):
            return {}
        return {season: retro_seasons._retro_progress(season)}
    out = {}
    for s in available_seasons():
        p = retro_seasons._retro_progress(s)
        if p["status"] or p["done"]:
            out[s] = p
    return out


@router.get("/api/retro/startover")
def api_retro_startover(season: str = ""):
    """What pressing Run on this season would do, from the LIVE root only.

    weeks == 0: Run starts with no prompt. Exception: an empty live tree
    under a shown SEALED run returns sealed=True with the sealed weeks, so
    the client prompts (choices: cancel or a fresh replay)."""
    from app.core import retro
    from app.core.retro import season_vintages
    if not _valid_season(season):
        return {"season": season, "weeks": 0, "total": 0, "complete": False,
                "added": 0,
                "elapsed_s": None, "elapsed_hms": "", "finished": "",
                "status": "", "active": False, "archives": 0,
                "sealed": False, "resume_refused": ""}
    root = _live_root(season)
    s = retro.run_summary(root)
    total = len(season_vintages(season))
    status = _season_status(season)
    sealed = False
    if not s["weeks"]:
        shown_root, is_seal = retro_seasons._season_root(season)
        if is_seal and retro_seasons._weeks_done(shown_root):
            sealed = True
            s = retro.run_summary(shown_root)
    # weeks the season's list gained after this run finished: a Resume
    # runs only those (the prompt says so)
    prog = retro_seasons._retro_progress(season)
    return {"season": season,
            "sealed": sealed,
            "weeks": s["weeks"],
            "total": total,
            "added": len(prog.get("added") or []) if not sealed else 0,
            # why Resume would be refused, so the prompt does not offer it
            "resume_refused": ("" if sealed or status in _RETRO_ACTIVE
                               else (_resume_refusal(season) or [""])[0]),
            "complete": bool(total and s["weeks"] >= total),
            "elapsed_s": s["elapsed_s"],
            # blank rather than a fabricated 0:00:00
            "elapsed_hms": (fmt_hms(s["elapsed_s"])
                            if s["elapsed_s"] and s["elapsed_s"] >= 1.0
                            else ""),
            "finished": retro.utc_human(s["finished_utc"]
                                        or s["started_utc"]),
            "status": status,
            "active": status in _RETRO_ACTIVE,
            "archives": len(retro_seasons._archive_entries(season))}


@router.post("/retro/{season}/archive/{stamp}/delete")
def retro_archive_delete(request: Request, season: str, stamp: str,
                         confirm: str = Form("")):
    """Delete one archived run permanently: well-formed ids, season not
    replaying, confirmation names the season. The live season is never
    touched."""
    from app.core import retro
    _invalidate_scans()
    if not _valid_season(season) or not _valid_archive(stamp):
        _flash("Not deleted: unrecognized season or archive.", "warn")
        return _back(request, "/retro")
    if _season_status(season) in _RETRO_ACTIVE:
        _flash(f"Not deleted: {season} is replaying; stop it first.", "warn")
        return _back(request, "/retro")
    if confirm != season:
        _flash("Not deleted: the deletion was not confirmed.", "warn")
        return _back(request, "/retro")
    p = retro.archive_dir(retro_seasons.RETRO_ROOT, season, stamp)
    if not (p.is_dir() or p.is_symlink()):
        _flash(f"Not deleted: no archived {season} run from "
               f"{retro.stamp_human(stamp)}.", "warn")
        return _back(request, "/retro")
    from app.core import replay_bundle
    # an imported run by where it came from, an archived one by when
    what = (f"the {season} run {replay_bundle.imported_label(p)}"
            if replay_bundle.imported_label(p) else
            f"the archived {season} run from {retro.stamp_human(stamp)}")
    # Storage's one barrier: the sealed records, the hub clone and
    # FLUBNF_PROTECT_ROOTS (a link into one of them too). Checked first,
    # so a refused delete stops no warm, as the Run form's discard does
    from app.ui.routes.storage import _storage_protected
    if _storage_protected(p):
        _flash(f"Not deleted: {what} is in a protected folder, which the "
               "console never deletes.", "warn")
        return _back(request, "/retro")
    # its results may still be written (a results page opened it): a
    # delete meanwhile could fail half way. Marked first, so no results
    # page starts a finalize on it from here on (retro_prep._removing)
    with retro_prep._removing(p) as busy:
        if busy == retro_prep._ALREADY_REMOVING:
            # a second delete at once, or an import replacing the run:
            # the first goes on and says so
            _flash(f"Not deleted: {what} is {busy}.", "warn",
                   detail="Nothing else changed.")
            return _back(request, "/retro")
        if busy:
            _flash(f"Not deleted: the {busy} of {what} are still being "
                   "prepared.", "warn", detail="Try again in a minute.")
            return _back(request, "/retro")
        # its week maps may still be written (a results page opened it):
        # a delete meanwhile could fail half way. Under the mark, so no
        # finalize starts a new warm once this one is stopped
        if not retro_prep._stop_warm(p):
            _flash(f"Not deleted: the week maps of {what} are still being "
                   "prepared.", "warn", detail="Try again in a minute.")
            return _back(request, "/retro")
        weeks = retro.run_summary(p)["weeks"]
        size_h = retro.human_bytes(retro.dir_size(p))
        try:
            retro.delete_tree(p)
        except Exception as e:
            _flash(f"Could not delete the archived {season} run: "
                   f"{type(e).__name__}: {str(e)[:160]}.", "error",
                   detail="Nothing else changed.")
            return _back(request, "/retro")
    _flash(f"Deleted {what}: {weeks} week"
           f"{'' if weeks == 1 else 's'}, {size_h} freed.", "ok",
           detail=f"The live {season} season was not touched.")
    return _back(request, "/retro")


# === Retrospective: results status (preparation: retro_prep.py) ===
#: grace wait before the results route renders the preparing state (small
#: seasons and test trees finish inside it)
_RESULTS_GRACE_S = 1.5


@router.get("/api/retro/{season}/results_status")
def api_retro_results_status(season: str, archive: str = ""):
    """The preparing state's poll: is the finalize job still working, in
    which phase, and its step as the page says it ("step": the phase in
    plain words with the week it is on). Never starts work (the results
    page does)."""
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return {"pending": False, "error": "unrecognized archive"}
    if not _valid_season(season):
        return {"pending": False, "error": "unrecognized season"}
    root, _is_seal = retro_seasons._season_root(season, archive)
    job = _results_jobs.get(str(root))
    if job and not job["done"].is_set():
        return {"pending": True, "phase": job["phase"],
                "step": retro_prep.job_step(job),
                "elapsed_s": round(time.time() - job["t0"], 1)}
    return {"pending": False, "error": (job or {}).get("error", "")}


# === Retrospective: season worker and run controls ===
@run_marker.marks("season replay", ident=lambda season, *a, **k: season)
def _retro_bg(season: str, locations: list, width: int,
              replicates: int = 3, particles: int = 10_000,
              settings: dict | None = None, engine: str = "pf",
              week_extra=None, drop_same_day: bool = False):
    """The season worker. `settings` is the form's choices (scope label,
    engine preset); run_season records them with the rest in run_meta.json
    before the first week. A Stop pressed since the claim is this replay's
    own (retro_run cleared any older flag), so nothing starts."""
    from app.core import retro
    retro.ON_HOLD = run_marker.paused  # a pause shows in the run marker
    root = retro_seasons.RETRO_ROOT / season
    if _retro_status.get(season) != "stopping":
        _retro_status[season] = "running"
    guard = pipeline._sleep_guard()  # overnight replays must outlive the lid
    try:
        if season in _retro_stop:
            raise _RetroStopRequested()
        def _tick(_asof):
            # called after every week: the clean stop point
            if season in _retro_stop:
                raise _RetroStopRequested()
        # model knobs ride in week_extra and settings (None/False/absent
        # on a shipped replay: the call is as it always was)
        kx = {}
        if week_extra is not None:
            kx["week_extra"] = week_extra
        if drop_same_day:
            kx["drop_same_day"] = True
        retro.run_season(root, season, locations, replicates=replicates,
                         particles=particles, width=width, progress=_tick,
                         settings=settings, engine=engine, **kx)
        # finalize (score, national aggregate, playback caches) BEFORE the
        # season reads done, via the shared job registry
        job = retro_prep._ensure_results_job(root, season)
        job["done"].wait()
        if job.get("seconds"):
            retro.record_finalize(root, job["seconds"])
        if job["error"]:
            _retro_status[season] = f"error: {job['error'][:150]}"
        else:
            _retro_status[season] = "done"
    except (_RetroStopRequested, retro.SeasonStopped,
            retro.EngineBuildChanged):
        # completed weeks stay; the results page scores whatever exists
        # (an engine changed mid-replay records its reason in the run record)
        _retro_status[season] = "stopped"
    except Exception as e:
        _retro_status[season] = f"error: {str(e)[:150]}"
    finally:
        _retro_stop.discard(season)
        _invalidate_scans()
        # flags are requests: a leftover one would stop the NEXT replay
        retro.clear_own_flags(root)
        if guard is not None:
            try:
                guard.terminate()
            except Exception:
                pass


def _with_national(national) -> bool:
    """A posted form's `national`: fit US too."""
    return str(national).strip().lower() not in ("0", "false", "no", "off",
                                                 "")


def _posted_names(locations: str, custom_locations, national) -> list:
    """The locations a posted scope means; [] for a custom one with none
    checked. US rides on every scope unless `national` says states only."""
    from app.core import us_national as usn
    all_states = _retro_state_names()
    if locations == "all":
        names = list(all_states)
    elif locations == "custom":
        # a resumed run resubmits its list verbatim, US included
        names = [n for n in custom_locations
                 if n in set(all_states) or usn.is_us(n)]
        if not names:
            return []
    else:
        # in PANEL6's order: the run record and every week's manifest keep it
        from app.core.retro_settings import PANEL6
        names = list(PANEL6)
    if _with_national(national):
        names = usn.with_us(names, _retro_national_name())  # idempotent
    return names


def _posted_settings(season: str, engine: str, raw: dict, legacy: dict,
                     resumed: Path | None) -> dict:
    """The model settings a posted form means (knobs.resolve), or ValueError
    in words. `resumed`: the tree a resume would go on with, else None."""
    from app.core import retro
    vints = retro.season_vintages(season)
    nd = _knobs.resolve(raw, "analogue" if engine == "analogue" else "all",
                        scope="retro",
                        forecast_date=(vints[0] if vints else None),
                        legacy=legacy)
    retro.check_season_start(nd, season, resumed)
    return nd


def _as_replayed(meta: dict, nd: dict) -> dict:
    """The settings `nd` without the zero-anchor rule where it is the one a
    tree from before the rule ran by: such a tree did what abstain does."""
    from app.core import missing as _missing
    key, legacy = _missing.ZERO_ANCHOR_KEY, _missing.ZERO_ANCHOR_LEGACY
    had = _knobs.legacy_settings_knobs((meta or {}).get("settings") or {})
    if key not in had and nd.get(key, legacy) == legacy:
        return {k: v for k, v in nd.items() if k != key}
    return nd


def _tree_refusal(season: str, live: Path, engine: str, asked: dict,
                  names: list) -> tuple[str, str] | None:
    """Why the replay in `live` is not resumed with these settings, as (what
    differs, what to do), or None where it is. One rule for the form, which
    says both, and for the pages that offer Resume (_resume_refusal). It
    asks what run_season asks, in its order, reads the tree and writes
    nothing."""
    from app.core import retro
    existing = retro_seasons._weeks_done(live)
    held = f"{season} has {existing} week{'' if existing == 1 else 's'} "
    over = "archive or discard the existing results to replay the season."
    # one configuration per tree: completed weeks were built with the
    # recorded model settings (a pre-registry record: its particles and
    # replicates); a different set starts over
    meta = retro.read_meta(live) or {}
    prior = meta.get("settings") or {}
    nd = _as_replayed(meta, asked)
    # never resume a tree with the other engine preset (weeks would be
    # skipped as done or mislabeled); the record says what ran
    was = str(prior.get("engine") or "pf")
    if was != engine:
        return (f"{held}from the {retro_engine_label(was)} preset",
                f"The {retro_engine_label(engine)} preset cannot resume "
                f"them. {over.capitalize()}")
    # nor the other way of the Oracle step, other donors or another form of
    # drawing on them
    step = (retro.stored_oracle_step(live, prior)
            if retro.pf_ran(engine) else None)
    mixed = retro.member_change(live, prior, engine, _replay_week_extra(nd),
                                nd)
    if mixed:
        # a command only where it would be taken: no command runs another
        # form
        flags = ("" if retro.groundhog_form_change(
                     prior, retro.replayed_form(prior))
                 else retro.command_line_flags(prior, step))
        return (f"{held}{mixed[1]}",
                "Resuming would mix two models in one season. "
                + (f"Finish it from the command line, flubnf retro run "
                   f"{season} {flags}, or {over}" if flags
                   else over.capitalize()))
    # nor another model setting, by value (retro.settings_change)
    moved = retro.settings_change(prior, _knobs.jsonable(nd), engine, step)
    if moved and moved[0] == "default":
        return (f"{held}{moved[1]}",
                f"Set the value they ran at to resume them, or {over}")
    if moved:
        had = _knobs.legacy_settings_knobs(prior)
        return (f"{held}with other model settings",
                "They were replayed with "
                f"{_settings_words(had, side='recorded')}; this run asks for "
                f"{_settings_words(asked, side='asked')}. Resuming would mix "
                f"two configurations in one season. {over.capitalize()}")
    # nor with another location scope
    change = retro.location_scope_change(prior.get("locations"), names)
    if change:
        return (f"{held}{change}",
                "Resuming would mix two location scopes in one season. "
                f"{over.capitalize()}")
    # nor on another engine build: weeks fitted by two engines would be
    # scored as one
    change = retro.engine_build_change(prior, engine)
    if change:
        # the engine the season began on (a record with no build was fitted
        # by the private engine) against this machine's
        from app.core import engine_build as _eb
        began = _eb.engine_of(prior.get("engine_build"))
        remedy = (f"To finish it on the {began} engine it began on: "
                  f"{_eb.switch_step(began)}; or archive or discard the "
                  "existing results to replay it on this one."
                  if began != _eb.engine_of(_eb.engine_build()) else
                  f"Switch the engine back, or {over}")
        return (f"{held}that {change}",
                "Resuming would mix two engine builds in one season. "
                + remedy)
    return None


def _resume_refusal(season: str) -> tuple[str, str] | None:
    """Why the season's own replay cannot be resumed as it was run, for the
    pages that offer it, and what to do instead (_tree_refusal's pair), or
    None where Resume would go on with it. The question is the one Resume
    posts (retro.resume_form_fields), put to the form's own check. A replay
    with no finished week, or whose record names no scope, is never refused
    here."""
    from app.core import retro
    live = _live_root(season)
    if not retro_seasons._weeks_done(live):
        return None
    post = retro.resume_form_fields(retro.read_meta(live))
    if not post:
        return None
    engine = post.get("engine", "pf")
    try:
        nd = _posted_settings(
            season, engine, _knob_raw({}, post.get("knobs", "")),
            {k: str(post[k]) for k in ("particles", "replicates")
             if k in post}, live)
    except ValueError as e:
        return (f"its settings are refused now ({e})",
                "Archive or discard the existing results to replay the season.")
    why = _tree_refusal(season, live, engine, nd, _posted_names(
        post["locations"], post["custom_locations"], post["national"]))
    # no run is asking on these pages
    return why and (why[0].replace("; this run ", "; a resume "), why[1])


def _replay_week_extra(nd: dict):
    """The week_extra a replay of the form's model settings `nd` runs; with
    none that travel in a week, the shipped preset (run_season's default)."""
    from app.core import knobs as _knobs
    from app.core.engines import analogue as _an
    pick = _knobs.aux_choice(nd, _an.SHIPPED_AUX)
    return _knobs.retro_week_extra(
        _an.aux_preset(pick) if pick else _an.bare_analogue, nd)


#: the Settings form as last posted (this console session): the page shows
#: it again, so a refusal or a run never resets every choice; "ms_refused"
#: (one-shot) opens the Model settings panel on its own refusal
_last_retro_form: dict = {}


def _remember_retro_form(**fields) -> None:
    """Keep the posted Settings form for the page (_last_retro_form)."""
    try:
        knob_vals = _knob_raw(fields.pop("knob_fields"), fields.pop("knobs"))
    except ValueError:                   # refused below, with the reason
        knob_vals = {}
    _last_retro_form.clear()
    _last_retro_form.update(fields, knobs=knob_vals)


def _season_start_typed(season, season_start) -> str:
    """The Model settings panel's Season start as the user set it: ""
    when the box holds what the panel's script fills in by itself
    (model_settings.js seasonDefault: August 1 of the chosen season's
    first year), which the browser posts with every run. That value is
    the replay's default, never a change (the Forecast tab's twin is
    forms._season_auto)."""
    ss = _str_field(season_start).strip()
    m = re.match(r"^(\d{4})-", _str_field(season))
    return "" if m and ss == f"{m.group(1)}-08-01" else ss


def _refused(msg: str, detail: str = "",
             kind: str = "warn") -> RedirectResponse:
    """Flash why a control request did nothing and go back to the index
    (a refusal warns; a failure passes kind="error")."""
    _flash(msg, kind, detail=detail)
    return RedirectResponse("/retro", status_code=303)


def _request_season_stop(season: str) -> None:
    """Ask a replaying season to stop. A replay this console did not start
    (`flubnf retro`) gets a claim time too, so its "stopping" ends when its
    record says it has."""
    from app.core import retro
    _retro_stop.add(season)
    _retro_status[season] = "stopping"
    _retro_claim_at.setdefault(season, time.time())
    retro.request_stop(_live_root(season))


@router.post("/retro/stop")
def retro_stop():
    """Stop every live replay after the fits in flight (polled between fits):
    each season known here, by this console's claims or by its run record.
    Finished fits are kept and a restart resumes there. Paused seasons stop
    too (request_stop clears the pause)."""
    _invalidate_scans()
    stopping = []
    for season in retro_seasons._known_seasons():
        if _season_status(season) not in ("running", "paused"):
            continue
        _request_season_stop(season)
        stopping.append(season)
    if stopping:
        _flash("Stopping " + ", ".join(sorted(stopping)) + " after the "
               "fits in flight.", "ok",
               detail="Completed weeks and finished fits are kept; the "
               "replay resumes from there next time.")
    return RedirectResponse("/retro", status_code=303)


@router.post("/retro/{season}/stop")
def retro_season_stop(request: Request, season: str):
    """Stop ONE season after the fits in flight. Finished fits are
    checkpointed and a half-week never writes samples.json. A second Stop
    while a worker still holds the season asks again and changes nothing
    else: the season stays "stopping", so nothing else starts beside it."""
    from app.core import retro
    _invalidate_scans()
    if not _valid_season(season):
        _flash("Not stopped: unrecognized season name.", "warn")
        return _back(request, "/retro")
    if _season_status(season) not in _RETRO_ACTIVE:
        _flash(f"Nothing to stop: {season} is not replaying.", "warn")
        return _back(request, "/retro")
    if _season_status(season) in ("running", "paused"):
        _request_season_stop(season)
        _flash(f"Stopping {season} after the fits in flight.", "ok",
               detail="Completed weeks and finished fits are kept; Run "
               "resumes from there.")
    elif retro_seasons._worker_live(season):
        _request_season_stop(season)
        _flash(f"{season} is already stopping.",
               detail="It ends after the fits in flight. Completed weeks and "
               "finished fits are kept.")
    else:
        # not replaying: resolve now, never leave an orphan "stopping" claim
        _retro_status[season] = "stopped"
        _retro_stop.discard(season)
        retro.clear_flags(_live_root(season))
        _flash(f"{season} was not replaying; it is marked stopped.",
               detail="Run will start it fresh or resume it.")
    return _back(request, "/retro")


@router.post("/retro/{season}/pause")
def retro_season_pause(request: Request, season: str):
    """Hold after the fits in flight (polled between fits). The worker and
    its sleep guard stay alive."""
    from app.core import retro
    _invalidate_scans()
    if not _valid_season(season):
        _flash("Not paused: unrecognized season name.", "warn")
        return _back(request, "/retro")
    if _season_status(season) not in ("running", "paused"):
        _flash(f"Nothing to pause: {season} is not replaying.", "warn")
        return _back(request, "/retro")
    retro.request_pause(_live_root(season))
    _flash(f"Pausing {season} after the fits in flight.", "ok",
           detail="The replay holds; Resume continues it.")
    return _back(request, "/retro")


@router.post("/retro/{season}/resume")
def retro_season_resume(request: Request, season: str):
    """Release a hold, or a pause asked for and not yet reached; the elapsed
    clock resumes, not restarts."""
    from app.core import retro
    _invalidate_scans()
    if not _valid_season(season):
        _flash("Not resumed: unrecognized season name.", "warn")
        return _back(request, "/retro")
    if _refuse_if_restart_pending(
            "Not resumed", more="The replay's finished weeks are kept, and "
            "the reopened app resumes it from them."):
        return _back(request, "/retro")
    status = _season_status(season)
    if status != "paused" and not (
            status == "running"
            and retro.pause_path(_live_root(season)).exists()):
        _flash(f"Not resumed: {season} is not paused.", "warn",
               detail="" if status in _RETRO_ACTIVE else
               "To go on with a stopped replay, use Resume on its card or "
               "Run in the form.")
        return _back(request, "/retro")
    retro.clear_pause(_live_root(season))
    _flash(f"Resuming {season}.", "ok")
    return _back(request, "/retro")


@router.post("/retro/run")
def retro_run(background: BackgroundTasks, season: str = Form(...),
              locations: str = Form("panel6"),
              custom_locations: list = Form([]),
              national: str = Form("1"),
              # as typed: the knob parser refuses a non-number in words
              particles: str = Form("10000"),
              replicates: str = Form("3"),
              width: str = Form(""),
              engine: str = Form("pf"),
              mode: str = Form("resume"),
              confirm: str = Form(""),
              # the Model settings panel: knob.<key> fields, or the JSON
              # record a one-click resume posts; the same-day week's and
              # the season start's knobs under their older field names
              drop_same_day: str = Form(""),
              season_start: str = Form(""),
              knobs: str = Form(""),
              knob_fields: dict = Depends(_knob_form)):
    """Start (or resume) a season replay.

    `national`: fit US too (default, like the Forecast tab); "0" = states
    only (a resumed 52-jurisdiction run posts its recorded answer).

    `mode`, the only way an existing season tree is moved or removed:

      resume   completed weeks are kept and skipped
      archive  move the current tree to a timestamped sibling, then run clean
      discard  delete the current tree (confirmation required), then run clean
    """
    from app.core import retro
    from app.core.retro import available_seasons
    _invalidate_scans()
    # the script's own fill is the default: never recorded, never kept
    # on the form as a typed date
    season_start = _season_start_typed(season, season_start)
    # every field the panel shows, its older names included (forms.
    # _knob_panel reads particles, replicates, drop_same_day and
    # season_start), so a refusal never resets a choice the next Run
    # would then replay
    _remember_retro_form(season=season, locations=locations,
                         custom_locations=list(custom_locations),
                         national=national, width=width, engine=engine,
                         particles=particles, replicates=replicates,
                         drop_same_day=drop_same_day,
                         season_start=season_start,
                         knob_fields=knob_fields, knobs=knobs)
    if not _valid_season(season):
        return _refused("Not started: unrecognized season name.")
    # before a tree is moved or removed for it
    if _refuse_if_restart_pending():
        return RedirectResponse("/retro", status_code=303)
    # busy checks, the archive/discard move and the claim all run under
    # _engine_lock (the move is part of claiming the tree); the worker does not
    with _engine_lock, ExitStack() as held:
        if _season_status(season) in _RETRO_ACTIVE:
            return _refused(
                f"Not started: {season} is already replaying (status: "
                f"{_season_status(season)}).",
                "One season worker runs at a time; stop it first to start "
                "over.")
        # server-side mirror of /api/busy (see _engine_lock)
        if _status.get("running"):
            return _refused(
                "Not started: a console run holds the engine ("
                + (_status.get("run_label") or str(_status.get("running")))
                + ").", "Stop it from the Forecast tab first.")
        sb = _sandbox_live_reason()
        if sb:
            return _refused(f"Not started: {sb}.",
                            "Stop it from the Sandbox first.")
        other = sorted(x for x in retro_seasons._known_seasons()
                       if x != season and _season_status(x) in _RETRO_ACTIVE)
        if other:
            return _refused(
                "Not started: another season is replaying ("
                + ", ".join(other) + ").",
                "One season worker runs at a time; stop it first.")
        if mode not in ("resume", "archive", "discard"):
            return _refused(
                f"Not started: '{mode}' is not resume, archive or discard.",
                "Nothing was changed.")
        if season not in available_seasons():
            return _refused(
                f"Not started: season {season} is not available.",
                "A season appears once its vintage archive exists.")
        if engine not in retro.ENGINES:
            # a future pf2s preset: accept it here, pass {"variant": "2strain"}
            # through retro.run_week's RunSpec, collect it beside pf
            return _refused(
                "Not started: choose Oracle SIHRS and Groundhog, or "
                "Groundhog alone.")
        # the Oracle preset needs the particle-filter engine: refused before
        # anything is archived (every week used to fail into failures.log
        # and the season read "complete" with none done)
        pf_state = pipeline._pf_engine_state() if engine == "pf" else "ready"
        if pf_state != "ready":
            return _refused(
                "Not started: the Oracle SIHRS needs the particle-filter "
                f"engine, {pipeline._pf_engine_missing(pf_state)}. "
                "Choose Groundhog only.")
        names = _posted_names(locations, custom_locations, national)
        if not names:
            return _refused(
                "Not started: no locations checked for the custom scope.",
                "Check at least one state and try again.")
        # model settings (app/core/knobs.py), validated like every other
        # field before anything is moved or claimed: particles and
        # replicates are knobs now, refused out of range, never clamped
        try:
            nd = _posted_settings(
                season, engine, _knob_raw(knob_fields, knobs),
                {"particles": particles, "replicates": replicates,
                 "season_start": season_start,
                 **({"drop_same_day": drop_same_day}
                    if _str_field(drop_same_day).strip() else {})},
                _live_root(season) if mode == "resume" else None)
        except ValueError as e:              # KnobError is a ValueError
            # the panel opens on it and says why, once; no second notice
            _last_retro_form["ms_refused"] = str(e) or True
            return RedirectResponse("/retro", status_code=303)
        particles = int(nd.get("pf.particles", RunSpec.particles))
        replicates = int(nd.get("pf.replicates", RunSpec.replicates))
        # runners, as typed: the browser's number box lets 2e0 through, and
        # an int field answered it with a raw 422 page; blank is this
        # machine's default
        w = _str_field(width).strip().replace(",", "")
        if w:
            try:
                width = int(w)
            except ValueError:
                return _refused(f"Not started: shard width: '{w}' is not "
                                "a whole number.")
        else:
            from app.core.engines.pf import DEFAULT_SHARD_WIDTH
            width = DEFAULT_SHARD_WIDTH
        width = max(1, min(width, 16))
        # start-over handling only AFTER all validation
        live = _live_root(season)
        # Storage's Delete of this season part way through (another tab):
        # a Resume would be claimed and its worker start on the tree being
        # removed, a start over would delete it a second time. Asked
        # before the tree is read or claimed
        with retro_prep._results_lock:
            removing = retro_prep._being_removed(live)
        if removing:
            return _refused(
                f"Not started: the {season} results are being deleted.",
                "Nothing was started. Start the replay again once the "
                "delete is done.")
        existing = retro_seasons._weeks_done(live)
        from app.core import missing as _missing
        if mode == "resume" and existing:
            why = _tree_refusal(season, live, engine, nd, names)
            if why:
                return _refused(f"Not started: {why[0]}.", why[1])
            # a tree replayed before the zero-anchor rule existed is not
            # re-recorded with it (_as_replayed)
            nd = _as_replayed(retro.read_meta(live), nd)
        if mode == "discard" and confirm != season:
            return _refused(
                f"Not started: discarding {season} was not confirmed.",
                "Nothing was deleted.")
        if mode in ("discard", "archive") and existing:
            # Storage's one barrier (sealed records, the hub clone,
            # FLUBNF_PROTECT_ROOTS), before anything is moved or claimed:
            # an archive would move the season out from under it
            from app.ui.routes.storage import _storage_protected
            if _storage_protected(live):
                if mode == "archive":
                    return _refused(
                        f"Not started: the {season} results are in a "
                        "protected folder, which the console never moves.",
                        "Nothing was moved.")
                return _refused(
                    f"Not started: the {season} results are in a protected "
                    "folder, which the console never deletes.",
                    "Nothing was deleted.")
        if (not (mode == "resume" and existing)
                and _missing.ZERO_ANCHOR_KEY not in nd):
            # a fresh replay (both presets run the Groundhog) must say what
            # it does when a state's newest week reads 0; no default.
            # Refused before anything is moved or deleted
            return _refused(
                "Not started: choose what the Groundhog does when the "
                "newest week reads 0.",
                "Set Groundhog when the newest week reads 0: abstain, "
                "level, extend or blend.")
        # a delete or a move: the tree is marked first, so no results page
        # starts a finalize on it until the claim below (retro_prep.
        # _removing; leaving `held` lifts the mark)
        busy = (held.enter_context(retro_prep._removing(live))
                if mode in ("discard", "archive") and existing else "")
        if busy == retro_prep._ALREADY_REMOVING:
            # another delete or move holds the season (the look above
            # refuses it first; this answer is never put into the
            # sentence below)
            return _refused(
                f"Not started: the {season} results are being deleted.",
                "Nothing was started. Start the replay again once the "
                "delete is done.")
        if busy:
            # its results: a delete or a move while they are written could
            # fail half way
            return _refused(
                f"Not started: the {season} {busy} are still being "
                "prepared.", "Nothing was "
                + ("deleted" if mode == "discard" else "archived")
                + ". Try again in a minute.")
        if mode in ("discard", "archive") and existing and \
                not retro_prep._stop_warm(live):
            # the week maps written after a replay finished: a delete or
            # a move while one is written could fail half way (under the
            # mark, so no finalize starts a new warm once this one stops)
            return _refused(
                f"Not started: the {season} week maps are still being "
                "prepared.", "Nothing was "
                + ("deleted" if mode == "discard" else "archived")
                + ". Try again in a minute.")
        if mode == "discard":
            if existing:
                try:
                    retro.delete_tree(live)
                except Exception as e:
                    return _refused(
                        f"Could not delete the {season} results: "
                        f"{type(e).__name__}: {str(e)[:160]}.",
                        "Nothing was started; the existing results are "
                        "intact.", kind="error")
                _flash(f"Discarded {existing} week"
                       f"{'' if existing == 1 else 's'} of {season}; "
                       "starting a fresh replay.", "ok")
        elif mode == "archive" and existing:
            try:
                dst = retro.archive_run(retro_seasons.RETRO_ROOT, season)
            except Exception as e:
                # the move is atomic: a failure leaves the original whole
                return _refused(
                    f"Could not archive {season}: {type(e).__name__}: "
                    f"{str(e)[:160]}.",
                    "Nothing was started; the existing results are "
                    "intact.", kind="error")
            stamp = dst.name.partition("__archived_")[2]
            _flash(f"Archived {existing} week"
                   f"{'' if existing == 1 else 's'} of {season} (set aside "
                   f"{retro.stamp_human(stamp)}); starting a fresh replay.",
                   "ok",
                   detail="The archive stays viewable from the season "
                   "list.")
        # a past replay's flags go before the claim: a Stop pressed from
        # here on is this one's, even before its worker starts
        _retro_stop.discard(season)
        retro.clear_flags(live)
        # claim in the request (not the task) so double submits cannot race
        _invalidate_scans()
        _retro_status[season] = "running"
        _retro_claim_at[season] = time.time()
    # recorded settings the location list alone cannot say
    rsettings = {"scope": locations, "engine": engine,
                 "national": _with_national(national)}
    # run_season records the knobs (on a resume, the record its weeks were
    # stored under); those that travel in each week's extra
    # (not particles, replicates, same-day) ride in week_extra
    if nd:
        rsettings["knobs"] = _knobs.jsonable(nd)
    # knob keywords only when set: a shipped replay's call is as before
    kx = {}
    if set(nd) - _knobs.RETRO_ARG_KEYS:
        kx["week_extra"] = _replay_week_extra(nd)
    if nd.get("run.drop_same_day"):
        kx["drop_same_day"] = True
    background.add_task(_retro_bg, season, names, width, replicates, particles,
                        rsettings, engine, **kx)
    return RedirectResponse("/retro", status_code=303)


# === Retrospective: import a replay bundle (app/core/replay_bundle) ===
#: bytes over the bundle cap an upload may carry in form framing
_IMPORT_BODY_SLACK = 4 * 1024 * 1024


def _exports_dir():
    """Where bundles are built and uploads land: app/state/exports."""
    from app.core.runs import APP_STATE
    return APP_STATE / "exports"


def _pasted_path(value) -> str:
    """The path field as a path: surrounding space trimmed, and one pair of
    double quotes around it dropped, as File Explorer's Copy as path adds
    (Ctrl+Shift+C). A Windows path cannot hold a double quote, and a
    POSIX one with quotes at both ends is not something anyone pastes."""
    s = str(value or "").strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        s = s[1:-1].strip()
    return s


def _import_replay_file(src: Path, replace: bool, name: str = ""):
    """Import one bundle (a saved upload or a local path) into the retro
    root; (message, kind, detail) for the flash and the season page to
    open, or a refusal and the index. `name`: an upload's own file name,
    which the refusals say (never the server's copy)."""
    from app.core import replay_bundle
    try:
        # a Replace deletes the archived run it replaces: marked, so no
        # results page starts a finalize on it meanwhile, and refused while
        # one runs on it (retro_prep._removing)
        r = replay_bundle.import_bundle(src, retro_seasons.RETRO_ROOT,
                                        replace=replace, build=RUNNING_SHA,
                                        name=name,
                                        removing=retro_prep._removing)
    except replay_bundle.BundleError as e:
        return (f"Not imported: {e}", "warn", ""), "/retro"
    except OSError as e:
        return (f"Could not import: {type(e).__name__}: {str(e)[:160]}.",
                "error", ""), "/retro"
    when = (r.exported_at or "")[:10]
    msg = (f"Imported {r.season} ({len(r.weeks)} week"
           f"{'' if len(r.weeks) == 1 else 's'}).")
    detail = (f"Exported from {r.from_host or 'another machine'}"
              f"{' on ' + when if when else ''}.")
    if r.warnings:
        msg += f" {len(r.warnings)} note(s)."
        detail += " Note: " + "; ".join(r.warnings) + "."
    return ((msg, "warn" if r.warnings else "ok", detail),
            f"/retro/{r.season}?archive={r.stamp}")


@router.post("/retro/import")
async def retro_import(request: Request):
    """Import a replay bundle as a read-only archived entry of its season:
    an uploaded file (streamed to app/state/exports, never held in memory)
    or a path on this machine. The live season is never written."""
    import os
    from starlette.concurrency import run_in_threadpool
    from starlette.datastructures import UploadFile
    from app.core import replay_bundle
    cap = replay_bundle.BUNDLE_MAX_BYTES
    cl = request.headers.get("content-length", "")
    if cl.strip().isdigit() and int(cl) > cap + _IMPORT_BODY_SLACK:
        return _refused(
            f"Not imported: the upload is over the {cap // 1024 ** 3} GB "
            "limit.")
    try:
        form = await request.form(max_files=1, max_fields=10)
    except Exception as e:
        return _refused(
            f"Could not import: the upload could not be read ({e}).",
            kind="error")
    up = form.get("file")
    local = _pasted_path(form.get("path"))
    replace = str(form.get("replace") or "") == "1"
    if isinstance(up, UploadFile) and up.filename:
        # stream the upload to a temp file beside the exports, in chunks;
        # the client's file name is never used as a path
        d = _exports_dir()
        d.mkdir(parents=True, exist_ok=True)
        # pid, clock and a random part: two uploads in one millisecond
        # never share a file
        import secrets
        tmp = d / (f"incoming-{os.getpid()}-{int(time.time() * 1000)}-"
                   f"{secrets.token_hex(4)}.zip")
        try:
            with open(tmp, "wb") as out:
                seen = 0
                while True:
                    chunk = await up.read(1024 * 1024)
                    if not chunk:
                        break
                    seen += len(chunk)
                    if seen > cap:
                        raise ValueError(
                            f"the upload is larger than the {cap // 1024 ** 3}"
                            " GB limit")
                    out.write(chunk)
            msg, target = await run_in_threadpool(
                _import_replay_file, tmp, replace,
                Path(str(up.filename).replace("\\", "/")).name)
        except OSError as e:
            msg, target = (f"Could not import: {e}.", "error", ""), "/retro"
        except ValueError as e:
            msg, target = (f"Not imported: {e}.", "warn", ""), "/retro"
        finally:
            await up.close()
            tmp.unlink(missing_ok=True)
    elif local:
        msg, target = await run_in_threadpool(_import_replay_file,
                                              Path(local).expanduser(),
                                              replace)
    else:
        msg, target = (("Not imported: choose a bundle, or give its path "
                        "here."), "warn", ""), "/retro"
    _invalidate_scans()
    _flash(msg[0], msg[1], detail=msg[2])
    return RedirectResponse(target, status_code=303)


#: the Run form's label for the zero-anchor rule (retro.html), which a
#: refusal names it by
ZERO_ANCHOR_LABEL = "Groundhog when the newest week reads 0"


def _settings_words(values, side: str = "") -> str:
    """A replay's model settings as a refusal says them: the zero-anchor
    rule by the Run form's label, the rest as the run page does
    (knobs.words: labels and values, no keys or digests).

    The rule has no default, so with it absent `side` says what stands in
    its place: "recorded" (a season replayed before the rule existed) the
    choice the code holds it to (ZERO_ANCHOR_LEGACY, as settings_digest
    compares it), "asked" (a request that chose none) no choice. With no
    side, an absent rule is left unsaid."""
    from app.core import missing as _missing
    values = dict(values or {})
    za = values.pop(_missing.ZERO_ANCHOR_KEY, None)
    try:
        rest = _knobs.words(_knobs.from_record(values))
    except ValueError:                       # a record this build cannot read
        rest = _knobs.label(values)
    if za:
        zbit = f"{ZERO_ANCHOR_LABEL}: {za}"
    elif side == "recorded":
        zbit = (f"{ZERO_ANCHOR_LABEL}: {_missing.ZERO_ANCHOR_LEGACY} (what "
                "every replay did before this setting existed)")
    elif side == "asked":
        zbit = f"{ZERO_ANCHOR_LABEL}: no choice"
    else:
        zbit = ""
    bits = ([zbit] if zbit else []) + ([rest] if rest else [])
    return ", ".join(bits) or "the default settings"


def retro_engine_label(engine: str) -> str:
    """The preset's plain name: app.core.retro.ENGINE_LABELS, the one map
    (the Run settings blocks read it too)."""
    from app.core import retro
    return retro.engine_label(engine)


def _replaying(root: Path, season: str, archive: str = "") -> bool:
    """True when `root` is the live tree of a season still replaying: its
    page renders from the caches it has (the worker finalizes at the end)."""
    return (not archive and Path(root) == _live_root(season)
            and retro_seasons._season_status(season) in _RETRO_ACTIVE)


# === Retrospective season page (/retro/{season}) and its APIs -> retro_season.html ===
@router.get("/retro/{season}", response_class=HTMLResponse)
def retro_results(request: Request, season: str, week: str = "",
                  archive: str = "", conv: str = ""):
    """The season results page; `archive` selects an archived run's tree.
    `conv` picks the ONE relWIS convention (app/core/relwis) for the whole
    page: ratio of sums (default) or the CDC's pairwise figure, never mixed;
    panels it cannot express say so."""
    from app.core import playback as _playback
    from app.core import relwis
    from app.core import retro
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return _refused(
            "Unrecognized archived run identifier.")
    root, _is_seal = retro_seasons._season_root(season, archive)
    if retro_prep._being_removed(root):
        # a delete or a move has it: its files are going
        return _refused(f"{season}: {retro_prep._REMOVING_WHY}.")
    # an archived entry imported from another machine says so in place of
    # the archived-run banner (app/core/replay_bundle)
    from app.core import replay_bundle
    imported = replay_bundle.imported_facts(root) if archive else {}
    # this tree's names, passed as model_name (shadows the global)
    names = _names_for_root(root)
    # a replay with modified model settings wears a badge on the page (its
    # settings row names each change)
    from app.core import site_build as _sb
    knobs_modified = bool(_sb.tree_knobs(root))
    weeks = [p.parent.name for p in retro.season_sample_files(root)]
    if not weeks:
        # back to the season list, which shows a 0-weeks season
        return _refused(
            f"{season}: no completed weeks yet. Start the replay and "
            "check back shortly." if not archive else
            f"{season}: no sealed record of it is stored here."
            if archive == retro_seasons.SEALED_VIEW else
            f"{season}: that archived run has no completed weeks, or it "
            "has been deleted.")
    score_error = ""
    # Heavy scoring never runs in-request: stale caches start the
    # background finalize job and the page shows a polled preparing state
    # (after a short grace wait); a job already working on the tree (a
    # rescore, POST /retro/{season}/rescore) is joined the same way. A GET
    # never forces a rescore. A job covering these exact inputs is
    # believed, so an unsettled-truth season never loops.
    # A season still replaying renders from the caches it has, beside its
    # live card: a job per visit would rerun finalize on every new week
    # (the worker finalizes at the end).
    live = _replaying(root, season, archive)
    if not live and (retro_prep._results_pending(root)
                     or retro_prep._job_running(root)):
        job = retro_prep._ensure_results_job(root, season)
        if job.get("refused"):
            # a delete began since the check above: no job was started
            return _refused(f"{season}: {job['error']}.")
        job["done"].wait(_RESULTS_GRACE_S)
        if not job["done"].is_set():
            return templates.TemplateResponse(request, "retro_season.html", {
                **source.page(source.HUB),
                "active": "Retrospective", "season": season,
                "model_name": _name_fn(names),
                "knobs_modified": knobs_modified,
                "preparing": {"phase": job["phase"],
                              "step": retro_prep.job_step(job),
                              "elapsed_s": round(time.time() - job["t0"], 1)},
                "archive": archive,
                "archive_when": _archive_when(archive),
                "imported": imported, **_sealed_facts(root, season, archive),
                "heads": {}, "curve": [], "curves": {}, "states": [],
                "season_models": [], "member_colors": _member_colors(),
                "us_row": None,
                "us": None, "pooled_note": "", "pooled_n": None,
                "conv": relwis.DEFAULT_CONVENTION, "figs": None,
                "weeks": weeks, "week": weeks[-1], "map_html": "",
                "timeline": weeks, "notes": {},
                "no_data_note": _playback.NO_DATA_NOTE,
                "official_catalog": [], "season_locations": [],
                "prog": None, "n_weeks": 0})
        if job["error"]:
            # show the failure, never pass it off as "truth not settled"
            score_error = job["error"]
    else:
        covered = _job_covered(root)
        if covered and covered.get("error") and not _scores_scoreable_fast(root):
            score_error = covered["error"]
    return templates.TemplateResponse(
        request, "retro_season.html",
        dict(season_page_context(root, season, archive, week=week, conv=conv,
                                 score_error=score_error, names=names,
                                 knobs_modified=knobs_modified,
                                 imported=imported,
                                 weeks=weeks),
             **source.page(source.HUB), active="Retrospective",
             # the Rescore button's state: why it is off ("" when on),
             # the reason the POST would give
             rescore_off=_rescore_refusal(root, season, archive)[0]))


def _rescore_refusal(root: Path, season: str, archive: str = "") -> tuple:
    """(why a rescore of this tree is refused, whether the refusal goes
    back to the Retrospective index), ("", False) when it may run. One
    rule for POST /retro/{season}/rescore and the season page's Rescore
    button, which shows the reason with the button off. `why` reads after
    "Not rescored: " and, capitalized, as the button's reason."""
    from app.core import replay_bundle, retro
    if retro_prep._being_removed(root):
        # "the run is being deleted or moved"
        return retro_prep._REMOVING_WHY.split(";")[0], True
    if _is_sealed_root(root):
        return ("the sealed validation record is read only; its scores "
                "stand"), False
    if archive and not replay_bundle.imported_info(root):
        # an imported run keeps the scores it came with until it is asked
        return ("an archived run is scored again when its page is opened "
                "after the truth data moved"), False
    if _replaying(root, season, archive):
        return (f"{season} is replaying; it is scored when the replay "
                "ends"), False
    if not retro.season_sample_files(root):
        return f"{season} has no completed weeks", True
    if retro_prep._job_running(root):
        return (f"{season} is being scored now; its page shows the "
                "progress"), False
    return "", False


@router.post("/retro/{season}/rescore")
def retro_rescore(request: Request, season: str, archive: str = Form("")):
    """Score a stored season again from its weeks, in the background
    finalize job, then open its page, which shows the job's progress until
    it lands. A POST, never a GET: opening a page, or a link another site
    plants, never starts the work (the same-host guard checks a POST's
    Origin). Refused, with the reason on the page (_rescore_refusal, the
    season page's Rescore button's rule): a malformed id, a tree being
    deleted or moved, a run archived here (its page follows the truth by
    itself), the sealed validation record (read only), a season still
    replaying
    (the worker scores it at its end), a tree with no completed week, and a
    tree already being scored (its page shows that job's progress)."""
    if not _valid_season(season) or (archive and not _valid_view(archive)):
        _flash("Not rescored: unrecognized season or archive.", "warn")
        return RedirectResponse("/retro", status_code=303)
    page = f"/retro/{season}" + (f"?archive={archive}" if archive else "")
    root, _is_seal = retro_seasons._season_root(season, archive)
    why, to_index = _rescore_refusal(root, season, archive)
    if why:
        _flash(f"Not rescored: {why}.", "warn")
        return RedirectResponse("/retro" if to_index else page,
                                status_code=303)
    job = retro_prep._ensure_results_job(root, season, force=True)
    if job.get("refused"):
        # a delete began since the check above, or the tree is gone
        _flash(f"Not rescored: {job['error'].split(';')[0]}.", "warn")
        return RedirectResponse("/retro", status_code=303)
    return RedirectResponse(page, status_code=303)


def _archive_when(archive: str) -> str:
    """When an archived run was set aside, for people; "" for the season's
    own page and the sealed record's."""
    from app.core import retro
    return (retro.stamp_human(archive)
            if archive and archive != retro_seasons.SEALED_VIEW else "")


def _sealed_facts(root: Path, season: str, archive: str) -> dict:
    """What the season page says of a sealed record: "sealed_label" names
    the one it shows, "sealed_beside" the one kept beside the replay it
    shows, "live_weeks" how many weeks this app's own replay has."""
    beside = ""
    if not archive:
        other, is_seal = retro_seasons._season_root(
            season, retro_seasons.SEALED_VIEW)
        if is_seal and other != root and retro_seasons._weeks_done(other):
            beside = _sealed_label(other)
    return {"sealed_label": _sealed_label(root), "sealed_beside": beside,
            "live_weeks": retro_seasons._weeks_done(_live_root(season))}


def _page_progress(root: Path, season: str, archive: str) -> dict:
    """The season page's progress block, of the tree its figures come from:
    the live replay's card only while that replay goes on."""
    if archive:
        return _archive_progress(root, season)
    prog = retro_seasons._retro_progress(season)
    if not prog["active"] and _is_sealed_root(root):
        return {**_archive_progress(root, season), "sealed": True,
                "added": prog["added"], "added_n": prog["added_n"]}
    # whether the link on to the Retrospective tab leads to a Resume
    if prog["status"] in ("stopped", "interrupted") or (
            prog["status"] == "done" and prog["added_n"]):
        return {**prog, "resume_refused": _resume_refusal(season)}
    return prog


def season_page_context(root: Path, season: str, archive: str = "", *,
                        week: str = "", conv: str = "",
                        score_error: str = "", names: dict | None = None,
                        knobs_modified: bool | None = None,
                        imported: dict | None = None,
                        weeks: list | None = None) -> dict:
    """The scored season page's context (retro_season.html), for the page
    and for the exported season report (app/core/report_season), which
    renders the same template. The caller has settled the scores (or
    passes their failure as `score_error`)."""
    import pandas as pd
    from app.core import playback as _playback
    from app.core import relwis
    from app.core import retro
    from app.core import replay_bundle
    from app.core import site_build as _sb
    root = Path(root)
    if names is None:
        names = _names_for_root(root)
    if knobs_modified is None:
        knobs_modified = bool(_sb.tree_knobs(root))
    if imported is None:
        imported = replay_bundle.imported_facts(root) if archive else {}
    if weeks is None:
        weeks = [p.parent.name for p in retro.season_sample_files(root)]
    from app.core import us_national as usn
    df_all = _scores_df(root)
    if df_all is None:
        df_all = pd.DataFrame()
    # THE pooled gate: every figure below uses the 52-jurisdiction frame; the
    # national row is resolved separately, so fitting US never moves the headline
    df = usn.pooled_frame(df_all)
    heads, curve, states = {}, [], []
    curves: dict = {}
    scoreable = (not df.empty) and ("model" in df.columns)
    # THE convention gate: one figures object for tiles and table; with no
    # numbers (pairwise without field data) the page says why, never falls back
    convention = relwis.convention_of(conv)
    figs = _relwis_figures(root, convention) if scoreable else None
    # a season scored before 2026-09-22 also carries the retired blend's
    # rows; they are read (scoring stays whole) but never shown
    from app.core.report_v2 import RETIRED_MODELS
    if figs is not None and figs.available:
        heads = {m: v for m, v in figs.values.items()
                 if m not in RETIRED_MODELS}
        states = list(figs.states)
    if scoreable and convention == relwis.RATIO_OF_SUMS:
        # the cumulative curve is a running ratio of sums: this convention
        # only; one line per shipped model in the frame
        from app.core.report_season import cumulative_curves
        curves = cumulative_curves(df)
        curve = curves.get("pf") or next(iter(curves.values()), [])
    # the filter narrowed as this replay narrowed the member beside it: one
    # figure, in the filter's own tile (a ratio of sums, as the tiles)
    narrowed = retro.narrowed_filter_metrics(df) if scoreable else None
    narrowed_word = (
        "" if not (scoreable and (df.model == retro.NARROWED_MEMBER).any())
        else "part" if narrowed is None
        else "shown" if convention == relwis.RATIO_OF_SUMS else "elsewhere")
    # a season still replaying shows what its caches hold: no national
    # aggregate built in the request (the worker builds it at the end)
    live = _replaying(root, season, archive)
    # national series via usn.resolve (fitted > constructed > officials), with
    # its provenance label printed; a failure never costs the page
    us = None
    try:
        # unscored too: a replay that fitted US is labelled so (its
        # forecast is drawn), with no aggregate to build
        us = usn.resolve(root, df_all,
                         allow_aggregate=scoreable and not live)
    except Exception:
        us = None
    # the jurisdictions the pooled figures cover (the live scores' tag):
    # the replay's own, states only, else those the scores hold
    rec_locs = (retro.read_meta(root).get("settings") or {}).get("locations")
    pooled_n = (len(usn.state_names(rec_locs)) if isinstance(rec_locs, list)
                and rec_locs else
                int(df["location"].nunique()) if scoreable
                and "location" in df.columns else None)
    # us_row (member -> relWIS plus provenance) is a ratio of sums, so it is
    # offered to that convention only; `us` resolves either way for the player
    # pf_oracle: whether the season stores the member with its Oracle step,
    # which the US figures' words about the step go with
    pf_oracle = {"pf_oracle": _sb.tree_carries_oracle(root)}
    us_row = ({**us.as_dict(), **pf_oracle}
              if (us is not None and us.has_scores
                  and convention == relwis.RATIO_OF_SUMS)
              else None)
    # a sealed record's scores.json predates FluSight's cell rule
    # (retro.SCORES_V); the live scores, and a US row built from the
    # states, are scored under it, so the page says which figures are which
    rule_note = ""
    if scoreable and not retro.scores_frame_current(df_all):
        from app.core.scoring import earlier_rule_note
        stored = ["the pooled tiles", "the per-state table"]
        fresh = ["the live scores"]
        if us_row:
            (stored if us.is_fitted else fresh).append("the US figures")
        rule_note = earlier_rule_note(stored, fresh)
    wk = week if week in weeks else weeks[-1]
    from app.core.usmap import svg_map
    locs = __import__("flubnf.settings", fromlist=["load_locations"]).load_locations()
    n2a = dict(zip(locs.location_name, locs.abbreviation))
    n2f = dict(zip(locs.location_name, locs.location.str.zfill(2)))
    by_model = _week_map_cards_by_model(root, wk)
    map_models = _retro_map_models(by_model)
    cards = dict(by_model[map_models[0]]) if map_models else {}
    for name, abbr in n2a.items():
        cards.setdefault(n2f.get(name, name), {"name": name, "abbr": abbr,
                                               "fips": n2f.get(name, "")})
    # model switch (home's control) when the week stored >= 2 models
    map_toggle = ""
    if len(map_models) >= 2:
        from app.core import report_v2
        from app.core import usmap as _usmap
        # report_v2.MODEL_LABEL, with pf's following this tree's name
        map_labels = dict(report_v2.MODEL_LABEL)
        map_short = dict(report_v2.MODEL_SHORT)
        if names.get("pf") != templating._model_names().get("pf"):
            map_labels["pf"] = f"{names['pf']} {report_v2.CAT_FORECAST}"
            map_short["pf"] = names["pf"]
        map_toggle = _usmap.model_toggle(
            map_models, map_labels, map_models[0],
            {m: {"states": _usmap.state_swap_payload(by_model[m]), "us": {}}
             for m in map_models},
            group_id="retro-model", btn_class="quiet",
            active_class="gold", wrap_class="uk-seg",
            short_labels=map_short)
        # the kit's segmented switch, as Home's, labelled so it never
        # reads as the view switch above it
        if map_toggle:
            map_toggle = ('<div class="rt-mapbar"><span class="rt-seg-l" '
                          'aria-hidden="true">Model</span>' + map_toggle
                          + '</div>')
    map_html = map_toggle + svg_map(cards)
    # the categories' colors under the map (Home's usmap.map_legend, as
    # the kit's legend chips) and the horizon every week's map shows
    from app.core import usmap as _um
    map_legend = [(_um.cat_fill(c), c.replace("_", " "))
                  for c in _um.CATS] + [(_um.NO_DATA, "no data")]
    if not scoreable and not score_error and not live:
        # scored zero cells with no exception. That is benign while nothing
        # can be scored yet: a cell needs settled truth AND a
        # FluSight-baseline round for its date (scoring keeps only the cells
        # the baseline forecast too). Count such cells over every stored
        # week; only none at all gives the calm "No scoreable weeks yet".
        probe, ready = "", None
        try:
            from app.core.scoring import load_truth as _lt
            truth_d, n2f_d = _lt()
            have_truth = 0
            for w in weeks:
                # the round's file first: early in a season no week has one,
                # and no week's samples need reading
                if "FluSight-baseline" not in _playback._official_files_present(w):
                    continue
                dd = retro.read_week_samples(root, w)
                end = pd.Timestamp(dd["asof"]) + pd.Timedelta(days=7)
                locs = set(dd.get("pf") or {}) | set(dd.get("analogue") or {})
                n = sum(1 for loc in locs
                        if truth_d.get((n2f_d.get(loc), end)) is not None)
                if n and ready is None:
                    ready = dd
                have_truth += n
        except Exception as pe:
            probe = f"diagnostic probe failed: {type(pe).__name__}: {str(pe)[:120]}"
            have_truth = -1      # unknown: surface the failure, never the calm text
        if have_truth > 0:
            # a cell could score and none did: walk one through every
            # scoring step and name its killer. Its own try, so a probe that
            # trips on an odd cell still reports, as a failure.
            try:
                import numpy as _dn
                from app.core import ensemble as _de
                from app.core.scoring import _baseline_cells as _dbc
                from flubnf.wis import wis as _dwis
                d0 = ready
                # the member to probe: the filter's samples, else the
                # Groundhog's stored quantiles (a Groundhog-only replay
                # stores no pf block)
                member = next((m for m in ("pf", "analogue") if d0.get(m)), "")

                def _quantiles(loc, h):
                    cell = d0[member][loc]
                    if member == "analogue":
                        return {float(k): float(v)
                                for k, v in (cell.get(h) or {}).items()}
                    return _de.member_quantiles_from_samples(cell).get(h, {})

                def _median(loc, h):
                    cell = d0[member][loc]
                    if member == "analogue":
                        return _quantiles(loc, h).get(0.5, 0.0)
                    return float(_dn.median(_dn.asarray(cell[h], float)))

                pos_med = sum(1 for loc in d0[member] if _median(loc, "1") > 0)
                loc0 = sorted(d0[member])[0]
                fips0 = n2f_d.get(loc0)
                T0 = pd.Timestamp(d0["asof"])
                q0 = _quantiles(loc0, "0")
                act = truth_d.get((fips0, T0 + pd.Timedelta(days=7)))
                med = q0.get(0.5, "KEY-MISSING")
                try:
                    wv = float(_dwis(q0, act).wis) if act else "skipped"
                except Exception as we:
                    wv = f"WIS-THREW {type(we).__name__}: {str(we)[:90]}"
                try:
                    bb = _dbc(d0["asof"], {fips0}, truth_d)
                    bv = bb.get((fips0, d0["asof"], 0), "BASELINE-MISSING")
                except Exception as be:
                    bv = f"BASELINE-THREW {type(be).__name__}: {str(be)[:90]}"
                probe = (f"probe cell {loc0} ({member}) asof {d0['asof']} h1: "
                         f"actual={act}, median={med}, wis={wv}, "
                         f"baseline={bv}; scoreable cells {have_truth}, "
                         f"truth rows {len(truth_d)}, positive-median locs "
                         f"{pos_med}, weeks {len(weeks)}")
            except Exception as pe:
                probe = (f"{have_truth} cells could score; diagnostic probe "
                         f"failed: {type(pe).__name__}: {str(pe)[:120]}")
        if have_truth != 0:
            score_error = "scored zero cells with no exception. " + probe
    # no scores: the page says why above the player (a scoring failure as
    # an alert, unsettled truth as an empty state); the weekly maps stay.
    # A season still replaying is scored when it finishes: neither.
    unsettled = not scoreable and not score_error and not live
    # comparators that submitted at least once this season (player toggles)
    try:
        official_catalog = _playback.season_official_catalog(root)
    except Exception:
        official_catalog = []
    # every location some stored week forecasts (the player's location
    # list, whichever week the page opens on)
    try:
        season_locations = _playback.season_locations(root)
    except Exception:
        season_locations = []
    # the player's timeline: the stored weeks plus the season's no-data
    # weeks as placeholders, and the captions (data provenance) per week
    timeline, notes = _playback.week_notes(season, weeks)
    by_abbr = {a: n for n, a in n2a.items()}
    return {
        "season": season, "heads": heads,
        "model_name": _name_fn(names), "knobs_modified": knobs_modified,
        "curve": curve, "curves": curves, "states": states,
        "member_colors": _member_colors(),
        # the shipped models this season scored, in table order
        "season_models": [m for m in relwis.MODELS
                          if m not in RETIRED_MODELS
                          and (m in heads or m in curves
                          or any((r.get(m) if isinstance(r, dict)
                                  else getattr(r, m, None))
                                 for r in states))],
        "us_row": us_row,
        "narrowed_filter": narrowed if narrowed_word == "shown" else None,
        "filter_note": (retro.filter_note(retro.read_meta(root),
                                          narrowed_word)
                        if "pf_filter" in heads else ""),
        # provenance travels WITH the numbers (fitted vs constructed)
        "us": {**(us if us is not None else usn.UsNational(
            usn.OFFICIALS_ONLY)).as_dict(), **pf_oracle},
        # the pooled figure's scope: the jurisdictions this replay covers
        "pooled_note": usn.pooled_scope_note(
            pooled_n, us.provenance if us is not None else ""),
        "pooled_n": pooled_n,
        "rule_note": rule_note,
        "conv": convention, "figs": figs,
        "weeks": weeks, "week": wk, "map_html": map_html,
        "map_legend": map_legend, "map_horizon": MAP_HORIZON,
        "score_error": score_error if not scoreable else "",
        "score_plain": score_error_plain(score_error) if not scoreable else "",
        "unsettled": unsettled,
        "timeline": timeline, "notes": notes,
        "no_data_note": _playback.NO_DATA_NOTE,
        "official_catalog": official_catalog,
        "season_locations": season_locations,
        "prog": _page_progress(root, season, archive),
        # the settings of the tree the figures come from (a replay going on
        # over a sealed record has its own, in its card)
        "tree_settings": retro_seasons._tree_settings(
            root, retro.read_meta(root)),
        "archive": archive,
        "archive_when": _archive_when(archive),
        "imported": imported, **_sealed_facts(root, season, archive),
        # the map's click opens a state's forecast detail (abbr -> name)
        "state_names": by_abbr,
        # the title's weeks scored: the as-of weeks with a scored cell, none
        # where the convention has no figures
        "n_weeks": (int(df["asof"].nunique())
                    if figs is not None and figs.available
                    and "asof" in df.columns else 0)}


#: the horizon the season page's categorical map shows (retro_prep
#: _week_map_cards_by_model reads each member's horizon 0 quantiles), as
#: its tag: the week ending on the reference date, one week after the
#: newest data that week
MAP_HORIZON = "horizon 0, the week after the newest data"


#: the player's message when a week cannot be scored for lack of any
#: observed data
NO_TRUTH = "No observed data to score against. Update data from the Data tab."

#: scoring failures a student can act on, in plain words (the season page's
#: alert; the raw message stays in its Details fold)
SCORE_FAILURES = (("model-output/FluSight-baseline",
                   "The FluSight baseline forecasts are not on this computer "
                   "yet. Update data from the Data tab, then open this page "
                   "again."),)


def score_error_plain(err: str) -> str:
    """The plain sentence for a known scoring failure, else ""."""
    return next((plain for key, plain in SCORE_FAILURES
                 if key in (err or "")), "")


#: what the season page's APIs answer while a delete or a move holds the
#: run (_removal_busy): 503 with Retry-After, never the 404 of a week that
#: is not stored. The player keeps such an answer for no week and asks
#: again on a later visit: a refused delete leaves the run where it was,
#: and a moved run's page asks at its own address
_BUSY_RETRY_S = 5


def _removal_busy(root: Path, season: str, what: str):
    """The answer to a request that would read the tree at `root` and
    write its caches there while a delete or a move holds the tree
    (retro_prep._being_removed); None when none does. `what` says what
    is not done ("week 2098-01-10 is not shown")."""
    if not retro_prep._being_removed(root):
        return None
    return _busy_answer(season, what)


def _busy_answer(season: str, what: str):
    """_removal_busy's answer: 503 with Retry-After. Also the answer when
    the mark comes while the work is under way and its write is refused
    (retro_store.TreeBusy)."""
    return PlainTextResponse(
        f"{season}: the run is being deleted or moved, so {what} while "
        "it is.", status_code=503,
        headers={"Retry-After": str(_BUSY_RETRY_S)})


@router.get("/api/retro/{season}/playback/{asof}")
def api_retro_playback(season: str, asof: str, archive: str = ""):
    """One stored retro week as a playback payload (member fans, settled
    truth, CDC comparators, running relWIS), cached under
    <season_root>/playback_cache/. `archive` reads an archived run. A run
    a delete or a move holds answers 503 (_removal_busy)."""
    from app.core import playback
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    root, _is_seal = retro_seasons._season_root(season, archive)
    busy = _removal_busy(root, season, f"week {asof} is not shown")
    if busy is not None:
        return busy
    try:
        return playback.build_week(root, season, asof)
    except playback.UnknownWeek as e:
        return PlainTextResponse(str(e), status_code=404)
    except FileNotFoundError:
        # no observed data at all (no hub clone, no stored vintages)
        return PlainTextResponse(NO_TRUTH, status_code=503)


@router.get("/api/retro/{season}/mapswap/{asof}")
def api_retro_mapswap(season: str, asof: str, archive: str = ""):
    """One stored week's map as a swap payload (fips -> fill, opacity,
    hover) from the cached cards: the player renders the SVG once and
    swaps fills per frame. A run a delete or a move holds answers 503
    (_removal_busy): its cards would be written into the tree going."""
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    # the week is a path segment: date-shaped only
    import re as _re
    if not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", asof):
        return PlainTextResponse(f"no stored week {asof}", status_code=404)
    root, _is_seal = retro_seasons._season_root(season, archive)
    busy = _removal_busy(root, season, f"its map for {asof} is not shown")
    if busy is not None:
        return busy
    from app.core import retro as _retro
    if _retro.week_samples_path(root, asof) is None:
        return PlainTextResponse(f"no stored week {asof}", status_code=404)
    # `states`: the default model's (the pre-per-model shape)
    from app.ui.season_export import season_map_swap
    return season_map_swap(root, asof)


def _tree_as(season: str, archive: str) -> tuple:
    """(root, view): the tree a report or an export reads and the view it
    is made as. The sealed record's is its own whichever address asked, so
    a file made of it never passes for the replay kept beside it."""
    root, is_seal = retro_seasons._season_root(season, archive)
    return root, retro_seasons.SEALED_VIEW if is_seal else archive


def _season_report(season: str, archive: str):
    """Build (cached by mtime) the self-contained season report (player
    plus every week's data, one HTML file); `archive` = that run's. The
    path, or the refusal: 404 for an unknown identifier or week, 503
    while a delete or a move holds the run (_removal_busy), whether it
    held it before the build or took it during the build, which then
    writes nothing (retro_store.TreeBusy)."""
    from app.core import playback, report_season
    from app.core.retro_store import TreeBusy
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    root, archive = _tree_as(season, archive)
    busy = _removal_busy(root, season,
                         "its season report is not built")
    if busy is not None:
        return busy
    try:
        return report_season.build_season_report(
            root, season, archive=archive,
            build=RUNNING_SHA, versions=VERSIONS)
    except playback.UnknownWeek as e:
        return PlainTextResponse(str(e), status_code=404)
    except FileNotFoundError:
        return PlainTextResponse(NO_TRUTH, status_code=503)
    except TreeBusy:
        # the mark came during the build: as for a marked tree before it
        return _busy_answer(season, "its season report is not built")


@router.get("/retro/{season}/report")
def retro_season_report(request: Request, season: str, archive: str = ""):
    """Download the season report (_season_report), under
    report_season.download_name. A refusal is a page of the console (under
    Retrospective, with the way to the season), never a bare line."""
    from app.core import report_season
    from app.ui.routes import output as output_routes
    p = _season_report(season, archive)
    if isinstance(p, PlainTextResponse):
        return output_routes._notice(
            request, p.status_code,
            "error" if p.status_code >= 500 else "empty",
            p.body.decode("utf-8"),
            action=((f"/retro/{season}" if _valid_season(season) else "/retro"),
                    "Open the season"),
            active="Retrospective", heading="Season report")
    return FileResponse(p, filename=report_season.download_name(
                            season, _tree_as(season, archive)[1]),
                        media_type="text/html",
                        content_disposition_type="attachment")


def _report_root(season: str, archive: str):
    """The tree whose report a job builds; the 404 response for an unknown
    archived run or a season with no completed weeks."""
    from app.core import playback
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    root, _is_seal = retro_seasons._season_root(season, archive)
    if not playback.season_weeks(root):
        return PlainTextResponse(
            f"{season}: no completed weeks yet, so there is no season "
            "report to build.", status_code=404)
    return root


@router.post("/api/retro/{season}/report_job")
def api_retro_report_job_start(season: str, archive: str = ""):
    """Start (or join) building the season report in the background; its
    status (then /report_status). The page's Download report and Reveal in
    Finder show its progress, then fetch the finished file
    (app/ui/season_export)."""
    from app.ui import season_export
    root = _report_root(season, archive)
    if isinstance(root, PlainTextResponse):
        return root
    busy = _removal_busy(root, season,
                         "its season report is not built")
    if busy is not None:
        return busy
    return season_export.report_job(root, season,
                                    archive=_tree_as(season, archive)[1],
                                    build=RUNNING_SHA, versions=VERSIONS)


@router.get("/api/retro/{season}/report_status")
def api_retro_report_status(season: str, archive: str = ""):
    """The season report build's status: state (idle, running, done,
    error), phase, done/total, and the file's name and size once done."""
    from app.ui import season_export
    root = _report_root(season, archive)
    if isinstance(root, PlainTextResponse):
        return root
    return season_export.job_status(root)


@router.get("/api/retro/{season}/report_path")
def api_retro_report_path(season: str, archive: str = ""):
    """Build the season report if absent and return its path (the results
    page's Reveal button posts it to /output/reveal)."""
    p = _season_report(season, archive)
    if isinstance(p, PlainTextResponse):
        return p
    return {"path": str(p)}


# === Retrospective: export a replay bundle (app/core/replay_bundle) ===
def _export_bundle(season: str, archive: str):
    """Build (or reuse, when fresh) the season's replay bundle under
    app/state/exports; the path, or a (message, status) refusal."""
    from app.core import replay_bundle
    root, view = _tree_as(season, archive)
    try:
        return replay_bundle.export_season(
            root, season, _exports_dir(), build=RUNNING_SHA, stamp=view)
    except replay_bundle.BundleError as e:
        return str(e), 404
    except OSError as e:
        return f"{type(e).__name__}: {str(e)[:160]}", 500


@router.get("/retro/{season}/export")
def retro_season_export(season: str, archive: str = ""):
    """Build and download the season's replay bundle (one zip: run record,
    scores and every stored week); `archive` = that run's. Import it on
    another machine from the Retrospective tab."""
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    p = _export_bundle(season, archive)
    if isinstance(p, tuple):
        return PlainTextResponse(p[0], status_code=p[1])
    return FileResponse(p, filename=p.name, media_type="application/zip",
                        content_disposition_type="attachment")


@router.get("/api/retro/{season}/export_path")
def api_retro_export_path(season: str, archive: str = ""):
    """Build the replay bundle if absent and return its path, name and
    size (the season page's Export button shows the size and reveals it)."""
    from app.core import retro
    if archive and not (_valid_season(season) and _valid_view(archive)):
        return PlainTextResponse("unrecognized archived run identifier",
                                 status_code=404)
    p = _export_bundle(season, archive)
    if isinstance(p, tuple):
        return PlainTextResponse(p[0], status_code=p[1])
    n = p.stat().st_size
    return {"path": str(p), "name": p.name, "bytes": n,
            "size_h": retro.human_bytes(n)}
