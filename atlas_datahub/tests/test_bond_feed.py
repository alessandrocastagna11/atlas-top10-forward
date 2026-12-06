import unittest
from datetime import datetime,timezone
from atlas_datahub.bond_feed import normalize
C={"mapping_state":"REVIEWED_SOURCE_SCHEMA","columns":{x:x for x in ("isin","price","currency","timestamp","venue","trade_id","price_notation")},
   "delimiter":";","allowed_venues":["MOTX"],"percent_notation_values":["PCT"]}
HEAD="isin;price;currency;timestamp;venue;trade_id;price_notation\n"
ROW="IT0005416570;98.5;EUR;2026-12-04T15:00:00Z;MOTX;1;PCT\n"
NOW=datetime(2026,12,6,tzinfo=timezone.utc)
class FeedTests(unittest.TestCase):
    def test_reference_only(self):
        r=normalize((HEAD+ROW).encode(),C,NOW)
        self.assertEqual(r["records"][0]["basis"],"DELAYED_LAST_TRADE_UNQUALIFIED")
    def test_unreviewed(self):
        with self.assertRaises(ValueError):normalize((HEAD+ROW).encode(),dict(C,mapping_state="UNKNOWN"),NOW)
    def test_conflict(self):
        r=normalize((HEAD+ROW+ROW.replace("98.5","99")).encode(),C,NOW)
        self.assertEqual(len(r["records"]),0)
    def test_future(self):
        with self.assertRaises(ValueError):normalize((HEAD+ROW.replace("12-04","12-07")).encode(),C,NOW)
