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
            and ((audit.get("status") in {"COMPLETE", "PARTIAL_CALENDAR_COVERAGE"}
                  and not audit.get("stale_or_missing"))
                 or (audit.get("status")=="SELECTIVE_FREEZE" and bool(status.get("frozen_symbols"))
                     and audit.get("stale_or_missing")==status["frozen_symbols"])))


def bounded_retry(runs, session, limit=2):
    """Count dispatches for the same due close, even across a holiday.
    Check scheduled activity separately, so a cron run does not burn retries.
    """
    if any(run["status"] in ACTIVE_RUN_STATES for run in runs):
        return "ALREADY_RUNNING"
    total = 0
    for run in runs:
        if run.get("event") != "workflow_dispatch":
            continue
        created = dt.datetime.fromisoformat(run["created_at"].replace("Z","+00:00"))
        if due_session(created) == session:
            total += int(run.get("run_attempt",1))
    return "RETRY_LIMIT" if total >= limit else None


def reconcile(now, status, read_runs, dispatch, probe=None):
    session = due_session(now)
    if ready(status, session):
        return "VERIFIED", session
    runs=read_runs()
    reason = bounded_retry(runs,session)
    # Two ordinary retries. At most one extra on verified change from late
    # to present for every delayed bar. The producer still rechecks all data.
    if (reason=='RETRY_LIMIT' and probe is not None and
        not bounded_retry(runs,session,limit=3) and probe(status,session)):
        if bounded_retry(read_runs(),session,limit=3):
            return 'NEW_RUN_DETECTED',session
        dispatch()
        return 'FEED_RETURN_RECOVERY_REQUESTED',session
    if reason:
        return reason, session
    dispatch()
    return "RECOVERY_REQUESTED", session


def flex_window_retry(session, status, now, refreshed=False):
    """Retry only a time-gated FLEX observation on its actual execution day."""
    if now is None or status.get('session')!=session or status.get('status')!='COHORT_PARTIAL_ACTIVE':
        return False
    alpha=status.get('engine_outcomes',{}).get('alpha_v2',{})
    if (alpha.get('status')!='DEFERRED_ENGINE_ONLY' or
        not alpha.get('last_verified_ledger_unchanged') or not status.get('paper_flex_enabled')):
        return False
    recovered=refreshed and alpha.get('reason','').removeprefix('ALPHA_FORWARD_NOT_READY: ').startswith(
        ('FLEX_WAITING_CURRENT_SIGNAL','WAITING_CURRENT_SIGNAL','PAPER_FLEX_REJECTED: FLEX_PRICE_COVERAGE_BELOW_95_PERCENT'))
    if not recovered and alpha.get('reason') not in {
        'ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION',
        'ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_STRICT_WINDOW_STILL_OPEN'}:
        return False
    cal=calendars.get_calendar('XNYS')
    execution=cal.next_session(session)
    return (execution.date()==now.astimezone(NEW_YORK).date()
            and now.astimezone(dt.timezone.utc).hour>=6
            and now<cal.session_close(execution).to_pydatetime())


def reconcile_cohort(session, status, read_runs, dispatch, now=None, refreshed=False):
    """Repair a missed handoff, not an already recorded strategy decision."""
    if not flex_window_retry(session,status,now,refreshed) and status.get("session")==session and status.get("status") in {
        "COMMON_RELEASE_SEALED", "COHORT_PARTIAL_ACTIVE", "WAITING_PUBLISHED_BASELINE_PROOF"
    }:
        return "COHORT_RECORDED"
    reason = bounded_retry(read_runs(),session)
    if reason:
        return "COHORT_"+reason
    dispatch()
    return "COHORT_RECOVERY_REQUESTED"


def retry_unaligned(session, aligned, read_runs, dispatch, published=None):
    if aligned:
        return 'ALIGNED'
    rows=read_runs()
    reason=bounded_retry(rows,session,limit=1)
    if reason=='RETRY_LIMIT' and published and not bounded_retry(rows,session,limit=2):
        stamp=dt.datetime.fromisoformat(published.replace("Z","+00:00"))
        if not any(r['event']=='workflow_dispatch' and dt.datetime.fromisoformat(
                r['created_at'].replace("Z","+00:00"))>=stamp for r in rows):
            reason=None
    if reason:
        return reason
    dispatch()
    return 'RECOVERY_REQUESTED'


def retry_partial_feed(now, status, cohort, read_runs, consumer_runs, dispatch, probe):
    """Retry a *producer*, never a trade. An immutable decision must not be replayed."""
    session=due_session(now)
    if not ready(status,session) or cohort.get("session")!=session or (
            cohort.get("status")!="COHORT_PARTIAL_ACTIVE" or not cohort.get("paper_flex_enabled")):
        return "NOT_PARTIAL"
    a=cohort.get("engine_outcomes",{}).get("alpha_v2",{})
    reason=a.get("reason","").removeprefix("ALPHA_FORWARD_NOT_READY: ")
    if (a.get("status")!="DEFERRED_ENGINE_ONLY" or not a.get("last_verified_ledger_unchanged")
        or a.get("requested_session")!=session or not reason.startswith(
            ("FLEX_WAITING_CURRENT_SIGNAL","WAITING_CURRENT_SIGNAL","PAPER_FLEX_REJECTED: FLEX_PRICE_COVERAGE_BELOW_95_PERCENT"))):
        return "NOT_FEED_WAIT"
    cal=calendars.get_calendar("XNYS")
    execution=cal.next_session(session)
    if (execution.date()!=now.astimezone(NEW_YORK).date() or now.hour<6
            or now>=cal.session_close(execution).to_pydatetime()-dt.timedelta(minutes=45)):
        return "OUTSIDE_WINDOW"
    local=status["local_eod_quote_audit"]
    delayed={s:v["expected"] for s,v in status.get("frozen_symbols",{}).items() if v["observed"]<v["expected"]<=session}
    for s in local.get("calendar_unverified",[]):
        if s.endswith(".NS") and (local.get("observed_session_by_symbol",{}).get(s) or "")<session:
            delayed[s]=session
    if not delayed or len(delayed)>80:
        return "NO_BOUNDED_REFRESH"
    def busy():
        rows=read_runs()
        if bounded_retry(rows,session,limit=3):
            return True
        published=dt.datetime.fromisoformat(status["shared_input"]["recorded_at_utc"].replace("Z","+00:00"))
        published=min(published,now.replace(hour=6,minute=0,second=0,microsecond=0))
        # At most one daytime dispatch including failed attempts.
        if any(r["event"]=="workflow_dispatch" and dt.datetime.fromisoformat(
                r["created_at"].replace("Z","+00:00"))>=published for r in rows):
            return True
        return any(r["status"] in ACTIVE_RUN_STATES for r in consumer_runs())
    if busy():
        return "ACTIVE_OR_BUDGET"
    if not probe(delayed):
        return "NO_FEED_CHANGE"
    if busy():
        return "NEW_RUN_DETECTED"
    dispatch()
    return "PARTIAL_FEED_REFRESH_REQUESTED"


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

    def read_json(branch,path):
        import base64
        item=request(f"https://api.github.com/repos/{repo}/contents/{path}?ref={branch}",github_api=True)
        return json.loads(base64.b64decode(item["content"]))
    status = read_json(BRANCH,FORWARD+"/latest_status.json")
    from feed_probe import recovered
    outcome, session = reconcile(
        dt.datetime.now(dt.timezone.utc), status,
        lambda: request(api + "/runs?branch=main&per_page=100", github_api=True)["workflow_runs"],
        lambda: request(api + "/dispatches", data=b'{"ref":"main"}', github_api=True),probe=recovered,
    )
    print(outcome, session, flush=True)
    if outcome!='VERIFIED':
        audit=status.get('local_eod_quote_audit') or {}
        errors=audit.get('provider_errors') or {}
        stale=sorted(s for s,reason in errors.items() if 'STALE_REQUIRED_LOCAL_EOD' in reason)
        print('Last producer attempt',status.get('requested_session'),
              'stale adjusted series',len(stale),'other provider failures',len(errors)-len(stale),
              'sample',stale[:10],flush=True)
    failures=[]
    if outcome == "RETRY_LIMIT":
        failures.append("Producer retry budget exhausted for "+session)
    if outcome == "VERIFIED":
        # A published data snapshot does not imply the consumer was scheduled.
        # Partial cycles can retry only when a FLEX time gate has matured.
        cohort_api=f"https://api.github.com/repos/{repo}/actions/workflows/atlas-equity-synchronized-cycle.yml"
        cohort=read_json("atlas-equity-dec08-paper","equity_cohort/status.json")
        from feed_probe import partial_return
        refresh=retry_partial_feed(dt.datetime.now(dt.timezone.utc),status,cohort,
            lambda:request(api+"/runs?branch=main&per_page=100",github_api=True)["workflow_runs"],
            lambda:request(cohort_api+"/runs?branch=main&per_page=10",github_api=True)["workflow_runs"],
            lambda:request(api+"/dispatches",data=b'{"ref":"main"}',github_api=True),partial_return)
        print(refresh,session,flush=True)
        if refresh=="PARTIAL_FEED_REFRESH_REQUESTED":
            return  # the verified producer triggers the consumer
        quarantine=read_json("atlas-datahub-shadow-live","datahub_shadow/pairs/quarantine.json")
        refreshed=(quarantine.get('session')==session
            and quarantine.get('reference_sha256')==status['shared_input']['sha256']
            and len(cohort.get('frozen_symbols') or {})>len(status.get('frozen_symbols') or {}))
        result=reconcile_cohort(session,cohort,
            lambda:request(cohort_api+"/runs?branch=main&per_page=100",github_api=True)["workflow_runs"],
            lambda:request(cohort_api+"/dispatches",data=b'{"ref":"main"}',github_api=True), now=dt.datetime.now(dt.timezone.utc),refreshed=refreshed)
        print(result, session, flush=True)
        if result == "COHORT_RETRY_LIMIT":
            failures.append("Consumer retry budget exhausted for "+session)
        # A rerun may have no downstream workflow_run event. Check both
        # financial-input audit paths independently, keyed by archive hash.
        for slug,path in (('parallel','latest.json'),('equity-pairs','pairs/quarantine.json')):
            try:
                current=quarantine if slug=="equity-pairs" else read_json("atlas-datahub-shadow-live","datahub_shadow/"+path)
                aligned=(current.get('session')==session and bool(current.get('reference_sha256'))
                         and current['reference_sha256']==status['shared_input']['sha256'])
                endpoint=f"https://api.github.com/repos/{repo}/actions/workflows/atlas-datahub-{slug}.yml"
                result=retry_unaligned(session,aligned,
                    lambda:request(endpoint+"/runs?branch=main&per_page=100",github_api=True)["workflow_runs"],
                    lambda:request(endpoint+"/dispatches",data=b'{"ref":"main"}',github_api=True),
                    published=status["shared_input"].get("recorded_at_utc"))
                print(slug,result,session,flush=True)
                if result=='RETRY_LIMIT':failures.append(slug+' retry limit')
            except Exception as exc:
                failures.append(slug+' '+type(exc).__name__)
    if failures:
        raise SystemExit(', '.join(failures))


if __name__ == "__main__":
    main()
