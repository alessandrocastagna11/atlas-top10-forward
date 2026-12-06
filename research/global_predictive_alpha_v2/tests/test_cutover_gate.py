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

    def test_runner_drain_preserves_preexisting_pending_plan(self):
        import copy,json,tempfile
        from pathlib import Path
        from datetime import datetime,timezone
        from unittest.mock import patch
        from research.global_predictive_alpha_v2 import paper_runner as runner
        from research.global_predictive_alpha_v2 import live_observer as observer
        from research.global_predictive_alpha_v2.paper_execution import new_account
        activated=datetime(2026,12,3,14,tzinfo=timezone.utc)
        now=datetime(2026,12,6,22,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as root:
            directory=Path(root)
            state=new_account(activated,10000.)
            state["last_signal_session"]="2026-12-04"
            state["pending"]={"b":{"id":"b","symbol":"X","side":"BUY","budget_eur":1000.}}
            request={"mode":MODE,"real_money_authorized":False,"preserve_order_ids":[],"preserve_pending_ids":["b"]}
            sig={"session":"2026-12-04","computed_at_utc":"2026-12-06T08:00:00+00:00",
                 "ranking":[{"symbol":"X","rank":1}],"producer_commit":"a"*40,"archive_sha256":"b"*64}
            report={"status":"OBSERVING_SIGNALS","requested_session":"2026-12-04","signal":sig}
            for name,value in (("execution.json",{"schema":1,"mode":"PAPER_FORWARD","real_money_authorized":False}),
                               ("state.json",state),("migration_request.json",request),("latest.json",report)):
                observer.save(directory/name,value)
            with patch.object(runner,"published_at",return_value=activated), \
                 patch.object(observer,"observe",return_value=copy.deepcopy(report)), \
                 patch.object(observer,"utc_now",return_value=now), \
                 patch.object(runner,"settle_pending",return_value=[]) as settle, \
                 patch.object(runner,"pinned_references",return_value={}), \
                 patch.object(runner,"plan_orders",side_effect=AssertionError("Must not create legacy orders")):
                out=runner.run_paper(directory,now)
            settle.assert_called_once()
            self.assertEqual(out["paper_status"],"MIGRATION_DRAIN_ONLY")
            self.assertEqual(out["migration_status"]["status"],"WAITING_PREEXISTING_PENDING_ORDERS")
            self.assertEqual(json.loads((directory/"state.json").read_text()),state)
            self.assertFalse((directory/"migration_seed.json").exists())
    def test_sealed_order_cannot_disappear_or_settle_twice(self):
        req={"mode":MODE,"real_money_authorized":False,"preserve_order_ids":["a"],"preserve_pending_ids":["b"]}
        a=self.account()
        with self.assertRaises(ValueError):
            validate_request(req,{**a,"pending":{}})
        with self.assertRaises(ValueError):
            validate_request(req,{**a,"orders":[{"id":"a"},{"id":"b"}]})
        with self.assertRaises(ValueError):
            validate_request(req,{**a,"pending":{},"orders":[{"id":"a"},{"id":"b"},{"id":"b"}]})
        self.assertTrue(validate_request(req,{**a,"pending":{},"cancellations":[{"id":"b"}]}))

    def test_cash_reserved_stamp_shortfall_is_explicit_and_never_promoted(self):
        import copy
        a=self.account()
        a["cash_eur"]=100.
        a["stamp_eur"]=0.05
        a["pending"]["b"]={"side":"BUY","budget_eur":100.}
        sig={"session":"2026-12-04","ranking":[{"symbol":"X"}],
             "producer_commit":"abc","archive_sha256":"def"}
        before=copy.deepcopy(a)
        r=prepare_seed(a,sig,{})
        self.assertEqual(r["status"],"WAITING_PREEXISTING_PENDING_ORDERS")
        self.assertAlmostEqual(r["stamp_reconciliation"]["stamp_shortfall_eur"],0.05)
        self.assertEqual(a,before)
        a["pending"]={};a["cash_eur"]=0.
        refs={"X":{"session":"2026-12-04","eur":50.,"adjusted_eur":40.}}
        r=prepare_seed(a,sig,refs)
        self.assertEqual(r["status"],"SEED_RECONCILED_WITH_LIABILITY_NOT_PROMOTED")
        self.assertAlmostEqual(r["legacy_stamp_liability_eur"],0.05)
        self.assertAlmostEqual(r["nav_delta_eur"],0.)
        self.assertFalse(r["release_authorized"])
