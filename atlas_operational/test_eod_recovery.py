import datetime as dt
import unittest
from unittest.mock import Mock, patch

from eod_recovery import due_session, reconcile, reconcile_cohort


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

    def test_missing_consumer_is_recovered_without_repeating_partial_cycle(self):
        day='2026-12-09'
        read_runs,dispatch=Mock(),Mock()
        for state in ('COMMON_RELEASE_SEALED','COHORT_PARTIAL_ACTIVE','WAITING_PUBLISHED_BASELINE_PROOF'):
            self.assertEqual(reconcile_cohort(day,{'session':day,'status':state},read_runs,dispatch),'COHORT_RECORDED')
        read_runs.assert_not_called()
        dispatch.assert_not_called()
        read_runs.return_value=[{'status':'queued'}]
        self.assertEqual(reconcile_cohort(day,{'session':'2026-12-08'},read_runs,dispatch),'COHORT_ALREADY_RUNNING')
        dispatch.assert_not_called()
        read_runs.return_value=[{'status':'completed','conclusion':'failure'}]
        self.assertEqual(reconcile_cohort(day,{'status':'BLOCKED_OR_WAITING_CURRENT_DATA'},read_runs,dispatch),'COHORT_RECOVERY_REQUESTED')
        dispatch.assert_called_once_with()

class BoundedRecovery(unittest.TestCase):
    def test_limit_survives_weekend_and_excludes_other_sessions(self):
        day='2026-12-24'
        now=dt.datetime.fromisoformat('2026-12-28T15:00:00+00:00')
        rows=[dict(status='completed',event='workflow_dispatch',created_at='2026-12-26T14:00:00Z')]*2
        dispatch=Mock()
        self.assertEqual(reconcile(now,{},lambda:rows,dispatch),('RETRY_LIMIT',day))
        self.assertEqual(reconcile_cohort(day,{},lambda:rows,dispatch),'COHORT_RETRY_LIMIT')
        dispatch.assert_not_called()
        self.assertEqual(reconcile(now+dt.timedelta(days=1),{},lambda:rows,dispatch)[0],'RECOVERY_REQUESTED')
        dispatch.assert_called_once()

    def test_hub_active_complete_and_one_retry(self):
        from eod_recovery import retry_unaligned
        read,send=Mock(),Mock()
        day='2026-12-24'
        self.assertEqual(retry_unaligned(day,True,read,send),'ALIGNED')
        read.assert_not_called()
        read.return_value=[{'status':'queued'}]
        self.assertEqual(retry_unaligned(day,False,read,send),'ALREADY_RUNNING')
        read.return_value=[]
        self.assertEqual(retry_unaligned(day,False,read,send),'RECOVERY_REQUESTED')
        read.return_value=[dict(status='completed',event='workflow_dispatch',created_at='2026-12-28T14:00:00Z')]
        self.assertEqual(retry_unaligned(day,False,read,send),'RETRY_LIMIT')
        send.assert_called_once()

class FlexRecovery(unittest.TestCase):
    def test_only_mature_time_gate_can_retry_partial_cycle(self):
        day='2026-12-28'
        alpha=dict(status='DEFERRED_ENGINE_ONLY',last_verified_ledger_unchanged=True,
                   reason='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION')
        state=dict(status='COHORT_PARTIAL_ACTIVE',session=day,paper_flex_enabled=True,engine_outcomes={'alpha_v2':alpha})
        send=Mock()
        def run(utc,rows=()):
            return reconcile_cohort(day,state,lambda:rows,send,now=dt.datetime.fromisoformat(utc+'+00:00'))
        for utc in ['2026-12-28T23:55','2026-12-29T04:55','2026-12-29T21:01','2026-12-30T09:00']:
            self.assertEqual(run(utc),'COHORT_RECORDED')
        utc='2026-12-29T08:47'
        self.assertEqual(run(utc,[dict(status='in_progress')]),'COHORT_ALREADY_RUNNING')
        self.assertEqual(run(utc,[dict(status='completed',event='workflow_dispatch',created_at='2026-12-29T07:01:00Z')]*2),'COHORT_RETRY_LIMIT')
        self.assertEqual(run(utc),'COHORT_RECOVERY_REQUESTED')
        alpha['reason']='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_PRICE_COVERAGE_BELOW_95_PERCENT'
        self.assertEqual(run(utc),'COHORT_RECORDED')
        send.assert_called_once()

class FeedReturn(unittest.TestCase):
    def test_require_complete_session_and_adjusted_close(self):
        from feed_probe import inspect_chart
        s='ABC.PA'
        day='2026-12-28'
        t=int(dt.datetime.fromisoformat(day+'T11:00:00+00:00').timestamp())
        chart=dict(meta=dict(symbol=s,exchangeTimezoneName='Europe/Paris'),timestamp=[t,t],
                   indicators=dict(quote=[dict(open=[2,2],close=[3,3])],adjclose=[dict(adjclose=[3,None])]))
        self.assertEqual(inspect_chart(chart,s,day),'INCOMPLETE_DUPLICATE')
        chart['indicators']['adjclose'][0]['adjclose']=[None,None]
        self.assertEqual(inspect_chart(chart,s,day),'MISSING_adj')
        chart['indicators']['adjclose'][0]['adjclose']=[3,3]
        self.assertEqual(inspect_chart(chart,s,day),'READY')
        self.assertEqual(inspect_chart(chart,s,'2026-12-29'),'LAST_BAR_'+day)
        self.assertEqual(inspect_chart(chart,'DEF',day),'WRONG_SYMBOL')

    @patch("builtins.print")
    def test_one_conditional_recovery_after_all_prices_return(self,quiet):
        from feed_probe import recovered
        now=dt.datetime.fromisoformat('2026-12-29T04:15:00+00:00')
        day='2026-12-28'
        symbols=list('ABCDE')
        status=dict(requested_session=day,local_eod_quote_audit=dict(
            provider_errors=dict.fromkeys(symbols,'STALE_REQUIRED_LOCAL_EOD'),
            expected_session_by_symbol=dict.fromkeys(symbols,day)))
        rows=[dict(status='completed',event='workflow_dispatch',created_at='2026-12-28T23:11:00Z')]*2
        dispatch=Mock()
        def run(read,missing=''):
            return reconcile(now,status,read,dispatch,lambda s,d:recovered(s,d,lambda t:'MISSING_adj' if t[0]==missing else 'READY'))[0]
        self.assertEqual(run(lambda:rows,'B'),'RETRY_LIMIT')
        self.assertEqual(run(Mock(side_effect=[rows,rows+[dict(status='queued')]])),'NEW_RUN_DETECTED')
        self.assertEqual(run(lambda:rows),'FEED_RETURN_RECOVERY_REQUESTED')
        self.assertEqual(run(lambda:rows*2),'RETRY_LIMIT')
        dispatch.assert_called_once()

class PartialFeed(unittest.TestCase):
    def test_selective_freeze_late_return(self):
        from eod_recovery import retry_partial_feed
        from feed_probe import partial_return
        now=dt.datetime.fromisoformat('2026-12-30T09:10+00:00')
        day='2026-12-29'
        frozen={'ENI.MI':dict(expected=day,observed='2026-12-28')}
        local=dict(status='SELECTIVE_FREEZE',stale_or_missing=frozen,calendar_unverified=['ABC.NS'],
                   observed_session_by_symbol={'ABC.NS':'2026-12-28'})
        s=dict(decision_session=day,shared_input_status='PUBLISHED_LOSSLESS',signal_engine_status='SIGNAL_READY',
               frozen_symbols=frozen,local_eod_quote_audit=local,shared_input=dict(decision_session=day,
               lossless_roundtrip_verified=True,recorded_at_utc='2026-12-30T03:30Z'))
        a=dict(status='DEFERRED_ENGINE_ONLY',last_verified_ledger_unchanged=True,requested_session=day,
               reason='ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL')
        c=dict(status='COHORT_PARTIAL_ACTIVE',session=day,paper_flex_enabled=True,engine_outcomes={'alpha_v2':a})
        send=Mock()
        def run(rows=lambda:[],cons=lambda:[],time=now,price='READY'):
            return retry_partial_feed(time,s,c,rows,cons,send,
                lambda d:partial_return(d,lambda t:price if t==('ABC.NS',day) else 'STALE'))
        self.assertEqual(run(price='STALE'),'NO_FEED_CHANGE')
        self.assertEqual(run(cons=lambda:[dict(status='queued')]),'ACTIVE_OR_BUDGET')
        self.assertEqual(run(time=now.replace(hour=21)),'OUTSIDE_WINDOW')
        self.assertEqual(run(lambda:[dict(status='completed',event='workflow_dispatch',created_at='2026-12-30T07:00Z')]),'ACTIVE_OR_BUDGET')
        self.assertEqual(run(Mock(side_effect=[[],[dict(status='in_progress')]])),'NEW_RUN_DETECTED')
        self.assertEqual(run(),'PARTIAL_FEED_REFRESH_REQUESTED')
        a['reason']='LEDGER_HASH_MISMATCH'
        self.assertEqual(run(),'NOT_FEED_WAIT')
        send.assert_called_once()

    def test_refreshed_consumer_only_after_matching_quarantine(self):
        day='2026-12-29'
        a=dict(status='DEFERRED_ENGINE_ONLY',last_verified_ledger_unchanged=True,requested_session=day,
               reason='ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL')
        c=dict(status='COHORT_PARTIAL_ACTIVE',session=day,paper_flex_enabled=True,engine_outcomes={'alpha_v2':a})
        now=dt.datetime.fromisoformat('2026-12-30T09:10+00:00')
        send=Mock()
        self.assertEqual(reconcile_cohort(day,c,lambda:[],send,now),'COHORT_RECORDED')
        self.assertEqual(reconcile_cohort(day,c,lambda:[],send,now,True),'COHORT_RECOVERY_REQUESTED')
        self.assertEqual(reconcile_cohort(day,c,lambda:[dict(status='queued')],send,now,True),'COHORT_ALREADY_RUNNING')
        send.assert_called_once()

    def test_new_hash_allows_one_new_audit(self):
        from eod_recovery import retry_unaligned
        send=Mock()
        row=dict(status='completed',event='workflow_dispatch',created_at='2026-12-30T08:00Z')
        def check(stamp):return retry_unaligned('2026-12-29',False,lambda:[row],send,stamp)
        self.assertEqual(check('2026-12-30T07:00Z'),'RETRY_LIMIT')
        self.assertEqual(check('2026-12-30T09:00Z'),'RECOVERY_REQUESTED')
        send.assert_called_once()
