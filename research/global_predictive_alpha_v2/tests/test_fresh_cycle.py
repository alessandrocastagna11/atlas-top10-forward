import unittest
from research.global_predictive_alpha_v2.fresh_cycle import blank,arm,START,BASE
class FreshCycle(unittest.TestCase):
    def manifest(self):return {'real_money_authorized':False,'start_session':START,'initial_eur':10000.,'old_account':{'orders':10,'stamp_eur':.05544}}
    def test_reset_separate_no_inherited_liability(self):
        s=blank(self.manifest())
        self.assertEqual(s['kernel']['cash'],10000.);self.assertEqual(s['kernel']['orders'],0);self.assertEqual(s['legacy_stamp_liability_eur'],0.)
        self.assertEqual(s['origin']['old_account']['orders'],10);self.assertIsNone(s['session'])
    def test_arm_only_correct_previous_session(self):
        s=blank(self.manifest());signal={'session':BASE,'ranking':[{'symbol':'A%02d'%i,'rank':i+1} for i in range(12)]}
        n=arm(s,signal);self.assertEqual(n['session'],BASE);self.assertEqual(n['kernel']['cash'],10000.);self.assertEqual(len(n['symbols']),12)
        signal['session']='2026-12-04'
        with self.assertRaises(ValueError):arm(s,signal)
    def test_nonpaper_rejected(self):
        m=self.manifest();m['real_money_authorized']=True
        with self.assertRaises(ValueError):blank(m)


    def test_late_initial_signal_then_next_timely_signal_without_backfill(self):
        import datetime as dt
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from research.global_predictive_alpha_v2 import fresh_cycle as c
        from research.global_predictive_alpha_v2.migration_bridge import fingerprint
        utc=dt.timezone.utc
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);out=root/'alpha_v2_dec08'
            m=self.manifest();st=blank(m)
            env={'schema':1,'state':st,'state_sha256':fingerprint(st)}
            c.observer.save(out/'reset_manifest.json',m)
            c.observer.save(out/'ledger.json',env)
            c.observer.save(out/'cohort_release.json',{'start_session':START,'real_money_authorized':False,'all_equity_routes_verified':True})
            def observe(folder,now):
                day=c.observer.closed_session(now).isoformat()
                names=['BHP.AX']+['A%02d'%i for i in range(11)]
                return {'status':'OBSERVING_SIGNALS','signal':{'session':day,
                    'ranking':[{'symbol':s,'rank':i+1} for i,s in enumerate(names)],
                    'producer_commit':'a','archive_sha256':'b'}}
            late=dt.datetime(2026,12,9,9,0,tzinfo=utc)
            timely=dt.datetime(2026,12,9,23,0,tzinfo=utc)
            with patch.object(c.observer,'observe',side_effect=observe),patch.object(c.x,'pinned_references',return_value={}):
                self.assertEqual(c.run(root,late),2)
                self.assertEqual(c.x.read(out/'ledger.json'),env)
                self.assertEqual(c.x.read(out/'latest.json')['reason'],'ALPHA_PROOF_AFTER_CLOSE_CUTOFF')
                self.assertFalse((out/'proofs/2026-12-08.json').exists())
                self.assertEqual(c.run(root,timely),0)
                recovered=c.x.read(out/'ledger.json')['state']
                self.assertEqual(recovered['session'],'2026-12-09')
                self.assertEqual(recovered['kernel']['cash'],10000.)
                self.assertEqual(recovered['kernel']['orders'],0)
                self.assertEqual(recovered['events'],[])
                self.assertEqual(recovered['equity'],{})
                proof=c.x.read(out/'proofs/2026-12-09.json')
                self.assertEqual(proof['execution_session'],'2026-12-10')
                with patch.object(c.x,'publication',return_value=timely+dt.timedelta(minutes=1)):
                    self.assertEqual(c.run(root,timely+dt.timedelta(minutes=2)),0)
                    self.assertEqual(c.x.read(out/'latest.json')['proof_status'],'PUBLISHED_VERIFIED')
                    self.assertEqual(c.x.read(out/'ledger.json')['state'],recovered)
