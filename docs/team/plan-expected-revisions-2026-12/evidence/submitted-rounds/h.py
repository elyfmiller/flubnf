"""(1) perfect knowledge in the 27 replay weeks; (2) where the submitted files lose to the ensemble: over, under, spread by horizon; (3) this season's replay at the 12-26 settings against the submitted files and the ensemble on the same cells."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/"; sys.path.insert(0,S+'corrective/G')
import g as Q, pandas as pd, numpy as np, glob, json
src=open(S+'corrective/D/scale.py').read().split("wis=lambda")[0]; exec(src)
S+='/'; wis=Q.wis; tr=Q.Y
N2=pd.read_csv(S+'round-2026-12-26/truth_1223.csv',dtype={'location':str}).drop_duplicates('location').set_index('location_name').location
R=grid('raw'); X=pd.read_pickle(D+'scale.pkl').set_index(['T','loc','h'])
rp={T:d.assign(date=d.date.astype(str).str[:10]).query('date==@T').set_index('location').value.astype(float) for T,d in rel.items()}
def pf(T,l):
    a,b=rp[T].get(N2[l],np.nan),tr.get((N2[l],T),np.nan); return float(np.clip(b/a,.5,2)) if a>=10 and b==b else 1.
R['perfect']=[wis(k,v*pf(T,l),y) for T,l,k,v,y in zip(R['T'],R['loc'],R.k,R.v,R.y)]; Z=X.join(R.set_index(['T','loc','h']).perfect); Z=Z.reset_index(); p=Z[Z.season<'2026']
r=lambda d:pd.Series({c:round(d[c].sum()/d.raw.sum(),3) for c in ('scaled','flat110','perfect')})
print('(1) replays'); print(pd.DataFrame({'all':r(Z),**{s:r(d) for s,d in Z.groupby('season')},**{f'h{h}':r(d) for h,d in Z.groupby('h')},'peak 2+ ahead':r(p[p.k>=2]),'near':r(p[p.k.between(-2,1)]),'3+ after':r(p[p.k<=-3])}).T.to_string())
def parts(k,v,y):
    n=len(k)//2; m=v[n]; a=2*k[:n]; lo,hi=v[:n],v[::-1][:n]; W=n+.5
    return dict(spread=(a/2*(hi-lo)).sum()/W,over=((lo-y).clip(0)).sum()/W+.5*max(m-y,0)/W,under=((y-hi).clip(0)).sum()/W+.5*max(y-m,0)/W)
O,E_,H=Q.load('NAU_PyBNF-OracleSIHRS'),Q.load('FluSight-ensemble'),Q.load('NAU_PyBNF-GroundHogCGR'); o=[]
for (rd,l,h),(k,v) in O.items():
    d=Q.wk(rd,h); y=tr.get((l,d),np.nan); e=E_.get((rd,l,h))
    if l=='US' or d>'2026-12-12' or not y==y or e is None: continue
    a,b=parts(k,v,y),parts(*e,y); assert abs(sum(a.values())-wis(k,v,y))<1e-6*max(1,y),(a,wis(k,v,y)); o.append(dict(r=rd,l=l,h=h,**{'o_'+i:j for i,j in a.items()},**{'e_'+i:j for i,j in b.items()},w=wis(k,v,y),e=wis(*e,y),lr=np.log((v[11]+1)/(e[1][11]+1))))
x=pd.DataFrame(o); x.to_pickle(S+'corrective/G/parts.pkl')
t=lambda g:pd.Series({'ours/ens':g.w.sum()/g.e.sum(),**{f'{i} (ours, ens)':f"{g['o_'+i].sum()/g.e.sum():.2f}, {g['e_'+i].sum()/g.e.sum():.2f}" for i in ('spread','over','under')},'median ours/ens':np.exp(g.lr.median())})
print('\n(2) Oracle as submitted against the ensemble, states; parts as share of the ensemble score'); print(x.groupby('h').apply(t).to_string()); print(x.groupby('r').apply(t).to_string())
b=x.groupby('l').apply(lambda g:g.w.sum()-g.e.sum()).sort_values(ascending=False); print('states with the largest loss',{l:round(v) for l,v in b.head(10).items()},'total',round(b.sum()))
o=[]
for T,l,h,y,k,v in R[['T','loc','h','y','k','v']].itertuples(index=False):
    if T<'2026-10-01': continue
    key=(Q.wk(T,1),N2[l],h); 
    if key in O and key in E_: o.append((T,h,wis(k,v,y),wis(*O[key],y),wis(*E_[key],y)))
z=pd.DataFrame(o,columns=['T','h','new','sub','ens']); f=lambda d:pd.Series({'12-26 settings / ens':d.new.sum()/d.ens.sum(),'submitted / ens':d['sub'].sum()/d.ens.sum(),'n':len(d)}).round(2)
print('\n(3) same cells, 24 states'); print(f(z).to_dict()); print(z.groupby('h').apply(f).to_string()); print(z.groupby('T').apply(f).to_string())
