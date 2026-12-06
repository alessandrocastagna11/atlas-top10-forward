import unittest
from equivalence_candidate import validate_seed,verify_execution
class ExactCandidateTests(unittest.TestCase):
    def test_cash_migration_requires_clean_state(self):
        a={'real_money_authorized':False,'cash_eur':10000,'last_nav_eur':10000,'holdings':{},'orders':[],'pending':None}
        self.assertEqual(validate_seed(a),10000)
        with self.assertRaises(ValueError):validate_seed({**a,'orders':[{'id':1}]})
        with self.assertRaises(ValueError):validate_seed({**a,'pending':{'id':1}})
        with self.assertRaises(ValueError):validate_seed({**a,'real_money_authorized':True})
    def test_no_retroactive_or_unattested_execution(self):
        row={'decision_date':'2026-12-04','date':'2026-12-07','reason':'target_rebalance'}
        self.assertTrue(verify_execution([row],{'2026-12-04':{'market_data_first_observed_before_open':True,'execution_session':'2026-12-07'}},'2026-12-07','2026-12-07'))
        with self.assertRaises(ValueError):verify_execution([row],{},'2026-12-07','2026-12-07')
        with self.assertRaises(ValueError):verify_execution([row],{},'2026-12-08','2026-12-08')
