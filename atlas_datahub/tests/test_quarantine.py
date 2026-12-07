import unittest
from atlas_datahub.quarantine import registry,dependency_gate,require_unaffected
class QuarantineTests(unittest.TestCase):
    def make(self,vs,previous=None):
        return registry(vs,session='2026-12-04',reference_sha256='abc',received=385,required=385,previous=previous,checked_at='2026-12-07T10:00:00+00:00')
    def test_dividend_only_keeps_unaffected_engine_running(self):
        q=self.make([{'symbol':'BP.L','reason':'DIVIDEND_RECONCILIATION_REQUIRED'}])
        self.assertTrue(dependency_gate(q,targets=['AAPL'])['allowed'])
        self.assertFalse(q['full_data_parity'])
        self.assertFalse(q['instruments']['BP.L']['buy_allowed'])
        self.assertTrue(q['instruments']['BP.L']['raw_valuation_allowed_if_verified'])
    def test_affected_holdings_orders_targets_defer(self):
        q=self.make([{'symbol':'BP.L','reason':'DIVIDEND_RECONCILIATION_REQUIRED'}])
        for k in ('historical_holdings','held','pending','targets','global_inputs'):
            with self.assertRaisesRegex(ValueError,'BP.L'):
                require_unaffected(q,**{k:['G::BP.L']})
    def test_price_or_history_issue_blocks_unverified_ranking(self):
        q=self.make([{'symbol':'BP.L','reason':'RAW_OR_VOLUME_RECONCILIATION_REQUIRED'}])
        self.assertFalse(dependency_gate(q,targets=['AAPL'])['allowed'])
        self.assertFalse(q['instruments']['BP.L']['raw_valuation_allowed_if_verified'])
    def test_release_requires_fresh_complete_audit(self):
        old=self.make([{'symbol':'BP.L','reason':'DIVIDEND_RECONCILIATION_REQUIRED'}])
        new=self.make([],old)
        self.assertEqual(new['released_symbols'],['BP.L'])
        self.assertTrue(new['full_data_parity'])
        with self.assertRaises(ValueError):registry([],session='2026-12-04',reference_sha256='a',received=384,required=385,previous=old)
    def test_mixed_issues_never_classified_dividend_only(self):
        q=self.make([{'symbol':'BP.L','reason':'DIVIDEND_RECONCILIATION_REQUIRED'},{'symbol':'BP.L','reason':'ADJUSTED_HISTORY_REVIEW_REQUIRED'}])
        self.assertEqual(q['instruments']['BP.L']['status'],'PRICE_OR_HISTORY_QUARANTINE')

    def test_partial_coverage_requires_exact_missing_list_and_keeps_quarantine(self):
        old=self.make([{'symbol':'BP.L','reason':'DIVIDEND_RECONCILIATION_REQUIRED'}])
        q=registry([],session='2026-12-07',reference_sha256='b',received=384,required=385,previous=old,missing_symbols=['BP.L'])
        self.assertIn('BP.L',q['instruments'])
        self.assertFalse(q['full_data_parity'])
        self.assertEqual(q['coverage'],384)
        self.assertEqual(q['missing_symbols'],['BP.L'])
        self.assertNotIn('BP.L',q['released_symbols'])
