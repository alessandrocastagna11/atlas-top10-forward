from pathlib import Path
import runner as r, datetime as dt, tempfile, unittest
class CashRecovery(unittest.TestCase):
    def setUp(self):
        import pandas as pd
        from types import SimpleNamespace
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.folder=Path(self.t.name)/"testaccount"
        self.now=dt.datetime.fromisoformat('2026-12-28T17:00:00+00:00')
        self.old=dict(cash_eur=100.,nav_net_eur=100.,orders=[],positions={},session='2026-12-10',
                      equity_history={'2026-12-10':100.},tax_ledger=[])
        self.index=pd.to_datetime(['2026-12-10','2026-12-11','2026-12-14'])
        self.cash=pd.Series([0.,0.,0.],index=self.index)
        self.status=dict(signal_engine_status='SIGNAL_READY',decision_session='2026-12-14',
                         cash_rate_audit={'status':'REFRESHED'},fx_freshness_audit={'blocked':[]},
                         local_eod_quote_audit={'stale_or_missing':{}})
        self.status.update(native_snapshot=True,native_reference_sha256='ref')
        r.save(self.folder.parent/'native_audit.json',dict(session='2026-12-14',native_archive_sha256='s',
              reference_sha256='ref',real_money_orders=0,financial_execution_authorized=False))
        self.desc=dict(lossless_roundtrip_verified=True,sha256='s')
        self.core=SimpleNamespace(next_session=lambda d:'2026-12-11')
        r.save(self.folder/'execution_quarantine.json',{'2026-12-10':{'skip_all':False}})

    def start(self):
        return r.cash_gap(self.folder,self.old,'2026-12-14',self.cash,self.desc,self.status,self.core,self.now)

    def test_skip_missing_proof_only(self):
        days=self.start()
        self.assertEqual(len(days),3)
        j=r.read(self.folder/'execution_quarantine.json')
        self.assertFalse(j['2026-12-11']['skip_all'])
        self.assertTrue(j['2026-12-14']['skip_all'])
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):self.start()
        new=dict(self.old,session='2026-12-14',equity_history={str(d.date()):100. for d in days})
        r.verify_cash_gap(self.folder,self.old,new,days,self.cash,lambda d:.26,self.desc,self.now)
        receipts=r.read(self.folder/'reconstructed_sessions.json')
        self.assertEqual(len(receipts),2)
        self.assertTrue(r.missed_close(self.folder,'2026-12-11','2026-12-14',self.now))
        self.assertFalse(r.missed_close(self.folder,'2026-12-11','2026-12-14',self.now-dt.timedelta(days=16)))

    def test_do_not_skip_a_proof_or_holding(self):
        self.old['positions']={'X':1}
        with self.assertRaisesRegex(ValueError,'NON_CASH'):self.start()
        self.old['positions']={}
        r.save(self.folder/'proofs/2026-12-11.json',{})
        with self.assertRaisesRegex(ValueError,'PROOF_EXISTS'):self.start()

    def test_hole_and_nav_mismatch_block(self):
        self.cash.iloc[1]=float('nan')
        with self.assertRaisesRegex(ValueError,'INCOMPLETE'):self.start()
        self.cash.iloc[1]=0.
        days=self.start()
        with self.assertRaisesRegex(ValueError,'CASH_PATH'):
            r.verify_cash_gap(self.folder,self.old,self.old,days,self.cash,lambda d:.26,self.desc,self.now)

    def test_native_hash_required(self):
        self.desc['sha256']='other'
        with self.assertRaisesRegex(ValueError,'UNVERIFIED_NATIVE'):self.start()
