"""Market-data freshness invariants for the original forward PAPER input."""
from __future__ import annotations

import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT.parent/'live_v4'))
import live_model
import run_live


def frame(last):
    dates=pd.date_range('2026-11-17',last,freq='B',name='Date')
    return pd.DataFrame({'adj_open':100.,'adj_close':101.,
                         'raw_close':101.,'volume':1000.,
                         'adjustment_source':'VENDOR_ADJUSTED_CLOSE'},index=dates)


class ExactUSPriceFreshnessTests(unittest.TestCase):
    def test_us_equities_must_match_confirmed_spy_session(self):
        with self.assertRaisesRegex(ValueError,'STALE_REQUIRED_US_EOD'):
            live_model.check_required_us_closes(
                {'PANW':frame('2026-11-18'),'KO':frame('2026-11-19')},
                {'PANW','KO'},dt.date(2026,11,19))

    def test_all_verified_us_bars_pass(self):
        status=live_model.check_required_us_closes(
            {'PANW':frame('2026-11-19'),'KO':frame('2026-11-19')},
            {'PANW','KO'},dt.date(2026,11,19))
        self.assertEqual(status['status'],'COMPLETE')
        self.assertEqual(status['us_symbols_verified'],2)

    def test_historical_inactive_tickers_are_not_required(self):
        status=live_model.check_required_us_closes(
            {'PANW':frame('2026-11-19'),'OLD':frame('2026-11-18')},
            {'PANW'},dt.date(2026,11,19))
        self.assertEqual(status['us_symbols_verified'],1)

    def test_missing_current_us_bar_cannot_be_called_a_holiday(self):
        self.assertTrue(live_model.requires_same_us_close('PANW'))
        self.assertTrue(live_model.requires_same_us_close('XLK'))
        self.assertFalse(live_model.requires_same_us_close('SPY'))
        self.assertFalse(live_model.requires_same_us_close('7203.T'))

    def test_stale_cache_cannot_cover_failed_live_us_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)
            frame('2026-11-18').to_csv(
                cache/live_model._cache_filename('PANW'),compression='gzip')
            with mock.patch.object(live_model,'CACHE',cache),mock.patch.object(
                live_model.urllib.request,'urlopen',
                side_effect=RuntimeError('vendor unavailable')),mock.patch.object(
                live_model.time,'sleep',return_value=None):
                with self.assertRaisesRegex(RuntimeError,'Yahoo adjusted chart unavailable'):
                    live_model._chart('PANW',dt.date(2026,11,19),
                                      require_current_us=True)

    def test_same_session_legacy_cache_without_adjustment_proof_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)
            frame('2026-11-19').drop(columns=['adjustment_source']).to_csv(
                cache/live_model._cache_filename('PANW'),compression='gzip')
            with mock.patch.object(live_model,'CACHE',cache),mock.patch.object(
                live_model.urllib.request,'urlopen',
                side_effect=RuntimeError('vendor unavailable')),mock.patch.object(
                live_model.time,'sleep',return_value=None):
                with self.assertRaisesRegex(RuntimeError,'Yahoo adjusted chart unavailable'):
                    live_model._chart('PANW',dt.date(2026,11,19),
                                      require_current_us=True)

    def test_same_session_cached_validated_eod_allowed_when_vendor_is_down(self):
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)
            frame('2026-11-19').to_csv(
                cache/live_model._cache_filename('PANW'),compression='gzip')
            with mock.patch.object(live_model,'CACHE',cache),mock.patch.object(
                live_model.urllib.request,'urlopen',
                side_effect=RuntimeError('vendor unavailable')),mock.patch.object(
                live_model.time,'sleep',return_value=None):
                received=live_model._chart('PANW',dt.date(2026,11,19),
                                           require_current_us=True)
                self.assertEqual(str(received.index[-1].date()),'2026-11-19')

    def test_strict_equity_feed_retries_with_a_fresh_url_and_keeps_the_date_gate(self):
        day=dt.date(2026,11,19)
        def chart(last):
            dates=pd.date_range(end=last,periods=350,freq='B',tz='UTC')
            prices=[100.]*len(dates)
            data={'timestamp':[int(t.timestamp()) for t in dates],
                  'meta':{'currency':'GBP','exchangeName':'LSE','exchangeTimezoneName':'Europe/London'},
                  'indicators':{'quote':[{'open':prices,'close':prices,'volume':prices}],
                                'adjclose':[{'adjclose':prices}]}}
            return io.BytesIO(json.dumps({'chart':{'result':[data]}}).encode())
        for recovered in (True,False):
            with self.subTest(recovered=recovered), tempfile.TemporaryDirectory() as folder:
                cache=Path(folder)
                requests=[]
                def respond(request,**kwargs):
                    requests.append(urlsplit(request.full_url))
                    return chart(day if recovered and len(requests)==3 else day-dt.timedelta(days=1))
                with mock.patch.object(live_model,'CACHE',cache), mock.patch.object(
                    live_model.urllib.request,'urlopen',side_effect=respond
                ), mock.patch.object(live_model,'expected_local_close',return_value=day), mock.patch.object(
                    live_model,'is_final_bar',return_value=True
                ), mock.patch.object(live_model.time,'sleep'):
                    if recovered:
                        data=live_model._chart('AZN.L',day,require_current_us=True)
                        self.assertEqual(data.index[-1].date(),day)
                    else:
                        with self.assertRaisesRegex(RuntimeError,'STALE_REQUIRED_LOCAL_EOD'):
                            live_model._chart('AZN.L',day,require_current_us=True)
                        self.assertFalse((cache/live_model._cache_filename('AZN.L')).exists())
                original=parse_qs(requests[0].query)
                retried=parse_qs(requests[2].query)
                self.assertEqual(requests[0].hostname,requests[2].hostname)
                self.assertEqual(original['period1'],retried['period1'])
                self.assertNotEqual(original['period2'],retried['period2'])

    def test_equity_cache_key_changes_between_runs_for_same_session(self):
        day=dt.date(2026,12,4)
        with tempfile.TemporaryDirectory() as folder:
            requests=[]
            def respond(request,**kwargs):
                requests.append(urlsplit(request.full_url))
                raise RuntimeError('vendor unavailable')
            with mock.patch.object(live_model,'CACHE',Path(folder)), mock.patch.object(
                live_model.urllib.request,'urlopen',side_effect=respond
            ), mock.patch.object(live_model,'expected_local_close',return_value=day), mock.patch.object(
                live_model.time,'sleep'
            ), mock.patch.object(live_model.time,'time',return_value=1796457600) as clock:
                for timestamp in (1796457600,1796457720):
                    clock.return_value=timestamp
                    with self.assertRaisesRegex(RuntimeError,'Yahoo adjusted chart unavailable'):
                        live_model._chart('SAP.DE',day,require_current_us=True)
            self.assertEqual(len(requests),8)
            self.assertEqual(requests[0].hostname,requests[4].hostname)
            first,second=(parse_qs(requests[i].query) for i in (0,4))
            self.assertEqual(first['period1'],second['period1'])
            self.assertNotEqual(first['period2'],second['period2'])
            minimum=int(dt.datetime.combine(day+dt.timedelta(days=1),dt.time.min,dt.timezone.utc).timestamp())
            self.assertTrue(all(int(parse_qs(req.query)['period2'][0])>=minimum for req in requests))

    def test_short_chart_recovery_end_to_end_and_stale_rejection(self):
        day=dt.date(2026,12,8)
        previous=day-dt.timedelta(days=1)
        full_dates=pd.date_range(end=previous,periods=350,freq='B',tz='UTC')
        current_dates=pd.date_range(end=day,periods=30,freq='B',tz='UTC')
        def chart(dates,volume=1000.):
            prices=[100.]*len(dates)
            data={'timestamp':[int(t.timestamp()) for t in dates],
                  'meta':{'symbol':'AZN.L','currency':'GBP','exchangeName':'LSE','exchangeTimezoneName':'Europe/London'},
                  'indicators':{'quote':[{'open':prices,'close':prices,'volume':[volume]*len(dates)}],
                                'adjclose':[{'adjclose':prices}]}}
            return io.BytesIO(json.dumps({'chart':{'result':[data]}}).encode())
        for good in (True,False):
            with self.subTest(good=good), tempfile.TemporaryDirectory() as folder:
                cache=Path(folder)
                requests=[]
                def respond(request,**kwargs):
                    requests.append(urlsplit(request.full_url))
                    return chart(full_dates) if len(requests)<=4 else chart(current_dates,1000. if good else 1001.)
                with mock.patch.object(live_model,'CACHE',cache), mock.patch.object(
                    live_model.urllib.request,'urlopen',side_effect=respond
                ), mock.patch.object(live_model,'expected_local_close',side_effect=lambda symbol,d,*args:d), mock.patch.object(
                    live_model,'is_final_bar',return_value=True
                ), mock.patch.object(live_model.time,'sleep'):
                    if good:
                        result=live_model._chart('AZN.L',day,require_current_us=True)
                        self.assertEqual(len(result),351)
                        self.assertEqual(result.index[-1].date(),day)
                        self.assertTrue((cache/live_model._cache_filename('AZN.L')).exists())
                        self.assertEqual(len(requests),5)
                    else:
                        with self.assertRaisesRegex(RuntimeError,'STALE_REQUIRED_LOCAL_EOD'):
                            live_model._chart('AZN.L',day,require_current_us=True)
                        self.assertFalse((cache/live_model._cache_filename('AZN.L')).exists())
                        self.assertEqual(len(requests),6)
                windows=[int(parse_qs(req.query)['period1'][0]) for req in requests]
                self.assertEqual(len(set(windows[:4])),1)
                self.assertGreater(windows[4],windows[0])

    def test_monitor_window_filters_future_bars_and_preserves_history(self):
        day=dt.date(2026,12,11)
        previous=dt.date(2026,12,10)
        full_dates=pd.date_range(end=previous,periods=350,freq='B',tz='UTC')
        short_dates=pd.date_range(end=day,periods=7,freq='B',tz='UTC').append(
            pd.DatetimeIndex(['2026-12-14'],tz='UTC'))
        def chart(dates):
            prices=[100.]*len(dates)
            data={'timestamp':[int(t.timestamp()) for t in dates],
                  'meta':{'symbol':'AZN.L','currency':'GBP','exchangeName':'LSE','exchangeTimezoneName':'Europe/London'},
                  'indicators':{'quote':[{'open':prices,'close':prices,'volume':prices}],
                                'adjclose':[{'adjclose':prices}]}}
            return io.BytesIO(json.dumps({'chart':{'result':[data]}}).encode())
        with tempfile.TemporaryDirectory() as folder:
            requests=[]
            def respond(request,**kwargs):
                requests.append(urlsplit(request.full_url))
                return chart(full_dates if len(requests)<=5 else short_dates)
            now=dt.datetime(2026,12,12,9,tzinfo=dt.timezone.utc)
            with mock.patch.object(live_model,'CACHE',Path(folder)),mock.patch.object(
                live_model.urllib.request,'urlopen',side_effect=respond
            ),mock.patch.object(live_model,'expected_local_close',side_effect=lambda symbol,d,*args:d),mock.patch.object(
                live_model,'is_final_bar',return_value=True
            ),mock.patch.object(live_model.time,'sleep'),mock.patch.object(live_model.time,'time',return_value=now.timestamp()):
                result=live_model._chart('AZN.L',day,require_current_us=True)
            self.assertEqual(len(result),351)
            self.assertEqual(result.index[-1].date(),day)
            self.assertEqual(len(requests),6)
            self.assertEqual(result.iloc[-1]['recovery_policy'],'MONITOR_WINDOW_VERIFIED_OVERLAP_5')
            query=parse_qs(requests[-1].query)
            self.assertEqual(int(query['period1'][0]),int((now-dt.timedelta(days=12)).timestamp()))
            self.assertEqual(int(query['period2'][0]),int((now+dt.timedelta(days=2)).timestamp()))

    def test_batch_retries_only_required_late_closes_and_keeps_unrecovered_errors(self):
        day=dt.date(2026,11,19)
        accepted=frame('2026-11-19')
        audit=[]
        missed="STALE_REQUIRED_LOCAL_EOD expected=2026-11-19 observed=2026-11-18"
        required={'KO','AZN.L','AIR.PA','SPCX'}
        first=({'KO':accepted},{'AZN.L':missed,'AIR.PA':missed,'SPCX':'insufficient history','OLD':missed})
        with mock.patch.object(run_live,'get_adjusted',side_effect=[
            first,({'AZN.L':accepted},{'AIR.PA':'supplier unavailable'})
        ]) as get, mock.patch.object(run_live.time,'sleep') as sleep:
            data,errors=run_live.fetch_closes([*required,'OLD'],day,(45,90),audit,
                                             max_workers=8,require_current_us=required)
        self.assertEqual(set(data),{'KO','AZN.L'})
        self.assertEqual(set(errors),{'AIR.PA','SPCX','OLD'})
        self.assertEqual(get.call_args.args,({'AZN.L','AIR.PA'},day))
        sleep.assert_called_once_with(45)
        self.assertEqual(audit,[{'session':str(day),'delay_seconds':45,'retried':['AIR.PA','AZN.L'],
                                 'recovered':['AZN.L'],'still_missing':['AIR.PA']}])


if __name__=='__main__':
    unittest.main()

class AlternateVendorWindows(unittest.TestCase):
    def test_partial_december_window_cannot_change_listing_or_fill_next_day(self):
        day=dt.date(2026,12,28)
        times=pd.date_range(end=day,periods=353,freq='B',tz='UTC')
        def chart(index,symbol):
            px=[100.]*len(index)
            result=dict(timestamp=[int(t.timestamp()) for t in index],
                        meta=dict(symbol=symbol,currency='EUR',exchangeName='PAR',exchangeTimezoneName='Europe/Paris'),
                        indicators=dict(quote=[dict(open=px,close=px,volume=px)],adjclose=[dict(adjclose=px)]))
            return io.BytesIO(json.dumps({'chart':{'result':[result]}}).encode())
        for good in (True,False):
            with tempfile.TemporaryDirectory() as td:
                seen=[]
                def fetch(req,**kw):
                    q=parse_qs(urlsplit(req.full_url).query);seen.append(q)
                    if 'range' not in q:return chart(times[:-1],'ABC.PA')
                    return chart(times.append(pd.DatetimeIndex(['2026-12-29'],tz='UTC')),
                                 'ABC.PA' if good else 'OTHER.PA')
                with mock.patch.object(live_model,'CACHE',Path(td)),mock.patch.object(
                    live_model.urllib.request,'urlopen',side_effect=fetch),mock.patch.object(
                    live_model,'expected_local_close',return_value=day),mock.patch.object(
                    live_model,'is_final_bar',return_value=True),mock.patch.object(live_model.time,'sleep'):
                    frames,errors=live_model.get_adjusted(['ABC.PA'],day,require_current_us={'ABC.PA'})
                self.assertEqual(seen[1]['range'],['5y'])
                self.assertLessEqual(len(seen),6)
                if good:
                    self.assertFalse(errors)
                    self.assertEqual(frames['ABC.PA'].index[-1].date(),day)
                    self.assertEqual(frames['ABC.PA'].iloc[-1].recovery_policy,'VENDOR_FULL_5Y_CONFIRMED_SESSION')
                else:
                    self.assertFalse(frames)
                    self.assertIn('RECOVERY_WRONG_SYMBOL',errors['ABC.PA'])

class SelectiveFreeze(unittest.TestCase):
    def test_constituents_only(self):
        day=dt.date(2026,12,28)
        a=dict(stale_or_missing={s:dict(expected=str(day),observed=d) for s,d in (
            ('A','2026-12-24'),('B','None'),('C','2026-12-01'),('SPY','2026-12-24'))})
        with mock.patch.dict('os.environ',ATLAS_SELECTIVE_PAPER='1'):
            self.assertEqual(list(run_live.freeze_list(a,{'A','B','C'},day)),['A'])
