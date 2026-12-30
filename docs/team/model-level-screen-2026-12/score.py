"""The level screen's scores and its two rules (PREREG.txt).

    score.py <out> <r_hub> <n_hub>

FLUBNF_HUB is the hub clone at 09c96ec8: the Oracle arms are scored against
its settled truth and FluSight-baseline, as the weight screen scored them.
<r_hub> (3a83d410) gives the Groundhog's truth for the phases (its cells are
stored scored, by app.core.groundhog.score_week); <n_hub> the 2026-11-28
vintage for the Groundhog's round 2026-12-05 readout. Writes
<out>/oracle/cells.csv.gz and <out>/scores.json and prints the report.
Refuses to score without the frozen pre-registration, without the
Groundhog identity check's pass (<out>/groundhog/identity.json), when the
arms were built on more than one commit or on a tree that differed from
its commit, and when the arms' cells are incomplete or not the same cells.

relWIS is a ratio of sums over the FluSight baseline's WIS on the same
cells (natural and log scale), the 52 states pooled; coverage the mean hit.
An arm less its comparator is taken on the cells both scored; the interval
is the week-cluster bootstrap (as-of weeks resampled within each season,
2,000 resamples, numpy default_rng(20261205) fresh for every interval,
percentile 95%).

Phases (beside the rules): each season's US peak week is the week of the
largest US count in the member's own settled truth; a cell's reference date
(as-of + 7 days) is in the peak phase within 7 days of it, the run-up 14 or
more days before, the decline 14 or more days after.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SEASONS = ("2023-24", "2024-25", "2025-26")
SEED, NBOOT = 20261205, 2000
KEY = ["season", "asof", "fips", "horizon"]
OR_ARMS = ("O", "S05", "S1", "B05", "B1")
OR_CANDS = OR_ARMS                     # the comparator first, as in the base screen
GH_ARMS = ("G", "L05", "L1", "LB05", "LB1")
GH_CANDS = GH_ARMS
N_ASOF = "2026-11-28"
OR_WEEKS = {"2023-24": 30, "2024-25": 27, "2025-26": 27}
N_STATES = 52


def frozen() -> str:
    p, h = HERE / "PREREG.txt", HERE / "PREREG.txt.sha256"
    if not (p.is_file() and h.is_file()):
        sys.exit("no frozen pre-registration (PREREG.txt and its sha256): nothing scored")
    want = h.read_text().split()[0]
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != want:
        sys.exit(f"PREREG.txt hashes to {got}, not {want}: nothing scored")
    return got


def provenance(out: Path) -> dict:
    """The identity pass and one clean commit for every arm, or stop."""
    idf = out / "groundhog" / "identity.json"
    if not (idf.is_file() and json.loads(idf.read_text(encoding="utf-8")).get("passed")):
        sys.exit(f"no Groundhog identity pass ({idf}): nothing scored")
    cj = out / "oracle" / "code.json"
    if not cj.is_file():
        sys.exit(f"no {cj}: nothing scored")
    oc = json.loads(cj.read_text(encoding="utf-8"))
    commits = {("oracle", oc["commit"][:8], bool(oc["dirty"]))}
    for m in (out / "groundhog").glob("*/*/*/meta.json"):
        cc = json.loads(m.read_text(encoding="utf-8"))["code_commit"]
        commits.add(("groundhog", cc.split("+")[0][:8], cc.endswith("+dirty")))
    if any(c[2] for c in commits) or len({c[1] for c in commits}) != 1:
        sys.exit(f"the arms were not all built on one clean commit: {sorted(commits)}")
    return {"commit": oc["commit"], "identity": "passed"}


def complete(C: pd.DataFrame, arms, comparator: str, weeks: dict | None, say) -> None:
    """Every arm on the same cells, the comparator's weeks and states as
    registered, and every other arm different from the comparator."""
    keys = {a: set(map(tuple, C[C.arm == a][KEY].astype(str).to_numpy())) for a in arms}
    ref = keys[comparator]
    for a in arms:
        if keys[a] != ref:
            sys.exit(f"{a} is not on {comparator}'s cells ({len(keys[a])} against {len(ref)})")
    c = C[C.arm == comparator]
    if weeks is not None:
        got = {s: int(c[c["season"] == s]["asof"].nunique()) for s in SEASONS}
        if got != weeks:
            sys.exit(f"{comparator}'s weeks per season are {got}, not {weeks}")
    if c.fips.astype(str).nunique() != N_STATES:
        sys.exit(f"{comparator} has {c.fips.nunique()} states, not {N_STATES}")
    base = c.sort_values(KEY).wis.to_numpy()
    for a in arms:
        if a != comparator and np.array_equal(C[C.arm == a].sort_values(KEY).wis.to_numpy(), base):
            sys.exit(f"{a} scores exactly as {comparator} on every cell: not built as an arm")
    say(f"  complete: {len(arms)} arms on the same {len(ref):,} state cells")


def rel(d, num="wis", den="base_wis"):
    d = d[np.isfinite(d[num]) & np.isfinite(d[den])]
    return float(d[num].sum() / d[den].sum()) if len(d) else float("nan")


def lrel(d):
    return rel(d, "log_wis", "base_log_wis")


def diff_ci(a: pd.DataFrame, b: pd.DataFrame, num="wis", den="base_wis") -> tuple:
    """(point, lo, hi) of relWIS(a) less relWIS(b) on the cells both scored."""
    m = a[KEY + [num, den]].merge(b[KEY + [num]], on=KEY, suffixes=("_a", "_b"))
    ok = np.isfinite(m[num + "_a"]) & np.isfinite(m[num + "_b"]) & np.isfinite(m[den])
    m = m[ok]
    if m.empty:
        return float("nan"), float("nan"), float("nan")
    point = float((m[num + "_a"].sum() - m[num + "_b"].sum()) / m[den].sum())
    w = m.groupby(["season", "asof"]).agg(na=(num + "_a", "sum"), nb=(num + "_b", "sum"),
                                         den=(den, "sum")).reset_index()
    rng = np.random.default_rng(SEED)
    groups = [w[w.season == s][["na", "nb", "den"]].to_numpy() for s in SEASONS
              if (w.season == s).any()]
    stats = np.empty(NBOOT)
    for i in range(NBOOT):
        tot = np.zeros(3)
        for arr in groups:
            tot += arr[rng.integers(0, len(arr), len(arr))].sum(axis=0)
        stats[i] = (tot[0] - tot[1]) / tot[2]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return point, float(lo), float(hi)


def us_peaks(truth: dict) -> dict:
    us = {d: v for (f, d), v in truth.items() if str(f) == "US" and np.isfinite(v)}
    out = {}
    for s in SEASONS:
        y = int(s[:4])
        lo, hi = pd.Timestamp(f"{y}-08-01"), pd.Timestamp(f"{y + 1}-07-31")
        sub = {d: v for d, v in us.items() if lo <= d <= hi}
        out[s] = max(sub, key=sub.get)
    return out


def phase_of(season: str, asof: str, peaks: dict) -> str:
    k = (pd.Timestamp(asof) + pd.Timedelta(days=7) - peaks[season]).days
    return "peak" if abs(k) <= 7 else ("run-up" if k < 0 else "decline")


def settled(hub: Path) -> dict:
    t = pd.read_csv(hub / "target-data" / "target-hospital-admissions.csv",
                    dtype={"location": str})
    t["location"] = t.location.str.zfill(2)
    t["value"] = pd.to_numeric(t.value, errors="coerce")
    return {(f, pd.Timestamp(d)): float(v) for f, d, v in zip(t.location, t.date, t.value)}


def h3_over_truth(meds: list, truth: dict) -> pd.DataFrame:
    """meds: (season, asof, fips, arm, h3 median) -> rows with median / truth."""
    rows = []
    for s, asof, f, arm, med in meds:
        y = truth.get((f, pd.Timestamp(asof) + pd.Timedelta(days=28)))
        if y is not None and np.isfinite(y) and y > 0:
            rows.append((s, asof, f, arm, med / y))
    return pd.DataFrame(rows, columns=["season", "asof", "fips", "arm", "ratio"])


def phase_tables(C: pd.DataFrame, M: pd.DataFrame, arms, say) -> dict:
    out = {}
    say("  relWIS natural, all horizons | h3; h3 median over truth (median over state cells)")
    for ph in ("run-up", "peak", "decline"):
        line = f"  {ph:8s}"
        for a in arms:
            d = C[(C.arm == a) & (C.phase == ph)]
            r = M[(M.arm == a) & (M.phase == ph)].ratio.median()
            out[f"{a} {ph}"] = {"all": rel(d), "h3": rel(d[d.horizon == 3]), "h3_med_over_truth": float(r)}
            line += f"  {a} {rel(d):.3f}|{rel(d[d.horizon == 3]):.3f};{r:.2f}"
        say(line + f"   ({len(C[(C.arm == arms[0]) & (C.phase == ph)])} cells)")
    say("  the peak phase by season: relWIS all horizons; h3 median over truth")
    for s in SEASONS:
        line = f"  {s}"
        for a in arms:
            d = C[(C.arm == a) & (C.phase == "peak") & (C.season == s)]
            r = M[(M.arm == a) & (M.phase == "peak") & (M.season == s)].ratio.median()
            out[f"{a} peak {s}"] = {"all": rel(d), "h3_med_over_truth": float(r)}
            line += f"  {a} {rel(d):.3f};{r:.2f}"
        say(line)
    return out


def loso(C: pd.DataFrame, cands, crit, say) -> tuple:
    picks, parts = {}, []
    for s in SEASONS:
        sc = {a: rel(crit(C[(C.arm == a) & (C.season != s)])) for a in cands}
        if not all(np.isfinite(v) for v in sc.values()):
            sys.exit(f"held out {s}: a candidate has no score on the other seasons: {sc}")
        picks[s] = min(cands, key=lambda a: (sc[a], cands.index(a)))
        parts.append(C[(C.arm == picks[s]) & (C.season == s)])
        say(f"  held out {s}: " + ", ".join(f"{a} {sc[a]:.4f}" for a in cands)
            + f" -> {picks[s]}")
    allsc = {a: rel(crit(C[C.arm == a])) for a in cands}
    overall = min(cands, key=lambda a: (allsc[a], cands.index(a)))
    return pd.concat(parts, ignore_index=True), picks, overall


def oracle_cells(out: Path) -> pd.DataFrame:
    from app.core import scoring
    from app.core.oracle import name_to_fips
    truth, n2f = scoring.load_truth()
    assert scoring.TRUTH_SOURCE == "settled", scoring.TRUTH_SOURCE
    parts, meds = [], []
    for s in SEASONS:
        for fp in sorted((out / "oracle" / "arms" / s).glob("*.json.gz")):
            asof = fp.name[:10]
            res = json.load(gzip.open(fp, "rt", encoding="utf-8"))
            for arm, q in res.items():
                df = scoring.score_quantiles(q, asof, n2f, truth)
                if not df.empty:
                    df = df[df.fips != "US"].copy()
                    df["arm"], df["season"], df["asof"] = arm, s, asof
                    parts.append(df)
                for loc, hq in q.items():
                    f = n2f.get(loc)
                    if f and f != "US" and "3" in hq:
                        meds.append((s, asof, f, arm, float(hq["3"]["0.5"])))
    C = pd.concat(parts, ignore_index=True)
    C.to_csv(out / "oracle" / "cells.csv.gz", index=False)
    return C, h3_over_truth(meds, truth), truth


def groundhog_cells(out: Path, r_hub: Path) -> tuple:
    from app.core import groundhog as gh
    n2f = gh._name2fips()
    truth = settled(r_hub)
    parts, meds = [], []
    for a in GH_ARMS:
        for s in SEASONS:
            d = out / "groundhog" / "R" / a / s
            c = pd.read_csv(d / "cells.csv.gz", dtype={"fips": str})
            c["season"], c["arm"] = s, a
            parts.append(c)
            with gzip.open(d / "forecasts.json.gz", "rt", encoding="utf-8") as f:
                F = json.load(f)["forecasts"]
            for asof, locs in F.items():
                for loc, hq in locs.items():
                    fips = n2f.get(loc)
                    if fips and fips != "US" and "3" in hq:
                        meds.append((s, asof, fips, a, float(hq["3"][repr(0.5)])))
    C = pd.concat(parts, ignore_index=True)
    return C, h3_over_truth(meds, truth), truth


def main(out_s: str, r_hub_s: str, n_hub_s: str) -> int:
    sha = frozen()
    out, r_hub, n_hub = Path(out_s), Path(r_hub_s), Path(n_hub_s)
    lines, res = [], {"prereg_sha256": sha, "provenance": provenance(out)}

    def say(s=""):
        print(s, flush=True)
        lines.append(s)

    # ---------------------------------------------------------- the Oracle
    C, M, truth = oracle_cells(out)
    peaks = us_peaks(truth)
    for D in (C, M):
        D["B"] = [(pd.Timestamp(a) + pd.Timedelta(days=7)) >= pd.Timestamp(
            f"{int(s[:4])}-12-01") for s, a in zip(D["season"], D["asof"])]
        D["phase"] = [phase_of(s, a, peaks) for s, a in zip(D["season"], D["asof"])]
    say("THE ORACLE (w 0.25, k 0.7; the weight screen's kept filter samples)")
    say(f"  US peaks: {', '.join(f'{s} {d.date()}' for s, d in peaks.items())}")
    complete(C, OR_ARMS, "O", OR_WEEKS, say)
    n = C.groupby("arm").size()
    say(f"  scored state cells per arm: {sorted(set(n))}; window B (O): "
        f"{int(C[(C.arm == 'O') & C.B].shape[0])}")
    res["oracle"] = {"arms": {}}
    say("  arm: A natural / log / cov95 | B natural / log / cov95 | B h2-h3 | by season (A)")
    for a in OR_ARMS:
        d = C[C.arm == a]
        b = d[d.B]
        row = {"A": rel(d), "A_log": lrel(d), "A_cov95": float(d.cov95.mean()),
               "B": rel(b), "B_log": lrel(b), "B_cov95": float(b.cov95.mean()),
               "B_h23": rel(b[b.horizon.isin((2, 3))]),
               **{s: rel(d[d.season == s]) for s in SEASONS}}
        res["oracle"]["arms"][a] = row
        say(f"  {a:4s} {row['A']:.4f} / {row['A_log']:.4f} / {row['A_cov95']:.3f} | "
            f"{row['B']:.4f} / {row['B_log']:.4f} / {row['B_cov95']:.3f} | {row['B_h23']:.4f} | "
            + " ".join(f"{row[s]:.4f}" for s in SEASONS))
    say("  arm less O: A natural; B natural; B h2-h3 natural; A log (points, [95%])")
    for a in OR_ARMS[1:]:
        d, o = C[C.arm == a], C[C.arm == "O"]
        e1 = diff_ci(d, o)
        e2 = diff_ci(d[d.B], o[o.B])
        e3 = diff_ci(d[d.B & d.horizon.isin((2, 3))], o[o.B & o.horizon.isin((2, 3))])
        e4 = diff_ci(d, o, "log_wis", "base_log_wis")
        res["oracle"]["arms"][a]["less_O"] = {"A": e1, "B": e2, "B_h23": e3, "A_log": e4}
        say(f"  {a:4s} " + "; ".join(f"{p:+.4f} [{lo:+.4f}, {hi:+.4f}]" for p, lo, hi in (e1, e2, e3, e4)))
    say("\n  THE RULE: leave one season out, the arm (O included) with the lowest window-B")
    say("  h2-h3 natural relWIS on the other two seasons (ties: the order O, S05, S1, B05, B1)")
    comp, picks, overall = loso(C[C.B], OR_CANDS,
                                lambda d: d[d.horizon.isin((2, 3))], say)
    picks_all = {s: picks[s] for s in SEASONS}
    compA = pd.concat([C[(C.arm == picks[s]) & (C.season == s)] for s in SEASONS])
    o = C[C.arm == "O"]
    ta = diff_ci(compA[compA.B & compA.horizon.isin((2, 3))], o[o.B & o.horizon.isin((2, 3))])
    tb = diff_ci(compA, o)
    tc = diff_ci(compA, o, "log_wis", "base_log_wis")
    pk = C[(C.arm == overall) & C.B]
    cov_c, cov_o = float(pk.cov95.mean()), float(o[o.B].cov95.mean())
    tests = {"(a) B h2-h3 natural, upper end < 0": ta[2] < 0,
             "(b) A natural, upper end <= +0.005": tb[2] <= 0.005,
             "(c) A log, point <= +0.005": tc[0] <= 0.005,
             f"(d) {overall}'s B 95% coverage >= O's - 0.010": cov_c >= cov_o - 0.010}
    say(f"  composite less O: (a) {ta[0]:+.4f} [{ta[1]:+.4f}, {ta[2]:+.4f}]; "
        f"(b) {tb[0]:+.4f} [{tb[1]:+.4f}, {tb[2]:+.4f}]; (c) {tc[0]:+.4f}; "
        f"(d) {cov_c:.3f} against {cov_o:.3f}")
    for k, v in tests.items():
        say(f"    {k}: {'holds' if v else 'FAILS'}")
    passed = overall != "O" and all(tests.values())
    say(f"  -> {'PASSES' if passed else 'fails'}; picked on all three seasons: {overall}")
    res["oracle"]["rule"] = {"picks": picks_all, "overall": overall, "a": ta, "b": tb,
                             "c": tc, "d": [cov_c, cov_o],
                             "tests": tests, "passes": passed}
    say("\n  BESIDE THE RULE: phases")
    res["oracle"]["phases"] = phase_tables(C, M, OR_ARMS, say)
    say("  by horizon, window B natural relWIS:")
    for a in OR_ARMS:
        b = C[(C.arm == a) & C.B]
        say(f"  {a:4s} " + " ".join(f"h{h} {rel(b[b.horizon == h]):.4f}" for h in range(4)))
    # the stage draw's records: per arm and phase, the state half-draws
    # weighted, fallen back to the registered draw (effective donors under
    # 30), or registered (no target stage, too few readable donors)
    draws = {}
    for s in SEASONS:
        for fp in sorted((out / "oracle" / "draws" / s).glob("*.json.gz")):
            ph = phase_of(s, fp.name[:10], peaks)
            D = json.load(gzip.open(fp, "rt", encoding="utf-8"))
            for arm, locs in D.items():
                if arm == "O":
                    continue
                t = draws.setdefault(arm, {}).setdefault(
                    ph, {"weighted": 0, "fallback": 0, "registered": 0})
                for r in locs.values():
                    for h in ("adm", "aux"):
                        v = r.get(h)
                        if isinstance(v, dict):
                            t["fallback" if v["fallback"] else "weighted"] += 1
                        elif v is not None:
                            t["registered"] += 1
    say("  the stage draw's state half-draws, weighted / fallen back / registered:")
    for arm in OR_ARMS[1:]:
        say(f"  {arm:4s} " + "  ".join(
            f"{ph} {v['weighted']}/{v['fallback']}/{v['registered']}"
            for ph, v in ((p, draws.get(arm, {}).get(p, {"weighted": 0, "fallback": 0,
                                                          "registered": 0}))
                          for p in ("run-up", "peak", "decline"))))
    res["oracle"]["draws"] = draws

    # -------------------------------------------------------- the Groundhog
    G, GM, gtruth = groundhog_cells(out, r_hub)
    gpeaks = us_peaks(gtruth)
    G["month"] = pd.to_datetime(G["asof"]).dt.month
    for D in (G, GM):
        D["phase"] = [phase_of(s, a, gpeaks) for s, a in zip(D["season"], D["asof"])]
    GM["month"] = pd.to_datetime(GM["asof"]).dt.month
    US = G[G.fips.astype(str) == "US"]
    G = G[G.fips.astype(str) != "US"]
    nd = lambda d: d[d.month.isin((11, 12))]
    say("\nTHE GROUNDHOG (the shipped Groundhog with one change; R at hub 3a83d410)")
    say(f"  US peaks: {', '.join(f'{s} {d.date()}' for s, d in gpeaks.items())}")
    complete(G, GH_ARMS, "G", None, say)
    res["groundhog"] = {"arms": {}}
    say("  arm: ALL natural / log / cov95 | ND h2-h3 | ALL by season | US ALL")
    for a in GH_ARMS:
        d = G[G.arm == a]
        row = {"ALL": rel(d), "ALL_log": lrel(d), "ALL_cov95": float(d.cov95.mean()),
               "ND_h23": rel(nd(d)[nd(d).horizon.isin((2, 3))]),
               **{s: rel(d[d.season == s]) for s in SEASONS},
               "US": rel(US[US.arm == a])}
        res["groundhog"]["arms"][a] = row
        say(f"  {a:4s} {row['ALL']:.4f} / {row['ALL_log']:.4f} / {row['ALL_cov95']:.3f} | "
            f"{row['ND_h23']:.4f} | " + " ".join(f"{row[s]:.4f}" for s in SEASONS)
            + f" | {row['US']:.4f}")
    say("  arm less G: ND h2-h3 natural; ALL natural; ALL log")
    g = G[G.arm == "G"]
    for a in GH_ARMS[1:]:
        d = G[G.arm == a]
        e1 = diff_ci(nd(d)[nd(d).horizon.isin((2, 3))], nd(g)[nd(g).horizon.isin((2, 3))])
        e2 = diff_ci(d, g)
        e3 = diff_ci(d, g, "log_wis", "base_log_wis")
        res["groundhog"]["arms"][a]["less_G"] = {"ND_h23": e1, "ALL": e2, "ALL_log": e3}
        say(f"  {a:4s} " + "; ".join(f"{p:+.4f} [{lo:+.4f}, {hi:+.4f}]" for p, lo, hi in (e1, e2, e3)))
    say("\n  THE RULE (the base screen's): leave one season out, the arm (G included) with the")
    say("  lowest ND h2-h3 natural relWIS on the other two seasons (ties: the order G, L05, L1,")
    say("  LB05, LB1)")
    _, gpicks, goverall = loso(G, GH_CANDS, lambda d: nd(d)[nd(d).horizon.isin((2, 3))], say)
    gcomp = pd.concat([G[(G.arm == gpicks[s]) & (G.season == s)] for s in SEASONS])
    ga = diff_ci(nd(gcomp)[nd(gcomp).horizon.isin((2, 3))], nd(g)[nd(g).horizon.isin((2, 3))])
    gb = diff_ci(gcomp, g)
    gc = diff_ci(gcomp, g, "log_wis", "base_log_wis")
    gcov = float(G[G.arm == goverall].cov95.mean())
    gtests = {"(a) ND h2-h3 natural, upper end < 0": ga[2] < 0,
              "(b) ALL natural, upper end <= +0.005": gb[2] <= 0.005,
              "(c) ALL log, point <= +0.005": gc[0] <= 0.005,
              f"(d) {goverall}'s ALL 95% coverage >= 0.90": gcov >= 0.90}
    say(f"  composite less G: (a) {ga[0]:+.4f} [{ga[1]:+.4f}, {ga[2]:+.4f}]; "
        f"(b) {gb[0]:+.4f} [{gb[1]:+.4f}, {gb[2]:+.4f}]; (c) {gc[0]:+.4f}; (d) {gcov:.3f}")
    for k, v in gtests.items():
        say(f"    {k}: {'holds' if v else 'FAILS'}")
    gpassed = goverall != "G" and all(gtests.values())
    say(f"  -> {'PASSES' if gpassed else 'fails'}; picked on all three seasons: {goverall}")
    res["groundhog"]["rule"] = {"picks": gpicks, "overall": goverall, "a": ga, "b": gb,
                                "c": gc, "d": gcov, "tests": gtests, "passes": gpassed}
    say("\n  BESIDE THE RULE: phases")
    res["groundhog"]["phases"] = phase_tables(G, GM, GH_ARMS, say)
    say("  by horizon, ND natural relWIS:")
    for a in GH_ARMS:
        d = nd(G[G.arm == a])
        say(f"  {a:4s} " + " ".join(f"h{h} {rel(d[d.horizon == h]):.4f}" for h in range(4)))
    # round 2026-12-05, as the base screen read it
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "base_score", HERE.parent / "model-groundhog-base-screen-2026-12" / "score.py")
    BS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(BS)
    from app.core import groundhog as gh
    n2f = gh._name2fips()
    say("\n  ROUND 2026-12-05 (as-of 2026-11-28), not scored: US h3 median, over the last "
        "count, over the US record; states' weekly growth to h3 median [10%, 90%]; "
        "states above their record at h3")
    res["groundhog"]["N"] = {}
    for a in GH_ARMS:
        r = BS.n_readout(out / "groundhog", a, n_hub, n2f)
        res["groundhog"]["N"][a] = r
        if r is None:
            say(f"  {a:4s} not run")
            continue
        u = r["us"]
        say(f"  {a:4s} {u['h3_median']:,.0f}, {u['h3_over_last']:.2f}x, "
            f"{u['h3_over_record']:.2f}x; {r['weekly_growth_median']:.3f} "
            f"[{r['weekly_growth_p10_p90'][0]:.3f}, {r['weekly_growth_p10_p90'][1]:.3f}]; "
            f"{len(r['states_above_record'])}")

    (out / "scores.json").write_text(json.dumps(res, indent=1, default=str) + "\n",
                                     encoding="utf-8")
    (out / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
