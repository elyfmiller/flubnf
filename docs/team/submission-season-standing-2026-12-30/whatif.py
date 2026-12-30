"""This season's replays by setting (Model lane tracking) among the real teams, same rounds and cells, truth of 12-30, targets to 12-26."""
import sys,glob,os; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np; Q=S+'/round-2027-01-02/season/'
t=pd.read_csv(S+'/round-2027-01-02/truth_1230.csv',dtype={'location':str}).set_index(['date','location']).value; n=pd.read_pickle(Q+'now.pkl')
def pw(g):
    m=g.pivot_table(index=['round','location','horizon'],columns='model',values='w'); b=m['FluSight-baseline'].notna(); m=m[[x for x in m if m.loc[b,x].notna().mean()>=.75]]; M=m.to_numpy(float); ok=(~np.isnan(M)).astype(float); s=np.nan_to_num(M).T@ok; r=pd.Series(np.exp(np.log(s/s.T).mean(1)),index=m.columns); return r/r['FluSight-baseline']
for d in ('model-oracle-stage-tracking-2026-12','model-groundhog-tracking-2026-12'):
    o=[]
    for p in sorted(glob.glob(Q+d+'/*.gz')):
        x=pd.read_csv(p,dtype={'location':str}); r=os.path.basename(p)[:10]; 
        if not o: print(d,x.columns.tolist(),x.arm.unique().tolist())
        x=x[x.location!='US']; x['level']=x.level.astype(float); x['target']=(pd.Timestamp(r)+pd.to_timedelta(7*x.horizon.astype(int),unit='D')).dt.strftime('%Y-%m-%d'); y=t.reindex(pd.MultiIndex.from_arrays([x.target,x.location])).to_numpy(float); v=x.value.astype(float).to_numpy(); k=x.level.to_numpy(); x['w']=2*np.maximum(k*(y-v),(k-1)*(y-v))
        c=x[x.w.notna()].groupby(['arm','location','horizon','target']).w.agg(['mean','size']).reset_index(); c=c[c['size']==23]; o.append(c.rename(columns={'mean':'w'}).assign(round=r))
    c=pd.concat(o); R=sorted(c['round'].unique()); base=n[n['round'].isin(R)]
    key=['round','location','horizon']; ok=c.groupby(key).arm.nunique().max(); z=pd.concat([base[['round','location','horizon','target','w','model']]]+[c.assign(model='US:'+c.arm)[['round','location','horizon','target','w','model']]]); r=pw(z); real=r[~r.index.str.startswith('US:')]
    print('rounds',R,'cells',len(base[base.model=='FluSight-baseline']),'teams',len(real)); pl=lambda v:int((real<v).sum()+1)
    for m in ['FluSight-ensemble','NAU_PyBNF-OracleSIHRS','NAU_PyBNF-GroundHogCGR']+[i for i in r.index if i.startswith('US:')]:
        if m in r: print('  ',m,round(r[m],3),'place',pl(r[m]),'of',len(real))
    print('   middle',round(real.median(),3))
