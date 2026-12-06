from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from atlas_datahub.router import Budget,route,ProbeError
from atlas_datahub.store import Store

NOW=datetime(2026,12,6,12,tzinfo=timezone.utc)
DAY="2026-12-04"
IBM={"ticker":"IBM","mic":"XNYS","currency":"USD","unit":"USD","timezone":"America/New_York"}
JP={"ticker":"7203.T","mic":"XTKS","currency":"JPY","unit":"JPY","timezone":"Asia/Tokyo"}
class Cal:
    def session(self,l,day):
        return ("CALENDAR_UNVERIFIED",None,None) if l["mic"]=="XNSE" else ("HEALTHY",day+"T21:00:00Z","fixture")

class RouterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/"db")
        self.b=Budget(self.store)
    def test_outage_two_sources(self):
        r=route(self.b,Cal(),"IBM",IBM,DAY,None,clock=lambda:NOW,reader=lambda *a:100)
        self.assertEqual(r["result"],"FALLBACK_RAW_CORROBORATED_UNCERTIFIED")
        self.assertEqual(r["state"],"EXECUTION_BLOCKED")
        self.assertFalse(r["price_publication"])
        self.assertNotIn("raw_close",self.store.read(r["report_sha256"]).decode())
    def test_disagreement(self):
        r=route(self.b,Cal(),"IBM",IBM,DAY,None,clock=lambda:NOW,
                reader=lambda p,*a:100 if p=="alpaca" else 104)
        self.assertEqual(r["result"],"DISAGREEMENT_QUARANTINED")
    def test_single_source(self):
        r=route(self.b,Cal(),"7203.T",JP,DAY,None,clock=lambda:NOW,reader=lambda *a:100)
        self.assertEqual(r["result"],"SINGLE_SOURCE_RAW_UNCERTIFIED")
    def test_rate_and_circuit_persist(self):
        self.assertEqual(self.b.reserve("insightsentry",NOW),"RESERVED")
        b=Budget(self.store)
        self.assertEqual(b.reserve("insightsentry",NOW+timedelta(seconds=1)),"RATE_WAIT")
        b.trip("insightsentry",NOW,"HTTP_429")
        self.assertEqual(Budget(self.store).reserve("insightsentry",NOW+timedelta(minutes=1)),"CIRCUIT_OPEN")
    def test_bad_mapping_and_early(self):
        def fail(*a):self.fail("Unexpected request")
        r=route(self.b,Cal(),"IBM",dict(IBM,currency="EUR"),DAY,None,clock=lambda:NOW,reader=fail)
        self.assertEqual(r["result"],"MAPPING_UNVERIFIED")
        r=route(self.b,Cal(),"IBM",IBM,DAY,None,clock=lambda:datetime(2026,12,4,20,tzinfo=timezone.utc),reader=fail)
        self.assertEqual(r["result"],"WAITING_FOR_PUBLICATION")
    def test_both_fail(self):
        def bad(*a):raise ProbeError("HTTP_429")
        r=route(self.b,Cal(),"IBM",IBM,DAY,None,clock=lambda:NOW,reader=bad)
        self.assertEqual(r["result"],"NO_VALID_RAW_CLOSE")
    def test_stale_primary(self):
        p={"instrument":"IBM","session":"2026-12-03"}
        r=route(self.b,Cal(),"IBM",IBM,DAY,p,clock=lambda:NOW,reader=lambda *a:100)
        self.assertEqual(r["result"],"PRIMARY_QUARANTINED")
