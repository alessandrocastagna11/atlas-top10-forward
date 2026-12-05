from datetime import datetime, timezone
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.error import URLError

from atlas_datahub.native import capture
from atlas_datahub.store import Store
from atlas_datahub.yahoo import Yahoo


class CalendarFixture:
    def session(self, listing, day):
        if listing["mic"] == "XNSE":
            return "CALENDAR_UNVERIFIED", None, None
        if listing["mic"] == "XLON":
            return "MARKET_CLOSED", None, "fixture"
        return "HEALTHY", day + "T21:00:00Z", "fixture"


class ProviderFixture:
    name = "fixture"

    async def fetch(self, request):
        if request.instrument == "FAILED":
            raise URLError("unavailable")
        return {
            "instrument": request.instrument, "session": request.session,
            "currency": request.currency, "unit": request.unit,
            "kind": "EOD", "raw_close": 10, "adjusted_close": 9,
            "available_at": "2025-11-28T22:00:00Z",
        }


class NativeTests(unittest.TestCase):
    def test_isolated_coverage_and_no_decision_dependency(self):
        import asyncio
        from unittest.mock import patch

        def listing(mic):
            return {"mic": mic, "currency": "USD", "unit": "USD"}

        plan = {
            "session": "2025-11-28",
            "listings": {"GOOD": listing("XNYS"), "FAILED": listing("XNYS"),
                         "CLOSED": listing("XLON"), "NSE": listing("XNSE")},
            "requirements": {"a": ["GOOD"], "b": ["FAILED"], "c": ["CLOSED", "NSE"]},
        }
        clock = lambda: datetime(2025, 11, 29, tzinfo=timezone.utc)
        with TemporaryDirectory() as work:
            store = Store(Path(work) / "data.db")
            with patch("atlas_datahub.acquisition.random.uniform", return_value=0):
                key = asyncio.run(capture(store, ProviderFixture(), CalendarFixture(), plan, clock=clock))
            manifest = store.status(key)
            self.assertEqual({"received": 1, "requested": 4}, manifest["coverage"])
            self.assertEqual(["FAILED"], manifest["engines"]["b"]["missing"])
            self.assertEqual("MARKET_CLOSED", manifest["listing_states"]["CLOSED"])
            self.assertEqual("CALENDAR_UNVERIFIED", manifest["listing_states"]["NSE"])
            self.assertEqual("EXECUTION_BLOCKED", manifest["engines"]["a"]["state"])
            reference = manifest["observations"]["GOOD"]
            self.assertEqual("GOOD", json.loads(store.read(reference))["instrument"])

    def test_yahoo_exact_listing_and_provider_adjustment(self):
        from types import SimpleNamespace

        payload = {"chart": {"result": [{
            "meta": {"symbol": "TEST.L", "exchangeName": "LSE", "currency": "GBp",
                     "exchangeTimezoneName": "Europe/London"},
            "timestamp": [int(datetime(2025, 11, 28, 8, tzinfo=timezone.utc).timestamp())],
            "indicators": {"quote": [{"close": [100]}], "adjclose": [{"adjclose": [90]}]},
            "events": {"dividends": {"test": {
                "date": int(datetime(2025, 11, 28, 8, tzinfo=timezone.utc).timestamp()), "amount": 10,
            }}},
        }]}}
        listing = {"ticker": "TEST.L", "timezone": "Europe/London", "exchange": "LSE", "mic": "XLON"}
        client = Yahoo({"ID": listing}, lambda code: ("GBP", 0.01),
                       opener=lambda *args, **kwargs: io.BytesIO(json.dumps(payload).encode()))
        row = client._fetch(SimpleNamespace(instrument="ID", session="2025-11-28"))
        self.assertEqual(("GBP", "GBp", 100, 90), tuple(
            row[k] for k in ("currency", "unit", "raw_close", "adjusted_close")
        ))
        self.assertEqual(10, row["corporate_actions_reported"]["dividends"][0]["amount"])
        stale = client._fetch(SimpleNamespace(instrument="ID", session="2025-12-01"))
        self.assertEqual("2025-11-28", stale["session"])
        payload["chart"]["result"][0]["meta"]["symbol"] = "ADR"
        with self.assertRaisesRegex(ValueError, "listing"):
            client._fetch(SimpleNamespace(instrument="ID", session="2025-11-28"))


class CalendarTests(unittest.TestCase):
    def test_holidays_early_close_dst_and_nse(self):
        from atlas_datahub.calendars import ExchangeCalendars
        try:
            calendars = ExchangeCalendars()
        except ImportError:
            self.skipTest("exchange-calendars integration dependency")
        ny = {"mic": "XNYS", "timezone": "America/New_York"}
        london = {"mic": "XLON", "timezone": "Europe/London"}
        self.assertEqual("MARKET_CLOSED", calendars.session(ny, "2025-11-27")[0])
        self.assertEqual("HEALTHY", calendars.session(london, "2025-11-27")[0])
        self.assertEqual("MARKET_CLOSED", calendars.session(london, "2025-08-25")[0])
        self.assertEqual("HEALTHY", calendars.session(ny, "2025-08-25")[0])
        self.assertIn("T18:00:", calendars.session(ny, "2025-11-28")[1])
        self.assertIn("T21:00:", calendars.session(ny, "2025-03-07")[1])
        self.assertIn("T20:00:", calendars.session(ny, "2025-03-10")[1])
        self.assertEqual("CALENDAR_UNVERIFIED", calendars.session({"mic": "XNSE"}, "2025-11-28")[0])
