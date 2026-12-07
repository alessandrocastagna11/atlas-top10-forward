import datetime as dt
import unittest
from unittest.mock import Mock

from eod_recovery import due_session, reconcile


class RecoveryTests(unittest.TestCase):
    def test_release_cutoff_uses_new_york_time_and_market_holidays(self):
        for utc, session in (
            ("2026-12-03T22:29:00+00:00", "2026-12-02"),
            ("2026-12-03T22:30:00+00:00", "2026-12-03"),
            ("2026-07-07T21:30:00+00:00", "2026-07-07"),
            ("2026-11-26T23:00:00+00:00", "2026-11-25"),
            ("2026-11-27T19:29:00+00:00", "2026-11-25"),
            ("2026-11-27T19:30:00+00:00", "2026-11-27"),
        ):
            self.assertEqual(due_session(dt.datetime.fromisoformat(utc)), session)

    def test_repair_only_if_publication_is_missing_and_no_run_is_active(self):
        now = dt.datetime.fromisoformat("2026-12-03T08:47:00+00:00")
        status = {"signal_engine_status": "SIGNAL_READY", "decision_session": "2026-12-02",
                  "shared_input_status": "PUBLISHED_LOSSLESS",
                  "shared_input": {"decision_session": "2026-12-02", "lossless_roundtrip_verified": True},
                  "local_eod_quote_audit": {"status": "PARTIAL_CALENDAR_COVERAGE", "stale_or_missing": {}}}
        read_runs, dispatch = Mock(), Mock()
        self.assertEqual(reconcile(now, status, read_runs, dispatch), ("VERIFIED", "2026-12-02"))
        read_runs.assert_not_called()
        dispatch.assert_not_called()
        status["local_eod_quote_audit"]["stale_or_missing"]["ASML.AS"] = "delayed"
        read_runs.return_value = [{"status": "in_progress"}]
        self.assertEqual(reconcile(now, status, read_runs, dispatch), ("ALREADY_RUNNING", "2026-12-02"))
        dispatch.assert_not_called()
        read_runs.return_value = [{"status": "completed", "conclusion": "failure"}]
        self.assertEqual(reconcile(now, status, read_runs, dispatch), ("RECOVERY_REQUESTED", "2026-12-02"))
        dispatch.assert_called_once_with()

    def test_extra_triggers_wait_before_retrying_the_same_session(self):
        now = dt.datetime.fromisoformat("2026-12-04T09:17:00+00:00")
        status = {"requested_session": "2026-12-03", "checked_at_utc": "2026-12-04T08:47:00Z"}
        runs = Mock(return_value=[{"status": "completed", "conclusion": "failure"}])
        dispatch = Mock()
        self.assertEqual(reconcile(now, status, runs, dispatch), ("WAITING_FOR_PROVIDER", "2026-12-03"))
        dispatch.assert_not_called()
        self.assertEqual(reconcile(now + dt.timedelta(minutes=15), status, runs, dispatch),
                         ("RECOVERY_REQUESTED", "2026-12-03"))
        dispatch.assert_called_once_with()

    def test_a_different_session_is_never_delayed_by_an_old_attempt(self):
        now = dt.datetime.fromisoformat("2026-12-04T09:17:00+00:00")
        status = {"requested_session": "2026-12-02", "checked_at_utc": "2026-12-04T09:16:00Z"}
        dispatch = Mock()
        self.assertEqual(reconcile(now, status, lambda: [], dispatch), ("RECOVERY_REQUESTED", "2026-12-03"))
        dispatch.assert_called_once_with()
