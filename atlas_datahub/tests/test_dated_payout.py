import unittest
import pandas as pd
from atlas_datahub.issuer_dividends import EVENTS,reconcile_for_research,unresolved_event_context
class DatedPayoutEvidence(unittest.TestCase):
    def frame(self,sym,mult,unit=.01):
        cur,events=EVENTS[sym]
        f=pd.DataFrame({'dividend':[e[1]*mult for e in events],'quote_currency':cur,'quote_unit_scale':unit},
              index=pd.to_datetime([e[0] for e in events]))
        return f
    def test_settled_gbp_events_canonical_copies(self):
        for sym in ('STAN.L','DGE.L','SHEL.L'):
            a=self.frame(sym,.77);b=self.frame(sym,.768)
            ca,cb,e=reconcile_for_research(sym,a,b,observed_date='2026-12-07')
            self.assertEqual(ca.dividend.tolist(),cb.dividend.tolist())
            self.assertEqual(ca.dividend.tolist(),[x[2] for x in EVENTS[sym][1]])
            self.assertFalse(e['release_authorized'])
            self.assertNotEqual(a.dividend.tolist(),ca.dividend.tolist())
    def test_no_future_or_unknown_cash_amount(self):
        a=self.frame('SHEL.L',.77)
        with self.assertRaises(ValueError):reconcile_for_research('SHEL.L',a,a,observed_date='2026-12-04')
        d={'event_differences':[{'session':'2026-11-12','reference':.066695857,'native':.066526117}]}
        x=unresolved_event_context('BP.L',d,'2026-12-07')[0]
        self.assertIsNone(x['canonical_payout_amount'])
        self.assertFalse(x['financial_release_authorized'])
        self.assertEqual(x['expected_announcement'],'2026-12-08')
    def test_unrelated_conversion_and_mixed_units_fail(self):
        a=self.frame('STAN.L',.77);b=self.frame('STAN.L',.40)
        with self.assertRaises(ValueError):reconcile_for_research('STAN.L',a,b,observed_date='2026-12-07')
        b=self.frame('STAN.L',.77,1)
        with self.assertRaises(ValueError):reconcile_for_research('STAN.L',a,b,observed_date='2026-12-07')
