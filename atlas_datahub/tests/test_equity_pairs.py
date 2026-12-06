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

class RecurringIssuerGuardTests(unittest.TestCase):
    def test_issuer_reconciliation_keeps_raw_evidence_and_unreviewed_mismatch(self):
        import pandas as pd
        from atlas_datahub.equity_pairs import qualify_native_frames
        from atlas_datahub.equity_parity import NUMERIC,compare_history
        from atlas_datahub.issuer_dividends import EVENTS
        cur,events=EVENTS['UBSG.SW']
        a=pd.DataFrame([[1.,1.,1.,1.,e[1]*.85262] for e in events],columns=NUMERIC,index=pd.to_datetime([e[0] for e in events]))
        a['quote_currency']=cur;a['quote_unit_scale']=1.
        b=a.copy();b['dividend']*=1.00055124
        c=a.copy();c['dividend']*=1.1
        ref={'UBSG.SW':a,'UNREVIEWED':a}
        native={'UBSG.SW':b,'UNREVIEWED':c}
        audit={s:compare_history(ref[s],native[s]) for s in ref}
        corrected,evidence,violations=qualify_native_frames(ref,native,audit,'2026-12-07')
        self.assertEqual(evidence['UBSG.SW']['canonical_dividend_audit']['different_cells'],0)
        self.assertGreater(evidence['UBSG.SW']['raw_dividend_audit']['different_cells'],0)
        self.assertEqual([x['symbol'] for x in violations],['UNREVIEWED'])
        self.assertEqual(b['dividend'].tolist(),native['UBSG.SW']['dividend'].tolist())
        self.assertNotEqual(b['dividend'].tolist(),corrected['UBSG.SW']['dividend'].tolist())
