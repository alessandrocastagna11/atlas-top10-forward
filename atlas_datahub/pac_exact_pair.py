"""Independent exact-accounting PAC shadow: preserve its old two-order history."""
from __future__ import annotations
import argparse,datetime as dt,json,sys,subprocess
from pathlib import Path
from .pac_pair import fetch_history,read,save,git_blob
from .store import digest as hub_digest,encode
UTC=dt.timezone.utc
OLD='eb9509a7b45a7e0e245974d8c119cc2c67318e3e'
def run(pacroot,output,primary,now):
    sys.path.insert(0,str(pacroot.resolve()))
    import exact_forward_adapter as a
    from exact_seed_bridge import from_live
    p=a.legacy;c=p.read(p.CONFIG);oldpath=output.parent/'etf_pac/ledger.json'
    target=p.completed_cutoff(now,c['equity_ticker']).isoformat()
    lp=output/'ledger.json';latest=output/'latest.json'
    if lp.exists():
        env=read(lp)
        if env['state_sha256']!=a.digest(env['state']):raise ValueError('SHADOW_STATE_HASH_CHANGED')
    else:
        raw=oldpath.read_bytes()
        if git_blob(raw)!=OLD:raise ValueError('OLD_SHADOW_BASELINE_CHANGED')
        old=json.loads(raw)
        if old['state_sha256']!=hub_digest(encode(old['state'])):raise ValueError('OLD_SHADOW_INTEGRITY_FAILURE')
        source=subprocess.check_output(['git','-C',str(oldpath.parent),'log','-1','--format=%H','--',oldpath.name],text=True).strip()
        seed=from_live(old['state'],a.cfg_exact(c),source_commit=source,source_blob=OLD)
        env={'schema':1,'origin':seed,'state':seed['state'],'state_sha256':a.digest(seed['state']),'nav':[]}
        primary_env=read(primary/'ledger.json')
        if seed['state']!=primary_env['state']:raise ValueError('EXACT_SHADOW_SEED_DIFFERS_FROM_PRIMARY')
    st=env['state'];day=st['last_session']
    # A provider refresh between closes must not replace the input vintage
    # of a previously published conditional plan. Reuse the primary adapter's
    # publication, policy, custody and calendar checks, on SHADOW files only.
    if lp.exists():
        waiting=a.wait_for_next_completed_session(c,env,output,now)
        if waiting is not None:
            current=read(primary/'latest.json')
            matches=current.get('session')==day and current.get('status')!='BLOCKED' and current.get('nav_eur') is not None
            waiting.update(mode='INDEPENDENT_EXACT_PAC_SHADOW',authoritative=False,
                primary_session=current.get('session'),primary_nav_eur=current['nav_eur'] if matches else None,
                nav_delta_eur=waiting['nav_eur']-current['nav_eur'] if matches else None,
                independent_source=False,shared_vendor=True,full_independent_parity=False,pac_reset=False,
                proof_status='PUBLISHED_VERIFIED',
                proof_published_at_utc=a.publication(output/'plans'/(day+'.json')).isoformat())
            save(latest,waiting)
            print(json.dumps(waiting))
            return
    plans=primary/'plans'
    tail=target if (plans/(target+'.json')).exists() else None
    equity,eqmeta=fetch_history(p,c,c['equity_ticker'],now,sealed_tail=tail)
    bond,bmeta=fetch_history(p,c,c['defensive_ticker'],now,sealed_tail=tail)
    bond=[r for r in bond if r['date']<=target]
    macro,refresh=p.refresh_macro_independently(now)
    if not macro:raise ValueError('NO_OBSERVED_MACRO')
    feeds={'session':target,'equity':equity,'bond':bond,'bond_usable':bool(bond),'macro':macro}
    feeds=a.recovery.reconcile(a,c,feeds,plans)
    for key,meta in (('equity',eqmeta),('bond',bmeta)):
        if meta.get('missing_tail') and (feeds[key][-1]['date']!=target or not feeds.get('verified_restoration')):
            raise ValueError('UNVERIFIED_TAIL_'+key)
    if feeds['equity'][-1]['date']!=target:raise ValueError('STALE_EQUITY')
    plan=output/'plans'/(day+'.json')
    if target!=day:
        if not plan.exists():raise ValueError('SHADOW_MISSING_PRECOMMITTED_PLAN')
        if target>a.next_session(c,day):
            env=a.recovery.recover(a,c,env,feeds,output,now)
        else:
            st,point=a.step(c,st,read(plan),feeds,a.publication(plan),now)
            env['state']=st;env['state_sha256']=a.digest(st);env['nav'].append(point)
    result=a.finalize_verified_session(c,env,feeds,output,now)
    pr=read(primary/'latest.json')
    result.update(mode='INDEPENDENT_EXACT_PAC_SHADOW',authoritative=False,raw_storage='EPHEMERAL',
        source_history={'equity':eqmeta,'bond':bmeta},macro_sources=refresh,
        primary_session=pr.get('session'),primary_nav_eur=pr['nav_eur'] if pr.get('session')==result['session'] else None,
        nav_delta_eur=result['nav_eur']-pr['nav_eur'] if pr.get('session')==result['session'] else None,
        independent_source=not bool(feeds.get("verified_restoration")),shared_vendor=True,full_independent_parity=False,pac_reset=False)
    save(latest,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('macro_sources','source_history')}))
def verify(output,pacroot):
    sys.path.insert(0,str(pacroot.resolve()))
    import exact_forward_adapter as a
    r=read(output/'latest.json');e=read(output/'ledger.json');day=e['state']['last_session'];path=output/'plans'/(day+'.json')
    if path.exists():
        p=read(path);stamp=a.publication(path)
        if not (dt.datetime.fromisoformat(p['created_at_utc'])<=stamp<dt.datetime.fromisoformat(p['cutoff_utc'])):raise ValueError('LATE_SHADOW_PLAN')
        r['proof_status']='PUBLISHED_VERIFIED';r['proof_published_at_utc']=stamp.isoformat()
        save(output/'latest.json',r)
def main():
    p=argparse.ArgumentParser();p.add_argument('--pac',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--primary',type=Path,required=True);p.add_argument('--verify',action='store_true');x=p.parse_args()
    try:
        if x.verify:verify(x.out,x.pac)
        else:run(x.pac,x.out,x.primary,dt.datetime.now(UTC))
    except Exception as e:
        save(x.out/'latest.json',{'status':'BLOCKED','reason':str(e)[:250],'real_broker_orders':0,'authoritative':False})
        raise
if __name__=='__main__':main()
