"""Historical-input qualification of empty-account initialization, no publication."""
import datetime as dt,importlib.util,sys
from pathlib import Path
w=Path.cwd()
sys.path[:0]=[str(w/'candidate/strict_shadow/v4_exact_source'),str(w/'candidate/strict_shadow/live_v4'),str(w/'output/equity_cohort')]
import runner as c
import live_model as lm,run_live as rl,exact_candidate_account as core
from equivalence_candidate import calculate
import pandas as pd
source=w/'reference/strict_shadow/v4_exact_source/forward'
desc=core.read(source/'latest_status.json')['shared_input'];day=desc['decision_session']
assert day=='2026-12-04'
v,frames,cash=core.shared_inputs.load(source,desc,day,desc['roster_sha256'])
struct=c.load_module('structural_exact_runner',w/'variants/atlas_operational/structural_exact_runner.py')
for n in c.WEEKLY:
    m,meta=lm.build_model(v,dt.date.fromisoformat(day),frames,shared_cash_rate=cash)
    if n!='confidence70':m=struct.transform(m,n,w/('hybrid' if n=='hybrid' else 'structural'))
    weekly=lm.v1._weekly_execution_map(m.features.close_eur.index,pd.Timestamp('2026-11-10'))
    count=sum(e<=pd.Timestamp(day) for e in weekly)
    result=calculate(m,day,10000.,minimum=600 if n=='confidence70' else 500,seed=True,prior_count=count)
    assert not rl.serialize(result) and not result.paper_positions and result.paper_cash_eur==10000. and result.equity.iloc[-1]==10000.
    print('MATCHED_ACTUAL_CASH_BASELINE',n,result.equity.iloc[-1])
top=c.load_module('cohort_top5',w/'top5/challenger_top5/run.py')
lm.START_PAPER=top.START
m,_=lm.build_model(v,dt.date.fromisoformat(day),frames,shared_cash_rate=cash);cfg=top.setup(m,v)
sim={'first_decision_session':day,'created_at':'2026-12-04T00:00:00+00:00'}
r,rows,missed=top.replay(m,cfg,pd.Timestamp(day),{'simulation':sim,'orders':[]},{})
assert not rows and not missed and not r.paper_positions and r.paper_cash_eur==10000. and r.equity.iloc[-1]==10000.
print('MATCHED_ACTUAL_CASH_BASELINE','top5_mom10',r.equity.iloc[-1])
