"""Where this season's excess over the ensemble comes from: by round x target week, over/under/width; as submitted, truth of 12-30."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np; pd.set_option('display.width',220); pd.set_option('display.max_columns',30)
n=pd.read_pickle(S+'/round-2027-01-02/season/now.pkl'); m={'NAU_PyBNF-OracleSIHRS':'Oracle','NAU_PyBNF-GroundHogCGR':'Groundhog','FluSight-ensemble':'ENS','FluSight-baseline':'base'}
p=n[n.model.isin(m)].assign(model=lambda d:d.model.map(m)).pivot_table(index=['round','location','horizon','target'],columns='model',values='w').reset_index()
for c in ('Oracle','Groundhog'):
    d=p.dropna(subset=[c,'ENS','base']); d['x']=d[c]-d.ENS; T=d.x.sum(); print(c,'excess over the ensemble',round(T),'cells',len(d)); print('share by target week',(d.groupby('target').x.sum()/T).round(3).to_dict()); print('share by round',(d.groupby('round').x.sum()/T).round(3).to_dict()); print('share by horizon',(d.groupby('horizon').x.sum()/T).round(3).to_dict())
    s=(d.groupby('location').x.sum()/T).sort_values(ascending=False); print('top states',s.head(6).round(3).to_dict(),'top5',round(s.head(5).sum(),2))
    early=d[d.target<='2026-12-05']; late=d[d.target>'2026-12-05']; print('ratio to ensemble: to 12-05',round(early[c].sum()/early.ENS.sum(),2),'| 12-12 to 12-26',round(late[c].sum()/late.ENS.sum(),2)); print('beats the ensemble in',round((d[c]<d.ENS).mean(),3),'of cells; beats the baseline in',round((d[c]<d.base).mean(),3))
