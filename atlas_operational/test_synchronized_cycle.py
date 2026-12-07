import datetime as dt,unittest,copy
from synchronized_cycle import SPECS,plan
class GateTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,7,23,tzinfo=dt.timezone.utc)
        self.a={k:{'commit':'a','state_sha256':'b','session':'2026-12-07','pending_count':0,'real_money_orders':0} for k in SPECS}
        self.r={k:{} for k in SPECS}
        self.receipts={k:{'engine':k,'financial_core_parity_verified':True,'prospective_adapter_verified':True,'ledger_sha256':'b','source_commit':'a','closed_session':'2026-12-07','real_money_authorized':False} for k in SPECS}
        self.p={'authoritative':True,'live_full_parity_certified':True}
        self.q={'session':'2026-12-07','status':'T9_INDEPENDENT_SHADOW_VALIDATED','violations':[]}
        self.route={'active_financial_engine':'T9_ORIGINAL_PROSPECTIVE','real_money_authorized':False}
    def run_gate(self):return plan(self.now,self.r,self.a,pac=self.p,quality=self.q,route=self.route,receipts=self.receipts)
    def test_all_ready_is_not_automatic_reset(self):
        out=self.run_gate();self.assertEqual(out['status'],'READY_FOR_EXPLICIT_ATOMIC_ROUTE_SWITCH')
        self.assertFalse(out['automatic_reset_authorized']);self.assertFalse(out['activation_performed']);self.assertFalse(out['pac_reset'])
        self.assertEqual(len(out['equity_engines']),6)
        self.assertTrue(all(v['proposed_new_account']['cash_eur']==10000 for v in out['equity_engines'].values()))
    def test_single_failed_migration_blocks_entire_cohort(self):
        self.receipts['robust']={};out=self.run_gate();self.assertEqual(out['status'],'BLOCKED')
        self.assertTrue(all(not v['proposed_new_account']['activated'] for v in out['equity_engines'].values()))
    def test_pending_and_old_session_block(self):
        self.a['alpha_v2']['pending_count']=1;self.a['top5_mom10']['session']='2026-12-04'
        out=self.run_gate();self.assertIn('ALPHA_V2_PREEXISTING_PLANS_NOT_RECONCILED',out['blockers']);self.assertIn('TOP5_MOM10_PREVIOUS_CYCLE_NOT_CLOSED',out['blockers'])
    def test_changed_ledger_invalidates_receipt(self):
        self.a['confidence70']['state_sha256']='different';self.assertEqual(self.run_gate()['status'],'BLOCKED')
    def test_pac_and_native_data_required(self):
        self.p['authoritative']=False;self.q['violations']=['bad'];out=self.run_gate()
        self.assertIn('PAC_MIGRATION_NOT_CERTIFIED',out['blockers']);self.assertIn('DATAHUB_T9_CURRENT_INDEPENDENT_GATE_NOT_PASSED',out['blockers'])
    def test_no_late_backfill(self):
        self.now=dt.datetime(2026,12,9,tzinfo=dt.timezone.utc);self.assertEqual(self.run_gate()['status'],'BLOCKED')
    def test_paper_only(self):
        self.a['hybrid_v66']['real_money_orders']=1
        with self.assertRaises(ValueError):self.run_gate()
