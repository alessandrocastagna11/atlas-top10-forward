import copy,unittest
from research.global_predictive_alpha_v2.migration_bridge import bridge
from research.global_predictive_alpha_v2.paper_execution import portfolio
class MigrationBridgeTests(unittest.TestCase):
    def account(self):
        return {'cash_eur':1500.,'stamp_eur':2.,'last_signal_session':'2026-12-04',
            'pending':{},'orders':[{'id':'prior'}],'loss_eur_by_year':{'2025':100.,'2020':50.},
            'positions':{'A':{'quantity':8.,'mark_eur':200.,'cost_eur':1000.,'mark_session':'2026-12-04','rank_misses':3},
                         'B':{'quantity':10.,'mark_eur':50.,'cost_eur':800.,'mark_session':'2026-12-04','rank_misses':0}}}
    def test_same_nav_basis_and_loss_bridge(self):
        a=self.account();old=copy.deepcopy(a)
        r=bridge(a,['A','B','C'],{'A':160.,'B':25.},'2026-12-04',10,verified=True)
        self.assertAlmostEqual(r['old_nav_net_eur'],portfolio(a,'2026-12-04')['nav_net_liquidation_eur'])
        self.assertAlmostEqual(r['nav_delta_eur'],0.)
        self.assertEqual(r['state']['q'],[10.,20.,0.])
        self.assertEqual(r['state']['basis'],[1000.,800.,0.])
        self.assertEqual(r['state']['bad'],[3,0,0])
        self.assertEqual(sum(r['state']['loss']),100.)
        self.assertEqual(a,old)
        self.assertFalse(r['release_authorized'])
    def test_pending_stale_and_insufficient_cash_block(self):
        a=self.account()
        for change in ({'pending':{'B':{}}},{'stamp_eur':2000.},{'last_signal_session':'2026-12-03'}):
            with self.assertRaises(ValueError):
                bridge({**a,**change},['A','B'],{'A':160.,'B':25.},'2026-12-04',10,verified=True)
        with self.assertRaises(ValueError):
            bridge(a,['A','B'],{'A':160.},'2026-12-04',10,verified=True)
        with self.assertRaises(ValueError):
            bridge(a,['A','B'],{'A':160.,'B':25.},'2026-12-04',10)
    def test_explicit_deferred_stamp_preserves_synthetic_units_basis_and_nav(self):
        a=self.account();a["cash_eur"]=0.;a["stamp_eur"]=.0554445554
        old=copy.deepcopy(a)
        r=bridge(a,['A','B'],{'A':160.,'B':25.},'2026-12-04',10,verified=True,allow_deferred_stamp=True)
        self.assertAlmostEqual(r['legacy_stamp_liability_eur'],a['stamp_eur'])
        self.assertEqual(r['state']['cash'],0.)
        self.assertEqual(r['state']['q'],[10.,20.])
        self.assertEqual(r['state']['basis'],[1000.,800.])
        self.assertAlmostEqual(r['nav_delta_eur'],0.)
        self.assertAlmostEqual(r['old_nav_net_eur'],portfolio(a,'2026-12-04')['nav_net_liquidation_eur'])
        self.assertEqual(a,old)
        self.assertFalse(r['release_authorized'])
