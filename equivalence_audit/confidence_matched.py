"""Use actual frozen 4 December market bundle for matched-policy financial audit.
Not a historical PIT qualification: the observed roster begins in Nov 2026.
No operational files are modified.
"""
import sys,json,datetime as dt
from pathlib import Path
import pandas as pd
ROOT=Path.cwd()
src=ROOT/'confidence/strict_shadow/v4_exact_source'
sys.path.insert(0,str(src))
import live_model as lm,shared_inputs
from equivalence_candidate import model_audit,validate_seed,calculate
forward=src/'forward'
status=json.loads((forward/'latest_status.json').read_text())
desc=status['shared_input']
asof=dt.date.fromisoformat(desc['decision_session'])
vintages,frames,cash=shared_inputs.load(forward,desc,asof,desc['roster_sha256'])
m,meta=lm.build_model(vintages,asof,frames,shared_cash_rate=cash)
report={'scope':'FROZEN_OBSERVED_2026_NOT_HISTORICAL_PIT','session':str(asof),'source_sha256':desc['sha256'],
    'windows':[],'release_authorized':False}
for start in ('2026-11-10','2026-11-18','2026-12-02'):
    r=model_audit(m,start,10000.)
    report['windows'].append({'start':start,**r})
    print(json.dumps(report['windows'][-1]),flush=True)
state=json.loads((forward/'state.json').read_text())
cash_seed=validate_seed(state)
seed=state['last_valuation_session']
weekly=lm.v1._weekly_execution_map(m.features.close_eur.index,pd.Timestamp('2026-11-10'))
count=sum(d<=pd.Timestamp(seed) for d in weekly)
r=calculate(m,seed,cash_seed,minimum=600,seed=True,prior_count=count)
assert len(r.orders)==0 and abs(r.paper_cash_eur-cash_seed)<1e-8
report['cash_seed']={'session':seed,'nav':float(r.equity.iloc[-1]),'orders':len(r.orders),'prior_weekly_decisions':count}
report['next_full_review_note']='Historical W-FRI phase and legacy Monday anchor can differ; prospective proof and approved phase required before release.'
Path('confidence_equivalence.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report['cash_seed']))
