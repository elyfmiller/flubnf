import sys,glob,os; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
import pandas as pd,numpy as np
pd.set_option('display.width',200); D=S+'/round-2026-12-26/'; F=sys.argv[1]
GN='2026-12-26-NAU_PyBNF-GroundHogCGR.csv'; ON='2026-12-26-NAU_PyBNF-OracleSIHRS.csv'
LEAD='NAU-ABERT,UMass-axial_r2,LUcompUncertLab-puca,UGA_flucast-Scenariocast,NAU-vulPES,Gatech-ensemble_prob,UMass-flusion,NU-EMBERS,PSI-PROF_MOA,Epistorm-Ensemble_Flu'.split(',')
R=lambda p:pd.read_csv(p,dtype={'location':str,'output_type_id':str},low_memory=False)
def Q(d):
    d=d[(d.target=='wk inc flu hosp')&(d.output_type=='quantile')]; d=d.assign(l=pd.to_numeric(d.output_type_id).round(3),horizon=d.horizon.astype(int)); return d[d.horizon.between(0,3)].pivot_table(index=['location','horizon'],columns='l',values='value')
gs=[Q(R(D+f'deep/corr/gh/{k}/'+GN)) for k in ('G05','G05T20')]; gc=(gs[0]+gs[1])/2
g=Q(R(glob.glob(D+'in/GAVG/**/'+GN,recursive=True)[0])); o=Q(R(D+'in/O05/'+ON))
X={'O committed run':o,'O all x1.117':o*1.117,'O h0 only x1.117':o.where(o.index.get_level_values(1)[:,None]!=0,o*1.117) if False else pd.concat([o[o.index.get_level_values(1)==0]*1.117,o[o.index.get_level_values(1)>0]]).sort_index(),'G committed run':g,'G corrected data':gc}
L={k:Q(R(f'{F}/2026-12-26-{k}.csv')) for k in LEAD}; allt={}
for p in glob.glob(F+'/2026-12-26-*.csv'):
    n=os.path.basename(p)[11:-4]
    if n.startswith('NAU_PyBNF') or n.lower().startswith('flusight-') : continue
    try: q=Q(R(p)); allt[n]=q if .5 in q.columns else None
    except Exception as e: pass
allt={k:v for k,v in allt.items() if v is not None}
lm=pd.concat([v[.5] for v in L.values()],axis=1).median(axis=1); am=pd.concat([v[.5] for v in allt.values()],axis=1).median(axis=1); print(len(allt),'teams')
lev=[c for c in o.columns]; T=np.array(lev)
def wis(q,y): e=y[:,None]-q; return 2*np.where(e>=0,T*e,(T-1)*e).mean(1)
print('US leaders',lm['US'].round().tolist(),'all',am['US'].round().tolist())
base={}
for n,x in X.items():
    x=x[lev]; r=np.log(x[.5]/lm).drop(['US','72'],level=0).replace([np.inf,-np.inf],np.nan).dropna(); ra=np.log(x[.5]/am).drop(['US','72'],level=0).replace([np.inf,-np.inf],np.nan).dropna(); g_=lambda s,f:s.groupby(level=1).agg(f)
    sc=[]
    for k,v in L.items():
        v=v.reindex(columns=lev).dropna(); i=[j for j in x.index.intersection(v.index) if j[0] not in('US','72')]; q=x.loc[i].values
        w=np.mean([wis(q,v.loc[i][c].values) for c in lev],axis=0); sc.append(pd.Series(w,index=pd.MultiIndex.from_tuples(i)).groupby(level=1).sum())
    sc=pd.concat(sc,axis=1).sum(axis=1); key=n[0]; base.setdefault(key,sc)
    print(f"{n:18s} US {x[.5]['US'].round().astype(int).tolist()} over leaders {np.exp(g_(r,'median')).round(2).tolist()} over all {np.exp(g_(ra,'median')).round(2).tolist()} outside1.5 {g_(r,lambda s:(s.abs()>np.log(1.5)).sum()).tolist()} score if truth~leaders {(sc/base[key]).round(3).tolist()} all {sc.sum()/base[key].sum():.3f}")
