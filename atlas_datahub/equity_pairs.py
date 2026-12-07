"""Isolated, prospective equity PAPER pilots. No write to the legacy branches.

Use the original replay/ledger functions, with independently retrieved native
history; the legacy roster and cash-rate series remain explicit controls.
All prior orders and historical NAV observations are protected. Fail closed
on a missed session or unverified market input. No retroactive signal creation.
"""
from __future__ import annotations
import argparse,concurrent.futures,copy,datetime as dt,importlib.util,json,math,sys,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc
from .equity_parity import (RateGate,history,metadata,compare_history,confidence_match,confidence_signature)
from .parallel import due
from .issuer_dividends import EVENTS,reconcile_for_research,unresolved_event_context
from zoneinfo import ZoneInfo
from .pac_pair import git_blob,read,save
from .store import digest,encode
from .quarantine import registry,require_unaffected
UTC=dt.timezone.utc

def normalize(x):
    return json.loads(json.dumps(x,allow_nan=False,default=lambda v:v.item() if isinstance(v,np.generic) else str(v)))

TOP5_MIGRATION=json.loads('{"old_engine_sha256":"9551bc95b992e3a6cf450a02509279dfeca2815ab1e83eaaeed010a7bc178aab","new_run_git_blob":"83983c4703389db71316daea94e25b769e6a60b9","state_sha256":"ea54efcce4c86223b5b795be7e6b6014ab600641dc245646cd94d4a340334ee0","proofs_sha256":"b34c4594e584a25ae57439fda3e7dcf055fe4123d23899ed2effe37df8ceb7ad","session":"2026-12-04","release_commit":"ddb05f000edee0083e31d6e4c47b0024432ab575","qualification_run":47708709188}')

def top5_migration_allowed(a,seed,name):
    x=TOP5_MIGRATION
    return (name=='top5_mom10' and a['engine_sha256']==x['old_engine_sha256']
        and git_blob((seed/'challenger_top5/run.py').read_bytes())==x['new_run_git_blob']
        and a['state_sha256']==x['state_sha256'] and a['proofs_sha256']==x['proofs_sha256']
        and a['state']['valuation_session']==x['session'] and not a['state']['orders'])

def read_account(base,seed,out,name,engine_sha):
    raw=(seed/base['state_path']).read_bytes()
    if git_blob(raw)!=base['git_blob_sha1']:raise ValueError('BASELINE_BLOB_MISMATCH')
    initial=json.loads(raw)
    origin={'commit':base['source_commit'],'state_blob':base['git_blob_sha1'],'session':base['session']}
    path=out/'ledger.json'
    if path.exists():
        a=read(path)
        if a['origin']!=origin or (a['engine_sha256']!=engine_sha and not top5_migration_allowed(a,seed,name)) or a['state_sha256']!=digest(encode(a['state'])) or a['proofs_sha256']!=digest(encode(a['proofs'])):
            raise ValueError('LEDGER_INTEGRITY_FAILURE')
        if a['state']['orders'][:len(initial['orders'])]!=initial['orders']:raise ValueError('BASELINE_ORDER_PREFIX_CHANGED')
        return initial,origin,a['state'],a['proofs'],True
    return initial,origin,initial,{},False

def envelope(origin,engine_sha,state,proofs):
    state=normalize(state);proofs=normalize(proofs)
    return {'schema':1,'origin':origin,'engine_sha256':engine_sha,'mode':'PAPER_SHADOW_ONLY',
            'state':state,'state_sha256':digest(encode(state)),'proofs':proofs,'proofs_sha256':digest(encode(proofs))}

def exceeds_bound(value,bound):
    # A decimal boundary must not fail solely because binary subtraction
    # yields 0.0001500000000000945 instead of 0.00015.
    return value>bound and not math.isclose(value,bound,rel_tol=0.,abs_tol=1e-12)

def guard_session(old,target,base,exists):
    if not exists and target!=base:raise ValueError('BASELINE_ACTIVATION_MISSED_NO_RESET')
    if target<old:raise ValueError('SESSION_REGRESSION')
    cal=xc.get_calendar('XNYS')
    if target>old and cal.next_session(pd.Timestamp(old)).date().isoformat()!=target:
        raise ValueError('MISSED_SESSION_NO_BACKFILL')

def verify_prefix(old,new):
    if new['orders'][:len(old['orders'])]!=old['orders']:raise ValueError('ORDER_PREFIX_CHANGED')
    if not math.isfinite(float(new['cash_eur'])) or new['cash_eur']<-.0001:raise ValueError('INVALID_CASH')

def preserve_equity(old,new):
    for date,value in old.items():
        if date not in new or not math.isclose(value,new[date],rel_tol=1e-10,abs_tol=1e-6):
            raise ValueError('HISTORICAL_NAV_REVISED')
        new[date]=value
    return new

def top5_run(root,out,base,frames,vintages,cash,session,input_sha,qual,lm,rl,top,quarantine=None,reference_frames=None):
    out.mkdir(parents=True,exist_ok=True)
    seed=root/'top5_code'
    sha=digest((seed/'challenger_top5/run.py').read_bytes()+(root/'conf_code/strict_shadow/v4_exact_source/live_model.py').read_bytes())
    initial,origin,old,proofs,exists=read_account(base,seed,out,'top5_mom10',sha)
    previous=read(out/'ledger.json') if exists else {}
    migrations=list(previous.get('engine_migrations',[]))
    migrating=exists and previous['engine_sha256']!=sha
    target=str(session);day=pd.Timestamp(session);last=old['valuation_session']
    guard_session(last,target,base['session'],exists)
    lm.START_PAPER=top.START
    m,meta=lm.build_model(vintages,session,frames,shared_cash_rate=cash)
    cfg=top.setup(m,vintages)
    if quarantine and quarantine['instruments']:
        historical=[o['ticker'] for o in old['orders']]
        pending=[x['ticker'] for p in proofs.values() for x in p.get('targets',[])]
        require_unaffected(quarantine,historical_holdings=historical,held=list(old['positions']),pending=pending,global_inputs=['SPY'])
    if migrating:
        for d,proof in proofs.items():
            prior=top.choose_targets(m,cfg,pd.Timestamp(d),rl.positions_asof(old['orders'],dt.date.fromisoformat(d)))
            if not top.same_targets(prior,proof['targets']):
                raise ValueError('TOP5_MIGRATION_FROZEN_TARGET_MISMATCH')
        migrations.append({**TOP5_MIGRATION,'new_engine_sha256':sha,
            'recorded_at_utc':dt.datetime.now(UTC).isoformat(),'financial_state_changed':False})
    # The original replay is run with SHADOW proofs only, never legacy signals.
    # On a same-session retry no fills or NAV revisions are booked.
    state=copy.deepcopy(old)
    missed=[]
    if not exists or target>last:
        result,orders,missed=top.replay(m,cfg,day,old,proofs)
        if result is None:raise ValueError('MISSING_ORIGINAL_REPLAY')
        pos=copy.deepcopy(result.paper_positions);mark=m.raw.close_eur.loc[day]
        for ticker,p in pos.items():
            if ticker not in mark or not np.isfinite(mark[ticker]) or mark[ticker]<=0:raise ValueError('MISSING_HELD_MARK')
            p['market_value_eur']=float(p['shares']*mark[ticker])
        gross=float(result.paper_cash_eur+sum(p['market_value_eur'] for p in pos.values()))
        state={'engine':top.ENGINE,'capital_initial_eur':top.INITIAL,'orders':orders,'positions':pos,
          'cash_eur':float(result.paper_cash_eur),'nav_eur':gross,'nav_net_liquidation_eur':float(result.equity.iloc[-1]),
          'exposure':float(result.exposure.iloc[-1]),'valuation_session':target,
          'fees_eur':float(result.total_fees_eur),'slippage_eur':float(result.estimated_slippage_eur),
          'capital_gains_tax_eur':float(result.capital_gains_tax_eur),
          'tax_eur':float(result.capital_gains_tax_eur+result.foreign_dividend_tax_eur+result.italian_dividend_tax_eur+result.interest_tax_eur+result.stamp_duty_eur),
          'blocked_sales':int(result.blocked_sell_count),'simulation':old['simulation'],
          'equity_history':preserve_equity(old['equity_history'],{str(d.date()):float(v) for d,v in result.equity.items()})}
        verify_prefix(old,state)
        for o in state['orders'][len(old['orders']):]:
            decision=str(o['decision_date'])[:10];execution=str(o['date'])[:10]
            proof=proofs.get(decision,{})
            if execution!=target or decision>=execution or not proof.get('preopen_eligible') or proof.get('execution_session')!=execution:
                raise ValueError('UNATTESTED_OR_BACKDATED_FILL')
        if not exists:
            if state['orders']!=initial['orders'] or state['positions']!=initial['positions'] or abs(state['nav_eur']-initial['nav_eur'])>1e-6 or abs(state['cash_eur']-initial['cash_eur'])>1e-6:
                raise ValueError('BASELINE_ACCOUNTING_PARITY_FAILED')
            state=copy.deepcopy(initial)
    positions=rl.positions_asof(state['orders'],session)
    targets=top.choose_targets(m,cfg,day,positions)
    if not exists and not top.same_targets(targets,qual['engines']['top5_mom10']['native']):
        raise ValueError('BASELINE_TARGET_PARITY_FAILED')
    now=dt.datetime.now(UTC)
    if target not in proofs:
        execution,opens,preopen=top.exchange_plan(session,set(positions)|{x['ticker'] for x in targets},meta['ticker_to_market_symbol'],now)
        # Compare actual timestamp, never use baseline legacy publication time.
        proofs[target]={'engine':top.ENGINE,'decision_session':target,'first_recorded_at_utc':now.isoformat(),
           'execution_session':str(execution),'preopen_eligible':bool(targets) and preopen,'targets':targets,
           'candidate_exchange_opens':opens,'roster_sha256':meta['roster_sha256'],'shared_input_sha256':input_sha,
           'origin':'INDEPENDENT_DATAHUB_SHADOW'}
    if quarantine and quarantine['instruments']:
        # No model inputs are patched to match legacy. Compare original target
        # construction on both full universes before writing any ledger.
        refm,_=lm.build_model(vintages,session,reference_frames,shared_cash_rate=cash)
        refcfg=top.setup(refm,vintages)
        reference_targets=top.choose_targets(refm,refcfg,day,positions)
        if not top.same_targets(reference_targets,targets):
            raise ValueError('QUARANTINE_FULL_UNIVERSE_TARGET_PARITY_FAILED')
        require_unaffected(quarantine,historical_holdings=[o['ticker'] for o in state['orders']],
            held=list(state['positions']),targets=[x['ticker'] for x in targets],global_inputs=['SPY'])
    frozen=proofs[target]
    if not top.same_targets(frozen['targets'],targets):
        raise ValueError('TOP5_FROZEN_TARGET_CHANGED_ON_RETRY')
    # Frozen same-session proof cannot be overwritten by later provider revisions.
    e=envelope(origin,sha,state,proofs)
    e['engine_migrations']=migrations
    save(out/'ledger.json',e)
    return {'status':'BASELINE_VERIFIED' if target==base['session'] else 'ACTIVE','session':target,
        'independent_ledger':True,'independent_signal':True,'state_sha256':e['state_sha256'],'proofs_sha256':e['proofs_sha256'],
        'shadow_nav_eur':state['nav_eur'],'shadow_net_nav_eur':state['nav_net_liquidation_eur'],
        'shadow_cash_eur':state['cash_eur'],'shadow_positions':len(state['positions']),'shadow_orders_total':len(state['orders']),
        'shadow_new_orders':len(state['orders'])-len(old['orders']),'shadow_return_pct':100*(state['nav_eur']/state['capital_initial_eur']-1),
        'signal_session':target,'preopen_eligible':frozen['preopen_eligible'],'signal_recorded_at_utc':frozen['first_recorded_at_utc'],
        'engine_sha256':sha,'engine_migrations':migrations,'candidate_execution_session':frozen['execution_session'],'target_match_on_retry':top.same_targets(frozen['targets'],targets),
        'targets':frozen['targets'],'missed_decisions':missed,'minimum_trade_eur':cfg.minimum_trade_eur,
        'rebalance_band_weight':cfg.rebalance_band_weight,'real_money_orders':0,'origin':origin}

def confidence_run(root,out,base,frames,vintages,cash,session,input_sha,qual,lm,rl):
    from model_proposal import proposal
    import paper_account as pa
    seed=root/'conf_code';out.mkdir(parents=True,exist_ok=True)
    src=seed/'strict_shadow/v4_exact_source'
    sha=digest((src/'paper_account.py').read_bytes()+(src/'live_model.py').read_bytes()+(src/'model_proposal.py').read_bytes())
    initial,origin,old,proofs,exists=read_account(base,seed,out,'confidence70',sha)
    target=str(session);last=old['last_valuation_session'];guard_session(last,target,base['session'],exists)
    lm.START_PAPER=pd.Timestamp('2026-11-10')
    m,meta=lm.build_model(vintages,session,frames,shared_cash_rate=cash)
    positions=rl.positions_asof(old['orders'],session);close=m.raw.close_eur.loc[pd.Timestamp(session)]
    nav=float(old['cash_eur'])+sum(p.shares*float(close[t]) for t,p in positions.items())
    plan=proposal(m,meta,session,positions,nav)
    if not exists and (abs(nav-initial['last_nav_eur'])>1e-6 or not confidence_match(confidence_signature(plan),qual['engines']['confidence70']['native'])):
        raise ValueError('BASELINE_PROPOSAL_OR_NAV_PARITY_FAILED')
    now=dt.datetime.now(UTC)
    if target not in proofs:
        # The frozen model's original proposal is preserved with actual
        # capture time. Only pre-open verified candidates may be consumed.
        checks={}
        for ticker in sorted(set(positions)|{p['ticker'] for p in plan['possible_candidates']}):
            symbol=meta['ticker_to_market_symbol'].get(ticker,ticker.removeprefix('G::'))
            d,op=rl.symbol_next_open(symbol,session+dt.timedelta(days=1))
            _,verified=rl.listing_calendar(symbol)
            checks[ticker]={'session':str(d),'open_utc':op.isoformat(),'verified':verified}
        eligible=bool(checks) and all(v['verified'] and now<dt.datetime.fromisoformat(v['open_utc']) for v in checks.values())
        proofs[target]={'proposal':{**plan,'first_recorded_at_utc':now.isoformat(),'first_signal_sha256':input_sha,
              'universe_snapshot_recorded_date':meta['roster_recorded_date'],'as_recorded_no_retroactive_revisions':True},
            'preopen_eligible':eligible,'opens':checks}
    state=copy.deepcopy(old)
    # Do not rerun the previous-close proxy account merely to seed it.
    # Later advances are performed by its original adapter with isolated paths.
    if exists and target>last:
        quotes={'decision_session':target,'recorded_at_utc':now.isoformat(),
            'close_eur':{t:round(float(v),8) for t,v in close.items() if np.isfinite(v) and v>0},
            'ticker_price_dates':meta['ticker_price_dates'],'fx_currency_source_sessions':meta['fx_currency_source_sessions'],
            'fx_units_per_eur_asof':meta['fx_units_per_eur_asof'],'fx_rate_source':meta['fx_rate_source']}
        with tempfile.TemporaryDirectory(prefix='atlas-conf-shadow-') as tmp:
            d=Path(tmp)
            paths={'ROOT':d,'STATUS':d/'latest_status.json','STATE':d/'state.json','PORTFOLIO':d/'portfolio.json',
                'PROPOSAL':d/'proposal_last_close.json','PREOPEN':d/'preopen','QUOTES':d/'latest_quotes.json',
                'ORDER_PATH':d/'orders.csv','EQUITY':d/'equity.csv'}
            saved={k:getattr(pa,k) for k in paths}
            try:
                for k,v in paths.items():setattr(pa,k,v)
                pa.save(pa.STATE,state);pa.save(pa.QUOTES,quotes);pa.save(pa.PROPOSAL,plan)
                pa.save(pa.STATUS,{'signal_engine_status':'SIGNAL_READY'})
                for day,proof in proofs.items():
                    if proof['preopen_eligible'] and day<target:
                        pa.save(d/'proposals_by_session'/(day+'.json'),proof['proposal'])
                pa.run(now=now)
                state=read(pa.STATE)
            finally:
                for k,v in saved.items():setattr(pa,k,v)
        verify_prefix(old,state)
        if state['last_valuation_session']!=target:raise ValueError('VALUATION_SESSION_MISMATCH')
        prior={p['source_close_session']:p for p in old['equity_points']}
        current={p['source_close_session']:p for p in state['equity_points']}
        if any(current.get(k)!=v for k,v in prior.items()):raise ValueError('HISTORICAL_NAV_REVISED')
        for o in state['orders'][len(old['orders']):]:
            if o.get('paper_only') is not True or o.get('real_market_fill') is not False or str(o.get('simulation_recorded_at_utc',''))!=now.isoformat():
                raise ValueError('NON_PROSPECTIVE_OR_NON_PAPER_ORDER')
    pa.validate_state(state)
    e=envelope(origin,sha,state,proofs);save(out/'ledger.json',e)
    return {'status':'BASELINE_VERIFIED' if target==base['session'] else 'ACTIVE','session':target,
        'independent_ledger':True,'independent_signal':True,'state_sha256':e['state_sha256'],'proofs_sha256':e['proofs_sha256'],
        'shadow_nav_eur':state['last_nav_eur'],'shadow_cash_eur':state['cash_eur'],'shadow_positions':len(state['holdings']),
        'shadow_orders_total':len(state['orders']),'shadow_new_orders':len(state['orders'])-len(old['orders']),
        'shadow_return_pct':100*(state['last_nav_eur']/state['initial_cash_eur']-1),'minimum_trade_eur':plan['min_order_eur'],
        'signal_session':target,'preopen_eligible':proofs[target]['preopen_eligible'],
        'signal_recorded_at_utc':proofs[target]['proposal']['first_recorded_at_utc'],'target_equity_eur':plan['target_total_equity_value_eur'],
        'execution_adapter':pa.POLICY,'real_money_orders':0,'origin':origin}

def raw_price_revision(a):
    f=a.get('fields',{})
    return bool(f and (any(f[k]['different_cells'] for k in ('raw_close','volume')) or
                      any(f[k]['relative_over_1ppm'] for k in ('adj_close','adj_open'))))

def history_quality_revision(symbol,check):
    fields=check.get('fields',{})
    if not fields or any(f['missingness_mismatch'] for f in fields.values()):
        return True
    if raw_price_revision(check):
        return True
    div=fields['dividend']
    # Retry even known issuer patterns: if an independently acquired frame
    # already agrees there is no need to choose a synthetic replacement.
    return (exceeds_bound(div['max_relative_delta'] or 0,0.0003)
            or exceeds_bound(div['max_abs_delta'] or 0,0.00015))

def acquire_verified_history(symbol,session,reference,sessions,gate):
    expected=metadata(reference);last=str(reference.index[-1].date())
    first,info=history(symbol,session,expected,sessions,gate,last)
    if first is None:return first,info
    check=compare_history(reference,first)
    info.update(check)
    if not history_quality_revision(symbol,check):return first,info
    # A transport success is not a data-quality success. Request the other
    # endpoint independently; never fill any cell from the reference.
    host='query2' if info.get('provider_host')!='query2' else 'query1'
    alt,other=history(symbol,session,expected,sessions,gate,last,hosts=(host,))
    attempts=[{**info}]
    if alt is not None:
        other.update(compare_history(reference,alt))
        attempts.append({**other})
        if not history_quality_revision(symbol,other):
            other['source_reconciliation_attempts']=attempts
            other['source_reconciliation_policy']='INDEPENDENT_ALTERNATE_ENDPOINT_VERIFIED_NO_REFERENCE_SUBSTITUTION'
            return alt,other
    else:attempts.append(other)
    info['source_reconciliation_attempts']=attempts
    info['source_reconciliation_policy']='UNRESOLVED_PROVIDER_REVISION'
    return first,info

def qualify_native_frames(ref,frames,audit,observed_date):
    """Use issuer cash amounts only for reviewed USD-conversion patterns.
    Keep the raw audit and record the common corporate-action control.
    Never loosen price, missingness or unreviewed dividend bounds.
    """
    corrected=dict(frames);evidence={};violations=[]
    for s,a in audit.items():
        fields=a.get('fields')
        if not fields or any(v['missingness_mismatch'] for v in fields.values()):
            violations.append({'symbol':s,'reason':'HISTORY_SESSION_OR_MISSINGNESS_DIFFERENCE'});continue
        if any(fields[k]['different_cells'] for k in ('raw_close','volume')):
            violations.append({'symbol':s,'reason':'RAW_OR_VOLUME_RECONCILIATION_REQUIRED','raw_close':fields['raw_close'],'volume':fields['volume']})
        if any(fields[k]['relative_over_1ppm'] for k in ('adj_close','adj_open')):
            violations.append({'symbol':s,'reason':'ADJUSTED_HISTORY_REVIEW_REQUIRED','adj_close':fields['adj_close'],'adj_open':fields['adj_open']})
        div=fields['dividend']
        if s in EVENTS:
            try:
                ca,cb,e=reconcile_for_research(s,ref[s],frames[s],observed_date=observed_date)
                canonical=compare_history(ca,cb)['fields']['dividend']
                if canonical['different_cells']:raise ValueError('CANONICAL_DIVIDENDS_DIFFER')
                evidence[s]={'raw_dividend_audit':div,'issuer_evidence':e,'canonical_dividend_audit':canonical}
                corrected[s]=cb
            except (ValueError,KeyError,TypeError) as err:
                violations.append({'symbol':s,'reason':'ISSUER_RECONCILIATION_BLOCKED','detail':str(err)})
        elif exceeds_bound(div['max_relative_delta'] or 0,0.0003) or exceeds_bound(div['max_abs_delta'] or 0,0.00015):
            violations.append({'symbol':s,'reason':'DIVIDEND_RECONCILIATION_REQUIRED','dividend':div,
              'issuer_context':unresolved_event_context(s,div,observed_date)})
    return corrected,evidence,violations

def run(root,out):
    conf=root/'conf_code/strict_shadow/v4_exact_source'
    sys.path[:0]=[str(conf.resolve()),str((root/'top5_code/challenger_top5').resolve())]
    import live_model as lm,run_live as rl,shared_inputs,market_sessions as sessions
    spec=importlib.util.spec_from_file_location('atlas_top5_frozen',(root/'top5_code/challenger_top5/run.py').resolve())
    top=importlib.util.module_from_spec(spec);spec.loader.exec_module(top)
    now=dt.datetime.now(UTC);target=due(now)
    forward=root/'reference/strict_shadow/v4_exact_source/forward'
    st=read(forward/'latest_status.json');desc=st.get('last_verified_shared_input') or st['shared_input']
    if desc['decision_session']!=target:raise ValueError('WAITING_CURRENT_REFERENCE_ROSTER')
    session=dt.date.fromisoformat(target)
    base=read(out/'baselines.json')['pairs']
    qual=read(out.parent/'equity_parity/latest.json')
    if qual['coverage']['received']!=qual['coverage']['required'] or any(qual['engines'][k]['status']!='SIGNAL_PARITY_VERIFIED' for k in ('confidence70','top5_mom10')):
        raise ValueError('BASELINE_QUALIFICATION_NOT_VERIFIED')
    vintages,ref,cash=shared_inputs.load(forward,desc,target,desc['roster_sha256'])
    frames={};audit={};missing=[];gate=RateGate()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        jobs={pool.submit(acquire_verified_history,s,session,f,sessions,gate):s for s,f in ref.items()}
        for future in concurrent.futures.as_completed(jobs):
            s=jobs[future]
            try:
                f,a=future.result()
                if f is None:raise ValueError('NO_NATIVE_FRAME')
                audit[s]=a;frames[s]=f
            except Exception:missing.append(s)
    frames,evidence,violations=qualify_native_frames(ref,frames,audit,now.astimezone(ZoneInfo('Europe/Rome')).date().isoformat())
    qpath=out/'quarantine.json'
    quarantine=registry(violations,session=target,reference_sha256=desc['sha256'],received=len(frames),
                       required=len(ref),previous=read(qpath) if qpath.exists() else None,missing_symbols=missing)
    save(qpath,quarantine)
    violations=[v for x in quarantine['instruments'].values() for v in x['evidence']]
    sha=digest(encode({'native_hashes':{s:a['source_sha256'] for s,a in audit.items()},'issuer_evidence':evidence,'quarantine_policy_sha256':quarantine['policy_sha256']}))
    summary={'schema':1,'mode':'ISOLATED_EQUITY_PAPER_PILOTS','session':target,'input_sha256':sha,
         'reference_sha256':desc['sha256'],'coverage':len(frames),'roster_control':'LEGACY_AS_RECORDED',
         'cash_rate_control':'LEGACY_SHARED','same_vendor_yahoo':True,'real_money_orders':0,'formal_30_session_window_started':False,
         'checked_at_utc':dt.datetime.now(UTC).isoformat(),'issuer_evidence':evidence,
         'violations':violations,'quarantine':quarantine,'full_data_parity':quarantine['full_data_parity'],
         'corporate_action_control':'ISSUER_CANONICAL_AMOUNTS_SHARED_NOT_INDEPENDENT','engines':{}}
    if missing:
        summary['status']='QUARANTINE_AUDIT_ACTIVE_PARTIAL_COVERAGE'
        summary['engines']={k:{'status':'INDEPENDENT_REPLAY_NOT_QUALIFIED_PARTIAL_COVERAGE','real_money_orders':0} for k in ('confidence70','top5_mom10')}
        save(out/'equity_latest.json',summary)
        print('QUARANTINE_AUDIT_ACTIVE_PARTIAL_COVERAGE',len(frames),len(ref))
        return
    route=read(forward/'active_execution.json')
    if route.get('active_financial_engine')!='T9_ORIGINAL_PROSPECTIVE' or route.get('real_money_authorized') is not False:
        raise ValueError('UNVERIFIED_CONFIDENCE70_ACTIVE_ROUTE')
    # The legacy Confidence proxy is not the authoritative T9. Its archived
    # shadow ledger remains untouched, and no new proxy fills are generated.
    summary['engines']['confidence70']={'status':'WAITING_T9_SHADOW_MIGRATION','session':target,
        'reason':'LEGACY_PROXY_NOT_T9','real_money_orders':0,'release_authorized':False}
    for name in ('top5_mom10',):
        d=out/name
        try:
            r=top5_run(root,d,base[name],frames,vintages,cash,session,sha,qual,lm,rl,top,quarantine=quarantine,reference_frames=ref)
            r['quarantine_policy_sha256']=quarantine['policy_sha256']
            r['full_data_parity']=quarantine['full_data_parity']
            r['corporate_action_control']='ISSUER_CANONICAL_AMOUNTS_SHARED_NOT_INDEPENDENT'
            r['formal_30_session_window_started']=False
            # Rolling legacy account is read for comparison only, not for input
            # to the isolated ledger. Never use a mismatched valuation date.
            try:
                path=root/'reference/strict_shadow/v4_exact_source/forward/state.json' if name=='confidence70' else root/'top5_reference/challenger_top5/state.json'
                legacy=read(path);ld=legacy.get('last_valuation_session',legacy.get('valuation_session'))
                r['legacy_session']=ld
                if ld==target:
                    r['legacy_nav_eur']=legacy.get('last_nav_eur',legacy.get('nav_eur'))
                    r['legacy_orders_total']=len(legacy['orders']);r['nav_delta_eur']=r['shadow_nav_eur']-r['legacy_nav_eur']
            except (OSError,ValueError,KeyError):pass
        except Exception as e:
            r={'status':'BLOCKED','session':target,'error_type':type(e).__name__,
               'reason':str(e)[:160],'real_money_orders':0}
        save(d/'latest.json',r);summary['engines'][name]=r
    summary['status']=('PARTIAL_ACTIVE_QUARANTINE' if violations else 'PARTIAL_ACTIVE') if summary['engines']['top5_mom10']['status']!='BLOCKED' else 'BLOCKED'
    save(out/'equity_latest.json',summary)
    print(json.dumps({k:v['status'] for k,v in summary['engines'].items()}))
    if any(v['status']=='BLOCKED' for v in summary['engines'].values()):raise SystemExit(2)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:run(a.root.resolve(),a.out.resolve())
    except Exception as e:
        save(a.out/'equity_latest.json',{'mode':'ISOLATED_EQUITY_PAPER_PILOTS','status':'BLOCKED','error_type':type(e).__name__,
           'reason':str(e)[:160],'checked_at_utc':dt.datetime.now(UTC).isoformat(),'real_money_orders':0,'formal_30_session_window_started':False})
        raise
if __name__=='__main__':main()
