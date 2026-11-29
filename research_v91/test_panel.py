import unittest
import numpy as np
import pandas as pd
from panel import build_panels,variants,centered_rank
class PanelTests(unittest.TestCase):
    def setUp(self):
        self.idx=pd.bdate_range('2020-01-01','2020-10-01')
        self.cols=list('ABCDEFGH')
        self.close=pd.DataFrame(10.,index=self.idx,columns=self.cols)
        self.mem=self.close.notna()
    def test_strict_next_session_and_expiry(self):
        events=pd.DataFrame([dict(ticker='A',metric='income',end='2019-12-31',filed='2020-01-03',surprise=2.)])
        x=build_panels(events,self.close,self.mem)['income']['A']
        self.assertTrue(pd.isna(x.loc['2020-01-03']))
        self.assertEqual(x.loc['2020-01-06'],2.)
        self.assertTrue(pd.isna(x.loc['2020-06-01']))
    def test_neutral_fallback(self):
        missing=self.close*np.nan
        base=self.close*0+.7
        scores=variants(base,{'income':missing,'revenue':missing},self.mem,self.mem)
        for x in scores.values():pd.testing.assert_frame_equal(x,base)
    def test_centered_ranks(self):
        x=pd.DataFrame([list(range(8))]*len(self.idx),index=self.idx,columns=self.cols)
        r=centered_rank(x,self.mem,self.mem)
        self.assertAlmostEqual(float(r.iloc[0].mean()),0.)
    def test_membership(self):
        x=self.close.copy();m=self.mem.copy();m['A']=False
        self.assertTrue(centered_rank(x,m,m).isna().all().all())
if __name__=='__main__':unittest.main()
