import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base
from suspension_execution import corrected_kernel
from run_us1972 import extended_kernel

class TestSuspension(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.k=staticmethod(corrected_kernel(base));cls.old=staticmethod(extended_kernel(base))
 def panel(self,missing=False,exit=False,return_quote=True,cheap=False):
  P=np.full((45,1),100.);mask=np.ones_like(P,dtype=bool);rank=np.ones_like(P)
  if missing:
   P[5:32 if return_quote else 45]=np.nan
  if exit:mask[5:]=False;rank[5:]=np.nan
  if cheap:P[32:]=.0001
  order=np.zeros_like(P,dtype=np.int64);years=np.full(45,2000,np.int64);ex=np.ones(45)
  return P,P.copy(),rank,order,mask,ex,years,1,44,1,True
 def test_normal_parity(self):
  args=self.panel();a=self.old(*args);b=self.k(*args)
  np.testing.assert_array_equal(a[0],b[0]);self.assertEqual(a[2],b[2]);np.testing.assert_allclose(b[0],b[6])
 def test_unresolved_not_written_off(self):
  b=self.k(*self.panel(True,True,False));self.assertEqual(b[4],0);self.assertEqual(b[8][0],1);self.assertEqual(b[9][0],1);self.assertGreater(b[13][0],0);self.assertGreater(b[14][0],0);self.assertTrue(b[18][0]);self.assertGreater(b[0][-1],b[6][-1])
 def test_delayed_sale(self):
  b=self.k(*self.panel(True,True));self.assertEqual(b[4],0);self.assertEqual(b[8][0],1);self.assertEqual(b[10][0],1);self.assertEqual(b[13][0],0);self.assertFalse(b[18][0])
 def test_no_forced_sale_from_suspension_alone(self):
  b=self.k(*self.panel(True));self.assertEqual(b[4],0);self.assertEqual(b[8][0],0);self.assertEqual(b[9][0],1);self.assertGreater(b[13][0],0);self.assertFalse(b[18][0])
 def test_pocket_no_cash_release(self):
  args=self.panel(True,True,False);a=self.k(*args);b=self.k(*args,pocket=True)
  self.assertTrue(b[19][0]);self.assertEqual(a[2],b[2]);np.testing.assert_array_equal(a[0],b[0]);self.assertGreater(b[14][0],0)
 def test_zero_mark_is_not_realized_loss(self):
  b=self.k(*self.panel(True,True,False));self.assertGreater(b[14][0],0);self.assertEqual(b[4],0);self.assertLess(b[6][-1],b[0][-1])
if __name__=='__main__':unittest.main()
