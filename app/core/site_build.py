"""PUBLIC SITE: what the site says (`flubnf site build`).

The public site generator (`flubnf site build` -> site/).

Reads app/state, or the folder FLUBNF_STATE_DIR names (season roots, the
newest run bundle), and the hub clone and writes a static,
offline-openable page. Nothing is typed by hand. app/state
is gitignored, so the generated page IS the published evidence, reviewed as
a diff and committed: site.json is data-only and pretty-printed so a
rebuild's diff shows which numbers moved.

SCORES. Each shipped model's own relWIS (the PF and the Groundhog; an older
payload's stored "ensemble" is printed as stored). No stored scores.json is
read (a test pins this): every season is rescored from each week's playback
payload under THE cell rule (app.core.scoring.cell_scored, FluSight's) and
the validated baseline. The Groundhog column is named for the form its
trees replayed (gh_label: the pooled form for every tree from before
2026-10-15). A tree replayed by the bare analogue (the seal) prints under
the Groundhog's pooled-form name with nothing here to say it is bare:
publish from a Groundhog replay.

HARVESTED, NOT RESTATED: Methods (methods.html through the console's own
Jinja env, diagrams included); the home.html perf table's relWIS (the drift
alarm, cross_check) and any placement columns (none since the 2026-08-24
withdrawal, docs/archive/RELEASE-1.0.md); the BNGL source verbatim; the DOIs
in flubnf/sihrs_priors.py. A cross-check mismatch is reported loudly in the
payload's `consistency` block, never silently reconciled.

Sections: discovery (seasons, pf's name), scoring, outlook, fans, harvest
of the app (placement, Methods, bibliography, BNGL), consistency, payload,
render (build).
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from app.core import horizons as hz
#: the console's state folder (FLUBNF_STATE_DIR moves it): the season
#: roots and run workroots are read where the console writes them
from app.core.runs import APP_STATE, SIHRS_FILTER, oracle_applied

APP = Path(__file__).resolve().parents[1]
REPO = APP.parent
TEMPLATES = APP / "ui" / "templates"
STATIC = APP / "ui" / "static"
BNGL = REPO / "flubnf" / "templates" / "SIHRS_pop_min.bngl"

#: site/, not docs/: docs/ holds hand-written, unpublished markdown (Pages
#: deploys from an Actions artifact, so the name is free)
OUT_DIR = REPO / "site"

PAYLOAD_NAME = "site.json"
PAGE_NAME = "index.html"
PLOTLY_NAME = "plotly.min.js"

#: payload schema version; bump when a consumer-visible shape changes
PAYLOAD_VERSION = 1

#: canonical hub horizons; app.core.horizons owns the convention
HORIZONS = hz.HORIZONS
#: median, 50% and 80% intervals: the levels both sources store (a live
#: run's results.json keeps only the five display levels)
FAN_LEVELS = (0.1, 0.25, 0.5, 0.75, 0.9)
#: observed weeks shown behind the forecast
OBS_WEEKS = 14
#: a run must cover this many jurisdictions to become the outlook (never a smoke run)
MIN_OUTLOOK_LOCATIONS = 40

#: the two shipped models; "ensemble" only for older payloads with a stored blend
MODEL_ORDER = ("pf", "analogue", "ensemble")
OFFICIAL_ORDER = ("FluSight-baseline", "FluSight-ensemble")

#: search order, also the tiebreak: the lab's own runs (retro/) beat the
#: sealed three-season record when at least as complete
ROOT_ORDER = (("lab run", APP_STATE / "retro"),
              ("sealed record", APP_STATE / "retro_seal"))


def _public_root(root) -> str:
    """A season root as site.json names it: relative to the checkout
    (app/state/retro/2025-26). Under a state folder FLUBNF_STATE_DIR moved
    elsewhere (a sibling such as flubnf-state included) it keeps that
    app/state/... name, never the machine's own path; a root outside both
    stays as it is."""
    p = Path(root)
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        pass
    try:
        return str(Path("app") / "state" / p.relative_to(APP_STATE))
    except ValueError:
        return str(p)


class BuildError(RuntimeError):
    """The build cannot produce an honest page (no seasons, no truth)."""


# ---------------------------------------------------------------- discovery

#: the mechanistic member's two names: trees replayed before the Oracle step
#: (every sealed record) store the plain filter under pf; and the season
#: tables' column where some seasons store the one and some the other
PF_LABEL_ORACLE = "Oracle SIHRS"
PF_LABEL_FILTER = SIHRS_FILTER
PF_LABEL_MIXED = "Mechanistic model"

#: the Groundhog column's names: the shipped form (own past weeks at half
#: of the donor weight since 2026-10-15, donor weeks of a similar size
#: weighted most since 2026-10-23) only when every published tree replayed
#: it; the pooled form every tree replayed before 2026-10-15; the
#: own-state form of 2026-10-15 to 2026-10-23; or more than one form
#: across seasons
GH_LABEL_SHIPPED = "Groundhog"
GH_LABEL_POOLED = "Groundhog (pooled form)"
GH_LABEL_MIXED = "Groundhog (mixed forms)"
GH_LABEL_OWN = "Groundhog (own-state form)"

#: the particle filter alone on the production engine's replay (reseal of
#: 2026-09-07, app/state/retro_reseal, 15,460 cells), per season: what
#: cross_check holds a site built from trees that predate the Oracle step
#: to. The console headlines the Oracle SIHRS (home.html's table,
#: oracle_text.RECORD) and names these only as the filter's ablation
#: (Methods, the Measured performance card's Oracle row)
FILTER_RESEAL_REL = {"2023-24": 0.840, "2024-25": 0.797, "2025-26": 0.846}


def tree_carries_oracle(root: Path) -> bool:
    """Whether a season tree's pf is the Oracle SIHRS member: its run
    record says the step was applied, or its weeks carry the step's
    provenance (oracle.json, written beside every week the step touched)."""
    from app.core import retro
    root = Path(root)
    s = (retro.read_meta(root).get("settings") or {})
    if s.get("oracle") == "applied":
        return True
    # a value that says the step was not applied (runs.oracle_applied):
    # the plain filter in any wording; no value reads the weeks below
    if s.get("oracle") and not oracle_applied(s.get("oracle")):
        return False
    # a plain-filter run writes oracle.json too, with "applied": false
    try:
        for w in sorted((root / "weeks").iterdir())[:3]:
            f = w / "oracle.json"
            if f.is_file():
                try:
                    got = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return False
                return isinstance(got, dict) and got.get("applied") is True
        return False
    except OSError:
        return False


def _week_applied(week_dir: Path) -> bool:
    """Whether one stored week's oracle.json says the step was applied
    (presence alone is not enough)."""
    try:
        return json.loads((Path(week_dir) / "oracle.json")
                          .read_text(encoding="utf-8")).get("applied") is True
    except (OSError, ValueError):
        return False


def season_pf_label(root) -> str:
    """What one season tree stores as pf: the member, or the filter alone
    without the Oracle step."""
    return (PF_LABEL_ORACLE if tree_carries_oracle(root)
            else PF_LABEL_FILTER)


def pf_label(seasons: dict) -> str:
    """The season tables' name for pf over `seasons`, the published ones
    that scored it: their trees' own name (season_pf_label) where they
    agree, PF_LABEL_MIXED where they do not (each row then says its own).
    With none, the member's, as runs.pf_member_name names a run whose
    filter never ran."""
    own = {season_pf_label(i["root"]) for i in seasons.values()}
    if len(own) > 1:
        return PF_LABEL_MIXED
    return own.pop() if own else PF_LABEL_ORACLE


def tree_gh_form(root):
    """The Groundhog form a season tree replayed, as its run record names it
    (settings.groundhog_local_pools, retro.py): None for the pooled form,
    which every record from before 2026-10-15 ran and carries no key for."""
    from app.core import retro
    s = retro.read_meta(Path(root)).get("settings") or {}
    return s.get("groundhog_local_pools") or None


def gh_label(seasons: dict) -> str:
    """The season tables' name for the Groundhog: its plain name only when
    every published season replayed the shipped form; the pooled form and
    the own-state form of 2026-10-15 each named when every tree ran it, and
    the mixed name otherwise. A tree's form is one of those three: any
    other value is a knob, and a modified-settings replay never publishes
    (discover_seasons)."""
    from app.core.engines.analogue import (EARLIER_SHIPPED_LOCAL_POOLS,
                                           shipped_local_pools)
    forms = [tree_gh_form(i["root"]) for i in seasons.values()]
    if forms and all(f == shipped_local_pools() for f in forms):
        return GH_LABEL_SHIPPED
    if all(f is None for f in forms):
        return GH_LABEL_POOLED
    own = EARLIER_SHIPPED_LOCAL_POOLS[-1][0]       # the 2026-10-15 form
    if forms and all(f == own for f in forms):
        return GH_LABEL_OWN
    return GH_LABEL_MIXED


def tree_knobs(root) -> dict:
    """The model-knobs record of a season tree's run record ({} for a
    shipped tree or one from before the registry)."""
    from app.core import retro
    try:
        return retro.season_knobs(retro.read_meta(Path(root)))
    except Exception:
        return {}


def discover_seasons(roots=ROOT_ORDER) -> dict:
    """{season: {"root", "origin", "weeks"}} for every season with stored
    weeks, across every known root.

    A season is any YYYY-YY directory with completed weeks. The more
    complete root wins; ROOT_ORDER breaks ties.
    """
    from app.core import playback

    found: dict = {}
    for origin, root in roots:
        if not Path(root).is_dir():
            continue
        for d in sorted(Path(root).iterdir()):
            if not d.is_dir() or not re.fullmatch(r"\d{4}-\d{2}", d.name):
                continue
            if tree_knobs(d):
                continue    # a modified-settings replay never publishes
            try:
                weeks = playback.season_weeks(d)
            except Exception:
                weeks = []
            if not weeks:
                continue
            prev = found.get(d.name)
            if prev is None or len(weeks) > len(prev["weeks"]):
                found[d.name] = {"root": d, "origin": origin, "weeks": weeks}
    return dict(sorted(found.items()))


# ------------------------------------------------------------------ scoring

def _score_payload(payload: dict, truth, n2f, bases_cache: dict) -> dict:
    """{model: [wis_sum, base_sum, cells]} for one stored week.

    THE cell rule (scoring.cell_scored) for every model; US excluded for
    ours and theirs alike (us_national.POOLED_INCLUDES_US).

    One asymmetry, on purpose: our models are scored on their own cells (as
    the published record was), and an official once per model of ours, on
    the cells that model scored (_beside), so each comparison is like with
    like. Under its own name an official holds the first of them
    (MODEL_ORDER).
    """
    import pandas as pd
    from app.core import scoring
    from app.core.scoring import _baseline_cells

    from app.core import us_national as usn

    def _pooled(block):
        return {k: v for k, v in (block or {}).items() if not usn.is_us(k)}

    asof = payload["asof"]
    T = pd.Timestamp(asof)
    ours = {m: _pooled(q) for m, q in (payload.get("models") or {}).items()}
    officials = {om: _pooled(q)
                 for om, q in (payload.get("official") or {}).items() if q}
    if not ours and not officials:
        return {}

    locs = set().union(*(set(b) for b in
                         list(ours.values()) + list(officials.values())))
    fips_set = {n2f[l] for l in locs if l in n2f}
    key = (asof, frozenset(fips_set))
    if key not in bases_cache:
        # a baseline that cannot be built fails the build (an empty dict would
        # silently drop the week from the published relWIS)
        try:
            bases_cache[key] = _baseline_cells(asof, fips_set, truth)
        except Exception as e:
            # BuildError: the CLI prints it as one line, not a traceback
            raise BuildError(
                f"baseline for week {asof} could not be built: {e}. "
                "The site build stops rather than publish a season that "
                "silently omits this week from its scores.") from e
    bases = bases_cache[key]

    def _score(qbl: dict, only: set | None):
        ws = bs = 0.0
        n = 0
        seen = set()
        for loc, hq in qbl.items():
            fips = n2f.get(loc)
            if not fips:
                continue
            for h in HORIZONS:
                raw = hq.get(h)
                if not raw:
                    continue
                cell = (fips, int(h))
                if only is not None and cell not in only:
                    continue
                try:
                    q = {float(k): float(v) for k, v in raw.items()}
                except (TypeError, ValueError):
                    continue
                actual = truth.get(
                    (fips, T + timedelta(days=7 * (int(h) + 1))))
                base = bases.get((fips, asof, int(h)))
                if not scoring.cell_scored(q, actual, base):
                    continue
                m = scoring.cell_metrics(q, actual)
                if m is None:
                    continue
                w = m["wis"]
                ws += w
                bs += float(base)
                n += 1
                seen.add(cell)
        return ([ws, bs, n] if n else None), seen

    out: dict = {}
    on: dict = {}                # model of ours -> the cells it scored
    for model in MODEL_ORDER:
        if model not in ours:
            continue
        acc, seen = _score(ours[model], None)
        if acc:
            out[model] = acc
            on[model] = seen
    for om, qbl in officials.items():
        if not on:
            acc, _seen = _score(qbl, None)
            if acc:
                out[om] = acc
        done: dict = {}          # the same cells are scored once
        for model, cells in on.items():
            k = frozenset(cells)
            if k not in done:
                done[k] = _score(qbl, cells)[0]
            if done[k]:
                out[_beside(om, model)] = done[k]
                out.setdefault(om, done[k])
    return out


def _beside(official: str, model: str) -> str:
    """The key of an official's score on the cells `model` scored."""
    return f"{official}@{model}"


def _as_published(totals: dict) -> dict:
    """Totals under the names the page prints: an official's are on the
    cells of the season's first model of ours, for the whole season."""
    out = {m: a for m, a in totals.items() if "@" not in m}
    first = next((m for m in MODEL_ORDER if m in totals), None)
    for m in list(out):
        if first and _beside(m, first) in totals:
            out[m] = totals[_beside(m, first)]
    return out


def _rel(acc) -> float | None:
    return (acc[0] / acc[1]) if acc and acc[1] else None


def _accumulate(totals: dict, scored: dict) -> None:
    """Add one week's (or season's) {model: [wis, base, cells]} into totals."""
    for model, acc in scored.items():
        t = totals.setdefault(model, [0.0, 0.0, 0])
        t[0] += acc[0]
        t[1] += acc[1]
        t[2] += acc[2]


def replay_length(info: dict) -> tuple:
    """(weeks in the season, whether its replay is short of them). The run
    record's count, where it has one; short when a replay has not finished,
    or finished without some of its weeks (retro.replay_season goes on past
    a week that fails)."""
    from app.core import retro
    meta = retro.read_meta(Path(info["root"]))
    stored = len(info["weeks"])
    try:
        total = max(int(meta.get("total_weeks") or 0), stored)
    except (TypeError, ValueError):
        total = stored
    return total, (meta.get("status") or "done") != "done" or stored < total


def _today() -> date:
    return date.today()


def ends_early(season: str, info: dict) -> bool:
    """Whether a replay ends before its season does: the season is still
    under way, or was when the replay finished and has had weeks since. Its
    run record says it is done all the same (its total_weeks are the weeks
    there were). A replay made after the season is never held to weeks that
    came to the hub archive later."""
    from app.core import retro
    if not info["weeks"]:
        return False
    try:
        end = date.fromisoformat(retro.season_bounds(season)[1])
    except ValueError:                   # not a season's name
        return False
    if _today() <= end:
        return True
    try:
        made = datetime.fromtimestamp(float(retro.read_meta(
            Path(info["root"])).get("finished_utc")), timezone.utc).date()
    except (TypeError, ValueError, OverflowError, OSError):
        return False                     # a tree that says no time
    return made <= end and any(
        w > info["weeks"][-1] for w in retro.season_vintages(season))


def score_season(season: str, info: dict, truth, n2f,
                 bases_cache: dict | None = None) -> dict:
    """One season, week by week, from its stored playback payloads.

    Returns per-model totals and the per-week cumulative relWIS series.
    Payloads come through playback.build_week (cached or rebuilt), so no
    separate warming step is needed. A week that cannot be read stops the
    build, as a missing baseline does: a season never publishes a score
    that silently leaves a week out.
    """
    from app.core import playback

    bases_cache = {} if bases_cache is None else bases_cache
    totals: dict = {}
    weekly = []
    weeks: dict = {}             # model -> the weeks it has a score for
    for asof in info["weeks"]:
        try:
            payload = playback.build_week(info["root"], season, asof)
        except Exception as e:
            raise BuildError(
                f"{season}: week {asof} could not be read: {e}. The site "
                "build stops rather than publish a season that silently "
                "omits this week from its scores.") from e
        wk = _score_payload(payload, truth, n2f, bases_cache)
        _accumulate(totals, wk)
        for m in wk:
            weeks[m] = weeks.get(m, 0) + 1
        weekly.append({
            "asof": asof,
            "week": {m: round(_rel(a), 4) for m, a in _as_published(
                wk).items() if _rel(a) is not None},
            "cum": {m: round(_rel(t), 4) for m, t in _as_published(
                totals).items() if _rel(t) is not None},
        })
    total, short = replay_length(info)
    return {
        "season": season,
        "origin": info["origin"],
        "root": _public_root(info["root"]),
        "weeks": len(info["weeks"]),
        "season_weeks": total,
        "short": short,
        "ends_early": ends_early(season, info),
        "first_week": info["weeks"][0] if info["weeks"] else None,
        "last_week": info["weeks"][-1] if info["weeks"] else None,
        # of the model the row's cells and ensemble are on (_as_published)
        "scored_weeks": next((weeks[m] for m in MODEL_ORDER if m in weeks),
                             0),
        "models": {m: {"rel": round(_rel(a), 4), "cells": a[2]}
                   for m, a in _as_published(totals).items()
                   if _rel(a) is not None},
        "weekly": weekly,
        "_totals": totals,
        "_weeks": weeks,
    }


# ------------------------------------------------------------------ outlook

def _locations_frame():
    from flubnf.settings import load_locations
    return load_locations()


def _vintage_observed(asof: str) -> dict | None:
    """{location_name: [[date, value], ...]} as the archive held it ON the
    forecast date, or None when no vintage was archived for that date.

    The observed line and the map's "current" anchor are what the forecast
    SAW (NHSN revises the newest week ~4-5% up); a payload carries settled
    truth, which appears only in the settled overlay.
    """
    from app.core import data as data_mod

    try:
        df = data_mod.load_vintage(asof)
    except Exception:
        return None
    loc = _locations_frame()
    f2n = dict(zip(loc.location.str.zfill(2), loc.location_name))
    out: dict = {}
    for r in df.itertuples():
        name = f2n.get(r.location)
        if name:
            out.setdefault(name, []).append([str(r.date)[:10], float(r.value)])
    for series in out.values():
        series.sort()
    return out or None


def _cards_from_quantiles(models: dict, truth_by_loc: dict, asof: str) -> dict:
    """{model: {fips: hover card}} through the app's ONE categorical path.

    Every map surface uses report.categorical_probs_from_quantiles, so a
    category here matches the console's.
    """
    from app.core.html_page import esc
    from app.core.report import categorical_probs_from_quantiles
    from app.core.usmap import CATS

    loc = _locations_frame()
    n2f = dict(zip(loc.location_name, loc.location.str.zfill(2)))
    n2a = dict(zip(loc.location_name, loc.abbreviation))
    n2p = dict(zip(loc.location_name, loc.population.astype(float)))

    out: dict = {}
    for model, qbl in hz.models_to_canonical(models or {}).items():
        cards = {}
        for name, hq in (qbl or {}).items():
            fips = n2f.get(name, "")
            raw = (hq or {}).get("0")     # one week ahead, canonical
            series = [p for p in (truth_by_loc.get(name) or [])
                      if p[0] <= asof and p[1] is not None]
            if len(fips) != 2 or not raw or not series:
                continue
            try:
                q1 = {float(k): float(v) for k, v in raw.items()}
            except (TypeError, ValueError):
                continue
            last = float(series[-1][1])
            probs = categorical_probs_from_quantiles(
                q1, last, int(n2p.get(name, 0)), 0)
            if not probs:
                continue
            med = float(q1.get(0.5, 0.0))
            hover = (f"<b>{esc(name)}</b><br>current: {last:.0f}"
                     f"<br>1-wk median: {med:.0f}<br>" +
                     "<br>".join(
                         f"{c.replace('_', ' ')}: {probs.get(c, 0):.0%}"
                         for c in CATS))
            cards[fips] = {"probs": probs, "name": name,
                           "abbr": n2a.get(name, ""), "fips": fips,
                           "hover_html": hover,
                           "current": round(last, 1),
                           "median1": round(med, 1)}
        if cards:
            out[model] = cards
    return out


def _usable_cards(bundle: dict) -> dict:
    """{model: {fips: card}} from a bundle's cards_by_model, keeping only
    cards with a fips and probabilities, and only models with any."""
    stored = bundle.get("cards_by_model")
    by_model = {m: {c["fips"]: c for c in cards.values()
                    if isinstance(c, dict) and c.get("fips") and c.get("probs")}
                for m, cards in (stored if isinstance(stored, dict)
                                 else {}).items() if isinstance(cards, dict)}
    return {m: c for m, c in by_model.items() if c}


def _json_of(path: Path) -> dict:
    """A stored JSON object, {} when it is missing or cannot be read."""
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def _day_of(value) -> str:
    """A date's YYYY-MM-DD, "" when it is not one."""
    try:
        return date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return ""


def _run_asof(results: dict) -> str:
    """A stored run's forecast date (YYYY-MM-DD), "" when it says none."""
    from app.core.runs import _spec_dict
    return _day_of(results.get("forecast_date")) or _day_of(
        _spec_dict(results.get("spec", "")).get("forecast_date"))


def _own_data(spec) -> bool:
    """Whether a run was made on a dataset of the user's own."""
    from app.core.runs import _spec_dict
    extra = _spec_dict(spec).get("extra")
    return isinstance(extra, dict) and bool(extra.get("dataset"))


def _ledger_rows() -> dict:
    """{run id: {"spec", "status", "outcome"}} from the runs' ledger, read
    only (a build never makes or changes one), and from the close record of
    a run Clear ledger took out of it; {} when there is neither. A ledger
    that cannot be read stops the build: it says which week is the newest."""
    from app.core.runs import is_run_id, read_close_record
    roots = APP_STATE / "workroots"
    closed = {d.name: read_close_record(d) for d in (
        roots.iterdir() if roots.is_dir() else ()) if is_run_id(d.name)}
    out = {rid: {"spec": r.get("spec") or "",
                 "status": str(r.get("status") or ""),
                 "outcome": r.get("outcome") or ""}
           for rid, r in closed.items() if r}
    db = APP_STATE / "ledger.sqlite"
    if not db.is_file():
        return out
    try:
        con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            got = con.execute("SELECT run_id, spec_json, status, "
                              "outcome_json FROM runs").fetchall()
        finally:
            con.close()
    except (sqlite3.Error, OSError) as e:
        raise BuildError(f"the list of runs ({db}) cannot be read ({e}), so "
                         "the newest week, and what its run wrote, are not "
                         "known. Close anything that has it open, then "
                         "build again.") from e
    return {**out, **{
        str(r[0]): {"spec": r[1] or "", "status": str(r[2] or ""),
                    "outcome": r[3] or ""} for r in got}}


def _unfit(folder: Path, results: dict) -> tuple:
    """(bundle, why): the run's report bundle, and why the run cannot be the
    home map, "" when it can.

    A run can with per-model outlook cards for at least
    MIN_OUTLOOK_LOCATIONS jurisdictions AND a forecast from the filter (the
    map and the fans are then read from files: _run_files).
    Research runs and runs on your own data never reach the public site
    (older ones: by their spec).
    """
    from app.core import report_v2
    from app.core.runs import is_research
    spec = results.get("spec", "")
    if _own_data(spec):
        return {}, "a run on your own data"
    if results.get("research") or is_research(spec):
        return {}, "a research run"
    bundle = _json_of(folder / report_v2.BUNDLE_NAME)
    if bundle.get("version") not in report_v2.SUPPORTED_BUNDLE_VERSIONS:
        return bundle, "no report the site can read"
    most = max((len(c) for c in _usable_cards(bundle).values()), default=0)
    if most < MIN_OUTLOOK_LOCATIONS:
        return bundle, (f"{most} location{'' if most == 1 else 's'}, and the "
                        f"map needs {MIN_OUTLOOK_LOCATIONS}")
    if not (results.get("models") or {}).get("pf"):
        return bundle, "no forecast from the filter"
    return bundle, ""


def _named_run_source(run_id: str) -> tuple:
    """(run_id, bundle, results) for the run `--run` names, whatever its
    week or mode; a BuildError says why it cannot be the home map."""
    from app.core.runs import is_run_id
    folder = APP_STATE / "workroots" / run_id
    results = _json_of(folder / "results.json") if is_run_id(run_id) else {}
    if not results:
        raise BuildError(f"--run {run_id}: no stored run with that id has "
                         "results.")
    bundle, why = _unfit(folder, results)
    if why or not _run_asof(results):
        raise BuildError(f"--run {run_id}: {why or 'no forecast date'}.")
    return run_id, bundle, results


def _newest_run_source() -> tuple:
    """(run_id, bundle, results) for the run the home map shows when none is
    named, or (None, None, None) with no stored run.

    It is the real-time run of the newest forecast date any run on
    FluSight's data was made for, never one of an older week: a newer week
    whose runs stored no results (still going, or failed) stops the build
    too, until their folders are deleted (Storage). Where several can be
    shown, the newest of those that match the most of the hub's files for
    the round (submitted.rank); with none on the hub a BuildError names
    them, as it does when the week has runs and none can be shown. A run
    folder newer than every stored run, with no result and no record of its
    week, stops it too.
    """
    from app.core import submitted
    from app.core.archive_record import realtime_of
    from app.core.runs import _spec_dict, is_run_id

    roots = APP_STATE / "workroots"
    if not roots.is_dir():
        return None, None, None
    stored = []
    # a folder that is no run's (a copy made by hand) is not read
    for d in sorted((p for p in roots.iterdir()
                     if p.is_dir() and is_run_id(p.name)),
                    key=lambda p: p.name, reverse=True):
        results = _json_of(d / "results.json")
        asof = _run_asof(results)
        if asof and not _own_data(results.get("spec", "")):
            stored.append((asof, d, results))
    have = {d.name for _asof, d, _r in stored}
    rows = _ledger_rows()
    lost = sorted(d.name for d in roots.iterdir()
                  if d.is_dir() and is_run_id(d.name)
                  and d.name > max(have, default="")
                  and d.name not in rows
                  and not (d / "results.json").is_file())
    if lost:
        raise BuildError(
            f"nothing says which week {', '.join(lost)} was made for, and "
            "no stored run is newer: it has no results and is on no list of "
            "runs. Delete it on Storage; until then only a build that names "
            "a run (--run) or a replay (--season) goes on.")
    week = max((asof for asof, _d, _r in stored), default="")
    fit, left = [], []
    newer = {rid: (_day_of(_spec_dict(row["spec"]).get("forecast_date")), row)
             for rid, row in rows.items()
             if rid not in have and (roots / rid).is_dir()
             and not _own_data(row["spec"])}
    newer = {rid: v for rid, v in newer.items() if v[0] > week}
    if not stored and not newer:
        return None, None, None
    if newer:
        week = max(asof for asof, _row in newer.values())
        left = [f"{rid} (no stored results; its status is "
                f"{row['status'] or 'unknown'})"
                for rid, (asof, row) in sorted(newer.items()) if asof == week]
    for asof, d, results in stored:
        if asof != week:
            continue
        bundle, why = _unfit(d, results)
        if not why and not realtime_of(results.get("spec")):
            why = "a vintage run"
        if why:
            left.append(f"{d.name} ({why})")
        else:
            fit.append((d.name, bundle, results))
    if not fit:
        raise BuildError(
            f"no run of the newest week, {week}, can be the home map: "
            + "; ".join(left) + ". Name a run with --run, or a week of a "
            "replay with --season and --asof; a run deleted on Storage no "
            "longer counts.")
    if len(fit) > 1 and submitted.week(week):
        # the forecast shown is the hub's file (_run_files): the newest of
        # the runs that match the most of it lends the observations
        return max(fit, key=lambda f: (submitted.rank(week, f[0]) or 0, f[0]))
    if len(fit) > 1:
        raise BuildError(
            f"{len(fit)} real-time runs of {week} can be the home map: "
            + ", ".join(rid for rid, _b, _r in fit)
            + ". Name one with --run.")
    return fit[0]


def target_weeks(asof: str) -> list:
    """The four weeks a forecast made for `asof` is for, by horizon."""
    return [(date.fromisoformat(asof) + timedelta(days=7 * (h + 1)))
            .isoformat() for h in range(len(HORIZONS))]


def _run_files(run_id: str, asof: str, named: bool) -> tuple:
    """(files, sent): the forecasts the home page shows for a run's week,
    {model: {location key: {target week: {level: value}}}}.

    Once the hub holds NAU's files for the week, they are the hub's own
    copies (submitted.forecasts), `sent`: a file can be put together from
    several runs, or leave locations and weeks out, so no run's file stands
    for it. The record must say what the clone holds now, and a run named
    with --run must have written every file. With none on the hub, nothing
    says the run is what was sent: the build stops unless --run named it,
    and then its files are shown whole (report_grid.submitted_fans).
    """
    from app.core import report_grid, submitted

    held = submitted.week(asof) is not None
    unread = (f"the files sent for the week of {asof} cannot be read from "
              "the hub clone")
    try:
        behind = submitted.behind(asof)
    except (OSError, subprocess.SubprocessError) as e:
        if held:
            raise BuildError(f"{unread} ({e}). Check the clone (FLUBNF_HUB), "
                             "then press Update data.") from e
        behind = False          # no clone to ask, and nothing recorded
    if behind:
        raise BuildError(
            f"the hub clone holds files of yours for the week of {asof} that "
            "FluBNF has not read yet. Press Update data, then build again.")
    if not held:
        if not named:
            raise BuildError(
                f"the hub holds no file of yours for the week of {asof} that "
                "Update data has read, so nothing says that a run is what "
                "was sent. Press Update data once the hub has merged it, or "
                f"show the run as it is with --run {run_id}.")
        filed = report_grid.submitted_fans(APP_STATE / "workroots" / run_id)
        if not filed.get("pf"):
            raise BuildError(f"--run {run_id}: it wrote no file of the "
                             "filter's forecast.")
        return filed, False
    if named and submitted.rank(asof, run_id) != 2:
        raise BuildError(
            f"--run {run_id}: the hub holds your files for the week of "
            f"{asof}, and this run did not write them all, so it is not what "
            "was sent. Without --run the map shows the newest week's files "
            "as the hub holds them.")
    try:
        filed = submitted.forecasts(asof)
    except (OSError, subprocess.SubprocessError) as e:
        raise BuildError(f"{unread} ({e}). Press Update data, then build "
                         "again.") from e
    if not filed.get("pf"):
        raise BuildError(f"the hub holds no file of the filter's forecast "
                         f"for the week of {asof}.")
    return filed, True


def _week_runs(first: tuple, asof: str) -> list:
    """[(run id, bundle, results)]: `first`, then every other stored run of
    its week on FluSight's data, the newest first. One of a few locations
    counts: its forecasts can be in a file that was sent. A research run
    does not: it never reaches the public site."""
    from app.core import report_v2
    from app.core.runs import is_research, is_run_id
    out = [first]
    for d in sorted((APP_STATE / "workroots").iterdir(),
                    key=lambda p: p.name, reverse=True):
        if d.name == first[0] or not is_run_id(d.name):
            continue
        results = _json_of(d / "results.json")
        spec = results.get("spec", "")
        if _run_asof(results) == asof and not (
                _own_data(spec) or results.get("research")
                or is_research(spec)):
            out.append((d.name, _json_of(d / report_v2.BUNDLE_NAME), results))
    return out


def _writers(filed: dict, runs: list) -> dict:
    """{(model, location key): the first of `runs` whose own file holds that
    forecast as it was sent}; one that no stored run wrote is not in it."""
    from app.core import report_grid
    out: dict = {}
    for run in runs:
        if len(out) == sum(map(len, filed.values())):
            break
        own = report_grid.submitted_fans(APP_STATE / "workroots" / run[0])
        for m, by in filed.items():
            for k, weeks in by.items():
                have = (own.get(m) or {}).get(k) or {}
                if (m, k) not in out and all(
                        have.get(w) == q for w, q in weeks.items()):
                    out[m, k] = run
    return out


def _cards_from_files(filed: dict, runs: list, wrote: dict,
                      asof: str) -> dict:
    """{model: {fips: card}} for every location the files forecast the
    first week of, as the console reads a run's (written.cards: its Home
    map and its report), against the newest count that forecast was made
    on: that of the run that wrote it (_writers), else of the first of
    `runs` that has one. The build stops at a location with none: the page
    never leaves out one that was sent without saying so."""
    from app.core import written
    loc = _locations_frame()
    named = {a: {"abbr": a, "fips": str(f).zfill(2), "name": n,
                 "probs": {"stable": 1.0}} for a, f, n in zip(
                     loc.abbreviation, loc.location, loc.location_name)}
    blank = {m: {k: named[k] for k, weeks in by.items()
                 if k in named and target_weeks(asof)[0] in weeks}
             for m, by in filed.items()}
    seen: dict = {}

    def card(run, m, k):
        if run[0] not in seen:
            seen[run[0]] = written.cards(
                dict(run[1], cards_by_model=blank), filed)["cards_by_model"]
        c = seen[run[0]][m][k]
        return c if c.get("filed") else None
    out: dict = {}
    missing = set()
    for m, by in blank.items():
        for k, c in by.items():
            first = [wrote[m, k]] if (m, k) in wrote else []
            got = next(filter(None, (card(r, m, k)
                                     for r in (*first, *runs))), None)
            if got:
                out.setdefault(m, {})[c["fips"]] = got
            else:
                missing.add(c["name"])
    if missing and not any((r[1].get("grid") or {}).get("panels")
                           for r in runs):
        raise BuildError(
            f"the report stored with run {runs[0][0]} holds no counts (an "
            "older version of FluBNF wrote it), so the map cannot say how "
            "the forecast compares with them. Make the forecast for the "
            f"week of {asof} again, then build again.")
    if missing:
        raise BuildError(
            f"no stored run of the week of {asof} has a count for "
            f"{', '.join(sorted(missing))}, so the map cannot say how the "
            "forecast compares with it. Make a forecast for that week with "
            "every location in it, then build again.")
    return out


def _observations(filed: dict, runs: list, wrote: dict) -> dict:
    """{location name: its counts} the files' forecasts were made on, each
    location's from the run that wrote it, else the first that has it."""
    names = dict(zip(*(_locations_frame()[c] for c in (
        "abbreviation", "location_name"))))
    out = {}
    for m, by in filed.items():
        for k in by:
            for run in (*([wrote[m, k]] if (m, k) in wrote else []), *runs):
                seen = (run[2].get("observed") or {}).get(names.get(k))
                if seen:
                    out.setdefault(names[k], seen)
                    break
    return out


def _left_out(filed: dict, asof: str) -> bool:
    """Whether a file leaves out a location or a target week."""
    n = len(_locations_frame())
    return any(len(by) < n or any(t not in w for w in by.values()
                                  for t in target_weeks(asof))
               for by in filed.values())


def _run_words(run_id: str, asof: str, results: dict,
               writers: list | None = None, whole: bool = True) -> dict:
    """How the page names a run: its label (run_label, the year always
    said, since the page stays up), whether its model settings were
    changed, and its mode. With `writers` ([(run id, bundle, results)]),
    the runs that wrote what is shown, the settings are theirs; not `whole`:
    no stored run wrote some of it."""
    from app.core import run_label
    from app.core.archive_record import realtime_of
    from app.core.runs import is_modified, read_close_record
    folder = APP_STATE / "workroots" / run_id
    outcome = (_ledger_rows().get(run_id) or read_close_record(folder)
               or {}).get("outcome")
    spec = results.get("spec", "")
    said = run_label.text(
        asof, run_label.data_through(asof, outcome, folder),
        today="1900-01-01", fitted=run_label.fitted_through(outcome))
    changed = [bool(is_modified(res.get("spec", ""))) for _r, _b, res in
               ([(run_id, None, results)] if writers is None else writers)]
    modified = any(changed)
    live = realtime_of(spec)
    return {"mode": "realtime" if live else "vintage", "modified": modified,
            "origin": "live run" if live else "vintage run",
            "label": (said or f"forecast date {asof}")
            + (" · model settings changed from the defaults"
               + ("" if whole and all(changed) else " for some locations")
               if modified else "")}


def _modal_tally(cards: dict) -> dict:
    """{category: jurisdictions it is the most likely one of}, the most
    first, so an off-season wall of "stable" reads as data. The national
    total is no jurisdiction."""
    tally: dict = {}
    for f, c in cards.items():
        if f == "US":
            continue
        probs = c.get("probs") or {}
        if probs:
            top = max(probs, key=probs.get)
            tally[top] = 1 + tally.get(top, 0)
    return dict(sorted(tally.items(), key=lambda kv: -kv[1]))


def _count(cards: dict, drawn: set) -> dict:
    """The jurisdictions one model's forecast covers, how many of them the
    map draws, and the names of the others (Puerto Rico has no shape)."""
    have = {f: c for f, c in cards.items() if f != "US"}
    return {"forecast": len(have), "drawn": len(drawn & set(have)),
            "unmapped": sorted(c["name"] for f, c in have.items()
                               if f not in drawn)}


def build_outlook(seasons: dict, pin: tuple | None = None,
                  run: str | None = None) -> dict:
    """The home map and its per-model fills, plus the week's fans.

    Source: the newest week's real-time run (_newest_run_source), else,
    with no stored run, the newest retrospective week; the source is named
    on the page. `run` (a run id) or `pin` (season, asof) names the run or
    the retrospective week instead and is recorded; the default never picks
    a photogenic week.
    """
    from app.core import playback, usmap
    from app.core.report_v2 import MODEL_LABEL

    if run and pin:
        raise BuildError("--run names a run and --season or --asof a week of "
                         "a replay: give one of them.")
    rid, bundle, results = _named_run_source(run) if run \
        else (None, None, None) if pin else _newest_run_source()
    if bundle is not None:
        from app.core.report_v2 import bundle_asof
        asof = _run_asof(results) or bundle_asof(bundle)
        filed, sent = _run_files(rid, asof, named=bool(run))
        runs = [(rid, bundle, results)]
        if sent:
            runs = _week_runs(runs[0], asof)
        wrote = _writers(filed, runs) if sent else {}
        writers = list({w[0]: w for w in wrote.values()}.values())
        whole = not sent or len(wrote) == sum(map(len, filed.values()))
        cards_by_model = _cards_from_files(filed, runs, wrote, asof)
        # the runs that wrote the filter's; the hub's name where none did
        steps = [oracle_applied(w[2].get("oracle"))
                 for (m, _k), w in wrote.items() if m == "pf"] if sent \
            else [oracle_applied(results.get("oracle"))]
        source = {"kind": "run", "run_id": rid, "asof": asof,
                  "season": None, "pinned": bool(run),
                  **_run_words(rid, asof, results,
                               writers if sent else None, whole),
                  "sent": sent, "left_out": sent and _left_out(filed, asof),
                  # the stored runs that wrote the files, and whether they
                  # wrote all of them
                  "written_by": sorted(w[0] for w in writers),
                  "whole": whole,
                  # what the fan's mechanistic median is: the member when
                  # the run recorded the step's bank label, else the filter
                  # (runs.oracle_applied)
                  "pf_label": (PF_LABEL_ORACLE if any(steps) or not steps
                               else PF_LABEL_FILTER)}
        fans = _fans_from_files(
            filed, _observations(filed, runs, wrote), asof)
        names = dict(zip(*(_locations_frame()[c] for c in (
            "abbreviation", "location_name"))))
        bare = sorted({names[k] for by in filed.values() for k, w in by.items()
                       if k in names and names[k] not in fans
                       and {*w} & {*target_weeks(asof)}})
        if bare:
            raise BuildError(
                "no stored run has the counts before the forecast date of "
                f"{', '.join(bare)}, so there is no chart to draw. Make a "
                f"forecast for the week of {asof} with every location in it, "
                "then build again.")
    else:
        if not seasons:
            raise BuildError(
                "no forecast source: no run bundle covers the country and no "
                "retrospective season has stored weeks under app/state. Run a "
                "season (Retrospective tab) or a weekly forecast first.")
        season = max(seasons)
        info = seasons[season]
        asof = info["weeks"][-1]
        if pin:
            season = pin[0] or season
            if season not in seasons:
                raise BuildError(
                    f"--season {season}: no stored weeks. Available: "
                    + ", ".join(sorted(seasons)))
            info = seasons[season]
            asof = pin[1] or info["weeks"][-1]
            if asof not in info["weeks"]:
                raise BuildError(
                    f"--asof {asof}: {season} has no completed week there. "
                    f"Available: {info['weeks'][0]}..{info['weeks'][-1]}")
        payload = playback.build_week(info["root"], season, asof)
        vintage = _vintage_observed(asof)
        observed = vintage if vintage is not None else (
            payload.get("truth") or {})
        cards_by_model = _cards_from_quantiles(
            payload.get("models") or {}, observed, asof)
        source = {"kind": "retrospective", "run_id": None, "asof": asof,
                  "season": season, "origin": info["origin"],
                  "pinned": bool(pin),
                  "observations": ("vintage archived on the forecast date"
                                   if vintage is not None else
                                   "settled truth (no vintage archived for "
                                   "this date)"),
                  "label": f"{season} retrospective, week of {asof}",
                  "pf_label": (PF_LABEL_ORACLE if _week_applied(
                      Path(info["root"]) / "weeks" / asof)
                      else PF_LABEL_FILTER)}
        fans = _fans_from_payload(payload, observed)

    models = [m for m in MODEL_ORDER if m in cards_by_model]
    models += [m for m in sorted(cards_by_model) if m not in models]
    # the mechanistic map is named for what the source stored, as its fan is
    labels = {m: MODEL_LABEL.get(m, m) for m in models}
    if "pf" in labels:
        from app.core.report_v2 import CAT_FORECAST
        labels["pf"] = f"{source['pf_label']} {CAT_FORECAST}"
    if not models:
        raise BuildError("the forecast source carries no model with "
                         "categorical forecast cards")
    default = models[0]

    # a state a file leaves out says so, and opens the fan it has from the
    # other model's
    bare = {} if not source.get("sent") else {
        str(f).zfill(2): {"abbr": a, "name": n, "fips": str(f).zfill(2),
                          "hover_html": f"<b>{n}</b><br>not in the file sent"}
        for a, f, n in zip(*(_locations_frame()[c] for c in (
            "abbreviation", "location", "location_name"))) if a != "US"}
    fills = {m: usmap.state_swap_payload({**bare, **cards_by_model[m]})
             for m in models}
    hover = {f: {"name": c["name"], "abbr": c.get("abbr", ""),
                 "current": c.get("current"), "median1": c.get("median1"),
                 "probs": {k: round(float(v), 4)
                           for k, v in (c.get("probs") or {}).items()}}
             for f, c in cards_by_model[default].items()}

    tallies = {m: _modal_tally(cards_by_model[m]) for m in models}

    # PR is forecast but has no Albers shape: carry both counts
    counts = {m: _count(cards_by_model[m], set(fills[m])) for m in models}
    return {
        "source": source,
        "models": models,
        "labels": labels,
        "default_model": default,
        "fills": fills,
        "hover": hover,
        "counts": counts,
        "targets": target_weeks(asof),
        "modal_tally": tallies[default],
        "modal_tallies": tallies,
        "_cards": {**bare, **cards_by_model[default]},
        "fans": fans,
    }


# --------------------------------------------------------------------- fans

def _q_at(raw: dict, level: float):
    """One stored level, tolerating the float-format drift JSON round-trips
    introduce ("0.5" vs "0.50")."""
    if not raw:
        return None
    key = str(level)
    if key in raw:
        return float(raw[key])
    try:
        best = min(raw, key=lambda k: abs(float(k) - level))
    except (TypeError, ValueError):
        return None
    return float(raw[best]) if abs(float(best) - level) < 1e-9 else None


def _fan_entry(obs, settled, hq_pf, hq_an, alone: bool = False
               ) -> dict | None:
    """One location's fan: the PF's intervals and median, the Groundhog's
    median as the overlay (`an`), or by itself (`alone`) where the PF has
    no forecast."""
    if not obs or not (hq_pf or alone):
        return None
    q = {}
    for h in HORIZONS:
        raw = (hq_pf or {}).get(h)
        vals = {str(L): _q_at(raw, L) for L in FAN_LEVELS} if raw else {}
        if all(v is not None for v in vals.values()) and vals:
            q[h] = {k: round(v, 2) for k, v in vals.items()}
    if not q and not alone:
        return None
    entry = {"obs": obs[-OBS_WEEKS:], "settled": settled, "q": q}
    med = {h: _q_at((hq_an or {}).get(h), 0.5) for h in HORIZONS}
    med = {h: round(v, 2) for h, v in med.items() if v is not None}
    if med:
        entry["an"] = med
    return entry if q or med else None


def _fans_from_payload(payload: dict, observed: dict | None = None) -> dict:
    """All-location fans from a retrospective week.

    OBSERVED = the vintage as of the forecast date (what it saw); SETTLED =
    the payload's truth for the four target weeks, only those that have
    arrived (none for a live week: no overlay, no legend entry). A season
    of the Groundhog alone has its line.
    """
    asof = payload["asof"]
    truth = payload.get("truth") or {}
    observed = truth if observed is None else observed
    models = payload.get("models") or {}
    pf, an = models.get("pf") or {}, models.get("analogue") or {}
    targets = [(datetime.fromisoformat(asof)
                + timedelta(days=7 * (h + 1))).date().isoformat()
               for h in (0, 1, 2, 3)]
    out = {}
    for name in sorted({*pf, *an}):
        obs = [[d, v] for d, v in (observed.get(name) or [])
               if d <= asof and v is not None]
        by_date = {d: v for d, v in (truth.get(name) or []) if v is not None}
        settled = [[d, by_date[d]] for d in targets if d in by_date]
        e = _fan_entry(obs, settled, pf.get(name), an.get(name), alone=True)
        if e:
            out[name] = e
    return out


def _fans_from_files(filed: dict, observed: dict, asof: str) -> dict:
    """The fan of every location in either model's file, as _run_files gives
    them: the observations they were made on (`observed`), and the settled
    overlay for the target weeks that have landed since."""
    import pandas as pd

    from app.core import scoring
    loc = _locations_frame()
    names = dict(zip(loc.abbreviation, loc.location_name))
    fips = dict(zip(loc.location_name, loc.location.str.zfill(2)))
    weeks = target_weeks(asof)
    truth, _n2f = scoring.load_truth()

    def grid(m):
        return {names[k]: {str(h): by[w] for h, w in enumerate(weeks)
                           if w in by}
                for k, by in (filed.get(m) or {}).items() if k in names}
    pf, an = grid("pf"), grid("analogue")
    out = {}
    for name in sorted({*pf, *an}):
        obs = [[str(d)[:10], float(v)] for d, v in (observed.get(name) or [])
               if v is not None and str(d)[:10] <= asof]
        landed = ((w, truth.get((fips[name], pd.Timestamp(w))))
                  for w in weeks)
        settled = [[w, float(v)] for w, v in landed
                   if v is not None and v == v]
        e = _fan_entry(obs, settled, pf.get(name), an.get(name), alone=True)
        if e:
            out[name] = e
    return out


# ------------------------------------------------------- harvest of the app

_PERF_ROW = re.compile(
    r"<tr[^>]*>\s*<td>(?P<season>\d{4}-\d{2})</td>.*?"
    r'<td class="num rel">(?P<rel>[\d.]+)</td>', re.S)

#: the optional standings columns, matched INSIDE one row only
_PERF_FIELD = re.compile(
    r'<td>(?P<field>[^<]*\bof\b[^<]*)</td>\s*'
    r'<td class="num">(?P<pct>[^<]*)</td>', re.S)

_FIELD = re.compile(r"(?P<rank>\d+)\s+of\s+(?P<size>\d+)")


def harvest_placement() -> dict:
    """{season: {rank, field, text, percentile, app_rel}} from the console's
    own performance table.

    `app_rel` (always present) is the table's first score column, the
    Oracle SIHRS; it feeds cross_check for trees that store the member
    (reference_for gives the filter's record otherwise). The standings columns are
    optional and absent since the 2026-08-24 withdrawal
    (docs/archive/RELEASE-1.0.md); site_page then prints "placement
    withdrawn". Restored columns would be picked up unchanged.
    """
    src = (TEMPLATES / "home.html").read_text(encoding="utf-8")
    block = src.split('<table class="perf">', 1)
    if len(block) < 2:
        return {}
    body = block[1].split("</table>", 1)[0]
    out = {}
    # row by row, so an optional column is never read from the next row
    for row in re.split(r"(?=<tr\b)", body):
        m = _PERF_ROW.match(row.strip())
        if not m:
            continue
        entry = {"app_rel": float(m.group("rel"))}
        g = _PERF_FIELD.search(row)
        if g:
            text = " ".join(g.group("field").split())
            pct = " ".join(g.group("pct").split())
            entry["text"] = text
            f = _FIELD.search(text)
            if f:
                entry["rank"] = int(f.group("rank"))
                entry["field"] = int(f.group("size"))
            if pct:
                entry["percentile_text"] = pct
                p = re.match(r"(\d+)", pct)
                if p:
                    entry["percentile"] = int(p.group(1))
        out[m.group("season")] = entry
    return out


#: the Measured-performance card duplicates the site's own scores: dropped
#: from the harvested Methods
_PERF_CARD = re.compile(
    r'<div class="card" id="performance"><h2>Measured performance</h2>.*?</div>\s*(?=<div class="card")',
    re.S)


#: the engine components the Provenance card names and --check requires
ENGINE_KEYS = ("pybnf", "bngsim", "bionetgen")


def engine_version(versions: dict, key: str) -> str | None:
    """A component's self-reported version, or None when it is absent or
    still resolving (neither belongs on a public page)."""
    v = str((versions or {}).get(key) or "").strip()
    if not v or v == "not installed" or "resolving" in v:
        return None
    return v


def public_pybnf_commit() -> str | None:
    """The public engine's build commit (8 characters) when the builder
    runs the public engine, the default, and its build is known; else
    None. Every public PyBNF build self-reports 1.8.1 (the August release,
    which has no lwf), so the commit names the build: lanl/PyBNF at the
    pin of engine-requirements.txt. The private engine, the fallback,
    reports its fork's own version."""
    try:
        from flubnf.settings import engine_public
        if not engine_public():
            return None
        from app.core import engine_build as _eb
        b = _eb.engine_build()
        if _eb.engine_of(b) == "public" and _eb.known(b):
            return str(b["commit"])[:8]
    except Exception:
        pass
    return None


def public_versions(versions: dict) -> dict:
    """The versions the payload publishes: reported version strings only,
    never an absent component, a pending probe, or a local path (perl
    reports where it lives, not a version). On the public engine, pybnf
    is its build commit (public_pybnf_commit), never the 1.8.1 every
    public build reports."""
    out = {}
    for k, v in sorted((versions or {}).items()):
        v = engine_version(versions, k)
        if v and "/" not in v and "\\" not in v:
            out[k] = v
    if "pybnf" in out:
        commit = public_pybnf_commit()
        if commit:
            out["pybnf"] = commit
    return out


def engines_missing(versions: dict) -> list:
    """The engine components the builder's install does not report."""
    return [k for k in ENGINE_KEYS if engine_version(versions, k) is None]


#: the Under-the-hood stack table: its Version column is the builder's own
#: install, which the public page has no business describing (the engine
#: fold's install lines are the console's alone: methods.html renders them
#: only with `active`)
_STACK_TABLE = re.compile(r'(<table class="mt-stack">)(.*?)(</table>)', re.S)
_STACK_CELL = re.compile(r"<t([dh])\b[^>]*>.*?</t\1>", re.S)
def _drop_version_column(html: str) -> str:
    """Drop the stack table's last (Version) column (the sealed record's
    bngsim pin is the engine fold's, not a Version cell's)."""
    def row(m):
        tr = m.group(0)
        cells = list(_STACK_CELL.finditer(tr))
        if len(cells) < 2:
            return tr
        last = cells[-1]
        return tr[:last.start()] + tr[last.end():]

    def table(m):
        body = re.sub(r"<tr\b.*?</tr>", row, m.group(2), flags=re.S)
        return m.group(1) + body + m.group(3)
    return _STACK_TABLE.sub(table, html)


def site_methods(html: str) -> str:
    """The rendered Methods made fit for a public page: no Version column
    (the builder's install: "(not installed)", local paths such as
    /usr/bin/perl). The location count is the page's own (53: the 52
    jurisdictions plus the national total)."""
    return _drop_version_column(html)


def harvest_methods(versions: dict) -> str:
    """The console's Methods page as standalone markup.

    Rendered through the console's own Jinja env (app.ui.server.templates),
    so the site's SVGs are the app's; only base.html's chrome is left behind,
    and site_methods drops what describes the builder's machine.
    """
    from app.ui.server import templates

    src = (TEMPLATES / "methods.html").read_text(encoding="utf-8")
    body = src.split("{% block content %}", 1)
    if len(body) < 2:
        raise BuildError("methods.html has no content block to harvest")
    body = body[1].rsplit("{% endblock %}", 1)[0]
    tpl = templates.env.from_string('{% import "diagrams.html" as dg %}'
                                    + body)
    html = tpl.render(versions=versions)
    html = _PERF_CARD.sub("", html, count=1)
    html = site_methods(html)
    # the console's in-app links have no meaning on a static site; only
    # same-page anchors survive
    html = re.sub(r'href="/(?!/)[^"#]*(#[^"]*)"', r'href="\1"', html)
    html = re.sub(r'href="/(?!/)[^"]*"', 'href="#methods"', html)
    return html.strip()


def harvest_bibliography() -> list:
    """The fixed parameters' sources, read from flubnf/sihrs_priors.py (the
    DOIs beside their derivations), so a re-sourced parameter updates the site."""
    from flubnf import sihrs_priors as P

    def doi(x):
        return f"https://doi.org/{x}"

    items = [
        {"what": "Generation time",
         "text": (f"Chan et al. 2024, mean intrinsic generation time "
                  f"{P.GENERATION_TIME_DAYS} days (95% CrI "
                  f"{P.GENERATION_TIME_CRI[0]}-{P.GENERATION_TIME_CRI[1]}), "
                  "US household transmission study. Sets the recovery rate."),
         "href": doi(P.GT_SOURCE), "label": f"doi:{P.GT_SOURCE}"},
        {"what": "Reproduction number context",
         "text": ("Boelle et al. 2011 reports community reproduction "
                  "numbers 1.2 to 2.3, median 1.5. Context, not a bound: "
                  "the fitted R_eff prior is uniform 0.6 to 2.5, and the "
                  f"recorded working range {P.R0_RANGE[0]} to "
                  f"{P.R0_RANGE[1]} widens Boelle's low end deliberately."),
         "href": doi(P.R0_SOURCE), "label": f"doi:{P.R0_SOURCE}"},
        {"what": "Attack rate",
         "text": (f"Vinh et al. 2021, age-seroprevalence decomposition; the "
                  f"cumulative infection fraction is carried as the range "
                  f"{P.ATTACK_RATE_RANGE[0]}-{P.ATTACK_RATE_RANGE[1]} and "
                  "used only as the denominator when pinning the "
                  "ascertainment product."),
         "href": doi(P.ATTACK_RATE_SOURCE),
         "label": f"doi:{P.ATTACK_RATE_SOURCE}"},
        {"what": "Under-detection",
         "text": ("Reed et al. 2015, influenza hospitalization "
                  "under-detection multipliers by age. Recorded as context "
                  "for ascertainment, never used to calibrate it against "
                  "the NHSN target."),
         "href": doi(P.UNDERDETECTION_SOURCE),
         "label": f"doi:{P.UNDERDETECTION_SOURCE}"},
    ]
    for key, who in (("estimator_titer_to_s0", "Xiong et al. 2025"),
                     ("cdc_us_longitudinal_panel", "Li et al. 2025")):
        src = P.S0_SOURCES.get(key)
        if src:
            items.append({
                "what": "Initial susceptibility",
                "text": (f"{who}, serological basis for the bounded s0 "
                         f"sensitivity axis "
                         f"({P.S0_RANGE[0]}-{P.S0_RANGE[1]}, default "
                         f"{P.S0_DEFAULT}); no published source gives a "
                         "per-state US value, so s0 is not fitted."),
                "href": doi(src), "label": f"doi:{src}"})
    items += [
        {"what": "Fitting framework",
         "text": ("Mitra et al. 2019, PyBioNetFit and the Biological "
                  "Property Specification Language, iScience 19:1012-1036; "
                  "the framework this lab co-developed and the particle "
                  "filter extends."),
         "href": "https://doi.org/10.1016/j.isci.2019.08.045",
         "label": "doi:10.1016/j.isci.2019.08.045"},
        {"what": "Model language",
         "text": ("BioNetGen: the rule-based modeling language and compiler "
                  "the SIHRS compartment model is written in."),
         "href": "https://bionetgen.org", "label": "bionetgen.org"},
        {"what": "Target data and comparators",
         "text": ("CDC FluSight forecast hub: NHSN target data, the "
                  "authoritative locations table, and the baseline and "
                  "ensemble comparators every score on this page is "
                  "measured against."),
         "href": "https://github.com/cdcepi/FluSight-forecast-hub",
         "label": "github.com/cdcepi/FluSight-forecast-hub"},
    ]
    return items


def harvest_bngl() -> dict:
    src = BNGL.read_text(encoding="utf-8")
    return {"path": str(BNGL.relative_to(REPO)),
            "lines": len(src.splitlines()), "source": src}


# -------------------------------------------------------------- consistency

#: |computed - published| allowed by cross_check: the table's rounding
#: (0.0005) plus the earlier cell rule's pooled difference (about 0.001)
CROSS_CHECK_TOLERANCE = 0.0016


def span(seasons: list) -> str:
    """Seasons in words: "2023-24 to 2025-26" when none between is left
    out, else each named."""
    s = sorted(seasons)
    if len(s) < 2:
        return "".join(s)
    first, last = int(s[0][:4]), int(s[-1][:4])
    if last - first == len(s) - 1:
        return f"{s[0]} to {s[-1]}" if len(s) > 2 else f"{s[0]} and {s[1]}"
    return ", ".join(s[:-1]) + f" and {s[-1]}"


def reference_for(placement: dict, label: str) -> dict:
    """What cross_check compares a build's pf scores to: the console's
    table (the Oracle SIHRS) when the trees store the member, otherwise
    the filter's own recorded replay (FILTER_RESEAL_REL), so trees that
    predate the step are never held to the Oracle's figures."""
    if label == PF_LABEL_ORACLE:
        return placement
    return {s: {"app_rel": v} for s, v in FILTER_RESEAL_REL.items()}


def _part(s: dict) -> bool:
    """Whether a scored season is only part of one."""
    return bool(s.get("short") or s.get("ends_early"))


def pool(scored: list) -> dict:
    """{model of ours: its score pooled over the seasons that scored it},
    with those seasons, the weeks and cells, and the ensemble's score on the
    same cells (`beside`). A season whose replay is short, or ends before
    the season does, is in no pooled figure."""
    out: dict = {}
    for m in MODEL_ORDER:
        had = [s for s in scored if _rel(s["_totals"].get(m)) is not None
               and not _part(s)]
        if not had:
            continue
        t: dict = {}
        for s in had:
            _accumulate(t, s["_totals"])
        out[m] = {"rel": round(_rel(t[m]), 4), "cells": t[m][2],
                  "seasons": [s["season"] for s in had],
                  "weeks": sum(s["_weeks"].get(m, 0) for s in had)}
        ens = t.get(_beside(OFFICIAL_ORDER[-1], m))
        if _rel(ens) is not None:
            out[m]["beside"] = {"rel": round(_rel(ens), 4), "cells": ens[2]}
    return out


def unchecked(scored: list, placement_of) -> list:
    """[{season, why}]: the mechanistic seasons cross_check compares with
    nothing. `placement_of(season)`: reference_for's figures for it."""
    out = []
    for s in scored:
        if "pf" not in s["models"]:
            continue
        if s.get("short"):
            why = (f"{s['weeks']} of {s['season_weeks']} weeks replayed"
                   if s["weeks"] < s["season_weeks"] else
                   "replay not finished")
        elif s.get("ends_early"):
            why = f"replayed to {s['last_week']} only"
        elif (placement_of(s).get(s["season"]) or {}).get("app_rel") is None:
            why = "no published figure"
        else:
            continue
        out.append({"season": s["season"], "why": why})
    return out


def cross_check(scored: list, placement: dict,
                label: str = PF_LABEL_ORACLE) -> list:
    """Compare every computed season score against the number the console
    publishes for the same season, and record the comparison.

    The drift alarm: a mismatch means the app's text or the data moved, and
    the build says so rather than publish a different figure silently.

    The console's table was measured under the earlier cell rule (truth
    above 0 and a positive median, scoring.py), which moves a pooled season
    figure by up to about 0.001 on the stored seasons; the tolerance is that
    plus the table's rounding (0.0005), so only a larger move alarms.
    """
    out = []
    for s in scored:
        # app_rel: reference_for's figure for what the trees store
        rel = (s["models"].get("pf") or {}).get("rel")
        app = (placement.get(s["season"]) or {}).get("app_rel")
        # part of a season is not the figure published for all of it
        if rel is None or app is None or _part(s):
            continue
        out.append({"what": f"{s['season']} {label} relWIS",
                    "computed": rel, "app": app,
                    "ok": abs(rel - app) <= CROSS_CHECK_TOLERANCE})
    return out


# ------------------------------------------------------------------ payload

def build_payload(seasons: dict | None = None,
                  pin: tuple | None = None, run: str | None = None) -> dict:
    """Everything the page renders as numbers, in one JSON-ready dict."""
    from app.core.scoring import load_truth
    from app.ui.server import RUNNING_SHA, VERSIONS

    t0 = time.time()
    seasons = discover_seasons() if seasons is None else seasons
    # one outlook computation: build() renders the map from the same _cards
    # the toggle's fills came from. First, so that a build that stops on its
    # run stops before the scoring
    outlook = build_outlook(seasons, pin, run)
    fans = outlook.pop("fans")

    truth, n2f = load_truth()
    bases_cache: dict = {}

    scored = [score_season(s, info, truth, n2f, bases_cache)
              for s, info in seasons.items()]
    pooled = pool(scored)
    for s in scored:
        s.pop("_totals")
        s.pop("_weeks")
        # what the season's tree stores as pf, where it scored one: a season
        # the Groundhog alone replayed names no filter
        if "pf" in s["models"]:
            s["pf_label"] = season_pf_label(seasons[s["season"]]["root"])
    with_pf = {s["season"]: seasons[s["season"]] for s in scored
               if "pf_label" in s}

    # each pooled figure under the name of the seasons in it
    for m, name in (("pf", pf_label), ("analogue", gh_label)):
        if m in pooled:
            pooled[m]["name"] = name(
                {s: seasons[s] for s in pooled[m]["seasons"]})

    placement = harvest_placement()

    def published(s):
        return reference_for(placement, s["pf_label"])

    for s in scored:
        stand = {k: v for k, v in placement.get(s["season"], {}).items()
                 if k != "app_rel"}
        # no standing -> no `placement` key: the page prints "placement
        # withdrawn" and draws no percentile bars
        if stand:
            s["placement"] = stand

    loc = _locations_frame()
    f2n = {f: n for n, f in zip(loc.location_name,
                                loc.location.str.zfill(2))
           if f in outlook["hover"] or n in fans}

    return {
        "payload_version": PAYLOAD_VERSION,
        "generated_utc": datetime.now(timezone.utc)
        .replace(microsecond=0).isoformat(),
        "build": {"sha": RUNNING_SHA,
                  "versions": public_versions(VERSIONS)},
        "outlook": outlook,
        "fans": fans,
        "fips_to_name": dict(sorted(f2n.items())),
        "seasons": scored,
        "pooled": pooled,
        "model_order": list(MODEL_ORDER),
        "official_order": list(OFFICIAL_ORDER),
        # each season against the published figure for what its tree stores
        "consistency": [
            c for s in scored if "pf_label" in s for c in cross_check(
                [s], published(s), s["pf_label"])],
        "unchecked": unchecked(scored, published),
        # the season tables' name for the mechanistic column (pf_label)
        "pf_label": pf_label(with_pf),
        # and for the Groundhog's, the form its trees replayed (gh_label)
        "gh_label": gh_label({s["season"]: seasons[s["season"]]
                              for s in scored if "analogue" in s["models"]}),
        "elapsed_s": round(time.time() - t0, 2),
    }


# ------------------------------------------------------------------- render

def _map_svg(cards: dict, fans: dict) -> str:
    """The home map: a state with a fan on the page opens it, and only
    such a state's card says so."""
    from app.core import usmap
    return usmap.svg_map(cards, dom_id="usmap", clickable={
        c.get("abbr") for c in cards.values() if c.get("name") in fans})


def build(out_dir: Path | None = None, seasons: dict | None = None,
          pin: tuple | None = None, run: str | None = None) -> dict:
    """Write the whole site. Returns a summary for the CLI to print."""
    from app.core.site_page import render_page
    from app.ui.server import VERSIONS

    out = Path(out_dir or OUT_DIR)
    t0 = time.time()
    payload = build_payload(seasons, pin, run)
    cards = payload["outlook"].pop("_cards")

    page = render_page(
        payload,
        map_svg=_map_svg(cards, payload["fans"]),
        methods_html=harvest_methods(VERSIONS),
        bibliography=harvest_bibliography(),
        bngl=harvest_bngl())

    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False)
    (out / PAYLOAD_NAME).write_text(text + "\n", encoding="utf-8", newline="\n")
    (out / PAGE_NAME).write_text(page, encoding="utf-8", newline="\n")
    # no Jekyll pass over generated output
    (out / ".nojekyll").write_text("", encoding="utf-8", newline="\n")

    plotly_src = STATIC / PLOTLY_NAME
    dst = out / PLOTLY_NAME
    if plotly_src.is_file():
        if not dst.is_file() or dst.stat().st_size != plotly_src.stat().st_size:
            shutil.copyfile(plotly_src, dst)
    else:                                  # fall back to the installed wheel
        from plotly.offline import get_plotlyjs
        dst.write_text(get_plotlyjs(), encoding="utf-8", newline="\n")

    bad = [c for c in payload["consistency"] if not c["ok"]]
    return {
        # engines the builder does not report: --check fails on these too
        "engines_missing": engines_missing(VERSIONS),
        "out": out,
        "page_bytes": (out / PAGE_NAME).stat().st_size,
        "payload_bytes": (out / PAYLOAD_NAME).stat().st_size,
        "plotly_bytes": dst.stat().st_size,
        "seasons": [s["season"] for s in payload["seasons"]],
        "locations": len(payload["fans"]),
        "outlook": payload["outlook"]["source"],
        # [(name, pooled score, its seasons)], a line each
        "pooled": [(p["name"], p["rel"], span(p["seasons"]))
                   for p in payload["pooled"].values()],
        "pf_label": payload["pf_label"],
        # the season scores compared with a published figure, and not
        "compared": len(payload["consistency"]),
        "unchecked": payload["unchecked"],
        "mismatches": bad,
        "elapsed_s": round(time.time() - t0, 2),
    }
