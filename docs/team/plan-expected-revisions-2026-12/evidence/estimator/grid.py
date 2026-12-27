from cand import *
import collections
def links2(asof,n,agg,win):
    ps=pairs(asof,win)[:n]
    if len(ps)<min(3,n): return [None]*4
    out=[]
    for j in range(4):
        X=[tuple(z.sum() for z in joined(a,b,wk(a,j))) for a,b in ps]; X=[z for z in X if z[0]>0]
        if len(X)<min(3,n): return [None]*4
        r=[y/x for x,y in X]; out.append(float(np.median(r) if agg=="median" else np.mean(r) if agg=="mean" else sum(y for x,y in X)/sum(x for x,y in X)))
    return out
sea=lambda s:int(s[:4])-(s[5:7]<'08')
def ev(fun):
    o=collections.defaultdict(lambda:[0,0,[],0])
    for a in REL:
        if a<"2024-11-23" or (a>"2026-11-21"): continue
        F=fun(a)
        for l,v in week(a,a).items():
            t=TRUTH.get((l,a),np.nan)
            if t!=t: continue
            c=rnd(v*F[0]); s=sea(a)
            if l=="US": o[s][2].append(abs(math.log(c/t)))
            elif v>=20: o[s][0]+=abs(c-t); o[s][1]+=t; o[s][3]+=c
    return [f"{o[s][0]/o[s][1]:.4f}/{np.mean(o[s][2]):.4f}/{o[s][3]/o[s][1]:.3f}" for s in (2024,2025,2026)]
print("lag 0: sum abs err (20+) / US mean abs log / bias, 2024-25 2025-26 2026-27")
print("none",ev(lambda a:[1]*4))
for win,n,agg in [(8,1,"median"),(8,2,"mean"),(8,3,"median"),(8,4,"median"),(8,4,"mean"),(8,4,"sum"),(8,6,"median"),(8,8,"median"),(12,8,"mean"),(8,8,"sum")]:
    print(win,n,agg,ev(lambda a:cum(links2(a,n,agg,win))))
for c in (1.05,1.08,1.10,1.12,1.15): print("constant",c,ev(lambda a:[c]*4))
