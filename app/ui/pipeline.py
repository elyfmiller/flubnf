"""The forecast run pipeline and the OS sleep guard.

_run_all is what POST /run and a re-run schedule as a background task: the
engines, the submissions, scoring, the weekly report and the forecast
archive, in one workroot with one ledger row. It calls its helpers
(_harvest_params, _sleep_guard, _pf_engine_state, _write_weekly_report,
_archive_run) bare, so a patch of pipeline.X reaches it. Other modules call
pipeline._run_all, pipeline._sleep_guard (the retro worker, the sandbox,
the dataset workers) and pipeline._pf_engine_state at call time.

Sections, in file order: the forecast pipeline (_harvest_params,
_WinSleepGuard / _sleep_guard, _write_weekly_report, _build_pairs,
_pf_engine_state, _optional_rows, _run_all) | the forecast archive
(_archive_run).
"""
from __future__ import annotations

import math as _math
import sys
from pathlib import Path

from app.core.runs import (HUB_MEMBER_NAMES, ORACLE_FAILED, Ledger,
                           RunSpec, is_modified, lease_workroot,
                           oracle_applied, pf_member_name,
                           report_settings, score_note, settings_html,
                           starting_settings, version_pairs)
from app.ui import run_marker, state, versions
from app.ui.forms import _knobs
from app.ui.shared import (_invalidate_scans, _name_workroot, _phase,
                           _phase_mark, _phase_seconds, _phase_start)
from app.ui.state import _status
from app.ui.versions import RUNNING_SHA, VERSIONS


# === Forecast pipeline: param harvest, sleep guard, weekly report, _run_all ===
def _harvest_params(workroot: Path) -> dict:
    """Per-location medians of the fitted PF parameters' forecasting
    sample, pooled across replicates (params_*.txt under each cell's
    out/Results/PF/Runs, or the public engine's
    Results/LWF/parameters.txt), stored as results.json 'params'.
    Unreadable cells are skipped."""
    import json as _json
    import numpy as _np
    from app.core.engines import lwf as _lwf
    try:
        cells = _json.loads((workroot / "cells.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    pooled: dict = {}
    for c in cells:
        try:
            loc = c["location"]
            table = _lwf.parameter_table(c)
            if table is not None:
                names, arr = table
                for j, name in enumerate(names):
                    col = arr[:, j]
                    col = col[_np.isfinite(col)]
                    if col.size:
                        pooled.setdefault(loc, {}).setdefault(
                            name.removesuffix("__FREE"), []).append(col)
                continue
            runs = Path(c["dir"]) / "out" / "Results" / "PF" / "Runs"
            for pfile in sorted(runs.glob("params_*.txt")):
                with open(pfile, encoding="utf-8") as fh:
                    names = fh.readline().replace("#", " ").split()
                arr = _np.atleast_2d(_np.loadtxt(str(pfile), skiprows=1))
                if arr.size == 0 or arr.shape[1] != len(names):
                    continue
                for j, name in enumerate(names):
                    col = arr[:, j]
                    col = col[_np.isfinite(col)]
                    if col.size:
                        pooled.setdefault(loc, {}).setdefault(
                            name.removesuffix("__FREE"), []).append(col)
        except Exception:
            continue
    return {loc: {name: float(_np.median(_np.concatenate(chunks)))
                  for name, chunks in by_name.items()}
            for loc, by_name in pooled.items()}


# SetThreadExecutionState flags: CONTINUOUS persists until cleared (clear =
# CONTINUOUS alone); SYSTEM_REQUIRED blocks idle sleep (caffeinate -i).
_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


class _WinSleepGuard:
    """Windows sleep inhibitor with Popen's .terminate(). The flag is
    thread-affine: create and terminate on the same worker thread."""

    def __init__(self, kernel32):
        self._kernel32 = kernel32

    def terminate(self):
        try:
            self._kernel32.SetThreadExecutionState(_ES_CONTINUOUS)
        except Exception:
            pass


def _windows_sleep_guard(kernel32=None):
    """SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED) on the
    calling (worker) thread; returns a guard with .terminate() or None on
    any failure. `kernel32` is injectable for tests on other platforms."""
    try:
        if kernel32 is None:
            import ctypes
            kernel32 = ctypes.windll.kernel32
        prev = kernel32.SetThreadExecutionState(
            _ES_CONTINUOUS | _ES_SYSTEM_REQUIRED)
        if not prev:                    # 0 means the call failed
            return None
        return _WinSleepGuard(kernel32)
    except Exception:
        return None


def _sleep_guard():
    """Keep the machine awake during a long run: macOS `caffeinate -i -w
    <pid>`, Windows _windows_sleep_guard. Returns an object with
    .terminate(), or None elsewhere or on failure (no run depends on it)."""
    import os
    import subprocess
    if sys.platform == "darwin":
        try:
            return subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())],
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        except Exception:
            return None
    if sys.platform == "win32":
        return _windows_sleep_guard()
    return None


def _write_weekly_report(spec, workroot: Path, pf_samples: dict, obs: dict,
                         df, locs, n2f: dict, elapsed_s: float,
                         outcome: dict, an_q: dict | None = None,
                         ens_q: dict | None = None,
                         scores: dict | None = None,
                         run_row: dict | None = None,
                         left_out: dict | None = None) -> None:
    """Step 5b of _run_all: build the report inputs bundle, save it as
    report_inputs.json, then render report.html FROM it (one render path,
    so _report_for_serving can rebuild after a design change).

    Map cards for every model (pf reduced to the 23-level grid; an_q =
    Groundhog quantiles, loc -> horizon -> {level: value}) come from the
    one quantile-CDF path; the map renders PF-first and cards_model records
    which. State drill-down fans are PF's, else the Groundhog's. `ens_q`
    (retired blend) is accepted and ignored. `scores`: model -> its scored frame (`df` is the
    PF's); the accuracy card covers each model that ran. `run_row`: the
    run's ledger row, whose recorded build and engine versions the settings
    block names (as the run page does); without one, this process's.
    `left_out`: {model: {location: [weeks]}} of `obs` each model left out
    of its fit (fitted.by_member); its categories are measured from the newest
    week it used. Mutates `outcome`; the caller contains failures."""
    from app.core import fitted as _fitted
    from app.core import written as _written
    import json as _json
    from datetime import date as _dd
    from datetime import timedelta as _tdd

    import numpy as _np
    import pandas as pd

    from app.core import ensemble as _ens
    from app.core import report_v2
    from app.core import run_label as _run_label_mod
    from app.core.report import (categorical_probs,
                                 categorical_probs_from_quantiles)
    from app.core.scoring import summary_table_html
    from app.core.submit import hub_reference_date
    n2a = dict(zip(locs.location_name, locs.abbreviation))
    n2p = dict(zip(locs.location_name, locs.population.astype(float)))
    # the national population from the same table (the hub's "US" row)
    _us_row = locs[locs.location.astype(str) == "US"]
    us_pop = (int(float(_us_row.population.iloc[0])) if len(_us_row)
              else 340_000_000)
    # cells.json is read only when there are fitted samples
    cells = (_json.loads((workroot / "cells.json").read_text(encoding="utf-8"))
             if pf_samples else [])
    ens_q = ens_q or {}
    an_q = an_q or {}
    # PF on the members' 23-level grid, so its cards use the same CDF path
    pf_q = {loc: _ens.member_quantiles_from_samples(s)
            for loc, s in pf_samples.items()}

    def _last_obs(loc, model=None):
        """The count a change is measured from (fitted.Basis): the newest
        reported or, with `model`, the newest it used."""
        b = _fitted.basis(obs.get(loc),
                          ((left_out or {}).get(model) or {}).get(loc),
                          spec.forecast_date)
        if b.value is None:
            for c in cells:               # degraded runs: cells.json still
                if c.get("location") == loc:  # knows the anchor value
                    return _fitted.Basis(float(c.get("last_observed", 0.0)))
        return b

    # the week the maps are about: one after the as-of (hub horizon 0)
    _week1 = (_dd.fromisoformat(spec.forecast_date)
              + _tdd(days=7)).isoformat()

    def _q1_of(qd):
        q1 = (qd or {}).get("0", (qd or {}).get(0))   # one week ahead
        return q1 if isinstance(q1, dict) and q1 else None

    def _q_cards(q_by_loc, model):
        """abbr -> hover card from ONE model's quantiles."""
        out = {}
        for loc, qd in (q_by_loc or {}).items():
            q1 = _q1_of(qd)
            lo = _last_obs(loc, model)
            if q1 is None or lo.value is None or loc not in n2a:
                continue
            probs = categorical_probs_from_quantiles(
                q1, lo.value, int(n2p.get(loc, 0)), lo.horizon)
            if not probs:
                continue
            med1 = float(min(q1.items(),
                             key=lambda kv: abs(float(kv[0]) - 0.5))[1])
            hover = _written.hover(loc, lo, med1, _week1, probs)
            out[n2a[loc]] = {"probs": probs, "name": loc,
                             "abbr": n2a[loc], "fips": n2f.get(loc, ""),
                             "hover_html": hover, **lo.span}
        return out

    def _q_nat_card(q_by_loc, model):
        """The national card from the SAME model's quantiles (never
        cross-filled from another member)."""
        us_names = [n for n in (q_by_loc or {}) if n2f.get(n) == "US"] or \
                   [n for n in (q_by_loc or {})
                    if "US" in n or "national" in n.lower()]
        un = us_names[0] if us_names else None
        q1 = _q1_of((q_by_loc or {}).get(un)) if un else None
        lo_us = _last_obs(un, model) if un else _fitted.Basis(None)
        if q1 is None or lo_us.value is None:
            return None
        probs_us = categorical_probs_from_quantiles(
            q1, lo_us.value, us_pop, lo_us.horizon)
        if not probs_us:
            return None
        med_us = float(min(q1.items(),
                           key=lambda kv: abs(float(kv[0]) - 0.5))[1])
        hover_us = _written.hover("United States", lo_us, med_us, _week1)
        return {"probs": probs_us, "name": "United States",
                "abbr": "US", "fips": "US", "hover_html": hover_us,
                **lo_us.span}

    cards_by_model = {}
    nat_cards = {}
    for model, q_by_loc in (("pf", pf_q), ("analogue", an_q)):
        c = _q_cards(q_by_loc, model)
        if c:
            cards_by_model[model] = c
            nc = _q_nat_card(q_by_loc, model)
            if nc:
                nat_cards[model] = nc
    # PF colors the rendered map; the toggle offers the Groundhog
    cards_model = next((m for m in ("pf", "analogue")
                        if m in cards_by_model), "pf")
    cards = dict(cards_by_model.get(cards_model, {}))
    for name, abbr in n2a.items():
        cards.setdefault(abbr, {"name": name, "abbr": abbr,
                                "fips": n2f.get(name, "")})
    # in-scope states without a card: a reporting gap only when the state
    # has no reported data; otherwise the model made no forecast, and the
    # run's own record says why (the Output page's words)
    from app.core.coverage import missing_reason
    _in_scope = [l for l in spec.locations
                 if n2f.get(l) and n2f.get(l) != "US"]
    gap_fips = sorted({n2f[l] for l in _in_scope if _last_obs(l).value is None})
    no_forecast = {}
    for model in ("pf", "analogue"):
        if model != cards_model and model not in cards_by_model:
            continue
        have = cards_by_model.get(model, {})
        why = {n2f[l]: missing_reason(outcome, model, "", l)
               for l in _in_scope
               if n2f[l] not in gap_fips and n2a.get(l) not in have}
        if why:
            no_forecast[model] = why
    # the accuracy card scores the model(s) that ran, each named: a
    # Groundhog-only run is never shown the (empty) PF frame's placeholder
    frames = {"pf": df, **(scores or {})}
    ran = [m for m, q in (("pf", pf_samples), ("analogue", an_q)) if q]
    # the run's own oracle.json says what its US pf is (addendum A3)
    from app.core.us_national import us_step_week
    us_step = us_step_week(workroot)
    # the filter's member as this run ran it (the run page's name for it)
    names = dict(report_v2.MODEL_SHORT, pf=pf_member_name(
        outcome, Path(workroot).name))
    if ran:
        # a member whose scoring failed says why (the step's own error)
        wis_body = "".join(summary_table_html(
            frames.get(m, pd.DataFrame()), model=m, us_step=us_step,
            error=str(outcome.get(f"{m}_score_error")
                      or outcome.get("score_error")
                      or outcome.get("scores_none") or ""),
            note=score_note(outcome, m), name=names.get(m, ""))
            for m in ran)
    else:
        wis_body = summary_table_html(df, us_step=us_step)
    wis_html = ("<div class='card' id='accuracy'><h2>Forecast accuracy, "
                "past weeks</h2>" + wis_body + "</div>")
    # settled outcomes for backdated runs: the LATEST vintage's values
    # past the forecast origin, framed to the 4-week horizon
    settled_by_loc = {}
    try:
        _vs_all = state.data_mod.vintages()
        if _vs_all and _vs_all[-1] > spec.forecast_date:
            _lim = (_dd.fromisoformat(spec.forecast_date)
                    + _tdd(days=28)).isoformat()
            ldf = pd.read_csv(state.data_mod.vintage_path(_vs_all[-1]),
                              dtype={"location": str})
            ldf["location"] = ldf["location"].str.zfill(2)
            for loc in spec.locations:
                g = ldf[(ldf.location == n2f.get(loc, "")) &
                        (ldf.date > spec.forecast_date) &
                        (ldf.date <= _lim)].sort_values("date")
                pts = [(str(r.date)[:10], float(r.value))
                       for r in g.itertuples()
                       if pd.notna(r.value)]
                if pts:
                    settled_by_loc[loc] = pts
    except Exception:
        settled_by_loc = {}
    # state pages as DATA; render_bundle draws the figures. The fan is the
    # PF's where it has samples, else the Groundhog's quantiles (a
    # Groundhog-only run, or a state the PF left out), labelled as such
    details = {}
    # canonical horizons are AS-OF relative: hub label h is h+1 weeks past
    # the as-of week (the files' target_end_date), whatever the newest
    # observed week (an unreported or trimmed week moves it back)
    _base = _dd.fromisoformat(spec.forecast_date)
    f_t = [(_base + _tdd(days=7 * (h + 1))).isoformat()
           for h in (0, 1, 2, 3)]
    fan_src = [(loc, "pf", s) for loc, s in pf_samples.items()]
    fan_src += [(loc, "analogue", q) for loc, q in an_q.items()
                if loc not in pf_samples]
    for loc, model, src in fan_src:
        fips_l = n2f.get(loc, "")
        obs_pairs = (obs.get(loc) or [])[-12:]
        o_t = [d for d, _ in obs_pairs]
        o_v = [v for _, v in obs_pairs]
        try:
            b_l = _last_obs(loc, model)
            lo_l = b_l.value or 0.0
            pop_l = us_pop if fips_l == "US" else int(n2p.get(loc, 1e6))
            if model == "pf":
                q_by_t = report_v2.fan_quantiles(
                    f_t, {f_t[h]: src[str(h)] for h in (0, 1, 2, 3)})
                # one week ahead = canonical "0", matching the fan above
                probs_l = categorical_probs(
                    _np.asarray(src["0"], float), lo_l, pop_l, b_l.horizon)
            else:
                grid = {h: (src.get(str(h)) or src.get(h))
                        for h in (0, 1, 2, 3)}
                q_by_t = report_v2.fan_quantiles_from_grid(
                    f_t, {f_t[h]: grid[h] for h in (0, 1, 2, 3)})
                probs_l = categorical_probs_from_quantiles(
                    grid[0], lo_l, pop_l, b_l.horizon)
            key = "US" if fips_l == "US" else n2a.get(loc, loc)
            meds = [q_by_t[t]["0.5"] for t in f_t]
            # the off-season reading is the mechanistic model's
            note = ("Off-season: the model finds no sustained "
                    "transmission. This forecast reflects the recent "
                    "reporting background, not epidemic growth."
                    if model == "pf" and max(meds) <= 2 else "")
            title = f"{loc}: weekly admissions"
            if model != "pf":
                title += f" ({report_v2.MODEL_SHORT.get(model, model)})"
            details[key] = {
                "name": "United States" if fips_l == "US" else loc,
                "note": note,
                # v6: whose fan this is (absent: the PF's)
                "model": model,
                "fan": {"observed_times": o_t, "observed": o_v,
                        "forecast_times": f_t, "quantiles": q_by_t,
                        "title": title,
                        "settled": settled_by_loc.get(loc)},
                "cat_probs": probs_l or {}, **b_l.span,
                "table_rows": [(d, v) for d, v in obs_pairs[-6:]]}
        except Exception:
            continue
    # national card from the same model as the rendered state cards
    nat_card = nat_cards.get(cards_model)
    # v8: every location at a glance (report_grid), with last season's
    # counts from the newest vintage (settled for a year ago)
    grid = None
    try:
        from app.core import report_grid
        history = {}
        try:
            _vs = state.data_mod.vintages()
            if _vs:
                hdf = pd.read_csv(state.data_mod.vintage_path(_vs[-1]),
                                  dtype={"location": str})
                hdf["location"] = hdf["location"].str.zfill(2)
                _f2n = {f: n for n, f in n2f.items() if f}
                hdf = hdf[hdf.location.isin(_f2n)].dropna(subset=["value"])
                for f, g in hdf.groupby("location"):
                    history[_f2n[f]] = [(str(d)[:10], float(v))
                                        for d, v in zip(g.date, g.value)]
        except Exception:
            history = {}
        g_keys = {l: ("US" if n2f.get(l) == "US" else n2a.get(l, l))
                  for l in spec.locations}
        g_names = {l: ("United States" if n2f.get(l) == "US" else l)
                   for l in spec.locations}
        grid = report_grid.grid_data(
            spec.forecast_date, list(spec.locations), g_keys, g_names, obs,
            {"pf": pf_q, "analogue": an_q}, history, left_out)
        # what this run's Oracle SIHRS US row is (its own oracle.json)
        grid["us_step"] = us_step
    except Exception as e:     # the report never waits on its grid
        outcome["report_grid_error"] = str(e)[:200]
    bundle = {"version": report_v2.BUNDLE_VERSION,
              # v7: the as-of, and the hub reference date under its own
              # name (older bundles held the as-of in reference_date)
              "asof": spec.forecast_date,
              # the run, by which the submitted record names it
              "run_id": Path(workroot).name,
              # what the run did about the Oracle step, by which the report
              # names its filter (report_v2.run_names; absent: read from
              # the run's results.json)
              "oracle": outcome.get("oracle"),
              "reference_date": str(
                  hub_reference_date(spec.forecast_date).date()),
              # the newest week the run read (outcome data_source), which
              # names the run in the header (app/core/run_label)
              "data_through": _run_label_mod.recorded_through(outcome),
              # the newest week its forecasts use (absent: not recorded)
              "fitted_through": _run_label_mod.fitted_through(outcome),
              # v2: which model computed the map cards
              "cards_model": cards_model,
              "cards": cards, "details": details,
              # v4: states this run covered (reporting gap vs never fitted)
              "fitted_fips": sorted({n2f.get(l) for l in spec.locations
                                     if n2f.get(l) and n2f.get(l) != "US"}),
              # v5: whether US was among the run's locations
              "national_in_run": any(n2f.get(l) == "US"
                                     for l in spec.locations),
              # v6: the only reporting gaps (in scope, no reported data),
              # and each model's reason for an in-scope state it left blank
              "gap_fips": gap_fips, "no_forecast": no_forecast,
              # v3: every model's cards (the outlook toggle's data)
              "cards_by_model": cards_by_model,
              "national_map_cards": nat_cards,
              "national": {"summary_html": wis_html},
              "national_map_card": nat_card,
              # v8: the "All locations" pages (report_grid)
              "grid": grid,
              # the upper-tail cap the run applied (n, level, mode; null
              # for none), so the report's red line stays the run's own,
              # and what it did to each location (tailcap.cap_record)
              "tail_cap": ({**{k: outcome["tail_cap"].get(k)
                               for k in ("n", "level", "mode")},
                            **{k: outcome["tail_cap"][k]
                               for k in ("floor", "by_location", "unapplied")
                               if outcome["tail_cap"].get(k)}}
                           if outcome.get("tail_cap") else None),
              # the historical ceiling, the files withheld and the
              # locations a file dropped, as the run recorded them (absent:
              # none)
              **{k: outcome[k] for k in
                 ("tail_hist", "submission_withheld", "submission_dropped",
                  "rescale")
                 if outcome.get(k)},
              "elapsed_s": elapsed_s,
              # run settings, app build and engine versions: the run's
              # recorded ones (the run page's, and an override's reason),
              # never a later server's
              "settings_html": settings_html(
                  report_settings(spec, outcome) + _build_pairs(run_row))}
    try:
        bp = report_v2.save_bundle(bundle, workroot)
        outcome["report_inputs_bytes"] = bp.stat().st_size
    except Exception as e:    # the report is never hostage to its bundle
        outcome["report_inputs_error"] = str(e)[:200]
    report_v2.render_bundle(bundle, workroot / "report.html")
    outcome["report"] = str(workroot / "report.html")


def _build_pairs(run_row: dict | None) -> list:
    """The app build and engine versions a run recorded in its ledger row,
    as the run page shows them (version_pairs); this process's when there
    is no row. After an update without a restart the running server's
    RUNNING_SHA is not the code the run recorded."""
    if not run_row:
        return version_pairs(RUNNING_SHA, VERSIONS)
    import json
    try:
        ev = json.loads(run_row.get("engine_versions") or "{}")
    except (TypeError, ValueError):
        ev = {}
    return version_pairs(run_row.get("flubnf_sha") or "",
                         ev if isinstance(ev, dict) else {})


def _pf_engine_state() -> str:
    """The particle-filter engine this copy runs, in one word:

      absent   not installed: analogue-only Tier A, the run proceeds
      broken   the private engine only: venv + fork path but no
               pybnf/pf.py, so every fit would fail
      ready    it can fit: the public engine's venv (lanl/PyBNF's
               job_type = lwf), the default, or with FLUBNF_ENGINE=private
               the fork that provides fit_type = pf, the fallback

    Installed-ness is defined once, in app.core.engines.pf.engine_available.
    """
    from flubnf.settings import PY_ENGINE, PYBNF, engine_public
    from app.core.engines import pf as pf_engine
    if engine_public():
        # the public engine, the default: its venv alone (a run's preflight
        # checks it against the lock); the private venv and fork are not
        # needed
        return "ready" if pf_engine.engine_available() else "absent"
    if not (PY_ENGINE.exists() and PYBNF.exists()):
        return "absent"
    return "ready" if pf_engine.engine_available() else "broken"


def _pf_engine_missing(pf_state: str) -> str:
    """How the pages finish "... needs the particle-filter engine, ...":
    '' when it is ready. On the public engine, the default, an absent
    engine names its install step, and the switch to the private engine
    when that one is installed here."""
    if pf_state == "ready":
        return ""
    if pf_state != "absent":
        return "whose install is incomplete"
    from flubnf import settings
    if not settings.engine_public():
        return "which is not installed on this machine"
    from app.core.engine_build import switch_step
    from app.core.engines import lwf
    if settings.private_engine_installed():
        return ("which is not installed yet on this machine (the public "
                "engine, the default since this update: to install it, "
                f"{lwf._setup_step()}; the private engine installed here "
                f"runs instead after {switch_step('private')})")
    return ("which is not installed on this machine (to install it, "
            f"{lwf._setup_step()})")


def _optional_rows(spec, workroot: Path, pf_samples: dict, an_q: dict,
                   locs, n2f: dict, minus1: bool, pmf: bool,
                   floor_kw: dict, vintage=None) -> tuple:
    """(pf rows, Groundhog rows, {model: counts}) for a run with an
    optional-output knob on: each location's quantile rows (horizon -1
    included when `minus1`), then its rate-change pmf rows when `pmf`.
    The rules per model are app/core/optional_outputs.py's. `vintage` is
    the observed file the run read (the live target file on submission
    day, before the dated archive copy exists); None = the dated one."""
    from app.core import optional_outputs as OPT
    from app.core.data import vintage_path
    from app.core.engines import analogue as an_engine
    from app.core.floor import floor_quantiles
    from app.core.horizons import ORIGIN
    from app.core.submit import (HORIZONS, HORIZONS_WITH_MINUS1,
                                 quantile_rows, rate_change_rows,
                                 rows_from_quantiles)
    asof = spec.forecast_date
    hzs = HORIZONS_WITH_MINUS1 if minus1 else HORIZONS
    pops = dict(zip(locs.location_name, locs.population.astype(float)))
    reported = OPT.reported_counts(
        vintage if vintage is not None else vintage_path(asof), asof)
    pf_k = OPT.pf_weeks_dropped(workroot, spec, reported,
                                {l: n2f[l] for l in pf_samples})
    counts = {"pf": {"m1": 0, "pmf": 0},
              "analogue": {"m1": 0, "pmf": 0, "groundhog": True}}
    pf_rows = []
    for loc, s in pf_samples.items():
        fips = n2f[loc]
        rows = quantile_rows(s, fips, asof, horizons=hzs)
        counts["pf"]["m1"] += any(r["horizon"] == -1 for r in rows)
        if pmf:
            probs = OPT.pf_rate_change(s, reported.get(fips),
                                       pops.get(loc, 0.0), pf_k.get(loc, 0))
            rows += rate_change_rows(probs, fips, asof)
            counts["pf"]["pmf"] += bool(probs)
        pf_rows += rows
    now = an_engine.nowcast(spec) if an_q else {}
    an_rows = []
    for loc, q in an_q.items():
        fips = n2f[loc]
        info = now.get(loc)
        qs = dict(q)
        if minus1 and info and info.get("q"):
            # the as-of week under the anchor key, floored like the rest
            qs[ORIGIN] = floor_quantiles({ORIGIN: info["q"]},
                                         **floor_kw)[ORIGIN]
        rows = rows_from_quantiles(qs, fips, asof, horizons=hzs)
        counts["analogue"]["m1"] += any(r["horizon"] == -1 for r in rows)
        if pmf:
            probs = OPT.groundhog_rate_change(q, info, reported.get(fips),
                                              asof, pops.get(loc, 0.0))
            rows += rate_change_rows(probs, fips, asof)
            counts["analogue"]["pmf"] += bool(probs)
        an_rows += rows
    return pf_rows, an_rows, counts


#: the console run's steps and the seconds each took, beside results.json
#: and never inside it (results.json keeps its bytes); the fits' own
#: seconds are in pf_timing.json (app/core/engines/pf.py execute)
RUN_TIMING_NAME = "run_timing.json"


def _write_run_timing(workroot: Path, run_id, ended) -> None:
    """Write RUN_TIMING_NAME from shared._phase's marks: each step in
    order with its seconds, their total, and how the run ended ("ok",
    "partial", "stopped" or "error"; None when it ended before its ledger
    row closed). Never fatal: a run never fails here."""
    import json as _json
    import os as _os
    try:
        phases = _phase_seconds()
        out = Path(workroot) / RUN_TIMING_NAME
        tmp = out.parent / (out.name + ".tmp")
        tmp.write_text(_json.dumps({
            "run_id": run_id, "ended": ended,
            "seconds": round(sum(p["seconds"] for p in phases), 3),
            "phases": phases}), encoding="utf-8")
        _os.replace(tmp, out)
    except Exception:
        pass


def _unapplied(record: dict, forecast: dict, has) -> None:
    """Names in a cap's or a ceiling's `record`, per member, the locations
    of `forecast` ({member: locations}) that `has(member, location)` says
    it could not act on: record["unapplied"] = {member: [locations]}, only
    when there are any. A run with one is not complete
    (archive_record.run_complete): its files lack a step its settings
    ask for."""
    out = {m: sorted(loc for loc in locs if not has(m, loc))
           for m, locs in forecast.items()}
    out = {m: locs for m, locs in out.items() if locs}
    if out:
        record["unapplied"] = out


def _run_table(copy):
    """The locations table a run reads: its own copy of the hub's, else
    the hub's or the packaged one."""
    from flubnf.settings import load_locations
    return load_locations() if copy is None else load_locations(copy)


@run_marker.marks("forecast", label=lambda spec: spec.forecast_date)
def _run_all(spec: RunSpec) -> None:
    """The competition path: engines in ascending cost, then the two
    standalone submissions (no blend; each under its own hub identity,
    submit.MODEL_ABBR), scoring and the weekly report. One workroot, one
    ledger row."""
    from app.core import fitted as _fitted
    import pandas as pd
    from app.core import rescale as _rescale
    from app.core import run_label as _run_label_mod
    from app.core import scoring
    from app.core.engines import analogue as an_engine
    from app.core.engines import pf as pf_engine
    from app.core.custom_run import EXPORT_DIR
    from app.core.submit import (exported, file_id, file_member,
                                 quantile_rows,
                                 rows_from_quantiles, write_submission)

    import time as _time
    # every name the handlers and the finally read is bound before the try,
    # and all setup is inside it: a raise anywhere in setup releases the
    # route's "starting" claim (the finally) instead of leaving it held
    ledger = None
    run_id = None
    workroot = None
    ended = None                    # how the run ended, for run_timing.json
    outcome = {}
    guard = None
    try:
        _phase_start("setting up the run")
        ledger = Ledger()
        guard = _sleep_guard()          # macOS: no idle sleep mid-run
        # the route starts the clock on click; direct calls (scripts, tests) here
        if not _status.get("started_utc"):
            _status["started_utc"] = _time.time()
        t_start = float(_status["started_utc"])
        # the same scope wording as the route's queued label
        from app.ui.routes.forecast import _scope_label
        _status["run_label"] = (
            f"{spec.forecast_date} · {_scope_label(spec.locations)}")
        # here so direct calls are described too. With no engine on this
        # machine both models run as the Groundhog alone: the card says
        # so, as the record will (spec_settings reads it)
        _status["settings"] = starting_settings(
            spec, {"pf_skipped": "engine venv not installed (Tier A)"}
            if spec.engine in ("all", "pf") and _pf_engine_state() == "absent"
            else None)
        # the row's engine_versions (not this process's) is "Produced by"
        run_id = ledger.open_run(
            spec, Path("pending"),
            versions._engine_versions_for_ledger("pf,analogue"))
        workroot = lease_workroot(run_id)
        ledger.set_workroot(run_id, workroot)   # the row must name the real one
        if _name_workroot(workroot, f"all:{run_id}"):
            # Stop pressed while starting: end as stopped, nothing fitted
            raise pf_engine.RunStopped("stopped before fitting")
        # a run with modified model settings records them beside its files
        # (knobs.json; none for a shipped run, whose files are unchanged)
        _knobs_mod = _knobs.modified(spec)
        if _knobs_mod:
            _knobs.write_record(workroot / "knobs.json", spec)
            outcome["knobs"] = _knobs.summary(
                _knobs.record_of(spec), _knobs.override_reason(spec), spec)
        # the output-floor knob: passed only when set (shipped calls unchanged)
        _lam = _knobs.value_of(spec.extra, "output.floor_lam")
        _fkw = {} if _lam is None else {"lam": float(_lam)}
        # 1. PF (primary); absent on Tier-A machines, where the run proceeds
        # with the analogue (see _pf_engine_state)
        fails = {}
        # the observed file every step reads, resolved ONCE (the dated
        # vintage, or the live target file for a real-time run) and recorded
        # with its sha256 and newest week; `run_locs` is the run's copy of
        # the hub's locations table (None without one)
        # (a missing file is recorded here; each engine then refuses it
        # loudly in its own words, as before)
        from app.core import data as _data
        run_locs = None
        try:
            src_path, src_kind = _data.spec_source(spec)
            # a copy in the workroot, pinned for the run: Update data may
            # rewrite the hub while the filter runs, and every later step
            # (Groundhog, Oracle step, optional rows) must read what the
            # record names. The record is taken from the copy
            _snap = _data.copy_whole(src_path, workroot / "observed")
            outcome["data_source"] = _data.source_record(src_path, src_kind,
                                                         _snap)
            # the copy's git blob, and whether it is the hub's HEAD file
            # (additive keys; data.blob_record never raises)
            outcome["data_source"].update(_data.blob_record(_snap, src_path))
            try:
                run_locs = _data.copy_whole(_data.locations_file(),
                                            _snap.parent)
                outcome["data_source"]["locations_sha256"] = \
                    _data.file_sha256(run_locs)
            except FileNotFoundError:
                pass         # no table in the hub: each reader says so
            # the copy is whole (app/core/target_file.py), or the run stops
            # here; a check that itself fails is recorded and stops nothing
            from app.core import target_file as _tf
            sure = _tf.confirmed(spec.extra)
            if sure:
                outcome["data_source"]["confirmed"] = str(
                    sure.get("words") or "")[:300]
            try:
                bad = _tf.refusal(_snap)
            except Exception as e:
                bad = ""
                outcome["data_source"]["unchecked"] = _step_reason(e)[:300]
            if bad:
                raise RuntimeError(f"The hub's target file cannot be used: "
                                   f"{bad}. {_tf.ADVICE}")
            # the live file was chosen for ending at the as-of
            ends = outcome["data_source"]["newest_week"]
            if src_kind == "live" and ends != str(spec.forecast_date):
                raise RuntimeError(
                    f"The hub's data changed as the run started: it now ends "
                    f"at {ends or 'no week'}, not {spec.forecast_date}. "
                    "Start the run again.")
            # and what was confirmed was this file's
            if sure and sure.get("source_sha256") != \
                    outcome["data_source"]["sha256"]:
                raise RuntimeError(
                    "The hub's data changed as the run started, after Run "
                    "anyway was ticked for the earlier file. Start the run "
                    "again.")
            # so were the Data issues choices (a run on an archived week
            # carries an earlier run's: the engines hold those to the data)
            _chose = (spec.extra or {}).get("data_choices") or {}
            if src_kind == "live" and _chose.get("source_sha256") and \
                    _chose["source_sha256"] != \
                    outcome["data_source"]["sha256"]:
                raise RuntimeError(
                    "The hub's data changed as the run started, after its "
                    "Data issues choices were made. Start the run again.")
            src_path = _snap
            _data.pin_source(spec, src_path, src_kind, run_locs)
        except FileNotFoundError as e:
            src_path, src_kind = None, None
            outcome["data_source_error"] = str(e)[:300]
        # observed admissions per location (vintage-true): floor, report, run
        # page, and the upper-tail cap's level. The names come from the hub's
        # list or, without it, the packaged one (load_locations), as the
        # files' codes do. A failure is recorded (obs_error): the run goes on,
        # and what read these weeks says so (tail_cap["unapplied"])
        obs = {}
        hist_series: dict = {}
        try:
            _lo = _run_table(run_locs)
            _n2fo = dict(zip(_lo.location_name, _lo.location.str.zfill(2)))
            tdf = pd.read_csv(src_path if src_path is not None
                              else _data.vintage_path(spec.forecast_date),
                              dtype={"location": str})
            tdf = tdf[tdf["date"].astype(str).str[:10]
                      <= str(spec.forecast_date)].copy()
            tdf["location"] = tdf["location"].str.zfill(2)
            # nowcast rule: the engines treat the same-day row as unreported,
            # so obs must not see it (else cards announce a spurious surge)
            if getattr(spec, "drop_same_day", False):
                tdf = tdf[tdf["date"].astype(str).str[:10]
                          != str(spec.forecast_date)]
            import numpy as _npo
            for loc in spec.locations:
                g = tdf[tdf.location == _n2fo.get(loc, "")].sort_values("date").tail(15)
                obs[loc] = [[str(r.date)[:10], float(r.value)]
                            for r in g.itertuples()
                            if _npo.isfinite(r.value)]
            # every jurisdiction's whole history at this vintage (states
            # only), for the historical ceiling (knob output.tail_hist)
            hist_series = {f: [(str(r.date)[:10], float(r.value))
                               for r in g.sort_values("date").itertuples()
                               if _npo.isfinite(r.value)]
                           for f, g in tdf.groupby("location") if f != "US"}
        except Exception as e:
            outcome["obs_error"] = _step_reason(e)[:300]
        pf_samples = {}
        params: dict = {}     # fitted-parameter medians per member/location
        pf_wanted = spec.engine in ("all", "pf")
        pf_state = _pf_engine_state()
        # A broken install is refused, not skipped: an analogue-only ship
        # would hide the fault. The reason is recorded so the run page names
        # the path and the fix.
        if pf_wanted and pf_state == "broken":
            msg = pf_engine.engine_missing_message()
            outcome["pf_engine_broken"] = msg
            raise RuntimeError(msg)
        # a raise in one member's step costs that member's file, never the
        # other's: when the other member writes a file, the raise is
        # recorded and the run goes on (pf_error, oracle_error,
        # analogue_error; the run ends "partial"). A run in which no other
        # member writes a file (a run of one model, the bare analogue, the
        # plain filter) still ends in an error. Stop always passes.
        _both = spec.engine == "all"
        # the analogue member writes a file in a run of both models that
        # carries its donors (the write loop below withholds the bare
        # analogue)
        _gh_ships = _both and bool((spec.extra or {}).get("aux_pools"))
        _pf_failed = False
        if pf_wanted and pf_state == "ready":
            from app.core import oracle as oracle_mod
            _stage = "prepare"
            try:
                _phase("materializing models (BNG network generation)")
                pf_engine.prepare(spec, workroot)
                _phase(f"filtering {len(spec.locations)} location(s) × "
                       f"{spec.replicates} replicate(s)")
                # what the run asks of the Oracle step, recorded before the
                # fits: a run that ends between them and the step (an error)
                # is still named for the member it was running
                # (runs.pf_member_name), never taken for one from before
                # the step
                outcome["oracle_wanted"] = oracle_mod.wanted(spec.extra)
                _stage = "execute"
                status = pf_engine.execute(workroot)
                fails = {k: v for k, v in status.items() if v != "ok"}
                outcome["pf_cells"] = len(status)
                outcome["pf_failures"] = fails
                # fit origins moved back by an unreported newest week, or
                # abstentions (prepare's notes; absent on a shipped run)
                _pf_notes = pf_engine.read_anchor_notes(workroot)
                if _pf_notes:
                    outcome["pf_anchor_notes"] = _pf_notes
                _phase_mark("reading the fits")
                _stage = "collect"
                pf_samples = pf_engine.collect(workroot)
                # how far each location's draws were moved to the newest
                # report, for the pages and the report to flag
                _rescale.keep(outcome, _knobs.MEMBERS[0], pf_samples)
                # collect() records a cell it could not read in
                # pf_status.json after execute's status was read: carry it
                # into the run record, so a location missing from the file
                # is named with its reason
                try:
                    import json as _jcf
                    _st = _jcf.loads((workroot / "pf_status.json")
                                     .read_text(encoding="utf-8"))
                    fails.update({k: str(v) for k, v in _st.items()
                                  if v != "ok" and k not in fails})
                    outcome["pf_failures"] = fails
                except Exception:
                    pass
            except pf_engine.RunStopped:
                raise
            except Exception as e:
                if not _gh_ships:
                    raise
                # the filter's samples are lost for every cell: each cell
                # (or location) not already recorded as failed gets the
                # step's reason in pf_status.json, which keeps the fit
                # trees as evidence, and the run goes on
                _pf_failed = True
                pf_samples = {}
                outcome["pf_error"] = f"{_stage}: {_step_reason(e)}"[:300]
                outcome.setdefault("oracle_wanted",
                                   oracle_mod.wanted(spec.extra))
                fails.update({k: v for k, v in pf_engine.record_stage_failure(
                                  workroot, _stage, e, spec.locations).items()
                              if k not in fails})
                outcome["pf_failures"] = fails
        if pf_wanted and pf_state == "ready" and not _pf_failed:
            # the Oracle step (app/core/oracle.py), before anything downstream
            # and before the floor. oracle = none is research: its file is
            # an export (step 4), oracle.json records the step did not run.
            if outcome["oracle_wanted"]:
                _phase("the Oracle step: the donor bank from the vintage")
                pf_raw = pf_samples
                # the filter's own forecasting sample, kept before the step:
                # a step that raises leaves it on disk, whatever follows
                try:
                    oracle_mod.write_filter_record(workroot, spec.forecast_date,
                                                   pf_raw)
                except Exception:
                    pass      # the kept copy is a courtesy; the member stands
                try:
                    pf_samples, oprov = oracle_mod.apply_week(
                        pf_raw, spec.forecast_date, workroot, extra=spec.extra,
                        vintage=src_path, source_kind=src_kind,
                        locations_csv=run_locs,
                        weeks_to_drop=int(spec.weeks_to_drop or 0),
                        drop_same_day=bool(getattr(spec, "drop_same_day",
                                                   False)))
                    outcome["oracle"] = oprov["bank"]["label"]
                    # what the step used, so a run says it whatever the
                    # defaults become (runs.oracle_ran); a step that says
                    # neither loses the record, never the member
                    _used = {"w": oprov.get("w"),
                             "narrow": (oprov.get("narrowing") or {}).get("k")}
                    if None not in _used.values():
                        outcome["oracle_step"] = _used
                except pf_engine.RunStopped:
                    raise
                except Exception as e:
                    if not _gh_ships:
                        raise
                    # nothing goes out under the member's name: its samples
                    # are cleared for every later step (files, scores,
                    # report, results.json); the filter's own sample was
                    # kept above
                    outcome["oracle"] = ORACLE_FAILED
                    outcome["oracle_error"] = _step_reason(e)[:300]
                    pf_samples = {}
                # (the phase the record's write had, kept in its place)
                _phase_mark("keeping the filter's own forecasting sample")
            else:
                pf_samples, _k = oracle_mod.narrow_filter(pf_samples,
                                                          spec.extra)
                oracle_mod.write_not_applied(
                    workroot, spec.forecast_date,
                    "the run asked for the plain filter (oracle = none)",
                    narrow_k=_k)
                outcome["oracle"] = "none"
                if _k != 1.0:
                    outcome["filter_narrow"] = _k
            try:
                params["pf"] = _harvest_params(workroot)
            except Exception:
                pass
            # output floor: no cell leaves as a point mass (see app/core/floor.py)
            from app.core.floor import floor_samples
            _recent = _fitted.filter_values(obs, spec.weeks_to_drop,
                                            workroot / "cells.json")
            pf_samples = {loc: floor_samples(
                              s, loc, spec.forecast_date,
                              recent=_recent.get(loc, []),
                              **_fkw)
                          for loc, s in pf_samples.items()}
        elif not (pf_wanted and pf_state == "ready"):
            outcome["pf_skipped"] = ("analogue-only run"
                                     if spec.engine == "analogue"
                                     else "engine venv not installed (Tier A)")
            (workroot / "cells.json").write_text("[]", encoding="utf-8")
        # 1b. RESEARCH third member: the two-strain SIHRS (members=3, no UI
        # control), in a pf2s subdir of the same workroot (one row, one archive).
        # The public engine has no two-strain counterpart: the member is
        # skipped there with its reason, as pf_skipped records the filter's
        pf2s_samples, _left2s = {}, {}
        members3 = ((spec.extra or {}).get("members") == 3
                    and pf_wanted and pf_state == "ready")
        from flubnf.settings import engine_public as _engine_public
        if members3 and _engine_public():
            outcome["pf2s_skipped"] = ("the two-strain member runs on the "
                                       "private engine only "
                                       "(FLUBNF_ENGINE=private)")
        elif members3:
            from dataclasses import replace as _dc_replace
            spec2s = _dc_replace(spec, extra={**(spec.extra or {}),
                                              "variant": "2strain"})
            w2 = workroot / "pf2s"
            w2.mkdir()
            # contained like the filter: a raise costs this research member
            # only (pf2s_error), never the run's files. It is fitted even
            # when the filter's step failed above: a member of its own,
            # whose table results.json keeps (no hub file)
            _stage2s = "prepare"
            try:
                _phase("materializing the two-strain member (BNG network generation)")
                pf_engine.prepare(spec2s, w2)
                _phase(f"fitting the two-strain member: {len(spec.locations)} "
                       f"location(s) × {spec.replicates} replicate(s)")
                _stage2s = "execute"
                status2s = pf_engine.execute(w2)
                fails2s = {k: v for k, v in status2s.items() if v != "ok"}
                outcome["pf2s_cells"] = len(status2s)
                outcome["pf2s_failures"] = fails2s
                fails.update({f"pf2s:{k}": v for k, v in fails2s.items()})
                _stage2s = "collect"
                pf2s_samples = pf_engine.collect(w2)
                # the cells collect could not read, as for the filter
                _late2s = {k: v for k, v in pf_engine.collect_failures(w2).items()
                           if k not in fails2s}
                if _late2s:
                    fails2s.update(_late2s)
                    fails.update({f"pf2s:{k}": v for k, v in _late2s.items()})
            except pf_engine.RunStopped:
                raise
            except Exception as e:
                pf2s_samples = {}
                outcome["pf2s_error"] = f"{_stage2s}: {_step_reason(e)}"[:300]
                _rec2s = pf_engine.record_stage_failure(w2, _stage2s, e,
                                                        spec.locations)
                outcome["pf2s_failures"] = _rec2s
                fails.update({f"pf2s:{k}": v for k, v in _rec2s.items()})
            try:
                params["pf2s"] = _harvest_params(w2)
            except Exception:
                pass
            from app.core.floor import floor_samples as _floor2s
            _cells2s = _fitted.read_cells(w2 / "cells.json")
            _recent2s = _fitted.filter_values(obs, spec.weeks_to_drop,
                                              _cells2s)
            _left2s = _fitted.one_member(
                obs, spec.weeks_to_drop, _fitted.filter_weeks(_cells2s),
                pf2s_samples)[1]
            pf2s_samples = {loc: _floor2s(
                                s, loc, spec.forecast_date,
                                recent=_recent2s.get(loc, []),
                                **_fkw)
                            for loc, s in pf2s_samples.items()}
        # Stop pressed (its STOP file): the run ends stopped before the
        # Groundhog, between its locations, and before any file is written
        # (only the filter read the flag, so a Groundhog-only run ran on)
        def _stop_check():
            if (workroot / "STOP").exists():
                raise pf_engine.RunStopped("stopped by user")
        _stop_check()
        # 2. the Groundhog: calendar analogue + the aux donors _run_extra put
        # in spec.extra (none = research bare analogue). Always runs (instant);
        # its FILE is written only when the run asked for it.
        _phase("consulting the Groundhog")
        from app.core.floor import floor_quantiles
        # anchors moved back by an unreported newest week, or abstentions,
        # are recorded per location (the engine's notes); the missing-data
        # rules (app/core/missing.py), the per-state choices from the
        # Forecast tab and the zero-anchor rule are recorded (data_flags)
        # only when one is set, so a shipped run's outcome is unchanged
        import inspect as _inspect
        from app.core import missing as _missing
        _rules = _missing.rules_of(spec.extra)
        _choices = _missing.choices_of(spec.extra)
        _record = bool(_rules or _choices
                       or _missing.zero_anchor_of(spec.extra))
        _gh_flags: list = []
        an_notes: dict = {}
        _an_kw = ({"notes": an_notes} if "notes" in
                  _inspect.signature(an_engine.run).parameters else {})
        if _record:
            _an_kw["flags"] = _gh_flags
        if "stop" in _inspect.signature(an_engine.run).parameters:
            _an_kw["stop"] = _stop_check
        try:
            an_q = {loc: floor_quantiles(q, **_fkw)
                    for loc, q in an_engine.run(spec, **_an_kw).items()}
        except pf_engine.RunStopped:
            raise
        except Exception as e:
            # contained only while the filter's member has a file to write
            # (its samples, the Oracle step applied): with none, this
            # member's raise ends the run as before. It is contained in a
            # run of the filter's member alone too, where it serves pages
            if not (pf_samples and oracle_applied(outcome.get("oracle"))):
                raise
            an_q = {}
            outcome["analogue_error"] = _step_reason(e)[:300]
            # what it noted before the raise describes no forecast
            an_notes.clear()
            del _gh_flags[:]
        if not an_q and (_pf_failed
                         or outcome.get("oracle") == ORACLE_FAILED):
            # the filter's member was lost and the analogue member has no
            # forecast either: no file can be written, so the run ends in
            # the error it went on past
            raise RuntimeError(outcome.get("pf_error")
                               or outcome.get("oracle_error"))
        if an_notes:
            outcome["analogue_anchor_notes"] = an_notes
        if _record:
            _pf_flags = []
            try:
                import json as _jfl
                for c in _jfl.loads((workroot / "cells.json")
                                    .read_text(encoding="utf-8")):
                    if c.get("replicate") == 0:
                        _pf_flags += [{"location": c["location"], **r}
                                      for r in c.get("data_flags") or ()]
            except Exception:
                pass
            # a state left out of both files by choice: one row per member
            # (missing.LEFT_OUT_RULE) and its reason for the coverage pages
            _left = {}
            for _loc, _st in sorted(_choices.items()):
                if str((_st or {}).get("choice")) != "omit":
                    continue
                _what = str(_st.get("what") or _st.get("issue") or "")
                _left[_loc] = ("left out on the Forecast tab"
                               + (f": {_what}" if _what else ""))
                for _rows in (_gh_flags, _pf_flags):
                    _rows.append({"location": _loc,
                                  "week": str(_st.get("week")
                                              or spec.forecast_date),
                                  "value": (float(_st["reported"][-1][1])
                                            if _st.get("reported") else None),
                                  "rule": _missing.LEFT_OUT_RULE})
            if _left:
                outcome["left_out"] = _left
            outcome["data_flags"] = {"analogue": _gh_flags, "pf": _pf_flags}
        outcome["analogue_aux"] = str(
            (spec.extra or {}).get("analogue_aux") or "")
        _stop_check()
        # 3. no blend: each member is its own submission; PF failures are just
        # absent from its file (the row's failure count names them)
        _phase("writing submissions")
        # 4. submissions (identity in the path)
        locs = _run_table(run_locs)
        n2f = dict(zip(locs.location_name, locs.location.str.zfill(2)))
        subs = {}
        # model keys are submit.MODEL_ABBR's (model-output/<team>-<model>/);
        # the writer refuses a file date its rows do not carry
        from app.core.runs import is_research as _is_research
        _research = _is_research(spec)
        # modified model settings without the override: every file carries
        # the non-hub name (<hub id>-modified), so it can never pass for the
        # registered model; the app exports, the operator submits
        _suffix = "" if _knobs.hub_names(spec) else _knobs.MODIFIED_SUFFIX
        # model -> the name its file goes under (submit.file_id)
        _fids: dict = {}

        def _withhold(reason: str) -> None:
            # one outcome key, every withheld file named in it
            prior = outcome.get("submission_withheld")
            outcome["submission_withheld"] = (f"{prior}; {reason}" if prior
                                              else reason)
        # a member whose step raised (contained above) writes no file: the
        # record names it and why, as for a deliberate withholding
        _pf_hub, _an_hub = (HUB_MEMBER_NAMES[m] for m in _knobs.MEMBERS)
        if outcome.get("pf_error"):
            _withhold(f"{_pf_hub}: the filter failed ({outcome['pf_error']}); "
                      "no file under its name")
        elif outcome.get("oracle") == ORACLE_FAILED:
            _withhold(f"{_pf_hub}: the Oracle step failed "
                      f"({outcome.get('oracle_error')}); no file under its "
                      "name, and the filter's own forecasting sample is kept "
                      "(pf_filter.json.gz)")
        if outcome.get("analogue_error") and _both:
            # (a run of the filter's member alone writes none for it)
            _withhold(f"{_an_hub}: it failed ({outcome['analogue_error']}); "
                      "no file under its name")
        # the optional hub rows (knobs output.horizon_minus1 and
        # output.rate_change_pmf, app/core/optional_outputs.py); both off by
        # default, and then the rows below are exactly the shipped ones.
        # Contained: a raise costs the optional rows, never the files
        _m1, _pmf = (_knobs.optional_output(spec, k, live=True) for k in (
            "output.horizon_minus1", "output.rate_change_pmf"))
        _opt_counts = None
        # (a run set up before the pair was refused still holds it: the
        # rate-change rows are left out, the horizon -1 rows are not)
        _why = (_knobs.rate_change_conflict(_knobs.record_of(spec))
                if _pmf else "")
        if _why:
            outcome["optional_rows_error"] = _why
            _pmf = False
        if _m1 or _pmf:
            try:
                pf_rows, an_rows, _opt_counts = _optional_rows(
                    spec, workroot, pf_samples, an_q, locs, n2f, _m1, _pmf,
                    _fkw, vintage=src_path)
            except pf_engine.RunStopped:
                raise
            except Exception as e:
                outcome["optional_rows_error"] = "; ".join(
                    filter(None, (_why, _step_reason(e)[:300])))
        if _opt_counts is None:
            pf_rows = [r for loc, s in pf_samples.items()
                       for r in quantile_rows(s, n2f[loc], spec.forecast_date)]
            an_rows = [r for loc, q in an_q.items()
                       for r in rows_from_quantiles(q, n2f[loc],
                                                    spec.forecast_date)]
        # the upper-tail cap (knob output.tail_cap, flubnf/tailcap.py): in
        # both members' quantile rows, the levels above the median brought
        # under n times the recent level of the weeks each member fitted,
        # clipped there or pulled in by one exponent per location
        # (output.tail_mode); off (0) is the registered form. Recorded with
        # what it did to each location; a location without observed weeks is
        # left alone.
        # the historical ceiling (knob output.tail_hist, flubnf/tailcap.py):
        # before the n-cap, each horizon's levels above the median clipped at
        # the recent level (of the weeks each member fitted) times what
        # history produced at this calendar position; off (0) is the
        # registered form.
        _hist_q = _knobs.value_of(spec.extra, "output.tail_hist")
        # the locations each member forecast, by its rows
        _forecast = {"pf": {loc for loc in pf_samples if loc in n2f},
                     "analogue": {loc for loc in an_q if loc in n2f}}
        # the weeks each member fitted (fitted.by_member): the ceiling's and the
        # cap's levels, the latest count the report measures from, and
        # the newest week the forecasts use, which names the run beside the
        # file's own newest (run_label.fitted_through); a run of one member
        # counts that member's alone
        _fit, _level_left = _fitted.by_member(
            obs, spec.weeks_to_drop, outcome, _forecast)
        _newest = max((_run_label_mod.series_through(
                           {loc: _fit[m].get(loc) for loc in _forecast[m]},
                           spec.forecast_date) for m in _knobs.MEMBERS
                       if spec.engine in ("all", m)), default="")
        if _newest:
            outcome["data_through"] = _newest
        if _hist_q:
            from flubnf import tailcap as _tc
            # history's growth from the week each level ends at: a level
            # that ends k weeks early is k more weeks from the target
            _ends = {m: {loc: _fitted.basis(_fit[m].get(loc), (),
                                            spec.forecast_date).behind
                         for loc in set().union(*_forecast.values())}
                     for m in _knobs.MEMBERS}
            _by_lag = {k: _tc.ratios_behind(hist_series, spec.forecast_date,
                                            k, level=float(_hist_q))
                       for k in {0}.union(*(e.values()
                                            for e in _ends.values()))}
            _ratios = _by_lag[0]
            _now = {m: {loc: _tc.recent_level(
                            [v for _, v in _fit[m].get(loc, [])])
                        for loc in ends} for m, ends in _ends.items()}
            _hl = {m: {n2f[loc]: _tc.history_limits(
                           _by_lag[_ends[m][loc]], r)
                       for loc, r in now.items()} for m, now in _now.items()}
            pf_rows, _hist_pf = _tc.clip_rows_by_horizon(
                pf_rows, _hl[_knobs.MEMBERS[0]])
            an_rows, _hist_an = _tc.clip_rows_by_horizon(
                an_rows, _hl[_knobs.MEMBERS[1]])
            outcome["tail_hist"] = {"level": float(_hist_q),
                                    "window": _tc.HIST_WINDOW, "floor": _tc.HIST_FLOOR,
                                    "ratios": {str(h): (r if _math.isfinite(r) else None)
                                               for h, r in _ratios.items()},
                                    "cells": {"pf": _hist_pf, "analogue": _hist_an}}
            # locations with no ceiling at any horizon: no level, or no
            # history at this vintage (the history could not be read)
            _unapplied(outcome["tail_hist"], _forecast, lambda m, loc: any(
                _math.isfinite(x) for x in _hl[m][n2f[loc]].values())
                or _now[m][loc] == 0)
            if _level_left:
                outcome["tail_hist"]["level_left_out"] = _level_left
            # the levels that end before the as-of week, by how many weeks,
            # and the ratios they were multiplied by (none: no key)
            if len(_by_lag) > 1:
                outcome["tail_hist"]["weeks_behind"] = {
                    m: {loc: k for loc, k in sorted(ends.items())
                        if k and loc in _forecast[m]}
                    for m, ends in _ends.items()}
                outcome["tail_hist"]["ratios_behind"] = {
                    str(k): {str(h): (r if _math.isfinite(r) else None)
                             for h, r in rs.items()}
                    for k, rs in sorted(_by_lag.items()) if k}
        _cap_n = _knobs.value_of(spec.extra, "output.tail_cap")
        if _cap_n:
            from flubnf import tailcap as _tc
            # the level the limit multiplies, per member (knob
            # output.tail_level; the mean of the last three weeks when shipped)
            _level = str(_knobs.value_of(spec.extra, "output.tail_level")
                         or _tc.LEVEL_PRODUCTION)
            _levels = _tc.member_levels(_level)
            # each member's level reads the weeks that member fitted
            # (fitted.by_member); with no Data issues choice, no missing-data
            # rule and no weeks_to_drop that is obs itself, so the limits
            # and files are as before
            _scope = set().union(*_forecast.values())
            _weeks = {m: {n2f[loc]: [v for _, v in _fit[m].get(loc, [])]
                          for loc in _scope} for m in _knobs.MEMBERS}
            _lim = {m: {f: _tc.limit_for(float(_cap_n), v, level=_levels[m])
                        for f, v in _weeks[m].items()}
                    for m in _knobs.MEMBERS}
            _at = {m: {f: _tc.cap_level(v, _levels[m])
                       for f, v in _weeks[m].items()}
                   for m in _knobs.MEMBERS}
            _mode = (_knobs.value_of(spec.extra, "output.tail_mode")
                     or _tc.MODE_PRODUCTION)
            # the shrink form's smallest exponent (0: none)
            _least = _knobs.value_of(spec.extra, "output.tail_floor")
            _least = 0.0 if _mode != "shrink" else float(
                _tc.FLOOR_PRODUCTION if _least is None else _least)
            # what the cap does to each location, read from the rows it is
            # given (tailcap.cap_record): its level, limit and exponent, the
            # horizon that set it, and what to look at. It moves no value
            _f2n = {f: n for n, f in n2f.items()}
            _by_loc = {m: {_f2n.get(f, f): r for f, r in sorted(
                               _tc.cap_record(rows, _lim[m], _at[m],
                                              mode=str(_mode),
                                              floor=_least).items())}
                       for m, rows in zip(_knobs.MEMBERS, (pf_rows, an_rows))}
            pf_rows, _cap_pf = _tc.cap_rows(pf_rows, _lim["pf"],
                                            mode=str(_mode), floor=_least)
            an_rows, _cap_an = _tc.cap_rows(an_rows, _lim["analogue"],
                                            mode=str(_mode), floor=_least)
            outcome["tail_cap"] = {"n": float(_cap_n), "mode": str(_mode),
                                   "level": _level, "levels": _levels,
                                   "recent_weeks": _tc.RECENT_WEEKS,
                                   "cells": {"pf": _cap_pf, "analogue": _cap_an},
                                   "by_location": _by_loc}
            if _least > 0:
                outcome["tail_cap"]["floor"] = _least
            # locations whose level is unknown (no observed week to read).
            # A level of 0 is known, and the cap has no limit for it by its
            # own rule: marked no_level, not listed here
            _unapplied(outcome["tail_cap"], _forecast,
                       lambda m, loc: _math.isfinite(_at[m][n2f[loc]]))
            # the weeks a member's level left out, at the locations it
            # forecast, only when there are any (a run with none records
            # tail_cap as before)
            if _level_left:
                outcome["tail_cap"]["level_left_out"] = _level_left
        for model, rows in (("pf", pf_rows), ("analogue", an_rows)):
            if not rows:
                continue
            if model == "analogue" and spec.engine == "pf":
                # Oracle SIHRS-only run: Groundhog consulted for pages only
                continue
            if model == "analogue" and not (spec.extra or {}).get("aux_pools"):
                # bare analogue is research: no hub-named file (audit rr-1)
                _withhold(
                    "Groundhog: the run carried no auxiliary donors, so "
                    "this is the bare calendar analogue and does not ship "
                    "under the Groundhog's hub name")
                continue
            # the member the file is of, by what the run did: the filter
            # without the Oracle step writes an export, under its own name
            member = file_member(model, outcome)
            if not member:
                _withhold(f"{HUB_MEMBER_NAMES[model]}: the run does not say "
                          "that it applied the Oracle step; no file under "
                          "its name")
                continue
            # so does every model on an install with no hub names of its own
            _own = exported(member)
            # an export's name says that settings were changed, whatever the
            # override asks for: that is about the hub names it never has
            _end = (_knobs.MODIFIED_SUFFIX if _own and is_modified(spec)
                    else "" if _own else _suffix)
            fid = _fids[model] = file_id(member, _end)
            # contained per model: a writer refusal (rows the hub would
            # bounce) costs that file, never the run; recorded for the run page
            # a location whose rows alone fail the checks is dropped and
            # the file written with the rest (recorded by name, per file)
            # a location written without one of the horizons 0..3 is
            # recorded too (submission_partial): its file is not complete.
            # So are one written with one value at every quantile of a
            # horizon (submission_flat), and one written without optional
            # rows that failed a check (submission_cut)
            _dropped: dict = {}
            _partial: dict = {}
            _flat: dict = {}
            _cut: dict = {}
            try:
                (outcome.setdefault("exports", {}) if _own else subs)[
                    fid] = str(write_submission(
                        rows, member, spec.forecast_date,
                        workroot / (EXPORT_DIR if _own else "submission"),
                        **({"suffix": _end} if _end else {}),
                        dropped=_dropped, partial=_partial, flat=_flat,
                        cut=_cut))
            except Exception as e:
                outcome.setdefault("export_errors" if _own
                                   else "submission_errors", {})[
                    fid] = str(e)[:400]
            _f2n = {f: n for n, f in n2f.items()}
            for _key, _got in (("submission_dropped", _dropped),
                               ("submission_partial", _partial),
                               ("submission_flat", _flat),
                               ("submission_cut", {
                                   f: "; ".join(f"no {k} rows: {why}"
                                                for k, why in kinds.items())
                                   for f, kinds in _cut.items()})):
                if _got:
                    outcome.setdefault(_key, {})[fid] = {
                        _f2n.get(f, f): why for f, why in _got.items()}
            if _opt_counts is not None:
                # what the file holds: less the locations dropped from it
                # and the optional rows left out of it
                for _kind, _c, _col, _is in (
                        ("horizon -1", "m1", "horizon", "-1"),
                        ("rate change", "pmf", "output_type", "pmf")):
                    _lost = {f for f, kinds in _cut.items() if _kind in kinds}
                    _opt_counts[model][_c] = len(
                        {r["location"] for r in rows if str(r[_col]) == _is}
                        - set(_dropped) - _lost)
                    _opt_counts[model][_c + "_cut"] = len(_lost)
        outcome["submissions"] = subs
        if _opt_counts is not None:
            from app.core.optional_outputs import notes as _opt_notes
            outcome["optional_rows"] = {
                k: v for k, v in _opt_notes(
                    {_fids[m]: c for m, c in _opt_counts.items()
                     if m in _fids}, _m1, _pmf).items()
                if k in {**subs, **outcome.get("exports", {})}}
        # 5. retrospective scoring (once truth exists); contained, like 5b
        _phase_mark("scoring")
        df = pd.DataFrame()
        score_frames: dict = {}
        try:
            truth, name2fips = scoring.load_truth()
            df = scoring.score_samples(pf_samples, spec.forecast_date,
                                       name2fips, truth)
            # stamp the truth source now: a later load_truth elsewhere could
            # swap the module global before the WIS card renders
            df.attrs["truth_source"] = scoring.TRUTH_SOURCE
            _rel = scoring.pooled_relwis(df)
            if _rel:
                outcome["pf_relwis"] = _rel["relwis"]
                outcome["pf_relwis_cells"] = _rel["cells"]
            df.to_json(workroot / "scores_pf.json")
            # the Groundhog, same formula and gate
            for mname, qs in (("analogue", an_q),):
                try:
                    mdf = scoring.score_quantiles(qs or {}, spec.forecast_date,
                                                  name2fips, truth)
                    if not mdf.empty:
                        _rel = scoring.pooled_relwis(mdf)
                        if _rel:
                            outcome[f"{mname}_relwis"] = _rel["relwis"]
                            outcome[f"{mname}_relwis_cells"] = _rel["cells"]
                        mdf.to_json(workroot / f"scores_{mname}.json")
                    mdf.attrs["truth_source"] = scoring.TRUTH_SOURCE
                    score_frames[mname] = mdf
                except scoring.NoHub:
                    outcome["scores_none"] = scoring.NO_HUB
                except Exception as e:
                    outcome[f"{mname}_score_error"] = str(e)[:200]
            # both again as their files hold them, or would: the rows above
            # are after the ceiling, the cap and the rounding
            for mname, rows in zip(_knobs.MEMBERS, (pf_rows, an_rows)):
                try:
                    _rel = scoring.pooled_relwis(scoring.score_rows(
                        rows, spec.forecast_date, name2fips, truth))
                    if _rel:
                        outcome[f"{mname}_relwis_written"] = _rel["relwis"]
                        outcome[f"{mname}_relwis_written_cells"] = _rel["cells"]
                except scoring.NoHub:
                    outcome["scores_none"] = scoring.NO_HUB
                except Exception as e:
                    outcome[f"{mname}_written_score_error"] = str(e)[:200]
            # a week too new to score has reached no baseline: with no hub
            # folder it never will
            if df.empty and all(f.empty for f in score_frames.values()) \
                    and _data.example_weeks():
                outcome["scores_none"] = scoring.NO_HUB
        except scoring.NoHub:
            outcome["scores_none"] = scoring.NO_HUB
        except Exception as e:
            outcome["score_error"] = str(e)[:200]
        # 5b. weekly report from its inputs bundle; contained
        _phase_mark("writing the weekly report")
        # the report names the build from the row, as the run page does
        ledger.note_build(run_id)
        try:
            _write_weekly_report(spec, workroot, pf_samples, obs, df, locs,
                                 n2f, _time.time() - t_start, outcome,
                                 an_q=an_q, scores=score_frames,
                                 run_row=ledger.row(run_id),
                                 left_out=_level_left)
        except Exception as e:
            outcome["report_error"] = str(e)[:200]
        # 6. results index for the run page
        # the weeks each model left out of its fit, the two-strain one's
        # its own
        _left = {**_level_left, **({"pf2s": _left2s} if _left2s else {})}
        _phase_mark("writing the results")
        import json as _json
        import numpy as _np
        from app.core import horizons as _hz
        def _qs_from_samples(s):
            out = {}
            for h in _hz.HORIZONS:
                a = _np.asarray(s.get(h, []), float); a = a[_np.isfinite(a)]
                if a.size:
                    out[h] = {q: float(_np.quantile(a, float(q)))
                              for q in ("0.1", "0.25", "0.5", "0.75", "0.9")}
            return out
        def _qs_from_q(qd):
            return {h: {q: qd[h][float(q)]
                        for q in ("0.1", "0.25", "0.5", "0.75", "0.9")}
                    for h in qd}
        from app.core.horizons import models_to_stored as _hz_stored
        import os as _os
        _tmp = workroot / "results.json.tmp"
        _tmp.write_text(_json.dumps({
            "spec": spec.to_json(), "forecast_date": spec.forecast_date,
            "research": _research,
            # bank as stream@digest8, or "none"; full record in oracle.json
            "oracle": outcome.get("oracle"),
            # modified model settings only (a shipped results.json is unchanged)
            **({"knobs": outcome["knobs"]} if "knobs" in outcome else {}),
            "observed": obs,
            # the weeks of it each member left out of its fit (no key when
            # none was)
            **({_fitted.KEY: _left} if _left else {}),
            "params": params,
            # STORED horizon convention (old workroots use it too), recorded
            # so readers (horizons.models_to_canonical) never guess it
            _hz.CONVENTION_KEY: _hz.STORED,
            "models": _hz_stored({
                "pf": {loc: _qs_from_samples(s) for loc, s in pf_samples.items()},
                "analogue": {loc: _qs_from_q(q) for loc, q in an_q.items()},
                **({"pf2s": {loc: _qs_from_samples(s)
                             for loc, s in pf2s_samples.items()}}
                   if pf2s_samples else {}),
            })}), encoding="utf-8")
        _os.replace(_tmp, workroot / "results.json")   # readers never see a half-write
        # the pipeline completed: fit failures make it "partial" (the chips
        # count them); "failed"/"error" are reserved for runs that died
        _phase_mark("closing the run, archiving it and pruning its fit folders")
        ended = "partial" if fails else "ok"
        # a member's step that raised and was contained (no failed fit
        # need be recorded for it): the run is partial too
        if ended == "ok" and any(outcome.get(k) for k in _STEP_FAILURES):
            ended = "partial"
        # 7. forecast archive: one folder per date (app/core/archive_record:
        # the rule, decision D12); a run of both models archives whatever
        # its model settings (a modified run's files keep their -modified
        # names); a research run and a one-model run never do (audit rr-1)
        from app.core import archive_record as _ar
        _archive = None
        if _research:
            outcome["archived"] = "skipped: research run"
        elif _ar.one_model(spec):
            outcome["archived"] = (f"skipped: {'analogue' if spec.engine == 'analogue' else 'Oracle SIHRS'}"
                                   "-only run is not the date's forecast")
        else:
            # complete: each file whole by itself (archive_record
            # .run_complete, the Output page's reading too); full: the
            # whole hub set, states left out on the Forecast tab counted
            # in; a backtest of a past week (vintage) never replaces the
            # run made in that week
            _complete = _ar.run_complete(outcome, spec, workroot,
                                         status=ended)
            _full = _ar.scope_of(spec)
            _rt = (spec.extra or {}).get("mode") != "vintage"
            # the common case keeps the plain call; the rule's flags are
            # passed only when they differ from the defaults
            _archive = (((workroot, spec.forecast_date), {})
                        if _complete and _full and _rt
                        else ((workroot, spec.forecast_date),
                              {"complete": _complete, "full": _full,
                               "realtime": _rt}))
            # the row closes first and says so; the archive's answer
            # follows (a run that dies between the two keeps "pending":
            # the archive folder's own record names the run it holds)
            outcome["archived"] = "pending"
        ledger.close_run(run_id, ended, outcome)
        if _archive is not None:
            try:
                _done = {"archived": _archive_run(*_archive[0],
                                                  **_archive[1])}
            except Exception as e:
                _done = {"archived": "not archived: see archive_error",
                         "archive_error": str(e)[:200]}
            outcome.update(_done)
            try:
                ledger.update_outcome(run_id, _done)
            except Exception as e:
                # the row keeps "pending"; the archive's record names the
                # run it holds
                _status["log"].append(f"{run_id}: the archive's answer "
                                      f"was not recorded ({e})")
        # prune per-cell fit trees once the record is on disk; a run with
        # failures keeps them as evidence. Never fatal.
        if not fails:
            try:
                from app.core import reclaim
                reclaim.prune_workroot(workroot)
            except Exception:
                pass
        _status["log"].append(
            f"{run_id}: pf {len(pf_samples)} loc, groundhog {len(an_q)}"
            + (f", pf2s {len(pf2s_samples)}" if pf2s_samples else "")
            + "".join(f", {m} relWIS {outcome[k]}"
                      + (f" ({note})" if (note := score_note(
                          outcome, k.partition("_")[0])) else "")
                      for m, k in (("pf", "pf_relwis"),
                                   ("groundhog", "analogue_relwis"))
                      if k in outcome))
    except Exception as e:
        if run_id is None:
            # no ledger row yet (run_id comes from it): the log says why
            _status["log"].append(f"run setup failed: {str(e)[:200]}")
        else:
            from app.core.engines.pf import RunStopped
            if isinstance(e, RunStopped):
                ended = "stopped"
                ledger.close_run(run_id, "stopped", outcome)
                _status["log"].append("run stopped by user")
            else:
                ended = "error"
                ledger.close_run(run_id, "error",
                                 {"error": str(e)[:300], **outcome})
                _status["log"].append(f"{run_id}: ERROR {e}")
    finally:
        if workroot is not None:
            _write_run_timing(workroot, run_id, ended)
        try:
            from app.core import data as _data_fin
            _data_fin.unpin_source(spec)
        except Exception:
            pass
        if guard is not None:
            try:
                guard.terminate()
            except Exception:
                pass
        _invalidate_scans()
        _status["running"] = None
        _status.pop("stop_requested", None)
        _status["phase"] = ""
        _status["settings"] = []
        _status["workroot"] = None
        _status["run_label"] = ""
        _status["expected_total"] = None
        _status["started_utc"] = None


#: the run record's keys for a member's step that raised and was contained
#: (_run_all): any one makes the run "partial"; the run page lists each
_STEP_FAILURES = ("pf_error", "analogue_error", "pf2s_error", "oracle_error")


def _step_reason(e: BaseException) -> str:
    """A contained raise's reason for the run record: its message, or its
    type's name when it has none (a bare assert), so the record is never
    empty and every reader that tests it sees the failure."""
    return str(e) or type(e).__name__


# === Forecast archive ===
def _archived_modified(folder: Path) -> bool:
    """Whether the run whose files `folder` holds was made with modified
    model settings: its results.json spec says so, else the knobs.json
    such a run writes beside its files (archive_record.modified_of)."""
    from app.core import archive_record as _ar
    try:
        spec = (_ar._read(Path(folder) / "results.json") or {}).get("spec")
        if _knobs.modified(spec or ""):
            return True
    except Exception:
        pass
    return (Path(folder) / "knobs.json").is_file()


def _archive_run(workroot: Path, forecast_date: str,
                 complete: bool = True, full: bool | None = None,
                 realtime: bool = True) -> str:
    """Copy the run's deliverables to app/state/archive/<forecast_date>/,
    replacing any earlier archive for the date. Built beside, then swapped:
    a crash mid-copy costs this attempt, never the existing record.

    The rule is archive_record's (decision D12): a later run replaces
    the archive unless the run the archive holds is ahead on the first of
    these that differs: the hub's own files for the round match it (the
    submitted record, app/core/submitted; weighed once the hub holds a
    file for the round); it wrote a file; it is real-time (not a backtest
    of the week); it covers the whole hub set; it is complete; its files
    are for more models; it ran on the FluSight preset (app/core/preset,
    weighed while the hub holds no file for the round); its files carry the
    hub names where the later
    run's do not (keep_reason, read from the run's own folder). The files
    are its submission files and its exports, which are all that a run on
    an install with no hub names writes. Otherwise nothing is
    copied, the run's files stay in its own folder, and the answer is
    "kept: <why>". The archive records which run it holds, whether that
    run was made with modified model settings and whether its files carry
    the hub names (archive.json); it keeps -modified files under their
    -modified names. With `full` not given, the run's scope is read from
    its own results.json (archive_record.full_of), as the held run's is."""
    import os
    import shutil
    from app.core import archive_record as _ar
    from app.core.custom_run import EXPORT_DIR
    if full is None:
        full = _ar.full_of(workroot)
    from app.core.report_v2 import BUNDLE_NAME
    from app.core.runs import APP_STATE
    arch = APP_STATE / "archive" / forecast_date
    build = arch.with_name(arch.name + ".building")
    old = arch.with_name(arch.name + ".old")
    arch.parent.mkdir(parents=True, exist_ok=True)
    if build.exists():          # an interrupted attempt's half-built tree
        shutil.rmtree(build)
    if old.exists():
        if arch.exists():       # both present: the old copy is surplus
            shutil.rmtree(old)
        else:                   # crashed between the two renames below:
            os.replace(old, arch)   # the parked previous archive comes back
    # None: a run that wrote no file is held to neither name, and never
    # replaces an archive that holds files
    from app.core import preset as _preset
    from app.core import submitted as _sub
    keep = _ar.keep_reason(arch, complete, full, realtime,
                           hub_names=_ar.files_hub_named(workroot),
                           members=_ar.members_of(workroot),
                           submitted=_sub.rank(forecast_date,
                                               Path(workroot).name),
                           preset=_preset.matches(
                               (_ar._read(Path(workroot) / "results.json")
                                or {}).get("spec", "")))
    if keep:
        return f"kept: {keep}"
    build.mkdir(parents=True)
    try:
        # the report travels with its inputs bundle (rebuildable);
        # knobs.json exists only for a run with modified model settings
        for name in ("results.json", "report.html", BUNDLE_NAME, "knobs.json"):
            if (workroot / name).is_file():
                shutil.copy2(workroot / name, build / name)
        for sub in ("submission", EXPORT_DIR):
            if (workroot / sub).is_dir():
                shutil.copytree(workroot / sub, build / sub)
        _ar.write_record(build, Path(workroot).name, complete, full,
                         modified=_archived_modified(build),
                         hub_names=_ar.files_hub_named(build))
    except BaseException:
        shutil.rmtree(build, ignore_errors=True)
        raise
    if arch.exists():
        os.replace(arch, old)   # park the previous archive
    os.replace(build, arch)
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    return str(arch)


def _archive_cand(rid: str, asof: str, ledger) -> dict | None:
    """A stored run as archive_record weighs it, for the archive of the
    week `asof`; None for one that is never archived: its folder is gone,
    a dataset's or a research run, one model alone, another week's."""
    import json as _json
    from app.core import archive_record as _ar
    from app.core import preset as _preset
    from app.core import submitted as _sub
    from app.core.runs import (APP_STATE, is_research, read_close_record,
                               run_row)
    wr = APP_STATE / "workroots" / rid
    res = _ar._read(wr / "results.json") or {}
    spec = res.get("spec", "")
    if (not spec or res.get("dataset") or res.get("research")
            or is_research(spec) or _ar.one_model(spec)
            or str(res.get("forecast_date") or "") != asof):
        return None
    # the run's row, else its close record once Clear ledger removed the
    # row; with neither, complete once both files are there, as Output
    # counts it: never incomplete for want of a record
    row = run_row(rid, ledger) if ledger else read_close_record(wr)
    try:
        outcome = _json.loads((row or {}).get("outcome") or "{}")
    except (ValueError, TypeError):
        outcome = {}
    outcome = outcome if isinstance(outcome, dict) else {}
    if row is None:
        from app.core.submit import MODEL_ABBR, hub_model_id
        complete = ({hub_model_id(k) for k in MODEL_ABBR}
                    <= _ar.members_of(wr))
    else:
        complete = _ar.run_complete(outcome, spec, wr,
                                    status=str(row.get("status") or ""))
    return {"run_id": rid, "wr": wr, "submitted": _sub.rank(asof, rid),
            "preset": _preset.matches(spec),
            "had_error": "archive_error" in outcome,
            "complete": complete,
            "full": _ar.full_of(wr), "realtime": _ar.realtime_of(spec),
            "hub_names": _ar.files_hub_named(wr),
            "members": _ar.members_of(wr)}


def _settle(asof: str, cands: list, ledger, why: str) -> str:
    """The week's archive put on the run that stands among `cands`
    (archive_record.held_after), where the rule lets it replace the one
    there; the run's ledger row records the answer. The line that says so
    (`why` this run), "" for no change."""
    from app.core import archive_record as _ar
    from app.core.runs import APP_STATE
    held = _ar.held_of(APP_STATE / "archive" / asof)
    best = _ar.held_after(cands)
    old = str((held or {}).get("run_id") or "")
    if best is None or best["run_id"] == old:
        return ""
    try:
        got = _archive_run(best["wr"], asof, complete=best["complete"],
                           realtime=best["realtime"])
    except Exception as e:
        return f"archive {asof} not changed: {_step_reason(e)[:200]}"
    if got.startswith("kept"):
        return ""
    if ledger is not None:
        try:
            ledger.update_outcome(best["run_id"], {
                "archived": got,
                **({"archive_error": ""} if best["had_error"] else {})})
        except Exception:
            pass
    was = ("it had no folder" if held is None else
           f"it held {old}" if old else "it held a run with no record")
    if old and not (APP_STATE / "workroots" / old).is_dir():
        was += ", whose files were kept only there"
    return f"archive {asof} now holds {best['run_id']}, {why} ({was})"


def archive_submitted() -> list:
    """Put each week's archive on the run the hub's own files match, where
    the submitted record (app/core/submitted) ranks a stored run above the
    one the archive holds, or the week has no folder: _archive_run, whose
    rule ranks the record first, with that run's own completeness, scope
    and mode. Among several such runs the archive's rule picks
    (archive_record.held_after). A run whose folder is gone, a research
    run and a run of one model alone are never archived, as at a run's
    end. The run's ledger row records the archive's answer. One line per
    week whose archive changed, naming the run it held (and saying so
    when that run's files were only there, now gone) or that the week had
    no folder. Update data calls it once the record is made, never while a
    console run is on."""
    from app.core import archive_record as _ar
    from app.core import submitted as _sub
    from app.core.runs import APP_STATE, Ledger
    rounds = _sub.read().get("rounds") or {}
    try:
        ledger = Ledger()
    except Exception:
        ledger = None
    notes = []
    for rnd in sorted(rounds):
        asof = str((rounds[rnd] or {}).get("asof") or "")
        if not asof:
            continue
        held = _ar.held_of(APP_STATE / "archive" / asof)
        floor = (held or {}).get("submitted") or 0
        cands = [c for c in (_archive_cand(rid, asof, ledger)
                             for rid in _sub.matched(asof))
                 if c and c["submitted"] and c["submitted"] > floor]
        notes.append(_settle(asof, cands, ledger,
                             "the run the hub's files match"))
    return [n for n in notes if n]


def archive_preset() -> list:
    """Put the newest week's archive on the run that stands for it under a
    preset just saved (app/core/preset.governs): a run made on those
    settings before they were saved is the week's from then on, as Output
    lists its files. Real-time runs that wrote a weekly report only, as at
    a run's end. One line per week whose archive changed. Saving a preset
    calls it, never while a console run is on."""
    from app.core import archive_record as _ar
    from app.core import preset as _preset
    from app.core.runs import Ledger
    from app.ui.shared import _workroot_results
    try:
        ledger = Ledger()
    except Exception:
        ledger = None
    by: dict = {}
    for f in _workroot_results():
        res = _ar._read(f) or {}
        asof = str(res.get("forecast_date") or "")
        if not _preset.governs(asof) or not (f.parent / "report.html"
                                             ).is_file():
            continue
        c = _archive_cand(f.parent.name, asof, ledger)
        if c and c["realtime"]:
            by.setdefault(asof, []).append(c)
    return [n for n in (_settle(asof, by[asof], ledger,
                                "the run on your FluSight preset")
                        for asof in sorted(by)) if n]
