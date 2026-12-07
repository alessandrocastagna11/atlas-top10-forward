"""Independent DataHub T9 PAPER shadow, never advance obsolete proxy ledger.
Same original T9 code and frozen cash-only origin; fresh independent data
and disclosed shared corporate-action/cash/roster controls. Raw histories
remain ephemeral. No retroactive execution and no real money.
"""
from __future__ import annotations
import concurrent.futures,datetime as dt,json,sys,tempfile
from pathlib import Path
from zoneinfo import ZoneInfo
from atlas_datahub.equity_pairs import acquire_verified_history,qualify_native_frames
from atlas_datahub.equity_parity import RateGate
from atlas_datahub.pac_pair import read,save
from atlas_datahub.store import digest,encode
ROOT=Path.cwd()
CODE='07796266887140709d5f76362255fcdfa5252f3d'
candidate=ROOT/'candidate'
sys.path[:0]=[str(candidate/'strict_shadow/v4_exact_source'),str(candidate/'strict_shadow/live_v4')]
import exact_candidate_account as a
import market_sessions as sessions
UTC=dt.timezone.utc

def require(v,why):
    if not v:raise ValueError(why)
def main():
    out=ROOT/'output/datahub_shadow/pairs/confidence70_t9'
    now=dt.datetime.now(UTC)
    source=ROOT/'reference/strict_shadow/v4_exact_source/forward'
    ref_status=read(source/'latest_status.json');desc=ref_status['shared_input']
    target=a.current_session(now)
    route=read(source/'active_execution.json')
    require(route['active_financial_engine']=='T9_ORIGINAL_PROSPECTIVE' and route['pinned_execution_code']==CODE and route['real_money_authorized'] is False,'UNVERIFIED_T9_ROUTE')
    require(a.code_revision(candidate)==CODE,'T9_CODE_MISMATCH')
    require(desc['decision_session']==target and ref_status['shared_input_status']=='PUBLISHED_LOSSLESS','WAITING_CURRENT_REFERENCE')
    old_proxy=read(out.parent/'confidence70/ledger.json')
    require(old_proxy['state_sha256']=='a6289fcb37528c6a4380cd66d6c7cbd878a067c006d38d0819157492ff122064' and not old_proxy['state']['orders'],'PROXY_BASELINE_CHANGED')
    v,ref,cash=a.shared_inputs.load(source,desc,target,desc['roster_sha256'])
    frames={};audit={};gate=RateGate()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        jobs={pool.submit(acquire_verified_history,s,dt.date.fromisoformat(target),f,sessions,gate):s for s,f in ref.items()}
        for future in concurrent.futures.as_completed(jobs):
            s=jobs[future];f,q=future.result();audit[s]=q
            if f is not None:frames[s]=f
    require(set(frames)==set(ref),'INCOMPLETE_INDEPENDENT_HISTORY')
    frames,evidence,violations=qualify_native_frames(ref,frames,audit,now.astimezone(ZoneInfo('Europe/Rome')).date().isoformat())
    native_hash=digest(encode({'native_hashes':{s:q['source_sha256'] for s,q in audit.items()},'issuer_evidence':evidence}))
    data={'session':target,'coverage':len(frames),'native_input_sha256':native_hash,'reference_sha256':desc['sha256'],
          'issuer_evidence':evidence,'violations':violations,'same_vendor_yahoo':True,'roster_control':'LEGACY_AS_RECORDED',
          'cash_rate_control':'LEGACY_SHARED','corporate_action_control':'ISSUER_CANONICAL_AMOUNTS_SHARED_NOT_INDEPENDENT',
          'real_money_orders':0,'formal_30_session_window_started':False}
    if violations:
        save(out/'blocked.json',{'status':'BLOCKED','reason':'INDEPENDENT_HISTORY_RECONCILIATION_REQUIRED',
              'session':target,'reference_sha256':desc['sha256'],'coverage':len(frames),'violations':violations,
              'source_reconciliation_attempts':{s:q['source_reconciliation_attempts'] for s,q in audit.items() if 'source_reconciliation_attempts' in q},
              'real_money_orders':0,'formal_30_session_window_started':False})
        print(json.dumps({'status':'NATIVE_QUALITY_BLOCK','violations':violations},allow_nan=False),flush=True)
        raise ValueError('INDEPENDENT_HISTORY_RECONCILIATION_REQUIRED')
    with tempfile.TemporaryDirectory(prefix='atlas-t9-native-') as tmp:
        root=Path(tmp);forward=root/'strict_shadow/v4_exact_source/forward'
        new=a.shared_inputs.publish(forward,target,v,frames,cash,desc,dt.datetime.now(UTC).isoformat())
        a.save(forward/'latest_status.json',{'shared_input_status':'PUBLISHED_LOSSLESS','shared_input':new})
        a.run(candidate,root,out)
    ledger=read(out/'ledger.json')
    if target=='2026-12-04':
        require(ledger['ledger']['cash_eur']==ledger['ledger']['nav_net_eur']==10000. and not ledger['ledger']['orders'] and not ledger['ledger']['positions'],'BASELINE_STATE_DIFFERS')
        prior=read(ROOT/'authoritative/equivalence_audit/confidence_forward/proofs/2026-12-04.json')
        proof=read(out/'proofs/2026-12-04.json')
        require(proof['per_symbol']==prior['per_symbol'],'INDEPENDENT_T9_TARGET_OR_CALENDAR_DIFFERS')
        require(all(dt.datetime.now(UTC)<dt.datetime.fromisoformat(x['cutoff_utc']) for x in proof['per_symbol'].values()),'BASELINE_PROOF_CUTOFF_PASSED')
    data.update(status='T9_INDEPENDENT_SHADOW_VALIDATED',ledger_sha256=ledger['ledger_sha256'],
                legacy_proxy_unchanged=True,engine_commit=CODE,release_authorized=False)
    save(out/'data_quality.json',data)
    print(json.dumps({k:data[k] for k in ('status','session','coverage','ledger_sha256','legacy_proxy_unchanged')}))
if __name__=='__main__':
    try:main()
    except Exception as e:
        out=ROOT/'output/datahub_shadow/pairs/confidence70_t9'
        if str(e)!='INDEPENDENT_HISTORY_RECONCILIATION_REQUIRED':
            save(out/'blocked.json',{'status':'BLOCKED','reason':str(e)[:250],'real_money_orders':0,'formal_30_session_window_started':False})
        raise
