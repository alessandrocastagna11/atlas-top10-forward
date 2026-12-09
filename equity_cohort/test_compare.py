import tempfile,unittest
from pathlib import Path
from compare import expected_flex_difference
from runner import digest,save

class Comparison(unittest.TestCase):
    def test_only_verified_estimated_entry_is_expected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);a=p/'alpha_v2_dec08'
            mode='PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE'
            e={'action':'BUY','execution_mode':mode,'session':'2026-12-09','quote_session':'2026-12-08','executed_at_utc':'2026-12-09T13:18:00+00:00'}
            x={'session':'2026-12-09','kernel':{'orders':1},'real_money_orders':0,'events':[e]}
            y={'session':None,'kernel':{'orders':0,'cash':10000,'q':[]},'real_money_orders':0,'events':[],'equity':{}}
            aenv={'state':x,'state_sha256':digest(x)};benv={'state':y,'state_sha256':digest(y)}
            r={'execution_mode':mode,'state_sha256':digest(x),'strict_execution_parity':False,'real_money_orders':0,'decision_session':'2026-12-08','quote_session':'2026-12-08','execution_session':'2026-12-09','approximate_orders':1,'executed_at_utc':e['executed_at_utc']}
            save(a/'flex_receipts/2026-12-09.json',r)
            save(a/'latest.json',{'execution_mode':mode,'state_sha256':digest(x)})
            outcome={'status':'DEFERRED_ENGINE_ONLY','reason':'ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF','last_verified_ledger_unchanged':True,'requested_session':'2026-12-08'}
            outcomes={'alpha_v2':outcome}
            self.assertTrue(expected_flex_difference(p,p,aenv,benv,outcomes))
            outcome['reason']='ALPHA_FORWARD_NOT_READY: WAITING_CURRENT_SIGNAL'
            self.assertFalse(expected_flex_difference(p,p,aenv,benv,outcomes))
            outcome['reason']='ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF'
            r['approximate_orders']=2
            save(a/'flex_receipts/2026-12-09.json',r)
            self.assertFalse(expected_flex_difference(p,p,aenv,benv,outcomes))
            r['approximate_orders']=1
            save(a/'flex_receipts/2026-12-09.json',r)
            y['kernel']['cash']=9999
            benv['state_sha256']=digest(y)
            self.assertFalse(expected_flex_difference(p,p,aenv,benv,outcomes))
