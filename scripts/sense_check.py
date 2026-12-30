"""OPS: the pre-submission tail gate (Spencer Fox's rule, adopted 2026-10-21).

For every jurisdiction in a FluSight submission file, the 97.5% quantile of
'wk inc flu hosp' at each horizon is measured against the recent level: the
mean of the last three reported weeks in the hub's target data up to the
file's as-of (the reference date its name starts with, minus 7 days), so
later weeks are never read. Target data that stops before the as-of is
used, and the verdict says so. The file FAILS when any horizon-3 ratio exceeds the threshold (30x
unless given). A location sent without horizon 3 is gated at the highest
horizon it holds, at the same threshold, and the report says so: the
threshold was set for horizon 3, so it is looser there.

The report counts the locations it checked against the target data's, and
names the others: not in the file, or with no recent level to measure
against. A file FAILS with no location checked, with a location the target
data does not have (a code that lost its leading zero), or with a row twice.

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
    return truth if asof is None else truth[truth["date"] <= asof]


def read_truth(path: Path) -> pd.DataFrame:
    """The target data with its dates as YYYY-MM-DD text, whatever form the
    file gives them in; ValueError when it is not one."""
    t = pd.read_csv(path, dtype={"location": str})
    gone = [c for c in ("date", "location", "value") if c not in t.columns]
    if gone:
        raise ValueError(f"no column {', '.join(gone)}")
    t["date"] = pd.to_datetime(t["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    if not t["date"].notna().any():
        raise ValueError("no date in it could be read")
    return t


def quantiles_of(sub: pd.DataFrame) -> pd.DataFrame:
    """The gate's rows of a submission: the target's quantiles, with the
    level (q), value (v) and horizon (h) as numbers."""
    d = sub[(sub["target"] == TARGET) & (sub["output_type"] == "quantile")].copy()
    d["q"] = pd.to_numeric(d["output_type_id"], errors="coerce")
    d["v"] = pd.to_numeric(d["value"], errors="coerce")
    d["h"] = pd.to_numeric(d["horizon"], errors="coerce")
    return d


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
    d = quantiles_of(sub)
    out: dict[int, pd.DataFrame] = {}
    for h in HORIZONS:
        # one value per level; the larger of a row given twice
        t = d[d["h"] == h].groupby(["location", "q"])["v"].max().unstack()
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
    is False when any of those ratios exceeds `threshold` (by more than the
    rounding of a mean: at exactly 30x a file passes), or when there is none
    to judge."""
    by_h = ratios(sub, recent)
    g = gated(by_h)
    over = g[g["ratio"] > threshold * (1 + 1e-9)].sort_values("ratio", ascending=False)
    return bool(over.empty and g["ratio"].notna().any()), over, by_h


def _n(k: int, one: str = "location") -> str:
    return f"{k} {one}{'' if k == 1 else 's'}"


def report(path: Path, truth: pd.DataFrame, threshold: float = THRESHOLD, out=sys.stdout) -> bool:
    def say(line: str) -> None:
        print("   " + line, file=out)

    asof = asof_of(path.name)
    recent, last, dates = recent_levels(up_to(truth, asof))
    names = truth.drop_duplicates("location").set_index("location")["location_name"] \
        if "location_name" in truth.columns else pd.Series(dtype=str)
    sub = pd.read_csv(path, dtype=str)
    passed, over, by_h = gate(sub, recent, threshold)
    level = f"recent level = mean of {dates[0]}..{dates[-1]}" if dates else \
        f"no recent level: the target data has no week to {asof}"
    print(f"== {path.name}  ({level}; threshold {threshold:g}x at horizon {GATE_HORIZON})", file=out)
    old = bool(asof and dates and dates[-1] < asof)
    if asof is None:
        say("the file's name starts with no reference date, so the recent level is the target data's newest")
    elif old:
        say(f"OLD LEVEL: this file's as-of is {asof} and the target data's last week to it is {dates[-1]}; "
            "pull the hub clone, or check the date in the file's name")
    refs = sorted(sub["reference_date"].dropna().unique()) if "reference_date" in sub.columns else []
    misnamed = bool(asof and refs and refs != [path.name[:10]])
    if misnamed:
        say(f"the file's name says {path.name[:10]} and its reference_date column {', '.join(refs)}")
    for h, f in sorted(by_h.items()):
        states = f.drop(index="US", errors="ignore")
        r, b = states["ratio"], states["band"]
        if not r.notna().any():
            continue                    # no state to summarise
        worst = r.idxmax()
        say(f"h{h}: 97.5% over recent level, typical state {r.median():.1f}x, "
            f"max {r.max():.0f}x ({names.get(worst, worst)}); "
            f"95% band over median, typical {b.median():.2f}x; "
            f"over {threshold:g}x: {int((f['ratio'] > threshold * (1 + 1e-9)).sum())}")
    g = gated(by_h)
    checked = g[g["ratio"].notna()]
    for h, f in sorted(checked[checked["horizon"] < GATE_HORIZON].groupby("horizon"), reverse=True):
        say(f"horizon {GATE_HORIZON} left out for {_n(len(f))}; gated at horizon {h}, "
            f"where {threshold:g}x is looser")
    d = quantiles_of(sub)
    known = set(truth["location"].dropna())
    if dates:
        unchecked(g, set(d["location"]), known, names, say)
    fails = []
    if len(over):
        items = [f"{names.get(loc, loc)} {row.ratio:.0f}x (97.5% {row.upper:.0f}, median {row['median']:.0f}, "
                 f"recent {recent.get(loc, float('nan')):.1f}, last {last.get(loc, float('nan')):.0f})"
                 + (f" at horizon {row.horizon:.0f}" if row.horizon < GATE_HORIZON else "")
                 for loc, row in over.iterrows()]
        at = ", ".join(f"{int(k)} at horizon {h}"
                       for h, k in over["horizon"].value_counts().sort_index(ascending=False).items())
        fails.append(f"({at}): " + "; ".join(items))
    unknown = sorted(set(d["location"].dropna()) - known)
    if unknown:
        fails.append(f"({_n(len(unknown))} the target data does not have, so not checked): {', '.join(unknown)}"
                     + (" (a leading zero lost?)" if any("0" + x in known for x in unknown) else ""))
    twice = d.loc[d.duplicated(["location", "h", "q"]), "location"].dropna().unique()
    if len(twice):
        fails.append(f"({_n(len(twice))} with a row given twice): "
                     + ", ".join(sorted(names.get(x, x) for x in twice)))
    if not passed and over.empty:
        fails.append("(no location checked)" + ("" if by_h else
                     f": no {UPPER:.1%} quantile of '{TARGET}' at horizons {HORIZONS[0]} to {HORIZONS[-1]}"))
    for f in fails:
        say("FAIL " + f)
    if not fails:
        say("PASS, against a level older than the file's as-of" if old else
            "PASS, on the date in the file's name" if misnamed else "PASS")
    hub_share(path, out)
    return not fails


def unchecked(g: pd.DataFrame, present: set, known: set, names: pd.Series, say) -> None:
    """Say how many of the target data's locations (`known`) the gate
    checked, and name the rest with why; nothing when it checked every one.
    `present`: the locations with a row the gate reads."""
    checked = set(g.index[g["ratio"].notna()])
    if checked >= known:
        return
    say(f"checked {len(checked & known)} of {_n(len(known))} in the target data")
    blind = g[g["ratio"].isna() & g.index.isin(known)].sort_values("upper", ascending=False)
    if len(blind):
        say("not checked, a recent level of 0 or none reported: "
            + "; ".join(f"{names.get(loc, loc)} (97.5% {row.upper:.0f} at horizon {row.horizon:.0f})"
                        for loc, row in blind.iterrows()))
    if not present:                 # an empty file's list is every location
        return
    for why, locs in (("no 97.5% quantile", (present & known) - set(g.index)),
                      ("not in the file", known - present)):
        if locs:
            say(f"not checked, {why}: " + ", ".join(sorted(names.get(loc, loc) for loc in locs)))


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
        frame = hubcheck.read_text_frame(path)
        flags = hubcheck.share_flags(frame, populations=pops, rules=rules)
    except Exception as e:
        print(f"   hub population limit: not checked ({type(e).__name__}: {e})", file=out)
        return []
    if not rules.get("rules"):
        print("   hub population limit: no such check in the hub's validations.yml", file=out)
        return []
    if not pops:
        print("   hub population limit: not checked (no populations could be read)", file=out)
        return []
    none = sorted(set(frame["location"].astype(str)) - set(pops)) if "location" in frame else []
    if none:
        print(f"   hub population limit: not checked for {_n(len(none))} with no population: "
              + ", ".join(none), file=out)
    limit = "; ".join(f"{r['popn_frac'] * 100:g}%" for r in rules["rules"])
    if not flags:
        print(f"   hub population limit ({limit} of the population, {rules['source']}): "
              + ("the others are within it" if none else "within it"), file=out)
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
    ap.add_argument("--threshold", type=float, default=THRESHOLD, help=f"the ratio over which a file fails, at horizon {GATE_HORIZON} or the highest one sent (default {THRESHOLD:g})")
    a = ap.parse_args(argv)
    if not a.truth.exists():
        print(f"RED: truth file not found: {a.truth}", file=sys.stderr)
        return 2
    try:
        truth = read_truth(a.truth)
    except ValueError as e:
        print(f"RED: not the hub's target data: {a.truth}: {e}", file=sys.stderr)
        return 2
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
