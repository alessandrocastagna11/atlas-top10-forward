"""One-time pre-open recovery of the original T9 cash-only account.
Never creates an order or changes the financial kernel/ledger.
"""
import datetime as dt, json, os, shutil, subprocess, time
from pathlib import Path
import pandas as pd
import exact_candidate_account as a

root=Path.cwd()
seed=root/'candidate'
ref=root/'reference'
output=root/'output'
out=output/'equivalence_audit/confidence_forward'
source=ref/'strict_shadow/v4_exact_source/forward'
path=out/'proofs/2026-12-04.json'
ledger_path=out/'ledger.json'
expected_code='07796266887140709d5f76362255fcdfa5252f3d'
expected_ref='cbeb973a0d45dfc35d523e45602c87c45266d56a'
expected_ledger='0010763c766643ccdb7a2a59f741055a2c10378be24c4318c36b6d02e3f9a8e4'
expected_old_source='26e0f43d1d4183b1046b756cd60d6928b77f7197f2a6843dc56f8e5a4b94571c'
expected_new_source='a0e7a048d5c8bfdbd9c004c235aa81a4ce78883464723083fad2561207d07e7e'
def require(v,why):
    if not v:raise RuntimeError(why)
def git(*args):
    return subprocess.check_output(['git','-C',str(output),*args],text=True).strip()

now=dt.datetime.now(a.UTC)
require(a.code_revision(seed)==expected_code and a.code_revision(ref)==expected_ref,'PINNED_CHECKOUT_MISMATCH')
route=a.read(source/'active_execution.json')
require(route['active_financial_engine']=='T9_ORIGINAL_PROSPECTIVE' and route['pinned_execution_code']==expected_code and route['real_money_authorized'] is False,'ROUTE_CHANGED')
require(a.current_session(now)=='2026-12-04','NO_RETROSPECTIVE_RESEAL')
old_bytes=path.read_bytes()
old=a.read(path)
env=a.read(ledger_path)
ledger_bytes=ledger_path.read_bytes()
L=env['ledger']
require(env['ledger_sha256']==expected_ledger==a.digest(a.canonical(L)),'LEDGER_CHANGED')
require(L['session']=='2026-12-04' and not L['orders'] and not L['positions'] and not L['tax_ledger'] and L['cash_eur']==L['nav_net_eur']==10000.,'NON_EMPTY_BASELINE')
require(old['source_sha256']==expected_old_source and old['code_commit']==expected_code and old['decision_session']=='2026-12-04' and old['execution_session']=='2026-12-07','OLD_PROOF_CHANGED')
require(old['prior_orders_sha256']==a.position_fingerprint([],'2026-12-04'),'OLD_PROOF_ORDERS_MISMATCH')
require(all(now<dt.datetime.fromisoformat(x['cutoff_utc']) for x in old['per_symbol'].values()),'OLD_CUTOFF_PASSED')
status=a.read(source/'latest_status.json')
desc=status['shared_input']
producer=a.read(source/'preopen/2026-12-04.json')
require(desc['sha256']==expected_new_source and desc['decision_session']=='2026-12-04' and status['shared_input_status']=='PUBLISHED_LOSSLESS','INPUT_CHANGED')
require(status['next_preopen']['status']=='ATTESTED_CORRECTION_BEFORE_OPEN' and status['next_preopen']['decision_model_sha256']==producer['decision_model_sha256'] and producer['original_proof_archived'] is True and producer['revision_reason']=='CORRECTED_CAUSAL_ROSTER_AND_INITIAL_ALPHA','UNAPPROVED_PRODUCER_CORRECTION')
prior_producer=source/'preopen'/producer['superseded_archive']
require(prior_producer.is_file() and a.read(prior_producer)['decision_model_sha256']==producer['supersedes_sha256'],'PRODUCER_SUPERSESSION_CHAIN_MISSING')
producer_time=dt.datetime.fromisoformat(producer['produced_at_utc'])
require(producer_time<now and producer['execution_session']=='2026-12-07','PRODUCER_TIME_INVALID')
require(all(producer_time<dt.datetime.fromisoformat(x['first_candidate_cutoff_utc']) for x in producer['per_symbol_exchange_plan'].values()),'PRODUCER_CORRECTION_AFTER_CUTOFF')
baseline=a.read(seed/'strict_shadow/v4_exact_source/forward/state.json')
require(a.digest(a.canonical(baseline))==env['origin']['state_sha256'],'SEED_MISMATCH')
v,frames,cash=a.shared_inputs.load(source,desc,'2026-12-04',desc['roster_sha256'])
m,meta=a.lm.build_model(v,dt.date(2026,12,4),frames,shared_cash_rate=cash)
weekly=a.lm.v1._weekly_execution_map(m.features.close_eur.index,pd.Timestamp('2026-11-10'))
r=a.calculate(m,'2026-12-04',10000.,minimum=600,seed=True,prior_count=sum(d<=pd.Timestamp('2026-12-04') for d in weekly))
rows=a.rl.serialize(r)
require(not rows,'BASELINE_GENERATED_TRADES')
new=a.seal(m,meta,'2026-12-04',rows,dt.datetime.now(a.UTC),expected_code,expected_new_source)
require(new['execution_session']==old['execution_session'] and new['per_symbol']==old['per_symbol'],'EXECUTION_SYMBOLS_OR_CALENDAR_CHANGED')
require(new['prior_orders_sha256']==old['prior_orders_sha256'],'ORDERS_CHANGED')
require(new['decision_input_sha256']!=old['decision_input_sha256'],'NO_INPUT_REVISION')
archive=out/'proofs/superseded'/('2026-12-04_'+a.digest(old_bytes)+'.json')
require(not archive.exists(),'ALREADY_ARCHIVED')
archive.parent.mkdir(parents=True,exist_ok=True)
archive.write_bytes(old_bytes)
new.update(supersedes_proof_sha256=a.digest(old_bytes),supersedes_source_sha256=expected_old_source,
    revision_reason=producer['revision_reason'],producer_commit=expected_ref,
    producer_attestation_sha256=a.digest((source/'preopen/2026-12-04.json').read_bytes()))
a.save(path,new)
git('config','user.name','Atlas T9 Controlled Recovery')
git('config','user.email','atlas-t9-recovery@users.noreply.github.com')
git('add','--',str(path.relative_to(output)),str(archive.relative_to(output)))
created=dt.datetime.fromisoformat(new['recorded_at_utc'])
# Git committer timestamps have second precision; do not backdate the proof.
time.sleep(max(0.,created.timestamp()+1.-time.time()))
git('commit','-m','Archive superseded pre-open proof and attest corrected causal inputs before cutoff')
a.verify_proof(new,a.publication(path),m,rows,'2026-12-04','2026-12-07',expected_code)
# Invoke the unchanged authoritative runner on the new proof. Cash/ledger
# must remain byte-identical; only latest status may change.
a.run(seed,ref,out)
require(ledger_path.read_bytes()==ledger_bytes,'LEDGER_BYTES_CHANGED')
latest=a.read(out/'latest.json')
require(latest['status']=='BASELINE_VERIFIED' and latest['proof_status']=='PUBLISHED_VERIFIED' and latest['orders']==latest['new_orders']==0,'RECOVERY_NOT_VERIFIED')
git('add','--',str((out/'latest.json').relative_to(output)))
git('commit','-m','Record verified T9 baseline after controlled pre-open input correction')
require(all(dt.datetime.now(a.UTC)<dt.datetime.fromisoformat(x['cutoff_utc']) for x in new['per_symbol'].values()),'PUSH_AFTER_CUTOFF')
require(os.environ.get('GITHUB_REF')=='refs/heads/research/atlas-dec07-t9-proof-stabilization','UNAUTHORIZED_WORKFLOW_REF')
# Non-force push: concurrent changes must block rather than overwrite.
print(git('push','origin','HEAD:refs/heads/research/atlas-live-backtest-equivalence'))
print(json.dumps({'status':'PREOPEN_RECOVERY_PUBLISHED','ledger_sha256':expected_ledger,'orders':0,'old_proof_archive':str(archive.relative_to(output)),'source_sha256':expected_new_source}))
