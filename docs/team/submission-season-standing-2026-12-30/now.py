"""This season's standing on the truth of 12-30, by last target week; states with PR and DC. Pairwise relative WIS as the hub's report does (teams with 75% or more of the cells)."""
import sys,glob,os; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np
a=pd.read_pickle(S+'/round-2026-12-26/cells.pkl'); qc=[c for c in a.columns if c[0]=='q' and c[1].isdigit()]; q=np.array([float(c[1:]) for c in qc])
fs=glob.glob(S+'/round-2027-01-02/season/2026-12-26-*.csv')+glob.glob(S+'/round-2026-12-26/field/*.csv')+glob.glob(S+'/round-2026-12-26/field/*.parquet'); o=[]
for p in fs:
    d=pd.read_parquet(p) if p.endswith('parquet') else pd.read_csv(p,dtype=str)
    d=d[(d.output_type.astype(str)=='quantile')&(d.target=='wk inc flu hosp')]; d=d[d.horizon.astype(float).astype(int).between(0,3)] if len(d) else d
    if not len(d): continue
    d=pd.DataFrame(dict(location=d.location.astype(str).str.zfill(2),horizon=d.horizon.astype(float).astype(int),k=d.output_type_id.astype(float).round(3),v=d.value.astype(float))); x=d.pivot_table(index=['location','horizon'],columns='k',values='v')
    x=x.reindex(columns=[round(i,3) for i in q]); x.columns=qc; x=x.reset_index(); x['round']='2026-12-26'; x['model']=os.path.basename(p)[11:].rsplit('.',1)[0]; o.append(x)
b=pd.concat(o); b['target']=(pd.Timestamp('2026-12-26')+pd.to_timedelta(7*b.horizon,unit='D')).dt.strftime('%Y-%m-%d')
O,G,E='NAU_PyBNF-OracleSIHRS','NAU_PyBNF-GroundHogCGR','FluSight-ensemble'
hub='/home/user/flusight-forecast-hub'; import subprocess,io
for m in (O,G):
    if m not in set(b.model): print('adding',m)
a=pd.concat([a,b]); a=a[a.location!='US']; a.horizon=a.horizon.astype(int)
t=pd.read_csv(S+'/round-2027-01-02/truth_1230.csv',dtype={'location':str}).set_index(['date','location']).value
y=t.reindex(pd.MultiIndex.from_arrays([a.target,a.location])).to_numpy(float)[:,None]; V=a[qc].to_numpy(float)
a['w']=(2*np.maximum(q*(y-V),(q-1)*(y-V))).mean(1); a=a[a.w.notna()]; a[['round','model','location','horizon','target','w']].to_pickle(S+'/round-2027-01-02/season/now.pkl')
def pw(g):
    m=g.pivot_table(index=['round','location','horizon'],columns='model',values='w'); b=m['FluSight-baseline'].notna(); m=m[[x for x in m if m.loc[b,x].notna().mean()>=.75]]; M=m.to_numpy(float); ok=(~np.isnan(M)).astype(float); s=np.nan_to_num(M).T@ok; r=pd.Series(np.exp(np.log(s/s.T).mean(1)),index=m.columns); return r/r['FluSight-baseline']
print(sorted(set(a[a['round']=='2026-12-26'].model)&{O,G}))
for T in ('2026-11-28','2026-12-05','2026-12-12','2026-12-19','2026-12-26'):
    r=pw(a[a.target<=T]); k=r.rank(); print('through',T,len(r),'teams |',*(f'{n} {r[m]:.3f} ({k[m]:.0f})' for n,m in (('Oracle',O),('Groundhog',G),('ensemble',E)) if m in r),'| middle',round(r.median(),3))
for T in ('2026-12-05','2026-12-12','2026-12-19','2026-12-26'):
    r=pw(a[a.target==T]); k=r.rank(); print('target week only',T,len(r),*(f'{n} {r[m]:.3f} ({k[m]:.0f})' for n,m in (('Oracle',O),('Groundhog',G),('ensemble',E)) if m in r))
for r_ in sorted(a['round'].unique()):
    r=pw(a[a['round']==r_]); k=r.rank(); print('round',r_,len(r),*(f'{n} {r[m]:.3f} ({k[m]:.0f})' for n,m in (('Oracle',O),('Groundhog',G),('ensemble',E)) if m in r))
