import unittest
from unittest.mock import patch
import pandas as pd
from atlas_datahub.equity_pairs import acquire_verified_history
from atlas_datahub.equity_parity import NUMERIC
class AlternateEndpoint(unittest.TestCase):
    def frame(self):
        a=pd.DataFrame([[1.,1.,1.,1.,0.],[2.,2.,2.,2.,0.]],columns=NUMERIC,index=pd.to_datetime(['2026-12-03','2026-12-04']))
        a['quote_currency']='GBP';a['quote_unit_scale']=1.;a['listing_exchange_vendor']='LSE'
        return a
    def test_bad_first_success_does_not_hide_valid_independent_alternate(self):
        a=self.frame();bad=a.copy();bad.loc[bad.index[0],'raw_close']=.7
        with patch('atlas_datahub.equity_pairs.history',side_effect=[(bad,{'provider_host':'query1'}),(a.copy(),{'provider_host':'query2'})]) as get:
            good,info=acquire_verified_history('CPG.L',None,a,None,None)
        self.assertEqual(info['status'],'MATCH')
        self.assertEqual(get.call_args.kwargs['hosts'],('query2',))
        self.assertEqual(len(info['source_reconciliation_attempts']),2)
        self.assertEqual(info['source_reconciliation_attempts'][0]['fields']['raw_close']['different_cells'],1)
        self.assertIsNot(good,a)
    def test_both_bad_sources_keep_violation(self):
        a=self.frame();bad=a.copy();bad.loc[bad.index[0],'raw_close']=.7
        with patch('atlas_datahub.equity_pairs.history',side_effect=[(bad,{'provider_host':'query1'}),(bad.copy(),{'provider_host':'query2'})]):
            _,info=acquire_verified_history('CPG.L',None,a,None,None)
        self.assertEqual(info['fields']['raw_close']['different_cells'],1)
        self.assertEqual(info['source_reconciliation_policy'],'UNRESOLVED_PROVIDER_REVISION')
    def test_dividend_only_disagreement_retries_alternate(self):
        a=self.frame();a.loc[a.index[0],'dividend']=.25
        bad=a.copy();bad.loc[a.index[0],'dividend']=.251
        with patch('atlas_datahub.equity_pairs.history',side_effect=[(bad,{'provider_host':'query1'}),(a.copy(),{'provider_host':'query2'})]) as get:
            good,info=acquire_verified_history('0939.HK',None,a,None,None)
        self.assertEqual(get.call_count,2)
        self.assertEqual(info['fields']['dividend']['different_cells'],0)
        self.assertEqual(info['source_reconciliation_attempts'][0]['fields']['dividend']['different_cells'],1)
        self.assertIsNot(good,a)
    def test_both_dividend_sources_differ_remains_blocked(self):
        a=self.frame();a.loc[a.index[0],'dividend']=.25
        bad=a.copy();bad.loc[a.index[0],'dividend']=.251
        with patch('atlas_datahub.equity_pairs.history',side_effect=[(bad,{'provider_host':'query1'}),(bad.copy(),{'provider_host':'query2'})]):
            _,info=acquire_verified_history('0939.HK',None,a,None,None)
        self.assertEqual(info['source_reconciliation_policy'],'UNRESOLVED_PROVIDER_REVISION')
        self.assertEqual(info['fields']['dividend']['different_cells'],1)
