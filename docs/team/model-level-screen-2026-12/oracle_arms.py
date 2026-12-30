"""The level screen's Oracle arms (PREREG.txt) on the weight screen's kept
filter samples, no refit.

    oracle_arms.py <weight_out> <out> [--seasons s1,s2] [--weeks d1,d2]

<weight_out> is the weight screen's run folder
(%USERPROFILE%\\flubnf-model-research\\oracle-weight-screen-2026-11\\run),
read only: filter/<season>/<asof>/ holds each week's kept filter samples,
step arguments and floor inputs, replay/<season>/ the stored member, and
arms/<season>/<asof>.json.gz the weight screen's own capped quantiles.

An arm for one week is the weight screen's build, unchanged (its arms.py
and score.py, imported from docs/team/model-oracle-weight-screen-2026-11):
app.core.oracle.apply_week on the kept samples with w 0.25 and narrowing
0.7 in the run's knob record, plus the arm's stage knobs; the replay's own
output floor; the hub rows (horizons 0 to 3) and the live cap
(flubnf.tailcap, shrink, 10x the larger of the last week and the three-week
mean). O sets no stage knob: the live Oracle.

Before any arm of a week is kept, two identity checks: O's floored samples
equal the stored member exactly, and O's capped quantiles equal the weight
screen's stored w0.25-k0.7 quantiles exactly. And every stage arm carries
a stage draw record for every state. A week that fails stops the build.
Before the first week: each arm's knobs parse, as the console checks
them, to exactly the arm's knobs, and flubnf is imported from this
repository. Reads no truth.

Writes <out>/oracle/arms/<season>/<asof>.json.gz ({arm: quantiles}) and
<out>/oracle/draws/<season>/<asof>.json.gz ({arm: {location: the stage
draw's record}}); a week with both files is skipped on a rerun.
<out>/oracle/code.json holds the code commit the weeks were built on; a
rerun on another commit, or on a tree that differs from its commit, stops.
"""
from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEIGHT = HERE.parent / "model-oracle-weight-screen-2026-11"
SEASONS = ("2023-24", "2024-25", "2025-26")
W, K = 0.25, 0.7
ARMS = {
    "O": {},
    "S05": {"oracle.stage_sd": 0.5},
    "S1": {"oracle.stage_sd": 1.0},
    "B05": {"oracle.stage_sd": 0.5, "oracle.stage_side": "below"},
    "B1": {"oracle.stage_sd": 1.0, "oracle.stage_side": "below"},
}
WEIGHT_COMPARATOR = "w0.25-k0.7"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# the weight screen's score.py puts its own folder on sys.path and imports
# its arms.py as `arms`; this folder has no arms.py
SC = _load("weight_score", WEIGHT / "score.py")
AR = sys.modules["arms"]


def code_state() -> dict:
    """The repository's commit and whether its tree differs from it."""
    repo = HERE.parents[2]
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--",
                            "app", "flubnf", str(HERE)],
                           capture_output=True, text=True).stdout.strip()
    return {"commit": sha or "unknown", "dirty": bool(dirty)}


def checks(out: Path) -> None:
    """Before any week: the knobs, the import, the code commit."""
    import flubnf
    from app.core import knobs as KN
    repo = HERE.parents[2].resolve()
    if Path(flubnf.__file__).resolve().parents[1] != repo:
        sys.exit(f"flubnf is imported from {flubnf.__file__}, not {repo}")
    for arm, knobs in ARMS.items():
        nd = KN.non_default(KN.parse(dict(knobs), engine="pf"))
        if nd != knobs:
            sys.exit(f"{arm}: the knobs parse to {nd}, not {knobs}")
    cs, fp = code_state(), out / "oracle" / "code.json"
    if fp.is_file():
        was = json.loads(fp.read_text(encoding="utf-8"))
        if was != cs:
            sys.exit(f"{fp} says {was}; the code now is {cs}: use a fresh folder")
    else:
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps(cs) + "\n", encoding="utf-8")
    print(f"code {cs['commit'][:8]}{' +dirty' if cs['dirty'] else ''}; knobs checked", flush=True)


def arm_extra(base_extra: dict, knobs: dict) -> dict:
    from app.core import knobs as KN
    e = AR.arm_extra(base_extra, W, K)
    rec = dict(e[KN.RECORD_KEY])
    rec.update(knobs)
    e[KN.RECORD_KEY] = rec
    return e


def member(inp: dict, asof: str, knobs: dict, scratch: Path) -> tuple:
    """(location -> floored samples, location -> the stage draw's record)."""
    from app.core import oracle as OM
    from app.core.floor import floor_samples
    a = inp["args"]
    m, prov = OM.apply_week(inp["raw"], asof, scratch, extra=arm_extra(a["extra"], knobs),
                            weeks_to_drop=int(a["weeks_to_drop"] or 0),
                            drop_same_day=bool(a["drop_same_day"]))
    floored = {loc: floor_samples(s, loc, asof, recent=inp["recent"].get(loc, []))
               for loc, s in m.items()}
    draws = {loc: e.get("stage_draw") for loc, e in prov["locations"].items()
             if e.get("stage_draw") is not None}
    return floored, draws


def week(wout: Path, out: Path, season: str, asof: str, n2f: dict) -> None:
    from app.core import retro_store as RS
    from flubnf import tailcap as TC
    fa = out / "oracle" / "arms" / season / f"{asof}.json.gz"
    fd = out / "oracle" / "draws" / season / f"{asof}.json.gz"
    if fa.is_file() and fd.is_file():
        print(f"{season} {asof}: done before, skipped", flush=True)
        return
    t0 = time.time()
    inp = AR.kept(wout, season, asof)
    obs = SC.obs_by_fips(asof)
    lims = {f: TC.limit_for(SC.CAP_N, v, level=SC.CAP_LEVEL) for f, v in obs.items()}
    stored = RS.read_week_samples(wout / "replay" / season, asof)["pf"]
    with gzip.open(wout / "arms" / season / f"{asof}.json.gz", "rt", encoding="utf-8") as fh:
        weight_q = json.load(fh)[WEIGHT_COMPARATOR]
    res, draws = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for arm, knobs in ARMS.items():
            floored, d = member(inp, asof, knobs, Path(tmp) / arm)
            q = SC.capped_q(floored, asof, n2f, lims)
            if arm == "O":
                ok, worst, n = AR.same(floored, stored)
                if not ok:
                    sys.exit(f"{season} {asof}: O differs from the stored member "
                             f"(max |diff| {worst:.3g}); stopped")
                if json.loads(json.dumps(q)) != weight_q:
                    sys.exit(f"{season} {asof}: O's capped quantiles differ from the "
                             f"weight screen's {WEIGHT_COMPARATOR}; stopped")
                states = set(floored)
            elif set(d) != states:
                sys.exit(f"{season} {asof}: {arm} has stage draw records for "
                         f"{len(d)} locations, not the {len(states)} states; stopped")
            res[arm], draws[arm] = q, d
    for fp, obj in ((fa, res), (fd, draws)):
        fp.parent.mkdir(parents=True, exist_ok=True)
        tmpf = fp.with_name(fp.name + ".tmp")
        with gzip.open(tmpf, "wt", encoding="utf-8") as fh:
            json.dump(obj, fh)
        tmpf.replace(fp)
    fb = sum(1 for arm in ARMS if arm != "O" for r in draws[arm].values()
             for h in ("adm", "aux") if isinstance(r.get(h), dict) and r[h]["fallback"])
    same = [arm for arm in ARMS if arm != "O" and res[arm] == res["O"]]
    print(f"{season} {asof}: O identical to the stored member and the weight screen; "
          f"{len(res)} arms; fallbacks {fb}; equal to O: {same or 'none'}; "
          f"{time.time() - t0:.0f} s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("weight_out")
    ap.add_argument("out")
    ap.add_argument("--seasons", default=",".join(SEASONS))
    ap.add_argument("--weeks", default="")
    a = ap.parse_args()
    from app.core.oracle import name_to_fips
    wout, out = Path(a.weight_out), Path(a.out)
    checks(out)
    n2f = name_to_fips()
    weeks = {w for w in a.weeks.split(",") if w}
    for season in [s for s in a.seasons.split(",") if s]:
        for asof in SC.weeks_of(wout, season):
            if weeks and asof not in weeks:
                continue
            week(wout, out, season, asof, n2f)


if __name__ == "__main__":
    main()
