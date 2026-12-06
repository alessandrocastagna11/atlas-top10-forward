import copy,datetime as dt,unittest
from unittest.mock import patch
import pandas as pd
from test_engine import pac,CFG
import exact_forward_adapter as a
class ExactProspective(unittest.TestCase):
    def test_prior_rate_is_explicit_and_never_uses_current_month(self):
        m={'rf_annualized':{'2026-09':3.,'2026-12':99.}}
        r=a.rf_proxy(m,'2026-12-04')
        self.assertEqual(r['month'],'2026-09')
        self.assertAlmostEqual((1+r['daily_rate'])**252,1.03)
    def test_proof_rejects_late_publication_and_revised_history(self):
        c=dict(CFG)
        st={'last_session':'2026-12-04','core':{'units':1},'sat':{'units':0}}
        feeds={'session':'2026-12-04','equity':[{'date':'2026-12-04','close':100.}],
               'bond':[{'date':'2026-12-04','close':100.}],'bond_usable':True,
               'macro':{'rf_annualized':{'2026-09':3.}}}
        now=dt.datetime(2026,12,6,23,tzinfo=dt.timezone.utc)
        with patch.object(a.legacy,'signal',return_value={'core_in':True,'satellite_in':False,'pending_original_actions':[]}):
            p=a.build_plan(c,st,feeds,now)
        f=copy.deepcopy(feeds);f['session']='2026-12-07'
        end=dt.datetime(2026,12,7,21,tzinfo=dt.timezone.utc)
        with patch.object(a.legacy,'completed_cutoff',return_value=dt.date(2026,12,7)):
            a.verify_plan(c,st,p,f,now,end)
            with self.assertRaises(ValueError):a.verify_plan(c,st,p,f,end,end)
            f['equity'][0]['close']=101.
            with self.assertRaises(ValueError):a.verify_plan(c,st,p,f,now,end)
