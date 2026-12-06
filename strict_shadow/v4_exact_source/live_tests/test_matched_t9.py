import unittest,dataclasses
from unittest.mock import patch
import pandas as pd
import live_model as lm
from test_fifo_35_calendar_days import StrictLotAgeTests
from equivalence_candidate import compare_financial

class MatchedT9FinancialTests(unittest.TestCase):
    def test_reference_core_financial_identity_with_flex35(self):
        args,kw=StrictLotAgeTests().make_case()
        args=list(args)
        args[5]=pd.Series(.025,index=args[0].close_eur.index)
        # Exercise dividends, withholding, loss ledger, interest and stamp.
        raw=args[8]
        raw.distribution_eur_per_share.loc['2026-01-08','AAA']=1.5
        raw.taxable_distribution.loc['2026-01-08','AAA']=True
        kw=dict(kw);kw.pop('liquidate_on_final_session')
        ref=lm.t9.simulate_tax_aware(*args,**kw)
        with patch.object(lm.live_sim,'flex35',return_value=True):
            actual=lm.live_sim.simulate_tax_aware(*args,**kw,liquidate_on_final_session=True)
        proof=compare_financial(ref,actual)
        self.assertGreater(proof['orders'],1)
        self.assertGreater(actual.interest_tax_eur,0)
        self.assertGreater(actual.stamp_duty_eur,0)
        self.assertGreater(actual.italian_dividend_tax_eur,0)
    def test_continuing_account_has_no_terminal_liquidation(self):
        args,kw=StrictLotAgeTests().make_case()
        args=list(args);args[4]=pd.Series(1.,index=args[0].close_eur.index)
        result=lm.live_sim.simulate_tax_aware(*args,**kw)
        self.assertNotIn('end_of_test',result.orders.reason.tolist())
    def test_migration_seed_does_not_force_buy(self):
        args,kw=StrictLotAgeTests().make_case()
        result=lm.live_sim.simulate_tax_aware(*args,**kw,seed_cash_session=True,prior_weekly_decisions=1)
        if len(result.orders):
            self.assertTrue((result.orders.date>pd.Timestamp(args[9])).all())
    def test_cash_capped_buy_respects_normal_floor(self):
        args,kw=StrictLotAgeTests().make_case()
        args=list(args);args[10]=500.
        result=lm.live_sim.simulate_tax_aware(*args,**kw,minimum_normal_order_eur=600.)
        self.assertTrue(result.orders.empty)
