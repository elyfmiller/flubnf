"""Each NAU_PyBNF model's record this season against the truth file: how often
the truth fell below our median (forecast too high), outside the 95% interval,
by state and recently, and the US median over truth by round.

Usage:
    python -I track_record.py <hub_clone> [--since YYYY-MM-DD] [--recent YYYY-MM-DD] [--states 15,72,...]

Reads <hub_clone>/model-output/NAU_PyBNF-*/ and <hub_clone>/target-data/
target-hospital-admissions.csv (revised truth: the newest weeks are first reports
and will move). Defaults: rounds since 2026-10-01; "recent" from four rounds back.
"""
import glob
import sys

import pandas as pd

TARGET = "wk inc flu hosp"


def load(hub, model, since, y):
    out = []
    for f in sorted(glob.glob(f"{hub}/model-output/NAU_PyBNF-{model}/*.csv")):
        if f.split("/")[-1][:10] < since:
            continue
        d = pd.read_csv(f, dtype={"location": str, "output_type_id": str})
        d = d[(d.target == TARGET) & (d.output_type == "quantile")]
        d["q"] = d.output_type_id.astype(float).round(4)
        d = d[d.q.isin([0.025, 0.5, 0.975])]
        out.append(d.pivot_table(index=["reference_date", "location", "horizon", "target_end_date"],
                                 columns="q", values="value").reset_index())
    p = pd.concat(out)
    p["y"] = [y.get((l, e)) for l, e in zip(p.location, p.target_end_date)]
    return p.dropna(subset=["y"])


def main(argv):
    hub = argv[0]
    opt = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1, 2)}
    since = opt.get("--since", "2026-10-01")
    t = pd.read_csv(f"{hub}/target-data/target-hospital-admissions.csv", dtype={"location": str})
    y = t.set_index(["location", "date"]).value.to_dict()
    names = dict(zip(t.location, t.location_name))
    for model in ("OracleSIHRS", "GroundHogCGR"):
        p = load(hub, model, since, y)
        rounds = sorted(p.reference_date.unique())
        recent = opt.get("--recent", rounds[-4] if len(rounds) >= 4 else rounds[0])
        st = p[p.location != "US"]
        rc = st[st.reference_date >= recent]
        hi = lambda x: (x.y < x[0.5]).mean()
        print(f"{model}: state targets scored {len(st)}; truth below our median {hi(st):.0%}; "
              f"below the 2.5% {(st.y < st[0.025]).mean():.1%}; above the 97.5% {(st.y > st[0.975]).mean():.1%}; "
              f"since {recent}: below median {hi(rc):.0%} of {len(rc)}")
        us = p[p.location == "US"]
        r0 = us[us.horizon == 0].set_index("reference_date")
        print("   US h0 median over truth by round:", ", ".join(f"{r[5:]} {m / v:.2f}" for r, m, v in
                                                          zip(r0.index, r0[0.5], r0.y)))
        g = st.groupby("location").apply(lambda x: pd.Series({"n": len(x), "high": int((x.y < x[0.5]).sum())}),
                                         include_groups=False)
        want = opt.get("--states")
        sel = want.split(",") if want else list(g[g.high / g.n >= 0.6].index)
        for loc in sel:
            if loc in g.index:
                print(f"   {names.get(loc, loc):16s} too high {int(g.loc[loc, 'high'])} of {int(g.loc[loc, 'n'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
