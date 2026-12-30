"""OPS: what the upper-tail cap does to a stored replay's scores.

A replay cannot run with the cap: the cap acts on the rows of a submission
file, and a replay writes none (app.core.knobs.NOT_IN_RETRO). This script
takes a stored season's forecasts, turns each into the file's rows (whole
admissions), applies the cap to them as a run does (flubnf.tailcap.cap_rows,
the limit read from the weeks the member had at that as-of) and scores both
sets of rows under FluSight's cell rule. It writes nothing into the season's
folder: it prints a table, and with --cells a CSV where you name one.

    python scripts/capped_scores.py replay <season folder> [--cap 10]
        [--mode shrink|clip] [--level mean|last|larger|larger_groundhog]
        [--floor 0] [--cells <out.csv>]

Three figures per model, on the same cells: "as replayed", the stored
forecasts scored now; "in whole admissions", the same rounded as a file is;
and "capped", those rows after the cap. What the cap does is the step from the
second to the third: rounding alone moves the coverage of small counts. The
figure the season's scores.json holds is printed too where it differs, as it
does once the truth has been revised since the season was scored.

In a replay with the Oracle step, the filter's line is the filter inside that
replay. A replay run without the step floors its samples instead of its
quantiles, so its figures are its own.

The method is checked on runs that did write files. For each run folder,

    python scripts/capped_scores.py runs <run folder> [...]

applies the run's own cap to the forecast its report kept from before the
cap, and compares the result with the file the run wrote, value by value and
by score. A report keeps one model's forecast from before the cap (the
Oracle SIHRS, or the Groundhog in a run of it alone), to four decimals: a
value kept as 387.5 may have been a hair less or more. A location that differs
is let through only when one such reading of its halves gives the whole
location's file.

Exit status 0; 1 when a run's file is not reproduced; 2 on a bad call, or when
no run given could be checked.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import floor, missing, report_grid, retro, scoring  # noqa: E402
from app.core import data as core_data  # noqa: E402
from app.core import retro_store as store  # noqa: E402
from app.core import submit  # noqa: E402
from app.core.report_season import names_for_root  # noqa: E402
from app.core.us_national import pooled_frame  # noqa: E402
from flubnf import tailcap  # noqa: E402
from flubnf.settings import load_locations  # noqa: E402

FORMS = ("replayed", "whole", "capped")
#: how far a value of four decimals can be from the one it was rounded from
KEPT_TO = 5e-5
#: more halves than this at one location are not tried both ways
HALVES_MAX = 10


def capped_rows(q_by_loc: dict, asof: str, names: dict, weeks: dict, cap: dict, level: str) -> tuple:
    """(rows, capped rows) of one model's forecasts {location: {horizon:
    {level: value}}} at `asof`. `weeks` {location: [value, ...]}, the
    reported weeks the model had, oldest first; `cap` {"n", "mode",
    "floor"}; `level` what the limit multiplies (tailcap.LEVELS)."""
    rows, limits = [], {}
    for loc, by_h in q_by_loc.items():
        fips = names.get(loc)
        if not fips:
            continue
        rows += submit.rows_from_quantiles({str(h): {float(k): float(v) for k, v in q.items()}
                                            for h, q in by_h.items()}, fips, asof)
        limits[fips] = tailcap.limit_for(cap["n"], weeks.get(loc) or (), level=level)
    out, _ = tailcap.cap_rows(rows, limits, mode=cap["mode"], floor=cap["floor"])
    return rows, out


def figures(df) -> str:
    """One frame's pooled relative WIS (plain and log) and coverage."""
    m = scoring.pooled_metrics(pooled_frame(df))
    if m["rel"] is None:
        return "no scored cell"
    log = "none" if m["log_rel"] is None else f"{m['log_rel']:.4f}"
    cov = "none" if not m["cov"] else " / ".join(f"{m['cov'][k]:.3f}" for k in ("50", "80", "95"))
    return f"relWIS {m['rel']:.4f}  log {log}  50/80/95% covers {cov}"


# ---------------------------------------------------------------- a season
def week_quantiles(root: Path, asof: str) -> dict:
    """One stored week's forecasts as the season page scores them
    (retro_store.week_member_quantiles), without writing the week's
    quantiles file when it is missing or old."""
    wd = root / "weeks" / asof
    q = store.read_week_quantiles(wd)
    if q is not None and (store.FILTER_MEMBER in q or "pf" not in q or store._lean(wd)
                          or not store.filter_quantiles(wd)):
        return q
    return store.member_quantiles(store.read_week_samples(root, asof), wd)


def had(root: Path, asof: str, meta: dict, locations) -> dict:
    """{"pf"|"analogue": {location: [value, ...]}}: the reported weeks each
    model had at `asof`, from the week's vintage, less the newest where the
    replay left it out (its record's settings; pruning drops the week's own
    manifest) and the weeks a missing-data rule set aside."""
    same_day = bool((meta.get("settings") or {}).get("drop_same_day"))
    aside = missing.aside_weeks({"data_flags": (meta.get("data_flags") or {}).get(asof)})
    path = core_data.vintage_path(asof)
    return {m: floor.recent_observed(path, locations, asof, drop_same_day=same_day, left_out=aside.get(m))
            for m in ("pf", "analogue")}


def score_replay(root: Path, cap: dict) -> pd.DataFrame:
    """The scored cells of every stored week: scoring's columns, with
    model, asof and form (FORMS)."""
    truth, names = scoring.load_truth()
    meta, levels, frames = retro.read_meta(root), tailcap.member_levels(cap["level"]), []
    for fp in store.season_week_files(root):
        asof = fp.parent.name
        members = {m: q for m, q in week_quantiles(root, asof).items() if m in retro.SCORED_MEMBERS}
        weeks = had(root, asof, meta, sorted(set().union(*members.values()) & set(names)))
        for m, q in members.items():
            side = "analogue" if m == "analogue" else "pf"
            rows, out = capped_rows(q, asof, names, weeks[side], cap, levels[side])
            for form, df in (("replayed", scoring.score_quantiles(q, asof, names, truth)),
                             ("whole", scoring.score_rows(rows, asof, names, truth)),
                             ("capped", scoring.score_rows(out, asof, names, truth))):
                if len(df):
                    frames.append(df.assign(model=m, asof=asof, form=form))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def replay(root: Path, cap: dict, cells: Path | None) -> int:
    if not (root / "weeks").is_dir():
        print(f"{root} holds no stored weeks", file=sys.stderr)
        return 2
    df = score_replay(root, cap)
    if df.empty:
        print(f"{root}: no cell can be scored yet")
        return 0
    least = f", exponent at least {cap['floor']:g}" if cap["floor"] else ""
    print(f"{root}\ncap {cap['n']:g} times the level ({cap['level']}), {cap['mode']}{least}")
    names, page = names_for_root(root), store.scores_frame(root)
    for m in retro.SCORED_MEMBERS:
        one = df[df["model"] == m]
        if one.empty:
            continue
        p = pooled_frame(one[one["form"] == "whole"])
        print(f"\n{names.get(m, m)}: {one['asof'].nunique()} weeks, {one['asof'].min()} to {one['asof'].max()}, "
              f"{len(p)} cells (the national row left out)")
        if page is not None and "model" in page.columns:
            had_page, now = page[page["model"] == m], one[one["form"] == "replayed"]
            if len(had_page) and figures(had_page) != figures(now):
                print(f"  {'in scores.json':20s} {figures(had_page)}  ({len(pooled_frame(had_page))} cells)")
        for form, words in zip(FORMS, ("as replayed", "in whole admissions", "capped")):
            print(f"  {words:20s} {figures(one[one['form'] == form])}")
        r, a, b = (pooled_frame(one[one["form"] == f]).set_index(["asof", "fips", "horizon"])["wis"]
                   for f in FORMS)
        if not set(r.index) == set(a.index) == set(b.index):
            print(f"  not on the same cells ({len(r)}, {len(a)} and {len(b)}): the figures above do not compare")
        moved = (a - b.reindex(a.index))[lambda d: d != 0]
        print(f"  the cap moved the score of {len(moved)} cells: better at {int((moved > 0).sum())}, "
              f"worse at {int((moved < 0).sum())}")
    if cells:
        df.to_csv(cells, index=False)
        print(f"\ncells: {cells}")
    return 0


# ------------------------------------------------- the check on runs' files
def run_forecast(folder: Path) -> tuple:
    """(model, as-of, {location: {horizon: {level: value}}}, {location:
    [value, ...]}) from the report a run kept: the model's forecast from
    before the ceiling and the cap, and the weeks it had."""
    bundle = json.loads((folder / "report_inputs.json").read_text(encoding="utf-8"))
    table = load_locations()
    name = dict(zip(table.abbreviation, table.location_name))
    details = bundle.get("details") or {}
    model = next((d.get("model") for d in details.values() if d.get("model")), "pf")
    q, weeks = {}, {}
    for key, d in details.items():
        fan = d.get("fan") or {}
        times = fan.get("forecast_times") or []
        if times and key in name:
            q[name[key]] = {str(h): fan["quantiles"][t] for h, t in enumerate(times)}
    for p in (bundle.get("grid") or {}).get("panels") or []:
        left = set((p.get("left_out") or {}).get(model) or ())
        weeks[name.get(p.get("key"))] = [float(v) for d, v in p.get("observed") or []
                                         if v is not None and str(d)[:10] not in left]
    return model, str(bundle.get("asof"))[:10], q, weeks


def written(folder: Path, model: str) -> tuple:
    """(the newest file the run wrote for `model`, its quantile rows)."""
    hub = f"{submit.TEAM_ABBR}-{submit.MODEL_ABBR[model]}"
    files = sorted((f for d in (folder / "submission").glob("*") if d.name == hub or d.name.startswith(hub + "-")
                    for f in d.glob("*.csv")), key=lambda f: f.stat().st_mtime)
    if not files:
        return None, []
    with open(files[-1], newline="", encoding="utf-8") as fh:
        return files[-1], [r for r in csv.DictReader(fh)
                           if r["output_type"] == "quantile" and r["target"] == tailcap.TARGET]


def _value_of(rows) -> dict:
    return {(str(r["location"]), int(r["horizon"]), float(r["output_type_id"])): float(r["value"]) for r in rows}


def rounding_explains(by_h: dict, loc: str, asof: str, names: dict, weeks: dict, cap: dict, level: str,
                      file_values: dict) -> bool:
    """Whether one location's file comes out when each value its report
    holds as exactly a half is read a hair under or over it."""
    halves = [(h, k) for h, one in by_h.items() for k, v in one.items() if float(v) % 1 == 0.5]
    if not halves or len(halves) > HALVES_MAX:
        return False
    for hairs in itertools.product((-KEPT_TO, KEPT_TO), repeat=len(halves)):
        read = {h: dict(one) for h, one in by_h.items()}
        for (h, k), d in zip(halves, hairs):
            read[h][k] = float(read[h][k]) + d
        if _value_of(capped_rows({loc: read}, asof, names, weeks, cap, level)[1]) == file_values:
            return True
    return False


def check_run(folder: Path, truth, names) -> tuple:
    """(line, whether the file is reproduced, or None when it cannot be)."""
    try:
        model, asof, q, weeks = run_forecast(folder)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return f"{folder.name}: its report's inputs cannot be read ({type(e).__name__})", None
    file, theirs = written(folder, model)
    if not theirs or not q:
        return f"{folder.name}: no file of {model} beside a kept forecast", None
    from app.core.knobs import read_record
    rec = read_record(folder)
    if float(rec.get("output.tail_hist") or 0) > 0:
        return f"{folder.name}: used the historical ceiling, which this script does not apply", None
    if any(int(r["horizon"]) < 0 for r in theirs):
        return f"{folder.name}: capped its horizon -1 rows too, which its report does not keep", None
    own = report_grid.cap_settings(folder)
    cap = {"n": own["n"] if own else 0.0, "mode": own["mode"] if own else tailcap.MODE_PRODUCTION,
           "floor": float(rec.get("output.tail_floor") or 0) if own else 0.0}
    level = own["levels"][model] if own else tailcap.LEVEL_PRODUCTION
    rows, out = capped_rows(q, asof, names, weeks, cap, level)
    mine, file_values = _value_of(out), _value_of(theirs)
    off = sorted({k for k in (*mine, *file_values) if mine.get(k) != file_values.get(k)})
    fine = {names[loc] for loc, by_h in q.items() if names.get(loc) in {k[0] for k in off}
            and rounding_explains(by_h, loc, asof, names, weeks, cap, level,
                                  {k: v for k, v in file_values.items() if k[0] == names[loc]})}
    near = [k for k in off if k[0] in fine]
    rel = [scoring.pooled_relwis(scoring.score_rows(r, asof, names, truth)) for r in (rows, out, theirs)]
    figs = ("  ".join(f"{w} {r['relwis']:.3f}" for w, r in zip(("before the cap", "capped here", "the file"), rel))
            + f" ({rel[2]['cells']} cells)" if all(rel) else "no settled week yet")
    words = f"cap {cap['n']:g} on {level}, {cap['mode']}" if own else "no cap"
    n = len(file_values)
    same = (f"{len(off)} of {n} values differ from the file" if len(off) > len(near)
            else f"all {n} values as in the file" if not off
            else f"{n - len(near)} of {n} values as in the file, and {len(near)} too once a value the report "
                 "keeps as a half is read just under or over it")
    return f"{folder.name}: {model}, as of {asof}, {words}: {same}; relWIS {figs}", len(off) == len(near)


def runs(folders: list) -> int:
    truth, names = scoring.load_truth()
    found = []
    for folder in folders:
        line, same = check_run(folder, truth, names)
        found.append(same)
        print(line)
    return 1 if False in found else 0 if True in found else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    a = sub.add_parser("replay", help="a stored season, with and without the cap")
    a.add_argument("root", type=Path)
    a.add_argument("--cap", type=float, default=10.0, help="the cap: this many times the level (10)")
    a.add_argument("--mode", choices=tailcap.MODES, default=tailcap.MODE_PRODUCTION)
    a.add_argument("--level", choices=tuple(tailcap.LEVEL_CHOICES), default=tailcap.LEVEL_PRODUCTION)
    a.add_argument("--floor", type=float, default=tailcap.FLOOR_PRODUCTION,
                   help="the shrink form's smallest exponent (0: none)")
    a.add_argument("--cells", type=Path, help="write the scored cells to this CSV")
    b = sub.add_parser("runs", help="check the method on runs that wrote files")
    b.add_argument("folders", type=Path, nargs="+")
    o = ap.parse_args(argv)
    if o.what == "runs":
        return runs(o.folders)
    if not o.cap > 0:
        ap.error("--cap must be above 0")
    if o.cells and o.root.resolve() in o.cells.resolve().parents:
        ap.error("--cells must be outside the season's folder")
    return replay(o.root, {"n": o.cap, "mode": o.mode, "level": o.level,
                           "floor": o.floor if o.mode == "shrink" else 0.0}, o.cells)


if __name__ == "__main__":
    sys.exit(main())
