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
        v=summarize('alpha_v2',{'state':s,'state_sha256':h},r)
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
