"""Read only audit: the active catalog, not obsolete pre-reset routes."""
import datetime as dt,hashlib,json,math,subprocess
from pathlib import Path
def read(p):return json.loads(p.read_text())
def blob(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    root=Path.cwd();catalog=read(root/'control/atlas_operational/active_paper_routes.json')
    assert catalog['real_money_authorized'] is False
    result={}
    for n,r in catalog['routes'].items():
        folder=root/('pac' if n=='etf_pac' else 'cohort')
        p=folder/r['ledger'];env=read(p);s=env.get('ledger',env.get('state',env));report=read(folder/r['report'])
        if n=='alpha_v2':
            k=s['kernel'];nav=s['nav_net_eur'];cash=k['cash'];orders=k['orders'];positions=sum(x>0 for x in k['q']);session=s['session']
        elif n=='etf_pac':
            nav=s['last_nav'];cash=s['core']['cash']+s['sat']['cash']+s['def_cash'];orders=env['origin']['archived_order_count']+len(s['orders']);positions=sum(x>0 for x in (s['core']['units'],s['sat']['units'],s['def_units']));session=s['last_session']
            assert report['real_broker_orders']==0 and report['authoritative'] and (report.get('rf') or {}).get('daily_rate',0)==0
        else:
            nav=s['nav_net_eur'];cash=s['cash_eur'];orders=len(s['orders']);positions=len(s['positions']);session=s['session']
            assert report['real_money_orders']==0
        assert math.isfinite(nav) and nav>0
        result[n]={'nav_eur':nav,'cash_eur':cash,'orders':orders,'positions':positions,'session':session,'status':report['status'],'branch':r['branch'],'ledger_sha256':blob(p)}
    d=root/'cohort/equity_cohort';release=d/'release.json'
    status=read(d/'status.json') if (d/'status.json').exists() else {'status':'RESET_CASH_READY_WAITING_SCHEDULER'}
    if not release.exists():
        assert all(v['nav_eur']==10000 and v['cash_eur']==10000 and not v['orders'] and not v['positions'] for k,v in result.items() if k!='etf_pac')
    out={'schema':1,'cohort':'2026-12-08','checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'routes':result,'cohort_status':status,'release_exists':release.exists(),'release_publication_verified':status.get('release_publication_verified',False),'pac_reset':False,'real_money_orders':0}
    Path('active_route_audit.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    print(json.dumps(out,allow_nan=False))
if __name__=='__main__':main()
