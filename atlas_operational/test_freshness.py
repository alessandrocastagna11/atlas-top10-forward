from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import Mock, patch

from freshness import GitHub, MONITOR, PAC, V4, check, observe, retry_decision, session_due


NOW = datetime(2026, 12, 1, 9, 8, tzinfo=timezone.utc)
OLD_SESSION = "2026-11-27"
EXPECTED = "2026-11-30"


def confidence_report(session):
    return {
        "decision_session": session,
        "signal_engine_status": "SIGNAL_READY",
        "shared_input_status": "PUBLISHED_LOSSLESS",
        "shared_input": {
            "decision_session": session,
            "lossless_roundtrip_verified": True,
            "sha256": "a" * 64,
        },
    }


def pac_report(session, *, market_session=None, health="DEGRADED_MACRO"):
    return {
        "ledger_session": session,
        "market_session": market_session or session,
        "source_quality": {
            "pipeline_health": health,
            "audit_ledger_aligned": not market_session or market_session == session,
            "macro_quality": "MACRO_PROXY_STALE",
            "observed_macro_month": "2026-09",
        },
    }


def run(at, *, status="completed", event="schedule", updated=None):
    return {
        "created_at": at.isoformat(),
        "updated_at": (updated or at).isoformat(),
        "status": status,
        "event": event,
    }


class Sessions(unittest.TestCase):
    def test_confidence_uses_ny_cutoff_not_date_of_report(self):
        before = datetime(2026, 11, 30, 22, 29, tzinfo=timezone.utc)
        self.assertEqual(session_due(before, "XNYS")[0], OLD_SESSION)
        self.assertEqual(session_due(before + timedelta(minutes=1), "XNYS")[0], EXPECTED)

    def test_nyse_holiday_and_daylight_saving(self):
        thanksgiving = datetime(2026, 11, 26, 23, tzinfo=timezone.utc)
        self.assertEqual(session_due(thanksgiving, "XNYS")[0], "2026-11-25")
        summer = datetime(2026, 7, 6, 21, 30, tzinfo=timezone.utc)
        self.assertEqual(session_due(summer, "XNYS")[0], "2026-07-06")

    def test_xetra_local_close_and_grace_period(self):
        before = datetime(2026, 11, 30, 17, 59, tzinfo=timezone.utc)
        self.assertEqual(session_due(before, "XETR")[0], OLD_SESSION)
        self.assertEqual(session_due(before + timedelta(minutes=1), "XETR")[0], EXPECTED)


class Freshness(unittest.TestCase):
    def test_old_v4_snapshot_is_stale_even_when_report_was_successful(self):
        observation = observe(V4, confidence_report(OLD_SESSION), NOW)
        self.assertFalse(observation.fresh)
        self.assertEqual((observation.expected, observation.published), (EXPECTED, OLD_SESSION))

    def test_v4_accepts_only_matching_verified_bundle(self):
        report = confidence_report(EXPECTED)
        self.assertTrue(observe(V4, report, NOW).fresh)
        for key, value in (("lossless_roundtrip_verified", False), ("decision_session", OLD_SESSION), ("sha256", "")):
            with self.subTest(key=key):
                altered = {**report, "shared_input": {**report["shared_input"], key: value}}
                self.assertFalse(observe(V4, altered, NOW).fresh)
        self.assertFalse(observe(V4, confidence_report("2026-12-01"), NOW).fresh)

    def test_pac_macro_is_reported_without_relaunch_for_a_current_nav(self):
        current = observe(PAC, pac_report(EXPECTED), NOW)
        self.assertTrue(current.fresh)
        self.assertIn("2026-09", current.note)
        self.assertFalse(observe(PAC, pac_report(OLD_SESSION, health="BLOCKED"), NOW).fresh)
        self.assertFalse(observe(PAC, pac_report(OLD_SESSION, market_session=EXPECTED), NOW).fresh)

    def test_monitor_uses_elapsed_time_and_rejects_future_timestamp(self):
        for delta, expected in ((45, True), (46, False), (-1, False)):
            with self.subTest(age=delta):
                report = {"finished_at_utc": (NOW - timedelta(minutes=delta)).isoformat()}
                self.assertEqual(observe(MONITOR, report, NOW).fresh, expected)


class Retries(unittest.TestCase):
    def setUp(self):
        self.observed = observe(V4, confidence_report(OLD_SESSION), NOW)
        self.api = Mock()
        self.api.report.return_value = confidence_report(OLD_SESSION)
        self.api.runs.return_value = []

    def test_dry_run_never_calls_workflow_api(self):
        fresh, message = check(self.api, V4, NOW, dispatch=False)
        self.assertFalse(fresh)
        self.assertIn("audit only", message)
        self.api.runs.assert_not_called()
        self.api.dispatch.assert_not_called()

    def test_stale_snapshot_requests_existing_producer_but_stays_pending(self):
        fresh, message = check(self.api, V4, NOW, dispatch=True)
        self.assertFalse(fresh)
        self.assertIn(V4.workflow, message)
        self.api.dispatch.assert_called_once_with(V4)

    def test_fresh_snapshot_stops_retries(self):
        self.api.report.return_value = confidence_report(EXPECTED)
        self.assertTrue(check(self.api, V4, NOW, dispatch=True)[0])
        self.api.runs.assert_not_called()
        self.api.dispatch.assert_not_called()

    def test_recent_and_queued_runs_block_retry(self):
        self.assertIn("queued", retry_decision(V4, self.observed, [
            run(NOW - timedelta(hours=4), status="queued"),
        ], NOW))
        self.assertIn("45 minutes", retry_decision(V4, self.observed, [
            run(NOW - timedelta(hours=2), updated=NOW - timedelta(minutes=1)),
        ], NOW))

    def test_post_close_grace(self):
        early = self.observed.retry_since + timedelta(minutes=10)
        self.assertIn("grace period", retry_decision(V4, self.observed, [], early))

    def test_dispatch_budget_is_per_expected_session_and_ignores_cron(self):
        first = self.observed.retry_since
        previous = run(first - timedelta(minutes=1), event="workflow_dispatch")
        same = run(first + timedelta(hours=2), event="workflow_dispatch")
        other = run(first + timedelta(hours=3), event="workflow_dispatch")
        cron = run(first + timedelta(hours=3), event="schedule")
        self.assertIsNone(retry_decision(V4, self.observed, [previous, same, cron], NOW))
        self.assertIn("limit", retry_decision(V4, self.observed, [same, other], NOW))

    def test_api_uses_existing_workflow_dispatch_with_an_explicit_ref(self):
        github = GitHub("owner/atlas", "main", "test-token")
        with patch("freshness.urllib.request.urlopen") as send:
            github.dispatch(V4)
        request = send.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertTrue(request.full_url.endswith(f"/actions/workflows/{V4.workflow}/dispatches"))
        self.assertEqual(json.loads(request.data), {"ref": "main"})


if __name__ == "__main__":
    unittest.main()
