"""Compare only matching financial sessions; never treat stale NAV as new."""
import json,sys
from pathlib import Path
from runner import read,save,ALL
def main(primary,shadow):
    primary=Path(primary);shadow=Path(shadow);rows={}
    for n in ALL:
        p='alpha_v2_dec08' if n=='alpha_v2' else 'equity_cohort/'+n
        a=read(primary/p/'ledger.json');b=read(shadow/p/'ledger.json')
        if n=='alpha_v2':
            x,y=a['state'],b['state'];xn,yn=x['nav_net_eur'],y['nav_net_eur'];xo,yo=x['kernel']['orders'],y['kernel']['orders']
        else:
            x,y=a['ledger'],b['ledger'];xn,yn=x['nav_net_eur'],y['nav_net_eur'];xo,yo=len(x['orders']),len(y['orders'])
        aligned=x['session']==y['session']
        rows[n]={'primary_session':x['session'],'shadow_session':y['session'],'primary_nav_eur':xn,'shadow_nav_eur':yn,
                 'nav_delta_eur':yn-xn if aligned else None,'primary_orders':xo,'shadow_orders':yo,
                 'status':'CASH_BASELINE_ALIGNED' if aligned and x['session'] is None else 'MATCHED_SESSION' if aligned else 'WAITING_MATCHED_SESSION'}
    qpath=shadow/'equity_cohort/native_audit.json';q=read(qpath) if qpath.exists() else {}
    save(shadow/'equity_cohort/comparison.json',{'cohort_start':'2026-12-08','engines':rows,'native_audit_session':q.get('session'),'fallback_symbols':q.get('reference_fallback_symbols',[]),'formal_parity_certified':False,'real_money_orders':0})
if __name__=='__main__':main(*sys.argv[1:])
