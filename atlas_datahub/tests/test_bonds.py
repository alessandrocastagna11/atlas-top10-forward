from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import json
import unittest
import zipfile
from atlas_datahub.bonds import (simulate,isin_valid,schedule,discover,archive_inventory,
                                validate_quote,BondStore,PAGES)

BTP={"kind":"BTP","isin":"IT0005416570","settlement":"2026-03-15","maturity":"2027-09-15",
     "nominal":10000,"price":100,"coupon_pct":4,"fee":0}
BOT={"kind":"BOT","isin":"IT0005744930","settlement":"2026-12-04","maturity":"2027-11-12",
     "nominal":10000,"price":97.138,"coupon_pct":0,"fee":0}
class BondTests(unittest.TestCase):
    def test_isin(self):
        self.assertTrue(isin_valid(BTP["isin"]));self.assertTrue(isin_valid(BOT["isin"]))
        self.assertFalse(isin_valid("IT0005416571"))
    def test_par_coupon(self):
        r=simulate(BTP)
        self.assertEqual(len(r["cashflows"]),3)
        self.assertEqual(r["cashflows"][0]["coupon_gross"],"200.00")
        self.assertEqual(r["cashflows"][0]["coupon_net"],"175.00")
        self.assertAlmostEqual(r["gross_xirr_pct"],4.04,delta=.03)
        self.assertAlmostEqual(r["net_xirr_pct"],3.53,delta=.03)
    def test_accrued_and_fee(self):
        r=simulate(dict(BTP,settlement="2026-06-15",fee=5))
        self.assertEqual(r["gross_accrued"],"100.00")
        self.assertEqual(r["gross_outlay"],"10105.00")
    def test_bot(self):
        r=simulate(BOT)
        self.assertEqual(len(r["cashflows"]),1)
        self.assertEqual(r["gross_outlay"],"9713.80")
        self.assertEqual(r["cashflows"][0]["coupon_gross"],"0.00")
        self.assertLess(r["net_xirr_pct"],r["gross_xirr_pct"])
    def test_bot_tax_override(self):
        r=simulate(dict(BOT,actual_tax={"purchase":30,"coupon":0,"redemption":0}))
        self.assertEqual(r["net_outlay"],"9743.80")
        self.assertEqual(r["cashflows"][0]["net"],"10000.00")
    def test_unsupported(self):
        for x in (dict(BTP,kind="BTP_VALORE"),dict(BTP,nominal=1500),dict(BOT,coupon_pct=3),dict(BTP,price=float("nan"))):
            with self.assertRaises(ValueError):simulate(x)
    def test_month_end(self):
        dates,f=schedule(date(2026,2,28),date(2027,8,31),2,True)
        self.assertEqual(dates,[date(2026,8,31),date(2027,2,28),date(2027,8,31)])
        self.assertEqual(f,Decimal(0))
    def test_quote_freshness(self):
        q={"kind":"BOT","isin":BOT["isin"],"currency":"EUR","basis":"MOT_REFERENCE","session":"2026-12-04","price":97.138,"source":"manual test"}
        self.assertEqual(validate_quote(q,date(2026,12,6))["state"],"OLDER_REFERENCE_NOT_CURRENT")
        with self.assertRaises(ValueError):validate_quote(q,date(2026,12,3))
    def test_notice_classification(self):
        html='<a href="documenti/one.pdf">Annuncio del 30.11.2026 - Riacquisto</a><a href="documenti/two.pdf">Annuncio del 24.11.2026 - Emissione</a><a href="https://evil.example/x.pdf">Annuncio del 01.12.2026 - Emissione</a>'
        r=discover(html,"announcements")
        self.assertEqual([x["kind"] for x in r],["REPURCHASE_NOTICE","ISSUANCE_NOTICE"])
    def test_archive_inventory(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("catalog.csv","a;b")
        self.assertEqual(archive_inventory(b.getvalue())["members"][0]["name"],"catalog.csv")
    def test_store_reopen(self):
        with TemporaryDirectory() as work:
            p=Path(work)/"bonds.db";s=BondStore(p)
            a=s.save("simulation",simulate(BTP))
            self.assertEqual(a,BondStore(p).save("simulation",simulate(BTP)))
            self.assertEqual(json.loads(s.store.read(a))["state"],"EXECUTION_BLOCKED")
