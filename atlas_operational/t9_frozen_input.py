"""Select the originally published data for a sealed same-session T9 proof.

This wrapper does not change the pinned financial engine. It prevents provider
refreshes from replacing a published same-session decision. New sessions use
the current verified input and the original strict replay checks. No fills are
backdated and no prior ledger or proof is rewritten here.
"""
from __future__ import annotations
import argparse,datetime as dt,json,subprocess,tempfile
from pathlib import Path
import exact_candidate_account as a

FWD=Path('strict_shadow/v4_exact_source/forward')
def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])
def show(root,commit,path):return git(root,'show',f'{commit}:{path.as_posix()}')
def find_snapshot(reference,proof,target):
    # Prefer the explicit producer revision when available; older proofs
    # identify the input archive by its SHA, not by a mutable branch name.
    path=FWD/'latest_status.json'
    commits=[]
    if proof.get('producer_commit'):commits.append(proof['producer_commit'])
    commits.extend(git(reference,'log','-n','80','--format=%H','--',str(path)).decode().splitlines())
    for c in dict.fromkeys(commits):
        try:
            status=json.loads(show(reference,c,path));desc=status.get('shared_input',{})
            if desc.get('sha256')!=proof['source_sha256'] or desc.get('decision_session')!=target:continue
            if status.get('shared_input_status')!='PUBLISHED_LOSSLESS':continue
            raw=show(reference,c,FWD/desc['path'])
            if a.digest(raw)!=desc['sha256'] or len(raw)!=desc['bytes']:continue
            observed=dt.datetime.fromisoformat(desc['recorded_at_utc'])
            if observed>dt.datetime.fromisoformat(proof['recorded_at_utc']):continue
            return c,status,raw
        except (ValueError,KeyError,subprocess.CalledProcessError):continue
    raise ValueError('SEALED_T9_SNAPSHOT_NOT_FOUND')

def prior_verified_status(out,proof,env):
    # Reuse an already verified publication only if the immutable ledger and
    # proof identify precisely the same session, source and code. No new fill
    # is inferred from this read-only same-session checkpoint.
    root=Path(git(out,'rev-parse','--show-toplevel').decode().strip())
    path=(out/'latest.json').relative_to(root)
    commits=git(root,'log','-n','80','--format=%H','--',str(path)).decode().splitlines()
    for c in commits:
        try:
            q=json.loads(show(root,c,path))
            if (q.get('status') in ('BASELINE_VERIFIED','CANDIDATE_ACTIVE')
                and q.get('proof_status')=='PUBLISHED_VERIFIED'
                and q.get('session')==proof['decision_session']
                and q.get('source_sha256')==proof['source_sha256']
                and q.get('code_commit')==proof['code_commit']
                and q.get('ledger_sha256')==env['ledger_sha256']
                and q.get('real_money_orders')==0):
                return q,c
        except (ValueError,KeyError,subprocess.CalledProcessError):continue
    return None,None

def run(seed,reference,out):
    now=dt.datetime.now(a.UTC);target=a.current_session(now)
    current=a.read(reference/FWD/'latest_status.json')
    route=a.read(reference/FWD/'active_execution.json')
    if route['active_financial_engine']!='T9_ORIGINAL_PROSPECTIVE' or route['real_money_authorized'] is not False or route['pinned_execution_code']!=a.code_revision(seed):
        raise ValueError('UNVERIFIED_T9_ROUTE')
    path=out/'proofs'/(target+'.json')
    ledger=out/'ledger.json'
    if not path.exists() or not ledger.exists():
        return a.run(seed,reference,out)
    env=a.read(ledger)
    if env['ledger']['session']!=target:
        return a.run(seed,reference,out)
    proof=a.read(path)
    if proof['decision_session']!=target or proof['code_commit']!=a.code_revision(seed):
        raise ValueError('SEALED_T9_PROOF_IDENTITY_MISMATCH')
    if env['ledger_sha256']!=a.digest(a.canonical(env['ledger'])) or env['origin']['code_commit']!=proof['code_commit']:
        raise ValueError('T9_LEDGER_ORIGIN_INVALID')
    if proof['prior_orders_sha256']!=a.position_fingerprint(env['ledger']['orders'],target):
        raise ValueError('T9_SEALED_ORDER_PREFIX_INVALID')
    created=dt.datetime.fromisoformat(proof['recorded_at_utc']);published=a.publication(path)
    if not proof['per_symbol'] or not (created<=published) or any(published>=dt.datetime.fromisoformat(x['cutoff_utc']) for x in proof['per_symbol'].values()):
        raise ValueError('T9_PROOF_PUBLICATION_INVALID')
    c,status,raw=find_snapshot(reference,proof,target)
    before=ledger.read_bytes();p_before=path.read_bytes()
    latest,verified_commit=prior_verified_status(out,proof,env)
    if latest is None:
        # First verification still uses the original exact numerical engine.
        with tempfile.TemporaryDirectory(prefix='atlas-t9-frozen-') as tmp:
            root=Path(tmp);d=root/FWD;d.mkdir(parents=True)
            a.save(d/'latest_status.json',status)
            p=d/status['shared_input']['path'];p.parent.mkdir(parents=True);p.write_bytes(raw)
            a.run(seed,root,out)
        latest=a.read(out/'latest.json')
        verified_at=latest['checked_at_utc']
        check='EXACT_NUMERICAL_VERIFICATION'
    else:
        verified_at=latest.get('last_numerically_verified_at_utc',latest['checked_at_utc'])
        check='IMMUTABLE_ALREADY_VERIFIED_SAME_SESSION_NO_FINANCIAL_ADVANCE'
    if ledger.read_bytes()!=before or path.read_bytes()!=p_before:
        raise ValueError('SAME_SESSION_T9_LEDGER_OR_PROOF_CHANGED')
    latest.update(input_policy='SEALED_SAME_SESSION_SOURCE_NOT_ROLLING_REFRESH',sealed_producer_commit=c,
                  current_observed_source_sha256=current.get('shared_input',{}).get('sha256'),
                  same_session_check=check,prior_verified_status_commit=verified_commit,
                  last_numerically_verified_at_utc=verified_at,checked_at_utc=now.isoformat(),new_orders=0)
    a.save(out/'latest.json',latest)
    print(json.dumps({'status':'T9_FROZEN_SAME_SESSION_VERIFIED','source_commit':c,'ledger_sha256':env['ledger_sha256'],'check':check,'real_money_orders':0}))

def main():
    p=argparse.ArgumentParser()
    for k in ('seed','reference','out'):p.add_argument('--'+k,type=Path,required=True)
    x=p.parse_args()
    try:run(x.seed.resolve(),x.reference.resolve(),x.out.resolve())
    except Exception as e:
        a.save(x.out/'latest.json',{'status':'BLOCKED','mode':'ORIGINAL_T9_PROSPECTIVE_PAPER_CANDIDATE',
              'reason':str(e)[:250],'real_money_orders':0,'release_authorized':False,
              'checked_at_utc':dt.datetime.now(a.UTC).isoformat()})
        raise
if __name__=='__main__':main()
