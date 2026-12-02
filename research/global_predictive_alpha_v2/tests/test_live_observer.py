import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from research.global_predictive_alpha_v2 import live_observer as live


class ObservationTests(unittest.TestCase):
    def test_calendar_excludes_in_progress_session_weekends_and_holidays(self):
        examples = {
            "2026-12-02T20:59:59+00:00": date(2026, 12, 1),
            "2026-12-02T21:00:00+00:00": date(2026, 12, 2),
            "2026-11-26T21:00:00+00:00": date(2026, 11, 25),
            "2026-11-27T18:00:00+00:00": date(2026, 11, 27),
            "2026-11-28T15:00:00+00:00": date(2026, 11, 27),
        }
        for instant, expected in examples.items():
            with self.subTest(instant=instant):
                self.assertEqual(live.closed_session(datetime.fromisoformat(instant)), expected)

    def test_publishes_initial_cash_and_keeps_first_signal_on_retry(self):
        instant = datetime.fromisoformat("2026-12-02T19:00:00+00:00")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            signal = {"session": "2026-12-01", "top": [{"symbol": "TEST", "rank": 1}], "ranking": []}
            with patch.object(live, "calculate_signal", return_value=signal) as calc:
                report = live.observe(root, instant)
                self.assertEqual(live.observe(root, instant), report)
                calc.assert_called_once_with(date(2026, 12, 1))
            self.assertEqual(report["status"], "OBSERVING_SIGNALS")
            self.assertEqual(report["portfolio"], {"cash_eur": 10000, "orders_total": 0, "positions_count": 0})
            self.assertFalse(report["real_money_authorized"])
            self.assertEqual(live.read_document(root / "signals/2026-12-01.json")[0], signal)
            with self.assertRaisesRegex(ValueError, "rewind"):
                live.observe(root, datetime.fromisoformat("2026-12-01T19:00:00+00:00"))

    def test_missing_new_data_does_not_repeat_yesterdays_signal_as_new(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            past = datetime.fromisoformat("2026-12-02T19:00:00+00:00")
            now = datetime.fromisoformat("2026-12-03T19:00:00+00:00")
            signal = {"session": "2026-12-01", "top": []}
            with patch.object(live, "calculate_signal", return_value=signal):
                live.observe(root, past)
            with patch.object(live, "calculate_signal", side_effect=ValueError("test missing input")):
                waiting = live.observe(root, now)
            self.assertEqual(waiting["status"], "WAITING_FOR_INPUT")
            self.assertEqual(waiting["requested_session"], "2026-12-02")
            self.assertEqual(waiting["signal"], signal)
            self.assertFalse((root / "signals/2026-12-02.json").exists())

    def test_existing_reports_use_a_complete_ranking_without_replacing_the_first_signal(self):
        day = date(2026, 12, 1)
        frozen = {"session": day.isoformat(), "archive_sha256": "a", "roster_sha256": "b",
                  "active_count": 300, "eligible_count": 300, "top": [{"symbol": "AAA", "rank": 1}]}
        recalculated = {**frozen, "ranking": [{"symbol": "AAA", "rank": 1}], "computed_at_utc": "then", "evidence": {}}
        with patch.object(live, "calculate_signal", return_value=recalculated) as calc:
            complete = live.complete_existing_signal(day, frozen, None)
            self.assertEqual(live.complete_existing_signal(day, frozen, complete), complete)
            calc.assert_called_once_with(day)
        self.assertNotIn("ranking", frozen)
        self.assertEqual(complete["ranking"], recalculated["ranking"])
        self.assertEqual(complete["ranking_verified_at_utc"], "then")
        with patch.object(live, "calculate_signal", return_value={**recalculated, "archive_sha256": "different"}):
            self.assertEqual(live.complete_existing_signal(day, frozen, None), frozen)


if __name__ == "__main__":
    unittest.main()
