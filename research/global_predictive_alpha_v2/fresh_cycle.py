"""Fresh, independent Alpha PAPER cycle; never convert or liquidate old lots."""
from __future__ import annotations
import argparse,datetime as dt,json,subprocess
from pathlib import Path
from . import live_observer as observer
from . import exact_forward as x
from .forward_kernel import empty_state,serialize
from .migration_bridge import fingerprint
from .cutover_gate import validate_request
UTC=dt.timezone.utc
START='2026-12-08'
BASE='2026-12-07'
def require(ok,why):
    if not ok:raise ValueError(why)
def blank(manifest):
    require(manifest['real_money_authorized'] is False and manifest['start_session']==START and manifest['initial_eur']==10000.,'RESET_MANIFEST_INVALID')
    return {'session':None,'symbols':[],'kernel':serialize(dict(empty_state(0,10000.),last_index=0)),
        'legacy_stamp_liability_eur':0.,'nav_net_eur':10000.,'origin':{'new_cohort':START,'old_account':manifest['old_account'],'no_transfer':True},
        'events':[],'equity':{},'profile':x.PROFILE,'real_money_orders':0}
def arm(st,signal):
    require(st['session'] is None and signal['session']>=BASE and x.next_day(BASE)==START,'WRONG_EPOCH')
    require(st['kernel']['orders']==0 and st['kernel']['cash']==10000. and not st['symbols'],'NOT_EMPTY_RESET')
    names=sorted({r['symbol'] for r in signal['ranking']})
    require(len(names)>=10,'INSUFFICIENT_ROSTER')
    return dict(st,session=signal['session'],symbols=names,kernel=serialize(dict(empty_state(len(names),10000.),last_index=0)))
def report(out,st,status,reason=None,proof=None):
    observer.save(out/'latest.json',{'status':status,'reason':reason,'session':st['session'],'cohort_start':START,
        'nav_net_eur':st['nav_net_eur'],'cash_eur':st['kernel']['cash'],'orders':st['kernel']['orders'],
        'positions':sum(q>0 for q in st['kernel']['q']),'legacy_stamp_liability_eur':st['legacy_stamp_liability_eur'],
        'state_sha256':fingerprint(st),'proof_status':proof,'authoritative':True,'real_money_orders':0,
        'first_financial_execution_verified':bool(st['equity']),'archived_old_account':st['origin']['old_account']})
def run(root,now):
    out=root/'alpha_v2_dec08';manifest=x.read(out/'reset_manifest.json')
    env=x.read(out/'ledger.json');st=env['state']
    require(env['state_sha256']==fingerprint(st),'LEDGER_HASH_MISMATCH')
    require(st['origin']['old_account']==manifest['old_account'],'ARCHIVE_IDENTITY_CHANGED')
    # The old account is archival only. Never invoke run_paper on it.
    signals=root/'alpha_v2_dec08/observation'
    day=observer.closed_session(now).isoformat()
    if day<BASE:
        report(out,st,'RESET_CASH_READY_WAITING_DEC07_SIGNAL');return 0
    try:
        # A synchronized cohort requires an explicit common release. It is
        # deliberately absent until all six other guards have passed.
        release_path=root/'alpha_v2_dec08/cohort_release.json'
        if day>=START:
            require(release_path.exists(),'WAITING_COMMON_COHORT_RELEASE_NO_BACKFILL')
            release=x.read(release_path)
            require(release.get('start_session')==START and release.get('real_money_authorized') is False and release.get('all_equity_routes_verified') is True,'INVALID_COMMON_RELEASE')
        sig=observer.observe(signals,now)
        require(sig['status']=='OBSERVING_SIGNALS' and sig['signal']['session']==day,'WAITING_CURRENT_SIGNAL')
        signal=sig['signal']
        if st['session'] is None:
            require(day==BASE or (day>=START and release_path.exists()),'MISSING_COMMON_RELEASE')
            st=arm(st,signal)
        if day>st['session']:
            require(day==x.next_day(st['session']),'MISSED_SESSION_NO_BACKFILL')
            ppath=out/'proofs'/(st['session']+'.json');p=x.read(ppath)
            prev=x.read(signals/'signals'/(st['session']+'.json'))
            # No previous raw lots are imported. Off-roster holdings without
            # verified marks block rather than receiving invented prices.
            marks=x.pinned_references(signal,{},include_adjusted=True)
            anchors=x.prior_anchors(signal,st['session'],p['anchor'])
            st=x.transition(st,p,prev,marks,anchors,x.publication(ppath),now)
        path=out/'proofs'/(st['session']+'.json')
        if not path.exists():
            marks=x.pinned_references(signal,{},include_adjusted=True)
            held={s for s,q in zip(st['symbols'],st['kernel']['q']) if q>0}
            # Prior denomination is needed only for actually held synthetic
            # units, not for unowned names with already frozen ranks.
            require(held<=set(marks),'MISSING_HELD_ADJUSTED_ANCHOR')
            p=x.plan(st,signal,{s:marks[s] for s in held},now)
            observer.save(path,p)
            proof='SEALED_AWAITING_GIT_PUBLICATION'
        else:
            p=x.read(path);require(p['state_sha256']==fingerprint(st) and p['signal_sha256']==fingerprint(signal),'FROZEN_PROOF_CHANGED')
            proof='PUBLISHED_VERIFIED' if x.publication(path)<dt.datetime.fromisoformat(p['cutoff_utc']) else 'PUBLICATION_TOO_LATE'
            require(proof=='PUBLISHED_VERIFIED','LATE_PROOF')
        observer.save(out/'ledger.json',{'schema':1,'state':st,'state_sha256':fingerprint(st)})
        report(out,st,'FRESH_ALPHA_EXACT_PAPER_READY',proof=proof)
        return 0
    except Exception as e:
        report(out,env['state'],'BLOCKED',str(e)[:250]);return 2
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('.'));a=p.parse_args()
    rc=run(a.root,dt.datetime.now(UTC));print((a.root/'alpha_v2_dec08/latest.json').read_text());raise SystemExit(rc)
