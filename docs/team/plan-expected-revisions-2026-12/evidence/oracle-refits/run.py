"""run.py <arm raw|cor> <root> <season> <reps> <width> <weeks,comma> <locations,comma|panel|all>: the shipped replay code with this round's Oracle settings."""
import os,sys,time
arm,root,season,reps,width,weeks,locs=sys.argv[1:8]
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective"; T=S+'/engine/flubnf'
os.environ.update(FLUBNF_HUB=f'{S}/D/hub_{arm}',FLUBNF_PY_ENGINE_PUBLIC=S+'/engine/venv-public/bin/python',FLUBNF_ENGINE='public',FLUBNF_STATE_DIR=S+f'/D/state_{arm}'); os.chdir(T); sys.path.insert(0,T)
from app.core import knobs as K,retro
from app.core.engines import analogue as AN
P='California,Texas,Florida,New York,Pennsylvania,Illinois,Ohio,Georgia,North Carolina,Michigan,New Jersey,Virginia,Washington,Arizona,Massachusetts,Tennessee,Missouri,Wisconsin,Colorado,Louisiana,Oregon,New Mexico,Nebraska,Vermont'.split(',')
if __name__=='__main__':
    nd=K.resolve({'pf.seed_denominator':'season_total_early','oracle.w':'0.25','oracle.narrow':'0.7','oracle.stage_sd':'0.5'},'all',scope='retro',forecast_date=weeks.split(',')[0],check_dates=(weeks.split(',')[-1],),oracle_step=True,legacy={'replicates':int(reps),'particles':int(os.environ.get('PARTS','2500'))})
    wx=K.retro_week_extra(AN.aux_preset(AN.SHIPPED_AUX),nd); names=P if locs=='panel' else locs.split(',')
    t=time.time(); r=retro.run_season(root,season,names,replicates=int(reps),particles=int(os.environ.get('PARTS','2500')),width=int(width),week_extra=wx,weeks=weeks.split(','),progress=lambda a:print(a,round(time.time()-t),'s',flush=True),settings={'knobs':K.jsonable(nd)})
