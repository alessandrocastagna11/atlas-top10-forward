"""Read-only operational audit of the actual seven active financial routes."""
from __future__ import annotations
import datetime as dt,hashlib,json,math,subprocess
from pathlib import Path
BASE='2026-12-07'
START='2026-12-08'
FOLDERS={'confidence70':'t9','top5_mom10':'top5','alpha_v2':'alpha','hybrid_v66':'structural','ensemble40':'structural','robust':'structural','etf_pac':'pac'}
def read(p):return json.loads(p.read_text())
def blob(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def commit(p):return subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],text=True).strip()
def state_summary(name,env,report):
    s=env.get('ledger',env.get('state',env))
    if name=='alpha_v2':
        k=s['kernel'];return dict(session=s['session'],cash_eur=k['cash'],nav_eur=s['nav_net_eur'],positions=sum(v>0 for v in k['q']),orders=k['orders'],pending=0,cohort=s['origin']['new_cohort'],first_execution_verified=bool(s['equity']))
    if name=='etf_pac':
        return dict(session=s['last_session'],cash_eur=s['core']['cash']+s['sat']['cash']+s['def_cash'],nav_eur=s['last_nav'],positions=sum(v>0 for v in (s['core']['units'],s['sat']['units'],s['def_units'])),orders=env['origin']['archived_order_count']+len(s['orders']),pending=None,contributed_eur=s['contributions'],first_execution_verified=bool(env['nav']))
    if name=='top5_mom10':
        return dict(session=s.get('valuation_session'),cash_eur=s['cash_eur'],nav_eur=s.get('nav_net_liquidation_eur',s.get('nav_eur')),positions=len(s['positions']),orders=len(s['orders']),pending=None,first_execution_verified=bool(s['orders']))
    return dict(session=s['session'],cash_eur=s['cash_eur'],nav_eur=s['nav_net_eur'],positions=len(s['positions']),orders=len(s['orders']),pending=None,first_execution_verified=s['session']>'2026-12-04')
def audit(root,manifest):
    if manifest['real_money_authorized'] is not False or set(manifest['routes'])!=set(FOLDERS):raise ValueError('ROUTE_CATALOG_INVALID')
    result={};blockers=[]
    for name,r in manifest['routes'].items():
        folder=root/FOLDERS[name];lp=folder/r['ledger'];rp=folder/r['report'];env=read(lp);report=read(rp)
        if report.get('real_money_orders',report.get('real_broker_orders',0))!=0:raise ValueError('REAL_ORDERS_PRESENT')
        s=state_summary(name,env,report);s.update(route=r['route'],branch=r['branch'],commit=commit(folder),ledger_sha256=blob(lp),report_sha256=blob(rp),status=report['status'],proof_status=report.get('proof_status'))
        if not math.isfinite(s['nav_eur']) or s['nav_eur']<=0:raise ValueError('INVALID_NAV')
        if str(report.get('status','')).startswith('BLOCKED'):blockers.append(name+'_FINANCIAL_ROUTE_BLOCKED')
        if name=='alpha_v2':
            if s['cohort']!=START or s['orders'] or s['positions'] or s['cash_eur']!=10000:raise ValueError('FRESH_ALPHA_NOT_EMPTY')
            if s['session']!=BASE or s['proof_status']!='PUBLISHED_VERIFIED':blockers.append('ALPHA_DEC07_SIGNAL_AND_PROOF_NOT_PUBLISHED')
        elif name=='etf_pac':
            if report.get('authoritative') is not True or report.get('rf',{}).get('daily_rate')!=0:raise ValueError('PAC_ROUTE_OR_RATE_MISMATCH')
            if not s['first_execution_verified']:blockers.append('PAC_FIRST_REAL_SESSION_PENDING')
        result[name]=s
    # Keep prior cycle records untouched. The other five fresh adapters must
    # be initialized and qualified before a common release is permitted.
    for name in FOLDERS:
        if name not in ('alpha_v2','etf_pac'):
            if result[name]['session']!=BASE:blockers.append(name+'_DEC07_CLOSE_PENDING')
            blockers.append(name+'_FRESH_COHORT_ADAPTER_NOT_QUALIFIED')
    q=read(root/'hub/datahub_shadow/pairs/confidence70_t9/active_status.json')
    if q['session']!=BASE or q['status'].startswith('BLOCKED'):blockers.append('T9_NATIVE_DEC07_SESSION_PENDING')
    return {'schema':1,'status':'BLOCKED_COMMON_COHORT' if blockers else 'READY_FOR_EXPLICIT_COMMON_RELEASE',
       'requested_start':START,'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
       'routes':result,'migration_routes_installed':len(result),'common_cohort_released':False,
       'blockers':blockers,'pac_reset':False,'real_money_orders':0,'full_historical_parity_certified':False}
def main():
    root=Path.cwd();manifest=read(root/'control/atlas_operational/active_paper_routes.json')
    q=audit(root,manifest);Path('active_route_audit.json').write_text(json.dumps(q,indent=2,allow_nan=False))
    print(json.dumps(q,allow_nan=False))
if __name__=='__main__':main()
