import unittest
from atlas_datahub.bond_catalog import catalog,auctions,kind_of,as_date
class CatalogTests(unittest.TestCase):
    def test_strict_scope(self):
        self.assertIsNone(kind_of("BTP Italia","BTP Italia"))
        self.assertIsNone(kind_of("BTP","BTP Valore"))
        self.assertEqual(kind_of("BOT","BOT"),"BOT")
    def test_catalog(self):
        r=[["IT0005416570","BTP TF","BTP","15/07/2020","15/09/2027","F",1000000,.475],
           ["IT0005744930","BOT","BOT","13/11/2026","12/11/2027","",1000000,""]]
        data,stats=catalog(r,0,"2026-11-30")
        self.assertEqual(stats["supported_counts"],{"BTP":1,"BOT":1})
        self.assertIsNone(data[0]["coupon_annual_pct"])
        self.assertEqual(data[1]["coupon_annual_pct"],"0")
    def test_auction_not_secondary(self):
        r=["10/11/2026","13/11/2026","IT0005744930",1,"O","BOT","12/11/2027",1,"BOT",0,0,0,0,0,97,3.1,"",10]
        data,_=auctions([r],0,"2026-11-30")
        self.assertEqual(data[0]["basis"],"AUCTION_RESULT_NOT_SECONDARY_QUOTE")

    def test_explicit_zero_coupon_label(self):
        r=[["IT0005744930","BOT","BOT","13/11/2026","12/11/2027","",1000000,"zero coupon"]]
        data,stats=catalog(r,0,"2026-11-30")
        self.assertEqual(stats["supported_counts"],{"BOT":1})
        self.assertEqual(data[0]["current_semester_coupon_source_value"],"0")
