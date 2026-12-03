"""Verify the current shared snapshot without generating orders."""
import argparse
import sys
from pathlib import Path

import pandas as pd

from run import UpstreamInputUnavailable, hybrid, verified_input_descriptor
from strategies import install


def smoke(source):
    forward=source/'forward'
    status=hybrid.load(forward/'latest_status.json',{})
    try:
        desc=verified_input_descriptor(status)
    except UpstreamInputUnavailable as exc:
        # The account step still refuses to run and publishes the reason.
        print('REAL SNAPSHOT SMOKE DEFERRED:',exc,flush=True)
        return
    sys.path.insert(0,str(source))
    import live_model as lm
    from shared_inputs import load
    from model_proposal import proposal

    ds=desc['decision_session']
    date=pd.Timestamp(ds)
    vintages,frames,cash=load(forward,desc,ds,desc['roster_sha256'])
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


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,required=True)
    smoke(parser.parse_args().source.resolve())
