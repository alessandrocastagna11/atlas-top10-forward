from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_datahub.macro import capture_original
from atlas_datahub.store import Store


class PACFixture:
    def previous_month_key(self, session):
        return "2026-11"

    def add_months(self, month, delta):
        return f"2026-{11 + delta:02d}"

    def fred_monthly(self, series):
        if series == "BAA":
            raise TimeoutError("provider URL is intentionally omitted from the report")
        return {"2026-10": 3.0, "2026-11": 4.0, "2026-12": 99.0}

    def french_daily_rf_monthly(self):
        return {"2026-11": 2.0}

    def french_six_monthly(self):
        return {"2026-09": [0.1] * 6, "2026-11": [0.2] * 6}


class MacroTests(unittest.TestCase):
    def test_partial_provider_failure_and_missing_breadth_month(self):
        import json
        with TemporaryDirectory() as work:
            store = Store(Path(work) / "macro.db")
            key = capture_original(store, PACFixture(), {
                "breadth_return_months": 3, "stress_min_history_months": 1,
            }, "2026-12-04")
            snapshot = store.status(key)
            self.assertEqual("MACRO_DEGRADED", snapshot["macro_state"])
            self.assertEqual("TimeoutError", snapshot["sources"]["BAA"]["error_type"])
            self.assertTrue(snapshot["component_coverage"]["rates"])
            self.assertFalse(snapshot["component_coverage"]["breadth"])
            self.assertFalse(snapshot["component_coverage"]["credit"])
            aaa = json.loads(store.read(snapshot["observations"]["AAA"]))
            self.assertNotIn("2026-12", aaa["values"])
