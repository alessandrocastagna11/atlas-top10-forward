"""Actual frozen 4 December input, no vendor fetch and no live writes.
Compare the corrected Top5 score with the attested decisions on the same
historical state. A target mismatch is an explicit release blocker.
"""
from pathlib import Path
import sys,json,importlib.util,datetime as dt
import pandas as pd
ROOT=Path.cwd()
src=ROOT/'confidence_source/strict_shadow/v4_exact_source'
sys.path.insert(0,str(src))
import live_model as lm,run_live as rl,shared_inputs
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
old=load('baseline_top5',ROOT/'top5_old/challenger_top5/run.py')
new=load('candidate_top5',ROOT/'top5_new/challenger_top5/run.py')
# Both code versions use the identical Confidence source modules loaded above.
forward=src/'forward';status=json.loads((forward/'latest_status.json').read_text())
desc=status['shared_input'];asof=dt.date.fromisoformat(desc['decision_session'])
vintages,frames,cash=shared_inputs.load(forward,desc,asof,desc['roster_sha256'])
state=json.loads((ROOT/'top5_old/challenger_top5/state.json').read_text())
dates=[]
for f in sorted((ROOT/'top5_old/challenger_top5/signals').glob('*.json')):
    p=json.loads(f.read_text());d=p['decision_session']
    if state['simulation']['first_decision_session']<=d<=str(asof) and p.get('preopen_eligible'):
        dates.append((d,p))
def compute(module):
    lm.START_PAPER=module.START
    m,meta=lm.build_model(vintages,asof,frames,shared_cash_rate=cash)
    cfg=module.setup(m,vintages)
    values={}
    for d,proof in dates:
        day=pd.Timestamp(d)
        targets=module.choose_targets(m,cfg,day,rl.positions_asof(state['orders'],dt.date.fromisoformat(d)))
        score=m.path_score.loc[day]
        rank=score.where(m.eligible.loc[day]&m.membership.loc[day]).rank(ascending=False,method='min')
        values[d]={'targets':targets,'rank':rank.dropna().to_dict()}
    return values,{'minimum_trade_eur':cfg.minimum_trade_eur,'band':cfg.rebalance_band_weight,'hold':cfg.minimum_holding_calendar_days}
a,params=compute(old);b,cparams=compute(new)
assert params==cparams=={'minimum_trade_eur':500,'band':.06,'hold':35}
results=[]
for d,p in dates:
    results.append({'date':d,'legacy_matches_frozen':old.same_targets(a[d]['targets'],p['targets']),
        'candidate_matches_frozen':new.same_targets(b[d]['targets'],p['targets']),
        'rank_differences':sum(a[d]['rank'].get(t)!=b[d]['rank'].get(t) for t in a[d]['rank'].keys()|b[d]['rank'].keys()),
        'old':a[d]['targets'],'candidate':b[d]['targets']})
assert results,'No actual prospective proofs in snapshot'
report={'scope':'FROZEN_OBSERVED_2026_INPUT_NOT_2012_2025_CERTIFICATION','session':str(asof),'parameters':params,'proofs':results,
    'frozen_targets_unchanged':all(r['legacy_matches_frozen'] and r['candidate_matches_frozen'] for r in results)}
print(json.dumps(report,indent=2))
Path('top5_attested_recheck.json').write_text(json.dumps(report,indent=2))
assert report['frozen_targets_unchanged'],'Do not promote across existing proof mismatch'
