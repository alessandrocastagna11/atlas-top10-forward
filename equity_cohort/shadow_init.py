"""Initialize independent shadow account identities without changing capital."""
from pathlib import Path
import sys
from runner import read,save,digest,FIVE,ALL,need,START
def main(root):
    root=Path(root);d=root/'equity_cohort'
    if (d/'shadow_initialized.json').exists():return
    need(not (d/'release.json').exists(),'SHADOW_INIT_AFTER_RELEASE')
    m=read(d/'shadow_manifest.json')
    for n in FIVE:
        path=d/n/'ledger.json';e=read(path);s=e['ledger']
        need(s['session'] is None and s['cash_eur']==10000 and not s['orders'] and not s['positions'],'NOT_FRESH_SHADOW')
        e['origin']={'cohort':START,'engine':n,'initial_cash_eur':10000.,'mode':'INDEPENDENT_NATIVE_SHADOW','prior_shadow':m['archives'].get(n)}
        save(path,e)
        p=d/n/'latest.json';r=read(p);r['authoritative']=False;r['input_mode']='NATIVE_SHADOW_WAITING_ACQUISITION';save(p,r)
    path=root/'alpha_v2_dec08/ledger.json';e=read(path);s=e['state']
    need(s['session'] is None and s['kernel']['cash']==10000. and not s['kernel']['orders'],'NOT_FRESH_ALPHA_SHADOW')
    s['origin']['shadow_mode']='INDEPENDENT_NATIVE_SHADOW'
    e['state_sha256']=digest(s);save(path,e)
    p=root/'alpha_v2_dec08/latest.json';r=read(p);r['authoritative']=False;r['state_sha256']=e['state_sha256'];r['input_mode']='NATIVE_SHADOW_WAITING_ACQUISITION';save(p,r)
    save(d/'shadow_initialized.json',{'cohort_start':START,'engine_count':len(ALL),'cash_total_eur':60000,'real_money_orders':0,'authoritative':False})
if __name__=='__main__':main(sys.argv[1])
