"""Read-only operational checks. Git history retains each published incident."""
from __future__ import annotations
import datetime as dt
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo
import exchange_calendars as xc

WORKFLOWS = ('v4-exact-forward', 'equity-synchronized-cycle', 'pac-exact-forward',
             'pac-native-exact','datahub-parallel','datahub-equity-pairs',
             'market-data-monitor','eod-recovery','operational-report')


def target(name, now, usa):
    if name != 'etf_pac':
        return usa
    cal = xc.get_calendar('XETR')
    session = cal.date_to_session(now.astimezone(ZoneInfo('Europe/Berlin')).date(), direction='previous')
    if now < cal.session_close(session).to_pydatetime() + dt.timedelta(minutes=90):
        session = cal.previous_session(session)
    return session.date().isoformat()


def missing(name, day, due):
    if not day:
        return None
    if day >= due:
        return []
    cal = xc.get_calendar('XETR' if name == 'etf_pac' else 'XNYS')
    return [s.date().isoformat() for s in cal.sessions_in_range(day, due)[1:]]


def ledger_checks(name, ledger, report, archived=()):
    if name == 'etf_pac':
        state = ledger['state']
        rows = list(archived) + state['orders']
        if len(archived) != ledger['origin']['archived_order_count']:
            raise ValueError('PAC_ARCHIVE_COUNT_CHANGED')
        points = ledger['nav']
        days = [p['date'] for p in points]
        if days != sorted(set(days)) or (days and (days[-1] != state['last_session']
                or points[-1]['nav_eur'] != state['last_nav'])):
            raise ValueError('PAC_HISTORY_MISMATCH')
        if any(not math.isfinite(x) or x < 0 for x in (state['core']['units'],state['sat']['units'],
                state['def_units'],state['contributions'],state['stamp'])):
            raise ValueError('PAC_CUSTODY_INVALID')
        dates = [p['date'] for p in points if p.get('provenance')=='RECONSTRUCTED_PAPER']
        quality = 'RECONSTRUCTED_PAPER' if state['last_session'] in dates else 'LIVE_PAPER'
    elif name == 'alpha_v2':
        state = ledger['state']
        rows = [e for e in state['events'] if e['action'] in ('BUY','SELL')]
        if any(not math.isfinite(q) or q < 0 for q in state['kernel']['q']):
            raise ValueError('ALPHA_UNITS_INVALID')
        dates, quality = [], 'LIVE_PAPER'
    else:
        state = ledger['ledger']
        rows = state['orders']
        if state['equity_history'].get(state['session']) != state['nav_net_eur']:
            raise ValueError('NAV_TAIL_MISMATCH')
        dates, quality = report.get('reconstructed_sessions',[]), report.get('provenance','LIVE_PAPER')
    keys = [json.dumps(o, sort_keys=True,allow_nan=False) for o in rows]
    if len(set(keys)) != len(keys):
        raise ValueError('DUPLICATE_ORDER_RECORD')
    return dict(order_records_checked=len(rows),duplicate_records=0,provenance=quality,
                reconstructed_sessions=dates)


def workflows(api, now):
    results = {}
    for key in WORKFLOWS:
        try:
            rows = api.get('/actions/workflows/atlas-'+key+'.yml/runs?branch=main&per_page=12')['workflow_runs']
            relevant = [x for x in rows if x['conclusion'] != 'skipped']
            latest = next((x for x in relevant if x['status']=='completed'),None)
            active = [x['id'] for x in relevant if x['status']!='completed']
            recent = [x for x in relevant if now-dt.datetime.fromisoformat(x['created_at'].replace('Z','+00:00')) < dt.timedelta(hours=24)]
            completed = latest and dt.datetime.fromisoformat(latest['updated_at'].replace('Z','+00:00'))
            stale = not completed or now-completed>dt.timedelta(hours=96 if key not in ('operational-report','market-data-monitor') else 24)
            results[key] = dict(active=active, stale=stale, last_run=latest and latest['id'],
                conclusion=latest and latest['conclusion'], updated_at=latest and latest['updated_at'],
                skipped_latest=bool(rows and rows[0]['conclusion']=='skipped'),
                dispatches_24h=[r['id'] for r in recent if r['event']=='workflow_dispatch'],
                reruns_24h=[r['id'] for r in recent if r['run_attempt']>1],
                failures_24h=[r['id'] for r in recent if r['conclusion'] in ('timed_out','failure','cancelled')])
        except Exception as exc:
            results[key] = {'error':type(exc).__name__}
    return results


def assess(report, runs):
    problems = []
    infra = report['infrastructure']
    for name,row in report['engines'].items():
        if row['freshness'] != 'CURRENT' or row.get('blocker'):
            problems.append(name+' '+str(row.get('blocker') or row['freshness']))
    for name,run in runs.items():
        if run.get('stale'):
            problems.append(name+' STALE_WORKFLOW')
        if run.get('conclusion')!='success':
            problems.append(name+' '+str(run.get('error') or run.get('conclusion') or 'NO_COMPLETION'))
    src = infra.get('producer',{})
    q = infra.get('quarantine',{})
    hub = infra.get('datahub',{})
    due = report['target_session']
    if (src.get('decision_session')!=due or src.get('shared_input_status')!='PUBLISHED_LOSSLESS'
            or src.get('signal_engine_status')!='SIGNAL_READY'):
        problems.append('PRODUCER_NOT_READY')
    if (not q.get('reference_sha256') or q.get('session')!=due
            or q.get('reference_sha256')!=(src.get('shared_input') or {}).get('sha256')):
        problems.append('QUARANTINE_NOT_ALIGNED')
    if report['engines'].get('etf_pac',{}).get('next_plan_status') not in (
            'SEALED_PUBLISHED_AWAITING_CLOSE','EXISTING_SEALED_PLAN','SEALED_AWAITING_GIT_PUBLICATION'):
        problems.append('PAC_NEXT_PLAN_MISSING')
    if q.get('symbols'):
        problems.append('QUARANTINED '+str(len(q['symbols'])))
    if (hub.get('session')!=due or hub.get('reference_session')!=due
            or not hub.get('fx_expected') or hub.get('fx_expected')!=hub.get('fx_received')
            or hub.get('comparison_counts',{}).get('MATCH')!=q.get('required')
            or not q.get('required')):
        problems.append('DATAHUB_NOT_READY')
    shadow=infra.get('shadow_status') or {}
    for key,value in sorted(shadow.get('engine_outcomes',{}).items()):
        if value.get('status')!='OK':
            problems.append('SHADOW '+key+' '+str(value.get('reason') or value.get('status')))
    age=(infra.get('monitor') or {}).get('age_seconds_at_read')
    if age is not None and age>1800:
        problems.append('MONITOR_SNAPSHOT_AGE_SECONDS '+str(age))
    if report['errors']:
        problems.append('INCOMPLETE_READ')
    return dict(health='DEGRADED' if problems else 'OK', incidents=problems, workflows=runs,
                runner={'status':'RUNNING_THIS_REPORT','pool_capacity':'UNKNOWN',
                        'source':'GITHUB_HOSTED','scope':'report_job'},
                checked_orders=sum(r.get('order_records_checked',0) for r in report['engines'].values()),
                current=sum(r['freshness']=='CURRENT' and not r.get('blocker') for r in report['engines'].values()),
                ledger_current=sum(r.get('ledger_freshness',r['freshness']) in ('CURRENT','AHEAD_OF_DUE_SESSION') for r in report['engines'].values()),
                workflow_sample_limit=12)


def record(report,out,run_id,attempt):
    # A Git commit is the publication boundary. Repeated writes for the same
    # run attempt have one key and cannot append a duplicate incident.
    summary=report['supervision']
    entry={'asof':report['generated_at_utc'],'health':summary['health'],
           'incidents':summary['incidents'],'errors':report['errors'],
           'source_commits':report['source_commits'],'current':summary['current']}
    path=Path(out)/'monitoring'/report['generated_at_utc'][:7]/(str(run_id)+'-'+str(attempt)+'.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists():
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(entry,indent=2,sort_keys=True,allow_nan=False)+'\n')
        tmp.replace(path)
