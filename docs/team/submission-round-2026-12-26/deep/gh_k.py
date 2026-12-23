import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np
pd.set_option('display.width',220); D=S+'/round-2026-12-26/'
X=pd.read_pickle(D+'deep/C/X.pkl'); print(X.arm.value_counts().to_dict())
s0=pd.read_pickle(D+'deep/lane/stage_cells.pkl'); pk=s0.drop_duplicates(['season','fips']).set_index(['season','fips']).peak
t=pd.read_csv(D+'truth_1223.csv',dtype={'location':str}); 
z=t[(t.date>='2026-10-01')&(t.location!='US')]; pk26=z.loc[z.groupby('location').value.idxmax()].set_index('location').date
qc=[c for c in X.columns if c[0]=='q' and c[1].isdigit()]; q=np.array([float(c[1:]) for c in qc]); K=['asof','fips','horizon']
X=X[X.fips!='US']; W={a:g.drop_duplicates(K).set_index(K) for a,g in X.groupby('arm')}
def find(*n): return next((a for a in n if a in W),None)
g05=find('G_L05','P_L05','G05','L05'); g05t=find('P_L05T20','G05T20','L05T20'); g1=find('G1','P_L1','G_L1','L1'); g0=find('G_G','P_G','G0','G'); print(g05,g05t,g1,g0)
R={}
def wis(V,y): y=y[:,None]; return (2*np.maximum(q*(y-V),(q-1)*(y-V))).mean(1)
base=W[g05]; idx=base.index
def arr(a): return W[a].reindex(idx)[qc].to_numpy(float)
y=base.y.to_numpy(float); C={'G05':arr(g05),'G05T20':arr(g05t),'avg':(arr(g05)+arr(g05t))/2}
if g1: C['G1']=arr(g1); C['avg_G1_G05T20']=(arr(g1)+arr(g05t))/2; C['avg_G1_G05']=(arr(g1)+arr(g05))/2
if g0: C['G0']=arr(g0)
d=pd.DataFrame({k:wis(v,y) for k,v in C.items()},index=idx).reset_index(); d['season']=base.season.to_numpy(); 
d=d.join(W['BASE'].wis.rename('BASE'),on=K).dropna()
A=list(C)
d['peak']=[pk.get((a,l),pk26.get(l)) if a!='2026-27' else pk26.get(l) for a,l in zip(d.season,d.fips)]; d['k']=(pd.to_datetime(d.peak)-pd.to_datetime(d['asof'])).dt.days//7
def tab(x,by): g=x.groupby(by,observed=True)[A+['BASE']].sum(); r=g[A].div(g.BASE,axis=0).round(3); r['n']=x.groupby(by,observed=True).size(); return r
m=pd.to_datetime(d['asof']).dt.month; p=d[(d.season!='2026-27')&m.isin([12,1,2])]
R=tab(p[p.k.between(-3,6)],'k'); print(R); print(tab(p,'season')); c=p[pd.to_datetime(p['asof']).dt.strftime('%m-%d').between('12-13','12-26')]; print('same weeks',tab(c,['season','asof']))
print('this season by target round'); print(tab(d[d.season=='2026-27'],'asof'))
for n,w in {'peak odds':{-2:.04,0:.11,1:.33,2:.35,3:.10,4:.07},'state mix':{-2:.2,0:.2,1:.25,2:.22,3:.08,4:.05}}.items(): print(n,(sum(R.loc[k,A]*v for k,v in w.items())).round(3).to_dict())
