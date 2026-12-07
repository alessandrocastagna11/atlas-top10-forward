"""Prospective exact-T9 candidates for Hybrid, Ensemble40 and Robust.
Preserve the pinned strategy transformations and original financial core.
No real orders; no legacy account writes; pending proxy proposals are
preserved in the immutable origin, never reinterpreted as original fills.
The new adapter is not authoritative until a separate verified cutover.
"""
from __future__ import annotations
import argparse,datetime as dt,hashlib,json,math,subprocess,importlib.util,copy
from pathlib import Path
import numpy as np,pandas as pd,exchange_calendars as xc
import live_model as lm,run_live as rl,shared_inputs
from equivalence_candidate import calculate,inputs,validate_seed,verify_execution
UTC=dt.timezone.utc

def read(p):return json.loads(Path(p).read_text())
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=str).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.tmp');t.write_bytes(canonical(x)+b'\n');t.replace(p)
def code_revision(root):
    return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
def publication(path):
    stamp=subprocess.check_output(['git','-C',str(path.parent),'log','-1','--first-parent','--format=%cI','--',path.name],text=True).strip()
    if not stamp:raise ValueError('PROOF_NOT_PUBLISHED_IN_GIT')
    return dt.datetime.fromisoformat(stamp)

def input_fingerprint(m,day):
    """Hash the actual as-of decision data and all relevant model settings.
    Exact binary history comparison deliberately blocks provider revisions.
    """
    day=pd.Timestamp(day)
    cfg,policy=inputs(m,500)
    h=hashlib.sha256()
    for name,obj in [('prices',m.features.close_eur),('raw_open',m.raw.open_eur),
      ('raw_close',m.raw.close_eur),('dividends',m.raw.distribution_eur_per_share),
      ('taxable_distributions',m.raw.taxable_distribution),
      ('score',m.path_score),('eligible',m.eligible),('membership',m.membership),
      ('alpha',m.expected_alpha),('regime',m.pr_regime),('risk',m.pr_t8),
      ('floor',m.bear_floor),('cash_rate',m.cash_rate),('region',lm.frozen.region_strength)]:
        f=obj.loc[:day]
        if isinstance(f,pd.DataFrame):
            f=f.sort_index(axis=1)
            h.update(canonical(list(f.columns)))
        h.update(name.encode())
        h.update(pd.util.hash_pandas_object(f,index=True).to_numpy(dtype='uint64').tobytes())
    h.update(canonical({'config':vars(cfg),'policy':vars(policy),'beta':lm.inc.STRENGTH_BETA,
       'cash_reserve':lm.inc.CASH_RESERVE,'sector':lm.v1.TICKER_TO_SECTOR,
       'candidate_pool':lm.frozen.SCALED_POOL,'hard_exit':lm.frozen.SCALED_EXIT,
       'weekly_core_entries':False,'normal_purchase_floor_eur':0,'minimum_trade_eur':500}))
    return h.hexdigest()

def position_fingerprint(rows,decision):
    return digest(canonical([r for r in rows if str(r['date'])[:10]<=decision]))

def current_session(now):
    cal=xc.get_calendar('XNYS')
    day=cal.date_to_session(pd.Timestamp(now.date()),direction='previous')
    if now<cal.session_close(day).to_pydatetime():day=cal.previous_session(day)
    return str(day.date())

def next_session(day):
    return str(xc.get_calendar('XNYS').next_session(pd.Timestamp(day)).date())

def opening_plan(model,meta,decision,rows):
    day=pd.Timestamp(decision)
    cfg,_=inputs(model,500)
    pos=rl.positions_asof(rows,day)
    selector,_,_,_=model.callbacks(None)
    score=model.path_score.loc[day]
    eligible=(model.eligible.loc[day]&model.membership.loc[day]).fillna(False)
    rank=score.where(eligible).rank(ascending=False,method='min')
    names=selector(day,score,rank,eligible,pos,cfg)
    # Include any held title and SPY, even when the sleeve is presently absent.
    keys=set(names)|{r['ticker'] for r in rows if str(r['date'])[:10]<=decision}|{'SPY'}
    target=next_session(decision);plan={}
    for key in sorted(keys):
        symbol=meta['ticker_to_market_symbol'].get(key,key)
        first,op=rl.symbol_next_open(symbol,dt.date.fromisoformat(target))
        _,verified=rl.listing_calendar(symbol)
        if not verified or str(first)!=target:
            raise ValueError('CANDIDATE_LOCAL_CALENDAR_NOT_VERIFIED_'+symbol)
        plan[key]={'symbol':symbol,'session':target,'open_utc':op.isoformat(),
                   'cutoff_utc':(op-dt.timedelta(minutes=30)).isoformat()}
    return target,plan

def seal(model,meta,decision,rows,now,code_sha,source_sha):
    target,plan=opening_plan(model,meta,decision,rows)
    if any(now>=dt.datetime.fromisoformat(x['cutoff_utc']) for x in plan.values()):
        raise ValueError('CANDIDATE_PROOF_AFTER_OPEN_CUTOFF')
    return {'decision_session':decision,'execution_session':target,
        'market_data_first_observed_before_open':True,
        'recorded_at_utc':now.isoformat(),'code_commit':code_sha,'source_sha256':source_sha,
        'decision_input_sha256':input_fingerprint(model,decision),
        'prior_orders_sha256':position_fingerprint(rows,decision),
        'per_symbol':plan,'mode':'PAPER_CANDIDATE_PREOPEN_RULES_NOT_BROKER_ORDERS'}

def verify_proof(p,recorded,model,rows,decision,execution,code_sha):
    if (p['decision_session']!=decision or p['execution_session']!=execution or
            p['code_commit']!=code_sha or p['market_data_first_observed_before_open'] is not True):
        raise ValueError('CANDIDATE_PROOF_IDENTITY_MISMATCH')
    created=dt.datetime.fromisoformat(p['recorded_at_utc'])
    if recorded<created or any(recorded>=dt.datetime.fromisoformat(x['cutoff_utc']) for x in p['per_symbol'].values()):
        raise ValueError('CANDIDATE_PROOF_PUBLICATION_LATE')
    if p['decision_input_sha256']!=input_fingerprint(model,decision) or p['prior_orders_sha256']!=position_fingerprint(rows,decision):
        raise ValueError('CANDIDATE_PAST_INPUT_OR_STATE_REVISED')
    return True

def ledger_prefix(old,new):
    if old is None:return
    if new['orders'][:len(old['orders'])]!=old['orders']:raise ValueError('CANDIDATE_ORDERS_REVISED')
    if new['tax_ledger'][:len(old['tax_ledger'])]!=old['tax_ledger']:raise ValueError('CANDIDATE_TAX_HISTORY_REVISED')
    for day,val in old['equity_history'].items():
        if new['equity_history'].get(day)!=val:raise ValueError('CANDIDATE_NAV_HISTORY_REVISED')

CORE='07796266887140709d5f76362255fcdfa5252f3d'
VARIANTS={'hybrid':'5672b66040b4166e410ccd6bd2a3b23547de1cb6',
          'ensemble40':'628ca15fe9aaf3b7c3ec80564ae73b36209aca12',
          'robust':'628ca15fe9aaf3b7c3ec80564ae73b36209aca12'}
def cash_seed(legacy):
    if legacy.get('real_money_authorized') is not False or legacy.get('orders') or legacy.get('holdings'):
        raise ValueError('STRUCTURAL_NONEMPTY_OR_NONPAPER_LEGACY_REQUIRES_EXPLICIT_BRIDGE')
    baseline=copy.deepcopy(legacy);baseline['pending']=None
    initial=validate_seed(baseline)
    return baseline,initial
def transform(m,mode,root):
    expected=VARIANTS[mode]
    if code_revision(root)!=expected:raise ValueError('UNVERIFIED_VARIANT_CODE')
    file=root/('hybrid_v66/run.py' if mode=='hybrid' else 'structural_live/strategies.py')
    spec=importlib.util.spec_from_file_location('atlas_structural_'+mode,file)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    before=m.expected_alpha.copy(deep=True)
    if mode=='hybrid':
        m.path_score,_=mod.hybrid_score(m.path_score,m.features.close_eur,m.membership,
             {t:lm.v1.TICKER_TO_SECTOR[t] for t in m.path_score.columns},m.pr_regime,m.pr_t8,lm.v1.robust_cross_sectional_z)
    else:mod.install(m,lm,mode)
    pd.testing.assert_frame_equal(before,m.expected_alpha)
    return m
def run(seed,reference,out,mode,legacy,transform_root,adapter_root):
    now=dt.datetime.now(UTC)
    source=reference/'strict_shadow/v4_exact_source/forward'
    if code_revision(seed)!=CORE or code_revision(transform_root)!=VARIANTS[mode]:
        raise ValueError('UNVERIFIED_STRUCTURAL_CODE')
    code_sha=code_revision(adapter_root)
    old=read(out/'ledger.json') if (out/'ledger.json').is_file() else None
    if old:
        archive=read(out/'legacy_origin.json')
        if old['origin']['legacy_archive_sha256']!=digest(canonical(archive)):
            raise ValueError('LEGACY_ARCHIVE_INTEGRITY_FAILURE')
    else:
        archive={'source_commit':code_revision(legacy.parent),'source_path':str(legacy),
                 'legacy_state':read(legacy)}
    baseline,initial=cash_seed(archive['legacy_state'])
    start=baseline['last_valuation_session']
    origin={'state_sha256':digest(canonical(baseline)),'session':start,'initial_cash_eur':initial,
        'code_commit':code_sha,'core_commit':CORE,'variant_commit':VARIANTS[mode],'mode':mode,
        'legacy_archive_sha256':digest(canonical(archive)),
        'legacy_pending_proposal_preserved':bool(archive['legacy_state'].get('pending')),
        'legacy_financial_state_changed':False}
    if old and (old['origin']!=origin or old['ledger_sha256']!=digest(canonical(old['ledger']))):
        raise ValueError('CANDIDATE_ORIGIN_OR_LEDGER_INTEGRITY_FAILURE')
    status=read(source/'latest_status.json');desc=status.get('shared_input') or {}
    target=current_session(now)
    if status.get('shared_input_status')!='PUBLISHED_LOSSLESS' or desc.get('decision_session')!=target:
        raise ValueError('WAITING_CURRENT_VERIFIED_SHARED_INPUT')
    if old and target<old['ledger']['session']:raise ValueError('CANDIDATE_SESSION_REGRESSION')
    if old and target>old['ledger']['session'] and next_session(old['ledger']['session'])!=target:
        raise ValueError('CANDIDATE_MISSED_SESSION_NO_BACKFILL')
    if not old and target!=start:raise ValueError('CANDIDATE_ACTIVATION_MISSED_NO_BACKFILL')
    asof=dt.date.fromisoformat(target)
    vintages,frames,cash=shared_inputs.load(source,desc,asof,desc['roster_sha256'])
    m,meta=lm.build_model(vintages,asof,frames,shared_cash_rate=cash)
    m=transform(m,mode,transform_root)
    weekly=lm.v1._weekly_execution_map(m.features.close_eur.index,pd.Timestamp('2026-11-10'))
    count=sum(d<=pd.Timestamp(start) for d in weekly)
    r=calculate(m,start,initial,minimum=500,seed=True,prior_count=count)
    rows=rl.serialize(r)
    proofs={}
    # Every elapsed weekly decision, including one producing zero trades,
    # requires independently published pre-open evidence.
    for execution,decision in weekly.items():
        exe,dec=str(execution.date()),str(decision.date())
        if exe<=start:continue
        path=out/'proofs'/(dec+'.json')
        if not path.is_file():raise ValueError('MISSING_CANDIDATE_WEEKLY_PROOF_'+dec)
        p=read(path);verify_proof(p,publication(path),m,rows,dec,exe,code_sha);proofs[dec]=p
    if rows:
        verify_execution(rows,proofs,next_session(start),target)
    for row in rows:
        p=proofs[str(row['decision_date'])[:10]]
        symbol=row['ticker']
        if symbol not in p['per_symbol']:raise ValueError('UNATTESTED_CANDIDATE_SYMBOL_'+symbol)
        # The original T9 policy itself enforces max(500 EUR, 6% NAV)
        # for ordinary rebalances; do not add a different fixed floor.
    for ticker in r.paper_positions:
        if not np.isfinite(m.raw.close_eur.at[pd.Timestamp(target),ticker]):
            raise ValueError('CANDIDATE_HELD_CLOSE_MISSING_'+ticker)
    tax=json.loads(r.tax_ledger.to_json(orient='records',date_format='iso',double_precision=15))
    new={'session':target,'orders':rows,'cash_eur':float(r.paper_cash_eur),'positions':r.paper_positions,
         'equity_history':{str(d.date()):float(v) for d,v in r.equity.items()},
         'tax_ledger':tax,'nav_net_eur':float(r.equity.iloc[-1]),
         'legacy_seed_equity_points_sha256':digest(canonical(baseline['equity_points']))}
    ledger_prefix(old['ledger'] if old else None,new)
    # Save the new weekly proof only when the upcoming session is a new week.
    proof_status='NOT_WEEKLY_DECISION'
    nxt=next_session(target)
    if pd.Timestamp(target).to_period('W-FRI')!=pd.Timestamp(nxt).to_period('W-FRI'):
        path=out/'proofs'/(target+'.json')
        if path.is_file():
            p=read(path)
            verify_proof(p,publication(path),m,rows,target,nxt,code_sha)
            proof_status='PUBLISHED_VERIFIED'
        else:
            p=seal(m,meta,target,rows,dt.datetime.now(UTC),code_sha,desc['sha256'])
            save(path,p);proof_status='SEALED_AWAITING_GIT_PUBLICATION'
    env={'schema':1,'origin':origin,'ledger':new,'ledger_sha256':digest(canonical(new))}
    if not old:save(out/'legacy_origin.json',archive)
    save(out/'ledger.json',env)
    result={'status':'BASELINE_VERIFIED' if target==start else 'CANDIDATE_ACTIVE',
      'mode':'STRUCTURAL_EXACT_T9_PAPER_SHADOW','variant':mode,'session':target,
      'nav_net_eur':new['nav_net_eur'],'cash_eur':new['cash_eur'],'orders':len(rows),
      'new_orders':len(rows)-(len(old['ledger']['orders']) if old else 0),
      'positions':len(new['positions']),'ledger_sha256':env['ledger_sha256'],
      'prior_weekly_decisions':count,'next_session':nxt,'proof_status':proof_status,
      'source_sha256':desc['sha256'],'code_commit':code_sha,'real_money_orders':0,
      'release_authorized':False,'legacy_account_unchanged':True,'authoritative':False,'legacy_pending_proposal_preserved':origin['legacy_pending_proposal_preserved'],
      'calendar_policy':'ORIGINAL_W_FRI_PHASE_NOT_LEGACY_MONDAY_ANCHOR',
      'normal_purchase_floor_eur':0,'minimum_trade_eur':500,'checked_at_utc':dt.datetime.now(UTC).isoformat()}
    save(out/'latest.json',result);print(json.dumps(result),flush=True)

def main():
    p=argparse.ArgumentParser()
    for k in ('seed','reference','out','legacy','transform-root','adapter-root'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--mode',choices=tuple(VARIANTS),required=True);x=p.parse_args()
    try:run(x.seed.resolve(),x.reference.resolve(),x.out.resolve(),x.mode,x.legacy.resolve(),x.transform_root.resolve(),x.adapter_root.resolve())
    except Exception as e:
        save(x.out/'latest.json',{'status':'BLOCKED','mode':'STRUCTURAL_EXACT_T9_PAPER_SHADOW','variant':x.mode,
             'reason':str(e)[:250],'error_type':type(e).__name__,'real_money_orders':0,
             'release_authorized':False,'authoritative':False,'checked_at_utc':dt.datetime.now(UTC).isoformat()})
        print((x.out/'latest.json').read_text());raise
if __name__=='__main__':main()
