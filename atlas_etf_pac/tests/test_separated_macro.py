import copy, json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import engine as pac
CFG=json.loads((ROOT/'config.json').read_text())

class TestSeparatedMacro(unittest.TestCase):
    def test_complete_matches_original(self):
        m=pac.v23.synthetic_macro()
        date='2026-10-01'
        original=pac.v23.StressModel(CFG,m).regime(date)
        actual=pac.separated_macro_diagnostic(CFG,m,date)
        self.assertEqual(actual['score'],original['score'])
        self.assertEqual(actual['status'],'ALL_COMPONENTS_OBSERVED')
        for k in ('credit','rates','breadth'):
            self.assertEqual(actual['components'][k]['flag'],original[k])
    def test_delayed_french_uses_latest_official_credit_without_mutation(self):
        m=pac.v23.synthetic_macro()
        for k in ('rf_annualized','six'):
            m[k]={d:v for d,v in m[k].items() if d<='2026-09'}
        for k in ('aaa','baa','gs10'):
            m[k]['2026-11']=m[k]['2026-10']
        before=copy.deepcopy(m)
        actual=pac.separated_macro_diagnostic(CFG,m,'2026-12-04')
        self.assertEqual(actual['components']['credit']['observed_month'],'2026-11')
        self.assertEqual(actual['components']['rates']['observed_month'],'2026-09')
        self.assertEqual(actual['components']['breadth']['observed_month'],'2026-09')
        self.assertEqual(actual['status'],'MIXED_OBSERVATION_MONTHS')
        self.assertEqual(m,before)
    def test_no_future_month(self):
        m=pac.v23.synthetic_macro()
        a=pac.separated_macro_diagnostic(CFG,m,'2026-08-01')
        self.assertTrue(all(c['observed_month']<='2026-07' for c in a['components'].values()))
    def test_missing_is_not_zero(self):
        self.assertIsNone(pac.separated_macro_diagnostic(CFG,None,'2026-12-04')['score'])
        m=pac.v23.synthetic_macro()
        m['six']={}
        a=pac.separated_macro_diagnostic(CFG,m,'2026-12-04')
        self.assertIsNone(a['score'])
        self.assertIsNone(a['components']['breadth']['flag'])
