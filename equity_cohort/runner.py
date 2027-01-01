"""Six independent fresh PAPER accounts, one common release; no legacy writes."""
from __future__ import annotations
from contextlib import nullcontext
import inspect,shutil,tempfile,copy,datetime as dt,hashlib,importlib.util,json,math,os,subprocess,sys
from pathlib import Path
UTC=dt.timezone.utc
BASE='2026-12-07'
START='2026-12-08'
WEEKLY=('confidence70','hybrid','ensemble40','robust')
FIVE=WEEKLY+('top5_mom10',)
ALL=FIVE+('alpha_v2',)
CAPITAL=10000.
def need(ok,why):
    if not ok:raise ValueError(why)
def read(p):return json.loads(Path(p).read_text())
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=str).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix('.tmp');t.write_bytes(canonical(x)+b'\n');t.replace(p)
def git(path,*args):return subprocess.check_output(['git','-C',str(path),*args],text=True).strip()
def publication(p):
    s=git(p.parent,'log','-1','--first-parent','--format=%cI','--',p.name)
    need(bool(s),'UNPUBLISHED_PROOF_'+str(p));return dt.datetime.fromisoformat(s)
def blank(name,manifest):
    s={'session':None,'cash_eur':CAPITAL,'nav_net_eur':CAPITAL,'orders':[],'positions':{},'tax_ledger':[],'equity_history':{}}
    return {'schema':1,'origin':{'cohort':START,'engine':name,'archive':manifest['archives'][name],'initial_cash_eur':CAPITAL},'ledger':s,'ledger_sha256':digest(s)}
def init(root):
    d=root/'equity_cohort';m=read(d/'manifest.json')
    need(m['real_money_authorized'] is False and m['capital_per_engine_eur']==CAPITAL and set(m['archives'])==set(ALL),'MANIFEST_INVALID')
    for n in FIVE:
        p=d/n/'ledger.json'
        if not p.exists():
            e=blank(n,m);save(p,e);save(d/n/'latest.json',{'status':'RESET_CASH_READY_WAITING_COMMON_START','session':None,'cohort_start':START,'cash_eur':CAPITAL,'nav_net_eur':CAPITAL,'orders':0,'positions':0,'real_money_orders':0,'ledger_sha256':e['ledger_sha256']})
    a=read(root/'alpha_v2_dec08/ledger.json')['state']
    if not (d/'release.json').exists():
        need(a['kernel']['cash']==CAPITAL and not a['kernel']['orders'] and not any(a['kernel']['q']),'ALPHA_NOT_FRESH')
def load_module(name,file):
    spec=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def qgate(q,symbols,meta):
    bad=q['instruments'];mapping=meta.get('ticker_to_market_symbol',{})
    names={str(mapping.get(s,s)).removeprefix('G::').upper() for s in symbols}
    need(not names.intersection(bad),'QUARANTINED_FINANCIAL_DEPENDENCY_'+','.join(sorted(names.intersection(bad))))
def check_prefix(old,new):
    need(new['orders'][:len(old['orders'])]==old['orders'],'ORDER_PREFIX_CHANGED')
    need(new['tax_ledger'][:len(old['tax_ledger'])]==old['tax_ledger'],'TAX_PREFIX_CHANGED')
    for day,val in old['equity_history'].items():need(new['equity_history'].get(day)==val,'NAV_PREFIX_CHANGED_'+day)
def release_gate(root,now,q,source_sha):
    d=root/'equity_cohort'
    if (d/'release.json').exists():return read(d/'release.json')
    # Release the common CASH epoch before the first eligible market close,
    # even if a particular engine's first trade proof is not available.
    # This never authorizes an individual trade without its own proof.
    a=root/'alpha_v2_dec08';st=read(a/'ledger.json')['state']
    cutoff=dt.datetime.fromisoformat(START+'T00:00:00+00:00')
    need(now<cutoff,'COMMON_CASH_EPOCH_CUTOFF_MISSED')
    need(st['kernel']['cash']==CAPITAL and st['kernel']['orders']==0 and not any(st['kernel']['q']),'ALPHA_NOT_FRESH')
    receipts={};readiness={}
    for n in FIVE:
        f=d/n/'ledger.json';e=read(f);r=read(d/n/'latest.json');v=e['ledger']
        need(e['ledger_sha256']==digest(v) and v['session'] in (None,BASE) and v['cash_eur']==CAPITAL and not v['orders'] and not v['positions'],'FRESH_CASH_NOT_VERIFIED_'+n)
        readiness[n]=r.get('status')=='BASELINE_VERIFIED'
        receipts[n]=e['ledger_sha256']
    receipts['alpha_v2']=digest(st)
    ar=read(a/'latest.json')
    readiness['alpha_v2']=ar.get('proof_status')=='PUBLISHED_VERIFIED' and st['session']==BASE
    r={'schema':1,'start_session':START,'real_money_authorized':False,'all_equity_routes_verified':True,
       'meaning':'CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION','ledger_receipts':receipts,'engine_trade_readiness':readiness,
       'alpha_armed_at_release':st['session'] is not None,'cash_baseline_only':source_sha is None,'source_sha256':source_sha,'released_at_utc':now.isoformat(),'cutoff_utc':cutoff.isoformat(),'pac_reset':False}
    save(d/'release.json',r);save(a/'cohort_release.json',r);return r
def validate_release(root,now):
    d=root/'equity_cohort';p=d/'release.json';r=read(p)
    stamp=publication(p)
    need(r['start_session']==START and r['real_money_authorized'] is False and r['all_equity_routes_verified'] and set(r['ledger_receipts'])==set(ALL),'INVALID_RELEASE')
    need(dt.datetime.fromisoformat(r['released_at_utc'])<=stamp<=now and stamp<dt.datetime.fromisoformat(r['cutoff_utc']),'RELEASE_NOT_PUBLISHED_BEFORE_CUTOFF')
    need(read(root/'alpha_v2_dec08/cohort_release.json')==r,'ALPHA_RELEASE_MISMATCH')
    return r
def isolated(root,name,fn,*,target):
    """Rollback only the failing engine; never rewrite healthy siblings.
    Publish diagnostics independently from the canonical financial ledger.
    """
    folder=root/'alpha_v2_dec08' if name=='alpha_v2' else root/'equity_cohort'/name
    with tempfile.TemporaryDirectory() as td:
        backup=Path(td)/'backup';shutil.copytree(folder,backup)
        try:
            fn()
            return {'status':'OK'}
        except Exception as e:
            # Preserve a fresh ranking for display, not a financial proof.
            ranking=folder/'ranking_latest.json'
            rank=read(ranking) if ranking.exists() else None
            observed=folder/'observation'/'latest.json'
            alpha_rank=read(observed) if observed.exists() else None
            observation_file=folder/'observation'/'signals'/(target+'.json')
            frozen_observation=read(observation_file) if name=='alpha_v2' and observation_file.exists() else None
            failure_report=read(folder/'latest.json') if name=='alpha_v2' and (folder/'latest.json').exists() else None
            shutil.rmtree(folder);shutil.copytree(backup,folder)
            # A fully observed, frozen ranking is independent of financial
            # execution. Preserve it across a failed cutoff, not any proof or
            # mutated ledger. Never overwrite an earlier observation.
            if (name=='alpha_v2' and alpha_rank and
                alpha_rank.get('status')=='OBSERVING_SIGNALS' and
                alpha_rank.get('requested_session')==target and
                frozen_observation and frozen_observation==alpha_rank.get('signal') and
                frozen_observation.get('session')==target and
                len(frozen_observation.get('archive_sha256',''))==64 and
                len(frozen_observation.get('producer_commit',''))==40):
                if not observation_file.exists():
                    save(observation_file,frozen_observation)
                if read(observation_file)==frozen_observation:
                    save(observed,alpha_rank)
            # Preserve the actual failed Alpha diagnostic, not any mutated
            # financial state or unpublished execution proof.
            if name=='alpha_v2' and failure_report:
                verified=read(folder/'ledger.json')
                st=verified['state']
                if (failure_report.get('status')=='BLOCKED' and
                    failure_report.get('state_sha256')==verified['state_sha256']==digest(st)):
                    save(folder/'latest.json',failure_report)
                    if (str(e)=='ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF'
                        and failure_report.get('reason')=='ALPHA_PROOF_AFTER_CLOSE_CUTOFF'
                        and alpha_rank and alpha_rank.get('signal',{}).get('session')==target
                        and st['session'] is None and st['kernel']['orders']==0
                        and st['kernel']['cash']==CAPITAL and not any(st['kernel']['q'])
                        and not st['events'] and not st['equity']):
                        receipt=folder/'missed_decisions'/(target+'.json')
                        if not receipt.exists():
                            save(receipt,{'decision_session':target,
                                'status':'MISSED_CUTOFF_NO_TRADE_UNARMED_CASH_ACCOUNT',
                                'recorded_at_utc':dt.datetime.now(UTC).isoformat(),
                                'ledger_sha256':verified['state_sha256'],
                                'next_action':'ARM_ON_NEXT_TIMELY_CURRENT_SIGNAL',
                                'financial_state_changed':False,'real_money_orders':0})
            if rank is not None:save(ranking,rank)
            if alpha_rank and alpha_rank.get('signal'):save(folder/'ranking_latest.json',{'status':'OBSERVED_NOT_EXECUTION_PROOF','session':alpha_rank['signal']['session'],'ranking':alpha_rank['signal']['ranking']})
            result={'status':'DEFERRED_ENGINE_ONLY','reason':str(e)[:300],
                    'requested_session':target,'real_money_orders':0,
                    'last_verified_ledger_unchanged':True}
            save(folder/'execution_status.json',result)
            return result
def ranking_snapshot(folder,model,meta,day,q):
    score=model.path_score.loc[day]
    eligible=(model.eligible.loc[day]&model.membership.loc[day]).fillna(False)
    ranks=score.where(eligible).rank(ascending=False,method='min')
    names=meta.get('ticker_to_market_symbol',{})
    rows=[]
    for t in ranks.dropna().sort_values().index:
        market=str(names.get(t,t)).removeprefix('G::').upper()
        issue=q['instruments'].get(market)
        rows.append({'ticker':t,'symbol':market,'rank':int(ranks[t]),'score':float(score[t]),
             'quarantine':issue['status'] if issue else None,
             'execution_eligible':issue is None,'rank_source':'REFERENCE_FALLBACK' if issue and os.environ.get('ATLAS_NATIVE_FORWARD') else 'NATIVE_OR_PRIMARY_VERIFIED'})
    save(folder/'ranking_latest.json',{'session':str(day.date()),'status':'REFERENCE_RANKING_AVAILABLE',
        'ranking':rows,'quarantine_source':q.get('reference_sha256'),'quality_mode':'NATIVE_WITH_EXPLICIT_CONTROLS' if os.environ.get('ATLAS_NATIVE_FORWARD') else 'PRIMARY_VERIFIED_REFERENCE',
        'reference_only':not bool(os.environ.get('ATLAS_NATIVE_FORWARD')),'real_money_orders':0})
def guarded_simulator(simulator,journal,meta,deferred,sealed=None):
    """Inject an execution-only veto into the pinned simulator, not its ranking.
    Preserve the original valuation, tax, sizing, and target construction.
    Keep the veto journal immutable for replay of accepted sessions.
    """
    fn=simulator.simulate_tax_aware
    source=inspect.getsource(fn)
    a='        nonlocal cash, total_fees, total_slippage, total_traded, capital_tax'
    b='        nonlocal cash, total_fees, total_slippage, total_traded\n'
    need(source.count(a)==1 and source.count(b)==1,'PINNED_EXECUTION_GUARD_ANCHOR_CHANGED')
    source=source.replace(a,a+"\n        if _atlas_quarantine_veto(date,ticker,'SELL',reason):return")
    source=source.replace(b,b+"        if _atlas_quarantine_veto(date,ticker,'BUY',reason):return\n")
    mapping=meta.get('ticker_to_market_symbol',{})
    def veto(date,ticker,action,reason):
        day=str(date.date());sym=str(mapping.get(ticker,ticker)).removeprefix('G::').upper()
        blocked=journal.get(day,{}).get('skip_all',False) or sym in journal.get(day,{}).get('symbols',[])
        if blocked:
            deferred.append({'session':day,'ticker':ticker,'symbol':sym,'action':action,'reason':reason})
        return blocked
    namespace=dict(fn.__globals__,_atlas_quarantine_veto=veto)
    if sealed:
        from point_in_time import DatedRisk
        need(source.count('v2.estimate_risky_volatility(')==1,'PINNED_RISK_ANCHOR_CHANGED')
        namespace['v2']=DatedRisk(namespace['v2'],sealed)
    exec(compile(source,'<pinned-paper-execution-quality-veto>','exec'),namespace)
    # Globals remain tied to the same module objects; no model parameters changed.
    return fn,namespace[fn.__name__]
def run_guarded(folder,target,q,meta,simulator,call,*,skip_all=False,sealed=None):
    p=folder/'execution_quarantine.json'
    journal=read(p) if p.exists() else {}
    if target not in journal:
        journal[target]={'symbols':sorted(q['instruments']),'source_sha256':q.get('reference_sha256'),
                         'current_for_reference':q.get('current_for_reference',False),'skip_all':skip_all}
    deferred=[]
    original,guarded=guarded_simulator(simulator,journal,meta,deferred,sealed)
    simulator.simulate_tax_aware=guarded
    try:result=call()
    finally:simulator.simulate_tax_aware=original
    save(p,journal);save(folder/'deferred_orders.json',deferred)
    return result
def cash_gap(folder,old,target,cash,desc,status,core,now):
    """Missing signals stay missing. Only uninvested, unarmed cash can bridge.
    The original simulator must reproduce the dated accruals exactly.
    """
    import pandas as pd
    import exchange_calendars as xc
    day=old['session']
    if day is None or day==target or core.next_session(day)==target:
        return []
    need(day<target and not old['positions'] and not old['orders']
         and old['cash_eur']==old['nav_net_eur']==old['equity_history'][day]
         and math.isfinite(old['cash_eur']) and old['cash_eur']>0,'NON_CASH_OR_INVALID_GAP')
    need(not os.environ.get('ATLAS_NATIVE_FORWARD'),'SHADOW_REQUIRES_INDEPENDENT_RECOVERY')
    need(status.get('signal_engine_status')=='SIGNAL_READY'
         and status.get('decision_session')==target and desc['lossless_roundtrip_verified'] is True
         and (status.get('cash_rate_audit') or {}).get('status') in ('REFRESHED','VERIFIED_CACHE')
         and not (status.get('fx_freshness_audit') or {}).get('blocked')
         and not (status.get('local_eod_quote_audit') or {}).get('stale_or_missing'),
         'UNVERIFIED_RECOVERY_SOURCE')
    need(not any((folder/'proofs').glob('*.json')),'PROOF_EXISTS_NO_CASH_BRIDGE')
    days=xc.get_calendar('XNYS').sessions_in_range(day,target)
    need(len(days)>2 and len(days)<=32 and str(days[0].date())==day and str(days[-1].date())==target,
         'INVALID_CASH_WINDOW')
    need(cash.loc[day:target].index.equals(days) and all(math.isfinite(r) and r>=0 for r in cash.loc[day:target]),
         'INCOMPLETE_ECB_OR_SESSION_INDEX')
    need((folder/'execution_quarantine.json').exists(),'MISSING_EXECUTION_JOURNAL')
    journal=read(folder/'execution_quarantine.json')
    need(day in journal and not any(k>day for k in journal),'AMBIGUOUS_EXECUTION_JOURNAL')
    for prev,exe in zip(days,days[1:]):
        es=str(exe.date())
        # No proof was ever committed. The same execution veto already
        # used by this runner applies on every missed weekly opening.
        journal[es]={'skip_all':prev.to_period('W-FRI')!=exe.to_period('W-FRI'),
            'symbols':[], 'source_sha256':desc['sha256'], 'current_for_reference':False,
            'provenance':'RECONSTRUCTED_PAPER','decision_evidence':'MISSING_UNVERIFIABLE'}
    save(folder/'execution_quarantine.json',journal)
    return list(days)


def verify_cash_gap(folder,old,new,days,cash,rate_for,desc,now):
    if not days:return
    need(new['orders']==old['orders']==[] and new['positions']==old['positions']=={}
         and new['nav_net_eur']==new['cash_eur'],'UNPROVEN_GAP_TRANSACTION')
    check_prefix(old,new)
    balance=old['cash_eur']
    path=folder/'reconstructed_sessions.json'
    receipts=read(path) if path.exists() else {}
    for previous,end in zip(days,days[1:]):
        day=str(end.date())
        r=float(cash.at[previous])
        gross=balance*(math.exp(r*(end-previous).days/365.25)-1.)
        tax=gross*rate_for(previous)
        balance+=gross-tax
        need(day not in receipts and day not in old['equity_history']
             and new['equity_history'].get(day)==balance,'CASH_PATH_DIVERGENCE_'+day)
        receipts[day]={'provenance':'RECONSTRUCTED_PAPER','signal':'MISSING_UNVERIFIABLE',
             'rate_session':str(previous.date()),'annual_rate':r,'gross_interest_eur':gross,
             'tax_eur':tax,'cash_eur':balance,'orders':0,'archive_sha256':desc['sha256'],
             'recorded_at_utc':now.isoformat()}
    need(balance==new['cash_eur'] and set(new['equity_history'])==set(old['equity_history'])|
         {str(d.date()) for d in days[1:]},'CASH_TAIL_CHANGED')
    save(path,receipts)


def missed_close(folder,target,nxt,now):
    # A recovered Friday cannot issue a plan after the next US opening.
    import exchange_calendars as xc
    proof=folder/'proofs'/(target+'.json')
    receipt=folder/'reconstructed_sessions.json'
    return (not proof.exists() and receipt.exists() and target in read(receipt)
            and now>=xc.get_calendar('XNYS').session_open(nxt).to_pydatetime())


def flex_wait_only(status,now):
    # This is a scheduler outcome, never an Alpha trading approval.
    from zoneinfo import ZoneInfo
    import exchange_calendars as xc
    outcomes=status.get('engine_outcomes',{})
    alpha=outcomes.get('alpha_v2',{})
    if not (status.get('status')=='COHORT_PARTIAL_ACTIVE'
            and status.get('paper_flex_enabled') is True
            and status.get('real_money_orders')==0 and status.get('released') is True
            and status.get('release_publication_verified') is True
            and not status.get('release_blocker')
            and set(outcomes)==set(ALL) and all(outcomes[n].get('status')=='OK' for n in FIVE)
            and alpha.get('status')=='DEFERRED_ENGINE_ONLY'
            and alpha.get('reason')=='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION'
            and alpha.get('last_verified_ledger_unchanged') is True and alpha.get('real_money_orders')==0
            and alpha.get('requested_session')==status.get('session')
            and alpha.get('waiting_until_session')):
        return False
    cal=xc.get_calendar('XNYS')
    execution=cal.next_session(status['session']).date()
    return (execution.isoformat()==alpha['waiting_until_session'] and
            cal.session_close(status['session']).to_pydatetime()<=now and
            now.astimezone(ZoneInfo('America/New_York')).date()<execution)


def main(root,workspace,now):
    root=root.resolve();workspace=workspace.resolve();d=root/'equity_cohort';init(root)
    sys.path[:0]=[str(root),str(workspace/'candidate/strict_shadow/v4_exact_source'),str(workspace/'candidate/strict_shadow/live_v4')]
    import numpy as np,pandas as pd
    import exact_candidate_account as core
    import live_model as lm,run_live as rl
    from equivalence_candidate import calculate,verify_execution
    structural=load_module('structural_exact_runner',workspace/'variants/atlas_operational/structural_exact_runner.py')
    target=core.current_session(now)
    if target<BASE:
        release_gate(root,now,{},None)
        save(d/'status.json',{'status':'CASH_EPOCH_SCHEDULED_WAITING_DEC07_CLOSE','start_session':START,'total_initial_eur':60000,'released':True,'trade_authorization':False,'real_money_orders':0});return
    if target>=START:
        release=validate_release(root,now)
        for n in FIVE:
            e=read(d/n/'ledger.json')
            if e['ledger']['session']==BASE and not release.get('cash_baseline_only',False):need(e['ledger_sha256']==release['ledger_receipts'][n],'INITIAL_RECEIPT_CHANGED_'+n)
        a=read(root/'alpha_v2_dec08/ledger.json')['state']
        if a['session']==BASE and release.get('alpha_armed_at_release',True):need(digest(a)==release['ledger_receipts']['alpha_v2'],'INITIAL_ALPHA_RECEIPT_CHANGED')
    source=Path(os.environ['ATLAS_NATIVE_FORWARD']) if os.environ.get('ATLAS_NATIVE_FORWARD') else workspace/'reference/strict_shadow/v4_exact_source/forward'
    status=read(source/'latest_status.json');desc=status.get('shared_input') or {}
    need(status.get('shared_input_status')=='PUBLISHED_LOSSLESS' and desc.get('decision_session')==target,'WAITING_CURRENT_SHARED_INPUT')
    q=read(workspace/'hub/datahub_shadow/pairs/quarantine.json')
    # A late independent audit cannot invalidate the already verified primary
    # feed. Retain the last known quarantines until the new audit arrives.
    # Never label stale quarantine as full independent parity.
    q_current=q['session']==target and q['reference_sha256']==(status.get('native_reference_sha256') or desc['sha256'])
    q=dict(q,current_for_reference=q_current)
    frozen=status.get('frozen_symbols',{})
    local=status.get('local_eod_quote_audit',{})
    need(frozen==local.get('stale_or_missing',{}),'UNACCOUNTED_MISSING_PRICES')
    q['instruments']=dict(q['instruments'])
    for symbol,item in frozen.items():
        need(item['observed']<item['expected']<=target,'INVALID_FREEZE_DAY')
        q['instruments'].setdefault(symbol,dict(status='FROZEN_NO_TRADE',rank_allowed_if_price_features_verified=True))
    code_sha=git(root,'rev-parse','HEAD:equity_cohort/runner.py')
    need(git(workspace/'candidate','rev-parse','HEAD')=='07796266887140709d5f76362255fcdfa5252f3d','PINNED_T9_CHANGED')
    need(git(workspace/'top5','rev-parse','HEAD')=='ddb05f000edee0083e31d6e4c47b0024432ab575','PINNED_TOP5_CHANGED')
    # Stable adapter blob identifier; engine source checkouts are immutable.
    srcsha=desc['sha256'];asof=dt.date.fromisoformat(target)
    v,frames,cash=core.shared_inputs.load(source,desc,asof,desc['roster_sha256'])
    for symbol,item in frozen.items():
        need(str(frames[symbol].index[-1].date())==item['observed'],'FROZEN_FRAME_MISMATCH')
    outcomes={}
    def alpha_engine():
        # Guard the original Alpha decision set before its unchanged transition.
        # Alpha has different pinned numpy/Numba versions; use its own Python environment.
        previous=read(root/'alpha_v2_dec08/ledger.json')['state']
        native=bool(os.environ.get('ATLAS_NATIVE_FORWARD'))
        flex=os.environ.get('ATLAS_PAPER_FLEX')=='1' and not native
        module=('equity_cohort.shadow_alpha' if native else
                'research.global_predictive_alpha_v2.paper_flex' if flex else
                'research.global_predictive_alpha_v2.fresh_cycle')
        child_env=dict(os.environ,ATLAS_EXECUTION_QUARANTINE=json.dumps(q['instruments']))
        if flex:
            child_env.update(ATLAS_REFERENCE_FORWARD=str(source.resolve()),
                             ATLAS_REFERENCE_COMMIT=git(workspace/'reference','rev-parse','HEAD'))
        rc=subprocess.run([os.environ['ALPHA_PYTHON'],'-m',module,'--root',str(root)],cwd=root,env=child_env).returncode
        if rc!=0:
            failure=read(root/'alpha_v2_dec08/latest.json')
            need(False,'ALPHA_FORWARD_NOT_READY: '+str(failure.get('reason') or failure.get('status') or 'NO_REASON_RECORDED')[:200])
        ast=read(root/'alpha_v2_dec08/ledger.json')['state']
        obs=root/'alpha_v2_dec08/observation/latest.json'
        if obs.exists():
            sig=read(obs).get('signal')
            if sig:
                save(root/'alpha_v2_dec08/ranking_latest.json',{'status':'RANKING_AVAILABLE','session':sig['session'],
                  'ranking':[dict(row,execution_eligible=row['symbol'].upper() not in q['instruments']) for row in sig['ranking']],
                  'reference_only':not bool(os.environ.get('ATLAS_NATIVE_FORWARD')),'real_money_orders':0})
        need(ast['events'][:len(previous['events'])]==previous['events'],'ALPHA_EVENT_PREFIX_CHANGED')
        new_events=ast['events'][len(previous['events']):]
        qgate(q,[o['symbol'] for o in new_events if o.get('action') in ('BUY','SELL')],{})
        need(ast['real_money_orders']==0,'ALPHA_REAL_ORDER_FORBIDDEN')
    outcomes['alpha_v2']=isolated(root,'alpha_v2',alpha_engine,target=target)
    alpha=outcomes['alpha_v2']
    if (alpha.get('reason')=='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION'
            and os.environ.get('ATLAS_PAPER_FLEX')=='1' and not os.environ.get('ATLAS_NATIVE_FORWARD')):
        from zoneinfo import ZoneInfo
        next_day=core.next_session(target)
        aroot=root/'alpha_v2_dec08'
        env=read(aroot/'ledger.json')
        observation=aroot/'observation'/'signals'/(target+'.json')
        if (env['state'].get('session')==target and env['state_sha256']==digest(env['state'])
                and now.astimezone(ZoneInfo('America/New_York')).date().isoformat()<next_day
                and observation.exists() and read(observation).get('session')==target
                and read(aroot/'observation/latest.json').get('signal')==read(observation)):
            alpha.update(waiting_until_session=next_day,observed_session=target)
    if outcomes['alpha_v2']['status']=='OK':
        report=read(root/'alpha_v2_dec08/latest.json')
        outcomes['alpha_v2'].update(financial_session=report.get('session'),
            execution_mode=report.get('execution_mode','STRICT'),
            strict_execution_parity=report.get('strict_execution_parity',True),
            approximate_orders=report.get('approximate_orders',report.get('historical_approximate_orders',0)))
    import point_in_time as pit
    archive=pit.Archive(root,workspace/'reference',lm,core,code_sha)
    def weekly_engine(n):
        p=d/n/'ledger.json';env=read(p);old=env['ledger']
        need(env['ledger_sha256']==digest(old),'LEDGER_HASH_MISMATCH_'+n)
        if old['session'] is None:need(target==BASE,'MISSED_BASELINE_'+n)
        gap=cash_gap(d/n,old,target,cash,desc,status,core,now)
        adapter=core if n=='confidence70' else structural
        def transform(m):
            if n=='confidence70':return m
            return structural.transform(m,n,workspace/('hybrid' if n=='hybrid' else 'structural'))
        sealed={}
        for pp in sorted((d/n/'proofs').glob('*.json')):
            need(pp.stem<=target,'FUTURE_WEEKLY_PROOF')
            sealed[pd.Timestamp(pp.stem)]=archive.prepare(pp,publication(pp),old['orders'],adapter,transform)
        today=sealed.get(pd.Timestamp(target))
        if today:
            model,meta=today.model,today.meta
        else:
            current,meta=lm.build_model(v,asof,frames,shared_cash_rate=cash)
            model=transform(current)
        ranking_snapshot(d/n,model,meta,pd.Timestamp(target),q)
        weekly=lm.v1._weekly_execution_map(model.features.close_eur.index,pd.Timestamp('2026-11-10'))
        count=sum(e<=pd.Timestamp(BASE) for e in weekly)
        # Keep the original W-FRI phase and first seed day cash only.
        # A missing proof is never reconstructed after the execution date.
        # Mark the missed decision in the journal and proceed with the account.
        exe=pd.Timestamp(target);ds=weekly.get(exe)
        skip=bool(target>BASE and ds is not None and not (d/n/'proofs'/(str(ds.date())+'.json')).exists())
        past={date:item for date,item in sealed.items() if date<exe}
        replay=pit.replay_model(model,past)
        with pit.globals_for(lm,today.fields) if today else nullcontext():
            r=run_guarded(d/n,target,q,meta,lm.live_sim,lambda:calculate(replay,BASE,CAPITAL,minimum=600 if n=='confidence70' else 500,seed=True,prior_count=count),skip_all=skip,sealed=past)
        journal=read(d/n/'execution_quarantine.json')
        rows=rl.serialize(r);proofs={}
        for exe,dec in weekly.items():
            es,ds=str(exe.date()),str(dec.date())
            if es<=BASE:continue
            if journal.get(es,{}).get('skip_all'):
                need(not any(str(o['date'])[:10]==es for o in rows),'MISSED_DECISION_FILLED');continue
            need(dec in past,'MISSING_SEALED_DECISION_'+ds)
            proof=past[dec].proof
            need(proof['execution_session']==es and adapter.position_fingerprint(rows,ds)==proof['prior_orders_sha256'],
                 'WEEKLY_EXECUTION_OR_ORDERS_CHANGED_'+ds)
            proofs[ds]=proof
        need(len(proofs)==len(past),'UNMATCHED_PUBLISHED_PROOF')
        if rows:verify_execution(rows,proofs,START,target)
        for row in rows:
            need(row['ticker'] in proofs[str(row['decision_date'])[:10]]['per_symbol'],'UNATTESTED_ORDER')
            if n=='confidence70' and row['action']=='BUY':need(row['shares']*row['execution_price_eur']+row['fee_eur']>=600.-1e-8,'BELOW_T9_FLOOR')
        # Previously committed orders cannot be suspended retroactively.
        # Guard prevents affected trades, not healthy positions. The primary
        # uses the verified reference marks; disputed dividends are provisional.
        for t in r.paper_positions:
            sym=str(meta.get('ticker_to_market_symbol',{}).get(t,t)).removeprefix('G::').upper()
            if sym in q['instruments'] and not q['instruments'][sym]['rank_allowed_if_price_features_verified']:
                raise ValueError('HELD_PRICE_HISTORY_REQUIRES_RECONCILIATION_'+sym)
        for t in r.paper_positions:need(np.isfinite(model.raw.close_eur.at[pd.Timestamp(target),t]),'MISSING_HELD_CLOSE')
        new={'session':target,'orders':rows,'positions':r.paper_positions,'cash_eur':float(r.paper_cash_eur),'nav_net_eur':float(r.equity.iloc[-1]),'equity_history':{str(k.date()):float(x) for k,x in r.equity.items()},'tax_ledger':json.loads(r.tax_ledger.to_json(orient='records',date_format='iso',double_precision=15))}
        check_prefix(old,new)
        verify_cash_gap(d/n,old,new,gap,cash,lm.live_sim.italian_financial_rate,desc,now)
        nxt=core.next_session(target);proof_status='NOT_WEEKLY_DECISION'
        if pd.Timestamp(target).to_period('W-FRI')!=pd.Timestamp(nxt).to_period('W-FRI'):
            pp=d/n/'proofs'/(target+'.json')
            if pp.exists():
                need(today and today.proof['prior_orders_sha256']==adapter.position_fingerprint(rows,target),
                     'REPLAY_ORDERS_CHANGED')
                proof_status='PUBLISHED_VERIFIED'
            elif missed_close(d/n,target,nxt,now):
                proof_status='MISSED_CUTOFF_NO_ORDER'
            else:
                pr=adapter.seal(model,meta,target,rows,now,code_sha,srcsha)
                pr['producer_commit']=git(workspace/'reference','rev-parse','HEAD')
                save(pp,pr);proof_status='SEALED_AWAITING_PUBLICATION'
        if today:
            need(old==new,'SEALED_FINANCIAL_STATE_CHANGED')
        save(p,dict(env,ledger=new,ledger_sha256=digest(new)))
        save(d/n/'latest.json',{'status':'BASELINE_VERIFIED' if target==BASE else 'COHORT_ACTIVE','session':target,'cohort_start':START,'cash_eur':new['cash_eur'],'nav_net_eur':new['nav_net_eur'],'orders':len(rows),'positions':len(new['positions']),'proof_status':proof_status,
          'source_sha256':today.proof['source_sha256'] if today else srcsha,
          'latest_producer_sha256':srcsha,
          'verified_decision_sources':{str(k.date()):v.producer for k,v in sealed.items()},'ledger_sha256':digest(new),'real_money_orders':0})
    for n in WEEKLY:
        outcomes[n]=isolated(root,n,lambda n=n:weekly_engine(n),target=target)
    def top5_engine():
        # Top5 uses its unchanged scoring, allocation, and replay callbacks.
        top=load_module('cohort_top5',workspace/'top5/challenger_top5/run.py')
        lm.START_PAPER=top.START
        p=d/'top5_mom10/ledger.json';env=read(p);old=env['ledger']
        need(env['ledger_sha256']==digest(old),'TOP5_LEDGER_HASH')
        if old['session'] is None:need(target==BASE,'TOP5_BASELINE_MISSED')
        gap=cash_gap(d/'top5_mom10',old,target,cash,desc,status,core,now)
        signals={};sealed={}
        for pp in (d/'top5_mom10/proofs').glob('*.json'):
            pr=read(pp);stamp=publication(pp)
            need(dt.datetime.fromisoformat(pr['first_recorded_at_utc'])<=stamp and all(stamp<dt.datetime.fromisoformat(o['utc']) for o in pr['candidate_exchange_opens'].values()),'TOP5_LATE_PROOF')
            need(pp.stem<=target,'FUTURE_TOP5_PROOF')
            sealed[pd.Timestamp(pp.stem)]=archive.prepare(pp,stamp,old['orders'],None,None,top=top,positions=rl.positions_asof)
            signals[pp.stem]=pr
        today=sealed.get(pd.Timestamp(target))
        if today:
            model,meta=today.model,today.meta
            cfg=model.bundle['cfg']
        else:
            model,meta=lm.build_model(v,asof,frames,shared_cash_rate=cash);cfg=top.setup(model,v)
        ranking_snapshot(d/'top5_mom10',model,meta,pd.Timestamp(target),q)
        past={date:item for date,item in sealed.items() if date<pd.Timestamp(target)}
        replay=pit.replay_model(model,past)
        sim={'first_decision_session':BASE,'created_at':'2026-12-07T00:00:00+00:00'}
        with pit.globals_for(lm,today.fields) if today else nullcontext():
            result,rows,missed=run_guarded(d/'top5_mom10',target,q,meta,lm.live_sim,lambda:top.replay(replay,cfg,pd.Timestamp(target),{'simulation':sim,'orders':old['orders']},signals),sealed=past)
        save(d/'top5_mom10/missed_decisions.json',missed)
        for t in result.paper_positions:
            sym=str(meta.get('ticker_to_market_symbol',{}).get(t,t)).removeprefix('G::').upper()
            if sym in q['instruments'] and not q['instruments'][sym]['rank_allowed_if_price_features_verified']:
                raise ValueError('HELD_PRICE_HISTORY_REQUIRES_RECONCILIATION_'+sym)
        new={'session':target,'orders':rows,'positions':result.paper_positions,'cash_eur':float(result.paper_cash_eur),'nav_net_eur':float(result.equity.iloc[-1]),'equity_history':{str(k.date()):float(x) for k,x in result.equity.items()},'tax_ledger':json.loads(result.tax_ledger.to_json(orient='records',date_format='iso',double_precision=15))}
        check_prefix(old,new)
        verify_cash_gap(d/'top5_mom10',old,new,gap,cash,lm.live_sim.italian_financial_rate,desc,now)
        nxt=core.next_session(target)
        if pd.Timestamp(target).to_period('W-FRI')!=pd.Timestamp(nxt).to_period('W-FRI') and target not in signals and not missed_close(d/'top5_mom10',target,nxt,now):
            pos=rl.positions_asof(rows,asof);targets=top.choose_targets(model,cfg,pd.Timestamp(target),pos)
            exe,opens,eligible=top.exchange_plan(asof,set(pos)|{x['ticker'] for x in targets},meta['ticker_to_market_symbol'],now)
            need(eligible and str(exe)==nxt,'TOP5_PREOPEN_NOT_ELIGIBLE')
            save(d/'top5_mom10/proofs'/(target+'.json'),{'decision_session':target,'execution_session':nxt,'first_recorded_at_utc':now.isoformat(),'preopen_eligible':True,'targets':targets,'candidate_exchange_opens':opens,'shared_input_sha256':srcsha,'producer_commit':git(workspace/'reference','rev-parse','HEAD')})
        if today:need(old==new,'SEALED_TOP5_FINANCIAL_STATE_CHANGED')
        save(p,dict(env,ledger=new,ledger_sha256=digest(new)))
        save(d/'top5_mom10/latest.json',{'status':'BASELINE_VERIFIED' if target==BASE else 'COHORT_ACTIVE','session':target,'cohort_start':START,'cash_eur':new['cash_eur'],'nav_net_eur':new['nav_net_eur'],'orders':len(rows),'positions':len(new['positions']),
          'source_sha256':today.proof['shared_input_sha256'] if today else srcsha,
          'latest_producer_sha256':srcsha,
          'verified_decision_sources':{str(k.date()):v.producer for k,v in sealed.items()},'ledger_sha256':digest(new),'real_money_orders':0})
    outcomes['top5_mom10']=isolated(root,'top5_mom10',top5_engine,target=target)
    # First pass publishes baseline/proof. Second pass verifies actual Git
    # publication and creates one shared release. No proof is backdated.
    for name in FIVE:
        if (d/name/'reconstructed_sessions.json').exists():
            outcomes[name]['strict_execution_parity']=False
    ar=read(root/'alpha_v2_dec08/latest.json')
    release_error=None
    if target==BASE and not (d/'release.json').exists():
        try:release_gate(root,now,q,srcsha)
        except Exception as e:release_error=str(e)[:300]
    released=(d/'release.json').exists()
    save(d/'status.json',{'status':('COHORT_PARTIAL_ACTIVE' if any(x['status']!='OK' for x in outcomes.values()) else 'COMMON_RELEASE_SEALED') if released else 'WAITING_PUBLISHED_BASELINE_PROOF','session':target,'start_session':START,'total_initial_eur':60000,'released':released,'real_money_orders':0,'frozen_symbols':frozen,'engine_outcomes':outcomes,'release_blocker':release_error,'quarantine_current':q_current,'paper_flex_enabled':os.environ.get('ATLAS_PAPER_FLEX')=='1' and not bool(os.environ.get('ATLAS_NATIVE_FORWARD')),'strict_execution_parity':not frozen and all(o.get('strict_execution_parity',True) for o in outcomes.values()) and all(o['status']=='OK' for o in outcomes.values())})
    for n,v in outcomes.items():
        if v['status']=='OK':
            folder=root/'alpha_v2_dec08' if n=='alpha_v2' else d/n
            rp=folder/'reconstructed_sessions.json'
            if n!='alpha_v2' and rp.exists():
                report=read(folder/'latest.json')
                history=read(rp)
                report.update(reconstructed_sessions=sorted(history),strict_execution_parity=False)
                if target in history:
                    report.update(provenance='RECONSTRUCTED_PAPER',recovered_through=target,
                                  status='CASH_RECONSTRUCTED_NO_BACKFILL')
                save(folder/'latest.json',report)
            save(folder/'execution_status.json',{'status':'OK','requested_session':target,'real_money_orders':0})
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve();workspace=Path(sys.argv[2]).resolve()
    if len(sys.argv)>3 and sys.argv[3]=='init':init(root)
    else:main(root,workspace,dt.datetime.now(UTC))
