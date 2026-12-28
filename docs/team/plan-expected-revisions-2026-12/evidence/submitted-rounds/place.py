import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np
D=S+'/round-2026-12-26/'; a=pd.read_pickle(D+'cells.pkl'); a=a[(a.location!='US')&(a.target<='2026-12-12')].copy()
F={'2026-10-24':1.079,'2026-10-31':1.073,'2026-11-07':1.080,'2026-11-14':1.085,'2026-11-21':1.084,'2026-11-28':1.086,'2026-12-05':1.092,'2026-12-12':1.098,'2026-12-19':1.103}
qc=[c for c in a.columns if c[0]=='q' and c[1].isdigit()]; q=np.array([float(c[1:]) for c in qc]); t=pd.read_csv(D+'truth_1223.csv',dtype={'location':str}).set_index(['date','location']).value; y=t.reindex(pd.MultiIndex.from_arrays([a.target,a.location])).to_numpy(float)[:,None]
O,G,E='NAU_PyBNF-OracleSIHRS','NAU_PyBNF-GroundHogCGR','FluSight-ensemble'
def w(V): return (2*np.maximum(q*(y-V),(q-1)*(y-V))).mean(1)
V=a[qc].to_numpy(float); a['w']=w(V); fac=a['round'].map(F).fillna(1).to_numpy(); own=a.model.isin([O,G]).to_numpy(); a['r']=w(V*np.where(own,fac,1)[:,None])
def pw(g,c):
    m=g.pivot_table(index=['round','location','horizon'],columns='model',values=c); b=m['FluSight-baseline'].notna(); m=m[[x for x in m if m.loc[b,x].notna().mean()>=.75]]; M=m.to_numpy(float); ok=(~np.isnan(M)).astype(float); s=np.nan_to_num(M).T@ok; r=pd.Series(np.exp(np.log(s/s.T).mean(1)),index=m.columns); return r/r['FluSight-baseline']
for n,g in (('all horizons',a),*[(f'h{h}',d) for h,d in a.groupby('horizon')]):
    x,z=pw(g,'w'),pw(g,'r'); print(n,len(x),'teams | Oracle',round(x[O],3),int(x.rank()[O]),'raised',round(z[O],3),int(z.rank()[O]),'| Groundhog',round(x[G],3) if G in x else '-',int(x.rank()[G]) if G in x else '-','raised',round(z[G],3) if G in z else '-',int(z.rank()[G]) if G in z else '-','| ens',round(x[E],3),int(x.rank()[E]),'| middle team',round(x.median(),3))
