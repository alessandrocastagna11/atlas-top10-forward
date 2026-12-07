import copy,unittest,sys
from pathlib import Path
from structural_exact_runner import cash_seed,canonical,digest
class SeedGuard(unittest.TestCase):
    def source(self):
        return {'real_money_authorized':False,'holdings':{},'orders':[],'pending':{'kind':'full','proposal':{'decision_session':'2026-12-02'}},
                'cash_eur':10000.,'last_nav_eur':10000.,'last_valuation_session':'2026-12-04','equity_points':[]}
    def test_candidate_cash_seed_preserves_unexecuted_proxy_proposal(self):
        a=self.source();before=digest(canonical(a))
        s,c=cash_seed(a)
        self.assertEqual(c,10000.);self.assertIsNone(s['pending'])
        self.assertEqual(digest(canonical(a)),before)
        self.assertTrue(a['pending'])
    def test_nonempty_and_mismatch_fail(self):
        for key,value in [('orders',[{}]),('holdings',{'A':{}}),('real_money_authorized',True),('last_nav_eur',9999.)]:
            a=self.source();a[key]=value
            with self.assertRaises(ValueError):cash_seed(a)
