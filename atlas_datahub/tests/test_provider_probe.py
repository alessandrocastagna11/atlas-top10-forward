import unittest
from atlas_datahub.provider_probe import massive, alpaca, insights, compare, epoch_day, ProbeError, NY

DAY = "2026-12-04"
Q = {"close_eur": {"IBM": 100, "G::7203.T": 20},
     "ticker_price_dates": {"IBM": DAY, "G::7203.T": DAY},
     "fx_units_per_eur_asof": {"USD": 1.1, "JPY": 150}}

class ProviderProbeTests(unittest.TestCase):
    def test_massive_one_call_and_no_prices(self):
        def get(url, params, headers):
            self.assertEqual(params["adjusted"], "false")
            return {"status": "OK", "results": [{"T": "IBM", "c": 110, "t": 1796360400000}]}
        result = massive(["IBM"], DAY, Q, "dummy", get)
        self.assertEqual(result["symbols"]["IBM"], "WITHIN_1_PERCENT")
        self.assertEqual(result["requests"], 1)
    def test_massive_class_share_mapping(self):
        def get(url, params, headers):
            return {"status": "OK", "results": [{"T": "BRK.B", "c": 110, "t": 1796360400000}]}
        q = {"close_eur": {"BRK-B": 100}, "ticker_price_dates": {"BRK-B": DAY},
             "fx_units_per_eur_asof": {"USD": 1.1}}
        self.assertEqual(massive(["BRK-B"], DAY, q, "x", get)["symbols"]["BRK-B"], "WITHIN_1_PERCENT")
    def test_insights_pacing(self):
        waits = []
        def get(url, params, headers):
            code = "NSE:TCS" if "TCS" in url else "NSE:RELIANCE"
            return {"code": code, "bar_type": "1D", "series": [{"time": 1796360400, "close": 100}]}
        result = insights({}, {"RELIANCE.NS", "TCS.NS"}, Q, "x", get, waits.append)
        self.assertEqual(result["requests"], 2)
        self.assertEqual(waits, [13])
    def test_alpaca_raw_session(self):
        def get(url, params, headers):
            self.assertEqual(params["feed"], "sip")
            self.assertEqual(params["adjustment"], "raw")
            return {"bars": {"IBM": [{"t": DAY+"T05:00:00Z", "c": 110}]}, "next_page_token": None}
        self.assertEqual(alpaca(["IBM"], DAY, Q, "x", "y", get)["symbols"]["IBM"], "WITHIN_1_PERCENT")
    def test_insights_india_stays_unverified(self):
        def get(url, params, headers):
            return {"code": "NSE:RELIANCE", "bar_type": "1D", "series": [{"time": 1796360400, "close": 100}]}
        result = insights({}, {"RELIANCE.NS"}, Q, "x", get)
        self.assertEqual(result["symbols"]["RELIANCE.NS"], "CALENDAR_UNVERIFIED_DATA_PRESENT")
    def test_no_credentials_no_request(self):
        self.assertEqual(massive(["IBM"], DAY, Q, None)["requests"], 0)
    def test_compare_rejects_bad_price(self):
        with self.assertRaises(ProbeError):
            compare(float("nan"), 100)
    def test_compare_detects_disagreement(self):
        self.assertEqual(compare(120, 100), "REVIEW_DIFFERENCE")
