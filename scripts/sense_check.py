"""OPS: the pre-submission tail gate (Spencer Fox's rule, adopted 2026-10-21).

For every jurisdiction in a FluSight submission file, the 97.5% quantile of
'wk inc flu hosp' at each horizon is measured against the recent level: the
mean of the last three reported weeks in the hub's target data, up to the
file's as-of (its reference date minus 7 days), so a later target file reads
the same. The file FAILS when any horizon-3 ratio exceeds the threshold (30x
unless given). A location sent without horizon 3 is gated at the highest
horizon it holds, at the same threshold, and the report says so: the
threshold was set for horizon 3, so it is looser there.

The report counts the locations it checked against the target data's, and
names the others: not in the file, or with no recent level to measure
against. A file with no location checked FAILS.

The field summary (the typical state's ratio, the 95% band over the median)
is printed beside it, because that summary is what hid the extremes before:
a band over our own median, summarised by the median across states, read
8x on a week whose worst state read 55x against the recent level.

Run it on every file before the submission commit. The hub check
(app.core.hubcheck, scripts/validate_submission.R) says whether the hub
accepts the file; this says whether the file should be sent.

Each file's report also names the locations above the hub's population
share (hubcheck.share_flags: hub-config/validations.yml's
max_hosp_popn_frac, from the hub clone when it has the file, else
FluBNF's copy). That line is a flag: the file stays as written, and it
does not change the exit status, which is the tail gate's alone.

Usage:
    python scripts/sense_check.py <target-hospital-admissions.csv> <file.csv> [<file.csv> ...] [--threshold 30]

Exit status 0 when every file passes, 1 when any fails, 2 on a bad call.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

# this checkout's app package, not another clone's installed one
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

TARGET = "wk inc flu hosp"
THRESHOLD = 30.0
RECENT_WEEKS = 3
UPPER = 0.975
LOWER = 0.025
HORIZONS = (0, 1, 2, 3)
GATE_HORIZON = 3


def asof_of(name: str) -> str | None:
    """The as-of a submission file was made from, by its name: the reference
    date it starts with minus 7 days; None for another name."""
    try:
        return (date.fromisoformat(str(name)[:10]) - timedelta(days=7)).isoformat()
    except ValueError:
        return None


def up_to(truth: pd.DataFrame, asof: str | None) -> pd.DataFrame:
    """The target data's rows to `asof`; all of them when it is None."""
    return truth if asof is None else truth[truth["date"].astype(str).str[:10] <= asof]


def recent_levels(truth: pd.DataFrame, weeks: int = RECENT_WEEKS) -> tuple[pd.Series, pd.Series, list[str]]:
    """(recent level per location, the last reported value per location, the
    dates averaged). The recent level is the mean over the last `weeks`
    reported dates of the whole file, so a location missing a week averages
    what it has. Empty for a frame with no dates."""
    t = truth[["date", "location", "value"]].copy()
    t["value"] = pd.to_numeric(t["value"], errors="coerce")
    if not t["date"].notna().any():
        return pd.Series(dtype=float), pd.Series(dtype=float), []
    dates = sorted(t["date"].dropna().unique())[-weeks:]
    recent = t[t["date"].isin(dates)].groupby("location")["value"].mean()
    last = t[t["date"] == dates[-1]].set_index("location")["value"]
    return recent, last, [str(d) for d in dates]


def ratios(sub: pd.DataFrame, recent: pd.Series) -> dict[int, pd.DataFrame]:
    """Per horizon, a frame indexed by location: upper (the 97.5% quantile),
    median, band (95% band over the median), ratio (upper over the recent
    level; NaN where the recent level is 0 or unknown)."""
    d = sub[(sub["target"] == TARGET) & (sub["output_type"] == "quantile")].copy()
    d["q"] = d["output_type_id"].astype(float)
    d["v"] = pd.to_numeric(d["value"], errors="coerce")
    d["h"] = d["horizon"].astype(int)
    out: dict[int, pd.DataFrame] = {}
    for h in HORIZONS:
        t = d[d["h"] == h].pivot(index="location", columns="q", values="v")
        if t.empty or UPPER not in t.columns:
            continue
        f = pd.DataFrame(index=t.index)
        f["upper"] = t[UPPER]
        f["median"] = t[0.5] if 0.5 in t.columns else np.nan
        lower = t[LOWER] if LOWER in t.columns else np.nan
        with np.errstate(divide="ignore", invalid="ignore"):
            f["band"] = ((f["upper"] - lower) / f["median"]).replace([np.inf, -np.inf], np.nan)
            rl = recent.reindex(t.index).astype(float)
            f["ratio"] = (f["upper"] / rl.where(rl > 0)).replace([np.inf, -np.inf], np.nan)
        out[h] = f
    return out


def gated(by_h: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """One row per location, at the highest horizon the file gives it a
    97.5% quantile: ratios()'s columns and that "horizon"."""
    rows = [f[f["upper"].notna()].assign(horizon=h) for h, f in sorted(by_h.items(), reverse=True)]
    rows = [f for f in rows if len(f)]
    if not rows:
        return pd.DataFrame(columns=["upper", "median", "band", "ratio", "horizon"])
    g = pd.concat(rows)
    return g[~g.index.duplicated(keep="first")]


def gate(sub: pd.DataFrame, recent: pd.Series, threshold: float = THRESHOLD) -> tuple[bool, pd.DataFrame, dict[int, pd.DataFrame]]:
    """(passed, the offenders sorted worst first, the per-horizon frames).
    Each location is judged at the highest horizon it holds (gated). Passed
    is False when any of those ratios exceeds `threshold`, or when there is
    none to judge."""
    by_h = ratios(sub, recent)
    g = gated(by_h)
    over = g[g["ratio"] > threshold].sort_values("ratio", ascending=False)
    return bool(over.empty and g["ratio"].notna().any()), over, by_h


def _n(k: int, one: str = "location") -> str:
    return f"{k} {one}{'' if k == 1 else 's'}"


def report(path: Path, truth: pd.DataFrame, threshold: float = THRESHOLD, out=sys.stdout) -> bool:
    asof = asof_of(path.name)
    read = up_to(truth, asof)
    recent, last, dates = recent_levels(read)
    names = truth.drop_duplicates("location").set_index("location")["location_name"] \
        if "location_name" in truth.columns else pd.Series(dtype=str)
    sub = pd.read_csv(path, dtype=str)
    passed, over, by_h = gate(sub, recent, threshold)
    level = f"recent level = mean of {dates[0]}..{dates[-1]}" if dates else \
        f"no recent level: the target data has no week to {asof}"
    print(f"== {path.name}  ({level}; threshold {threshold:g}x at horizon {GATE_HORIZON})", file=out)
    if asof is None:
        print("   the file's name starts with no reference date, so the recent level is the target data's newest", file=out)
    for h, f in sorted(by_h.items()):
        states = f.drop(index="US", errors="ignore")
        r, b = states["ratio"], states["band"]
        worst = r.idxmax() if r.notna().any() else "-"
        print(f"   h{h}: 97.5% over recent level, typical state {r.median():.1f}x, "
              f"max {r.max():.0f}x ({names.get(worst, worst)}); "
              f"95% band over median, typical {b.median():.2f}x; "
              f"over {threshold:g}x: {int((f['ratio'] > threshold).sum())}", file=out)
    g = gated(by_h)
    checked = g[g["ratio"].notna()]
    for h, f in sorted(checked[checked["horizon"] < GATE_HORIZON].groupby("horizon"), reverse=True):
        print(f"   horizon {GATE_HORIZON} left out for {_n(len(f))}; gated at horizon {h}, "
              f"where {threshold:g}x is looser", file=out)
    unchecked(g, read, names, out)
    if passed:
        print("   PASS", file=out)
    elif over.empty:
        print("   FAIL (no location checked)", file=out)
    else:
        items = [f"{names.get(loc, loc)} {row.ratio:.0f}x (97.5% {row.upper:.0f}, median {row['median']:.0f}, "
                 f"recent {recent.get(loc, float('nan')):.1f}, last {last.get(loc, float('nan')):.0f})"
                 + (f" at horizon {row.horizon:.0f}" if row.horizon < GATE_HORIZON else "")
                 for loc, row in over.iterrows()]
        at = ", ".join(f"{int(k)} at horizon {h}"
                       for h, k in over["horizon"].value_counts().sort_index(ascending=False).items())
        print(f"   FAIL ({at}): " + "; ".join(items), file=out)
    hub_share(path, out)
    return passed


def unchecked(g: pd.DataFrame, truth: pd.DataFrame, names: pd.Series, out=sys.stdout) -> None:
    """Print how many of the target data's locations the gate checked, and
    name the rest with why; nothing when it checked every one."""
    want = set(truth["location"].dropna().astype(str))
    checked = set(g.index[g["ratio"].notna()])
    blind = g[g["ratio"].isna()].sort_values("upper", ascending=False)
    absent = sorted(names.get(loc, loc) for loc in want - set(g.index))
    if not len(blind) and not absent:
        return
    print(f"   checked {len(checked & want)} of {_n(len(want))} in the target data", file=out)
    if len(blind):
        print("   not checked, a recent level of 0 or none reported: "
              + "; ".join(f"{names.get(loc, loc)} (97.5% {row.upper:.0f} at horizon {row.horizon:.0f})"
                          for loc, row in blind.iterrows()), file=out)
    if absent and len(g):       # an empty file's list is every location
        print("   not checked, not in the file: " + ", ".join(absent), file=out)


def hub_share(path: Path, out=sys.stdout) -> list:
    """Print the hub's population-share flags for one file (a flag only:
    nothing is removed and the exit status is unchanged); returns them."""
    try:
        from app.core import hubcheck
        if path.name[:10] not in hubcheck.vendored_rules()["rounds"]:
            print("   hub population limit: not checked (not a FluSight round, "
                  "so the hub never validates it)", file=out)
            return []
        rules = hubcheck.share_rules()
        pops = hubcheck._safe_populations()
        flags = hubcheck.share_flags(hubcheck.read_text_frame(path), populations=pops, rules=rules)
    except Exception as e:
        print(f"   hub population limit: not checked ({type(e).__name__}: {e})", file=out)
        return []
    if not rules.get("rules"):
        print("   hub population limit: no such check in the hub's validations.yml", file=out)
        return []
    if not pops:
        print("   hub population limit: not checked (no populations could be read)", file=out)
        return []
    limit = "; ".join(f"{r['popn_frac'] * 100:g}%" for r in rules["rules"])
    if not flags:
        print(f"   hub population limit ({limit} of the population, {rules['source']}): within it", file=out)
        return []
    print(f"   FLAG hub population limit ({limit} of the population, {rules['source']}): "
          f"the hub's validation reports an error for these values; the file keeps them", file=out)
    for f in flags:
        print(f"     {f}", file=out)
    return flags


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], usage=__doc__.split("Usage:\n")[1].split("\n")[0].strip())
    ap.add_argument("truth", type=Path, help="the hub's target-data/target-hospital-admissions.csv")
    ap.add_argument("files", type=Path, nargs="+", help="submission files to gate")
    ap.add_argument("--threshold", type=float, default=THRESHOLD, help=f"horizon-{GATE_HORIZON} ratio that fails the file (default {THRESHOLD:g})")
    a = ap.parse_args(argv)
    if not a.truth.exists():
        print(f"RED: truth file not found: {a.truth}", file=sys.stderr)
        return 2
    truth = pd.read_csv(a.truth, dtype={"location": str})
    status = 0
    for p in a.files:
        if not p.exists():
            print(f"RED: file not found: {p}", file=sys.stderr)
            return 2
        if not report(p, truth, a.threshold):
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
