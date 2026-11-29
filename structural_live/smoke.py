"""Read-only real shared-snapshot smoke test: no orders or ledger writes."""
import argparse,sys
from pathlib import Path
import pandas as pd
from strategies import install
from run import hybrid
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);args=p.parse_args()
source=args.source.resolve();sys.path.insert(0,str(source))
import live_model as lm
from shared_inputs import load
from model_proposal import proposal
f=source/'forward'
status=hybrid.load(f/'latest_status.json')
desc=status['shared_input']
ds=desc['decision_session'];date=pd.Timestamp(ds)
vintages,frames,cash=load(f,desc,ds,desc['roster_sha256'])
for mode in ('ensemble40','robust'):
    m,meta=lm.build_model(vintages,date.date(),frames,shared_cash_rate=cash)
    alpha=m.expected_alpha.copy(deep=True)
    install(m,lm,mode)
    pd.testing.assert_frame_equal(alpha,m.expected_alpha)
    r=proposal(m,meta,date,positions={},nav_eur=10000.)
    assert r['status']=='INDICATIVE_ONLY_NO_ORDER_NO_FILL'
    assert r['real_paper_orders_created']==0
    assert all(0<=x['weight_pct']<=15.00001 for x in r['possible_candidates'])
    assert len(r['possible_candidates'])<=10
    print('REAL SNAPSHOT SMOKE PASS',mode,ds,len(r['possible_candidates']),r['target_total_equity_value_eur'],flush=True)
