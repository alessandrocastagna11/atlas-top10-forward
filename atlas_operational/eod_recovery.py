"""Requeue Confidence70 only when its latest due PAPER input is missing."""
from __future__ import annotations

import datetime as dt
import json
import os
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import exchange_calendars as calendars

NEW_YORK = ZoneInfo("America/New_York")
PRODUCER = "atlas-v4-exact-forward.yml"
BRANCH = "atlas-v4-confidence70-live-paper"
FORWARD = "strict_shadow/v4_exact_source/forward"
ACTIVE_RUN_STATES = {"queued", "in_progress", "requested", "waiting", "pending"}


def due_session(now):
    if now.tzinfo is None:
        raise ValueError("Timezone-aware timestamp required")
    calendar = calendars.get_calendar("XNYS")
    session = calendar.date_to_session(now.astimezone(NEW_YORK).date(), direction="previous")
    if now < calendar.session_close(session).to_pydatetime() + dt.timedelta(minutes=90):
        session = calendar.previous_session(session)
    return session.date().isoformat()


def ready(status, session):
    latest = status.get("shared_input") or {}
    audit = status.get("local_eod_quote_audit") or {}
    return (status.get("signal_engine_status") == "SIGNAL_READY"
            and status.get("decision_session") == latest.get("decision_session") == session
            and status.get("shared_input_status") == "PUBLISHED_LOSSLESS"
            and latest.get("lossless_roundtrip_verified") is True
            and audit.get("status") in {"COMPLETE", "PARTIAL_CALENDAR_COVERAGE"}
            and not audit.get("stale_or_missing"))


def reconcile(now, status, read_runs, dispatch):
    session = due_session(now)
    if ready(status, session):
        return "VERIFIED", session
    if any(run["status"] in ACTIVE_RUN_STATES for run in read_runs()):
        return "ALREADY_RUNNING", session
    dispatch()
    return "RECOVERY_REQUESTED", session


def reconcile_cohort(session, status, read_runs, dispatch):
    """Repair a missed handoff, not an already recorded strategy decision."""
    if status.get("session")==session and status.get("status") in {
        "COMMON_RELEASE_SEALED", "COHORT_PARTIAL_ACTIVE", "WAITING_PUBLISHED_BASELINE_PROOF"
    }:
        return "COHORT_RECORDED"
    if any(run["status"] in ACTIVE_RUN_STATES for run in read_runs()):
        return "COHORT_ALREADY_RUNNING"
    dispatch()
    return "COHORT_RECOVERY_REQUESTED"


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    api = f"https://api.github.com/repos/{repo}/actions/workflows/{PRODUCER}"

    def request(url, data=None, github_api=False):
        headers = {"User-Agent": "Atlas-PAPER-EOD"}
        if github_api:
            headers.update(Authorization=f"Bearer {token}", Accept="application/vnd.github+json")
        if data:
            headers["Content-Type"] = "application/json"
        with urlopen(Request(url, data=data, headers=headers), timeout=20) as response:
            body = response.read()
        return json.loads(body) if body else {}

    status = request(f"https://raw.githubusercontent.com/{repo}/{BRANCH}/{FORWARD}/latest_status.json")
    outcome, session = reconcile(
        dt.datetime.now(dt.timezone.utc), status,
        lambda: request(api + "/runs?branch=main&per_page=12", github_api=True)["workflow_runs"],
        lambda: request(api + "/dispatches", data=b'{"ref":"main"}', github_api=True),
    )
    print(outcome, session, flush=True)
    if outcome == "VERIFIED":
        # A published data snapshot does not imply the consumer was scheduled.
        # Retry only a missing handoff; do not loop on a recorded partial cycle.
        cohort_api=f"https://api.github.com/repos/{repo}/actions/workflows/atlas-equity-synchronized-cycle.yml"
        cohort=request(f"https://raw.githubusercontent.com/{repo}/atlas-equity-dec08-paper/equity_cohort/status.json")
        result=reconcile_cohort(session,cohort,
            lambda:request(cohort_api+"/runs?branch=main&per_page=12",github_api=True)["workflow_runs"],
            lambda:request(cohort_api+"/dispatches",data=b'{"ref":"main"}',github_api=True))
        print(result, session, flush=True)


if __name__ == "__main__":
    main()
