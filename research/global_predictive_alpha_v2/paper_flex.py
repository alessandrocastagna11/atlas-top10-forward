"""Opt-in PAPER-only fallback for Alpha's initial and contiguous FLEX sessions.

The original ranking and audited financial kernel remain unchanged.
A delayed current signal can be used with the last verified close for a
prospective estimated fill. This is NOT a historical fill or exact parity.
Existing FLEX holdings may continue only with an intact prior receipt and
verified price-denomination anchors. One missed observation may be skipped
prospectively, with a separately disclosed estimated stamp charge. No
historical fills or invented historical NAV are recorded.
"""
from __future__ import annotations
import datetime as dt
import json
import math
import os
from contextlib import contextmanager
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

def expected_close(symbol,source):
    suffix=symbol.rpartition('.')[2] if '.' in symbol else ''
    if suffix not in x.CALENDARS:
        return source
    cal=x.xc.get_calendar(x.CALENDARS[suffix])
    return str(cal.date_to_session(source,direction='previous').date())

def dated_anchors(signal,dates):
    result={}
    for day in sorted(set(dates.values())):
        symbols={s for s,d in dates.items() if d==day}
        result.update(x.prior_anchors(signal,day,symbols))
    return result

def initial_estimate(st, signal, marks, now, quarantine):
    require(empty(st),'FLEX_ONLY_UNARMED_EMPTY_ACCOUNT')
    return estimate(st,signal,marks,now,quarantine)

RESUME_HASH='426a074a835b01cd721c4319df3a08b0c32d8c347fcb89dfc3f4b038aa045ca2'

def resume_days(out,state,day):
    if not ('2026-12-24'<=day<='2026-12-30' and fingerprint(state)==RESUME_HASH):
        return []
    d=state['session']
    days=[]
    while d<=day:
        require(not (out/'proofs'/(d+'.json')).exists(),'FLEX_PROOF_REQUIRES_REVIEW')
        if d!=state['session']:
            require(not (out/'flex_receipts'/(d+'.json')).exists(),'FLEX_CONFLICTING_RECEIPT')
            days.append(d)
        d=x.next_day(d)
    require(days[-1]==day,'FLEX_INVALID_RESUME_SESSION')
    return days

def cnq_factor(signal):
    # https://www.cnrl.com/wp-content/uploads/2026/11/1105-Dividend.pdf
    from io import BytesIO
    from zipfile import ZipFile
    from hashlib import sha256
    import pandas as pd
    from .shared_ranking import read_price_frame
    from .preflight import timestamp
    url=f'https://raw.githubusercontent.com/{observer.REPOSITORY}/{signal["producer_commit"]}/{observer.SOURCE_DIR}/shared_inputs/latest.zip'
    data=observer.fetch(url,32_000_000)
    require(sha256(data).hexdigest()==signal['archive_sha256'],'ALPHA_ARCHIVE_CHANGED')
    with ZipFile(BytesIO(data)) as z:
        j=json.loads(z.read('manifest.json'))['frame_symbols'].index('CNQ.TO')
        f=read_price_frame(z,j,'CNQ.TO',pd.Timestamp(signal['session']),timestamp(signal['cutoff_utc'],'cutoff')).loc['2026-12-10':]
        require((f.quote_currency=='CAD').all() and f.at[pd.Timestamp('2026-12-15'),'dividend']==.625
                and f.dividend.abs().sum()==.625,'FLEX_CNQ_EVENT_CHANGED')
        factor=1-.625/float(f.at[pd.Timestamp('2026-12-14'),'raw_close'])
        require(0<factor<1 and math.isclose(factor,float(f.iloc[0].adj_close/f.iloc[0].raw_close),rel_tol=1e-5),'FLEX_CNQ_FACTOR')
        return factor

def estimate(st,signal,marks,now,quarantine,*,prior_receipt=None,prior_anchors=None,allow_one_gap=False,resume_out=None):
    starting=empty(st)
    gap=None
    days=resume_days(resume_out,st,signal["session"]) if resume_out is not None else []
    factor=1.
    held={s for s,q in zip(st['symbols'],st['kernel']['q']) if q>0}
    if not starting:
        require(prior_receipt and prior_anchors is not None,'FLEX_MISSING_PRIOR_RECEIPT')
        if days:
            gap=days[-1]
            factor=cnq_factor(signal)
        if allow_one_gap and signal['session']==x.next_day(st['session']):
            gap=signal['session']
        require((st['session']==signal['session'] or gap is not None) and st['session']==prior_receipt['execution_session']
                and prior_receipt['state_sha256']==fingerprint(st)
                and prior_receipt['execution_mode']==MODE
                and prior_receipt['quote_session']==prior_receipt['decision_session']
                and x.next_day(prior_receipt['quote_session'])==st['session']
                and prior_receipt['real_money_orders']==st['real_money_orders']==0,
                'FLEX_PRIOR_RECEIPT_MISMATCH')
        require(st['legacy_stamp_liability_eur']==0 and st['profile']==x.PROFILE,
                'FLEX_UNSUPPORTED_ACCOUNT')
        require(st['kernel']['last_index']>=1 and st['session'] in st['equity'],
                'FLEX_PRIOR_STATE_INVALID')
        # The synthetic units depend on the adjusted denomination. Never
        # silently rescale committed units after a provider history revision.
        anchors={s:float(v) for s,v in zip(st['symbols'],st['kernel']['last']) if s in held}
        require(held<=set(prior_anchors),'FLEX_MISSING_HELD_ANCHOR')
        for s,v in anchors.items():
            if days and s=='CNQ.TO':
                require(math.isclose(v*factor,float(prior_anchors[s]),rel_tol=1e-5),'FLEX_CNQ_ANCHOR')
                continue
            require(math.isfinite(v) and v>0 and math.isclose(v,float(prior_anchors[s]),rel_tol=.001,abs_tol=1e-8),
                    'FLEX_HELD_ANCHOR_REVISED_'+s)
    else:
        anchors={}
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
    closes,cutoff=x.cutoff_for(set(ranks)|held,target)
    require(now>=cutoff,'FLEX_STRICT_WINDOW_STILL_OPEN')
    # Holiday closes count for feed completeness only, never for execution.
    expected={s:expected_close(s,source) for s in set(ranks)|held}
    observed={s for s,d in expected.items() if usable_mark(marks.get(s),d)}
    covered=observed & set(ranked)
    require(len(covered)*100>=95*len(ranked),
            f'FLEX_PRICE_COVERAGE_BELOW_95_PERCENT {len(covered)}/{len(ranked)}')
    valid={s for s in observed if expected[s]==source and s in closes and s.upper() not in quarantine}
    good=valid & set(ranked)
    frozen=held-valid
    reasons={s:('QUARANTINE' if s.upper() in quarantine else 'NO_VERIFIED_PRICE' if s not in observed
                 else 'LOCAL_HOLIDAY' if expected[s]!=source else 'MARKET_CLOSED')
             for s in sorted((set(ranked)|held)-valid)}
    # Preserve the last verified EUR mark until a new one is available.
    dates={s:prior_receipt.get('held_quote_sessions',{}).get(s,prior_receipt['quote_session']) for s in held}
    holiday={s:expected[s] for s in frozen & observed if expected[s]!=source and s.upper() not in quarantine}
    local=dated_anchors(signal,holiday)
    names=sorted(set(st['symbols'])|set(ranks))
    armed=strict.arm(st,signal) if starting else st
    old=x.remap(armed,names)
    if days:
        j=names.index('CNQ.TO')
        old['q'][j]/=factor
        old['last'][j]*=factor
    for s in frozen:
        j=names.index(s)
        if s in local:
            old['last'][j]=local[s]
            dates[s]=expected[s]
        elif s in observed and expected[s]==source and s.upper() not in quarantine:
            old['last'][j]=float(marks[s]['adjusted_eur'])
            dates[s]=source
        require(math.isfinite(old['last'][j]) and old['last'][j]>0,'FLEX_NO_VERIFIED_FROZEN_MARK')
    gap_levy=0.
    if gap:
        # Apply the existing one-day FLEX stamp estimate per omitted session.
        # Synthetic redenomination preserves total cost basis and anchor NAV.
        count=len(days) or 1
        gap_levy=sum(float(q)*(float(old['last'][j]) if names[j] in frozen else float(marks[names[j]]['adjusted_eur']))
                     for j,q in enumerate(old['q']) if q>0)*.002/252*count
        require(math.isfinite(gap_levy) and 0<=gap_levy<=old['cash'],'FLEX_GAP_STAMP_CASH_INSUFFICIENT')
        old['cash']-=gap_levy
        old['last_index']+=count
    i=old['last_index']+1
    P=np.full((i+1,len(names)),np.nan);raw=P.copy();rank=P.copy()
    mask=np.zeros(P.shape,bool)
    for j,s in enumerate(names):
        if s in ranks:
            mask[i-1,j]=True
            if ranks[s] is not None:
                rank[i-1,j]=ranks[s]
        if s in valid:
            P[i,j]=float(marks[s]['adjusted_eur'])
            raw[i,j]=float(marks[s]['eur'])
    # No observation is passed for a suspended holding. Do not count
    # a trading suspension as a delisting or rank confirmation.
    suspended={names.index(s) for s in frozen}
    saved={j:(old['bad'][j],old['stale'][j]) for j in suspended}
    for j in suspended:
        require(old['stale'][j]<20,'FLEX_EXISTING_STALE_LIMIT_REVIEW')
    order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
    nav,exp,new,events=advance_audited(P,raw,rank,order,mask,np.ones(i+1),
                                    np.full(i+1,int(target[:4]),dtype=np.int64),i,i,old)
    for j,(bad,stale) in saved.items():
        new['bad'][j]=bad
        new['stale'][j]=stale
        require(new['basis'][j]==old['basis'][j] and new['q'][j]>0,'FLEX_FROZEN_HOLDING_CHANGED')
    require(not any(e['action']=='WRITE_OFF' for e in events),'FLEX_UNEXPECTED_WRITE_OFF')
    # Never replace a quarantined/unpriced name with a lower-ranked buy.
    top=set(sorted(ranked,key=ranked.get)[:10])
    audit={'execution_mode':MODE,'decision_session':source,
           'execution_session':target,'executed_at_utc':now.isoformat(),
           'quote_session':source,'archive_sha256':signal['archive_sha256'],
           'producer_commit':signal['producer_commit'],'signal_sha256':fingerprint(signal),
           'strict_execution_parity':False,'synthetic_only':True,'real_money_orders':0}
    if days:
        audit.update(missing_unverifiable=days,cnq_adjustment_factor=factor,
                     stamp_method='ESTIMATED_FLEX_CURRENT_MARK_PER_MISSED_SESSION')
    audit.update(frozen_holdings={s:dates[s] for s in sorted(frozen)})
    result=[]
    if gap:
        result.append(dict(audit,session=target,action='FLEX_MISSED_SESSION_ACCOUNTING',
                           missed_session=gap,stamp_eur=gap_levy,cash_change_eur=-gap_levy,
                           historical_orders=0,historical_nav_created=False,
                           rank_confirmation_advanced=False))
    for event in events:
        event=dict(event,session=target,**audit)
        if 'column' in event:
            symbol=names[event['column']]
            event['symbol']=symbol
            if event['action'] in ('BUY','SELL'):
                require(symbol in valid,'FLEX_UNVERIFIED_TRADE')
                if event['action']=='SELL':
                    require(not starting and symbol in held,'FLEX_UNEXPECTED_SELL')
                else:
                    require(symbol in top or (not starting and event['reason']=='TOPUP' and
                            symbol in held and ranked.get(symbol,math.inf)<=25),'FLEX_UNEXPECTED_BUY')
                event['raw_reference_eur']=float(marks[symbol]['eur'])
                event['price_quality']='PREVIOUS_VERIFIED_CLOSE'
        result.append(event)
    for s in sorted(top-good-held):
        result.append(dict(audit,session=target,action='FLEX_DEFERRED_BUY',symbol=s,
                           reason='QUARANTINED_OR_NO_VERIFIED_PREVIOUS_CLOSE'))
    new_orders=sum(e['action'] in ('BUY','SELL') for e in result)
    require(new_orders==new['orders']-st['kernel']['orders'],'FLEX_ORDER_COUNT_MISMATCH')
    if starting:require(new_orders>0,'FLEX_NO_VALID_INITIAL_BUYS')
    require(target not in st['equity'],'FLEX_DUPLICATE_SESSION')
    state=dict(st,session=target,symbols=names,kernel=serialize(new),nav_net_eur=float(nav[0]),
               events=st['events']+result,equity=dict(st['equity'],**{target:float(nav[0])}))
    approximate=sum(e.get('execution_mode')==MODE and e['action'] in ('BUY','SELL') for e in state['events'])
    receipt=dict(audit,blocked_symbols=reasons,
                 held_quote_sessions={s:dates[s] if s in frozen else source for s,q in zip(names,new['q']) if q>0},
                 same_session_price_count=sum(expected[s]==source for s in covered),previous_state_sha256=fingerprint(st),state_sha256=fingerprint(state),
                 eligible_rank_count=len(ranked),usable_price_count=len(good),
                 observed_price_count=len(covered),quarantined_rank_count=sum(s.upper() in quarantine for s in ranked),
                 approximate_orders=approximate,new_approximate_orders=new_orders,
                 nav_quality='ESTIMATED_PREVIOUS_CLOSE',held_anchor_count=len(anchors),
                 max_held_anchor_relative_difference=max((abs(float(prior_anchors[s])/v-1) for s,v in anchors.items()),default=0.),
                 exposure=float(exp[0]),deferred_symbols=sorted(top-good-held),
                 missed_session=gap,missed_stamp_eur=gap_levy)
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
             blocked_symbols=receipt.get('blocked_symbols',{}),frozen_holdings=receipt.get('frozen_holdings',{}),
             price_coverage={k:receipt.get(k) for k in ('observed_price_count','same_session_price_count',
                             'eligible_rank_count','usable_price_count')},
             nav_quality=receipt['nav_quality'],missed_session=receipt.get('missed_session'),
             missed_stamp_eur=receipt.get('missed_stamp_eur',0.))
    observer.save(p,r)

@contextmanager
def local_reference():
    """Use the already checked-out producer commit, not a second API call.

    Only the exact branch-ref URL and the two files at that immutable
    commit are intercepted; all validation in the observer stays intact.
    """
    folder=os.environ.get('ATLAS_REFERENCE_FORWARD')
    commit=os.environ.get('ATLAS_REFERENCE_COMMIT')
    if not folder:
        yield
        return
    require(commit and len(commit)==40 and all(c in '0123456789abcdef' for c in commit),
            'FLEX_INVALID_LOCAL_COMMIT')
    path=Path(folder)
    status=path/'latest_status.json';bundle=path/'shared_inputs/latest.zip'
    require(status.is_file() and bundle.is_file(),'FLEX_LOCAL_REFERENCE_MISSING')
    url=f'https://api.github.com/repos/{observer.REPOSITORY}/git/ref/heads/{observer.SOURCE_BRANCH}'
    prefix=f'https://raw.githubusercontent.com/{observer.REPOSITORY}/{commit}/{observer.SOURCE_DIR}/'
    original=observer.fetch
    def fetch(uri,limit):
        if uri==url:
            body=json.dumps({'ref':'refs/heads/'+observer.SOURCE_BRANCH,
                             'object':{'type':'commit','sha':commit}}).encode()
        elif uri==prefix+'latest_status.json':
            require(status.stat().st_size<=limit,'FLEX_LOCAL_STATUS_TOO_LARGE')
            body=status.read_bytes()
        elif uri==prefix+'shared_inputs/latest.zip':
            require(bundle.stat().st_size<=limit,'FLEX_LOCAL_ARCHIVE_TOO_LARGE')
            body=bundle.read_bytes()
        else:
            return original(uri,limit)
        require(len(body)<=limit,'FLEX_LOCAL_INPUT_TOO_LARGE')
        return body
    observer.fetch=fetch
    try:
        yield
    finally:
        observer.fetch=original

def run(root,now,clock=observer.utc_now):
    with local_reference():
        return _run(root,now,clock)

def _run(root,now,clock):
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
    # A missing proof must not force a permanent freeze of a previously
    # estimated account. Skip only ONE session, only when no proof exists;
    # if any proof exists, let the exact adapter validate it, never bypass it.
    one_gap=bool(state['session'] and day==x.next_day(state['session']) and
                 (out/'flex_receipts'/(state['session']+'.json')).exists() and
                 not (out/'proofs'/(state['session']+'.json')).exists())
    resume=env['state_sha256']==RESUME_HASH and '2026-12-24'<=day<='2026-12-30'
    # Resolve each suspended holding against its own last dated anchor
    # before allowing a return to the exact route. Never replace a proof.
    previous=out/'flex_receipts'/(day+'.json')
    thaw=(day==state['session'] and previous.exists() and
          not (out/'proofs'/(day+'.json')).exists() and bool(x.read(previous).get('frozen_holdings')))
    fallback=one_gap or resume or thaw
    if fallback:
        try:
            if resume:resume_days(out,state,day)
            manifest=x.read(out/'reset_manifest.json')
            require(state['origin']['old_account']==manifest['old_account'],'ARCHIVE_IDENTITY_CHANGED')
            observed=observer.observe(out/'observation',now)
            require(observed['status']=='OBSERVING_SIGNALS' and observed['signal']['session']==day,
                    'FLEX_WAITING_CURRENT_SIGNAL '+str(observed.get('reason') or '')[:155])
            strict.report(out,state,'BLOCKED','FLEX_WAITING_PROSPECTIVE_ESTIMATE')
            rc=2
        except Exception as e:
            strict.report(out,state,'BLOCKED',str(e)[:200])
            return 2
    else:
        rc=strict.run(root,now)
        if rc and x.read(out/'latest.json').get('reason')=='WAITING_CURRENT_SIGNAL':
            path=out/'observation'/'latest.json'
            if path.exists():
                detail=x.read(path)
                if detail.get('requested_session')==day and detail.get('reason'):
                    strict.report(out,state,'BLOCKED','WAITING_CURRENT_SIGNAL '+str(detail['reason'])[:155])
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
    failure=x.read(out/'latest.json')
    if failure.get('reason')!='ALPHA_PROOF_AFTER_CLOSE_CUTOFF' and not (fallback and failure.get('reason')=='FLEX_WAITING_PROSPECTIVE_ESTIMATE'):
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
        # Include held symbols even when the new ranking drops one.
        # An empty value forbids the raw-lot carried-forward fallback.
        held={s for s,q in zip(state['symbols'],state['kernel']['q']) if q>0}
        marks=x.pinned_references(signal,dict.fromkeys(held),include_adjusted=True)
        quarantine=json.loads(os.environ.get('ATLAS_EXECUTION_QUARANTINE','{}'))
        if empty(state):
            updated,receipt=initial_estimate(state,signal,marks,clock(),quarantine)
        else:
            previous=out/'flex_receipts'/(state['session']+'.json')
            require(previous.exists(),'FLEX_MISSING_PRIOR_RECEIPT')
            prior=x.read(previous)
            dates={s:prior.get('held_quote_sessions',{}).get(s,prior['quote_session']) for s in held}
            require(all(d<=prior['quote_session'] for d in dates.values()),'FLEX_FUTURE_ANCHOR')
            anchors=dated_anchors(signal,dates)
            updated,receipt=estimate(state,signal,marks,clock(),quarantine,
                                     prior_receipt=prior,prior_anchors=anchors,allow_one_gap=one_gap,resume_out=out if resume else None)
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
