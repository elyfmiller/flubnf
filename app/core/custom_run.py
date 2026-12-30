"""RESEARCH: forecasts on a user-supplied dataset (app/core/datasets/).

One console run on a custom dataset: the Groundhog and, for counts with a
population, the plain SIHRS particle filter, both through the SAME engines
as the hub path (they read the dataset because the spec names it in
extra["dataset"]). What differs from app/ui/pipeline._run_all, and why:

  * no Oracle step: its donor bank is FluSight's admissions plus
    FluSurv-NET, keyed by FIPS; on other data it would be a silent identity
    (app/core/oracle.py). The member is the plain filter, labelled so.
  * no FluSurv-NET donors for the Groundhog unless the run opts in, and no
    flu donor-season exclusions (engines/analogue._source).
  * the output floor (a Poisson count rule) and integer rounding apply to
    counts only; a rate dataset keeps its decimals.
  * exports, never submissions: hubverse model-output CSVs keyed by the
    dataset's own unit column (location or target_group, holding the
    uploaded keys), under non-hub model names (EXPORT_IDS), in
    <workroot>/export/. Nothing is written under submission/.
  * scored against an in-house persistence baseline
    (flubnf.baseline_forecast), never FluSight-baseline, which has no cells
    for custom keys. The national group, when the dataset has one, is
    scored beside the pooled figure, never inside it.
  * hub-only steps are skipped: the US national aggregate, the weekly
    report (US map, categorical rate target) and the forecast archive.
"""
from __future__ import annotations

import json
import os
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from app.core import fitted
from app.core import horizons as hz
from app.core import missing as MS
from app.core import rescale
from app.core import run_label
from app.core import submit as SB
from app.core.runs import GROUNDHOG_OWN_DATA
from flubnf.quantiles import FLUSIGHT_QUANTILES as QL

#: member key -> exported model id (never a registered NAU_PyBNF identity);
#: a hubverse name, as is export_id's for a run with changed settings
EXPORT_IDS = {"analogue": f"{SB.OWN_TEAM}-Groundhog", "pf": SB.PLAIN_ID}
#: what earlier versions called them -> the member; read, never written
EARLIER_IDS = {"FluBNF-SIHRS-PF": "pf"}
#: member key -> what pages call it on custom data ("Groundhog (own data)":
#: the export keeps FluBNF-Groundhog)
MEMBER_LABELS = {"analogue": GROUNDHOG_OWN_DATA,
                 "pf": "plain SIHRS particle filter"}
#: the baseline every custom relWIS is measured against, by name
BASELINE = "in-house persistence baseline"
#: which weeks it is built from, recorded beside every score: nothing a
#: run's settings say moves it, so two runs' relWIS share a denominator. A
#: score stored without a rule had the run's dropped weeks out of its
#: baseline too, and steps counted from the forecast week.
BASELINE_RULE = "built from every week reported by the forecast week"


def earlier_baseline(record: dict, weeks_to_drop=0) -> str:
    """'' for a run or replay scored under BASELINE_RULE; else, in words,
    how the baseline its stored relWIS divides by was built."""
    if record.get("baseline_rule"):
        return ""
    k = int(weeks_to_drop or 0)
    if k:
        return (f"an earlier rule left the {k} dropped week"
                f"{'' if k == 1 else 's'} out of the baseline too, so this "
                "relWIS does not compare with a newer one")
    return ("scored under an earlier rule, which differs only where a "
            "group's newest week was not reported")


EXPORT_DIR = "export"
#: quantile levels kept in results.json (the run page's fans)
FIVE = ("0.1", "0.25", "0.5", "0.75", "0.9")
#: stop between steps when this file appears in the workroot (the console's
#: Stop button touches it; the PF polls it too)
STOP = "STOP"

#: model settings neither a dataset run nor a dataset replay reads: the upper
#: tail's limits are FluSight's (its history by state). Runs stored before
#: they were refused may carry one, recorded and not applied.
UNREAD = ("output.tail_cap", "output.tail_mode", "output.tail_floor",
          "output.tail_level", "output.tail_hist")
#: settings of the donor weighting FluSight runs use. A dataset run draws
#: donors from every group together, unweighted, so their defaults are not
#: what it runs and a changed one would switch on that half alone.
POOLED = ("groundhog.own_share", "groundhog.kernel_sd", "groundhog.stage_sd",
          "groundhog.stage_side", "groundhog.trend_sd")
#: what a stored run or replay that carries one says after its value. The
#: weight and the kernel acted, but FluSight's default for them (0.5, 1) is
#: not a dataset run's: with neither set it uses none.
KNOB_NOTES = {**dict.fromkeys(UNREAD, "recorded, not applied"),
              **dict.fromkeys(POOLED[:2], "none by default on your data")}


class Stopped(Exception):
    pass


def analogue_donors(extra) -> str:
    """Where a dataset run's Groundhog drew its donors: the dataset's own
    weeks, or those plus the FluSurv-NET bank when the run opted in."""
    extra = extra if isinstance(extra, dict) else {}
    if extra.get("aux_pools"):
        return ("calendar analogue with FluSurv-NET donors ("
                + str(extra.get("analogue_aux") or "auxiliary bank") + ")")
    return "calendar analogue on the dataset's own weeks"


def analogue_label(extra) -> str:
    """Which Groundhog a dataset run ran, named as the console names it on
    custom data: 'Groundhog (own data): <its donors>'."""
    return f"{GROUNDHOG_OWN_DATA}: {analogue_donors(extra)}"


def key_col(ds) -> str:
    """The export's unit column: target_group for a grouped CSV, else
    location."""
    return "target_group" if ds.meta.get("format") == "grouped" else "location"


#: the target an export names when the upload had no target column
NO_TARGET = "custom"


def target_name(ds) -> str:
    return str(ds.meta.get("target") or NO_TARGET)


def source_keys(ds) -> dict:
    """group name -> the key the upload used for it."""
    return {g["name"]: g.get("source_key") or g["name"]
            for g in ds.meta["groups"]}


def observed(ds, as_of: str, names, drop_same_day: bool = False,
             tail: int = 15) -> dict:
    """{name: [[date, value], ...]}: the newest `tail` weeks each group had
    AT the as-of (the snapshot for versioned data, the final series cut at
    the as-of otherwise). The same-day row is dropped when the run drops it."""
    out = {}
    for n in names:
        s = ds.series(n, as_of)
        pairs = [[d, v] for d, v in zip(s["dates"], s["values"])
                 if not (drop_same_day and d == str(as_of))]
        out[n] = pairs[-tail:]
    return out


def quantiles_from_samples(samples: dict) -> dict:
    """{h: {level: value}} at the 23 levels from {h: samples}, forecast
    horizons only (the origin is never a forecast)."""
    out = {}
    for h in hz.HORIZONS:
        a = np.asarray(samples.get(h, []), float)
        a = a[np.isfinite(a)]
        if a.size:
            out[h] = {float(L): float(np.quantile(a, L)) for L in QL}
    return out


def five(qd: dict) -> dict:
    """{h: {"0.1".."0.9": value}}: the run page's fan levels."""
    return {h: {q: float(lv[float(q)]) for q in FIVE}
            for h, lv in qd.items() if all(float(q) in lv for q in FIVE)}


# ------------------------------------------------------------------ export

def week_end_offset(ds) -> int:
    """Days from a week's Saturday, which a dataset stores it under, to the
    day the upload's own weeks end on, which its export files are dated: a
    column that names week ends keeps its own day, one that names week
    starts (or holds Mondays, as ISO weeks start) ends six days after its
    dates. 0, the Saturday itself, for any other column: its dates do not
    say which day of the week they are."""
    from app.core.datasets.parsing import _week_side
    shift = int((ds.meta.get("options") or {}).get("date_shift_days") or 0)
    side = _week_side((ds.meta.get("columns") or {}).get("date") or "")
    if side == "end":
        return -shift
    return 6 - shift if side == "start" or shift == 5 else 0


def reference_date(ds, as_of: str) -> pd.Timestamp:
    """The export's reference_date: the as-of + 7 days
    (submit.hub_reference_date, the hub's frozen join), on the day the
    upload's own weeks end (week_end_offset)."""
    return SB.hub_reference_date(as_of) + pd.Timedelta(
        days=week_end_offset(ds))


def part_cells(ds) -> dict:
    """The extra column(s) one value of which the dataset holds, {column:
    value} (datasets.parts): a hub that has them wants them back."""
    part = (ds.meta.get("options") or {}).get("part")
    if not isinstance(part, dict):
        return {}
    return dict(zip(part.get("columns") or (), part.get("values") or ()))


def export_rows(q_by_name: dict, ds, as_of: str, *, integer: bool) -> list:
    """Hubverse model-output rows keyed by the dataset's own unit column,
    dated from reference_date, with the column the dataset is one value of
    beside it (part_cells); counts are whole numbers, rates keep 6
    decimals."""
    ref = reference_date(ds, as_of)
    col, tgt, keys = key_col(ds), target_name(ds), source_keys(ds)
    # a column named as one of the file's own is left out (said at upload)
    from app.core.datasets.parts import HUB_COLUMNS
    part = {c: v for c, v in part_cells(ds).items()
            if c.strip().casefold() not in {*HUB_COLUMNS, col}}
    rows = []
    for name, qs in q_by_name.items():
        for h in hz.HORIZONS:
            q = qs.get(h)
            if not q:
                continue
            levels = [L for L in SB.QUANTILES if float(L) in q]
            raw = [q[float(L)] for L in levels]
            vals = (SB._hub_values(raw) if integer else
                    [round(float(x), 6) for x in
                     np.maximum.accumulate(np.asarray(raw, float))])
            for L, v in zip(levels, vals):
                rows.append({
                    "reference_date": str(ref.date()), "target": tgt,
                    "horizon": int(h),
                    "target_end_date": str((ref + pd.Timedelta(
                        weeks=int(h))).date()),
                    col: keys.get(name, name), **part,
                    "output_type": "quantile",
                    "output_type_id": L, "value": v})
    return rows


def export_id(model: str, modified: bool = False) -> str:
    return EXPORT_IDS[model] + (SB.MODIFIED_EXPORT if modified else "")


def member_of(model_id: str) -> tuple:
    """(the member, whether its settings were changed) of an export's model
    id, today's or an earlier version's ("FluBNF-SIHRS-PF", and
    "-modified" at the end); ("", False) for any other name."""
    from app.core.knobs import MODIFIED_SUFFIX
    ids = {**EARLIER_IDS, **{i: m for m, i in EXPORT_IDS.items()}}
    for end in ("", SB.MODIFIED_EXPORT, MODIFIED_SUFFIX):
        base = model_id[:len(model_id) - len(end)]
        if model_id.endswith(end) and base in ids:
            return ids[base], bool(end)
    return "", False


def current_id(model_id: str) -> str:
    """An export's model id as this version writes it; "" for a name no
    version did."""
    m, modified = member_of(model_id)
    return export_id(m, modified) if m else ""


def write_export(rows: list, model_id: str, workroot: Path,
                 key: str, dropped: dict | None = None) -> Path:
    """<workroot>/export/<model_id>/<reference_date>-<model_id>.csv, the
    rows' own reference date, after
    submit.validate's structural checks (23 levels, monotone, non-negative,
    not zero-width). A group whose own rows fail them is left out and the
    file written with the rest, as a hub file's location is
    (submit.write_submission); `dropped`, when given, receives {its key:
    why}. A defect of the file's, or in every group, refuses it whole.
    Atomic: a reader never sees half a file."""
    df = pd.DataFrame(rows)
    problems, by_unit = SB.validate_split(df, key_col=key)
    if problems or (by_unit and set(by_unit) >= set(df[key])):
        problems = problems + [m for ms in by_unit.values() for m in ms]
        raise ValueError("export failed validation:\n  "
                         + "\n  ".join(problems[:10]))
    if by_unit:
        df = df[~df[key].isin(list(by_unit))]
        if dropped is not None:
            dropped.update({str(k): SB._reason(ms, str(k))
                            for k, ms in by_unit.items()})
    ref = rows[0]["reference_date"]
    d = Path(workroot) / EXPORT_DIR / model_id
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{ref}-{model_id}.csv"
    tmp = p.with_name(p.name + ".tmp")
    try:
        df.to_csv(tmp, index=False, lineterminator="\n")   # LF, as submit
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)
    return p


def export_gaps(outcome: dict) -> list:
    """[(what a run's exports lack, why)] for a list of runs: a file not
    written, a location left out of one that was."""
    def words(n: int, what: str) -> str:
        return f"{n} {what}{'' if n == 1 else 's'}"
    bad = outcome.get("export_errors") or {}
    out = {n for d in (outcome.get("export_dropped") or {}).values()
           for n in d}
    page = "The run page gives the reason."
    return ([(words(len(bad), "export file") + " refused", page)]
            if bad else []) + (
        [(words(len(out), "location") + " left out of an export file", page)]
        if out else [])


def export_files(workroot: Path) -> list:
    """The export CSVs under a workroot: [{model, name, path}]."""
    return [{"model": p.parent.name, "name": p.name, "path": str(p)}
            for p in sorted(Path(workroot).glob(f"{EXPORT_DIR}/*/*.csv"))]


# ----------------------------------------------------------------- scoring

def baseline_quantiles(ds, name: str, as_of: str):
    """The in-house persistence baseline (flubnf.baseline_forecast, the
    FluSight-baseline construction) for one group at one as-of, on every
    week reported by then (the snapshot, or final data cut at the as-of),
    whatever the run trimmed (BASELINE_RULE), as a hub replay's is. It
    steps from the newest reported week to each horizon's own week, so a
    week not yet reported is a step more. None when fewer than two weeks
    are reported. It reads the series in date order and ignores gaps, as
    the library does."""
    from flubnf.baseline_forecast import persistence_quantile_forecast
    s = ds.series(name, as_of)
    seen = [(d, v) for d, v in zip(s["dates"], s["values"])
            if np.isfinite(v)]
    if len(seen) < 2:
        return None
    vals = [v for _, v in seen]
    late = (pd.Timestamp(as_of) - pd.Timestamp(seen[-1][0])).days // 7
    steps = [int(h) + 1 + late for h in hz.HORIZONS]   # weeks from the newest
    fc = persistence_quantile_forecast(np.asarray(vals, float), steps)
    return {h: {float(L): float(fc.quantiles[i, j])
                for i, L in enumerate(fc.quantile_levels)}
            for j, h in enumerate(hz.HORIZONS)}


def score(q_by_name: dict, ds, as_of: str, *,
          truth: dict | None = None) -> pd.DataFrame:
    """One row per scored cell: location (group name), horizon, wis,
    base_wis, rel, national, truth. The cell rule is scoring.py's
    (scoring.cell_scored: settled truth, 0 included; a forecast with finite
    quantiles; a baseline cell) plus base_wis > 0: a flat series gives the
    in-house persistence baseline a point mass that can score exactly zero,
    and a zero denominator has no ratio."""
    from app.core.scoring import cell_scored, forecast_scoreable, \
        truth_settled
    from flubnf.wis import wis
    truth = ds.truth() if truth is None else truth
    nat = ds.national_group
    T = pd.Timestamp(as_of)
    rows = []
    for name, qs in q_by_name.items():
        base = None
        for h in hz.HORIZONS:
            q = qs.get(h)
            if not q:
                continue
            end = (T + timedelta(days=7 * (int(h) + 1))).date().isoformat()
            actual = truth.get((name, end))
            if not (truth_settled(actual) and forecast_scoreable(q)):
                continue
            if base is None:
                base = baseline_quantiles(ds, name, as_of) or {}
            bq = base.get(h)
            if not bq:
                continue
            try:
                w = float(wis(q, actual).wis)
                bw = float(wis(bq, actual).wis)
            except Exception:
                continue
            if not (cell_scored(q, actual, bw) and bw > 0):
                continue
            rows.append({"location": name, "horizon": int(h), "wis": w,
                         "base_wis": bw, "rel": w / bw,
                         "national": name == nat, "truth": actual})
    return pd.DataFrame(rows, columns=["location", "horizon", "wis",
                                       "base_wis", "rel", "national",
                                       "truth"])


def summarize(cells: pd.DataFrame) -> dict:
    """relWIS as a ratio of sums over the groups (the national group
    excluded), plus the national group's own figure beside it."""
    def block(c):
        if c.empty:
            return {"cells": 0, "relwis": None}
        return {"cells": int(len(c)),
                "relwis": round(float(c.wis.sum() / c.base_wis.sum()), 3)}
    if cells.empty:
        return {**block(cells), "national": None}
    nat = cells[cells.national.astype(bool)]
    return {**block(cells[~cells.national.astype(bool)]),
            "national": block(nat) if len(nat) else None}


# --------------------------------------------------------------------- run

def _check_stop(workroot: Path) -> None:
    if (Path(workroot) / STOP).exists():
        raise Stopped("stopped by user")


def run(spec, ds, workroot: Path, *, phase=lambda msg: None,
        pf_state: str = "absent") -> tuple:
    """Run one dataset forecast into `workroot`: (outcome, pf failures).

    Writes results.json (the console's stored shape plus the dataset's
    record) and the export CSVs. `pf_state` is pipeline._pf_engine_state():
    the filter runs only when it is 'ready' and the dataset is eligible;
    'broken' raises. In a run of both models a raise in the filter's
    prepare, execute or collect is recorded (outcome "pf_error", each
    group in the returned failures) and the other model's file is still
    written; a run of the filter alone, or one whose other model forecasts
    no group, ends in that raise."""
    from app.core import knobs as K
    from app.core.engines import analogue as an_engine
    from app.core.engines import pf as pf_engine
    from app.core.floor import floor_quantiles, floor_samples
    from app.core.oracle import narrow_filter

    workroot = Path(workroot)
    extra = spec.extra or {}
    count = ds.kind == "count"
    modified = K.modified(spec)
    lam = K.value_of(extra, "output.floor_lam")
    fkw = {} if lam is None else {"lam": float(lam)}
    outcome = {"dataset": ds.name, "dataset_id": ds.id,
               "vintage_true": ds.vintage_true, "oracle": "none",
               "baseline": BASELINE, "baseline_rule": BASELINE_RULE}
    if modified:
        K.write_record(workroot / "knobs.json", spec)
        outcome["knobs"] = K.summary(K.record_of(spec), spec=spec)
    names = list(spec.locations)
    obs = observed(ds, spec.forecast_date, names,
                   drop_same_day=bool(getattr(spec, "drop_same_day", False)))
    # the data's own newest week, a same-day week the run drops included
    # (run_label.recorded_through; the hub run's is in its data_source)
    newest = run_label.series_through(observed(ds, spec.forecast_date, names),
                                      spec.forecast_date)
    if newest:
        outcome["file_through"] = newest
    fails: dict = {}
    pf_q: dict = {}
    # the filter's raise when it was contained (below), else None
    pf_exc = None
    # 1. the plain SIHRS filter: counts with a population, a ready engine
    if spec.engine in ("all", "pf"):
        if not ds.pf_eligible:
            outcome["pf_skipped"] = ("the dataset is not counts with a "
                                     "population (the filter needs both)")
        elif pf_state == "broken":
            msg = pf_engine.engine_missing_message()
            outcome["pf_engine_broken"] = msg
            raise RuntimeError(msg)
        elif pf_state != "ready":
            outcome["pf_skipped"] = "engine venv not installed (Tier A)"
        else:
            stage = "prepare"
            try:
                phase("materializing models (BNG network generation)")
                pf_engine.prepare(spec, workroot)
                phase(f"filtering {len(names)} group(s) × {spec.replicates} "
                      "replicate(s)")
                stage = "execute"
                status = pf_engine.execute(workroot)
                fails = {k: v for k, v in status.items() if v != "ok"}
                outcome["pf_cells"] = len(status)
                outcome["pf_failures"] = fails
                # fit origins moved back by unreported newest weeks, or
                # abstentions (prepare's notes; absent when none moved)
                notes = pf_engine.read_anchor_notes(workroot)
                if notes:
                    outcome["pf_anchor_notes"] = notes
                stage = "collect"
                samples = pf_engine.collect(workroot)
                rescale.keep(outcome, K.MEMBERS[0], samples)
                # a cell collect could not read (pf_status.json) is a
                # failed fit too: the run record names it with its reason
                fails.update({k: v for k, v in
                              pf_engine.collect_failures(workroot).items()
                              if k not in fails})
            except (Stopped, pf_engine.RunStopped):
                raise
            except Exception as e:
                # a raise in one of the filter's steps costs the filter's
                # file only, in a run of both models: it is recorded
                # (pf_error; each group or cell, with the step's reason,
                # in pf_failures, so the run ends "partial") and the run
                # goes on to the other model. A run of the filter alone
                # still ends in the error, and so does a run whose other
                # model forecasts no group (below). Stop always passes.
                if spec.engine != "all":
                    raise
                pf_exc = e
                samples = {}
                outcome["pf_error"] = (
                    f"{stage}: {str(e) or type(e).__name__}"[:300])
                fails.update({k: v for k, v in pf_engine.record_stage_failure(
                                  workroot, stage, e, names,
                                  tag_of=pf_engine.dataset_tag).items()
                              if k not in fails})
                outcome["pf_failures"] = fails
            samples = narrow_filter(samples, extra)[0]
            # the floor's rate reads the weeks the fits used (app/core/fitted)
            recent = fitted.filter_values(obs, spec.weeks_to_drop,
                                          workroot / "cells.json")
            samples = {n: floor_samples(s, n, spec.forecast_date,
                                        recent=recent.get(n, []),
                                        **fkw) if count else s
                       for n, s in samples.items()}
            pf_q = {n: quantiles_from_samples(s) for n, s in samples.items()}
            pf_q = {n: q for n, q in pf_q.items() if q}
    _check_stop(workroot)
    # 2. the Groundhog (instant)
    an_q: dict = {}
    # the missing-data rules (app/core/missing.py): the flagged weeks are
    # recorded only when a rule is on, as the console's run records them.
    # The Groundhog's zero-anchor rule: a dataset run has no Data issues
    # box, so without the knob in extra the engine reads abstain
    # (MS.ZERO_ANCHOR_LEGACY), what every dataset run did before the rule
    rules = bool(MS.rules_of(extra) or MS.zero_anchor_of(extra))
    gh_flags: list = []
    if spec.engine in ("all", "analogue"):
        phase("consulting the Groundhog")
        an_notes: dict = {}
        an_kw = {"notes": an_notes,
                 "stop": lambda: _check_stop(workroot)}
        if rules:
            an_kw["flags"] = gh_flags
        try:
            an_q = an_engine.run(spec, **an_kw)
        except (Stopped, pf_engine.RunStopped):
            raise
        except Exception as e:
            if pf_exc is None:
                raise
            # both models failed: the run ends in an error that names the
            # filter's step and reason first (the run record holds only
            # the error, cut at 300 characters by the worker, so the
            # filter's part is cut at 150 to leave room), then the other
            # model's
            raise RuntimeError(
                f"{outcome['pf_error'][:150]}; then the other model failed: "
                f"{str(e) or type(e).__name__}") from e
        if an_notes:
            outcome["analogue_anchor_notes"] = an_notes
        if count:
            an_q = {n: floor_quantiles(q, **fkw) for n, q in an_q.items()}
    if pf_exc is not None and not an_q:
        # the filter's file was lost and the other model forecasts no group
        # either: no file can be written, so the run ends in the filter's
        # own error, as it did before the filter was contained
        raise pf_exc
    if rules:
        try:
            pf_cells = json.loads(
                (workroot / "cells.json").read_text(encoding="utf-8"))
        except Exception:
            pf_cells = []
        outcome["data_flags"] = {"analogue": gh_flags,
                                 "pf": MS.cell_flags(pf_cells)}
    outcome["analogue_label"] = analogue_label(extra)
    members = {m: q for m, q in (("pf", pf_q), ("analogue", an_q))
               if spec.engine in ("all", m)}
    ran = {m for m in members
           if not (m == "pf" and ("pf_skipped" in outcome))}
    # a model whose step raised and was contained did not abstain: each of
    # its groups is named with the reason in pf_failures (and pf_error)
    failed = {K.MEMBERS[0]} if pf_exc is not None else set()
    outcome["abstained"] = {m: sorted(set(names) - set(members[m]))
                            for m in ran - failed
                            if set(names) - set(members[m])}
    # the newest week the forecasts use, beside the data's own newest
    # (run_label.fitted_through): the console's record of the same name
    fit, left_out = fitted.by_member(obs, spec.weeks_to_drop, outcome,
                                     scope=members)
    newest = max((run_label.series_through(
                      {n: rows for n, rows in fit[m].items()
                       if n in members[m]},
                      spec.forecast_date) for m in members), default="")
    if newest:
        outcome["data_through"] = newest
    _check_stop(workroot)
    # 3. exports: non-hub names, the dataset's own unit column
    phase("writing the export files")
    exports, errors = {}, {}
    for m in sorted(ran):
        q = members[m]
        if not q:
            continue
        mid = export_id(m, modified)
        try:
            rows = export_rows(q, ds, spec.forecast_date, integer=count)
            out: dict = {}
            exports[mid] = str(write_export(rows, mid, workroot,
                                            key_col(ds), dropped=out))
            if out:
                back = {str(k): n for n, k in source_keys(ds).items()}
                outcome.setdefault("export_dropped", {})[m] = {
                    back.get(k, k): why for k, why in out.items()}
        except Exception as e:
            errors[mid] = str(e)[:400]
    outcome["exports"] = exports
    if errors:
        outcome["export_errors"] = errors
    # 4. scoring against the in-house persistence baseline, when the
    # dataset holds weeks after the as-of
    scores, frames = {}, []
    try:
        truth = ds.truth()
        for m in sorted(ran):
            c = score(members[m], ds, spec.forecast_date, truth=truth)
            if not c.empty:
                c["model"] = m
                frames.append(c)
                scores[m] = summarize(c)
        if frames:
            pd.concat(frames, ignore_index=True).to_json(
                workroot / "scores_custom.json")
    except Exception as e:
        outcome["score_error"] = str(e)[:200]
    if scores:
        outcome["custom_scores"] = scores
    # 5. results.json: the stored convention every run artefact uses
    body = {
        "spec": spec.to_json(), "forecast_date": spec.forecast_date,
        "research": True,
        "dataset": {**ds.ref(), "vintage_true": ds.vintage_true,
                    "kind": ds.kind, "national_group": ds.national_group,
                    "key_col": key_col(ds), "target": target_name(ds)},
        "oracle": "none", "baseline": BASELINE,
        "baseline_rule": BASELINE_RULE,
        **({"knobs": outcome["knobs"]} if "knobs" in outcome else {}),
        "observed": obs,
        # the weeks of it each member left out of its fit (no key when none
        # was), as the console's run records them
        **({fitted.KEY: left_out} if left_out else {}),
        "params": {},
        "scores": scores,
        hz.CONVENTION_KEY: hz.STORED,
        "models": hz.models_to_stored({m: {n: five(q) for n, q in qd.items()}
                                       for m, qd in members.items()
                                       if m in ran}),
    }
    tmp = workroot / "results.json.tmp"
    tmp.write_text(json.dumps(body), encoding="utf-8")
    os.replace(tmp, workroot / "results.json")
    outcome["archived"] = "skipped: custom dataset (research)"
    return outcome, fails
