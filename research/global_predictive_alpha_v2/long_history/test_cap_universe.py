import unittest
import numpy as np
import pandas as pd
from cap_universe import build_cap_masks

class TestCapSelection(unittest.TestCase):
    def setUp(self):
        self.days=pd.bdate_range('1971-11-01','1972-03-31')
        self.names=[f'T{i:03}' for i in range(250)]
        self.mem=np.ones((len(self.days),250),bool)
        self.cuts=self.days.to_series().groupby(self.days.to_period('M')).last().iloc[:-1]
        self.caps=pd.DataFrame([dict(date=d,ticker=t,issuer_id=t,market_cap_usd=1000-j if k<2 else 1000+j,known_date=d) for k,d in enumerate(self.cuts) for j,t in enumerate(self.names)])
        self.start='1972-01-03'; self.end='1972-03-31'
    def build(self,caps=None,member=None,end=None):
        return build_cap_masks(self.days,self.names,self.mem if member is None else member,self.caps if caps is None else caps,self.start,self.end if end is None else end)
    def test_nested_and_lagged(self):
        a,b,log=self.build();d=self.days.get_loc('1971-12-31');i=self.days.get_loc('1972-01-31');self.assertEqual(a[d].sum(),100);self.assertEqual(b[d].sum(),200);self.assertTrue(a[d,0]);self.assertFalse(a[d,249]);self.assertTrue(a[i,249]);self.assertFalse(a[i,0]);self.assertEqual(log.iloc[0].first_execution,'1972-01-03');self.assertTrue(np.all(~a|b))
    def test_future_cap_rejected(self):
        c=self.caps.copy();c.loc[c.date==pd.Timestamp('1971-12-31'),'known_date']=pd.Timestamp('1972-01-03')
        with self.assertRaisesRegex(ValueError,'future data'):self.build(caps=c)
    def test_missing_coverage_rejected(self):
        c=self.caps[~((self.caps.date==pd.Timestamp('1971-12-31'))&(self.caps.ticker=='T249'))]
        with self.assertRaisesRegex(ValueError,'incomplete membership'):self.build(caps=c)
    def test_missing_month_rejected(self):
        c=self.caps[self.caps.date!=pd.Timestamp('1972-01-31')]
        with self.assertRaisesRegex(ValueError,'missing snapshot'):self.build(caps=c)
    def test_duplicate_issuer_dedup(self):
        c=self.caps.copy();sel=c.ticker=='T001';c.loc[sel,'issuer_id']='T000';c.loc[sel,'market_cap_usd']=c.loc[c.ticker=='T000','market_cap_usd'].to_numpy();a,b,_=self.build(caps=c);d=self.days.get_loc('1971-12-31');self.assertTrue(a[d,0]);self.assertFalse(a[d,1]);self.assertEqual(a[d].sum(),100);self.assertTrue(a[d,100])
    def test_departure(self):
        m=self.mem.copy();d=self.days.get_loc('1972-01-12');i=self.days.get_loc('1972-01-31');m[d:i,0]=False;a,b,_=self.build(member=m);self.assertTrue(a[d-1,0]);self.assertFalse(a[d,0]);self.assertEqual(a[d].sum(),99);self.assertEqual(b[d].sum(),199)
    def test_prefix_independence(self):
        a,b,_=self.build();aa,bb,_=self.build(end='1972-01-28');e=self.days.get_loc('1972-01-28');np.testing.assert_array_equal(a[:e],aa[:e]);np.testing.assert_array_equal(b[:e],bb[:e])
    def test_bad_values(self):
        c=self.caps.copy();c.loc[c.date==pd.Timestamp('1971-12-31'),'market_cap_usd']=np.nan
        with self.assertRaisesRegex(ValueError,'nonpositive cap'):self.build(caps=c)

if __name__=='__main__':unittest.main()
