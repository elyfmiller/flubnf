"""Teams like us (relative place 0.65 to 0.90 at the end of December): where did they finish? And our replays with the settings as registered."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np; Q=S+'/round-2027-01-02/season/'
def pw(g):
    m=g.pivot_table(index=['round','fips','horizon'],columns='model',values='w'); b=m['FluSight-baseline'].notna(); m=m[[x for x in m if m.loc[b,x].notna().mean()>=.75]]; M=m.to_numpy(float); ok=(~np.isnan(M)).astype(float); s=np.nan_to_num(M).T@ok; r=pd.Series(np.exp(np.log(s/s.T).mean(1)),index=m.columns); return r/r['FluSight-baseline']
o=[]
for tag,s,dec in (('s23','2023-24','2023-12-30'),('s24','2024-25','2024-12-28'),('s25','2025-26','2025-12-27')):
    x=pd.read_pickle(Q+tag+'.pkl'); a,b=pw(x[x.target<=dec]),pw(x); c=a.index.intersection(b.index); a,b=a[c].rank(pct=True),b[c].rank(pct=True); o.append(pd.DataFrame({'s':s,'a':a,'b':b}))
o=pd.concat(o)
for lo,hi in ((.7,1.01),(.65,.90)):
    z=o[(o.a>lo)&(o.a<=hi)]; print(f'December place {lo} to {hi}: n',len(z),'| finished bottom 30%',int((z.b>.7).sum()),'| 50-70%',int(((z.b>.5)&(z.b<=.7)).sum()),'| top half',int((z.b<=.5).sum()),'| median finish',round(z.b.median(),2)); print(z.round(2).to_string())
