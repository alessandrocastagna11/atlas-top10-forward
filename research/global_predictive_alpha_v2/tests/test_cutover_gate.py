import unittest
from research.global_predictive_alpha_v2.cutover_gate import validate_request,prepare_seed,MODE
class CutoverGateTests(unittest.TestCase):
    def account(self):
        return {"orders":[{"id":"a"}],"pending":{"b":{}},"cash_eur":100.,"stamp_eur":1.,
                "last_signal_session":"2026-12-04","loss_eur_by_year":{},
                "positions":{"X":{"quantity":2.,"mark_eur":50.,"cost_eur":100.,"mark_session":"2026-12-04","rank_misses":0}}}
    def test_only_legacy_pending_settlement(self):
        req={"mode":MODE,"real_money_authorized":False,"preserve_order_ids":["a"],"preserve_pending_ids":["b"]}
        a=self.account();self.assertTrue(validate_request(req,a))
        self.assertTrue(validate_request(req,{**a,"orders":[{"id":"a"},{"id":"b"}],"pending":{}}))
        with self.assertRaises(ValueError):validate_request(req,{**a,"pending":{"c":{}}})
        with self.assertRaises(ValueError):validate_request(req,{**a,"orders":[{"id":"c"}]})
    def test_seed_gate_preserves_marks_and_waits_for_pending(self):
        a=self.account();signal={"session":"2026-12-04","ranking":[{"symbol":"X"}],
                   "producer_commit":"abc","archive_sha256":"def"}
        ref={"X":{"session":"2026-12-04","eur":50.,"adjusted_eur":40.}}
        self.assertEqual(prepare_seed(a,signal,ref)["status"],"WAITING_PREEXISTING_PENDING_ORDERS")
        a["pending"]={}
        result=prepare_seed(a,signal,ref)
        self.assertEqual(result["status"],"SEED_RECONCILED_NOT_PROMOTED")
        self.assertAlmostEqual(result["nav_delta_eur"],0.)
        self.assertFalse(result["release_authorized"])
        ref["X"]["eur"]=49.
        self.assertEqual(prepare_seed(a,signal,ref)["status"],"BLOCKED_RAW_ADJUSTED_MARK_RECONCILIATION")
