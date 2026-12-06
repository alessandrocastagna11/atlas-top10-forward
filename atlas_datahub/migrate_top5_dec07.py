"""One-time independent Top5 SHADOW qualification and migration.
Confidence70's previous-close proxy must not be advanced as T9.
The original native evidence is preserved, issuer corrections are a disclosed
shared corporate-action control, and no existing financial state may change.
"""
import concurrent.futures,datetime as dt,importlib.util,json,sys,subprocess
from pathlib import Path
import pandas as pd
from atlas_datahub.equity_parity import RateGate,history,metadata,compare_history
from atlas_datahub.issuer_dividends import EVENTS,reconcile_for_research
from atlas_datahub.equity_pairs import top5_run,exceeds_bound,TOP5_MIGRATION
from atlas_datahub.store import digest,encode
from atlas_datahub.pac_pair import read,save
root=Path.cwd()
sys.path[:0]=[str(root/'conf_code/strict_shadow/v4_exact_source'),str(root/'conf_code/strict_shadow/live_v4'),str(root/'top5_code/challenger_top5')]
import live_model as lm,run_live as rl,shared_inputs,market_sessions as sessions
spec=importlib.util.spec_from_file_location('atlas_top5_frozen',(root/'top5_code/challenger_top5/run.py').resolve())
top=importlib.util.module_from_spec(spec);spec.loader.exec_module(top)
UTC=dt.timezone.utc
def require(v,why):
    if not v:raise RuntimeError(why)
def git(*args):
    return subprocess.check_output(['git','-C',str(root/'output'),*args],text=True).strip()
out=root/'output/datahub_shadow/pairs'
target='2026-12-04';session=dt.date.fromisoformat(target)
reference=root/'reference/strict_shadow/v4_exact_source/forward'
st=read(reference/'latest_status.json');desc=st['shared_input']
require(desc['decision_session']==target and desc['sha256']=='26e0f43d1d4183b1046b756cd60d6928b77f7197f2a6843dc56f8e5a4b94571c','REFERENCE_NOT_PINNED')
require(st['active_execution']['active_financial_engine']=='T9_ORIGINAL_PROSPECTIVE','T9_ROUTE_MISSING')
d=out/'top5_mom10';old=read(d/'ledger.json')
require(old['state_sha256']==TOP5_MIGRATION['state_sha256'] and old['proofs_sha256']==TOP5_MIGRATION['proofs_sha256'] and not old['state']['orders'],'SHADOW_BASELINE_CHANGED')
require(old['engine_sha256']==TOP5_MIGRATION['old_engine_sha256'],'ENGINE_ALREADY_MIGRATED_OR_CHANGED')
proof=old['proofs'][target]
require(proof['preopen_eligible'] and all(dt.datetime.now(UTC)<dt.datetime.fromisoformat(v['utc']) for v in proof['candidate_exchange_opens'].values()),'TOP5_CUTOFF_PASSED')
base=read(out/'baselines.json')['pairs']['top5_mom10']
qual=read(out.parent/'equity_parity/latest.json')
require(qual['engines']['top5_mom10']['status']=='SIGNAL_PARITY_VERIFIED','BASELINE_SIGNAL_UNQUALIFIED')
v,ref,cash=shared_inputs.load(reference,desc,target,desc['roster_sha256'])
frames={};audit={};gate=RateGate()
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    jobs={pool.submit(history,s,session,metadata(f),sessions,gate,str(f.index[-1].date())):s for s,f in ref.items()}
    for future in concurrent.futures.as_completed(jobs):
        s=jobs[future];f,a=future.result();audit[s]=a
        if f is not None:frames[s]=f;a.update(compare_history(ref[s],f))
require(set(frames)==set(ref),'INCOMPLETE_INDEPENDENT_HISTORY')
evidence={};violations=[]
for s,a in audit.items():
    fields=a.get('fields')
    if not fields or any(x['missingness_mismatch'] for x in fields.values()):
        violations.append({'symbol':s,'reason':'HISTORY_SESSION_OR_MISSINGNESS_DIFFERENCE'});continue
    if any(fields[k]['different_cells'] for k in ('raw_close','volume')):
        violations.append({'symbol':s,'reason':'RAW_OR_VOLUME_RECONCILIATION_REQUIRED'});continue
    if any(fields[k]['relative_over_1ppm'] for k in ('adj_close','adj_open')):
        violations.append({'symbol':s,'reason':'ADJUSTED_HISTORY_REVIEW_REQUIRED'});continue
    div=fields['dividend']
    if s in EVENTS:
        try:
            ca,cb,e=reconcile_for_research(s,ref[s],frames[s],observed_date='2026-12-07')
            cc=compare_history(ca,cb)
            require(cc['fields']['dividend']['different_cells']==0,'CANONICAL_DIVIDENDS_DIFFER')
            evidence[s]={'raw_dividend_audit':div,'issuer_evidence':e,'canonical_dividend_audit':cc['fields']['dividend']}
            frames[s]=cb
        except (RuntimeError,ValueError,KeyError) as err:
            violations.append({'symbol':s,'reason':str(err)})
    elif exceeds_bound(div['max_relative_delta'] or 0,0.0003) or exceeds_bound(div['max_abs_delta'] or 0,0.00015):
        violations.append({'symbol':s,'reason':'DIVIDEND_RECONCILIATION_REQUIRED','dividend':div})
report={'mode':'TOP5_SHADOW_MIGRATION_ONLY','session':target,'native_coverage':len(frames),
        'reference_sha256':desc['sha256'],'issuer_evidence':evidence,'violations':violations,
        'confidence70_shadow':'BLOCKED_LEGACY_PROXY_NOT_T9','historical_pit_certified':False,
        'formal_30_session_window_started':False,'real_money_orders':0,'release_authorized':False}
Path('top5-migration-audit.json').write_text(json.dumps(report,indent=2,allow_nan=False))
require(not violations and set(evidence)==set(EVENTS),'DATA_RECONCILIATION_REQUIRED')
sha=digest(encode({'native_hashes':{s:a['source_sha256'] for s,a in audit.items()},'issuer_evidence':evidence}))
r=top5_run(root,d,base,frames,v,cash,session,sha,qual,lm,rl,top)
new=read(d/'ledger.json')
require(new['state']==old['state'] and new['proofs']==old['proofs'] and new['state_sha256']==old['state_sha256'] and new['proofs_sha256']==old['proofs_sha256'],'FINANCIAL_STATE_OR_PROOF_CHANGED')
require(new['engine_sha256']!=old['engine_sha256'] and r['target_match_on_retry'] and r['shadow_new_orders']==0,'MIGRATION_NOT_QUALIFIED')
report.update(status='TOP5_SHADOW_ENGINE_MIGRATED',engine_sha256=new['engine_sha256'],state_sha256=new['state_sha256'],proofs_sha256=new['proofs_sha256'],data_input_sha256=sha,financial_state_changed=False)
r.update(corporate_action_control='ISSUER_CANONICAL_AMOUNTS_SHARED_NOT_INDEPENDENT',migration_input_sha256=sha,financial_state_changed=False,formal_30_session_window_started=False)
save(d/'latest.json',r);save(d/'migration_dec07.json',report)
# Preserve previous global blocked audit and report partial migration explicitly.
summary=read(out/'equity_latest.json')
summary['partial_engine_qualification']={'top5_mom10':report['status'],'confidence70':'BLOCKED_LEGACY_PROXY_NOT_T9','audit_path':'top5_mom10/migration_dec07.json'}
save(out/'equity_latest.json',summary)
require(all(dt.datetime.now(UTC)<dt.datetime.fromisoformat(v['utc']) for v in proof['candidate_exchange_opens'].values()),'TOP5_CUTOFF_PASSED')
git('config','user.name','Atlas Top5 Controlled Shadow Migration')
git('config','user.email','atlas-top5-shadow@users.noreply.github.com')
git('add','--','datahub_shadow/pairs/top5_mom10','datahub_shadow/pairs/equity_latest.json')
git('commit','-m','Qualify and migrate Top5 shadow engine without changing its state or frozen proof')
print(git('push','origin','HEAD:refs/heads/atlas-datahub-shadow-live'))
Path('top5-migration-audit.json').write_text(json.dumps(report,indent=2,allow_nan=False))
print(json.dumps({k:report[k] for k in ('status','native_coverage','state_sha256','proofs_sha256','financial_state_changed')}))
