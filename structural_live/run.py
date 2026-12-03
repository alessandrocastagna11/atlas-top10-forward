"""Prospective independent paper challengers, shared verified market inputs.
Reuse the existing Hybrid execution and quote guards; never replay prior fills.
"""
from __future__ import annotations
import argparse,copy,datetime as dt,importlib.util,json,math,sys,traceback
from pathlib import Path
import pandas as pd
from strategies import install

ROOT=Path(__file__).resolve().parent
ANCHOR=dt.date(2026,11,30)
UTC=dt.timezone.utc
MODES={'ensemble40':'ATLAS_ENSEMBLE40','robust':'ATLAS_ROBUST_ALLOCATION'}
# Load exact existing shared adapter functions from the unchanged parent branch.
spec=importlib.util.spec_from_file_location('hybrid_adapter',ROOT.parent/'hybrid_v66'/'run.py')
hybrid=importlib.util.module_from_spec(spec);spec.loader.exec_module(hybrid)

class UpstreamInputUnavailable(ValueError):
    """The producer reported that the current decision is blocked."""


def verified_input_descriptor(status):
    if status.get('status')=='PENDING_EXACT_DATA_OR_PARITY' and status.get('signal_engine_status')=='FAILED':
        last=(status.get('last_verified_shared_input') or {}).get('decision_session')
        detail=f'; last verified archive {last} is for reference only' if last else ''
        raise UpstreamInputUnavailable('Confidence70 has no verified input for the current decision'+detail)
    desc=status.get('shared_input') or {}
    if status.get('shared_input_status')!='PUBLISHED_LOSSLESS' or not desc:
        raise ValueError('Missing shared input')
    if status.get('signal_engine_status')!='SIGNAL_READY' or status.get('decision_session')!=desc.get('decision_session'):
        raise ValueError('Source signal not ready or session mismatch')
    return desc


def verify_quote_evidence(tickers,quote,model,meta,asof,now,expected_close,*,require_all):
    """Check prices and their dates against the same lossless input snapshot.

    An old carried mark is not a current valuation just because its ticker
    exists in latest_quotes.json. Local holidays are allowed by the existing
    calendar policy; a missing/unverified date cannot authorize a trade.
    """
    day=pd.Timestamp(asof)
    marks=model.raw.close_eur.loc[day]
    dates=meta.get('ticker_price_dates',{})
    close=quote.get('close_eur',{})
    observed=quote.get('ticker_price_dates',{})
    for ticker in sorted(set(tickers)):
        if ticker not in close or ticker not in observed:
            if require_all:raise ValueError('Missing held quote evidence: '+ticker)
            continue  # The existing execution guard records missing candidates.
        value=float(close[ticker])
        ref=float(marks.get(ticker,float('nan')))
        if not math.isfinite(value) or value<=0 or not math.isfinite(ref) or ref<=0:
            raise ValueError('Invalid shared quote: '+ticker)
        if abs(value-round(ref,8))>1e-9 or str(observed[ticker])!=str(dates.get(ticker)):
            raise ValueError('Shared quote/snapshot mismatch: '+ticker)
        expected=expected_close(ticker.removeprefix('G::'),day.date(),now)
        if expected is None:
            if require_all:raise ValueError('Unverified held listing calendar: '+ticker)
            continue  # Existing execution guard blocks uncertified venues.
        if str(observed[ticker])!=str(expected):
            if require_all:raise ValueError('Stale held local close: '+ticker)
            # Pending candidates are handled by the existing execution guard.

def run(source,mode,now=None):
    now=now or dt.datetime.now(UTC)
    if now.tzinfo is None:raise ValueError('Aware observation timestamp required')
    now=now.astimezone(UTC)
    out=ROOT/'ledger'/mode
    engine=MODES[mode];policy=engine+'_SHARED_EOD_PROXY'
    load,save=hybrid.load,hybrid.save
    forward=source/'forward'
    status=load(forward/'latest_status.json',{})
    desc=verified_input_descriptor(status)
    sys.path.insert(0,str(source))
    import live_model as lm
    import paper_account as pa
    from paper_epoch import permits
    from holding_policy import policy_metadata
    from shared_inputs import load as load_inputs
    from model_proposal import proposal
    from run_live import listing_calendar
    from review_calendar import review_slot,next_full_review,processed_review_weeks,POLICY as REVIEW_POLICY
    pa.ENGINE=engine;pa.POLICY=policy
    asof=pd.Timestamp(desc['decision_session']);ds=str(asof.date())
    if asof.date()>now.date():raise ValueError('Future source decision session')
    audit={k:status.get(k) for k in ('local_eod_quote_audit','fx_freshness_audit','cash_rate_audit','multisource_audit','fx_recovery_audit','universe_transition_audit')}
    for k in ('local_eod_quote_audit','fx_freshness_audit'):
        a=audit[k] or {}
        if a.get('status')=='BLOCKED' or a.get('stale_or_missing') or a.get('blocked'):raise ValueError('Source freshness failed '+k)
    if audit['multisource_audit'] and audit['multisource_audit'].get('decision_session')!=ds:raise ValueError('Source audit session mismatch')
    state=load(out/'state.json')
    if state is None:
        state=hybrid.initial(now)
        state.update(engine_id=engine,execution_adapter=policy,comparison_start=None,bootstrap_through=None)
    if state['engine_id']!=engine or state['execution_adapter']!=policy:raise ValueError('Wrong ledger')
    pa.validate_state(state)
    simulation=state.get('simulation')
    if not permits(simulation,ds,desc.get('recorded_at_utc')):
        return
    previous=copy.deepcopy(state['orders'])
    if state.get('last_valuation_session') and ds<state['last_valuation_session']:raise ValueError('Source session regressed')
    if asof.date()<ANCHOR:
        # Seed is genuine cash, not a valuation of an unstarted investment.
        if previous:raise ValueError('Cannot regress an active ledger to prelaunch')
        save(out/'state.json',state)
        save(out/'latest.json',{'status':'WAITING_FIRST_POST_LAUNCH_SIGNAL','engine':engine,'source_session':ds,'session':None,
              'recorded_at_utc':now.isoformat(),'portfolio':{'initial_capital_eur':10000.,'cash_eur':10000.,'orders_total':0,'positions_count':0},
              'new_orders':[],'shared_input':desc,'source_data_audit':audit,'reason':'First eligible decision 2026-11-30; no historical orders'})
        return
    if (now.date()-asof.date()).days>4:raise ValueError('Source signal stale')
    vintages,frames,cash=load_inputs(forward,desc,ds,desc['roster_sha256'])
    m,meta=lm.build_model(vintages,asof.date(),frames,shared_cash_rate=cash)
    migration=audit['universe_transition_audit'] or {}
    actual={str(r['symbol']).upper() for r in vintages[-1][3]+vintages[-1][4]}
    if (migration.get('status')!='EXPANDED_ACTIVE' or migration.get('decision_session')!=ds
        or migration.get('active_roster_sha256')!=desc['roster_sha256']
        or actual!=set(migration.get('active_symbols',[])) or len(actual)!=300):
        raise ValueError('Expanded shared universe audit mismatch')
    m=install(m,lm,mode)
    q=load(forward/'latest_quotes.json',{})
    if q.get('decision_session')!=ds:raise ValueError('Shared quote session mismatch')
    verify_quote_evidence(state['holdings'],q,m,meta,asof,now,lm.expected_local_close,require_all=True)
    pending=state.get('pending')
    if pending and pending['proposal']['decision_session']<ds:
        recorded=dt.datetime.fromisoformat(pending['recorded_at_utc'])
        if recorded.tzinfo is None:raise ValueError('Missing publication timestamp')
        required=set(state['holdings'])
        if pending['kind']=='full':
            required.update(x['ticker'] for x in pending['proposal']['possible_candidates'] if float(x['weight_pct'])>0)
        verify_quote_evidence(required,q,m,meta,asof,now,lm.expected_local_close,require_all=False)
        blocked=hybrid.validate_execution_quotes(required,q,pending['proposal']['decision_session'],recorded,now,listing_calendar)
        if blocked:
            pending['last_execution_check']={'checked_at_utc':now.isoformat(),'blocked_tickers':blocked}
        else:
            trial=copy.deepcopy(state)
            # Same execution adapter, same minimum trade, same fees and fiscal rules.
            done=hybrid.execute(trial,pending['proposal'],q,now,pa,pending['kind'])
            if done:
                pa.validate_state(trial)
                for order in trial['orders'][len(previous):]:
                    order['strategy']=engine;order['phase']='FORWARD_PAPER'
                trial['processed_decision_dates'].append(pending['proposal']['decision_session'])
                trial['pending']=None
                state=trial
            else:
                pending['last_execution_check']={'checked_at_utc':now.isoformat(),'reason':'EXECUTION_GUARD'}
    if state['orders'][:len(previous)]!=previous:raise ValueError('Historical order prefix changed')
    verify_quote_evidence(state['holdings'],q,m,meta,asof,now,lm.expected_local_close,require_all=True)
    pa.validate_state(state)
    port=pa.generate_portfolio(state,q,{},now)
    state['last_nav_eur']=port['nav_mark_to_market_eur'];state['last_valuation_session']=ds
    if state['comparison_start'] is None:state['comparison_start']=ds
    pa.reconcile_daily_nav(state,port,q,now)
    if any(t not in q.get('close_eur',{}) for t in state['holdings']):raise ValueError('Missing held quote')
    p=proposal(m,meta,asof,positions=hybrid.positions(state,lm.v2),nav_eur=state['last_nav_eur'])
    p.update(source_original_engine=False,engine_source=engine)
    state['last_proposal']=p
    slot=review_slot(asof.date(),ANCHOR)
    if slot is not None and asof.date()>=slot['actual'] and slot['week'] not in processed_review_weeks(state['processed_decision_dates'],ANCHOR):
        if state['pending'] is None:
            state['pending']={'kind':'full' if not state['processed_decision_dates'] or slot['full'] else 'weekly',
                 'proposal':p,'recorded_at_utc':now.isoformat(),'review_week':slot['week']}
        elif state['pending']['review_week']!=slot['week']:
            state.setdefault('blocked_review_slots',{}).setdefault(slot['nominal'].isoformat(),{'reason':'EARLIER_PENDING_DECISION','pending_decision':state['pending']['proposal']['decision_session']})
    next_slot=next_full_review(asof.date(),state['processed_decision_dates'],ANCHOR)
    port.update(variant=engine,comparison_start=state['comparison_start'])
    result={'status':'PAPER_APPROX_LEDGER_ACTIVE','engine':engine,'session':ds,'recorded_at_utc':now.isoformat(),
       'portfolio':port,'shared_input':desc,'source_data_audit':audit,'proposal':p,'proposal_status':'READY',
       'new_orders':state['orders'][len(previous):],'pending':state['pending'],
       'next_full_rotation_decision_date':str(next_slot['actual']),'review_calendar_policy':REVIEW_POLICY,
       'blocked_review_slots':state.get('blocked_review_slots',{}),**policy_metadata(ds),
       'limitations':['Existing Confidence70/Hybrid previous completed close PAPER proxy, no broker fills.',
       'Common live base factors and alpha calibration; no claim of historical replay parity.',
       'Existing adapter does not book cash interest, dividend cash flows or SPY sleeve.',
       'Universe as observed, not certified historical PIT; prospective only.']}
    if simulation:
        result['simulation']=simulation
    save(out/'state.json',state);save(out/'portfolio.json',port);save(out/'latest.json',result)
    print(json.dumps({'mode':mode,'session':ds,'nav':port['nav_net_liquidation_eur'],'new_orders':len(result['new_orders'])}))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--mode',choices=MODES,required=True)
    args=parser.parse_args()
    out=ROOT/'ledger'/args.mode
    try:run(args.source.resolve(),args.mode)
    except Exception as exc:
        hybrid.save(out/'failure.json',{'status':'BLOCKED','recorded_at_utc':dt.datetime.now(UTC).isoformat(),'reason':str(exc),'traceback':traceback.format_exc()[-5000:]})
        raise
    else:(out/'failure.json').unlink(missing_ok=True)
