"""Independent DataHub T9 PAPER shadow, never advance obsolete proxy ledger.
Same original T9 code and frozen cash-only origin; fresh independent data
and disclosed shared corporate-action/cash/roster controls. Raw histories
remain ephemeral. No retroactive execution and no real money.
"""
from __future__ import annotations
import concurrent.futures,datetime as dt,json,sys,tempfile,shutil
from pathlib import Path
from zoneinfo import ZoneInfo
from atlas_datahub.equity_pairs import acquire_verified_history,qualify_native_frames
from atlas_datahub.equity_parity import RateGate
from atlas_datahub.pac_pair import read,save
from atlas_datahub.store import digest,encode
from atlas_datahub.quarantine import registry,require_unaffected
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
    # A same-session retry verifies the actually published proof rather than
    # acquiring a new vendor revision and replacing the historical decision.
    old=read(out/'ledger.json') if (out/'ledger.json').exists() else None
    if old and old['ledger']['session']==target:
        require(old['ledger_sha256']==a.digest(a.canonical(old['ledger'])),'NATIVE_LEDGER_HASH_CHANGED')
        report=read(out/'latest.json');data=read(out/'data_quality.json')
        require(data['ledger_sha256']==old['ledger_sha256'] and report['ledger_sha256']==old['ledger_sha256'],'NATIVE_REPORT_LEDGER_MISMATCH')
        require(data['session']==target,'NATIVE_QUALITY_SESSION_MISMATCH')
        path=out/'proofs'/(target+'.json')
        if path.exists():
            p=read(path);published=a.publication(path)
            require(p['code_commit']==CODE and p['decision_session']==target and p['source_sha256']==report['source_sha256'],'NATIVE_PROOF_IDENTITY_CHANGED')
            require(p['per_symbol'] and dt.datetime.fromisoformat(p['recorded_at_utc'])<=published and all(published<dt.datetime.fromisoformat(x['cutoff_utc']) for x in p['per_symbol'].values()),'NATIVE_PROOF_PUBLICATION_LATE')
            report['proof_status']='PUBLISHED_VERIFIED';data['proof_published_at_utc']=published.isoformat()
        report['same_session_check']='IMMUTABLE_NATIVE_LEDGER_AND_GIT_PROOF'
        report['checked_at_utc']=now.isoformat()
        data['checked_at_utc']=now.isoformat();data['old_blocker_superseded']=True
        save(out/'latest.json',report);save(out/'data_quality.json',data)
        save(out/'active_status.json',{'status':data['status'],'session':target,'proof_status':report['proof_status'],'ledger_sha256':old['ledger_sha256'],'full_data_parity':data['full_data_parity'],'real_money_orders':0})
        print(json.dumps({'status':data['status'],'proof_status':report['proof_status'],'ledger_sha256':old['ledger_sha256']}))
        return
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
    q=registry(violations,session=target,reference_sha256=desc['sha256'],received=len(frames),required=len(ref))
    data['quarantine']=q;data['full_data_parity']=q['full_data_parity']
    old=read(out/'ledger.json') if (out/'ledger.json').exists() else None
    auth=ROOT/'authoritative/equivalence_audit/confidence_forward'
    prior=read(auth/'ledger.json')['ledger']
    require(prior['session']==target,'AUTHORITATIVE_CURRENT_SESSION_NOT_VERIFIED')
    deps=[o['ticker'] for o in prior['orders']]
    pending=[]
    for proof_path in (auth/'proofs').glob('*.json'):
        pending.extend(read(proof_path)['per_symbol'])
    require_unaffected(q,historical_holdings=deps,held=list(prior['positions']),pending=pending,global_inputs=['SPY'])
    if old:
        require_unaffected(q,historical_holdings=[o['ticker'] for o in old['ledger']['orders']],held=list(old['ledger']['positions']),global_inputs=['SPY'])
    # The output checkout is itself isolated from the remote branch. The
    # existing Git proof is necessary to verify the next financial session.
    # The workflow commits only validated state, never failed local edits.
    with tempfile.TemporaryDirectory(prefix='atlas-t9-native-') as tmp:
        root=Path(tmp);forward=root/'strict_shadow/v4_exact_source/forward'
        new=a.shared_inputs.publish(forward,target,v,frames,cash,desc,dt.datetime.now(UTC).isoformat())
        a.save(forward/'latest_status.json',{'shared_input_status':'PUBLISHED_LOSSLESS','shared_input':new})
        a.run(candidate,root,out)
        ledger=read(out/'ledger.json')
        require_unaffected(q,historical_holdings=[o['ticker'] for o in ledger['ledger']['orders']],held=list(ledger['ledger']['positions']),global_inputs=['SPY'])
        if not old:
            require(target=='2026-12-04','BASELINE_ACTIVATION_MISSED')
            require(ledger['ledger']['cash_eur']==ledger['ledger']['nav_net_eur']==10000. and not ledger['ledger']['orders'] and not ledger['ledger']['positions'],'BASELINE_STATE_DIFFERS')
        path=out/'proofs'/(target+'.json')
        if path.exists():
            proof=read(path);auth_proof=read(auth/'proofs'/(target+'.json'))
            require(proof['per_symbol']==auth_proof['per_symbol'],'INDEPENDENT_T9_TARGET_OR_CALENDAR_DIFFERS')
            require_unaffected(q,targets=list(proof['per_symbol']),global_inputs=['SPY'])
        # Report actual economic divergence, not just snapshot equality.
        data['nav_delta_eur']=ledger['ledger']['nav_net_eur']-prior['nav_net_eur']
        data['order_count_delta']=len(ledger['ledger']['orders'])-len(prior['orders'])
        data['orders_exactly_equal']=ledger['ledger']['orders']==prior['orders']
        data['financial_parity_at_session']=abs(data['nav_delta_eur'])<=1e-6 and data['orders_exactly_equal']
    data.update(status=('T9_NATIVE_ACTIVE_QUARANTINE' if violations else 'T9_NATIVE_ACTIVE') if old else ('T9_BASELINE_VERIFIED_QUARANTINE' if violations else 'T9_BASELINE_VERIFIED_AWAITING_PUBLICATION'),ledger_sha256=ledger['ledger_sha256'],
                legacy_proxy_unchanged=True,engine_commit=CODE,release_authorized=False)
    save(out/'data_quality.json',data)
    save(out/'active_status.json',{'status':data['status'],'session':target,'proof_status':read(out/'latest.json')['proof_status'],'ledger_sha256':ledger['ledger_sha256'],'full_data_parity':data['full_data_parity'],'real_money_orders':0})
    print(json.dumps({k:data[k] for k in ('status','session','coverage','ledger_sha256','legacy_proxy_unchanged')}))
if __name__=='__main__':
    try:main()
    except Exception as e:
        out=ROOT/'output/datahub_shadow/pairs/confidence70_t9'
        save(out/'active_status.json',{'status':'BLOCKED','reason':str(e)[:250],'real_money_orders':0,'formal_30_session_window_started':False})
        raise
