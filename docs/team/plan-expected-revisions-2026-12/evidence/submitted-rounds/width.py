"""Stored replays at the 12-26 settings (narrowing 0.7), each quantile's log-distance from the median times c: is the band still too wide? c 1 is as run; 1/0.7=1.43 is no narrowing. Exploratory."""
import sys; S0="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/"
src=open(S0+'corrective/D/scale.py').read().split("X=R[")[0]; exec(src)
def nar(v,c): m=v[len(v)//2]; return (m+1)*((v+1)/(m+1))**c-1
R=grid('raw'); R['s']=[('2024-25' if T<'2025-08' else '2025-26' if T<'2026-08' else '2026-27') for T in R['T']]
C=[1.43,1.2,1.0,.85,.7,.55]
for c in C: R[c]=[wis(k,nar(v,c),y) for k,v,y in zip(R.k,R.v,R.y)]
r=lambda d:pd.Series({f'{c}':round(d[c].sum()/d[1.0].sum(),3) for c in C})
print(R.groupby(['s','h']).apply(r).to_string()); print(R.groupby('s').apply(r).to_string()); print('all',r(R).to_dict())
at=lambda k,v,q:v[np.abs(k-q).argmin()]
cov=lambda d,a:np.mean([at(k,v,a)<=y<=at(k,v,1-a) for k,v,y in zip(d.k,d.v,d.y)])
print('coverage 50% / 95% as run'); print(R.groupby(['s','h']).apply(lambda d:pd.Series({'50':round(cov(d,.25),2),'95':round(cov(d,.025),2)})).unstack().to_string())
sys.path.insert(0,S0+'corrective/G'); import g as Q
for m in ('NAU_PyBNF-OracleSIHRS','FluSight-ensemble'):
    o=[(h,at(k,v,.25)<=Q.Y.get((l,Q.wk(r_,h)),np.nan)<=at(k,v,.75),at(k,v,.025)<=Q.Y.get((l,Q.wk(r_,h)),np.nan)<=at(k,v,.975)) for (r_,l,h),(k,v) in Q.load(m).items() if l!='US' and Q.wk(r_,h)<='2026-12-12']
    print(m,'this season as submitted, coverage 50/95',pd.DataFrame(o,columns=['h','50','95']).groupby('h').mean().round(2).to_dict('index'))
