import unittest
from atlas_datahub.equity_pairs import guard_session,preserve_equity,verify_prefix,envelope,exceeds_bound
class EquityPairTests(unittest.TestCase):
    def test_decimal_boundary_not_false_positive(self):
        self.assertFalse(exceeds_bound(0.0001500000000000945,0.00015))
        self.assertTrue(exceeds_bound(0.00015001,0.00015))
    def test_no_late_seed_or_missed_session(self):
        guard_session('2026-12-04','2026-12-07','2026-12-04',True)
        with self.assertRaises(ValueError):guard_session('2026-12-04','2026-12-08','2026-12-04',True)
        with self.assertRaises(ValueError):guard_session('2026-12-04','2026-12-07','2026-12-04',False)
    def test_equity_and_order_prefix(self):
        old={'orders':[{'id':1}],'cash_eur':100}
        verify_prefix(old,{'orders':[{'id':1},{'id':2}],'cash_eur':50})
        with self.assertRaises(ValueError):verify_prefix(old,{'orders':[{'id':2}],'cash_eur':50})
        self.assertEqual(preserve_equity({'2026-12-04':100},{'2026-12-04':100.00000001,'2026-12-07':99})['2026-12-04'],100)
        with self.assertRaises(ValueError):preserve_equity({'2026-12-04':100},{'2026-12-04':101})
    def test_envelope_hash_separates_state_and_proofs(self):
        a=envelope({'commit':'a'},'b',{'orders':[]},{'2026-12-04':{'preopen_eligible':False}})
        b=envelope({'commit':'a'},'b',{'orders':[]},{'2026-12-04':{'preopen_eligible':True}})
        self.assertEqual(a['state_sha256'],b['state_sha256'])
        self.assertNotEqual(a['proofs_sha256'],b['proofs_sha256'])
