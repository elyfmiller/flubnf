import pandas as pd,sys,glob,os
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective/"; sys.path.insert(0,S+'A')
import estimator as E
f=pd.read_csv(S+'D/factors.csv').set_index('T'); N='target-hospital-admissions_'
rel={os.path.basename(p)[len(N):-4]:pd.read_csv(p,dtype={'location':str}) for p in glob.glob(S+'D/hub_raw/auxiliary-data/target-data-archive/'+N+'*.csv')}
W=[p.split('/')[-2] for p in glob.glob(S+'D/bt_cor/*/weeks/*/quantiles.json')]
o=[]
for T in sorted(W):
    r=E.link_factors(rel,T); o.append([T,r['on']]+[round(x,4) for x in r['factors']]+[f.loc[T].get(f'f{k}') for k in range(4)])
d=pd.DataFrame(o,columns=['T','on','A0','A1','A2','A3','D0','D1','D2','D3']); d['pct0']=((d.D0/d.A0-1)*100).round(2); print(d.to_string(index=False))
