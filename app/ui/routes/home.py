"""Home (GET /): the outlook map, its model toggle and the diagram feed.

The outlook is cached per (run, results.json mtime). On a cold first paint
home serves the preparing silhouette and polls GET /api/outlook-ready until
server.py's startup warm pass sets state._WARM_DONE; that pass computes the
outlook through _outlook_block here. An APIRouter server.py includes.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.core import horizons as _hzmod
from app.core import ttlcache
from app.ui import shared, state
from app.ui.templating import templates
from app.ui.versions import VERSION_PENDING, VERSIONS

router = APIRouter()

#: the map and its legend sit in this box (its width: static/tabs/home.css)
MAP_BOX = "hm-mapbox"


# === Cold start: has the warm pass landed (the pass: server.py) ===
def _outlook_ready() -> bool:
    """Whether home can render its outlook inline without paying the first
    science import: warm pass done, or pandas already loaded. False only on
    a cold first paint (home then serves the preparing silhouette)."""
    return state._WARM_DONE.is_set() or "pandas" in sys.modules


# === Home (/): outlook map, diagram feed -> home.html ===
def _as_written(bundle: dict, folder) -> tuple:
    """(the bundle with its maps read from the run's files in `folder`,
    what narrowed those files), as its weekly report draws and says them
    (app/core/written.of_bundle)."""
    from app.core import written
    bundle, _, tail = written.of_bundle(bundle, folder)
    return bundle, tail


def _outlook_cards(res: dict | None, rid: str | None = None) -> tuple:
    """(fips -> hover card for svg_map, source meta) for the home outlook.

    Exact path: the run's report bundle (report_inputs.json), so home shows
    the weekly report's categories; used as-is when it holds >= 2 per-model
    card sets. Otherwise one card set per stored model is approximated from
    results.json quantiles (categorical_probs_from_quantiles): meta
    approx=True, meta["by_model"] funds the toggle. A pre-v3 bundle that
    cannot fund a toggle keeps its exact single-model cards. Card-less
    states get empty cards so the full silhouette renders."""
    import json as _json

    from app.core import report_v2
    from app.core.report import categorical_probs_from_quantiles
    from app.core.runs import APP_STATE
    # the members as this run ran them (the filter alone without the step)
    names = report_v2.run_names(dict(res or {}, run_id=rid))
    labels = report_v2.map_labels(names)
    bundle_cards = bundle_meta = None
    if rid:
        try:
            b = APP_STATE / "workroots" / rid / report_v2.BUNDLE_NAME
            if b.is_file():
                bundle, tail = _as_written(
                    _json.loads(b.read_text(encoding="utf-8")), b.parent)
                if (bundle.get("version")
                        in report_v2.SUPPORTED_BUNDLE_VERSIONS):
                    cards = {c["fips"]: c
                             for c in (bundle.get("cards") or {}).values()
                             if isinstance(c, dict) and c.get("fips")}
                    model = bundle.get("cards_model") or "pf"
                    if (model not in report_v2.RETIRED_MODELS
                            and any(c.get("probs") for c in cards.values())):
                        bundle_cards = cards
                        bundle_meta = {"model": model, "approx": False,
                                       "tail": tail,
                                       "names": names,
                                       "label": labels.get(
                                           model, labels["pf"]),
                                       # bundle v4 coverage; None -> 'no data'
                                       "fitted_fips": bundle.get(
                                           "fitted_fips"),
                                       # bundle v6: the real gaps, and why
                                       # a state has no forecast
                                       "gap_fips": bundle.get("gap_fips"),
                                       "no_forecast": bundle.get(
                                           "no_forecast") or {}}
                        # >= 2 per-model card sets: exact cards and toggle
                        cbm = bundle.get("cards_by_model") or {}
                        if sum(1 for cs in cbm.values()
                               if any(isinstance(c, dict) and c.get("probs")
                                      for c in (cs or {}).values())) >= 2:
                            return bundle_cards, bundle_meta
        except Exception:
            bundle_cards = bundle_meta = None   # broken bundle: approximate
    _l = __import__("flubnf.settings", fromlist=["load_locations"]).load_locations()
    n2f = dict(zip(_l.location_name, _l.location.str.zfill(2)))
    n2a = dict(zip(_l.location_name, _l.abbreviation))
    n2p = dict(zip(_l.location_name, _l.population.astype(float)))
    models = (res or {}).get("models", {})
    # PF first, then the Groundhog (a legacy run's blend is not shown)
    model = next((m for m in ("pf", "analogue") if models.get(m)), "pf")
    observed = (res or {}).get("observed", {})
    by_model: dict = {}
    from app.core import fitted, written
    models = _hzmod.models_to_canonical(
        models, (res or {}).get(_hzmod.CONVENTION_KEY))
    for mname, md in models.items():
        cards = {}
        for loc, qd in (md or {}).items():
            fips = n2f.get(loc, "")
            q1 = (qd or {}).get("0")      # one week ahead, canonical
            obs = observed.get(loc) or []
            # tolerate the pre-quantile results schema (medians-only floats)
            if len(fips) != 2 or not isinstance(q1, dict) or not obs:
                continue
            # from the newest week this model used (fitted.KEY)
            lo = fitted.basis(obs, fitted.left_out(res, mname).get(loc),
                              (res or {}).get("forecast_date"))
            if lo.value is None:
                continue
            probs = categorical_probs_from_quantiles(
                q1, lo.value, int(n2p[loc]), lo.horizon)
            if not probs:
                continue
            vals = [float(v) for v in q1.values()]
            med1 = float(q1.get("0.5", vals[len(vals) // 2]))
            hover = written.hover(loc, lo, med1, _first_week(res), probs)
            cards[fips] = {"probs": probs, "name": loc,
                           "abbr": n2a.get(loc, ""),
                           "fips": fips, "hover_html": hover,
                           **lo.span}
        if cards:
            by_model[mname] = cards
    # the retired blend is never the map, even on a legacy run
    from app.core.report_v2 import RETIRED_MODELS
    by_model = {m: c for m, c in by_model.items() if m not in RETIRED_MODELS}
    if model not in by_model and by_model:
        model = next(iter(by_model))
    # no toggle possible: an exact single-model bundle beats the approximation
    if bundle_cards is not None and len(by_model) < 2:
        return bundle_cards, bundle_meta
    cards = dict(by_model.get(model) or {})
    for name, fips in n2f.items():
        if len(fips) == 2:
            cards.setdefault(fips, {"name": name, "abbr": n2a.get(name, ""),
                                    "fips": fips})
    return cards, {"model": model, "approx": True, "names": names,
                   "label": labels.get(model, labels["pf"]),
                   "by_model": by_model}


def _first_week(res: dict | None) -> str:
    """The first week a run forecasts, the one the map is about (ISO; ""
    for no readable forecast date)."""
    import datetime as _dt
    try:
        return (_dt.date.fromisoformat(str((res or {}).get("forecast_date"))
                                       [:10])
                + _dt.timedelta(days=7)).isoformat()
    except ValueError:
        return ""


def _map_week(res: dict | None) -> str:
    """That week as the page writes it ("Jan 2"); "" without one."""
    from app.core import written
    return written.week_words(_first_week(res))


def _outlook_models(rid: str | None) -> dict:
    """{model: {fips: card}} from the bundle's cards_by_model (v3), models
    with data only; {} for older bundles (home then uses _outlook_cards'
    approximate sets)."""
    import json as _json

    from app.core import report_v2
    from app.core.runs import APP_STATE
    if not rid:
        return {}
    try:
        b = APP_STATE / "workroots" / rid / report_v2.BUNDLE_NAME
        if not b.is_file():
            return {}
        bundle, _ = _as_written(
            _json.loads(b.read_text(encoding="utf-8")), b.parent)
        if bundle.get("version") not in report_v2.SUPPORTED_BUNDLE_VERSIONS:
            return {}
        out = {}
        for m, cards in (bundle.get("cards_by_model") or {}).items():
            byf = {c["fips"]: c for c in (cards or {}).values()
                   if isinstance(c, dict) and c.get("fips")
                   and c.get("probs")}
            if byf:
                out[m] = byf
        return out
    except Exception:
        return {}          # a broken bundle degrades to the plain map


def _diagram_data(res: dict | None) -> dict:
    """Per-location annotations for the compartment diagram: fitted-parameter
    medians (results.json 'params'), last observation, 1-week median. No
    template reads the 'diagram' key today; test_pages covers this."""
    out = {"date": "", "has_pf2s": False, "locations": {}, "order": []}
    if not res:
        return out
    try:
        out["date"] = res.get("forecast_date", "") or ""
        params = res.get("params") or {}
        pf_p = params.get("pf") or {}
        p2_p = params.get("pf2s") or {}
        models = _hzmod.models_to_canonical(
            res.get("models") or {}, res.get(_hzmod.CONVENTION_KEY))
        out["has_pf2s"] = bool(p2_p) or bool(models.get("pf2s"))
        observed = res.get("observed") or {}
        picked = (models.get("pf") or models.get("analogue")
                  or models.get("ensemble") or {})
        for loc in set(pf_p) | set(p2_p) | set(observed) | set(picked):
            e = {}
            if isinstance(pf_p.get(loc), dict) and pf_p[loc]:
                e["pf"] = pf_p[loc]
            if isinstance(p2_p.get(loc), dict) and p2_p[loc]:
                e["pf2s"] = p2_p[loc]
            obs = observed.get(loc) or []
            if obs:
                e["obs"] = obs[-1]
            q1 = (picked.get(loc) or {}).get("0")   # one week ahead
            if isinstance(q1, dict) and q1.get("0.5") is not None:
                e["med1"] = float(q1["0.5"])
            if e:
                out["locations"][str(loc)] = e
        out["order"] = sorted(
            out["locations"],
            key=lambda l: (l.upper() not in ("US", "US (NATIONAL)"), l))
    except Exception:
        return {"date": "", "has_pf2s": False, "locations": {}, "order": []}
    return out


def _outlook_results_mtime(rid: str | None) -> float:
    """Outlook cache-key term: the run's results.json mtime (0.0 if none)."""
    if not rid:
        return 0.0
    from app.core.runs import APP_STATE
    try:
        return (APP_STATE / "workroots" / rid / "results.json").stat().st_mtime
    except OSError:
        return 0.0


def _outlook_files_mtime(rid: str | None) -> float:
    """Outlook cache-key term: when the files the map reads last changed
    (written.files_mtime; 0.0 if none)."""
    if not rid:
        return 0.0
    from app.core import written
    from app.core.runs import APP_STATE
    return written.files_mtime(APP_STATE / "workroots" / rid)


def _us_words(card: dict | None) -> str:
    """The national card's most likely category and how likely, as the
    state hovers word them: "stable 45%"; "" without a forecast."""
    probs = (card or {}).get("probs") or {}
    if not probs:
        return ""
    top = max(probs, key=probs.get)
    return f"{top.replace('_', ' ')} {float(probs[top]):.0%}"


def _gray_words(card_sets: list, scope: set | None,
                gaps: set | None) -> str:
    """The legend's words for the plain gray, as the hovers word the states
    that wear it under any model the toggle shows: "no data" while the
    run's scope is unknown; else "not in this run" for a state outside the
    scope, "no forecast" for one inside it that a model made no forecast
    for (a reporting gap wears the hatch, not this gray), or both."""
    if scope is None:
        return "no data"
    from app.core import usmap
    outside = inside = False
    for fips in usmap.state_paths():
        for cards in card_sets:
            card = cards.get(fips, {})
            # svg_map's own test for the hatch (usmap._state_view)
            if card.get("probs") or usmap._is_gap(fips, card, scope, gaps):
                continue
            if fips in scope:
                inside = True
            else:
                outside = True
    if inside and outside:
        return "not in this run or no forecast"
    return "no forecast" if inside else "not in this run"


@ttlcache.ttl_cache(ttl_s=300.0)
def _outlook_block_cached(rid: str | None, mtime: float,
                          has_report: bool = False,
                          files_mtime: float = 0.0) -> dict:
    """Home outlook (map, caption facts, model toggle), cached per (run,
    results mtime, whether its report is written, its files' mtime) so the
    long TTL never serves a stale map. Without the report no state promises
    or opens a section of it."""
    import json as _json
    res = None
    if rid:
        from app.core.runs import APP_STATE
        try:
            res = _json.loads((APP_STATE / "workroots" / rid
                               / "results.json").read_text(encoding="utf-8"))
        except Exception:
            res = None
    # latest run's outlook, else the empty-country silhouette
    map_svg, outlook_date, outlook_n, outlook_us = "", "", 0, ""
    outlook_src: dict = {}
    outlook_toggle, us_by_model, span, read = "", {}, "", ""
    try:
        from app.core import fitted, report_v2, usmap, written
        from app.core.usmap import map_legend, svg_map
        cards = {}
        try:
            cards, outlook_src = _outlook_cards(res, rid)
            if any(c.get("probs") for c in cards.values()):
                outlook_date = (res or {}).get("forecast_date", "")
            else:
                outlook_src = {}      # an empty map needs no model label
        except Exception:
            pass                      # no LOCATIONS/hub -> bare silhouette
        with_data = {c["abbr"] for c in cards.values() if c.get("probs")}
        # caption counts only colored jurisdictions (US has no state shape)
        outlook_n = len(with_data - {"US"})
        # the national category, which has no state shape: its most likely
        # category and how likely, beside the coverage
        outlook_us = _us_words(next((c for c in cards.values()
                                     if c.get("abbr") == "US"), None))
        # fitted_fips (bundle v4) lets hovers tell a reporting gap from 'not
        # fitted'; absent -> hovers claim only 'no data'
        scope = outlook_src.get("fitted_fips") if outlook_src else None
        scope = set(scope) if scope is not None else None
        gaps = outlook_src.get("gap_fips") if outlook_src else None
        gaps = set(gaps) if gaps is not None else None
        why = (outlook_src.get("no_forecast") or {}) if outlook_src else {}
        map_head = (f"<div class='{MAP_BOX}'>"
                    + ("<script>window.MAP_LINK='/output/report';</script>"
                       if has_report else "")
                    + svg_map(cards,
                              clickable=with_data if has_report else set(),
                              scope_fips=scope, gap_fips=gaps,
                              reasons=why.get(outlook_src.get("model"))))
        # the gray's words cover every model the toggle can show
        gray_sets = [cards]
        # toggle from the v3 bundle's per-model cards, else the approximate
        # sets; fewer than two models -> label only, never a dead control
        try:
            by_model = _outlook_models(rid) if outlook_src else {}
            if not by_model and outlook_src.get("approx"):
                by_model = outlook_src.get("by_model") or {}
            order = report_v2.toggle_models(by_model)
            names = outlook_src.get("names") or report_v2.MODEL_SHORT
            # the changes over more than one week, of the models shown
            shown = ({m: by_model[m] for m in order}
                     or {outlook_src.get("model"): cards})
            span = fitted.span_note(shown, names)
            # whether they read the run's files, for the map's tip (what
            # narrowed them: as the report says it, else the ledger's)
            read = written.source(
                shown.values(), outlook_src["tail"] if "tail" in outlook_src
                else shared._run_tail(rid))
            # the national line follows the toggle, as the states do
            us_by_model = {m: _us_words(by_model[m].get("US"))
                           for m in order}
            if len(order) >= 2:
                default = (outlook_src.get("model")
                           if outlook_src.get("model") in order
                           else order[0])
                payload = {m: {"states": usmap.state_swap_payload(
                                   by_model[m], scope_fips=scope,
                                   gap_fips=gaps, reasons=why.get(m)),
                               "us": {}}
                           for m in order}
                # a segmented pair in the map's bar (the kit's uk-seg)
                outlook_toggle = usmap.model_toggle(
                    order, report_v2.map_labels(names), default, payload,
                    group_id="outlook-model", btn_class="quiet",
                    active_class="gold", wrap_class="uk-seg",
                    short_labels=names)
                gray_sets += [by_model[m] for m in order]
        except Exception:
            outlook_toggle = ""
        map_svg = (map_head + map_legend(_gray_words(gray_sets, scope, gaps))
                   + "</div>")
    except Exception:
        pass
    return {"map_svg": map_svg, "outlook_date": outlook_date,
            "outlook_n": outlook_n, "outlook_us": outlook_us,
            "us_by_model": us_by_model,
            "label": outlook_src.get("label", ""),
            "approx": bool(outlook_src.get("approx")),
            "span": span, "from": read, "toggle": outlook_toggle}


def _outlook_block(rid: str | None) -> dict:
    return _outlook_block_cached(rid, _outlook_results_mtime(rid),
                                 _has_report(rid), _outlook_files_mtime(rid))


def _has_report(rid: str | None) -> bool:
    """Whether the latest run wrote its weekly report (the map bar's link
    and /output/report serve it). Read per request, outside the outlook
    cache: the report may land after results.json."""
    if not rid:
        return False
    from app.core.runs import APP_STATE
    return (APP_STATE / "workroots" / rid / "report.html").is_file()


def _modified(res: dict | None) -> bool:
    """Whether the run the map shows was made with modified model
    settings (runs.is_modified: a knobs record in its spec, whatever its
    files were named); False for no run or an unreadable spec."""
    from app.core.runs import is_modified
    try:
        return bool(res) and is_modified((res or {}).get("spec", ""))
    except Exception:
        return False


#: the Setup card's component names, by flubnf.settings.check() key and by
#: version key (the two name one component once, never twice). The engine
#: is one component however many parts the check and the probe see
#: (its venv, the PyBNF fork, bngsim): one install step, counted once
ENGINE_NAME = "Particle-filter engine"
_CHECK_NAMES = {"FLUBNF_HUB": "FluSight data", "FLUBNF_BNG": "BioNetGen",
                "perl": "Perl", "FLUBNF_PY_ENGINE": ENGINE_NAME,
                "FLUBNF_PYBNF": ENGINE_NAME,
                "FLUBNF_PY_ENGINE_PUBLIC": ENGINE_NAME}
_VERSION_NAMES = (("pybnf", ENGINE_NAME), ("bngsim", ENGINE_NAME),
                  ("bionetgen", "BioNetGen"), ("perl", "Perl"),
                  ("fastapi", "FastAPI"), ("plotly", "Plotly"))
#: what each missing component is, in plain words (the check's own phrase
#: names its parts; the path looked at follows in the row's "?")
_ROW_WORDS = {
    "FLUBNF_HUB": "The FluSight hub's data: truth vintages and the "
                  "locations table",
    "FLUBNF_BNG": "BioNetGen's BNG2.pl, which builds each cell's reaction "
                  "network",
    "perl": "Perl, which runs BNG2.pl",
    "FLUBNF_PY_ENGINE": "The particle filter's own Python, with PyBNF and "
                        "bngsim",
    "FLUBNF_PYBNF": "The PyBNF fork that holds the particle filter",
    "FLUBNF_PY_ENGINE_PUBLIC": "The public engine's own Python, with "
                               "lanl/PyBNF and bngsim from "
                               "engine-requirements.txt",
}


def _setup_rows(missing: list) -> list:
    """The Setup card's rows for what check() reports missing, one per
    component: [{"name", "words", "paths": [(path, variable)]}]; the
    engine's parts fold into one row, each path kept. `words` is the
    component in plain words, then the check's own detail when it has one
    (a clone present but sparse, a checkout without pf.py)."""
    rows = []
    for var, path, why in missing or []:
        name = _CHECK_NAMES.get(var, var)
        _head, _sep, rest = why.partition(": ")
        words = _ROW_WORDS.get(var, _head)
        if rest:
            words += f": {rest}"
        for r in rows:
            if r["name"] == name:
                r["paths"].append((path, var))
                r["words"] += f". {words}"
                break
        else:
            rows.append({"name": name, "words": words,
                         "paths": [(path, var)]})
    return rows


def _setup_gaps(missing: list, versions: dict,
                engine_known: bool = False) -> list:
    """The Setup card's badge, as names: every component check() reports
    missing and every version the probe reads as "not installed" (PyBNF
    only while the engine build is unknown, as its value shows), each
    component once. A version still resolving is not counted (the page
    recounts when the probe lands)."""
    names = []
    for m in missing or []:
        n = _CHECK_NAMES.get(m[0], m[0])
        if n not in names:
            names.append(n)
    for key, n in _VERSION_NAMES:
        if key == "pybnf" and engine_known:
            continue
        if (versions or {}).get(key) == "not installed" and n not in names:
            names.append(n)
    return names


def _setup(hub: bool = True) -> dict:
    """The Setup card's context (_setup.html). ``hub`` False leaves the
    FluSight data out of what is missing."""
    from flubnf.settings import check
    missing = [m for m in check(verbose=False) if hub or m[0] != "FLUBNF_HUB"]
    return {"versions": VERSIONS, "missing": missing,
            "setup_rows": _setup_rows(missing),
            "setup_gaps": _setup_gaps(missing, VERSIONS, _engine_known()),
            "setup_checked": _setup_gaps(missing, {}),
            # the badge waits while any version is still resolving (a cold
            # launch): the page recounts when the probe lands
            "setup_pending": any(v == VERSION_PENDING
                                 for v in VERSIONS.values()),
            "engine_name": ENGINE_NAME,
            # the engine this copy runs, in words, and the switch to the
            # private engine when the default is missing and that one is
            # installed here
            "engine_words": _engine_words(),
            "engine_fallback": _engine_fallback()}


def _template_head(rows: int = 3) -> list:
    """The hubverse template's header and first ``rows`` rows, without its
    location_name column (Home shows what a hub's file looks like, and most
    hold codes alone); [] when it cannot be read."""
    import csv
    from itertools import islice
    p = state.UI_DIR / "static" / "dataset-template-hubverse.csv"
    try:
        with p.open(encoding="utf-8", newline="") as f:
            got = list(islice(csv.reader(f), rows + 1))
        k = got[0].index("location_name")
        return [r[:k] + r[k + 1:] for r in got]
    except (OSError, ValueError, IndexError):
        return []


def _own_home(request: Request):
    """Home for your own data (home_own.html): the dataset last opened, its
    newest forecast (else the newest on any) and whether the filter's
    engine is here."""
    from app.core import knobs as _knobs
    from app.core.report_v2 import MODEL_SHORT
    from app.ui import datasets_ui as _dsu, source as _source
    from app.ui.routes.output import own_forecasts
    named = dict(_dsu.choices())
    ds = _dsu.get_dataset(_source.pick(named))
    own = own_forecasts()
    # of this file: last week's forecast is not this week's
    mine = [r for r in own if ds is not None and r["dataset_id"] == ds.id]
    return templates.TemplateResponse(request, "home_own.html", {
        "hub_runs": _source.has_hub_runs(),
        **_source.page(_source.OWN), "active": "Home",
        "dataset": ({"id": ds.id, "name": ds.name,
                     "label": named.get(ds.id, ds.name),
                     "last": ds.meta["date_range"][-1]}
                    if ds is not None else None),
        "latest": (mine or own or [None])[0], "forecast": bool(mine),
        "example": _template_head() if ds is None and not own else [],
        "filter_name": _dsu.FILTER,
        "groundhog": MODEL_SHORT[_knobs.MEMBERS[1]], **_setup(hub=False),
        "pf_state": _start_pf_state()})


@router.get("/", response_class=HTMLResponse)
def home(request: Request, tab: str = ""):
    """The FluSight forecast, or your own data's Home: the one the header's
    switch names (tab=own, tab=hub), else the source last shown."""
    from app.ui import source as _source
    if tab == "own" or (tab != "hub" and _source.current() == _source.OWN):
        return _own_home(request)
    _source.remember(_source.HUB)
    _t0 = time.perf_counter()
    state._trace("home: request begin")
    try:
        rid, res = shared._latest_results()
    except Exception:
        rid, res = None, None
    pending = not _outlook_ready()
    if pending:
        # give the warm pass 1.5 s so a warm machine paints complete
        state._WARM_DONE.wait(1.5)
        pending = not _outlook_ready()
    if pending:
        # truly cold start: silhouette + preparing note now; the page polls
        # /api/outlook-ready and reloads once
        from app.core.usmap import map_legend, svg_map
        ob = {"map_svg": (f"<div class='{MAP_BOX}'>"
                          + svg_map({}, clickable=set()) + map_legend()
                          + "</div>"),
              "outlook_date": "", "outlook_n": 0,
              "label": "", "approx": False, "toggle": ""}
    else:
        ob = _outlook_block(rid)
    from app.ui.routes.output import _reference_date
    # Start here comes first, before the map, when the map has no forecast.
    # The cold paint cannot read the outlook (the import it exists to
    # avoid), but with no stored run the map it reloads into has none: the
    # card takes that place there too, so the reload leaves it where it is.
    # With a stored run it sits beside the record, as the weekly view has
    # it; a stored run whose outlook turns out empty is the one case the
    # reload still moves it. Its steps say where this computer stands only
    # off the cold paint (the data read imports pandas): plain until then
    first = rid is None if pending else not ob["outlook_date"]
    states = first and not pending
    newest, data_why = _start_data() if states else ("", "")
    state._trace(f"home: outlook ready at +{time.perf_counter() - _t0:.2f}s "
                 f"(pending={pending}), rendering")
    return templates.TemplateResponse(request, "home.html", {
        "active": "Home", "page_source": _source.HUB,
        "map_svg": ob["map_svg"],
        "outlook_date": ob["outlook_date"],
        # the round the date answers, as Output and the report head it
        "outlook_ref": (_reference_date(ob["outlook_date"])
                        if ob["outlook_date"] else ""),
        # the run the map shows, by its name (shared._run_name), and its page
        "outlook_name": (shared._run_name(rid or "", (res or {}).get("spec")
                                          or "", asof=ob["outlook_date"])
                         if ob["outlook_date"] else None),
        "outlook_rid": rid if ob["outlook_date"] else "",
        # the run made with modified model settings: its run line says so
        # (read once the map is drawn: the settings module is a science
        # import the cold paint avoids)
        "outlook_modified": bool(ob["outlook_date"]) and _modified(res),
        "outlook_n": ob["outlook_n"], "outlook_us": ob.get("outlook_us", ""),
        # the week the map is about (once the map is drawn, as above), and
        # whether it reads the run's files
        "outlook_week": _map_week(res) if ob["outlook_date"] else "",
        "outlook_from": ob.get("from", "") if ob["outlook_date"] else "",
        "outlook_us_by_model": ob.get("us_by_model", {}),
        "outlook_model_label": ob["label"],
        "outlook_approx": ob["approx"],
        "outlook_span": ob.get("span", ""),
        "outlook_toggle": ob["toggle"],
        "outlook_pending": pending,
        "outlook_report": bool(ob["outlook_date"]) and _has_report(rid),
        "diagram": _diagram_data(res), **_setup(),
        # Start here: its place (before the map on a first run) and, off
        # the cold paint, its steps' states: the Data step's caption and
        # the Forecast step's (home.html start_here)
        "start_first": first, "start_states": states,
        "start_newest": newest, "start_data_why": data_why,
        "start_examples": len(state.data_mod.example_weeks()) if states
        else 0,
        "start_pf_state": _start_pf_state() if states else ""})


def _sentence(words: str) -> str:
    words = words.strip()
    return words[:1].upper() + words[1:] + ("" if words.endswith(".") else ".")


def _hub_step(gate: str) -> str:
    """The step that gets the hub's data, in a sentence, after the run
    gate's reason (data.hub_state's word), as the setup scripts take each
    state: setup fetches into an absent or an empty folder (setup.ps1
    only where nothing is) and widens a sparse clone; it refuses a file or
    a folder that is no clone, which data.hub_missing's words say to move
    first. A folder the gate passes with nothing a run can read ("") gets
    a fresh clone once moved aside: setup leaves a clone that has its
    folders as it is."""
    from app.ui import templating
    setup = templating.hub_setup_text()
    if gate == "empty" and templating._platform() == "win32":
        return f"Delete it, then {setup}."
    if gate == "empty":
        return f"To fetch the data into it, {setup}."
    if gate == "sparse":
        return f"To add it, {setup}."
    if gate in ("absent", "file", "folder"):
        return f"To fetch the data, {setup}."
    return (f"Move or rename the folder, then {setup}: setup fetches a "
            "fresh clone.")


def _start_data() -> tuple:
    """(week, why) for the first-run Data step. When a forecast can run
    on the hub, week is the newest week the hub's own data holds (its
    live target file or its archive), for "through <week>", and why is
    "". Otherwise week is "" and why says what stops it, in a plain
    sentence, then the step to take (_hub_step): the run gate's own
    reason (data.hub_missing, the test a run must pass), no locations
    table in the hub (a run that passes the gate reads it, and fails), or
    no week in the hub at all. data.newest_week also counts the shipped
    snapshots, which every copy holds: a week found only there is not the
    hub's. A hub folder that is not there at all is hub_missing's to
    report. It imports pandas: never on the cold paint, which exists to
    avoid that import."""
    d = state.data_mod
    try:
        why = d.hub_missing()
        if why:
            try:
                gate = d.hub_state()
            except Exception:
                gate = ""
            return "", f"{_sentence(why)} {_hub_step(gate)}"
        hub = Path(d.HUB)
        if hub.is_dir() and not Path(d.LOCATIONS).is_file():
            return "", (f"The hub folder {hub} has no "
                        f"auxiliary-data/locations.csv. {_hub_step('')}")
        week = d.newest_week()
        if week and week in d.shipped_weeks():
            live, archive = d.live_newest_week(), d.archive_vintages()
            if week != live and week not in archive:
                week = max([w for w in (live, archive[-1] if archive
                                        else None) if w], default=None)
        if not week:
            return "", (f"The hub folder {hub} holds no weeks of data. "
                        f"{_hub_step('')}")
        return week, ""
    except Exception as e:
        why = _sentence(f"the hub data could not be read: "
                        f"{e or type(e).__name__}")
        try:
            step = _hub_step("")
        except Exception:
            return "", why
        return "", f"{why} If it stays so, {step[:1].lower()}{step[1:]}"


def _start_pf_state() -> str:
    """The particle-filter engine in one word (pipeline._pf_engine_state:
    absent, broken or ready), for the first-run Forecast step; "" when it
    cannot be read."""
    try:
        from app.ui import pipeline
        return pipeline._pf_engine_state()
    except Exception:
        return ""


def _engine_words() -> str:
    """The engine this copy runs, in words (engine_build.engine_words);
    "" when it cannot be said."""
    try:
        from app.core.engine_build import engine_words
        return engine_words()
    except Exception:
        return ""


def _engine_fallback():
    """templating._engine_fallback_hint, or "" when it cannot be read."""
    try:
        from app.ui.templating import _engine_fallback_hint
        return _engine_fallback_hint()
    except Exception:
        return ""


def _engine_known() -> bool:
    """Whether the engine build is known (PyBNF then shows its build, not
    its probed version); False when it cannot be read."""
    try:
        from app.ui.versions import engine_build_view
        return bool(engine_build_view().get("known"))
    except Exception:
        return False


@router.get("/api/outlook-ready")
def api_outlook_ready():
    """Whether home's outlook now renders inline (polled by the cold first
    paint's preparing state)."""
    return {"ready": _outlook_ready()}
