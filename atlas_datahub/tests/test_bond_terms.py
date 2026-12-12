import unittest
from datetime import date
from atlas_datahub.bond_catalog import annual_coupon
from atlas_datahub.bond_calendar import calendar_view
class TermsTests(unittest.TestCase):
    def test_annual_coupon(self):
        self.assertEqual(annual_coupon("BTP 0,95% 16.7.2020 - 15.9.2027","0.475"),"0.95")
        self.assertIsNone(annual_coupon("BTP 0,95% 16.7.2020 - 15.9.2027","0.95"))
        self.assertIsNone(annual_coupon("BTP Italia 4%","2"))
    def test_planned_not_confirmed(self):
        r=calendar_view(date(2026,12,6),[])
        self.assertEqual(len(r["scheduled"]),6)
        self.assertEqual(r["state"],"SCHEDULE_ONLY_NOT_CONFIRMED")
        self.assertEqual(calendar_view(date(2027,1,1),[])["scheduled"],[])
