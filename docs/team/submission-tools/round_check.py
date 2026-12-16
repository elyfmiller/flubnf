"""Submission lane: one round's plausibility checks on NAU_PyBNF submission files.

Usage:
    python -I round_check.py <devtree> <hub_clone> <truth_csv> <file.csv> [<file.csv> ...]

<devtree>    a checkout of elyfmiller/flubnf dev (app.core.hubcheck, scripts/sense_check.py)
<hub_clone>  a cdcepi/FluSight-forecast-hub clone (hub-config/tasks.json, validations.yml,
             auxiliary-data/locations.csv)
<truth_csv>  the target-hospital-admissions.csv the forecasts were made from

Per file:
- hub: app.core.hubcheck's checks against the clone's tasks.json (GREEN when none fail),
  and the hub's population-share flags;
- gate: scripts/sense_check.py (h3 97.5% over the three-week mean, 30x);
- red flag (Spencer, Decided 10-28): h3 97.5% over the last reported week, above 30x,
  where that week is at least 10;
- flat or higher, as amended 2026-11-12: FAIL where a median falls from one horizon to
  the next, or the last horizon's median (h3 in a full file) is below the last week; NOTE
  where h0 alone is below it;
- the last reported week inside the h0 95% band;
- records: the last horizon's median over the location's highest week in the truth file;
- growth: the last horizon's median over the last week, the typical location and the US.
A file may hold only some horizons (they are optional on the hub), and a different set in
each location (a per-location horizon plan): the checks use the horizons present in each
location, "hL" below is that location's last horizon, and the red flag is tested only where
a location has h3.

Checked 2026-12-02 on round 2026-11-28's submitted files against the lane's recorded
figures (US h3 34,136 and 55,408; Louisiana 1.26x and 1.82x its record).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

TARGET = "wk inc flu hosp"


def hub_checks(devtree: Path, hub: Path, path: Path) -> tuple[list, list]:
    os.environ["FLUBNF_HUB"] = str(hub)
    sys.path.insert(0, str(devtree))
    from app.core import hubcheck as hc
    rules = hc.rules_from_tasks(hc.load_tasks(hub / "hub-config" / "tasks.json"))
    fails = hc.failures(hc.check_file(path, rules=rules), allow_round=False)
    flags = hc.summary(path).get("flags") or []
    return fails, flags


def gate(devtree: Path, truth: Path, path: Path) -> str:
    r = subprocess.run([sys.executable, "-I", str(devtree / "scripts" / "sense_check.py"),
                        str(truth), str(path)], capture_output=True, text=True)
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    return f"exit {r.returncode}: " + " | ".join(lines[-4:])


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    devtree, hub, truth_p = Path(argv[0]), Path(argv[1]), Path(argv[2])
    t = pd.read_csv(truth_p, dtype={"location": str})
    t["date"] = pd.to_datetime(t["date"])
    t = t.dropna(subset=["value"])
    names = dict(zip(t.location, t.location_name))
    for f in argv[3:]:
        p = Path(f)
        print(f"==== {p.name}")
        d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
        d = d[(d.target == TARGET) & (d.output_type == "quantile")].copy()
        d["q"] = d.output_type_id.astype(float)
        d["horizon"] = d.horizon.astype(int)
        locs = sorted(d.location.unique())
        print(f"locations {len(locs)}, quantile rows {len(d)}")
        fails, flags = hub_checks(devtree, hub, p)
        print("hub check:", "GREEN" if not fails else f"{len(fails)} problem(s)")
        for m in fails[:12]:
            print("   ", m)
        print("population share:", "no flag" if not flags else "")
        for m in flags:
            print("   ", m)
        print("gate:", gate(devtree, truth_p, p))
        rows, fail_flat, note_flat, red, outside, records = [], [], [], [], [], []
        hs_all = sorted(int(h) for h in d.horizon.unique() if 0 <= h <= 3)
        sets = {}
        for loc in locs:
            x = d[d.location == loc]
            hs = sorted(int(h) for h in x.horizon.unique() if 0 <= h <= 3)
            hL = hs[-1]
            sets[loc] = hs
            ser = t[t.location == loc].sort_values("date")
            if ser.empty:
                continue
            last = float(ser.value.iloc[-1])
            mean3 = float(ser.value.iloc[-3:].mean())
            rec = float(ser.value.max())
            q = lambda h, lv: float(x[(x.horizon == h) & np.isclose(x.q, lv)].value.iloc[0])
            med = [q(h, 0.5) for h in hs]
            lo0, hi0 = q(hs[0], 0.025), q(hs[0], 0.975)
            hiL = q(hL, 0.975)
            nm = names.get(loc, loc)
            seq = ", ".join(f"{v:g}" for v in med)
            if any(med[i] < med[i - 1] for i in range(1, len(med))) or med[-1] < last:
                fail_flat.append(f"{nm} ({seq}; last week {last:g})")
            elif med[0] < last:
                note_flat.append(f"{nm} ({seq}; last week {last:g})")
            if hL == 3 and last >= 10 and hiL / last > 30:
                red.append(f"{nm} {hiL / last:.1f}x")
            if hs[0] == 0 and not (lo0 <= last <= hi0):
                outside.append(f"{nm} ({last:g} vs {lo0:g}-{hi0:g})")
            if rec > 0 and med[-1] > rec:
                records.append((med[-1] / rec, f"{nm} {med[-1]:g} vs {rec:g} ({med[-1] / rec:.2f}x)"))
            rows.append({"loc": loc, "name": nm, "last": last, "mean3": mean3, "h0": med[0],
                         "hL": med[-1], "hL_975": hiL,
                         "gL": med[-1] / last if last > 0 else np.nan,
                         "tailL": hiL / mean3 if mean3 > 0 else np.nan})
        r = pd.DataFrame(rows)
        st = r[r["loc"] != "US"]
        n_h3 = sum(1 for v in sets.values() if 3 in v)
        hs = hs_all
        hL = hs[-1] if len({tuple(v) for v in sets.values()}) == 1 else "L"
        print("horizons per location: " + ", ".join(f"h{h} {sum(1 for v in sets.values() if h in v)}" for h in hs_all)
              + (" (per-location plan; hL is each location's last)" if len({tuple(v) for v in sets.values()}) > 1 else ""))
        print(f"horizons {hs}; flat or higher: {'holds everywhere' if not fail_flat else 'FAILS in ' + str(len(fail_flat))}")
        for m in fail_flat:
            print("    FAIL", m)
        for m in note_flat:
            print("    note (h0 below the last week)", m)
        print("red flag (h3 97.5% over the last week > 30x, last week at least 10):", ", ".join(red) or ("none" if n_h3 else "no h3"))
        print(f"last week inside the h0 95% band: {len(r) - len(outside)} of {len(r)}"
              + (f"; outside: {'; '.join(outside)}" if outside else ""))
        print(f"h{hL} median above the location's record: {len(records)}"
              + (": " + "; ".join(m for _, m in sorted(records, reverse=True)) if records else ""))
        us = r[r["loc"] == "US"]
        if not us.empty:
            u = us.iloc[0]
            print(f"US: last week {u['last']:g}; medians h0 {u.h0:g}, h{hL} {u.hL:g} ({u.gL:.2f}x); "
                  f"h{hL} 97.5% {u.hL_975:g}")
        print(f"states: h{hL} median over the last week, typical {st.gL.median():.2f}x "
              f"(10th-90th {st.gL.quantile(.1):.2f}-{st.gL.quantile(.9):.2f}); "
              f"h{hL} 97.5% over the three-week mean, typical {st.tailL.median():.1f}x, max {st.tailL.max():.1f}x")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
