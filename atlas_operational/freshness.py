"""Check the published Atlas PAPER inputs and retry the existing workflows."""
import argparse
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import urllib.parse
import urllib.request
from urllib.error import URLError
from zoneinfo import ZoneInfo

import exchange_calendars as calendars


UTC = timezone.utc
NEW_YORK = ZoneInfo("America/New_York")
ROME = ZoneInfo("Europe/Rome")
RETRY_GRACE = timedelta(minutes=25)
RETRY_COOLDOWN = timedelta(minutes=45)
MAX_RETRIES_PER_SESSION = 2


@dataclass(frozen=True)
class Target:
    name: str
    workflow: str
    branch: str
    report_path: str


V4 = Target(
    "Confidence70", "atlas-v4-exact-forward.yml", "atlas-v4-confidence70-live-paper",
    "strict_shadow/v4_exact_source/forward/latest_status.json",
)
PAC = Target(
    "ETF PAC V2.3", "atlas-etf-pac-dispatcher.yml", "atlas-etf-pac-paper",
    "atlas_etf_pac/reports/latest_quote_audit.json",
)
MONITOR = Target(
    "Monitor", "atlas-market-data-monitor.yml", "atlas-market-data-live",
    "atlas_market_data/latest_status.json",
)


@dataclass(frozen=True)
class Observation:
    expected: str
    published: str
    fresh: bool
    retry_since: datetime
    note: str = ""


def session_due(now, calendar_name):
    if calendar_name == "XNYS":
        local_date = now.astimezone(NEW_YORK).date()
    else:
        local_date = now.astimezone(ROME).date()

    calendar = calendars.get_calendar(calendar_name)
    session = calendar.date_to_session(local_date, direction="previous")

    def ready_at(session):
        if calendar_name == "XNYS":
            return datetime.combine(session.date(), time(17, 30), NEW_YORK)
        return calendar.session_close(session).to_pydatetime() + timedelta(minutes=90)

    if now < ready_at(session):
        session = calendar.previous_session(session)
    return session.date().isoformat(), ready_at(session)


def observe(target, report, now):
    if target == V4:
        expected, due = session_due(now, "XNYS")
        shared = report.get("shared_input") or {}
        published = shared.get("decision_session")
        fresh = (
            published == expected
            and report.get("decision_session") == expected
            and report.get("shared_input_status") == "PUBLISHED_LOSSLESS"
            and report.get("signal_engine_status") == "SIGNAL_READY"
            and shared.get("lossless_roundtrip_verified") is True
            and bool(shared.get("sha256"))
        )
        return Observation(expected, published or "missing", fresh, due)

    if target == PAC:
        expected, due = session_due(now, "XETR")
        published = report.get("ledger_session")
        quality = report.get("source_quality") or {}
        fresh = (
            published == expected
            and report.get("market_session") == expected
            and quality.get("audit_ledger_aligned") is True
            and quality.get("pipeline_health") in ("CURRENT", "DEGRADED_MACRO")
        )
        note = ""
        if quality.get("macro_quality") == "MACRO_PROXY_STALE":
            note = f"Original macro stale (observed {quality.get('observed_macro_month', 'unknown')})"
        return Observation(expected, published or "missing", fresh, due, note)

    finished = timestamp(report["finished_at_utc"])
    max_gap = timedelta(minutes=150 if now.weekday() == 5 else 45)
    fresh = timedelta(0) <= now - finished <= max_gap
    return Observation(
        f"snapshot within {int(max_gap.total_seconds() // 60)} min",
        finished.isoformat(), fresh, now - RETRY_COOLDOWN,
    )


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a time zone")
    return parsed


def retry_decision(target, observation, runs, now):
    if target != MONITOR and now < observation.retry_since + RETRY_GRACE:
        return "post-close grace period"

    if any(run["status"] != "completed" for run in runs):
        return "workflow already queued or running"

    if any(now - timestamp(run["updated_at"]) < RETRY_COOLDOWN for run in runs):
        return "a workflow ran within the last 45 minutes"

    if target != MONITOR:
        retries = sum(
            run["event"] == "workflow_dispatch"
            and timestamp(run["created_at"]) >= observation.retry_since
            for run in runs
        )
        if retries >= MAX_RETRIES_PER_SESSION:
            return "recovery dispatch limit reached for this session"

    return None


class GitHub:
    def __init__(self, repository, ref, token):
        self.base = f"https://api.github.com/repos/{repository}"
        self.ref = ref
        self.token = token

    def request(self, path, *, query=None, dispatch=False, raw=False):
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {
            "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if dispatch:
            if not self.token:
                raise ValueError("Dispatch requires a GitHub token")
            data = json.dumps({"ref": self.ref}).encode()
            headers["Content-Type"] = "application/json"

        request = urllib.request.Request(url, headers=headers, data=data)
        with urllib.request.urlopen(request, timeout=15) as result:
            if dispatch:
                # The dispatch endpoint returns 204, or 200 when response details are enabled.
                return
            return json.load(result)

    def report(self, target):
        return self.request(f"/contents/{target.report_path}", query={"ref": target.branch}, raw=True)

    def runs(self, target):
        return self.request(f"/actions/workflows/{target.workflow}/runs", query={
            "branch": self.ref, "per_page": 50,
        })["workflow_runs"]

    def dispatch(self, target):
        self.request(f"/actions/workflows/{target.workflow}/dispatches", dispatch=True)


def check(github, target, now, dispatch):
    observed = observe(target, github.report(target), now)
    line = f"{target.name} | expected {observed.expected} | published {observed.published}"
    if observed.note:
        line += f" | {observed.note}"
    if observed.fresh:
        return True, f"{line} | current"
    if not dispatch:
        return False, f"{line} | pending (audit only)"

    reason = retry_decision(target, observed, github.runs(target), now)
    if reason:
        return False, f"{line} | pending ({reason})"

    github.dispatch(target)
    return False, f"{line} | pending (requested a run of {target.workflow})"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--ref", required=True)
    parser.add_argument("--dispatch", action="store_true")
    parser.add_argument("--confidence-only", action="store_true")
    args = parser.parse_args()
    github = GitHub(args.repository, args.ref, os.getenv("GH_TOKEN"))
    now = datetime.now(UTC)
    targets = (V4,) if args.confidence_only else (V4, PAC, MONITOR)

    summaries = []
    eod_pending = False
    for target in targets:
        try:
            fresh, line = check(github, target, now, args.dispatch)
        except (URLError, TimeoutError, ValueError, TypeError, KeyError) as error:
            fresh, line = False, f"{target.name} | audit failed ({error})"
        eod_pending |= not fresh and target != MONITOR
        summaries.append(line)
        print(line if fresh else f"::warning::{line.replace('%', '%25').replace(chr(13), '%0D').replace(chr(10), '%0A')}")

    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as file:
            file.write("## Atlas PAPER data freshness\n\n")
            file.writelines(f"- {line}\n" for line in summaries)
    return int(eod_pending)


if __name__ == "__main__":
    raise SystemExit(main())
