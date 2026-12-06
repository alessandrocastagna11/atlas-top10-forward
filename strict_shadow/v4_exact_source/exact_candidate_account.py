"""Prospective exact-T9 PAPER candidate, isolated from the operational account.

Proofs are written once, before the next actual opening. A proof's Git
publication is checked on later runs. No broker integration, no promotion,
no retroactive or unproven execution. A revision of decision inputs fails closed.
"""
from __future__ import annotations
import argparse,datetime as dt,hashlib,json,math,subprocess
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
    cfg,policy=inputs(m,600)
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
       'weekly_core_entries':False,'normal_purchase_floor_eur':600}))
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
    cfg,_=inputs(model,600)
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

def run(seed,reference,out):
    now=dt.datetime.now(UTC)
    source=reference/'strict_shadow/v4_exact_source/forward'
    base=seed/'strict_shadow/v4_exact_source/forward'
    baseline=read(base/'state.json');initial=validate_seed(baseline)
    start=baseline['last_valuation_session'];code_sha=code_revision(seed)
    origin={'state_sha256':digest(canonical(baseline)),'session':start,'initial_cash_eur':initial,
            'code_commit':code_sha}
    old=read(out/'ledger.json') if (out/'ledger.json').is_file() else None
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
    weekly=lm.v1._weekly_execution_map(m.features.close_eur.index,pd.Timestamp('2026-11-10'))
    count=sum(d<=pd.Timestamp(start) for d in weekly)
    r=calculate(m,start,initial,minimum=600,seed=True,prior_count=count)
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
        if row['action']=='BUY' and row['shares']*row['execution_price_eur']+row['fee_eur']<600.-1e-8:
            raise ValueError('CANDIDATE_PURCHASE_BELOW_FLOOR')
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
    save(out/'ledger.json',env)
    result={'status':'BASELINE_VERIFIED' if target==start else 'CANDIDATE_ACTIVE',
      'mode':'ORIGINAL_T9_PROSPECTIVE_PAPER_CANDIDATE','session':target,
      'nav_net_eur':new['nav_net_eur'],'cash_eur':new['cash_eur'],'orders':len(rows),
      'new_orders':len(rows)-(len(old['ledger']['orders']) if old else 0),
      'positions':len(new['positions']),'ledger_sha256':env['ledger_sha256'],
      'prior_weekly_decisions':count,'next_session':nxt,'proof_status':proof_status,
      'source_sha256':desc['sha256'],'code_commit':code_sha,'real_money_orders':0,
      'release_authorized':False,'legacy_account_unchanged':True,
      'calendar_policy':'ORIGINAL_W_FRI_PHASE_NOT_LEGACY_MONDAY_ANCHOR',
      'normal_purchase_floor_eur':600,'checked_at_utc':dt.datetime.now(UTC).isoformat()}
    save(out/'latest.json',result);print(json.dumps(result),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--seed',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:run(a.seed.resolve(),a.reference.resolve(),a.out.resolve())
    except Exception as e:
        save(a.out/'latest.json',{'status':'BLOCKED','mode':'ORIGINAL_T9_PROSPECTIVE_PAPER_CANDIDATE',
           'reason':str(e)[:250],'error_type':type(e).__name__,'real_money_orders':0,
           'release_authorized':False,'checked_at_utc':dt.datetime.now(UTC).isoformat()})
        raise
if __name__=='__main__':main()
