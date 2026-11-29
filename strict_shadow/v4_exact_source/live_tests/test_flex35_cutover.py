"""FLEX35 cutover regressions; no changes to signal/factor/market data code."""
import datetime as dt, sys, unittest, copy
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import paper_account as pa
import holding_policy as hp
import live_model, live_simulator
from test_fifo_35_calendar_days import StrictLotAgeTests
from test_nav_fifo_pending import fresh,tm

class Flex35Tests(unittest.TestCase):
    def test_policy_cutover(self):
        self.assertFalse(hp.flex35('2026-11-27'))
        self.assertTrue(hp.flex35('2026-11-30'))
        self.assertEqual(hp.policy_metadata('2026-11-30')['ordinary_rotation_min_hold_calendar_days'],35)
        self.assertEqual(hp.policy_metadata('2026-11-30')['absolute_lot_holding_calendar_days'],0)
        self.assertIsNone(hp.policy_metadata('2026-11-30')['max_monthly_orders'])

    def test_legacy_and_new_risk_sale_and_no_cap(self):
        s=fresh()
        self.assertTrue(pa.buy(s,'KO',1000.,100.,'2026-11-09',tm('2026-11-10'),'2026-11-09','EOD'))
        self.assertTrue(pa.buy(s,'KO',1000.,200.,'2026-11-16',tm('2026-11-17'),'2026-11-16','EOD'))
        self.assertTrue(pa.buy(s,'ABBV',1000.,100.,'2026-11-23',tm('2026-11-24'),'2026-11-23','EOD'))
        self.assertTrue(pa.buy(s,'JNJ',1000.,100.,'2026-11-23',tm('2026-11-24'),'2026-11-23','EOD'))
        self.assertEqual(len(s['orders']),4)
        committed=copy.deepcopy(s['orders'])
        self.assertFalse(pa.sell(s,'KO',1500.,150.,'2026-11-27',tm('2026-11-30'),'2026-11-27','EOD','weekly_risk_reduction_35day_guarded'))
        self.assertFalse(pa.sell(s,'KO',1500.,150.,'2026-11-30',tm('2026-12-01'),'2026-11-30','STALE_LAST_RECORDED_EOD','weekly_risk_reduction_35day_guarded'))
        # A weekend cannot generate a fill even after the policy cutover.
        self.assertFalse(pa.sell(s,'KO',1500.,150.,'2026-11-30',tm('2026-12-05'),'2026-12-04','EOD','weekly_risk_reduction_35day_guarded'))
        initial_lots=copy.deepcopy(s['holdings']['KO']['lots'])
        self.assertTrue(pa.sell(s,'KO',1500.,150.,'2026-11-30',tm('2026-12-01'),'2026-11-30','EOD','weekly_risk_reduction_35day_guarded'))
        sold=s['orders'][-1]
        left=sold['shares'];basis=0.
        for lot in initial_lots:
            take=min(left,lot['shares'])
            basis+=take/lot['shares']*lot['cost_basis_eur'];left-=take
        gain=sold['shares']*sold['execution_price_eur']-sold['fee_eur']-basis
        self.assertAlmostEqual(sold['capital_gains_tax_eur'],max(0.,gain)*pa.TAX_RATE)
        self.assertEqual(s['orders'][:4],committed)
        pa.validate_state(s)
        p=pa.generate_portfolio(s,{'decision_session':'2026-11-30','close_eur':{'KO':150.,'ABBV':100.,'JNJ':100.}}, {},tm('2026-12-01'))
        self.assertEqual(p['absolute_lot_holding_calendar_days'],0)
        self.assertTrue(all(x['locked_shares']==0 for x in p['holdings']))

    def test_new_rotation_uses_frozen_target_without_lot_veto(self):
        s=fresh()
        pa.buy(s,'KO',1000.,100.,'2026-11-09',tm('2026-11-10'),'2026-11-09','EOD')
        pa.buy(s,'KO',1000.,120.,'2026-11-23',tm('2026-11-24'),'2026-11-23','EOD')
        targets=[{'ticker':'ABBV','weight_pct':12.}]
        q={'decision_session':'2026-12-15','close_eur':{'KO':120.,'ABBV':100.}}
        result=pa.execute_or_defer_five_week_rebalance(s,targets,'2026-12-14',q,tm('2026-12-16'))
        self.assertTrue(result['completed'])
        self.assertNotIn('KO',s['holdings'])
        self.assertIn('ABBV',s['holdings'])
        pa.validate_state(s)

    def test_simulator_risk_sale_after_cutover_and_legacy_prefix(self):
        # Same synthetic engine and exact arithmetic as legacy tests, with
        # only date origin moved so the identical risk signal crosses cutover.
        args,kw=StrictLotAgeTests().make_case()
        args=list(args)
        offset=pd.Timedelta(days=322)
        # 322 is a multiple of seven: retain identical weekly execution days.
        def shifted(x):
            if isinstance(x,(pd.Series,pd.DataFrame)):
                y=x.copy();y.index=y.index+offset;return y
            return x
        args[0]=SimpleNamespace(close_eur=shifted(args[0].close_eur))
        for i in [1,2,3,4,5]:args[i]=shifted(args[i])
        raw=args[8]
        args[8]=live_model.t9.RawMarketData(open_eur=shifted(raw.open_eur),close_eur=shifted(raw.close_eur),
            distribution_eur_per_share=shifted(raw.distribution_eur_per_share),taxable_distribution=shifted(raw.taxable_distribution),events=raw.events)
        args[9]=str((pd.Timestamp(args[9])+offset).date())
        kw['weekly_risk_overlay']=shifted(kw['weekly_risk_overlay'])
        with patch('holding_policy.FLEX35_FROM',dt.date(2028,1,1)):
            legacy=live_simulator.simulate_tax_aware(*args,**kw)
        current=live_simulator.simulate_tax_aware(*args,**kw)
        self.assertEqual(current.strict_hold_calendar_days,0)
        a=legacy.orders.loc[pd.to_datetime(legacy.orders.decision_date)<pd.Timestamp(hp.FLEX35_FROM)].reset_index(drop=True)
        b=current.orders.loc[pd.to_datetime(current.orders.decision_date)<pd.Timestamp(hp.FLEX35_FROM)].reset_index(drop=True)
        pd.testing.assert_frame_equal(a,b)
        self.assertTrue((current.realized_lots.calendar_days<35).any())
        self.assertTrue((legacy.realized_lots.calendar_days>=35).all())

if __name__=='__main__':unittest.main()
