import unittest
import pandas as pd
from atlas_datahub.equity_parity import compare_history,confidence_match,NUMERIC
class EquityParityTests(unittest.TestCase):
    def test_compare_full_history_not_only_last(self):
        a=pd.DataFrame([[1,1,1,1,0],[2,2,2,2,0]],columns=NUMERIC,index=pd.to_datetime(['2026-12-03','2026-12-04']))
        b=a.copy();b.iloc[0,0]=1.01
        result=compare_history(a,b)
        self.assertEqual(result['status'],'VALUES_DIFFER')
        self.assertEqual(result['fields']['adj_open']['relative_over_1bp'],1)
        self.assertEqual(result['fields']['raw_close']['different_cells'],0)
        self.assertEqual(compare_history(a,a)['status'],'MATCH')
    def test_minimum_trade_is_not_relaxed(self):
        a={'min_order_eur':600,'target_total_equity_value_eur':1000,'targets':[]}
        self.assertFalse(confidence_match(a,{**a,'min_order_eur':599}))
        self.assertTrue(confidence_match(a,a))
    def test_dividend_mismatch_has_dated_unrounded_evidence(self):
        a=pd.DataFrame([[1,1,1,1,0.5],[2,2,2,2,0]],columns=NUMERIC,index=pd.to_datetime(['2026-12-03','2026-12-04']))
        a['source_sha256']='legacy'
        b=a.copy();b['source_sha256']='native';b.loc[b.index[0],'dividend']=0.501
        b.loc[b.index[1],'dividend']=0.1
        result=compare_history(a,b)
        self.assertEqual(result['status'],'VALUES_DIFFER')
        d=result['fields']['dividend']
        self.assertEqual(d['reference_source_sha256'],'legacy')
        self.assertEqual(d['native_source_sha256'],'native')
        self.assertEqual([x['session'] for x in d['event_differences']],['2026-12-03','2026-12-04'])
        self.assertAlmostEqual(d['event_differences'][0]['native_to_reference_ratio'],1.002)
        self.assertIsNone(d['event_differences'][1]['native_to_reference_ratio'])
        self.assertEqual(compare_history(a,a)['fields']['dividend']['event_differences'],[])
