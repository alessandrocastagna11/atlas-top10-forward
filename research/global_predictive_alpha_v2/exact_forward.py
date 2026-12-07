"""Prospective synthetic Alpha V2 risk=free PAPER adapter.

One previously published ranking per US decision session. The original
execution-day adjusted EUR price drives conditional sizing at the close.
This is explicitly a synthetic total-return account, not raw brokerage lots.
No replay of missed sessions, no unstated protection overlay, no real orders.
"""
from __future__ import annotations
import os,copy,datetime as dt,json,math,subprocess
from pathlib import Path
import numpy as np,pandas as pd,exchange_calendars as xc
from . import live_observer as observer
from .paper_runner import pinned_references
from .paper_execution import CALENDARS,QUOTE_DELAY,PUBLICATION_LEAD
from .forward_kernel import deserialize,serialize
from .migration_bridge import fingerprint
from .audited_kernel import advance_audited
UTC=dt.timezone.utc
PROFILE='RECOVERED_ALPHA_V2_RISK_FREE_CONDITIONAL_CLOSE_TOTAL_RETURN_PAPER'
def require(ok,reason):
    if not ok:raise ValueError(reason)
def next_day(day):
    return str(xc.get_calendar('XNYS').next_session(pd.Timestamp(day)).date())
def cutoff_for(symbols,target):
    closes={}
    for s in symbols:
        suffix=s.rsplit('.',1)[1] if '.' in s else ''
        if suffix in ('A','B','C'):suffix=''
        if suffix=='NS':
            # Do not alias NSE to BSE. This is a conservative publication
            # deadline, not proof of a session. The actual NSE bulletin is
            # independently verified by the current signal preflight.
            from zoneinfo import ZoneInfo
            d=dt.date.fromisoformat(target)
            if d.weekday()<5:
                closes[s]=dt.datetime.combine(d,dt.time(15,30),ZoneInfo('Asia/Kolkata')).astimezone(UTC).isoformat()
            continue
        require(suffix in CALENDARS,'UNSUPPORTED_ALPHA_CALENDAR_'+s)
        cal=xc.get_calendar(CALENDARS[suffix]);d=pd.Timestamp(target)
        if cal.is_session(d):
            closes[s]=cal.session_close(d).to_pydatetime().isoformat()
    require(bool(closes),'NO_EXECUTION_SESSION')
    return closes,min(dt.datetime.fromisoformat(x) for x in closes.values())-PUBLICATION_LEAD
def plan(state,signal,marks,now):
    day=state['session'];target=next_day(day)
    require(signal['session']==day,'SIGNAL_SESSION_MISMATCH')
    ranks={r['symbol']:r['rank'] for r in signal['ranking']}
    require(len(ranks)==len(signal['ranking']) and sum(v is not None for v in ranks.values())>=10,'INVALID_RANKS')
    held={s for s,q in zip(state['symbols'],state['kernel']['q']) if q>0}
    closes,cutoff=cutoff_for(set(ranks)|held,target)
    require(now<cutoff,'ALPHA_PROOF_AFTER_CLOSE_CUTOFF')
    return {'profile':PROFILE,'decision_session':day,'execution_session':target,
       'created_at_utc':now.isoformat(),'cutoff_utc':cutoff.isoformat(),'closes':closes,
       'rank':ranks,'state_sha256':fingerprint(state),'signal_sha256':fingerprint(signal),
       'producer_commit':signal['producer_commit'],'archive_sha256':signal['archive_sha256'],
       'anchor':{s:float(x['adjusted_eur']) for s,x in marks.items() if x.get('session')==day and not x.get('carried_forward')},
       'synthetic_only':True,'real_money_orders':0}
def verify(p,state,signal,publication,now):
    day=state['session'];target=next_day(day)
    require(p['profile']==PROFILE and p['decision_session']==day and p['execution_session']==target,'PROOF_SESSION_MISMATCH')
    require(p['state_sha256']==fingerprint(state) and p['signal_sha256']==fingerprint(signal),'PROOF_STATE_OR_SIGNAL_CHANGED')
    held={s for s,q in zip(state['symbols'],state['kernel']['q']) if q>0}
    closes,cutoff=cutoff_for(set(p['rank'])|held,target)
    require(p['closes']==closes and p['cutoff_utc']==cutoff.isoformat(),'CALENDAR_PROOF_CHANGED')
    require(dt.datetime.fromisoformat(p['created_at_utc'])<=publication<cutoff,'PROOF_NOT_PUBLISHED_BEFORE_CUTOFF')
    require(observer.closed_session(now).isoformat()==target,'MISSED_OR_INCOMPLETE_ALPHA_SESSION')
    require(now>=max(dt.datetime.fromisoformat(x) for x in closes.values())+QUOTE_DELAY,'WAITING_ALL_LOCAL_CLOSES')
def remap(state,symbols):
    old=deserialize(state['kernel']);loc={s:i for i,s in enumerate(state['symbols'])}
    for k in ('q','basis','bad','last','stale','entered'):
        v=np.zeros(len(symbols),dtype=old[k].dtype)
        for j,s in enumerate(symbols):
            if s in loc:v[j]=old[k][loc[s]]
        old[k]=v
    return old
def transition(state,p,signal,current_marks,prior_marks,publication,now):
    verify(p,state,signal,publication,now)
    day=p['decision_session'];target=p['execution_session']
    # Preserve adjusted denomination across provider revisions. If a past
    # adjusted anchor changes, require a separate corporate-action bridge;
    # never silently rescale committed units or fills.
    for s,x in p['anchor'].items():
        if s not in prior_marks or not math.isclose(x,float(prior_marks[s]),rel_tol=1e-10,abs_tol=1e-8):
            raise ValueError('ALPHA_ADJUSTED_ANCHOR_REVISED_'+s)
    symbols=sorted(set(state['symbols'])|set(p['rank'])|set(current_marks))
    old=remap(state,symbols);i=old['last_index']+1
    quarantine=json.loads(os.environ.get('ATLAS_EXECUTION_QUARANTINE','{}'))
    deferred=[]
    P=np.full((i+1,len(symbols)),np.nan);raw=P.copy();rank=P.copy();mask=np.zeros(P.shape,bool)
    for j,s in enumerate(symbols):
        if s in p['rank']:
            mask[i-1,j]=True
            if p['rank'][s] is not None:rank[i-1,j]=p['rank'][s]
        if s not in p['rank'] and old['q'][j]<=0:continue
        if s.upper() in quarantine:
            require(old['q'][j]<=0,'ALPHA_HELD_QUARANTINED_REQUIRES_MARK_RECONCILIATION_'+s)
            if p['rank'].get(s) is not None and p['rank'][s]<=10:deferred.append({'session':target,'action':'QUARANTINE_DEFERRED_BUY','symbol':s,'rank':p['rank'][s],'reason':'UNVERIFIED_CORPORATE_ACTION'})
            continue
        x=current_marks.get(s,{})
        if x.get('session')==target and not x.get('carried_forward'):
            a=float(x['adjusted_eur']);r=float(x['eur'])
            require(math.isfinite(a) and math.isfinite(r) and min(a,r)>0,'INVALID_EXECUTION_MARK_'+s)
            require(s in p['closes'],'UNATTESTED_EXECUTION_SYMBOL_'+s)
            P[i,j]=a;raw[i,j]=r
        elif s in p['closes'] and (s in p['rank'] or old['q'][j]>0):
            raise ValueError('MISSING_EXPECTED_LOCAL_CLOSE_'+s)
    order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
    years=np.full(i+1,int(target[:4]),dtype=np.int64)
    nav,exp,new,events=advance_audited(P,raw,rank,order,mask,np.ones(i+1),years,i,i,old)
    liability=float(state['legacy_stamp_liability_eur'])
    # Segregated old-account liability is not silently paid by a new synthetic
    # trade. Preserve it in net NAV until a separately qualified settlement.
    require(float(nav[0])>liability,'INVALID_NET_NAV_AFTER_LEGACY_LIABILITY')
    events=[dict(x,session=target,**({'symbol':symbols[x['column']]} if 'column' in x else {})) for x in events]
    require(not any(x['action']=='WRITE_OFF' for x in events),'WRITE_OFF_REQUIRES_CORPORATE_ACTION_REVIEW')
    events=deferred+events
    return {'session':target,'symbols':symbols,'kernel':serialize(new),'legacy_stamp_liability_eur':liability,
       'nav_net_eur':float(nav[0])-liability,'origin':state['origin'],
       'events':state['events']+events,'equity':dict(state['equity'],**{target:float(nav[0])-liability}),
       'profile':PROFILE,'real_money_orders':0}
def from_seed(seed,raw):
    require(seed['source_ledger_sha256']==fingerprint(raw) and not raw['pending'],'SEED_OR_LEGACY_LEDGER_CHANGED')
    require(seed['status'] in ('SEED_RECONCILED_NOT_PROMOTED','SEED_RECONCILED_WITH_LIABILITY_NOT_PROMOTED') and abs(seed['nav_delta_eur'])<1e-8,'INVALID_MIGRATION_SEED')
    require(seed['state']['last_index']==0,'INVALID_SEED_INDEX')
    return {'session':seed['session'],'symbols':seed['symbols'],'kernel':seed['state'],
      'legacy_stamp_liability_eur':seed['legacy_stamp_liability_eur'],
      'nav_net_eur':seed['new_nav_net_eur'],'origin':{'source_ledger_sha256':seed['source_ledger_sha256'],'source_orders_sha256':seed['source_orders_sha256'],'archived_order_count':len(raw['orders'])},
      'events':[],'equity':{seed['session']:seed['new_nav_net_eur']},'profile':PROFILE,'real_money_orders':0}
def publication(path):
    stamp=subprocess.check_output(['git','-C',str(path.parent),'log','-1','--format=%cI','--',path.name],text=True).strip()
    require(bool(stamp),'NO_PUBLISHED_PROOF')
    return dt.datetime.fromisoformat(stamp)
def read(path):return json.loads(path.read_text())
def prior_anchors(signal,old_day,symbols):
    # Read the new frozen archive, not current mutable Yahoo prices. The
    # prior anchor must be unchanged in the current snapshot.
    import tempfile
    from zipfile import ZipFile
    from .shared_ranking import read_price_frame
    from .preflight import file_sha256,timestamp
    with tempfile.TemporaryDirectory() as td:
        bundle=Path(td)/'latest.zip'
        url=f'https://raw.githubusercontent.com/{observer.REPOSITORY}/{signal["producer_commit"]}/{observer.SOURCE_DIR}/shared_inputs/latest.zip'
        bundle.write_bytes(observer.fetch(url,32_000_000))
        require(file_sha256(bundle)==signal['archive_sha256'],'ALPHA_ARCHIVE_CHANGED')
        day=pd.Timestamp(old_day);asof=pd.Timestamp(signal['session']);captured=timestamp(signal['cutoff_utc'],'cutoff')
        with ZipFile(bundle) as z:
            numbers={s:i for i,s in enumerate(json.loads(z.read('manifest.json'))['frame_symbols'])}
            result={}
            for s in symbols:
                if s not in numbers:continue
                f=read_price_frame(z,numbers[s],s,asof,captured)
                if day not in f.index:continue
                row=f.loc[day];currency=row['quote_currency'];fx=1.
                if currency!='EUR':
                    key='EUR'+currency+'=X'
                    if key not in numbers:continue
                    fxf=read_price_frame(z,numbers[key],key,asof,captured)
                    if day not in fxf.index:continue
                    fx=float(fxf.at[day,'adj_close'])
                v=float(row['adj_close'])/fx
                if math.isfinite(v) and v>0:result[s]=v
            return result
def run(directory,out,now):
    try:
        raw=read(directory/'state.json')
        if not (out/'ledger.json').exists():
            require((directory/'migration_seed.json').exists(),'WAITING_RECONCILED_LEGACY_SEED')
            st=from_seed(read(directory/'migration_seed.json'),raw)
        else:
            env=read(out/'ledger.json');st=env['state']
            require(env['state_sha256']==fingerprint(st),'LEDGER_HASH_MISMATCH')
        day=st['session'];target=observer.closed_session(now).isoformat()
        require(target>=day,'SESSION_REGRESSION')
        prev=read(directory/'signals'/(day+'.json'))
        if target>day:
            require(target==next_day(day),'MISSED_ALPHA_SESSION_NO_BACKFILL')
            path=out/'proofs'/(day+'.json');require(path.exists(),'MISSING_PUBLISHED_PROOF')
            p=read(path);sig=read(directory/'signals'/(target+'.json'))
            held={s:raw['positions'].get(s,{}) for s,q in zip(st['symbols'],st['kernel']['q']) if q>0}
            marks=pinned_references(sig,held,include_adjusted=True)
            anchors=prior_anchors(sig,day,p['anchor'])
            st=transition(st,p,prev,marks,anchors,publication(path),now)
            day=target;prev=sig
        # Commit ledger first as one transaction with proof; fail closed if
        # the next session is already past its first permitted close.
        path=out/'proofs'/(day+'.json')
        if not path.exists():
            held={s:raw['positions'].get(s,{}) for s,q in zip(st['symbols'],st['kernel']['q']) if q>0}
            marks=pinned_references(prev,held,include_adjusted=True)
            observer.save(path,plan(st,prev,marks,now))
        else:
            p=read(path);require(p['state_sha256']==fingerprint(st) and p['signal_sha256']==fingerprint(prev),'FROZEN_ALPHA_PROOF_CHANGED')
        observer.save(out/'ledger.json',{'schema':1,'state':st,'state_sha256':fingerprint(st)})
        observer.save(out/'latest.json',{'status':'ALPHA_EXACT_SYNTHETIC_PAPER_SHADOW_READY','session':day,
           'nav_net_eur':st['nav_net_eur'],'profile':PROFILE,'state_sha256':fingerprint(st),
           'orders':st['kernel']['orders'],'legacy_stamp_liability_eur':st['legacy_stamp_liability_eur'],
           'authoritative':False,'real_money_orders':0})
        return 0
    except Exception as e:
        observer.save(out/'latest.json',{'status':'BLOCKED','reason':str(e)[:250],'authoritative':False,'real_money_orders':0})
        return 2
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--legacy',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    rc=run(a.legacy,a.out,dt.datetime.now(UTC));print((a.out/'latest.json').read_text());raise SystemExit(rc)
