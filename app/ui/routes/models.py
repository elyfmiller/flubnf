"""Models (GET /models, GET /model/{name}): one page per shipped model and
the two-strain research view, with the model's BNGL template source and the
latest run's fans. An APIRouter server.py includes.
"""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from markupsafe import Markup

from app.core import oracle_text as ot
from app.core import runs as _runs
from app.ui import forecast_aids, pipeline, shared, state, templating
from app.ui.forms import _default_forecast_date, _knobs
from app.ui.shared import _run_label, _run_name
from app.ui.state import REPO, _last_form, _status
from app.ui.templating import _member_colors, _script_json, templates

router = APIRouter()

# Each page's header, per model: the kind and status badges beside the
# name, the one line under it (the collapsed-summary phrase this page
# always had, its "Kind:" lead now the badge), two facts from the
# description as labelled values, and the full description, which opens
# beneath in a fold. The relWIS record the descriptions used to end on is
# _record's.
HEADERS = {
    "pf": {
        "kind": "Mechanistic", "research": False,
        "tagline": ("A compartment model fitted weekly, blended with past "
                    "seasons' growth"),
        "facts": [("Fitted to", "NHSN admissions, from August 1"),
                  ("Fitted by", "PyBNF's particle filter, each week")],
        "blurb": ("The SIHRS compartment model (Susceptible, Infected, "
                  "Hospitalized, Recovered, with seasonal transmission and "
                  "waning immunity, written in BNGL) is fitted each week by "
                  "PyBNF's particle filter from August 1 through the newest "
                  "week of NHSN admissions as archived on the forecast date. "
                  "The Oracle step then gives each forecast sample path one "
                  "donor growth path from an earlier season at the same "
                  "calendar week, the calendar-donor principle the Groundhog "
                  "uses, and grows it at the geometric mean of the two, "
                  "propagated from the filter's own current state. The "
                  "Groundhog applies donor growth ratios to the last observed "
                  "count instead; the two are submitted as separate models "
                  "and nothing is blended between them."),
    },
    "analogue": {
        "kind": "Empirical", "research": False,
        "tagline": ("The latest count scaled by past seasons' growth at this "
                    "calendar week"),
        "facts": [("Donors", "NHSN admissions and FluSurv-NET, equal weight"),
                  ("Matched on", "calendar week, within two epiweeks"),
                  ("Favoured", "own and similar-sized weeks")],
        "blurb": ("The empirical model: it pools the weeks of earlier "
                  "seasons within two epiweeks of the forecast date across "
                  "jurisdictions, with the jurisdiction's own past weeks "
                  "carrying half of the weight and weeks sized like its "
                  "latest count the most, and scales the latest value "
                  "by the quantiles of their growth to each horizon, with no "
                  "epidemic mechanism. Donors are NHSN admissions (2021-22 "
                  "excluded: the archive holds only its growth phase) and a "
                  "committed FluSurv-NET bank, pooled across sites, shrunk "
                  "to the admissions scale, at equal weight."),
    },
    "pf2s": {
        "kind": "Mechanistic", "research": True,
        "tagline": "Influenza A and B as two SIHRS circuits",
        "facts": [("Fitted to", "NHSN admissions and NREVSS typed positives"),
                  ("Circuits", "influenza A and B, independent")],
        "blurb": ("A research variant, not a shipped model: influenza A and "
                  "B as independent SIHRS circuits whose admissions sum, "
                  "fitted to NHSN admissions and NREVSS typed positives."),
    },
}
# no page for the retired blend (LosAlamos_NAU-CModel_Flu, see ENGINES)

#: relWIS bars run from 0 to this; the FluSight baseline (1.0) sits inside
RECORD_AXIS = 1.2


def _record(name: str) -> dict:
    """The model's relWIS record, for the header: the bars (this model
    against its comparison, drawn against the baseline at 1.0), the facts
    beside them, and the sentences they come from, word for word, for the
    Record toggletip. The Oracle SIHRS figures are oracle_text's."""
    fmt = ot.fmt
    if name == "pf":
        both, y23, three = (ot.RECORD["both"], ot.RECORD["2023-24"],
                            ot.RECORD["three"])
        bars = [("Oracle SIHRS", both["oracle"], True),
                (_runs.SIHRS_FILTER, both["filter"], False)]
        facts = [("Cells", ot.cells(both["cells"])),
                 ("Seasons", "2024-25 and 2025-26")]
        lines = [
            (f"relWIS vs the FluSight baseline (below 1 beats it), under "
             f"the earlier cell rule: "
             f"{fmt(both['oracle'])} against {_runs.SIHRS_FILTER}'s "
             f"{fmt(both['filter'])} on the same {ot.cells(both['cells'])} "
             f"cells of 2024-25 and 2025-26."),
            Markup("{} against {} in 2023-24 and {} against {} over three "
                   "seasons, a frozen-specification replication whose "
                   "prospective test is the 2026-27 season "
                   '(<a href="/methods#oracle">Methods</a>).').format(
                fmt(y23["oracle"]), fmt(y23["filter"]),
                fmt(three["oracle"]), fmt(three["filter"]))]
        return _bars({"bars": bars, "facts": facts, "lines": lines})
    if name == "analogue":
        # the shipped size-matched donors against the form they replaced on
        # 2026-10-23, on the same cells under FluSight's cell rule (README,
        # Measured record). The bare-analogue comparison (0.666 against
        # 0.771 on 15,340 cells) is the pooled form's under the earlier
        # rule: Methods keeps it, labelled so
        seasons = [("2023-24", 0.680), ("2024-25", 0.627),
                   ("2025-26", 0.645)]
        three, replaced, pooled_form, cells = 0.642, 0.660, 0.670, "17,116"
        return _bars({
            "bars": [("Groundhog", three, True),
                     ("Without size-matched donors", replaced, False)],
            "facts": [(s, fmt(v), _rule(v)) for s, v in seasons]
                     + [("Cells", cells)],
            "lines": [
                (f"Three-season relWIS vs the FluSight baseline on {cells} "
                 f"cells, FluSight's cell rule: {fmt(seasons[0][1])}, "
                 f"{fmt(seasons[1][1])} and {fmt(seasons[2][1])}; "
                 f"{fmt(three)} over the three seasons ({fmt(replaced)} "
                 f"without size-matched donors, submitted 2026-10-24; "
                 f"{fmt(pooled_form)} for the pooled form submitted "
                 f"2026-10-10 and 2026-10-17).")]})
    # the August 2026 ensemble gate on the seal of 2026-08-19, three
    # seasons pooled, before the donor-pool exclusion (docs/archive/
    # RELEASE-1.0.md, the seal table and the two-strain entry: equal thirds
    # 0.7189 against the two-member 0.7039). 0.719 is the three-member
    # ensemble (filter, analogue, two-strain), not the two-strain model
    # alone, and has no cell count; 0.704 is the 50/50 blend of the
    # filter and the analogue on 15,460 cells. No bar for the model alone
    with_it, without, cells = 0.719, 0.704, "15,460"
    # both scores beat the baseline (two checks), so the badge says how much
    # worse the ensemble scored with it added, from the two values
    return _bars({
        "bars": [("Ensemble with it (equal thirds)", with_it, True),
                 ("Ensemble without it (50/50)", without, False)],
        "facts": [("Seal", "2026-08-19"),
                  ("Seasons", "2023-24 to 2025-26"),
                  ("Donor pool", "before the exclusion")],
        "behind": {"text": f"{fmt(with_it - without)} worse as a third "
                           f"member"},
        "lines": [
            (f"Adding it as a third equal member scored worse: relWIS "
             f"{fmt(with_it)} for the ensemble in equal thirds against "
             f"{fmt(without)} for the 50/50 blend of the Liu-West filter "
             f"and the analogue (lower is better)."),
            ("Both figures: seal 2026-08-19, three seasons, before the "
             f"donor-pool exclusion. The 50/50 figure is on {cells} cells; "
             f"the equal-thirds figure has no cell count."),
            "So it is kept for research runs only."]})


def _engine_public() -> bool:
    """Whether this copy runs the public engine, the default
    (settings.engine_public); False when it cannot be read."""
    try:
        from flubnf.settings import engine_public
        return engine_public()
    except Exception:
        return False


def _rule(v: float) -> str:
    """The one relWIS rule's class: below 1 beats the baseline."""
    return "ok" if v < 1 else "bad"


def _bars(rec: dict) -> dict:
    """Bar widths and the baseline's place, as percentages of the axis;
    each score's ok/bad class; every fact as (label, value, state). The
    sentences are this module's own text and numbers: safe markup, so an
    apostrophe reads as typed in the page source too."""
    rec["lines"] = [Markup(x) for x in rec["lines"]]
    rec["bars"] = [{"label": lab, "text": ot.fmt(v), "this": this,
                    "rule": _rule(v),
                    "pct": round(100 * min(v, RECORD_AXIS) / RECORD_AXIS, 1)}
                   for lab, v, this in rec["bars"]]
    rec["facts"] = [f if len(f) == 3 else (*f, "") for f in rec["facts"]]
    rec["one"] = round(100 / RECORD_AXIS, 1)
    return rec


# === Models (/models, /model/{name}) -> model.html ===
@router.get("/models", response_class=HTMLResponse)
def models_page(request: Request):
    """The Models tab, defaulting to the PF view; /model/<name> routes stay
    live (reports and bookmarks link them)."""
    return model_page(request, "pf")


@router.get("/model/{name}", response_class=HTMLResponse)
def model_page(request: Request, name: str):
    # where each model tab points into the Methods page
    manchor = {"pf": "oracle", "analogue": "analogue",
               "pf2s": "two-strain"}
    if name not in HEADERS:
        # a page of the console (under Models, which lists the three)
        from app.ui.routes import output as output_routes
        return output_routes._notice(
            request, 404, "empty", f"No model named {name}",
            action=("/models", "Open Models"), active="Models",
            heading="Model")
    from app.core.archive_record import realtime_of
    # the newest real-time run, whatever its settings (badged when modified)
    rid, res = shared._latest_results()
    # a newer run of another kind (a vintage week, or one whose model
    # produced nothing) is on the Forecast tab: the card says so beside the
    # run it keeps to
    newest_rid, _ = shared._latest_results(newest=True)
    fanq, fan_facts = {}, {}
    if res and name in res.get("models", {}):
        from app.core.horizons import stored_models
        fanq = {loc: qs for loc, qs in stored_models(res)[name].items()
                if all(isinstance(v, dict) for v in qs.values())}
        # from the run's files where they hold the location, as the
        # Forecast tab draws them (the two-strain view has no hub file)
        from app.core.report_grid import MODELS
        if name in MODELS:
            fans, fan_facts = forecast_aids.written_fans(
                {name: fanq}, rid, res.get("forecast_date", ""))
            fanq = fans[name]
    # the member overlay belonged to the retired blend's page: always empty
    overlay = {}
    # after a restart the remembered form comes back here too, not only
    # once the Forecast tab is opened
    from app.ui import forecast_aids as _fa
    _fa.restore_last_form(_last_form, _default_forecast_date)
    form = dict(_last_form) or {"forecast_date": _default_forecast_date(),
                                "locations": ["all"], "replicates": 3}
    # BNGL-backed models show their template source, read at render time
    bngl_files = {"pf": "SIHRS_pop_min.bngl",
                  "pf2s": "SIHRS_pop_2strain_min.bngl"}
    bngl_src, bngl_file = "", bngl_files.get(name, "")
    if bngl_file:
        try:
            bngl_src = (REPO / "flubnf" / "templates" / bngl_file).read_text(
                encoding="utf-8")
        except OSError:
            bngl_src, bngl_file = "", ""
    header = HEADERS[name]
    has_fans = bool(fanq)
    # the models as that run ran them
    run_names = shared._run_model_names(rid, res)
    return templates.TemplateResponse(request, "model.html", {
        "active": "Models", "name": name,
        # title from the shared model-name map
        "title": templating._model_names().get(name, name),
        "header": header, "record": _record(name),
        "model_names_json": _script_json(run_names),
        # the run drawn did not apply the Oracle step this page describes
        # (it failed, or the run is from before it): its forecasts are the
        # filter's alone, and the card names them so
        "ran_as": (run_names[name] if has_fans and run_names[name]
                   != templating._model_names()[name] else ""),
        "member_colors_json": _script_json(_member_colors()),
        "manchor": manchor[name],
        # the research run control (research_run.html) lives ONLY on the
        # two-strain view, never on the Forecast form
        "research_panel": header["research"],
        "rid": rid,
        # the run's clock time (its id); the forecast date is `date`
        "run_when": _run_label(rid) if rid else "",
        # the run by its name, as every page names it (tips.runname)
        "run_nm": (_run_name(rid, (res or {}).get("spec") or "")
                   if rid else None),
        # a run with modified settings (its files under -modified names, or
        # the hub names by override): badged as Home, Storage and the run
        # page badge it
        "run_modified": _runs.is_modified((res or {}).get("spec", "")),
        # the run is the newest real-time one (a vintage only when none
        # exists): the card names it so, as a newer backtest is not here
        "run_realtime": realtime_of((res or {}).get("spec", "")),
        "newer_run": bool(newest_rid and newest_rid != rid),
        "date": (res or {}).get("forecast_date", ""),
        "fanq_json": _script_json(fanq), "has_fans": has_fans,
        "fan_facts_json": _script_json(fan_facts),
        "overlay_json": _script_json(overlay),
        "run_obs_json": _script_json((res or {}).get("observed", {})),
        # the weeks each member set aside: the fan starts before them
        "run_aside_json": _script_json(shared._run_aside(rid)),
        "bngl_src": bngl_src, "bngl_file": bngl_file,
        "bngl_lines": len(bngl_src.splitlines()),
        "form": form, "status": _status,
        # no hub folder: a Quick run is of one of these
        "example_weeks": state.data_mod.example_weeks(),
        # the Oracle SIHRS's runs (its quick run, the research run) need the
        # particle-filter engine: why not, else ''
        "pf_missing": pipeline._pf_engine_missing(pipeline._pf_engine_state()),
        # the research run's two-strain member has no counterpart in the
        # public engine, the default: pipeline skips it there
        "pf2s_private_only": _engine_public(),
        # the replicates field's range is the knob's (the Forecast panel's)
        "replicates_knob": _knobs.BY_KEY["pf.replicates"]})
