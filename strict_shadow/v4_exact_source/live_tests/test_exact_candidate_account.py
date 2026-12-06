import datetime as dt,unittest
from unittest.mock import patch
from exact_candidate_account import verify_proof,ledger_prefix
class CandidateAccountTests(unittest.TestCase):
    def test_publication_not_backdated(self):
        p={'decision_session':'2026-12-04','execution_session':'2026-12-07','code_commit':'a',
            'market_data_first_observed_before_open':True,'recorded_at_utc':'2026-12-06T22:00:00+00:00',
            'decision_input_sha256':'i','prior_orders_sha256':'o','per_symbol':{'A':{'cutoff_utc':'2026-12-07T14:00:00+00:00'}}}
        with patch('exact_candidate_account.input_fingerprint',return_value='i'),patch('exact_candidate_account.position_fingerprint',return_value='o'):
            self.assertTrue(verify_proof(p,dt.datetime.fromisoformat('2026-12-06T22:10:00+00:00'),None,[],'2026-12-04','2026-12-07','a'))
            with self.assertRaisesRegex(ValueError,'LATE'):
                verify_proof(p,dt.datetime.fromisoformat('2026-12-07T14:00:00+00:00'),None,[],'2026-12-04','2026-12-07','a')
            with self.assertRaises(ValueError):
                verify_proof(p,dt.datetime.fromisoformat('2026-12-06T21:59:00+00:00'),None,[],'2026-12-04','2026-12-07','a')
    def test_prefix_rejects_revisions(self):
        a={'orders':[{'id':1}],'tax_ledger':[{'tax':2}],'equity_history':{'2026-12-04':10000}}
        ledger_prefix(a,{**a,'orders':a['orders']+[{'id':2}]})
        with self.assertRaises(ValueError):ledger_prefix(a,{**a,'tax_ledger':[]})
        with self.assertRaises(ValueError):ledger_prefix(a,{**a,'equity_history':{'2026-12-04':10001}})
