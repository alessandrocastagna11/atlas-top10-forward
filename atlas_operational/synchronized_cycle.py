"""Read-only synchronized PAPER migration gate. No trading/reset side effects.

A new cohort is a new virtual account, never an erasure of the old one.
The target date is a common capital epoch, not forced identical trade dates.
The previous cycle must finish and the exact migration receipts must be
verified before a separate atomic route switch is permitted.
"""
from __future__ import annotations
import datetime as dt, hashlib,json,math,subprocess
from pathlib import Path
UTC=dt.timezone.utc
START='2026-12-08'
BASE='2026-12-07'
CAPITAL=10000.
SPECS={
 'confidence70':('t9','equivalence_audit/confidence_forward/ledger.json','equivalence_audit/confidence_forward/latest.json'),
 'top5_mom10':('top5','challenger_top5/state.json','challenger_top5/latest_status.json'),
 'alpha_v2':('alpha','alpha_v2_live/state.json','alpha_v2_live/latest.json'),
 'hybrid_v66':('hybrid','hybrid_v66/ledger/state.json','hybrid_v66/ledger/latest.json'),
 'ensemble40':('structural','structural_live/ledger/ensemble40/state.json','structural_live/ledger/ensemble40/latest.json'),
 'robust':('structural','structural_live/ledger/robust/state.json','structural_live/ledger/robust/latest.json'),
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def commit(p):return subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
def plan(now,reports,archives,*,pac,quality,route,receipts=None):
    if now.utcoffset() is None:raise ValueError('NAIVE_CLOCK')
    if set(reports)!=set(SPECS) or set(archives)!=set(SPECS):raise ValueError('EXACT_SIX_EQUITY_ENGINES_REQUIRED')
    blockers=[];engines={};receipts=receipts or {}
    def need(ok,reason):
        if not ok:blockers.append(reason)
    need(route.get('active_financial_engine')=='T9_ORIGINAL_PROSPECTIVE' and route.get('real_money_authorized') is False,'T9_ROUTE_NOT_VERIFIED')
    need(quality.get('session')==BASE and quality.get('status')=='T9_INDEPENDENT_SHADOW_VALIDATED' and not quality.get('violations'),'DATAHUB_T9_CURRENT_INDEPENDENT_GATE_NOT_PASSED')
    need(pac.get('authoritative') is True and pac.get('live_full_parity_certified') is True,'PAC_MIGRATION_NOT_CERTIFIED')
    for name in SPECS:
        r=reports[name];a=archives[name]
        # An application status or passing test is not a migration receipt.
        receipt=receipts.get(name) or {}
        qualified=(receipt.get('engine')==name and receipt.get('financial_core_parity_verified') is True
             and receipt.get('prospective_adapter_verified') is True
             and receipt.get('ledger_sha256')==a['state_sha256']
             and receipt.get('source_commit')==a['commit']
             and receipt.get('closed_session')==BASE
             and receipt.get('real_money_authorized') is False)
        need(qualified,name.upper()+'_MIGRATION_RECEIPT_MISSING_OR_INCOMPLETE')
        need(a['session']==BASE,name.upper()+'_PREVIOUS_CYCLE_NOT_CLOSED')
        need(a['pending_count']==0,name.upper()+'_PREEXISTING_PLANS_NOT_RECONCILED')
        if a['real_money_orders']!=0:raise ValueError('NON_PAPER_ACCOUNT')
        engines[name]={'prior_checkpoint':a,'migration_receipt_verified':qualified,
          'proposed_new_account':{'initial_cash_eur':CAPITAL,'cash_eur':CAPITAL,'positions':[],
              'orders':[],'tax_ledger':[],'first_accounting_session':START,
              'first_execution_policy':'ORIGINAL_STRATEGY_CADENCE_AND_PROSPECTIVE_PROOF',
              'real_money_authorized':False,'activated':False}}
    # Deadline is a scheduling constraint, not permission to backdate.
    # Actual local openings vary; no assertion that all venues open at 00 UTC.
    if now.date()>dt.date.fromisoformat(START):blockers.append('TARGET_DATE_MISSED_RESCHEDULE_ALL_TOGETHER')
    return {'schema':1,'mode':'PAPER_COHORT_PREPARATION_ONLY','status':'BLOCKED' if blockers else 'READY_FOR_EXPLICIT_ATOMIC_ROUTE_SWITCH',
         'requested_start':START,'previous_cycle_last_session':BASE,'checked_at_utc':now.isoformat(),
         'capital_per_engine_eur':CAPITAL,'equity_engines':engines,'blockers':blockers,
         'pac_reset':False,'real_money_orders':0,'automatic_reset_authorized':False,
         'activation_performed':False,'formal_30_session_window_started':False,
         'note':'Checkpoint commits are not final archives. A subsequent explicit release must bind all qualified final ledger hashes and switch every route together. No forced simultaneous buys.'}
def read_inputs(root):
    reports={};archives={}
    for name,(folder,statepath,reportpath) in SPECS.items():
        d=root/folder;sp=d/statepath;r=load(d/reportpath);state=load(sp)
        s=state.get('ledger',state)
        session=s.get('session') or s.get('valuation_session') or s.get('last_valuation_session') or r.get('session') or r.get('portfolio',{}).get('valuation_session')
        pending=s.get('pending')
        # Top5 signals can be sealed but not yet used; count a current plan.
        if name=='top5_mom10':
            candidate=r.get('candidate_execution_session') or r.get('next_execution_session')
            if candidate and candidate>str(session):pending=[candidate]
        elif name=='confidence70':
            if r.get('next_session') and r.get('proof_status')=='PUBLISHED_VERIFIED' and r['next_session']>str(session):pending=[r['next_session']]
        n=len(pending) if isinstance(pending,(list,tuple)) else (len(pending) if name=='alpha_v2' and isinstance(pending,dict) else int(bool(pending)))
        money=r.get('real_money_orders',r.get('portfolio',{}).get('real_money_orders',0))
        if s.get('real_money_authorized') is True:raise ValueError('REAL_MONEY_AUTHORIZATION_PRESENT')
        reports[name]=r;archives[name]={'commit':commit(d),'state_sha256':sha(sp),'report_sha256':sha(d/reportpath),
           'state_path':statepath,'session':session,'pending_count':n,'orders':len(s.get('orders',[])),
           'real_money_orders':money}
    return reports,archives
def main():
    root=Path.cwd()
    reports,archives=read_inputs(root)
    pac=load(root/'pac/atlas_etf_pac/exact_forward/latest.json')
    route=load(root/'reference/strict_shadow/v4_exact_source/forward/active_execution.json')
    q=root/'hub/datahub_shadow/pairs/confidence70_t9/data_quality.json'
    blocked=root/'hub/datahub_shadow/pairs/confidence70_t9/blocked.json'
    quality=load(q) if q.exists() else load(blocked) if blocked.exists() else {}
    # A separate release evidence checkout is required; receipts cannot
    # claim their own containing Git commit as the archived source.
    receipts_path=root/'work/atlas_operational/cohort_release_receipts.json'
    receipts=load(receipts_path) if receipts_path.exists() else {}
    result=plan(dt.datetime.now(UTC),reports,archives,pac=pac,quality=quality,route=route,receipts=receipts)
    Path('cohort_gate.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({'status':result['status'],'blockers':result['blockers'],'requested_start':START,
                      'accounts':len(result['equity_engines']),'activation_performed':False}))
if __name__=='__main__':main()
