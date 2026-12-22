"""Go / hold for replacing a round's submitted files with ones staged on a later field.
Both stagings come from stage_round.sh with the SAME settings file, so only the field differs.

Usage: python -I refresh_gate.py <submitted_dir> <refreshed_dir> <round YYYY-MM-DD>
Per model prints NO CHANGE, GO or HOLD with every reason. HOLD keeps the submitted file.
Limits: hub check GREEN, no population flag, gate exit 0, no red flag, no median above a
record; the checks were run on this very file (sha256 in check.txt, both stagings); at least 5
leading teams in, and no fewer leading teams or teams than before; every US median, and at each
horizon the sum of state medians over the locations in both files, within 15% of the submitted;
no median of the ten largest states (by submitted h0) moved by more than half (over 1.5x or
under 1/1.5); elsewhere no median over 2x or under 1/2, and at most 10 targets over 1.5x either way;
the US 97.5% quantile, and the state sum of it, within 1.5x at each horizon; at most 20 state targets lost; no location left out by name is back.
Anything other than a printed GO counts as HOLD, a crash included.
The pull request's state, the independent review and the time limit are checked by hand."""
import glob, hashlib, re, sys
import pandas as pd
old, new, rnd = sys.argv[1:4]
MAX_US, MAX_LOST, MAX_STATE = 0.15, 20, 1.5
path = lambda d, m: glob.glob(f"{d}/{m}/NAU*/{rnd}-*.csv")[0]
def same_file(d, m):
    return hashlib.sha256(open(path(d, m), "rb").read()).hexdigest() in open(f"{d}/{m}/check.txt").read()
def teams(d, m): return int(re.search(r"teams in: (\d+)", open(f"{d}/{m}/pick.txt").read()).group(1))
def load(d, m):
    x = pd.read_csv(path(d, m), dtype={"location": str, "output_type_id": str})
    x["horizon"] = x.horizon.astype(int); return x
def leaders(d, m): return int(re.search(r"leading teams in: (\d+)", open(f"{d}/{m}/pick.txt").read()).group(1))
def named_out(d, m):
    g = re.search(r"out: (.*)", open(f"{d}/{m}/plan.txt").read()); return set(re.findall(r"(\w\w) \(left out by list\)", g.group(1))) if g else set()
code = 0
for m, name in (("O", "Oracle"), ("G", "Groundhog")):
    a, b = load(old, m), load(new, m); why = []
    if a.equals(b): print(f"{name}: NO CHANGE"); continue
    c = open(f"{new}/{m}/check.txt").read()
    for pat, lab in ((r"^hub check: GREEN", "hub check"), (r"^population share: no flag", "population share"), (r"^gate: exit 0", "gate"),
                     (r"^red flag .*: none", "red flag"), (r"median above the location's record: 0\b", "median above a record")):
        if not re.search(pat, c, re.M): why.append(f"{lab} not clean")
    for d, lab in ((old, "submitted"), (new, "refreshed")):
        if not same_file(d, m): why.append(f"check.txt is not of the {lab} file")
    if b.value.isna().any(): why.append("blank values")
    if teams(new, m) < teams(old, m): why.append(f"teams in {teams(old, m)} -> {teams(new, m)}")
    la, lb = leaders(old, m), leaders(new, m)
    if lb < 5 or lb < la: why.append(f"leading teams in {la} -> {lb}")
    med = lambda x, q=0.5: x[x.output_type_id.astype(float) == q].set_index(["location", "horizon"]).value.astype(float)
    ma, mb = med(a), med(b)
    if ma.isna().any() or mb.isna().any(): print(f"{name}: HOLD; blank medians"); code = 1; continue
    ua, ub = (z.xs("US") if "US" in z.index.get_level_values(0) else pd.Series(dtype=float) for z in (ma, mb))
    if set(ua.index) != set(ub.index): why.append(f"US horizons {sorted(ua.index)} -> {sorted(ub.index)}")
    ch = (ub / ua - 1).dropna()
    if (ch.abs() > MAX_US).any(): why.append(f"US median moves {ch.abs().max():.0%}")
    st = lambda z: {k for k in z.index if k[0] not in ("US", "72")}
    sa, sb = st(ma), st(mb)
    if len(sa - sb) > MAX_LOST: why.append(f"state targets lost {len(sa - sb)}")
    both = pd.DataFrame({"a": ma, "b": mb}).dropna(); both = both[both.index.isin(sa & sb)]
    tot = both.groupby(level="horizon").sum(); tc = tot.b / tot.a - 1
    if (tc.abs() > MAX_US).any(): why.append(f"state sum moves {[f'h{h} {v:+.0%}' for h, v in tc.items() if abs(v) > MAX_US]}")
    big = both.xs(0, level="horizon").a.nlargest(10).index
    far = lambda z, k: (z > k) | (z < 1 / k)
    r = both.b / both.a; o = r[~r.index.get_level_values(0).isin(big)]
    if far(o, 2.0).any(): why.append("states move over 2x: " + ", ".join(f"{l} h{h} {v:.2f}x" for (l, h), v in o[far(o, 2.0)].items()))
    if far(o, 1.5).sum() > 10: why.append(f"{far(o, 1.5).sum()} smaller-state targets move over 1.5x")
    hi = pd.DataFrame({"a": med(a, 0.975), "b": med(b, 0.975)}).dropna(); u = hi[hi.index.get_level_values(0) == "US"].groupby(level="horizon").sum()
    hs = hi[hi.index.isin(sa & sb)].groupby(level="horizon").sum()
    for z, lab in ((u.b / u.a, "US"), (hs.b / hs.a, "state sum")):
        if far(z, 1.5).any(): why.append(f"{lab} 97.5% moves {z[far(z, 1.5)].round(2).to_dict()}")
    r = r[r.index.get_level_values(0).isin(big) & ((r > MAX_STATE) | (r < 1 / MAX_STATE))]
    if len(r): why.append("large states move: " + ", ".join(f"{l} h{h} {v:.2f}x" for (l, h), v in r.items()))
    back = named_out(old, m) & {k[0] for k in sb}
    if back: why.append(f"left-out locations back: {sorted(back)}")
    print(f"{name}: {'HOLD' if why else 'GO'}; leading teams {la} -> {lb}; state targets {len(sa)} -> {len(sb)} (+{len(sb - sa)} -{len(sa - sb)}); "
          f"US medians {[round(x) for x in ua]} -> {[round(x) for x in ub]}" + ("; " + "; ".join(why) if why else ""))
    if why: code = 1
sys.exit(code)
