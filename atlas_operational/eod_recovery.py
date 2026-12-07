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
SAME_SESSION_RETRY_DELAY = dt.timedelta(minutes=45)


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
    if recently_checked(now, status, session):
        return "WAITING_FOR_PROVIDER", session
    dispatch()
    return "RECOVERY_REQUESTED", session


def recently_checked(now, status, session):
    if status.get("requested_session") != session:
        return False
    recorded = status.get("checked_at_utc")
    try:
        checked = dt.datetime.fromisoformat(recorded.replace("Z", "+00:00"))
        return dt.timedelta() <= now - checked < SAME_SESSION_RETRY_DELAY
    except (AttributeError, TypeError, ValueError):
        return False


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    repository_api = f"https://api.github.com/repos/{repo}"
    api = f"{repository_api}/actions/workflows/{PRODUCER}"

    def request(path, data=None, accept="application/vnd.github+json"):
        headers = {"User-Agent": "Atlas-PAPER-EOD", "Authorization": f"Bearer {token}",
                   "Accept": accept, "Cache-Control": "no-cache"}
        if data:
            headers["Content-Type"] = "application/json"
        with urlopen(Request(path, data=data, headers=headers), timeout=20) as response:
            body = response.read()
        return json.loads(body) if body else {}

    status = request(f"{repository_api}/contents/{FORWARD}/latest_status.json?ref={BRANCH}",
                     accept="application/vnd.github.raw+json")
    outcome, session = reconcile(
        dt.datetime.now(dt.timezone.utc), status,
        lambda: request(api + "/runs?branch=main&per_page=12")["workflow_runs"],
        lambda: request(api + "/dispatches", data=b'{"ref":"main"}'),
    )
    print(outcome, session, flush=True)


if __name__ == "__main__":
    main()
