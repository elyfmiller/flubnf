"""How unusual is this December? A drop of 8%+ in the US count followed by a new high of 10%+, before the season peak; and how the whole field did against the baseline."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd
t=pd.read_csv(S+'/round-2027-01-02/truth_1230.csv',dtype={'location':str}); u=t[t.location=='US'].set_index('date').value.astype(float).sort_index()
for y in (2022,2023,2024,2025,2026):
    s=u[(u.index>=f'{y}-10-01')&(u.index<=f'{y+1}-04-30')]; o=[]
    for i in range(1,len(s)-1):
        if s.iloc[i-1]==s.iloc[:i].max() and s.iloc[i]<.92*s.iloc[i-1] and s.iloc[i+1:].max()>1.1*s.iloc[i-1] and s.iloc[i-1]>3000: o.append((s.index[i],round(s.iloc[i]/s.iloc[i-1],2),round(s.iloc[i+1:].max()/s.iloc[i-1],2)))
    print(y,o,'peak',s.idxmax(),int(s.max()))
