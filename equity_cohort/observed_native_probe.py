"""Read-only qualification of guarded monetary replay and native rankings on observed Dec04 data."""
import datetime as dt,sys,os
from pathlib import Path
w=Path.cwd()
sys.path[:0]=[str(w/'candidate/strict_shadow/v4_exact_source'),str(w/'candidate/strict_shadow/live_v4'),str(w/'output/equity_cohort')]
import runner as c
import live_model as lm,run_live as rl,exact_candidate_account as core
from equivalence_candidate import calculate,compare_financial
import pandas as pd
def model(path):
    desc=core.read(path/'latest_status.json')['shared_input']
    v,frames,cash=core.shared_inputs.load(path,desc,'2026-12-04',desc['roster_sha256'])
    m,meta=lm.build_model(v,dt.date(2026,12,4),frames,shared_cash_rate=cash)
    return m,meta,v,frames,cash
source=w/'reference/strict_shadow/v4_exact_source/forward'
m,meta,_,_,_=model(source)
ref=calculate(m,'2026-11-10',10000.,minimum=600)
rows=rl.serialize(ref)
assert rows,'Expected actual reference orders in qualification window'
fn,guard=c.guarded_simulator(lm.live_sim,{},meta,[])
lm.live_sim.simulate_tax_aware=guard
try: no_veto=calculate(m,'2026-11-10',10000.,minimum=600)
finally:lm.live_sim.simulate_tax_aware=fn
compare_financial(ref,no_veto)
first=next(o for o in rows if o['action']=='BUY')
day=str(first['date'])[:10]
sym=str(meta.get('ticker_to_market_symbol',{}).get(first['ticker'],first['ticker'])).removeprefix('G::').upper()
deferred=[]
fn,guard=c.guarded_simulator(lm.live_sim,{day:{'symbols':[sym]}},meta,deferred)
lm.live_sim.simulate_tax_aware=guard
try: protected=calculate(m,'2026-11-10',10000.,minimum=600)
finally:lm.live_sim.simulate_tax_aware=fn
actual=rl.serialize(protected)
assert deferred and not any(str(o['date'])[:10]==day and o['ticker']==first['ticker'] for o in actual)
assert any(o['ticker']!=first['ticker'] for o in actual)
print('ACTUAL_FINANCIAL_NO_VETO_PARITY_AND_SELECTIVE_VETO',sym,day,len(rows),len(actual),len(deferred))
native=w/'native/strict_shadow/v4_exact_source/forward'
struct=c.load_module('structural_exact_runner',w/'variants/atlas_operational/structural_exact_runner.py')
for name in c.WEEKLY:
    m,meta,v,_,_=model(native)
    if name!='confidence70':m=struct.transform(m,name,w/('hybrid' if name=='hybrid' else 'structural'))
    rank=m.path_score.loc[pd.Timestamp('2026-12-04')].where(m.eligible.loc[pd.Timestamp('2026-12-04')]&m.membership.loc[pd.Timestamp('2026-12-04')]).dropna()
    assert len(rank)>=10
    print('NATIVE_RANKING_AVAILABLE',name,len(rank))
top=c.load_module('cohort_top5',w/'top5/challenger_top5/run.py')
lm.START_PAPER=top.START
m,meta,v,_,_=model(native);cfg=top.setup(m,v);targets=top.choose_targets(m,cfg,pd.Timestamp('2026-12-04'),{})
assert len(targets)>0
print('NATIVE_RANKING_AVAILABLE','top5_mom10',len(targets))
