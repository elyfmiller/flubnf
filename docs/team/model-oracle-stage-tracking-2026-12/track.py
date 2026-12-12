"""Tracks the Oracle's stage weight round by round beside the shipped
member, and scores the rounds as the truth comes in (docs/team/model.md,
Decided 2026-12-05). Three arms, each on the round's own kept filter
samples, no refit: the shipped Oracle (O, the round's own settings), and
S05 and S1, the level screen's stage weight (oracle.stage_sd 0.5 and 1,
two-sided). S05 and S1 are never sent; nothing here changes a round's
files.

    track.py <out_root>

FLUBNF_HUB names a hub checkout at cdcepi main (track.ps1 moves it there).
<out_root>/inbox/<any name>/ holds one round's console run folder, copied
from the laptop. Only these files are read:

    results.json         the run's spec and the observed weeks it used
    pf_filter.json.gz    the filter's own forecasting sample, before the step
    observed/<file>      the observed file the run read (its pinned copy)
    cells.json           the fit cells (per-location trimmed weeks), if any
    oracle.json          the step's record (its donor bank label)
    submission/NAU_PyBNF-OracleSIHRS*/<R>-NAU_PyBNF-OracleSIHRS*.csv
                         the Oracle file the run wrote

For each inbox round not yet made:

1. The arms: app.core.oracle.apply_week on the kept samples with the run's
   spec (O), or the same with the arm's stage knob added to its knob
   record, on the run's observed file and cells.json; then the output
   floor, the hub rows and the run's own output stage (output.tail_hist,
   then output.tail_cap with its level and mode), as app/ui/pipeline.py
   applies them.
2. The identity check: O's rows against the Oracle file the run wrote,
   every row, and O's donor bank label against oracle.json's. A round
   whose O differs is not kept: its reason goes to
   <out_root>/refused/<folder>.json, and later runs skip that folder until
   the record is deleted.
3. Writes <out_root>/rounds/<R>/forecasts.csv.gz (arm, location, horizon,
   level, uncapped, value), draws.json.gz (the stage draw's record per arm
   and state) and meta.json.

Then the scores: every cell whose target week the hub's target data holds,
by app.core.groundhog.score_week (the record's cell rule, against
FluSight-baseline), for O, S05, S1 and FluSight-ensemble, on the cells all
four have. States and DC are pooled (not the US, not Puerto Rico); the US
is shown alone. <out_root>/cells.csv.gz and table.md are remade on every
run.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
#: S05 and S1 are two-sided whatever side the run itself used (None takes
#: a knob out of the run's record: its shipped value, both sides)
ARMS = {"O": {}, "S05": {"oracle.stage_sd": 0.5, "oracle.stage_side": None},
        "S1": {"oracle.stage_sd": 1.0, "oracle.stage_side": None}}
ORACLE_ID = "NAU_PyBNF-OracleSIHRS"
NOT_POOLED = ("US", "72")
SOURCES = list(ARMS) + ["ensemble"]
TARGET = "wk inc flu hosp"


def _git(path, *args) -> str:
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True,
                          text=True).stdout.strip()


def _commit(path, *paths) -> str:
    dirty = _git(path, "status", "--porcelain", "--untracked-files=no", "--", *paths)
    return _git(path, "rev-parse", "--short=8", "HEAD") + ("+dirty" if dirty else "")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_knobs() -> None:
    """Each stage arm's knobs parse, as the console checks them, to exactly
    themselves, and flubnf is this repository's."""
    import flubnf
    from app.core import knobs as KN
    if Path(flubnf.__file__).resolve().parents[1] != REPO.resolve():
        sys.exit(f"flubnf is imported from {flubnf.__file__}, not {REPO}")
    for arm, kn in ARMS.items():
        want = {k: v for k, v in kn.items() if v is not None}
        nd = KN.non_default(KN.parse(dict(want), engine="pf"))
        if nd != want:
            sys.exit(f"{arm}: the knobs parse to {nd}, not {want}")


# --- one round's inputs --------------------------------------------------------

def _results(folder: Path):
    """(results.json, the run's RunSpec), or (None, None)."""
    from app.core.runs import RunSpec
    res_p = folder / "results.json"
    if not res_p.is_file():
        return None, None
    res = json.loads(res_p.read_text(encoding="utf-8"))
    sj = res.get("spec")
    sd = json.loads(sj) if isinstance(sj, str) else dict(sj)
    return res, RunSpec(**{k: v for k, v in sd.items() if k in RunSpec.__dataclass_fields__})


def read_round(folder: Path) -> dict:
    """A copied run folder's inputs, or {"refused": reason}."""
    from app.core import retro_store as RS
    res, spec = _results(folder)
    if res is None:
        return {"refused": "no results.json"}
    fp = folder / "pf_filter.json.gz"
    if not fp.is_file():
        return {"refused": "no pf_filter.json.gz (the run kept no filter samples)"}
    observed = sorted(p for p in (folder / "observed").glob("*") if p.is_file()) \
        if (folder / "observed").is_dir() else []
    if len(observed) != 1:
        return {"refused": f"observed/ holds {len(observed)} files, not one"}
    subs = sorted((folder / "submission").glob(f"{ORACLE_ID}*/*-{ORACLE_ID}*.csv"))
    if len(subs) != 1:
        return {"refused": f"{len(subs)} Oracle files under submission/, not one"}
    kept = RS.read_samples(fp)
    if str(kept.get("asof")) not in ("None", str(spec.forecast_date)):
        return {"refused": f"pf_filter.json.gz is for {kept.get('asof')}, "
                           f"the run for {spec.forecast_date}"}
    prov = folder / "oracle.json"
    bank = (json.loads(prov.read_text(encoding="utf-8")).get("bank") or {}).get("label") \
        if prov.is_file() else None
    cells = folder / "cells.json"
    return {"spec": spec, "asof": str(spec.forecast_date), "raw": kept["pf_filter"],
            "obs": res.get("observed") or {}, "observed": observed[0],
            "cells": cells if cells.is_file() else None, "bank": bank,
            "submission": subs[0], "filter_file": fp}


def arm_extra(extra: dict, knobs: dict) -> dict:
    """The run's extra with the arm's knobs in its knob record; a knob
    given as None is taken out (the shipped value)."""
    from app.core import knobs as KN
    e = copy.deepcopy(extra or {})
    if knobs:
        rec = dict(e.get(KN.RECORD_KEY) or {})
        for k, v in knobs.items():
            if v is None:
                rec.pop(k, None)
            else:
                rec[k] = v
        e[KN.RECORD_KEY] = rec
    return e


def run_stage(spec) -> tuple:
    """(width, side) of the stage weight the run itself used; width 0 when
    the run is the shipped Oracle."""
    from app.core import knobs as KN
    sd = float(KN.value_of(spec.extra, "oracle.stage_sd") or 0.0)
    side = str(KN.value_of(spec.extra, "oracle.stage_side") or "both")
    return sd, side


def round_key(R: str, sd: float, side: str) -> str:
    """The record's folder for one run: the round's date for a run as
    shipped; the date and the run's own stage setting for a run that used
    the stage weight (2026-12-19-S1: sd 1, both sides; -B for one side), so
    a round run both ways keeps both."""
    if not sd:
        return R
    return f"{R}-{'S' if side == 'both' else 'B'}{format(sd, 'g').replace('.', '')}"


def arms_for(sd: float) -> dict:
    """The arms rebuilt from one run's samples: O (the run as it was made),
    S05 and S1; a run that used the stage weight adds O0, the shipped
    Oracle (no stage weight) from the same samples."""
    return dict(ARMS) if not sd else {**ARMS, "O0": {"oracle.stage_sd": None,
                                                    "oracle.stage_side": None}}


def _hist_series(inp: dict) -> dict:
    """Every state's whole history at the run's vintage, as app/ui/pipeline.py
    builds it for output.tail_hist."""
    spec, asof = inp["spec"], inp["asof"]
    t = pd.read_csv(inp["observed"], dtype={"location": str})
    t = t[t["date"].astype(str).str[:10] <= asof].copy()
    t["location"] = t["location"].str.zfill(2)
    if getattr(spec, "drop_same_day", False):
        t = t[t["date"].astype(str).str[:10] != asof]
    return {f: [(str(r.date)[:10], float(r.value)) for r in g.sort_values("date").itertuples()
                if np.isfinite(r.value)]
            for f, g in t.groupby("location") if f != "US"}


def output_stage(floored: dict, inp: dict) -> tuple:
    """(hub rows before the output stage, after it), as app/ui/pipeline.py
    makes the Oracle's file (the optional rows refused in build_arms)."""
    from app.core import knobs as KN
    from app.core.submit import quantile_rows
    from flubnf import tailcap as TC
    from flubnf.settings import load_locations
    extra, asof, obs = inp["spec"].extra, inp["asof"], inp["obs"]
    locs = load_locations()
    n2f = dict(zip(locs.location_name, locs.location.str.zfill(2)))
    rows = [r for loc, s in floored.items() for r in quantile_rows(s, n2f[loc], asof)]
    raw = copy.deepcopy(rows)
    recent = {loc: [v for _, v in obs.get(loc, [])] for loc in floored}
    hist_q = KN.value_of(extra, "output.tail_hist")
    if hist_q:
        hs = _hist_series(inp)
        if hs:
            ratios = TC.history_ratios(hs, asof, level=float(hist_q))
            hl = {n2f[loc]: TC.history_limits(ratios, TC.recent_level(recent[loc]))
                  for loc in floored if loc in n2f}
            rows, _ = TC.clip_rows_by_horizon(rows, hl)
    cap_n = KN.value_of(extra, "output.tail_cap")
    if cap_n:
        level = str(KN.value_of(extra, "output.tail_level") or TC.LEVEL_PRODUCTION)
        lv = TC.member_levels(level)["pf"]
        lim = {n2f[loc]: TC.limit_for(float(cap_n), recent[loc], level=lv)
               for loc in floored if loc in n2f}
        mode = KN.value_of(extra, "output.tail_mode") or TC.MODE_PRODUCTION
        rows, _ = TC.cap_rows(rows, lim, mode=str(mode))
    return raw, rows


def build_arms(inp: dict, arms: dict | None = None) -> dict:
    """{arm: {"raw": rows, "rows": rows, "draws": {location: record},
    "bank": label}}, for `arms` (default ARMS)."""
    from app.core import knobs as KN
    from app.core import oracle as OM
    from app.core.floor import floor_samples
    spec, asof = inp["spec"], inp["asof"]
    for key in ("output.horizon_minus1", "output.rate_change_pmf"):
        if KN.optional_output(spec, key):
            raise ValueError(f"the run asked for {key}; its rows are not rebuilt here")
    lam = KN.value_of(spec.extra, "output.floor_lam")
    fkw = {} if lam is None else {"lam": float(lam)}
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for arm, kn in (ARMS if arms is None else arms).items():
            scratch = Path(tmp) / arm
            scratch.mkdir()
            if inp["cells"] is not None:
                shutil.copyfile(inp["cells"], scratch / "cells.json")
            m, prov = OM.apply_week(inp["raw"], asof, scratch,
                                    extra=arm_extra(spec.extra, kn),
                                    weeks_to_drop=int(spec.weeks_to_drop or 0),
                                    drop_same_day=bool(spec.drop_same_day),
                                    vintage=inp["observed"])
            floored = {loc: floor_samples(s, loc, asof,
                                          recent=[v for _, v in inp["obs"].get(loc, [])], **fkw)
                       for loc, s in m.items()}
            raw, rows = output_stage(floored, inp)
            draws = {loc: e.get("stage_draw") for loc, e in prov["locations"].items()
                     if e.get("stage_draw") is not None}
            out[arm] = {"raw": raw, "rows": rows, "draws": draws,
                        "bank": prov["bank"]["label"]}
    return out


def _frame(rows: list) -> pd.DataFrame:
    d = pd.DataFrame(rows)
    d = d[(d.target == TARGET) & (d.output_type == "quantile")].copy()
    return pd.DataFrame({"location": d.location.astype(str), "horizon": d.horizon.astype(int),
                         "level": d.output_type_id.astype(float), "value": d.value.astype(float)})


def identity(arms: dict, inp: dict) -> dict:
    """O's rows against the run's own Oracle file, every row it holds."""
    sub = pd.read_csv(inp["submission"], dtype={"location": str, "output_type_id": str})
    sub = sub[(sub.target == TARGET) & (sub.output_type == "quantile")].copy()
    sub["level"] = sub.output_type_id.astype(float)
    sub = sub[["location", "horizon", "level", "value"]]
    mine = _frame(arms["O"]["rows"])
    m = sub.merge(mine, on=["location", "horizon", "level"], how="left", suffixes=("_sub", ""))
    diff = (m.value_sub - m.value).abs()
    r = {"rows": int(len(m)), "missing": int(m.value.isna().sum()),
         "differing": int((diff > 0).sum()), "max_abs_diff": float(diff.max()) if len(m) else 0.0,
         "locations_in_file": int(sub.location.nunique()),
         "locations_rebuilt": int(mine.location.nunique()),
         "horizons_in_file": sorted(int(h) for h in sub.horizon.unique()),
         "bank_run": inp["bank"], "bank_rebuilt": arms["O"]["bank"]}
    r["passed"] = bool(r["rows"] > 0 and r["missing"] == 0 and r["differing"] == 0
                       and (inp["bank"] is None or inp["bank"] == arms["O"]["bank"]))
    return r


def make_round(folder: Path, out: Path) -> str | None:
    """The arms for one copied run folder; the round's reference date, or
    None when refused."""
    from app.core.submit import hub_reference_date
    t0 = time.time()
    res, spec = _results(folder)
    if spec is not None:
        R = str(hub_reference_date(spec.forecast_date).date())
        key = round_key(R, *run_stage(spec))
        mp = out / "rounds" / key / "meta.json"
        if mp.is_file():
            made = json.loads(mp.read_text(encoding="utf-8")).get("source_folder")
            if made != folder.name:
                _duplicate(folder, out, key, made)
            return key
    inp = read_round(folder)
    if "refused" in inp:
        _refuse(out, folder.name, inp["refused"])
        return None
    R = str(hub_reference_date(inp["asof"]).date())
    sd, side = run_stage(inp["spec"])
    key = round_key(R, sd, side)
    try:
        arms = build_arms(inp, arms_for(sd))
    except ValueError as e:
        _refuse(out, folder.name, str(e))
        return None
    ident = identity(arms, inp)
    if not ident["passed"]:
        _refuse(out, folder.name, "O does not rebuild the run's Oracle file", ident)
        return None
    rows = []
    for arm, a in arms.items():
        raw, cap = _frame(a["raw"]), _frame(a["rows"])
        j = raw.merge(cap, on=["location", "horizon", "level"], suffixes=("_raw", ""))
        for r in j.itertuples(index=False):
            rows.append({"arm": arm, "location": r.location, "horizon": r.horizon,
                         "level": r.level, "uncapped": r.value_raw, "value": r.value})
    d = out / "rounds" / key
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(d / "forecasts.csv.gz", index=False,
                             compression={"method": "gzip", "mtime": 0})
    # every arm that drew by stage (O too, when the run itself used it)
    staged = {arm: a["draws"] for arm, a in arms.items() if a["draws"]}
    with gzip.GzipFile(d / "draws.json.gz", "wb", mtime=0) as fh:
        fh.write(json.dumps(staged, sort_keys=True).encode("utf-8"))
    from app.core import knobs as KN
    fb = {arm: sum(1 for r in dr.values() for h in ("adm", "aux")
                   if isinstance(r.get(h), dict) and r[h]["fallback"])
          for arm, dr in staged.items()}
    last = {str(loc): (v[-1][1] if v else None) for loc, v in inp["obs"].items()}
    meta = {"round": R, "key": key, "asof": inp["asof"], "source_folder": folder.name,
            "run_stage_sd": sd, "run_stage_side": side,
            "filter_sha256": _sha(inp["filter_file"]),
            "observed_file": inp["observed"].name, "observed_sha256": _sha(inp["observed"]),
            "submission_file": inp["submission"].name,
            "run_knobs": KN.record_of(inp["spec"]), "arms": arms_for(sd),
            "identity": ident, "stage_fallbacks": fb, "last_count": last,
            "code_commit": _commit(REPO, "app", "flubnf", str(HERE)),
            "seconds": round(time.time() - t0, 1),
            "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (d / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(f"round {key}: made from {folder.name}; O identical to the run's file "
          f"({ident['rows']:,} rows); fallbacks {fb}; {meta['seconds']:.0f} s", flush=True)
    return key


def _duplicate(folder: Path, out: Path, key: str, made: str) -> None:
    """A second folder for a round and stage setting already made: its own
    O is rebuilt and checked against its own Oracle file (refused when it
    differs), and it is recorded in duplicates/, not scored: the record keeps
    the first folder by name. Once per folder."""
    rec = out / "duplicates" / f"{folder.name}.json"
    if rec.is_file():
        return
    inp = read_round(folder)
    if "refused" in inp:
        _refuse(out, folder.name, inp["refused"])
        return
    try:
        ident = identity(build_arms(inp, {"O": {}}), inp)
    except ValueError as e:
        _refuse(out, folder.name, str(e))
        return
    if not ident["passed"]:
        _refuse(out, folder.name, "O does not rebuild the run's Oracle file", ident)
        return
    rec.parent.mkdir(parents=True, exist_ok=True)
    rec.write_text(json.dumps({"folder": folder.name, "round": key, "kept": made,
                               "submission_file": inp["submission"].name,
                               "submission_sha256": _sha(inp["submission"]),
                               "identity": ident}, indent=1) + "\n", encoding="utf-8")
    print(f"{folder.name}: round {key} was made from {made}; this folder (the same "
          f"round and stage setting) rebuilds its own file exactly and is recorded in "
          f"duplicates/, not scored", flush=True)


def _refuse(out: Path, name: str, why: str, detail: dict | None = None) -> None:
    p = out / "refused" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"folder": name, "reason": why, "detail": detail,
                             "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
                            indent=1) + "\n", encoding="utf-8")
    print(f"{name}: refused: {why}" + (f" {detail}" if detail else ""), flush=True)


# --- the scores ----------------------------------------------------------------

def _q(df: pd.DataFrame, f2n: dict) -> dict:
    q: dict = {}
    for r in df.itertuples(index=False):
        if r.location in f2n and 0 <= int(r.horizon) <= 3:
            q.setdefault(f2n[r.location], {}).setdefault(str(int(r.horizon)), {})[float(r.level)] = float(r.value)
    return q


def _hub_file(hub: Path, model: str, R: str):
    p = hub / "model-output" / model / f"{R}-{model}.csv"
    if not p.is_file():
        return None
    d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
    d = d[(d.target == TARGET) & (d.output_type == "quantile")].copy()
    d["level"] = d.output_type_id.astype(float)
    return d


def summarise(out: Path, hub: Path) -> None:
    from app.core import groundhog as gh, scoring
    n2f = gh._name2fips()
    f2n = {f: n for n, f in n2f.items()}
    truth = scoring.load_truth()[0]
    target = hub / "target-data/target-hospital-admissions.csv"
    newest = str(pd.read_csv(target, usecols=["date"])["date"].astype(str).str[:10].max())
    cells, fc, ident = [], [], []
    keys = sorted(p.name for p in (out / "rounds").glob("*") if (p / "meta.json").is_file()) \
        if (out / "rounds").is_dir() else []
    metas = {k: json.loads((out / "rounds" / k / "meta.json").read_text(encoding="utf-8"))
             for k in keys}
    by_round: dict = {}
    for k in keys:
        by_round.setdefault(metas[k]["round"], []).append(k)
    # the run each round's pooled scores read: the shipped run's folder,
    # else the stage run's (its O0 is the shipped Oracle from its samples)
    primary = {R: next((k for k in ks if not metas[k].get("run_stage_sd")), ks[0])
               for R, ks in by_round.items()}
    for k in keys:
        d, meta = out / "rounds" / k, metas[k]
        R = meta["round"]
        F = pd.read_csv(d / "forecasts.csv.gz", dtype={"location": str})
        last = {n2f.get(x, x): v for x, v in meta["last_count"].items()}
        h3 = F[(F.horizon == 3) & (F.level == 0.5)]
        for arm, g in h3.groupby("arm"):
            g = g.set_index("location").value
            st = g[~g.index.isin(NOT_POOLED)]
            lv = pd.Series(last, dtype=float).reindex(st.index)
            fc.append({"round": k, "arm": arm, "us_h3": g.get("US"),
                       "us_x": (g.get("US") / last["US"]) if g.get("US") and last.get("US") else None,
                       "state_x_median": float((st / lv).median())})
        i = meta["identity"]
        ident.append({"round": k, "rows": i["rows"], "differing": i["differing"] + i["missing"],
                      "horizons": " ".join(map(str, i["horizons_in_file"])),
                      "fallbacks": ", ".join(f"{a} {n}" for a, n in meta["stage_fallbacks"].items())})
        srcs = {arm: _q(F[F.arm == arm], f2n) for arm in sorted(F.arm.unique())}
        ens = _hub_file(hub, "FluSight-ensemble", R)
        if ens is not None:
            srcs["ensemble"] = _q(ens, f2n)
        for name, q in srcs.items():
            c = gh.score_week(q, meta["asof"], n2f, truth)[0]
            if c.empty:
                continue
            c = c[["fips", "horizon", "wis", "base_wis"]].copy()
            c["source"], c["round"], c["run"] = name, R, k
            cells.append(c)
    C = pd.concat(cells, ignore_index=True) if cells else pd.DataFrame(
        columns=["fips", "horizon", "wis", "base_wis", "source", "round", "run"])
    C["fips"] = C.fips.astype(str)
    C.to_csv(out / "cells.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    # the pooled view: one run per round, its sources under the shipped names
    parts = []
    for R, k in primary.items():
        p = C[C.run == k]
        if metas[k].get("run_stage_sd"):
            p = p[p.source != "O"].replace({"source": {"O0": "O"}})
        parts.append(p)
    P = pd.concat(parts, ignore_index=True) if parts else C.iloc[:0]
    stage_runs = [k for k in keys if metas[k].get("run_stage_sd")]
    (out / "table.md").write_text(_table(P, pd.DataFrame(fc), pd.DataFrame(ident), truth,
                                         newest, _commit(hub),
                                         _stage_rows(C, stage_runs, metas, primary)),
                                  encoding="utf-8")


def _stage_rows(C: pd.DataFrame, stage_runs: list, metas: dict, primary: dict) -> list:
    """For each run made with the stage weight, relWIS by horizon of the
    file it made (O), the shipped Oracle from its own samples (O0), the
    round's shipped run's O when there is one, and the ensemble, on the
    cells all of them have; states and DC pooled."""
    out = []
    st = C[~C.fips.isin(NOT_POOLED)]
    for k in stage_runs:
        R = metas[k]["round"]
        mine = st[(st.run == k) & st.source.isin(("O", "O0", "ensemble"))]
        mine = mine.replace({"source": {"O": "file"}})
        ship = primary.get(R)
        other = (st[(st.run == ship) & (st.source == "O")].replace({"source": {"O": "shipped run"}})
                 if ship and ship != k else st.iloc[:0])
        D = pd.concat([mine, other], ignore_index=True)
        srcs = ["file", "O0"] + (["shipped run"] if not other.empty else []) + ["ensemble"]
        for h, g in D.groupby("horizon"):
            r = _rel(g, srcs)
            if r:
                out.append({"run": k, "horizon": int(h), "cells": r["cells"],
                            **{s: r.get(s) for s in srcs}})
        r = _rel(D, srcs)
        if r:
            out.append({"run": k, "horizon": "all", "cells": r["cells"],
                        **{s: r.get(s) for s in srcs}})
    return out


def _rel(df: pd.DataFrame, sources: list | None = None) -> dict:
    """relWIS per source on the cells every source (default SOURCES) has."""
    sources = SOURCES if sources is None else sources
    df = df[df.source.isin(sources)]
    have = df.groupby(["round", "fips", "horizon"]).source.nunique()
    full = have[have == len(sources)].index
    k = df.set_index(["round", "fips", "horizon"])
    k = k[k.index.isin(full)]
    if k.empty:
        return {}
    g = k.groupby("source")
    return {"cells": int(len(full)), **(g.wis.sum() / g.base_wis.sum()).to_dict()}


def _f(x, fmt):
    return "" if x is None or x != x else format(x, fmt)


def _table(C, FC, ID, truth, newest, hub_commit, stage=()) -> str:
    L = ["# The Oracle's stage weight, round by round", "",
         f"Truth: hub {hub_commit}, target data to {newest} (the newest week is a "
         "first report and usually rises when it is revised). relWIS is against "
         "FluSight-baseline, on the cells all of O, S05, S1 and FluSight-ensemble "
         "have; states and DC pooled. O is the shipped Oracle (no stage weight) "
         "from the round's run; S05 and S1 are rebuilt from the same filter "
         "samples. A round run twice, as shipped and with the stage weight, is "
         "pooled from the shipped run; a round run only with the stage weight, "
         "from that run, with O rebuilt from its samples (O0). A folder named "
         "<round>-S1 is a run made with oracle.stage_sd 1 on both sides.", "",
         "## Each round's forecast, on its own data", "",
         "| round | arm | US h3 median | x the last count | states' median h3 x |",
         "|---|---|---|---|---|"]
    for r in FC.itertuples(index=False):
        us_x = _f(r.us_x, ".2f")
        L.append(f"| {r.round} | {r.arm} | {_f(r.us_h3, ',.0f')} | {us_x + 'x' if us_x else ''} | "
                 f"{_f(r.state_x_median, '.2f')}x |")
    L += ["", "## O against the round's own Oracle file", ""]
    if ID.empty:
        L.append("No round yet.")
    else:
        L += ["| round | rows | rows differing | horizons in the file | stage fallbacks |",
              "|---|---|---|---|---|"]
        for r in ID.itertuples(index=False):
            L.append(f"| {r.round} | {r.rows:,} | {r.differing} | {r.horizons} | {r.fallbacks} |")
    L += ["", "## Scores so far", ""]
    st = C[~C.fips.isin(NOT_POOLED)]
    if st.empty:
        L.append("No target week has its truth yet.")
    else:
        L += ["| round | horizon | target week | cells | O | S05 | S1 | ensemble |",
              "|---|---|---|---|---|---|---|---|"]
        for (R, h), g in st.groupby(["round", "horizon"]):
            r = _rel(g)
            if not r:
                continue
            tw = str((pd.Timestamp(R) + pd.Timedelta(weeks=int(h))).date())
            L.append(f"| {R} | {h} | {tw} | {r['cells']} | "
                     + " | ".join(f"{r.get(x, float('nan')):.3f}" for x in SOURCES) + " |")
        for label, part in (("h2-h3", st[st.horizon >= 2]), ("all", st)):
            r = _rel(part)
            if r:
                L.append(f"| pooled | {label} | | {r['cells']} | "
                         + " | ".join(f"{r.get(x, float('nan')):.3f}" for x in SOURCES) + " |")
    us = C[C.fips == "US"]
    if not us.empty:
        L += ["", "## The US", "", "| round | horizon | truth | O WIS | S05 WIS | S1 WIS | ensemble WIS |",
              "|---|---|---|---|---|---|---|"]
        for (R, h), g in us.groupby(["round", "horizon"]):
            w = g.set_index("source").wis
            t = truth.get(("US", pd.Timestamp(R) + pd.Timedelta(weeks=int(h))))
            L.append(f"| {R} | {h} | {_f(t, ',.0f')} | " + " | ".join(
                f"{w[x]:,.0f}" if x in w else "" for x in SOURCES) + " |")
    if stage:
        L += ["", "## Runs made with the stage weight", "",
              "file: the Oracle file the run made; O0: the shipped Oracle from the same "
              "filter samples; shipped run: the O of the round's run as shipped "
              "(its own filter fit). relWIS on the cells all of them have; states "
              "and DC pooled.", "",
              "| run | horizon | cells | file | O0 | shipped run | ensemble |",
              "|---|---|---|---|---|---|---|"]
        for r in stage:
            L.append(f"| {r['run']} | {r['horizon']} | {r['cells']} | "
                     + " | ".join(_f(r.get(s), ".3f")
                                  for s in ("file", "O0", "shipped run", "ensemble")) + " |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_root")
    a = ap.parse_args()
    out = Path(a.out_root)
    hub = Path(os.environ["FLUBNF_HUB"])
    check_knobs()
    inbox = out / "inbox"
    for folder in sorted(p for p in inbox.iterdir() if p.is_dir()) if inbox.is_dir() else []:
        if (out / "refused" / f"{folder.name}.json").is_file():
            print(f"{folder.name}: refused before; delete its refused/ record to try again",
                  flush=True)
            continue
        make_round(folder, out)
    summarise(out, hub)
    print((out / "table.md").read_text(encoding="utf-8"), flush=True)


if __name__ == "__main__":
    main()
