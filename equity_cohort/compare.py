"""Compare only matching financial sessions; never treat stale NAV as new."""
import json,sys
from pathlib import Path
from runner import read,save,ALL,digest
def expected_flex_difference(primary,shadow,a,b,outcomes):
    """Only a proved primary estimated entry vs empty STRICT shadow cutoff."""
    try:
        alpha=outcomes['alpha_v2']
        if (alpha.get('status')!='DEFERRED_ENGINE_ONLY' or
            alpha.get('reason')!='ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF' or
            alpha.get('last_verified_ledger_unchanged') is not True):
            return False
        x,y=a['state'],b['state']
        if a['state_sha256']!=digest(x) or b['state_sha256']!=digest(y):
            return False
        if not (x['real_money_orders']==y['real_money_orders']==0 and
                y['session'] is None and y['kernel']['orders']==0 and
                y['kernel']['cash']==10000 and not any(y['kernel']['q']) and
                not y['events'] and not y['equity']):
            return False
        r=read(primary/'alpha_v2_dec08/flex_receipts'/(x['session']+'.json'))
        p=read(primary/'alpha_v2_dec08/latest.json')
        trades=[e for e in x['events'] if e.get('action') in ('BUY','SELL')]
        mode='PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE'
        return (r['execution_mode']==mode==p['execution_mode'] and
                r['state_sha256']==a['state_sha256']==p['state_sha256'] and
                r['strict_execution_parity'] is False and
                r['real_money_orders']==0 and
                r['decision_session']==alpha['requested_session']==r['quote_session'] and
                r['execution_session']==x['session'] and
                r['approximate_orders']==len(trades)==x['kernel']['orders']>0 and
                all(e['execution_mode']==mode and e['action']=='BUY' and
                    e['session']==x['session'] and
                    e['quote_session']==r['quote_session'] and
                    e['executed_at_utc']==r['executed_at_utc'] for e in trades))
    except (OSError,ValueError,TypeError,KeyError):
        return False

def main(primary,shadow):
    primary=Path(primary);shadow=Path(shadow);rows={}
    outcomes=read(shadow/'equity_cohort/status.json').get('engine_outcomes',{})
    for n in ALL:
        p='alpha_v2_dec08' if n=='alpha_v2' else 'equity_cohort/'+n
        a=read(primary/p/'ledger.json');b=read(shadow/p/'ledger.json')
        if n=='alpha_v2':
            x,y=a['state'],b['state'];xn,yn=x['nav_net_eur'],y['nav_net_eur'];xo,yo=x['kernel']['orders'],y['kernel']['orders']
        else:
            x,y=a['ledger'],b['ledger'];xn,yn=x['nav_net_eur'],y['nav_net_eur'];xo,yo=len(x['orders']),len(y['orders'])
        aligned=x['session']==y['session']
        flex_difference=n=='alpha_v2' and expected_flex_difference(primary,shadow,a,b,outcomes)
        rows[n]={'primary_session':x['session'],'shadow_session':y['session'],'primary_nav_eur':xn,'shadow_nav_eur':yn,
                 'nav_delta_eur':yn-xn if aligned else None,'primary_orders':xo,'shadow_orders':yo,
                 'status':'EXPECTED_FLEX_VS_STRICT_CUTOFF' if flex_difference else 'CASH_BASELINE_ALIGNED' if aligned and x['session'] is None else 'MATCHED_SESSION' if aligned else 'WAITING_MATCHED_SESSION'}
    qpath=shadow/'equity_cohort/native_audit.json';q=read(qpath) if qpath.exists() else {}
    save(shadow/'equity_cohort/comparison.json',{'cohort_start':'2026-12-08','engines':rows,'native_audit_session':q.get('session'),'fallback_symbols':q.get('reference_fallback_symbols',[]),'expected_flex_divergence':rows['alpha_v2']['status']=='EXPECTED_FLEX_VS_STRICT_CUTOFF','formal_parity_certified':False,'real_money_orders':0})
if __name__=='__main__':main(*sys.argv[1:])
