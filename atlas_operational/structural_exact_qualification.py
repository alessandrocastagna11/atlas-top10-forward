"""Qualification of three challenger scores on the exact T9 financial core.

Pinned live transformations, matched policy and shared observed market input.
This replaces the approximate accounting path in a candidate only. It does
not certify full historical PIT, change operational ledgers, or start a cycle.
"""
from __future__ import annotations
import datetime as dt,importlib.util,json,sys
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT=Path.cwd()
src=ROOT/'candidate/strict_shadow/v4_exact_source'
sys.path.insert(0,str(src))
import live_model as lm,shared_inputs
from equivalence_candidate import calculate,compare_financial
from run_live import serialize
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    x=importlib.util.module_from_spec(spec);spec.loader.exec_module(x);return x
hybrid=module('hybrid_transform',ROOT/'hybrid/hybrid_v66/run.py')
structural=module('structural_transform',ROOT/'structural/structural_live/strategies.py')
source=ROOT/'reference/strict_shadow/v4_exact_source/forward'
status=json.loads((source/'latest_status.json').read_text())
desc=status['shared_input'];day=desc['decision_session']
v,frames,cash=shared_inputs.load(source,desc,day,desc['roster_sha256'])
out={'scope':'MATCHED_OBSERVED_INPUTS_ORIGINAL_T9_FINANCIAL_CORE_AND_PINNED_LIVE_VARIANTS',
     'source_sha256':desc['sha256'],'session':day,'release_authorized':False,
     'historical_pit_certified':False,'modes':{}}
for mode in ('hybrid','ensemble40','robust'):
    m,meta=lm.build_model(v,dt.date.fromisoformat(day),frames,shared_cash_rate=cash)
    alpha=m.expected_alpha.copy(deep=True)
    if mode=='hybrid':
        m.path_score,_=hybrid.hybrid_score(m.path_score,m.features.close_eur,m.membership,
           {t:lm.v1.TICKER_TO_SECTOR[t] for t in m.path_score.columns},m.pr_regime,m.pr_t8,lm.v1.robust_cross_sectional_z)
    else:structural.install(m,lm,mode)
    pd.testing.assert_frame_equal(alpha,m.expected_alpha)
    windows=[]
    for start in ('2026-11-10','2026-11-18','2026-12-02'):
        reference=calculate(m,start,10000.,historical=True,terminal=True,minimum=500)
        with patch.object(lm.live_sim,'flex35',return_value=True):
            candidate=calculate(m,start,10000.,terminal=True,minimum=500)
        proof=compare_financial(reference,candidate)
        # Production-like continuing account uses the normal 600 EUR floor
        # (max(500 EUR, 6% initial NAV)); not silently treated as historical.
        continuing=calculate(m,start,10000.,minimum=600)
        row={'start':start,'matched':proof,'continuing':{
            'nav_net_eur':float(continuing.equity.iloc[-1]),'orders':len(continuing.orders),
            'cash_interest_eur':float(continuing.cash_interest_eur),
            'gross_dividends_eur':float(continuing.gross_dividends_eur),
            'stamp_eur':float(continuing.stamp_duty_eur),
            'spy_orders':sum(x['ticker']=='SPY' for x in serialize(continuing))}}
        windows.append(row);print(json.dumps({'mode':mode,**row}),flush=True)
    out['modes'][mode]={'windows':windows,'alpha_calibration_unchanged':True,
        'financial_core':'MATCHED_REFERENCE_VERIFIED',
        'release_authorized':False,
        'remaining_gate':'FROZEN_VARIANT_HISTORICAL_REFERENCE_AND_PROSPECTIVE_ATTESTED_ADAPTER'}
Path('structural_exact_qualification.json').write_text(json.dumps(out,indent=2,allow_nan=False))
print(json.dumps({'status':'MATCHED_CORE_QUALIFIED','modes':list(out['modes']),'release_authorized':False}))
