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
