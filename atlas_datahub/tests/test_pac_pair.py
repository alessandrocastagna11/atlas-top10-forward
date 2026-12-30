import datetime as dt,json,unittest
from atlas_datahub.pac_pair import git_blob,parse_history,validate_append,same_origin,restore_versioned
from atlas_datahub.store import encode,digest
class Calendar:
    def is_session(self,d):return dt.date.fromisoformat(d).weekday()<5
class PairTests(unittest.TestCase):
    def test_seed_integrity(self):
        self.assertEqual(git_blob(b''),'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')
        state={'orders':[]}
        x={'origin':{'commit':'a'},'config_sha256':'b','engine_sha256':'c','state_sha256':digest(encode(state)),'state':state}
        self.assertEqual(same_origin(x,x['origin'],'b','c'),state)
        state['orders'].append(1)
        with self.assertRaises(ValueError):same_origin(x,x['origin'],'b','c')
    def test_ledger_append_and_no_retroactive_orders(self):
        old={'orders':[],'contributions':[],'nav':[{'date':'2026-12-04'}],'last_processed_session':'2026-12-04'}
        new={**old,'nav':old['nav']+[{'date':'2026-12-07'}],'last_processed_session':'2026-12-07'}
        validate_append(old,new)
        with self.assertRaises(ValueError):validate_append(old,{**new,'nav':[{'date':'2026-12-03'}]})
        with self.assertRaises(ValueError):validate_append(old,{**new,'orders':[{'execution_session':'2026-12-04','decision_session':'2026-12-04','mode':'VIRTUAL_ONLY'}]})
    def test_conflicting_duplicates_are_not_selected(self):
        stamps=[int(dt.datetime(2026,12,4,8,tzinfo=dt.timezone.utc).timestamp())]*2
        data={'chart':{'result':[{'meta':{'symbol':'EUNL.DE','currency':'EUR','exchangeName':'GER','exchangeTimezoneName':'Europe/Berlin'},
            'timestamp':stamps,'indicators':{'adjclose':[{'adjclose':[100,101]}]}}]}}
        with self.assertRaisesRegex(ValueError,'CONFLICTING_ADJUSTED_DAILY_BARS'):
            parse_history(json.dumps(data).encode(),'EUNL.DE','2010-01-01','2026-12-04',Calendar())
    def test_explicit_code_migration_preserves_financial_state(self):
        old={'orders':[],'last_processed_session':'2026-12-04','pending':None}
        x={'origin':{'commit':'a'},'config_sha256':'b','engine_sha256':'c','state_sha256':digest(encode(old)),'state':old}
        raw=b'new engine'
        a={'old_engine_sha256':'c','new_engine_git_blob':git_blob(raw),'required_state_sha256':x['state_sha256'],'last_session':'2026-12-04'}
        state,history=restore_versioned(x,x['origin'],'b',raw,a)
        self.assertEqual(state,old)
        self.assertEqual(x['engine_sha256'],'c')
        self.assertEqual(history[0]['financial_state_changed'],False)
        with self.assertRaises(ValueError):restore_versioned(x,x['origin'],'b',b'unapproved',a)
        with self.assertRaises(ValueError):restore_versioned(x,x['origin'],'b',raw,{**a,'required_state_sha256':'wrong'})

class TailTests(unittest.TestCase):
    def test_only_exact_candidate_for_presealed_day(self):
        from unittest.mock import patch,Mock
        from io import BytesIO
        from atlas_datahub.pac_pair import fetch_history
        now=dt.datetime(2026,12,30,10,tzinfo=dt.timezone.utc)
        pac=Mock()
        pac.completed_cutoff.return_value=dt.date(2026,12,29)
        pac.listing_calendar.return_value.previous_session.return_value=now-dt.timedelta(days=2)
        args=pac,dict(history_start='2010-01-01'),'EUNL.DE',now
        def parse(raw,ticker,start,day,cal):
            if day=='2026-12-29':raise ValueError('INCOMPLETE_ADJUSTED_HISTORY')
            return [dict(date=day,close=100.)]
        with patch('atlas_datahub.pac_pair.urlopen',side_effect=lambda *a,**kw:BytesIO(b'1')),patch('atlas_datahub.pac_pair.parse_history',side_effect=parse):
            with self.assertRaisesRegex(ValueError,'NO_VERIFIED_HISTORY'):
                fetch_history(*args)
            rows,meta=fetch_history(*args,sealed_tail='2026-12-29')
            self.assertEqual(rows[-1]['date'],'2026-12-28')
            self.assertEqual(meta['missing_tail'],'2026-12-29')
