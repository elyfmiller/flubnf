from cand import *
H={"Thanksgiving week":["2024-11-30","2025-11-29","2026-11-28"],"week before Christmas":["2023-12-16","2024-12-21","2025-12-20","2026-12-19"],"Christmas week":["2023-12-23","2024-12-28","2025-12-27"],"New Year week":["2023-12-30","2025-01-04","2026-01-03"]}
for k,v in H.items():
    for T in v:
        t=TRUTH[("US",T)]; r=V[T][("US",T)]; f=factors("P1",T)[0]
        b=[(TRUTH.get((l,T),np.nan),x) for l,x in week(T,T).items() if l!="US" and x>=20]; b=[(t1,x) for t1,x in b if t1==t1]
        e0=sum(abs(x-t1) for t1,x in b)/sum(t1 for t1,x in b); e1=sum(abs(x*f-t1) for t1,x in b)/sum(t1 for t1,x in b)
        print(f"{k:22s} {T} US first {r:.0f} truth/first {t/r:.3f} P1 {f:.3f}  states err raw {e0:.3f} P1 {e1:.3f}")
# spread of truth/first (US) in ordinary and holiday weeks, seasons after 2024-11
h={T for v in H.values() for T in v}; x=[(T in h,TRUTH[("US",T)]/V[T][("US",T)]/factors("P1",T)[0]) for T in REL if "2024-11-30"<T<="2026-11-21"]
for q in (True,False): z=np.log([b for a,b in x if a==q]); print("holiday" if q else "other","n",len(z),"log(truth/corrected) mean %.3f sd %.3f"%(z.mean(),z.std()))
# F0 by season start: what the last pairs of the season before would have given
for T in ("2025-06-14","2026-07-04"): print(T,[round(x,3) for x in factors("P1",T)])
# direction near the turn: US newest-week change reported, corrected, true
for T in REL:
    if T[5:7] in("12","01","02") and T>"2024-11":
        r,p=V[T][("US",T)],V[T][("US",wk(T,1))]; c=corrected("P1",T); print(T,"US change reported %+.1f%% corrected %+.1f%% true %+.1f%%"%tuple(100*x-100 for x in (r/p,c[("US",T)]/c[("US",wk(T,1))],TRUTH[("US",T)]/TRUTH[("US",wk(T,1))])))
