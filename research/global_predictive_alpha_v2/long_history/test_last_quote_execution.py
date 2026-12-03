import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base
from run_us1972 import extended_kernel
from last_quote_execution import last_quote_kernel
class TestProxy(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.k=staticmethod(last_quote_kernel(base));cls.old=staticmethod(extended_kernel(base))
 def panel(self,missing=False,parent_exit=False,roster_exit=False,resume=False,end=44):
  P=np.full((45,10),100.);mask=np.ones_like(P,dtype=bool);parent=mask.copy()
  rank=np.tile(np.arange(1.,11.),(45,1));order=np.tile(np.arange(10,dtype=np.int64),(45,1))
  if missing:P[5:15 if resume else 45,0]=np.nan
  if parent_exit:parent[5:,0]=False
  if parent_exit or roster_exit:mask[5:,0]=False;rank[5:,0]=np.nan
  return (P,P.copy(),rank,order,mask,np.ones(45),np.full(45,2000,np.int64),1,end,10,True),parent
 def test_normal_parity(self):
  args,m=self.panel();a=self.old(*args);b=self.k(*args,full_member=m)
  np.testing.assert_array_equal(a[0],b[0]);self.assertEqual(a[2],b[2]);self.assertEqual(len(b[6]),0)
 def test_proxy_after_21_missing(self):
  args,m=self.panel(True,True);b=self.k(*args,full_member=m)
  self.assertEqual(len(b[6]),1);ev=b[6][0];self.assertEqual(ev[0],25);self.assertEqual(ev[2],4);self.assertEqual(ev[9],21);self.assertAlmostEqual(ev[7],max(0.,ev[6]*.999-1));self.assertEqual(b[4],0);self.assertEqual(b[7][0],0)
 def test_roster_exit_not_parent_exit(self):
  args,m=self.panel(True,False,True);b=self.k(*args,full_member=m)
  self.assertEqual(len(b[6]),0);self.assertGreater(b[7][0],0);self.assertEqual(b[4],0)
 def test_observed_resume_no_proxy(self):
  args,m=self.panel(True,True,resume=True);b=self.k(*args,full_member=m)
  self.assertEqual(len(b[6]),0);self.assertEqual(b[7][0],0)
 def test_recovery_sensitivity(self):
  args,m=self.panel(True,True);a=self.k(*args,full_member=m,recovery=1.);b=self.k(*args,full_member=m,recovery=.8)
  np.testing.assert_array_equal(a[0][:24],b[0][:24]);self.assertAlmostEqual(a[6][0,6]*.8,b[6][0,6]);self.assertGreater(a[0][-1],b[0][-1])
 def test_prefix_independent(self):
  args,m=self.panel(True,True,end=20);a=self.k(*args,full_member=m);args,m=self.panel(True,True);b=self.k(*args,full_member=m)
  np.testing.assert_array_equal(a[0],b[0][:20]);self.assertEqual(len(a[6]),0)
if __name__=='__main__':unittest.main()
