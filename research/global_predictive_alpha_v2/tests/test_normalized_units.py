import unittest
import pandas as pd
from research.global_predictive_alpha_v2.shared_ranking import to_eur,recent_close_trend
class SharedNormalizedUnits(unittest.TestCase):
    def test_gbp_normalized_once(self):
        idx=pd.to_datetime(['2026-12-03','2026-12-04'])
        f=pd.DataFrame({'adj_close':[10.,11.],'raw_close':[10.,11.],'quote_unit_scale':[.01,.01]},index=idx)
        fx=pd.Series([.8,.8],index=idx)
        self.assertAlmostEqual(to_eur(f,fx,idx[-1],'TEST.L').iloc[-1],13.75)
        self.assertEqual(recent_close_trend(f,idx[-1])['changes_pct'],[0.,10.])
    def test_unit_one_unchanged(self):
        idx=pd.to_datetime(['2026-12-04'])
        f=pd.DataFrame({'adj_close':[100.],'raw_close':[100.],'quote_unit_scale':[1.]},index=idx)
        self.assertEqual(to_eur(f,None,idx[-1],'TEST.DE').iloc[-1],100.)
