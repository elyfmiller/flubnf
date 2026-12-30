"""PRODUCTION: hub submission CSVs and their validation
(app/ui/pipeline._run_all, oracle provenance).

FluSight submission formatting + validation.

Hub facts (model-metadata/README.md):
  * model identity lives in the PATH (model-output/<team>-<model>/), never in
    a CSV column: one file per model_id per reference date;
  * a team may designate up to two models for the ensemble;
  * quantile targets: 'wk inc flu hosp' at 23 quantiles; the hub takes
    horizons -1..3 and this app writes 0..3 (-1, the week already reported,
    is optional and never scored: the output.horizon_minus1 knob adds it);
  * the optional 'wk flu hosp rate change' target (pmf over five
    categories, horizons 0..3; app.core.categorical) is added by the
    output.rate_change_pmf knob; both are off by default, and a default
    file is byte for byte the file written without them;
  * value precision: whole admissions, which FluSight requires from 2026-27
    (model-output/README.md; _hub_values);
  * every file is checked the way the hub checks it before it takes its
    name (app/core/hubcheck.py, the vendored tasks.json).
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from flubnf.tailcap import FLATTENED, has_width

#: optional hub outputs, off by default (the knobs output.horizon_minus1
#: and output.rate_change_pmf read their defaults here)
HORIZON_MINUS1 = False
RATE_CHANGE_PMF = False

#: the 'wk inc flu hosp' horizons written by default; -1 (the as-of week,
#: reference_date - 7) is added only by output.horizon_minus1
HORIZONS = (0, 1, 2, 3)
HORIZONS_WITH_MINUS1 = (-1, 0, 1, 2, 3)

#: the rate-trend target: its horizons are 0..3 (model-output/README.md
#: "horizon"; tasks.json also lists -1, a change from the baseline week to
#: itself, which the hub's scoring code never computes)
RATE_CHANGE_TARGET = "wk flu hosp rate change"
RATE_CHANGE_HORIZONS = (0, 1, 2, 3)
#: pmf values are written to this many decimals, summing to exactly 1
PMF_DECIMALS = 4

QUANTILES = (0.01, 0.025, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45,
             0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 0.975, 0.99)

#: Hub identity (model-metadata/<TEAM>-<abbr>.yml): directory, file and
#: metadata names are all built from these. A constant because
#: model-metadata/ is not packaged; app/tests/test_submit_join.py holds it
#: equal to the YAML. NAU_PyBNF is a new registration (2026-09-22) for the
#: two standalone models; the old LosAlamos_NAU cards stay on the hub.
TEAM_ABBR = "NAU_PyBNF"

#: internal member key -> hub model_abbr; two standalone, designated
#: submissions, nothing blended
MODEL_ABBR = {"pf": "OracleSIHRS", "analogue": "GroundHogCGR"}

#: the names of the registration above, as an install's record holds them
#: (app/core/install_ids.py): what every version before the record wrote
HUB_IDS = {"team": TEAM_ABBR, "models": MODEL_ABBR}

#: FluBNF's own team name: its export files' (own data, the filter without
#: the Oracle step, and every file of an install with no hub names of its
#: own), which no hub registers
OWN_TEAM = "FluBNF"
#: the filter without the Oracle step, as a member of a run's files
#: (file_member): it writes an export, never a hub-named file
PLAIN = "pf_filter"
PLAIN_ID = f"{OWN_TEAM}-SIHRS"
#: member -> its export's name
OWN_IDS = {**{m: f"{OWN_TEAM}-{name}" for m, name in zip(
    MODEL_ABBR, ("OracleSIHRS", "Groundhog"))}, PLAIN: PLAIN_ID}
#: ends an export's name when the run's model settings were changed: "-" is
#: not allowed in a hubverse model name (hubcheck's file_name)
MODIFIED_EXPORT = "_mod"

#: identities no longer produced; empty (the retired cards belong to the old
#: LosAlamos_NAU registration)
RETIRED_ABBR = ()

#: model-output directory names earlier versions of this app wrote, under
#: registrations since retired, -> the member that wrote them ("pf",
#: "analogue") or "blend" (the retired blend, which has no successor).
#: Read only, to present old run folders; nothing writes these names.
LEGACY_DIRS = {
    "NAU-PF-SIHRS": "pf", "NAU_FluBNF-SIHRS": "pf",
    "LosAlamos_NAU-SIHRS": "pf",
    "LosAlamos_NAU-GroundhogCGR": "analogue",
    "NAU-Ensemble": "blend", "NAU_FluBNF-ensemble": "blend",
    "LosAlamos_NAU-CModel_Flu": "blend",
}


def hub_model_id(model: str) -> str:
    """`<team>-<model>`: the hub's model identity, which is also the
    model-output directory name and the tail of every file name in it, by
    this install's own names (install_ids.read). An install with none has
    FluBNF's own (OWN_IDS), which only exports carry (exported)."""
    from app.core import install_ids
    if model not in MODEL_ABBR:
        raise ValueError(
            f"unregistered model {model!r}: hub identity comes from "
            f"model-metadata/, and the registered keys are "
            f"{sorted(MODEL_ABBR)}")
    ids = install_ids.read()
    return (f"{ids['team']}-{ids['models'][model]}" if ids
            else OWN_IDS[model])


def exported(member: str) -> bool:
    """Whether a member's file is an export, under FluBNF's own name and
    never in submission/: the filter without the Oracle step (PLAIN), and
    every member on an install with no hub names (install_ids.read)."""
    from app.core import install_ids
    return member == PLAIN or install_ids.read() is None


def file_member(model: str, outcome: dict) -> str:
    """The member one run's file for `model` (a MODEL_ABBR key) holds, from
    what the run recorded: the model itself; PLAIN for the filter of a run
    that asked for no Oracle step; "" when its filter's forecast may go
    under neither name (the step failed, or the record does not say). The
    one place that decides it: only a run that applied the step has a file
    under the Oracle SIHRS's hub name, -modified included."""
    from app.core.runs import oracle_applied
    if model != "pf":
        return model
    did = str((outcome or {}).get("oracle") or "")
    if oracle_applied(did):
        return model
    return PLAIN if did.startswith("none") else ""


def file_id(member: str, suffix: str = "") -> str:
    """The folder a member's file goes in, and the tail of its name:
    hub_model_id's with a modified run's `suffix` (knobs.MODIFIED_SUFFIX);
    for an export (exported), FluBNF's own, a hubverse name either way."""
    if exported(member):
        return OWN_IDS[member] + (MODIFIED_EXPORT if suffix else "")
    return hub_model_id(member) + str(suffix or "")


def hub_file_name(name: str) -> str:
    """The hub name of a <hub id>-modified file's name (a modified run's
    export, knobs.MODIFIED_SUFFIX): "<date>-<hub id>-modified.csv" ->
    "<date>-<hub id>.csv"; "" for any other name, a hub name included."""
    from app.core.knobs import MODIFIED_SUFFIX
    for k in MODEL_ABBR:
        mid = hub_model_id(k)
        tail = f"-{mid}{MODIFIED_SUFFIX}.csv"
        head = str(name)[:-len(tail)]
        if str(name).endswith(tail) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",
                                                     head):
            return f"{head}-{mid}.csv"
    return ""


def hub_reference_date(asof) -> pd.Timestamp:
    """THE FROZEN JOIN: hub reference_date = our as-of Saturday + 7 days.

    Every producer (row builders and the file name) calls this, so the two
    cannot disagree; the hub rejects a file whose name and `reference_date`
    differ."""
    return pd.Timestamp(asof) + pd.Timedelta(days=7)


def _hub_values(vals) -> list:
    """Whole admissions (the officials' precision since 2025), re-made
    monotone after rounding (a hub rule, not assumed); Python ints so the
    CSV writes '14', never '14.0'."""
    v = np.rint(np.asarray(vals, float))
    v = np.maximum.accumulate(v)
    return [int(x) for x in v]


def _rounded_flat(raw, whole) -> bool:
    """Whether quantiles, lowest level first, had width (tailcap.has_width)
    before they were rounded to `whole` and are one value since."""
    return whole[0] == whole[-1] and has_width(raw)


def _key(h: int) -> str:
    """The canonical in-memory key of hub horizon h: "0".."3", and the
    anchor block (horizons.ORIGIN, the as-of week) for -1."""
    from app.core.horizons import ORIGIN
    return ORIGIN if int(h) == -1 else str(int(h))


def quantile_rows(samples: dict, location_fips: str, asof: str,
                  horizons=HORIZONS) -> list:
    """FluSight rows for one location from horizon->samples arrays.

    Hub horizon 0..3 carries our canonical "0".."3"; the anchor under
    ORIGIN (the as-of week) is submitted only as horizon -1, when
    `horizons` includes it (output.horizon_minus1). Callers pass the AS-OF
    date; the reference comes from hub_reference_date."""
    ref = hub_reference_date(asof)
    reference_date = str(ref.date())
    rows = []
    for h in horizons:
        s = np.asarray(samples.get(_key(h), []), float)
        s = s[np.isfinite(s)]
        if not s.size:
            continue
        target_end = ref + pd.Timedelta(weeks=h)
        raw = np.quantile(s, QUANTILES)
        whole = _hub_values(raw)
        mark = {FLATTENED: True} if _rounded_flat(raw, whole) else {}
        for q, v in zip(QUANTILES, whole):
            rows.append({**_quantile_row(reference_date, h, target_end,
                                         location_fips, q, v), **mark})
    return rows


def _quantile_row(reference_date: str, h, target_end, location_fips: str,
                  level, value) -> dict:
    """One hub quantile row (column order is the hub's)."""
    return {
        "reference_date": reference_date,
        "target": "wk inc flu hosp",
        "horizon": h,
        "target_end_date": str(target_end.date()),
        "location": location_fips,
        "output_type": "quantile",
        "output_type_id": level,
        "value": value,
    }


def _level_report(levels: list) -> str:
    """How a quantile set differs from the hub's 23, in words."""
    have, want = set(levels), set(QUANTILES)
    bits = []
    missing = [q for q in QUANTILES if q not in have]
    if missing:
        shown = ", ".join(str(q) for q in missing[:6])
        bits.append(f"{len(missing)} missing ({shown}"
                    + (", ..." if len(missing) > 6 else "") + ")")
    extra = sorted(x for x in have if x not in want)
    if extra:
        bits.append("not hub levels: "
                    + ", ".join(str(x) for x in extra[:6]))
    if len(levels) != len(have):
        bits.append("levels repeated")
    return "; ".join(bits) or "levels out of order"


def validate(df: pd.DataFrame, key_col: str = "location") -> list:
    """Gate before anything leaves the machine. Returns list of defects.

    Enforces all 23 levels per (location, horizon) (hub tasks.json requires
    them; rows_from_quantiles emits only what it is given), monotone,
    non-negative, and not zero-width (such cells once carried 49% of WIS).
    Horizons are optional in the hub schema, so a missing one is fine.
    `key_col` names the unit column: 'location' for the hub, or a custom
    dataset's own ('target_group' for a grouped-CSV export).
    """
    file_level, by_unit = validate_split(df, key_col)
    return file_level + [m for ms in by_unit.values() for m in ms]


def validate_split(df: pd.DataFrame, key_col: str = "location") -> tuple:
    """validate's defects split by where they sit: (file-level defects,
    {unit: [defects confined to that unit's rows]}), both in validate's
    order and words."""
    file_level, blocks = _block_defects(df, key_col)
    by_unit: dict = {}
    for (loc, _h), problems in blocks.items():
        by_unit.setdefault(loc, []).extend(problems)
    return file_level, by_unit


def _block_defects(df: pd.DataFrame, key_col: str = "location",
                   flat: dict | None = None) -> tuple:
    """(file-level defects, {(unit, horizon): [defects]}). A block of one
    value above 0 is a defect; with `flat` given (the hub writer's, whose
    values are rounded) one whose rows all carry FLATTENED is not, and
    `flat` receives {(unit, horizon): value} for it and for every block of
    zeros."""
    if df.empty:
        return ["submission is empty"], {}
    q = df[df.output_type == "quantile"].copy()
    if q.empty:
        return ["submission carries no quantile rows"], {}
    try:
        # numeric levels: a string column would sort lexicographically
        q["_level"] = [round(float(x), 4) for x in q.output_type_id]
    except (TypeError, ValueError):
        return ["quantile rows carry a non-numeric output_type_id"], {}
    out: dict = {}
    for (loc, h), g in q.groupby([key_col, "horizon"]):
        problems = []
        g = g.sort_values("_level")
        levels = list(g["_level"])
        v = g.value.to_numpy()
        if levels != list(QUANTILES):
            problems.append(f"{loc} h={h}: incomplete quantile set, "
                            f"{len(levels)} of {len(QUANTILES)} levels "
                            f"({_level_report(levels)})")
        if (np.diff(v) < 0).any():
            problems.append(f"{loc} h={h}: quantiles not monotone")
        if (v < 0).any():
            problems.append(f"{loc} h={h}: negative quantile value")
        if v[0] == v[-1]:
            kept = (flat is not None and FLATTENED in g.columns
                    and g[FLATTENED].eq(True).all())
            if v[0] > 0 and not kept:
                problems.append(f"{loc} h={h}: degenerate (zero-width) "
                                "distribution")
            elif flat is not None:
                flat[(loc, h)] = v[0]
        if problems:
            out[(loc, h)] = problems
    return [], out


def flat_note(by_h: dict) -> str:
    """{horizon: value} for one location's blocks that hold one value, in
    words: "horizon 0 is 2 at every quantile; horizons 2 and 3 are 0 at
    every quantile"."""
    at: dict = {}
    for h in sorted(by_h, key=int):
        at.setdefault(int(by_h[h]), []).append(str(int(h)))
    bits = []
    for v, hs in at.items():
        who = (f"horizon {hs[0]} is" if len(hs) == 1 else
               f"horizons {', '.join(hs[:-1])} and {hs[-1]} are")
        bits.append(f"{who} {v:,} at every quantile")
    return "; ".join(bits)


def _optional_rows_of(df: pd.DataFrame, kind: str) -> pd.Series:
    """The rows of one optional kind (OPTIONAL_KINDS) in a file's frame."""
    if kind == "horizon -1":
        return pd.to_numeric(df["horizon"], errors="coerce") == -1
    return df["output_type"].astype(str) == "pmf"


#: the rows a file may carry beside the quantiles of horizons 0 to 3: a
#: defect in them costs them, never the location's required rows
OPTIONAL_KINDS = ("rate change", "horizon -1")


def _reason(problems: list, strip: str = "") -> str:
    """One location's defects as a short reason for the run record."""
    out = []
    for m in problems[:3]:
        m = str(m)
        if strip and m.startswith(strip + " "):
            m = m[len(strip) + 1:]
        out.append(m)
    more = len(problems) - len(out)
    return "; ".join(out) + (f"; and {more} more" if more > 0 else "")


def write_submission(all_rows: Iterable[dict], model: str, asof: str,
                     out_dir: Path, suffix: str = "",
                     dropped: dict | None = None,
                     partial: dict | None = None,
                     flat: dict | None = None,
                     cut: dict | None = None) -> Path:
    """One hub-format CSV per model (identity is the PATH, rule above).

    `model` is a MODEL_ABBR key (never a free-text name), or PLAIN for the
    filter without the Oracle step; an export (exported) goes under FluBNF's
    own name (OWN_IDS, MODIFIED_EXPORT for a `suffix`); `asof` is the
    as-of the rows were built from. A name/`reference_date` mismatch is
    fatal here, before the hub rejects it. `suffix` (knobs.MODIFIED_SUFFIX
    for a run with modified model settings) makes the directory and file
    a NON-hub name, so such a file's name can never pass for the
    registered model's. Its contents pass the same checks as a hub-named
    file's (_hub_gate skips only the name checks), and Output checks them
    again under the hub name (hub_file_name; hubcheck.summary's
    `as_name`).

    Partial files: a defect confined to one location's rows (validate's
    per-location defects, or a hub check that fails on that location's
    rows alone) drops that location; the file is written with the rest
    and checked again. `dropped`, when given, receives location code ->
    reason for each one. A file-level defect (name, folder, columns,
    reference date, mixed dates, a non-Saturday date) or no valid location
    left still refuses the whole file. A file with no defect is written
    exactly as before.

    `partial`, when given, receives location code -> reason for each
    location the written file holds without one of the 'wk inc flu hosp'
    horizons 0..3 (missing_horizons); the file is written as it is.

    One value at every quantile: a block above 0 is a defect, as above,
    unless its rows say that only the rounding, the historical ceiling or
    the upper-tail cap flattened it (tailcap.FLATTENED). That one stays, and
    `flat`, when given, receives location code -> flat_note for it and for a
    block of zeros.

    Optional rows (horizon -1, rate change): a defect in them drops them
    for that location and keeps its horizons 0..3; `cut`, when given,
    receives location code -> {kind: reason} for each."""
    df = pd.DataFrame(list(all_rows))
    flats: dict = {}
    less: dict = {}
    file_level, blocks = _block_defects(df, flat=flats)
    df = df.drop(columns=FLATTENED, errors="ignore")
    by_loc: dict = {}
    for (loc, h), problems in blocks.items():
        if h == -1:
            less.setdefault(str(loc), {})["horizon -1"] = _reason(
                problems, f"{loc} h={h}:")
        else:
            by_loc.setdefault(loc, []).extend(problems)
    if file_level or (by_loc and set(by_loc) >= set(df["location"])):
        problems = file_level + [m for ms in by_loc.values() for m in ms]
        raise ValueError("submission failed validation:\n  " +
                         "\n  ".join(problems[:10]))
    if "reference_date" not in df.columns:
        raise ValueError("submission rows carry no reference_date column; "
                         "the file name could not be checked against them")
    model_id = file_id(model, suffix)
    hub_named = not suffix and not exported(model)
    ref = str(hub_reference_date(asof).date())
    in_rows = sorted({str(v) for v in df["reference_date"]})
    if in_rows != [ref]:
        raise ValueError(
            "submission file name and reference_date column disagree: the "
            f"file would be named for {ref} (as-of {asof} + 7 days) while "
            f"the rows carry {', '.join(in_rows)}. Both must come from one "
            "as-of; build the rows and write the file with the same value.")
    gone: dict = {}
    if by_loc:
        gone.update({str(loc): _reason(ms, str(loc))
                     for loc, ms in by_loc.items()})
        df = df[~df["location"].isin(list(by_loc))]
    df = _without_optional(df, less)
    if df.empty:
        raise ValueError("submission failed validation:\n  " + "\n  ".join(
            m for ms in blocks.values() for m in ms[:10]))
    d = Path(out_dir) / model_id
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{ref}-{model_id}.csv"
    # atomic: every CSV here is listed as submittable, so never a truncated one
    tmp = p.with_name(p.name + ".tmp")
    try:
        # LF on every platform (pandas defaults to os.linesep): the hub's
        # files are LF, and a Windows lab machine writes the same bytes
        df.to_csv(tmp, index=False, lineterminator="\n")
        bad_locs, bad_opt = _hub_gate(tmp, p.name, d.name,
                                      hub_named=hub_named)
        if bad_locs or bad_opt:
            # drop the locations the hub's checks fault on their own, and
            # the optional rows that alone fail them, then write the rest
            # and check the whole file again
            gone.update(bad_locs)
            for loc, kinds in bad_opt.items():
                less.setdefault(loc, {}).update(kinds)
            df = _without_optional(
                df[~df["location"].astype(str).isin(list(bad_locs))], bad_opt)
            if df.empty:
                raise ValueError(
                    "submission failed the hub's checks "
                    "(app/core/hubcheck.py): no valid location left:\n  "
                    + "\n  ".join(f"{k}: {v}" for k, v in
                                   list(bad_locs.items())[:10]))
            df.to_csv(tmp, index=False, lineterminator="\n")
            _hub_gate(tmp, p.name, d.name, hub_named=hub_named,
                      split=False)
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)
    if dropped is not None:
        dropped.update(gone)
    if partial is not None:
        partial.update(missing_horizons(df))
    left = set(df["location"].astype(str))
    if cut is not None:
        cut.update({loc: k for loc, k in less.items() if loc in left})
    if flat is not None:
        by: dict = {}
        for (loc, h), v in flats.items():
            if str(loc) in left and not (int(h) == -1 and "horizon -1"
                                         in less.get(str(loc), {})):
                by.setdefault(str(loc), {})[h] = v
        flat.update({loc: flat_note(hs) for loc, hs in by.items()})
    return p


def _without_optional(df: pd.DataFrame, cut: dict) -> pd.DataFrame:
    """`df` without the optional rows `cut` names ({location code: {kind:
    reason}}); `df` itself when it names none."""
    if not cut:
        return df
    code = df["location"].astype(str)
    gone = pd.Series(False, index=df.index)
    for kind in OPTIONAL_KINDS:
        locs = [loc for loc, k in cut.items() if kind in k]
        if locs:
            gone |= code.isin(locs) & _optional_rows_of(df, kind)
    return df[~gone]


def missing_horizons(df: pd.DataFrame) -> dict:
    """{location code: reason} for each location whose 'wk inc flu hosp'
    quantile rows lack one of the horizons 0..3 (HORIZONS; -1 is optional
    and never scored). Horizons are optional in the hub schema, so such a
    file passes the checks; the run records it (submission_partial)."""
    if df.empty or "location" not in df.columns:
        return {}
    q = df[(df["output_type"] == "quantile")
           & (df["target"] == "wk inc flu hosp")]
    have = {}
    for loc, h in zip(q["location"].astype(str), q["horizon"]):
        try:
            have.setdefault(loc, set()).add(int(h))
        except (TypeError, ValueError):
            continue
    out = {}
    for loc in sorted({str(x) for x in df["location"]}):
        miss = [h for h in HORIZONS if h not in have.get(loc, set())]
        if miss:
            word = "horizon" if len(miss) == 1 else "horizons"
            out[loc] = (f"no forecast for {word} "
                        + ", ".join(str(h) for h in miss))
    return out


#: hub checks whose failure is the whole file's (its name, its folder, its
#: columns, its reference date): never cured by dropping a location
FILE_CHECKS = ("file_name", "file_location", "colnames", "match_round_id")


def _hub_gate(tmp: Path, name: str, dir_name: str, hub_named: bool,
              split: bool = True) -> tuple:
    """The written bytes, checked the way the hub checks them
    (app/core/hubcheck.py, rules from the vendored tasks.json). A
    file-level defect (FILE_CHECKS) is fatal before the file takes its
    name. An off-season reference date is not a defect (replays of summer
    weeks are records, not submissions); a <hub id>-modified file skips
    the name checks, since its name is deliberately not a hub name.

    Any other defect is traced to the locations whose rows fail on their
    own; with `split` those are returned for the writer to drop: ({location:
    reason}, {location: {optional kind: reason}}), the second for the
    locations whose rows pass without those optional rows. A defect no
    single location carries is fatal."""
    from app.core import hubcheck
    frame = hubcheck.read_text_frame(tmp)
    res = hubcheck.check_frame(frame, name if hub_named else None,
                               dir_name if hub_named else None)
    bad = hubcheck.failures(res)
    if not bad:
        return {}, {}

    def _refuse(lines):
        raise ValueError("submission failed the hub's checks "
                         "(app/core/hubcheck.py):\n  "
                         + "\n  ".join(lines[:10]))
    if not split or any(res[c] for c in FILE_CHECKS) \
            or "location" not in frame.columns:
        _refuse(bad)
    per_loc: dict = {}
    per_opt: dict = {}
    pops = hubcheck._safe_populations()

    def _bad(g) -> list:
        return hubcheck.failures(hubcheck.check_frame(
            g.reset_index(drop=True), None, None, populations=pops))
    for loc, g in frame.groupby("location", sort=False):
        lb = _bad(g)
        if not lb:
            continue
        # the fewest optional rows whose leaving clears it, if any
        has = [k for k in OPTIONAL_KINDS if _optional_rows_of(g, k).any()]
        for kinds in [(k,) for k in has] + ([tuple(has)] if len(has) > 1 else []):
            # (each kind's own defects: with the others' rows left out)
            why = {k: _reason(_bad(_without_optional(g, {str(loc): {
                       o: "" for o in kinds if o != k}})) or lb)
                   for k in kinds}
            rest = _without_optional(g, {str(loc): why})
            if len(rest) and not _bad(rest):
                per_opt[str(loc)] = why
                break
        else:
            per_loc[str(loc)] = _reason(lb)
    if not per_loc and not per_opt:
        _refuse(bad)            # no single location carries the defect
    if set(per_loc) >= set(frame["location"].astype(str)):
        _refuse(bad)            # zero valid locations
    return per_loc, per_opt


def rows_from_quantiles(qs: dict, location_fips: str, asof: str,
                        horizons=HORIZONS) -> list:
    """FluSight rows from horizon -> {level: value} (quantile-native members).
    Same frozen join as quantile_rows, from the same hub_reference_date;
    horizon -1 is read from the ORIGIN key when `horizons` includes it.

    Emits only the levels given; `validate` refuses a partial set at the writer."""
    ref = hub_reference_date(asof)
    reference_date = str(ref.date())
    rows = []
    for h in horizons:
        q = qs.get(_key(h))
        if not q:
            continue
        target_end = ref + pd.Timedelta(weeks=h)
        levels = [l for l in QUANTILES if float(l) in q]
        raw = [q[float(l)] for l in levels]
        whole = _hub_values(raw)
        mark = ({FLATTENED: True} if raw and _rounded_flat(raw, whole)
                else {})
        for level, v in zip(levels, whole):
            rows.append({**_quantile_row(reference_date, h, target_end,
                                         location_fips, level, v), **mark})
    return rows


def pmf_values(probs: dict, cats) -> list:
    """Probabilities for `cats`, in that order, as text to PMF_DECIMALS
    places, summing to exactly 1: each rounded to whole units of
    10**-PMF_DECIMALS, the remainder of the rounding (a unit or two) given
    to the most likely category. Refuses what is not a distribution."""
    p = np.array([float(probs.get(c, 0.0)) for c in cats])
    if (not np.isfinite(p).all() or (p < -1e-9).any()
            or abs(p.sum() - 1.0) > 1e-6):
        raise ValueError("rate-change probabilities are not a distribution: "
                         f"{dict(zip(cats, p.tolist()))}")
    unit = 10 ** PMF_DECIMALS
    n = np.rint(np.clip(p, 0.0, 1.0) * unit).astype(int)
    n[int(np.argmax(p))] += unit - int(n.sum())
    return [str(int(x) / unit) for x in n]


def rate_change_rows(probs_by_h: dict, location_fips: str, asof: str) -> list:
    """'wk flu hosp rate change' pmf rows for one location from hub horizon
    -> {category: probability} (app.core.categorical). Horizons outside
    RATE_CHANGE_HORIZONS and empty entries are skipped. The values are
    text ("0.1234"), so the file's whole-number admissions stay whole."""
    from app.core.categorical import CATS
    ref = hub_reference_date(asof)
    reference_date = str(ref.date())
    rows = []
    for h in RATE_CHANGE_HORIZONS:
        probs = probs_by_h.get(h) or probs_by_h.get(str(h))
        if not probs:
            continue
        target_end = ref + pd.Timedelta(weeks=h)
        for cat, v in zip(CATS, pmf_values(probs, CATS)):
            rows.append({
                "reference_date": reference_date,
                "target": RATE_CHANGE_TARGET,
                "horizon": h,
                "target_end_date": str(target_end.date()),
                "location": location_fips,
                "output_type": "pmf",
                "output_type_id": cat,
                "value": v,
            })
    return rows
