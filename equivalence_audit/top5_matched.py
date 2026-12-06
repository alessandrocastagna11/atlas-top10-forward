"""Same observed inputs and rules: original T9 versus Top5 live T9.
The original research ranking source is not reconstructed from results CSV.
This audit qualifies the financial kernel using the actual corrected Top5 score.
"""
import json,sys,datetime as dt,importlib.util
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT=Path.cwd()
src=ROOT/'confidence/strict_shadow/v4_exact_source'
sys.path.insert(0,str(src))
import live_model as lm,shared_inputs
from equivalence_candidate import compare_financial
spec=importlib.util.spec_from_file_location('top5_live',ROOT/'top5/challenger_top5/run.py')
top=importlib.util.module_from_spec(spec);spec.loader.exec_module(top)
forward=src/'forward';status=json.loads((forward/'latest_status.json').read_text())
desc=status['shared_input'];asof=dt.date.fromisoformat(desc['decision_session'])
vintages,frames,cash=shared_inputs.load(forward,desc,asof,desc['roster_sha256'])
lm.START_PAPER=top.START
m,meta=lm.build_model(vintages,asof,frames,shared_cash_rate=cash)
cfg=top.setup(m,vintages)
assert cfg.max_positions==5 and cfg.maximum_position_weight==.2 and cfg.maximum_sector_weight==.4
assert cfg.minimum_trade_eur==500 and cfg.rebalance_band_weight==.06 and cfg.minimum_holding_calendar_days==35
report={'scope':'ACTUAL_OBSERVED_2026_MATCHED_TOP5_SCORE_T9_CORE_NOT_HISTORICAL_PIT','session':str(asof),
        'source_sha256':desc['sha256'],'config':vars(cfg),'windows':[]}
def run(start,ref=False,terminal=False):
    selector,weights,_,_=m.callbacks(None)
    args=(m.features,m.path_score,m.eligible,m.membership,pd.Series(1.,index=m.features.close_eur.index),
         m.cash_rate,None,cfg,m.raw,start,10000.,top.ENGINE,m.tax)
    kw={'weekly_risk_overlay':None,'bear_floor':None,'execution_policy':lm.t9.ExecutionPolicy(name='coreband'+str(lm.inc.CORE_BAND),core_risk_band_weight=lm.inc.CORE_BAND),
          'cash_reserve_fraction':.01,'name_selector':selector,'target_weight_builder':weights}
    if ref:return lm.t9.simulate_tax_aware(*args,**kw)
    return lm.live_sim.simulate_tax_aware(*args,**kw,liquidate_on_final_session=terminal,weekly_core_entries=False)
for start in ('2026-11-10','2026-11-18','2026-12-02'):
    reference=run(start,ref=True)
    with patch.object(lm.live_sim,'flex35',return_value=True):
        candidate=run(start,terminal=True)
    audit=compare_financial(reference,candidate)
    continuing=run(start)
    row={'start':start,'matched':audit,'continuing':{'nav_net_eur':float(continuing.equity.iloc[-1]),'orders':len(continuing.orders),
           'cash_eur':float(continuing.paper_cash_eur),'interest_eur':float(continuing.cash_interest_eur),
           'stamp_eur':float(continuing.stamp_duty_eur)}}
    report['windows'].append(row);print(json.dumps(row),flush=True)
# Actual published proof check remains separate, to avoid attributing
# intentionally skipped sessions or phase changes to the financial core.
state=json.loads((ROOT/'top5/challenger_top5/state.json').read_text())
report['actual_account']={'session':state['valuation_session'],'orders':len(state['orders']),'cash_eur':state['cash_eur']}
report['certification_2012_2025']=False
Path('top5_equivalence.json').write_text(json.dumps(report,indent=2))
