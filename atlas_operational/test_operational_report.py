import datetime as dt
import unittest
from operational_report import summarize,digest

class ReportTests(unittest.TestCase):
    def test_equity_report_uses_ledger_not_baseline(self):
        s={'session':'2026-12-09','nav_net_eur':10000.4,'cash_eur':10000.4,'orders':[],'positions':{}}
        h=digest(s);r={'session':s['session'],'nav_net_eur':s['nav_net_eur'],'cash_eur':s['cash_eur'],
                        'orders':0,'positions':0,'ledger_sha256':h,'real_money_orders':0}
        self.assertEqual(summarize('confidence70',{'ledger':s,'ledger_sha256':h},r)['nav_net_eur'],10000.4)
        r['session']='2026-12-07'
        with self.assertRaisesRegex(ValueError,'REPORT_LEDGER_MISMATCH'):
            summarize('confidence70',{'ledger':s,'ledger_sha256':h},r)
    def test_alpha_flex_orders_are_not_discarded(self):
        s={'session':'2026-12-09','nav_net_eur':9959.98,'kernel':{'cash':8.91,'orders':10,'q':[1]*10},
           'real_money_orders':0,'events':[{'action':'BUY','execution_mode':'PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE'}]*10}
        h=digest(s);r={'session':s['session'],'nav_net_eur':s['nav_net_eur'],'cash_eur':8.91,
                        'orders':10,'positions':10,'state_sha256':h,'real_money_orders':0,
                        'nav_quality':'ESTIMATED_PREVIOUS_CLOSE'}
        s['events'].append(dict(action='STAMP',execution_mode='PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE',
                                session=s['session'],frozen_holdings={'XYZ':'2026-12-07'}))
        r['state_sha256']=h=digest(s)
        v=summarize('alpha_v2',{'state':s,'state_sha256':h},r)
        self.assertEqual(v['frozen_holdings'],{'XYZ':'2026-12-07'})
        self.assertEqual(v['orders'],10)
        self.assertEqual(v['approximate_orders'],10)
        self.assertEqual(v['nav_quality'],'ESTIMATED_PREVIOUS_CLOSE')
        r['orders']=0
        with self.assertRaisesRegex(ValueError,'REPORT_COUNTS_MISMATCH'):
            summarize('alpha_v2',{'state':s,'state_sha256':h},r)
    def test_pac_preserves_prior_orders_and_contributions(self):
        s={'last_session':'2026-12-09','last_nav':1253.14,'core':{'cash':0,'units':4.89},
           'sat':{'cash':625,'units':0},'def_cash':0,'def_units':0,'orders':[],
           'contributions':1250,'twr':1.0048}
        h=digest(s);r={'session':s['last_session'],'nav_eur':s['last_nav'],'cash_eur':625,
                        'state_sha256':h,'real_broker_orders':0}
        v=summarize('etf_pac',{'state':s,'state_sha256':h,'origin':{'archived_order_count':2}},r)
        self.assertEqual(v['orders'],2)
        self.assertEqual(v['contributed_eur'],1250)
    def test_hash_corruption_rejected(self):
        s={'session':'2026-12-09','nav_net_eur':10000.,'cash_eur':10000.,'orders':[],'positions':{}}
        h=digest(s);r={'session':s['session'],'nav_net_eur':10000.,'cash_eur':10000.,
                        'orders':0,'positions':0,'ledger_sha256':h,'real_money_orders':0}
        s['cash_eur']=1.
        with self.assertRaisesRegex(ValueError,'LEDGER_HASH_MISMATCH'):
            summarize('confidence70',{'ledger':s,'ledger_sha256':h},r)

    def test_pac_blocked_diagnostic_does_not_hide_verified_ledger(self):
        s={'last_session':'2026-12-09','last_nav':1253.14,'core':{'cash':0,'units':4.89},
           'sat':{'cash':625,'units':0},'def_cash':0,'def_units':0,'orders':[],
           'contributions':1250,'twr':1.0048}
        h=digest(s);r={'status':'BLOCKED','reason':'STALE_PROVIDER_SESSION','real_broker_orders':0}
        ledger={'state':s,'state_sha256':h,'origin':{'archived_order_count':2,'real_money_orders':0}}
        v=summarize('etf_pac',ledger,r)
        self.assertEqual(v['nav_net_eur'],1253.14)
        self.assertEqual(v['verification'],'LEDGER_HASH_ONLY_BLOCKED_DIAGNOSTIC')
        self.assertEqual(v['blocker'],'STALE_PROVIDER_SESSION')
        ledger['state_sha256']='bad'
        with self.assertRaisesRegex(ValueError,'LEDGER_HASH_MISMATCH'):
            summarize('etf_pac',ledger,r)

    def test_alpha_blocked_diagnostic_preserves_estimate_provenance(self):
        s={'session':'2026-12-09','nav_net_eur':9959.98,'kernel':{'cash':8.91,'orders':1,'q':[1]},
           'real_money_orders':0,'events':[{'action':'BUY','execution_mode':'PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE',
           'session':'2026-12-09','quote_session':'2026-12-08','decision_session':'2026-12-08'}]}
        h=digest(s);r={'session':s['session'],'nav_net_eur':s['nav_net_eur'],'cash_eur':8.91,
                      'orders':1,'positions':1,'state_sha256':h,'real_money_orders':0,'status':'BLOCKED'}
        v=summarize('alpha_v2',{'state':s,'state_sha256':h},r)
        self.assertEqual(v['nav_quality'],'ESTIMATED_PREVIOUS_CLOSE')
        self.assertEqual(v['quote_session'],'2026-12-08')

class SupervisionTests(unittest.TestCase):
    def test_exchange_specific_close_and_missing_dates(self):
        import datetime as dt, supervision as m
        now=dt.datetime.fromisoformat('2026-12-28T18:35:00+00:00')
        self.assertEqual(m.target('etf_pac',now,'2026-12-24'),'2026-12-28')
        self.assertEqual(m.missing('etf_pac','2026-12-18','2026-12-28'),
                         ['2026-12-21','2026-12-22','2026-12-23','2026-12-28'])
        self.assertEqual(len(m.missing('alpha_v2','2026-12-11','2026-12-24')),9)

    def test_duplicate_and_invalid_history(self):
        import supervision as m
        s={'session':'x','equity_history':{'x':1},'nav_net_eur':1,'orders':[{'ticker':'X'}]*2}
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):
            m.ledger_checks('robust',{'ledger':s},{})
        s['orders']=[]
        s['nav_net_eur']=0
        with self.assertRaisesRegex(ValueError,'TAIL'):
            m.ledger_checks('robust',{'ledger':s},{})

    def test_one_incident_per_attempt(self):
        from pathlib import Path
        import tempfile, supervision as m
        r=dict(generated_at_utc='2026-12-28T18:35:00Z',source_commits={},errors={},
               supervision=dict(current=6,health='DEGRADED',incidents=['alpha_v2']))
        with tempfile.TemporaryDirectory() as d:
            for n in (1,1,2):m.record(r,d,14,n)
            self.assertEqual(len(list(Path(d).rglob('*.json'))),2)

class SelectiveCoverage(unittest.TestCase):
    def test_partial_and_timed_flex(self):
        from operational_report import action,coverage_note
        row=dict(freshness='LAGGING',blocker='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION')
        self.assertIn('prossima finestra FLEX',action(row))
        self.assertEqual(coverage_note(row),'')
        row.update(blocked_symbols={'ABC':'LOCAL_HOLIDAY','DEF':'QUARANTINE'},frozen_holdings={'ABC':'2026-12-24'},
                   price_coverage=dict(eligible_rank_count=300,observed_price_count=300,usable_price_count=298))
        note=coverage_note(row)
        for value in ('2 strumenti sospesi','ABC (2026-12-24)','300/300','negoziabili 298'):
            self.assertIn(value,note)

    def test_orders_do_not_disappear_when_next_plan_exists(self):
        from operational_report import action
        row=dict(freshness='CURRENT',session='2026-12-28',provenance='LIVE_PAPER',
                 session_trades=[dict(side='SELL',symbol='ABC',details={'gross_eur':400.})],
                 next_plan=dict(session='2026-12-29',pending=[]))
        msg=action(row)
        self.assertIn('VENDITA ABC',msg)
        self.assertIn('400.00 EUR',msg)
        self.assertIn('Nessun ordine prefissato',msg)
        row['provenance']='RECONSTRUCTED_PAPER'
        self.assertNotIn('VENDITA',action(row))

class DecisionTests(unittest.TestCase):
    def test_execution_date_cannot_mask_old_quotes(self):
        from operational_report import classify_freshness
        row=dict(session='2026-12-29',decision_session='2026-12-28',quote_session='2026-12-28',
                 nav_quality='ESTIMATED_PREVIOUS_CLOSE',engine_status='BLOCKED',blocker='WAITING')
        classify_freshness('alpha_v2',row,'2026-12-29')
        self.assertEqual(row['ledger_freshness'],'CURRENT')
        self.assertFalse(row['operational_current'])
        self.assertEqual(row['blocker'],'WAITING')
        row.update(session='2026-12-30',decision_session='2026-12-29',quote_session='2026-12-29',
                   engine_status='FRESH_ALPHA_FLEX_PAPER_ESTIMATE',blocker=None)
        classify_freshness('alpha_v2',row,'2026-12-29')
        self.assertTrue(row['operational_current'])
        row.update(quote_session='2026-12-28')
        classify_freshness('alpha_v2',row,'2026-12-29')
        self.assertFalse(row['operational_current'])

    def test_weekly_year_end_and_holiday(self):
        from operational_report import weekly_window
        self.assertEqual(weekly_window('2026-12-29'),dict(decision_session='2026-12-31',
                                                         execution_session='2027-01-04'))

class ReplayEvidence(unittest.TestCase):
    def test_age_is_not_the_previous_capture_interval(self):
        from operational_report import monitor_age
        now=dt.datetime(2027,1,1,10,tzinfo=dt.timezone.utc)
        self.assertEqual(monitor_age(dict(finished_at_utc='2027-01-01T04:30:00Z',
                                        seconds_since_previous_snapshot=900),now),19800)
        self.assertIsNone(monitor_age({},now))
        self.assertIsNone(monitor_age(dict(finished_at_utc='2027-01-01T11:00:00Z'),now))

    def test_original_and_refreshed_inputs_remain_distinct(self):
        s=dict(session='2026-12-31',nav_net_eur=10000.,cash_eur=10000.,orders=[],positions={})
        h=digest(s)
        report=dict(session=s['session'],ledger_sha256=h,nav_net_eur=10000.,cash_eur=10000.,
                    real_money_orders=0,orders=0,positions=0,source_sha256='a'*64,
                    latest_producer_sha256='b'*64,verified_decision_sources={s['session']:'c'*40})
        row=summarize('confidence70',dict(ledger=s,ledger_sha256=h),report)
        self.assertTrue(row['decision_evidence']['revised_since_decision'])
        self.assertEqual(row['decision_evidence']['producer_commit'],'c'*40)

    def test_shadow_incident_is_independent_of_primary_count(self):
        import supervision
        row=dict(freshness='CURRENT',blocker=None)
        r=dict(target_session='2026-12-31',engines={'confidence70':row},errors={},
               infrastructure={'shadow_status':{'engine_outcomes':{'confidence70':
                   dict(status='DEFERRED_ENGINE_ONLY',reason='ARCHIVE_MISSING')}},
                   'monitor':{'age_seconds_at_read':5401}})
        checked=supervision.assess(r,{})
        self.assertIn('SHADOW confidence70 ARCHIVE_MISSING',checked['incidents'])
        self.assertIn('MONITOR_SNAPSHOT_AGE_SECONDS 5401',checked['incidents'])
        self.assertEqual(checked['current'],1)
