"""Opt-in PAPER-only fallback for Alpha's first, still-empty cash account.

The original ranking and audited financial kernel remain unchanged.
A delayed first signal can be used with the last verified close for a
prospective estimated fill. This is NOT a historical fill or exact parity.
No recovery of an account with existing trades/holdings is authorized here.
"""
from __future__ import annotations
import datetime as dt
import json
import math
import os
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np
from . import exact_forward as x, fresh_cycle as strict
from . import live_observer as observer
from .audited_kernel import advance_audited
from .forward_kernel import serialize
from .migration_bridge import fingerprint

UTC=dt.timezone.utc
MODE='PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE'
NY=ZoneInfo('America/New_York')

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def instant(value):
    t=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    require(t.tzinfo is not None,'FLEX_TIMESTAMP_WITHOUT_ZONE')
    return t

def empty(st):
    k=st['kernel']
    return (st['session'] is None and not st['symbols'] and not st['events']
            and not st['equity'] and k['cash']==10000. and k['orders']==0
            and not any(k['q']) and k['last_index']==0
            and st['legacy_stamp_liability_eur']==0.
            and st['real_money_orders']==0)

def usable_mark(mark,source):
    if not mark or mark.get('session')!=source or mark.get('carried_forward'):
        return False
    try:
        return all(math.isfinite(float(mark[k])) and float(mark[k])>0
                   for k in ('eur','adjusted_eur'))
    except (ValueError,TypeError,KeyError):
        return False

def initial_estimate(st, signal, marks, now, quarantine):
    require(empty(st),'FLEX_ONLY_UNARMED_EMPTY_ACCOUNT')
    require(now.tzinfo is not None,'FLEX_TIMESTAMP_WITHOUT_ZONE')
    source=signal['session'];target=x.next_day(source)
    require(source>=strict.START and observer.closed_session(now).isoformat()==source,
            'FLEX_STALE_SIGNAL')
    require(now.astimezone(NY).date().isoformat()==target,'FLEX_NOT_CURRENT_EXECUTION_SESSION')
    require(instant(signal['cutoff_utc'])<=instant(signal['computed_at_utc'])<=now,
            'FLEX_FUTURE_INPUT')
    ranks={r['symbol']:r['rank'] for r in signal['ranking']}
    require(len(ranks)==len(signal['ranking']),'FLEX_DUPLICATE_SYMBOL')
    ranked={s:r for s,r in ranks.items() if r is not None}
    require(len(ranked)>=10 and all(isinstance(r,int) and not isinstance(r,bool) and r>0
                                   for r in ranked.values())
            and len(set(ranked.values()))==len(ranked),'FLEX_INVALID_RANK')
    closes,cutoff=x.cutoff_for(set(ranks),target)
    require(now>=cutoff,'FLEX_STRICT_WINDOW_STILL_OPEN')
    good={s for s in ranked if s in closes and s.upper() not in quarantine
          and usable_mark(marks.get(s),source)}
    # Local holidays and quarantines are not substituted by fabricated prices.
    require(len(good)*100>=95*len(ranked),'FLEX_PRICE_COVERAGE_BELOW_95_PERCENT')
    names=sorted(ranks)
    armed=strict.arm(st,signal)
    old=x.remap(armed,names)
    P=np.full((2,len(names)),np.nan);raw=P.copy();rank=P.copy()
    mask=np.zeros(P.shape,bool)
    for j,s in enumerate(names):
        mask[0,j]=True
        if ranks[s] is not None:
            rank[0,j]=ranks[s]
        if s in good:
            P[1,j]=float(marks[s]['adjusted_eur'])
            raw[1,j]=float(marks[s]['eur'])
    order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
    nav,exp,new,events=advance_audited(P,raw,rank,order,mask,np.ones(2),
                                    np.full(2,int(target[:4]),dtype=np.int64),1,1,old)
    require(not any(e['action']=='WRITE_OFF' for e in events),'FLEX_UNEXPECTED_WRITE_OFF')
    # Never replace a quarantined/unpriced name with a lower-ranked buy.
    top=set(sorted(ranked,key=ranked.get)[:10])
    audit={'execution_mode':MODE,'decision_session':source,
           'execution_session':target,'executed_at_utc':now.isoformat(),
           'quote_session':source,'archive_sha256':signal['archive_sha256'],
           'producer_commit':signal['producer_commit'],'signal_sha256':fingerprint(signal),
           'strict_execution_parity':False,'synthetic_only':True,'real_money_orders':0}
    result=[]
    for event in events:
        event=dict(event,session=target,**audit)
        if 'column' in event:
            symbol=names[event['column']]
            event['symbol']=symbol
            if event['action'] in ('BUY','SELL'):
                require(symbol in good and symbol in top and event['action']=='BUY','FLEX_UNEXPECTED_TRADE')
                event['raw_reference_eur']=float(marks[symbol]['eur'])
                event['price_quality']='PREVIOUS_VERIFIED_CLOSE'
        result.append(event)
    for s in sorted(top-good):
        result.append(dict(audit,session=target,action='FLEX_DEFERRED_BUY',symbol=s,
                           reason='QUARANTINED_OR_NO_VERIFIED_PREVIOUS_CLOSE'))
    require(sum(e['action']=='BUY' for e in result)==new['orders']>0,'FLEX_NO_VALID_INITIAL_BUYS')
    state=dict(st,session=target,symbols=names,kernel=serialize(new),nav_net_eur=float(nav[0]),
               events=result,equity={target:float(nav[0])})
    receipt=dict(audit,previous_state_sha256=fingerprint(st),state_sha256=fingerprint(state),
                 eligible_rank_count=len(ranked),usable_price_count=len(good),
                 approximate_orders=new['orders'],nav_quality='ESTIMATED_PREVIOUS_CLOSE',
                 exposure=float(exp[0]),deferred_symbols=sorted(top-good))
    return state,receipt

def report_flex(out,state,receipt):
    strict.report(out,state,'FRESH_ALPHA_FLEX_PAPER_ESTIMATE',proof='NOT_EXACT_EXECUTION_PROOF')
    p=out/'latest.json';r=x.read(p)
    r.update(execution_mode=MODE,strict_execution_parity=False,
             first_financial_execution_verified=False,
             approximate_orders=receipt['approximate_orders'],
             decision_session=receipt['decision_session'],
             quote_session=receipt['quote_session'],
             executed_at_utc=receipt['executed_at_utc'],
             nav_quality=receipt['nav_quality'])
    observer.save(p,r)

def run(root,now,clock=observer.utc_now):
    out=root/'alpha_v2_dec08'
    env=x.read(out/'ledger.json');state=env['state']
    require(env['state_sha256']==fingerprint(state),'LEDGER_HASH_MISMATCH')
    if os.environ.get('ATLAS_PAPER_FLEX')!='1':
        return strict.run(root,now)
    # A same-day repeat may run before the actual US session closes.
    # Return the existing receipt, not a second order or a rewound session.
    day=observer.closed_session(now).isoformat()
    if state['session'] and state['session']>day:
        p=out/'flex_receipts'/(state['session']+'.json')
        require(p.exists(),'FLEX_UNEXPECTED_FUTURE_ACCOUNT_SESSION')
        receipt=x.read(p)
        require(receipt['state_sha256']==env['state_sha256']
                and receipt['execution_session']==state['session']
                and receipt['decision_session']==day
                and receipt['execution_mode']==MODE,'FLEX_RECEIPT_MISMATCH')
        report_flex(out,state,receipt)
        return 0
    rc=strict.run(root,now)
    if rc==0:
        # A later exact cycle does not erase the earlier estimated fills.
        after=x.read(out/'ledger.json')['state']
        approximate=[e for e in after['events'] if e.get('execution_mode')==MODE and e['action'] in ('BUY','SELL')]
        if approximate:
            p=out/'latest.json';r=x.read(p)
            r.update(strict_execution_parity=False,historical_approximate_orders=len(approximate),
                     first_financial_execution_verified=any(e.get('execution_mode')!=MODE and e['action'] in ('BUY','SELL') for e in after['events']))
            observer.save(p,r)
        return rc
    if not empty(state):
        return rc
    failure=x.read(out/'latest.json')
    if failure.get('reason')!='ALPHA_PROOF_AFTER_CLOSE_CUTOFF':
        return rc
    # The strict adapter already validated the common release and current
    # observed signal before rejecting its elapsed execution deadline.
    try:
        release=x.read(out/'cohort_release.json')
        require(release['start_session']==strict.START and release['real_money_authorized'] is False
                and release['all_equity_routes_verified'] is True,'FLEX_RELEASE_INVALID')
        report=x.read(out/'observation'/'latest.json')
        require(report['status']=='OBSERVING_SIGNALS','FLEX_UNVERIFIED_SIGNAL')
        signal=report['signal']
        marks=x.pinned_references(signal,{},include_adjusted=True)
        quarantine=json.loads(os.environ.get('ATLAS_EXECUTION_QUARANTINE','{}'))
        updated,receipt=initial_estimate(state,signal,marks,clock(),quarantine)
        path=out/'flex_receipts'/(updated['session']+'.json')
        require(not path.exists(),'FLEX_RECEIPT_ALREADY_EXISTS')
        observer.save(path,receipt)
        observer.save(out/'ledger.json',{'schema':1,'state':updated,'state_sha256':fingerprint(updated)})
        report_flex(out,updated,receipt)
        return 0
    except Exception as e:
        strict.report(out,state,'BLOCKED','PAPER_FLEX_REJECTED: '+str(e)[:200])
        return 2

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args()
    rc=run(args.root,observer.utc_now())
    print((args.root/'alpha_v2_dec08/latest.json').read_text())
    raise SystemExit(rc)
