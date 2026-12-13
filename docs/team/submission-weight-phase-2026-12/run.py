"""Filter weight after the peak (PREREG.txt, frozen). Usage:
  python -I run.py <cells.csv.gz> <truth_settled.csv> <vint_dir> <turnwatch_dir> <out_dir> <PREREG.txt>"""
import sys
import numpy as np
import pandas as pd

cells_p, truth_p, vdir, twdir, out, prereg = sys.argv[1:7]
import hashlib
_want = open(prereg + ".sha256").read().split()[0]
_have = hashlib.sha256(open(prereg, "rb").read()).hexdigest()
assert _want == _have, f"PREREG.txt changed since it was frozen: {_have} != {_want}"
sys.path.insert(0, twdir)
import turnwatch as TW

LIVE, CAND = "w0.25-k0.7", "w0.75-k1"
SECOND = ["w0.75-k0.7", "w1-k1", "w1-k0.7", "w0.5-k0.8"]
ARMS = [LIVE, CAND] + SECOND
B, SEED = 2000, 20261213
WK = pd.Timedelta(days=7)

# ---- cells, one row per (season, asof, fips, horizon), one column set per arm
c = pd.read_csv(cells_p, dtype={"fips": str})
c = c[c.arm.isin(ARMS)]
key = ["season", "asof", "fips", "horizon"]
P = c.pivot_table(index=key, columns="arm", values=["wis", "log_wis", "cov50", "cov95"])
P.columns = [f"{v}|{a}" for v, a in P.columns]
base = c[c.arm == LIVE].set_index(key)[["base_wis", "base_log_wis"]]
D = P.join(base).reset_index()
assert D[[f"wis|{a}" for a in ARMS]].notna().all().all(), "arms not on the same cells"
assert len(D) == 17466, len(D)
D["T"] = pd.to_datetime(D["asof"])
D["dec"] = D["T"].dt.month.isin([12, 1, 2])
D["winB"] = [(T + WK) >= pd.Timestamp(f"{int(s[:4])}-12-01") for T, s in zip(D["T"], D.season)]

# ---- true phase from settled truth
t = TW.load(truth_p)
stats = TW.season_stats(t)
pk = {k: v[2] for k, v in stats.items()}
D["peak"] = [pk.get((f, s), pd.NaT) for f, s in zip(D.fips, D.season)]
assert D.peak.notna().all()
D["k"] = (D.peak - D["T"]).dt.days // 7
D["zone"] = [TW.zone(k) for k in D.k]
D["sub"] = np.where(D.zone == "PAST", np.where(D.k >= -3, "JUST-PAST", "LATE"), D.zone)

# ---- the Wednesday view: per-state releases
R = pd.read_csv(f"{vdir}/releases.csv.gz", dtype={"loc": str}, parse_dates=["W", "date"])
rel = {k: g.sort_values("date").reset_index(drop=True)[["date", "value"]] for k, g in R.groupby(["loc", "W"])}
def val(g, d):
    x = g.value[g.date == d]
    return float(x.iloc[0]) if len(x) else np.nan

tabs = {}
for s in sorted(D.season.unique()):
    tr = TW.past_rows(t, exclude=s)
    tabs[s] = TW.table(tr[tr.season != s])
def pzone(s, g1, stage):
    gb = int(pd.cut([g1], TW.G1B, right=False, labels=False)[0])
    sb = int(pd.cut([stage], TW.STB, right=False, labels=False)[0])
    return float(TW.predict(tabs[s], gb, sb)[0]["PAST"])

sig = []
for (s, T, f), _ in D.groupby(["season", "T", "fips"]):
    new, old = rel.get((f, T)), rel.get((f, T - WK))
    two, praw, prev = False, np.nan, np.nan
    if new is not None:
        nT, nT1 = val(new, T), val(new, T - WK)
        if old is not None:
            oT1, oT2 = val(old, T - WK), val(old, T - 2 * WK)
            if oT1 > 0 and oT2 > 0:
                two = bool(nT / oT1 < 1 and oT1 / oT2 < 1)
        ft = TW.feats(new, len(new) - 1, [x for x in TW.SEASONS if x != s], stats, f)
        if ft is not None:
            praw = pzone(s, ft["g1"], ft["stage"])
            if old is not None and np.isfinite(val(old, T - WK)) and val(old, T - WK) > 0:
                prev = pzone(s, ft["g1"] * nT1 / val(old, T - WK), ft["stage"])
    sig.append((s, T, f, two, praw, prev))
S_ = pd.DataFrame(sig, columns=["season", "T", "fips", "two_down", "p_raw", "p_rev"])
D = D.merge(S_, on=["season", "T", "fips"], how="left")
D["R1"] = D.two_down & (D.p_raw >= 0.85) & (D.p_rev >= 0.85)
D["R2"] = D.two_down
D.to_csv(f"{out}/cells_phase.csv.gz", index=False)

# ---- measures
def diff(d, a, b=LIVE, v="wis"):
    """(point, lo, hi) of (sum a - sum b) / sum base, week-cluster bootstrap by season,
    reseeded in every call (as the weight screen's score.py)."""
    if d.empty:
        return (np.nan,) * 3
    rng = np.random.default_rng(SEED)
    bb = "base_wis" if v == "wis" else "base_log_wis"
    w = d.groupby(["season", "asof"]).agg(a=(f"{v}|{a}", "sum"), b=(f"{v}|{b}", "sum"), z=(bb, "sum")).reset_index()
    est = (w.a.sum() - w.b.sum()) / w.z.sum()
    groups = [g[["a", "b", "z"]].values for _, g in w.groupby("season")]
    bs = []
    for _ in range(B):
        x = np.vstack([g[rng.integers(0, len(g), len(g))] for g in groups])
        bs.append((x[:, 0].sum() - x[:, 1].sum()) / x[:, 2].sum())
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return est, lo, hi
rel_ = lambda d, a: d[f"wis|{a}"].sum() / d.base_wis.sum()
fmt = lambda r: f"{r[0]:+.4f} [{r[1]:+.4f}, {r[2]:+.4f}]"
sel = lambda W, z: W[W["sub"] == z] if z in ("JUST-PAST", "LATE") else W[W.zone == z]

lines = []
P_ = lambda *x: lines.append(" ".join(str(y) for y in x))
P_(f"cells {len(D)}; weeks {D['T'].nunique()}; decision-window cells {int(D.dec.sum())}")
P_(f"\nA. BY TRUE PHASE ({CAND} against {LIVE}): relWIS live / cand; cand less live [95%]; log; cov95 live / cand; cells")
for name, W in (("all weeks", D), ("decision window (T Dec-Feb)", D[D.dec])):
    P_(f"  -- {name}")
    for z in ("RUNUP", "WLATE", "WEARLY", "PAST", "JUST-PAST", "LATE"):
        d = sel(W, z)
        if d.empty:
            continue
        P_(f"  {z:9s} {rel_(d, LIVE):.4f} / {rel_(d, CAND):.4f}  {fmt(diff(d, CAND))}  log {diff(d, CAND, v='log_wis')[0]:+.4f}"
           f"  cov95 {d[f'cov95|{LIVE}'].mean():.3f} / {d[f'cov95|{CAND}'].mean():.3f}  n {len(d)}")
P_("\n  by season (all weeks), cand less live, point:")
for s, W in D.groupby("season"):
    P_(f"  {s}: " + "  ".join(f"{z} {diff(sel(W, z), CAND)[0]:+.4f}" for z in ("RUNUP", "JUST-PAST", "LATE")))
P_("\n  secondary arms less live (all weeks), point [95%]:")
for a in SECOND:
    P_(f"  {a:10s} " + "  ".join(f"{z} {fmt(diff(sel(D, z), a))}" for z in ("JUST-PAST", "LATE", "RUNUP")))

P_("\nB. THE RULES (fired cells in the decision window unless said)")
res = {}
for rule in ("R1", "R2"):
    for arm in (CAND, "w0.75-k0.7"):
        F = D[D[rule] & D.dec]
        sw = F.drop_duplicates(["season", "asof", "fips"])
        prec = (sw.k <= 0).mean() if len(sw) else np.nan
        jp = D[D.dec & (D["sub"] == "JUST-PAST")].drop_duplicates(["season", "asof", "fips"])
        recall = jp[rule].mean()
        r, lg = diff(F, arm), diff(F, arm, v="log_wis")[0]
        cv = (F[f"cov95|{arm}"].mean(), F[f"cov95|{LIVE}"].mean())
        bys = {s: (len(g), g.drop_duplicates(["asof", "fips"]).shape[0], g["asof"].nunique(), diff(g, arm)[0]) for s, g in F.groupby("season")}
        FA = D[D[rule]]
        pooled = (FA[f"wis|{arm}"].sum() - FA[f"wis|{LIVE}"].sum()) / D.base_wis.sum()
        pre = F[F.k >= 1]
        res[(rule, arm)] = dict(r=r, lg=lg, cv=cv, prec=prec, bys=bys)
        P_(f"  {rule} with {arm}: fired state-weeks {len(sw)} ({len(F)} cells); precision {prec:.3f}; recall in JUST-PAST {recall:.3f}")
        P_(f"    less live {fmt(r)}; log {lg:+.4f}; cov95 cand {cv[0]:.3f} live {cv[1]:.3f}")
        P_(f"    by season (cells, state-weeks, weeks, point): " + "; ".join(f"{s} {a_}, {b_}, {c_}, {p:+.4f}" for s, (a_, b_, c_, p) in bys.items()))
        P_(f"    fired before the peak: {len(pre)} cells, less live {diff(pre, arm)[0]:+.4f}; by zone "
           f"{sw.zone.value_counts().to_dict()}")
        P_(f"    all weeks: fired state-weeks {FA.drop_duplicates(['season','asof','fips']).shape[0]}, less live {diff(FA, arm)[0]:+.4f}; pooled composite less live {pooled:+.5f}")

P_("\nPASS (PREREG items 1-5, decision window)")
for rule in ("R1", "R2"):
    x = res[(rule, CAND)]
    items = [x["r"][2] < 0, all(p < 0 for s, (n, _, _, p) in x["bys"].items() if n >= 40),
             x["cv"][0] >= x["cv"][1] - 0.02, x["prec"] >= 0.80, x["lg"] <= 0.010]
    P_(f"  {rule} ({CAND}): " + ", ".join(f"{i + 1} {'holds' if ok else 'fails'}" for i, ok in enumerate(items))
       + f" -> {'PASS' if all(items) else 'FAIL'}" + (" (R2: a second try, weaker)" if rule == "R2" else ""))
open(f"{out}/report.txt", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
