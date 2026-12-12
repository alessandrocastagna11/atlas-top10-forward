import unittest
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from atlas_datahub.tests.test_bonds import BTP,BOT
from atlas_datahub.bond_fiscal import fiscal_scenario,tariff
from atlas_datahub.bond_risk import stress
from atlas_datahub.bond_refresh import target,Refresh
from atlas_datahub.bonds import BondStore,D

class FiscalTests(unittest.TestCase):
    def test_tariff_limits(self):
        self.assertEqual(tariff(D(10000),{"percent":.2,"min":5,"max":18}),D(18))
        self.assertEqual(tariff(D(1000),{"percent":.2,"min":5}),D(5))
    def test_btp_benchmark_net_accrual(self):
        r=fiscal_scenario(dict(BTP,settlement="2026-06-15",tax_mode="BTP_COUPON_ONLY_BENCHMARK"))
        self.assertEqual(r["net_accrued"],"87.50")
        self.assertEqual(r["net_outlay"],"10087.50")
    def test_bot_primary_advance(self):
        r=fiscal_scenario(dict(BOT,tax_mode="BOT_PRIMARY_ISSUE",issue_date=BOT["settlement"],issue_price=BOT["price"]))
        self.assertEqual(r["purchase_tax_adjustment"],"35.78")
        self.assertEqual(r["net_cashflows"][-1]["net"],"10000.00")
    def test_broker_signed_credit_and_bollo(self):
        a=dict(BTP,fiscal={"net_accrued":0,"purchase_tax_adjustment":-10,"coupon_tax":25,
            "redemption_income_tax":20,"redemption_gain_tax":5,"used_gain_tax_credit":5},
            bollo_payments=[{"date":"2026-12-31","amount":20}])
        r=fiscal_scenario(a)
        self.assertEqual(r["net_outlay"],"9990.00")
        self.assertEqual(r["bollo_total"],"20.00")
        self.assertIsNone(r["net_xirr_after_bollo_pct"])
        self.assertEqual(r["net_cashflows"][-1]["net"],"10155.00")
    def test_missing_data_fail_closed(self):
        with self.assertRaises((KeyError,ValueError)):fiscal_scenario(BTP)
        with self.assertRaises(ValueError):fiscal_scenario(dict(BOT,tax_mode="BOT_PRIMARY_ISSUE",issue_date="2026-12-03",issue_price=BOT["price"]))
class RiskTests(unittest.TestCase):
    def test_reprice_and_signs(self):
        r=stress(BTP)
        self.assertEqual(r["dirty_value"],"10000.00")
        self.assertEqual(r["scenarios"][3]["change_pct"],0)
        self.assertGreater(r["scenarios"][0]["change_pct"],0)
        self.assertLess(r["scenarios"][-1]["change_pct"],0)
        self.assertGreater(r["convexity"],0)
class RefreshTests(unittest.TestCase):
    def test_weekend_and_close(self):
        self.assertEqual(target(datetime(2026,12,6,12,tzinfo=timezone.utc)),("2026-12-04","PREVIOUS_TRADING_DAY"))
        self.assertEqual(target(datetime(2026,12,7,18,tzinfo=timezone.utc)),("2026-12-07","SINCE_PREVIOUS_TRADING_DAY"))
        self.assertEqual(target(datetime(2026,12,24,18,tzinfo=timezone.utc))[0],"2026-12-23")
        self.assertEqual(target(datetime(2026,12,8,18,tzinfo=timezone.utc))[0],"2026-12-08")
        with self.assertRaises(ValueError):target(datetime(2028,1,1,tzinfo=timezone.utc))
    def test_persistent_lease_and_completion(self):
        with TemporaryDirectory() as work:
            path=Path(work)/"db";s=Refresh(BondStore(path));now=datetime(2026,12,6,12,tzinfo=timezone.utc)
            owner,_=s.claim("2026-12-04",now)
            self.assertEqual(Refresh(BondStore(path)).claim("2026-12-04",now)[1],"LEASE_OR_BACKOFF")
            s.finish("2026-12-04",owner,now,"COMPLETE","fixture")
            self.assertEqual(Refresh(BondStore(path)).claim("2026-12-04",now)[1],"ALREADY_CAPTURED")
    def test_retry_limit(self):
        with TemporaryDirectory() as work:
            s=Refresh(BondStore(Path(work)/"db"));now=datetime(2026,12,6,12,tzinfo=timezone.utc)
            for i in range(3):
                t=now+timedelta(minutes=20*i);owner,_=s.claim("2026-12-04",t);self.assertIsNotNone(owner)
                s.finish("2026-12-04",owner,t,"DEGRADED")
            self.assertEqual(s.claim("2026-12-04",now+timedelta(hours=2))[1],"RETRY_LIMIT")
