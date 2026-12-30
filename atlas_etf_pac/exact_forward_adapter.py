"""Causal prospective PAPER adapter for the historical accounting kernel.
No broker orders. Conditional close rules are simulated, not executable market
orders. Cash interest is zero, independent of broker. The original macro
risk-free indicator is kept unchanged for the strategy's stress signal.
"""
from __future__ import annotations
import sys
import valuation_recovery as recovery
import copy,datetime as dt,hashlib,json,math,subprocess
from pathlib import Path
import pandas as pd
import engine as legacy
from exact_accounting import advance
from exact_seed_bridge import from_live
UTC=dt.timezone.utc
POLICY='PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING'
SEED_COMMIT='547ceea66f719670e9b47f22ffc1897868f474ca'
SEED_BLOB='c243810bb7f9cc33c91b8ceb7c97a478a71f73d8'
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def cfg_exact(c):
    return dict(c,initial_eur=c['initial_cash_eur'],monthly_pac_eur=c['monthly_contribution_eur'])
def next_session(c,day):
    return str(legacy.listing_calendar(c['equity_ticker']).next_session(pd.Timestamp(day)).date())
def cutoff(c,target):
    closes=[]
    for ticker in (c['equity_ticker'],c['defensive_ticker']):
        cal=legacy.listing_calendar(ticker)
        if cal.is_session(pd.Timestamp(target)):
            closes.append(cal.session_close(pd.Timestamp(target)).to_pydatetime())
    if not closes:raise ValueError('NO_LISTING_SESSION')
    return min(closes)-dt.timedelta(minutes=30)
def history_hash(feeds,day):
    return digest({k:[r for r in feeds[k] if r['date']<=day] for k in ('equity','bond')})
def rf_proxy(macro,day):
    # Cash remuneration is a broker-specific feature, deliberately excluded.
    # Macro RF remains in CausalStress: it is NOT the account's cash interest.
    return {'month':None,'annualized_rate':0.,'daily_rate':0.,
            'policy':'ZERO_CASH_INTEREST_BROKER_INDEPENDENT'}

def migrate_sealed_plan(c,root,now):
    """Supersede only the unexecuted plan's cash-interest assumption.
    Preserve the original plan, macro snapshot, targets, and all ledger bytes.
    A new Git publication before cutoff is mandatory for execution.
    """
    env=legacy.read(root/'ledger.json');st=env['state'];day=st['last_session']
    if env['state_sha256']!=digest(st):raise ValueError('LEDGER_HASH_MISMATCH')
    path=root/'plans'/(day+'.json')
    if not path.exists():return False
    old=legacy.read(path)
    if old['rf']==rf_proxy(old['macro'],day):return False
    target=next_session(c,day);limit=cutoff(c,target)
    if now>=limit or old['execution_session']!=target or old['decision_session']!=day:
        raise ValueError('ZERO_INTEREST_CHANGE_AFTER_CUTOFF')
    if old['state_sha256']!=digest(st) or old['config_sha256']!=digest(c) or old['macro_sha256']!=digest(old['macro']):
        raise ValueError('ORIGINAL_PLAN_INTEGRITY_FAILURE')
    if old['policy']!=POLICY or old['cutoff_utc']!=limit.isoformat() or old['real_broker_orders']!=0:
        raise ValueError('ORIGINAL_PLAN_POLICY_MISMATCH')
    published=publication(path)
    if not dt.datetime.fromisoformat(old['created_at_utc'])<=published<=now<limit:
        raise ValueError('ORIGINAL_PLAN_NOT_PUBLISHED_BEFORE_CUTOFF')
    archive=root/'plans'/'superseded'/(day+'_'+digest(old)+'.json')
    if archive.exists() and legacy.read(archive)!=old:raise ValueError('SUPERSESSION_ARCHIVE_CHANGED')
    legacy.save(archive,old)
    p=copy.deepcopy(old);p['rf']=rf_proxy(old['macro'],day);p['created_at_utc']=now.isoformat()
    p['supersedes_sha256']=digest(old);p['supersession_reason']='USER_AUTHORIZED_ZERO_CASH_INTEREST'
    legacy.save(path,p)
    return True

def build_plan(c,st,feeds,now):
    day=st['last_session'];target=next_session(c,day)
    if feeds['session']!=day or now>=cutoff(c,target):raise ValueError('NO_PROSPECTIVE_PLAN_WINDOW')
    if not feeds['bond_usable']:raise ValueError('NO_VERIFIED_DEFENSIVE_HISTORY')
    macro=copy.deepcopy(feeds['macro'])
    sig=legacy.signal(feeds,c)
    if not macro:raise ValueError('NO_OBSERVED_MACRO')
    if bool(st['core']['units'])!=sig['core_in'] or bool(st['sat']['units'])!=sig['satellite_in']:
        raise ValueError('SIGNAL_AND_CUSTODY_DIVERGE')
    return {'policy':POLICY,'decision_session':day,'execution_session':target,
            'created_at_utc':now.isoformat(),'cutoff_utc':cutoff(c,target).isoformat(),
            'state_sha256':digest(st),'config_sha256':digest(c),'prior_history_sha256':history_hash(feeds,day),
            'macro':macro,'macro_sha256':digest(macro),'rf':rf_proxy(macro,day),
            'pending_original_actions':sig['pending_original_actions'],
            'conditional_rules':['ORIGINAL_SECOND_SATELLITE_EXIT_STRESS_AT_CLOSE','MONTHLY_UNDERWEIGHT_AT_CLOSE'],
            'real_broker_orders':0}
def verify_plan(c,st,p,feeds,publication,now):
    day=st['last_session'];target=next_session(c,day)
    created=dt.datetime.fromisoformat(p['created_at_utc']);limit=cutoff(c,target)
    if p['policy']!=POLICY or p['decision_session']!=day or p['execution_session']!=target or feeds['session']!=target:
        raise ValueError('PLAN_SESSION_MISMATCH')
    if not (created<=publication<limit<=now) or p['cutoff_utc']!=limit.isoformat():
        raise ValueError('PLAN_NOT_PUBLISHED_BEFORE_CUTOFF')
    if p['state_sha256']!=digest(st) or p['config_sha256']!=digest(c) or p['macro_sha256']!=digest(p['macro']):
        raise ValueError('PLAN_STATE_OR_CONFIG_CHANGED')
    if p['rf']!=rf_proxy(p['macro'],day) or p['prior_history_sha256']!=history_hash(feeds,day):
        raise ValueError('PLAN_RATE_OR_PAST_INPUT_REVISED')
    if legacy.completed_cutoff(now,c['equity_ticker']).isoformat()!=target:
        raise ValueError('NO_RETROACTIVE_OR_MISSED_SESSION_FILL')
def step(c,st,p,feeds,published,now):
    verify_plan(c,st,p,feeds,published,now)
    day=p['decision_session'];target=p['execution_session']
    stress=legacy.CausalStress(c,p['macro'])
    replay=legacy.v23.replay_strategy(feeds['equity'],c,stress)
    last=replay.latest
    if last['date']!=target:raise ValueError('SIGNAL_SESSION_MISMATCH')
    prefix=[r for r in feeds['equity'] if r['date']<=day]
    prev=legacy.v23.replay_strategy(prefix,c,stress).latest
    if prev['pending_actions']!=p['pending_original_actions']:
        raise ValueError('SEALED_SIGNAL_CHANGED')
    trans=last['executed'].split(';') if last['executed'] else []
    # Only the original same-bar stress branch is permitted without a direct
    # pending CORE_EXIT; it was explicitly precommitted as a conditional rule.
    expected={'SELL_SATELLITE_NEXT_SESSION':'SATELLITE_EXIT','BUY_SATELLITE_NEXT_SESSION':'SATELLITE_ENTRY',
              'SELL_CORE_NEXT_SESSION':'CORE_EXIT','BUY_CORE_NEXT_SESSION':'CORE_ENTRY'}
    allowed={expected[x] for x in p['pending_original_actions']}
    immediate=any(e['date']==target and e['event']=='CORE_EXIT_STRESS_2OF3' for e in replay.events)
    if immediate and 'SATELLITE_EXIT' in allowed:allowed.add('CORE_EXIT')
    if not set(trans)<=allowed:raise ValueError('UNATTESTED_TRANSITION')
    price=legacy.prices_for_session(feeds,target,bool(st['def_units']))
    defensive='CASH'
    if 'CORE_EXIT' in trans:
        signal_day=target if immediate else day
        bond=[r for r in feeds['bond'] if r['date']<=signal_day]
        if len(bond)<127 or bond[-1]['date']!=signal_day:raise ValueError('MISSING_DEFENSIVE_SIGNAL_PRICE')
        momentum=legacy.v23.mom([r['close'] for r in bond],len(bond)-1,126)
        if not math.isfinite(momentum):raise ValueError('INVALID_DEFENSIVE_MOMENTUM')
        defensive='BOND' if momentum>0 else 'CASH'
    if st['def_units'] or defensive=='BOND':
        if price['BOND'] is None or legacy.completed_cutoff(now,c['defensive_ticker']).isoformat()!=target:
            raise ValueError('MISSING_COMPLETED_DEFENSIVE_PRICE')
    new,point=advance(st,cfg_exact(c),{'date':target,'equity':price['EQUITY'],
                  'bond':price['BOND'] if price['BOND'] is not None else float('nan'),'rf':p['rf']['daily_rate']},
                  transitions=trans,core_in=last['core_in'],sat_in=last['satellite_in'],defensive=defensive)
    if new['orders'][:len(st['orders'])]!=st['orders']:raise ValueError('ORDER_HISTORY_REVISED')
    return new,point
def publication(path):
    stamp=subprocess.check_output(['git','-C',str(path.parent),'log','-1','--format=%cI','--',path.name],text=True).strip()
    if not stamp:raise ValueError('PLAN_NOT_PUBLISHED')
    return dt.datetime.fromisoformat(stamp)
def finalize_verified_session(c,env,feeds,root,now):
    """Persist a validated session independently of the next plan.
    An unavailable future plan is a blocker for future fills, not grounds
    to discard an already verified current-session valuation.
    """
    st=env['state'];path=root/'plans'/(st['last_session']+'.json')
    reason=None;proof_status='NOT_AVAILABLE'
    if path.exists():
        p=legacy.read(path)
        if p['rf']!=rf_proxy(p['macro'],st['last_session']):raise ValueError('ZERO_INTEREST_PLAN_MIGRATION_REQUIRED')
        if p['state_sha256']!=digest(st) or p['config_sha256']!=digest(c) or p['prior_history_sha256']!=history_hash(feeds,st['last_session']):
            raise ValueError('FROZEN_PLAN_REVISED')
        proof_status='EXISTING_SEALED_PLAN'
    else:
        try:
            p=build_plan(c,st,feeds,now)
            # Store only dated closes used by this exact plan in the primary.
            if root==legacy.ROOT/'exact_forward':
                p['observed_closes']={key:rows[-1]['close'] for key in ('equity','bond')
                                      if (rows:=feeds[key]) and rows[-1]['date']==st['last_session']}
            legacy.save(path,p);proof_status='SEALED_AWAITING_GIT_PUBLICATION'
        except (ValueError,KeyError,legacy.InsufficientData) as exc:
            p=None;reason=str(exc)[:250]
    legacy.save(root/'ledger.json',env)
    report={'status':'EXACT_ACCOUNTING_PAPER_SHADOW_READY' if p else 'EXACT_ACCOUNTING_PAPER_SHADOW_WAITING_NEXT_PLAN',
          'session':st['last_session'],'nav_eur':st['last_nav'],
          'cash_eur':st['core']['cash']+st['sat']['cash']+st['def_cash'],
          'archived_orders':env['origin']['archived_order_count'],'new_orders':len(st['orders']),
          'state_sha256':env['state_sha256'],'policy':POLICY,'rf':p['rf'] if p else None,
          'next_plan_status':proof_status,'next_plan_blocker':reason,
          'verified_nav_points':len(env['nav']),
          'historical_parity_on_matched_inputs':True,'cash_interest_policy':'ZERO_CASH_INTEREST_BROKER_INDEPENDENT',
          'historical_cash_rate_policy_differs':True,'live_full_parity_certified':False,
          'real_broker_orders':0,'authoritative':False}
    if env['nav'] and env['nav'][-1].get('provenance'):
        report['provenance']=env['nav'][-1]['provenance']
    report['verified_restoration']=feeds.get('verified_restoration')
    legacy.save(root/'latest.json',report)
    return report
def wait_for_next_completed_session(c,env,root,now):
    """Report an already booked session without re-reading stale vendor prices.
    Never change ledger or plan; only the normal step may advance accounting.
    """
    st=env['state'];day=st['last_session'];target=next_session(c,day)
    due=legacy.completed_cutoff(now,c['equity_ticker']).isoformat()
    if due<day:raise ValueError('CLOCK_OR_CALENDAR_BEHIND_LEDGER')
    if due!=day:return None
    path=root/'plans'/(day+'.json')
    if not path.exists():return None
    p=legacy.read(path);limit=cutoff(c,target)
    if p['policy']!=POLICY or p['decision_session']!=day or p['execution_session']!=target:
        raise ValueError('SEALED_PLAN_SESSION_MISMATCH')
    if p['state_sha256']!=digest(st) or p['config_sha256']!=digest(c) or p['macro_sha256']!=digest(p['macro']):
        raise ValueError('PLAN_STATE_OR_CONFIG_CHANGED')
    if p['rf']!=rf_proxy(p['macro'],day) or p['cutoff_utc']!=limit.isoformat() or p['real_broker_orders']!=0:
        raise ValueError('SEALED_PLAN_POLICY_MISMATCH')
    created=dt.datetime.fromisoformat(p['created_at_utc']);published=publication(path)
    if not created<=published<limit or published>now:
        raise ValueError('PLAN_NOT_PUBLISHED_BEFORE_CUTOFF')
    return {'status':'WAITING_NEXT_COMPLETED_SESSION','session':day,'next_session':target,
            'nav_eur':st['last_nav'],'cash_eur':st['core']['cash']+st['sat']['cash']+st['def_cash'],
            'archived_orders':env['origin']['archived_order_count'],'new_orders':len(st['orders']),
            'state_sha256':env['state_sha256'],'policy':POLICY,'rf':p['rf'],
            'next_plan_status':'SEALED_PUBLISHED_AWAITING_CLOSE','verified_nav_points':len(env['nav']),
            'data_status':'NOT_REACQUIRED_NO_NEW_COMPLETED_SESSION',
            'live_full_parity_certified':False,'real_broker_orders':0,'authoritative':False}

def main():
    now=dt.datetime.now(UTC);c=legacy.read(legacy.CONFIG)
    root=legacy.ROOT/'exact_forward';root.mkdir(exist_ok=True)
    state_path=root/'ledger.json';latest=root/'latest.json'
    try:
        if state_path.exists():
            env=legacy.read(state_path)
            if env['state_sha256']!=digest(env['state']):raise ValueError('LEDGER_HASH_MISMATCH')
        else:
            raw=legacy.read(legacy.STATE)
            blob=subprocess.check_output(['git','-C',str(legacy.ROOT),'hash-object','state.json'],text=True).strip()
            if blob!=SEED_BLOB:raise ValueError('ACTUAL_BASELINE_CHANGED_REQUALIFY')
            seed=from_live(raw,cfg_exact(c),source_commit=SEED_COMMIT,source_blob=blob)
            env={'schema':1,'origin':seed,'state':seed['state'],'state_sha256':digest(seed['state']),'nav':[]}
        st=env['state'];day=st['last_session']
        if state_path.exists():
            waiting=wait_for_next_completed_session(c,env,root,now)
            if waiting is not None:
                if env['nav'] and env['nav'][-1].get('provenance'):
                    waiting['provenance']=env['nav'][-1]['provenance']
                legacy.save(latest,waiting)
                print(latest.read_text());return 0
        feeds=legacy.historical_feeds(c,now)
        due=legacy.completed_cutoff(now,c['equity_ticker']).isoformat()
        if feeds['session']<day or feeds['session']<due:
            raise ValueError('STALE_PROVIDER_SESSION expected='+due+' observed='+feeds['session']+' ledger='+day)
        path=root/'plans'/(day+'.json')
        feeds=recovery.reconcile(sys.modules[__name__],c,feeds,root/"plans")
        if feeds['session']>next_session(c,day):
            env=recovery.recover(sys.modules[__name__],c,env,feeds,root,now)
        elif feeds['session']!=day:
            if not path.exists():raise ValueError('MISSING_PUBLISHED_PLAN_NO_BACKFILL')
            new,point=step(c,st,legacy.read(path),feeds,publication(path),now)
            env['state']=new;env['state_sha256']=digest(new);env['nav'].append(point);st=new
        finalize_verified_session(c,env,feeds,root,now)
        print(latest.read_text());return 0
    except Exception as e:
        legacy.save(latest,{'status':'BLOCKED','reason':str(e)[:250],'real_broker_orders':0,'authoritative':False})
        print(latest.read_text());return 2
if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--migrate-zero-interest-plan']:
        print('ZERO_INTEREST_PLAN_SUPERSEDED',migrate_sealed_plan(legacy.read(legacy.CONFIG),legacy.ROOT/'exact_forward',dt.datetime.now(UTC)))
    else:raise SystemExit(main())
