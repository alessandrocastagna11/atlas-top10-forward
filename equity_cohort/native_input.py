"""Acquire independent DataHub frames; retain only audit/financial output in Git.

Reference FX and roster/cash are shared controls. A failed equity history is
explicitly quarantined and filled from the already verified reference for
ranking/valuation continuity ONLY; execution veto applies to that instrument.
This is degraded shadow evidence, never full independent parity.
"""
from __future__ import annotations
import concurrent.futures,datetime as dt,json,os,subprocess,sys
from pathlib import Path
from zoneinfo import ZoneInfo
def main(work,output,qualification_day=None):
    work=Path(work).resolve();output=Path(output).resolve()
    sys.path[:0]=[str(work/'hubcode'),str(work/'candidate/strict_shadow/v4_exact_source'),str(work/'candidate/strict_shadow/live_v4')]
    from atlas_datahub.equity_pairs import acquire_verified_history,qualify_native_frames
    from atlas_datahub.equity_parity import RateGate
    from atlas_datahub.quarantine import registry
    import shared_inputs,market_sessions as sessions,exact_candidate_account as core
    from runner import save,read
    now=dt.datetime.now(dt.timezone.utc);day=qualification_day or core.current_session(now)
    if day<'2026-12-07' and qualification_day is None:
        print('NATIVE_WAITING_DEC07_CLOSE');return
    refdir=work/'reference/strict_shadow/v4_exact_source/forward'
    st=read(refdir/'latest_status.json');desc=st.get('shared_input') or {}
    if st.get('shared_input_status')!='PUBLISHED_LOSSLESS' or desc.get('decision_session')!=day:
        raise ValueError('NATIVE_WAITING_CURRENT_REFERENCE')
    v,ref,cash=shared_inputs.load(refdir,desc,day,desc['roster_sha256'])
    frames={};audit={};missing=[];gate=RateGate()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        jobs={pool.submit(acquire_verified_history,s,dt.date.fromisoformat(day),f,sessions,gate):s for s,f in ref.items()}
        for job in concurrent.futures.as_completed(jobs):
            s=jobs[job]
            try:
                f,a=job.result()
                if f is None:raise ValueError('NO_NATIVE_FRAME')
                frames[s]=f;audit[s]=a
            except Exception as e:
                missing.append({'symbol':s,'reason':'NATIVE_SOURCE_UNAVAILABLE','detail':str(e)[:160]})
    received=len(frames)
    frames,evidence,violations=qualify_native_frames(ref,frames,audit,now.astimezone(ZoneInfo('Europe/Rome')).date().isoformat())
    q=registry(violations,session=day,reference_sha256=desc['sha256'],received=received,required=len(ref),missing_symbols=[x['symbol'] for x in missing])
    bad=set(q['instruments'])
    shared_fx={s for s in ref if s.startswith('EUR') and s.endswith('=X')}
    for s in bad|shared_fx:frames[s]=ref[s]
    if set(frames)!=set(ref):raise ValueError('EFFECTIVE_UNIVERSE_MISMATCH')
    q['coverage']=received;q['required']=len(ref);q['native_received']=received
    q['full_data_parity']=not bad and received==len(ref)
    q['reference_fallback_symbols']=sorted(bad);q['shared_fx_symbols']=sorted(shared_fx)
    native=work/'native/strict_shadow/v4_exact_source/forward'
    new=shared_inputs.publish(native,day,v,frames,cash,desc,dt.datetime.now(dt.timezone.utc).isoformat())
    st=dict(st,shared_input=new,native_reference_sha256=desc['sha256'],native_snapshot=True)
    save(native/'latest_status.json',st)
    save(work/'hub/datahub_shadow/pairs/quarantine.json',q)
    save(output/'equity_cohort/native_audit.json',{'session':day,'native_received':received,'required':len(ref),'native_archive_sha256':new['sha256'],'reference_sha256':desc['sha256'],'reference_fallback_symbols':sorted(bad),'shared_fx_symbols':sorted(shared_fx),'issuer_controls':sorted(evidence),'quarantine':q,'same_vendor_yahoo':True,'full_independent_parity':False,'financial_execution_authorized':False,'real_money_orders':0})
    print(json.dumps({'session':day,'native_received':received,'required':len(ref),'quarantine':sorted(bad)}))
if __name__=='__main__':main(sys.argv[1],sys.argv[2],sys.argv[3] if len(sys.argv)>3 else None)
