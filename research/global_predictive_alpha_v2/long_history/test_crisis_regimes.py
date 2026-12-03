import unittest
import numpy as np
from crisis_regimes import targets
class TestRegime(unittest.TestCase):
 def test_prefix_independence(self):
  w=np.r_[np.arange(1.,251.),np.arange(250.,50.,-1)]
  p=np.repeat(w[:,None],20,axis=1)
  m=np.ones_like(p,dtype=bool)
  a,_,_,_=targets(w,p,m);b,_,_,_=targets(w[:300],p[:300],m[:300])
  for k in a:np.testing.assert_array_equal(a[k][:300],b[k])
 def test_bear_signals(self):
  w=np.arange(501.,1.,-1);p=np.repeat(w[:,None],20,axis=1);m=np.ones_like(p,dtype=bool)
  a,b,_,_=targets(w,p,m)
  self.assertEqual(a['sma200_half'][-1],.5);self.assertEqual(a['sma200_cash'][-1],0.)
  self.assertEqual(a['dual_half'][-1],.25);self.assertEqual(b[-1],0.)
 def test_missing_no_invented_breadth(self):
  w=np.arange(1.,301.);p=np.repeat(w[:,None],20,axis=1);p[-1,:10]=np.nan
  a,b,c,_=targets(w,p,np.ones_like(p,dtype=bool))
  self.assertTrue(np.isnan(b[-1]));self.assertEqual(c[-1],.5);self.assertEqual(a['breadth_half'][-1],1.)
if __name__=='__main__':unittest.main()
