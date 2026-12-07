import unittest
import pandas as pd
from atlas_datahub.issuer_dividends import EVENTS,reconcile_for_research
from atlas_datahub.equity_parity import compare_history,NUMERIC

class IssuerDividendTests(unittest.TestCase):
    def frames(self,symbol):
        currency,events=EVENTS[symbol]
        a=pd.DataFrame([[1.,1.,1.,1.,e[1]*(.77 if currency=='GBP' else .85262)] for e in events],columns=NUMERIC,index=pd.to_datetime([e[0] for e in events]))
        a['quote_currency']=currency;a['quote_unit_scale']=1.
        b=a.copy();b['dividend']*=1.00055124
        return a,b
    def test_exact_issuer_cash_amounts_and_immutable_inputs(self):
        for s in EVENTS:
            a,b=self.frames(s);old_a=a.copy();old_b=b.copy()
            ca,cb,e=reconcile_for_research(s,a,b,observed_date='2026-12-07')
            self.assertEqual(compare_history(ca,cb)['status'],'MATCH')
            self.assertEqual(ca['dividend'].tolist(),[v[2] for v in EVENTS[s][1]])
            pd.testing.assert_frame_equal(a,old_a);pd.testing.assert_frame_equal(b,old_b)
            self.assertFalse(e['release_authorized'])
            self.assertFalse(e['historical_pit_certified'])
    def test_unknown_drift_wrong_currency_or_backdated_evidence_fails_closed(self):
        a,b=self.frames('UBSG.SW')
        with self.assertRaises(ValueError):
            reconcile_for_research('UBSG.SW',a,b,observed_date='2026-12-06')
        b.loc[b.index[0],'dividend']*=1.1
        with self.assertRaises(ValueError):
            reconcile_for_research('UBSG.SW',a,b,observed_date='2026-12-07')
        a,b=self.frames('UBSG.SW');b['quote_currency']='USD'
        with self.assertRaises(ValueError):
            reconcile_for_research('UBSG.SW',a,b,observed_date='2026-12-07')
    def test_unrelated_raw_price_difference_never_hidden(self):
        a,b=self.frames('SREN.SW')
        b.loc[b.index[0],'raw_close']=2.
        ca,cb,_=reconcile_for_research('SREN.SW',a,b,observed_date='2026-12-07')
        self.assertEqual(compare_history(ca,cb)['status'],'VALUES_DIFFER')
