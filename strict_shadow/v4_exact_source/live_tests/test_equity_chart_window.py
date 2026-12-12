"""Yahoo request window regressions, without network or financial writes."""
import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_model import _equity_chart_upper_bound

class EquityChartWindowTests(unittest.TestCase):
    def test_december_recovery_does_not_query_future(self):
        day=dt.date(2026,12,7)
        now=dt.datetime(2026,12,8,9,10,tzinfo=dt.timezone.utc)
        for attempt in range(4):
            bound=_equity_chart_upper_bound(day,now,attempt,True)
            self.assertLessEqual(bound,int(now.timestamp()))
            self.assertGreater(bound,int(dt.datetime(2026,12,8,tzinfo=dt.timezone.utc).timestamp()))
    def test_late_retry_stays_beyond_requested_day(self):
        day=dt.date(2026,12,7)
        now=dt.datetime(2026,12,10,tzinfo=dt.timezone.utc)
        self.assertEqual(_equity_chart_upper_bound(day,now,0),int(dt.datetime(2026,12,9,tzinfo=dt.timezone.utc).timestamp()))
        self.assertEqual(_equity_chart_upper_bound(day,now,2,True),int(dt.datetime(2026,12,8,12,tzinfo=dt.timezone.utc).timestamp()))
    def test_naive_clock_rejected(self):
        with self.assertRaisesRegex(ValueError,'UTC-aware'):
            _equity_chart_upper_bound(dt.date(2026,12,7),dt.datetime(2026,12,8))


class RecentHistoryRecoveryTests(unittest.TestCase):
    def setUp(self):
        import pandas as pd
        self.pd=pd
        self.index=pd.bdate_range('2026-10-01','2026-12-08')
        self.series=pd.DataFrame({
            'adj_open':100.0,'adj_close':101.0,'raw_close':101.0,
            'dividend':0.0,'volume':10000,'quote_currency':'EUR',
            'listing_exchange_vendor':'GER','quote_unit_scale':1.0,
            'adjustment_source':'VENDOR_ADJUSTED_CLOSE',
            'source_sha256':'test'},index=self.index)
        self.full=self.series.iloc[:-1].copy()
        self.recent=self.series.iloc[-21:].copy()
        self.expected=self.index[-1].date()

    def merge(self):
        from live_model import _merge_verified_recent_history
        return _merge_verified_recent_history(self.full,self.recent,self.expected)

    def test_verified_overlap_recovers_one_missing_session(self):
        self.pd.testing.assert_frame_equal(self.merge(),self.series)

    def test_changed_adjustment_basis_rejected(self):
        self.recent.loc[self.recent.index[0],'adj_close']=99.0
        with self.assertRaisesRegex(ValueError,'RECOVERY_HISTORY_MISMATCH'):
            self.merge()

    def test_changed_volume_rejected(self):
        self.recent.loc[self.recent.index[0],'volume']=10001
        with self.assertRaisesRegex(ValueError,'RECOVERY_HISTORY_MISMATCH'):
            self.merge()

    def test_missing_overlap_day_rejected(self):
        self.recent=self.recent.drop(self.recent.index[4])
        with self.assertRaisesRegex(ValueError,'RECOVERY_OVERLAP_INCOMPLETE'):
            self.merge()

    def test_new_dividend_rejected(self):
        self.recent.loc[self.recent.index[-1],'dividend']=1.0
        with self.assertRaisesRegex(ValueError,'RECOVERY_NEW_CORPORATE_ACTION'):
            self.merge()

    def test_stale_recent_chart_rejected(self):
        self.recent=self.recent.iloc[:-1]
        with self.assertRaisesRegex(ValueError,'RECOVERY_NOT_CURRENT'):
            self.merge()

    def test_wrong_listing_rejected(self):
        self.recent['listing_exchange_vendor']='NMS'
        with self.assertRaisesRegex(ValueError,'RECOVERY_BASIS_MISMATCH'):
            self.merge()


    def test_duplicate_session_rejected(self):
        self.recent=self.pd.concat([self.recent,self.recent.iloc[-1:]])
        with self.assertRaisesRegex(ValueError,'RECOVERY_DUPLICATE_SESSION'):
            self.merge()

    def test_missing_full_history_rejected(self):
        self.full=None
        with self.assertRaisesRegex(ValueError,'RECOVERY_NO_HISTORY'):
            self.merge()

    def test_tail_currency_change_rejected(self):
        self.recent.loc[self.recent.index[-1],'quote_currency']='USD'
        with self.assertRaisesRegex(ValueError,'RECOVERY_TAIL_BASIS_MISMATCH'):
            self.merge()

    def test_nonfinite_tail_volume_rejected(self):
        self.recent.loc[self.recent.index[-1],'volume']=float('nan')
        with self.assertRaisesRegex(ValueError,'RECOVERY_INVALID_TAIL'):
            self.merge()

    def test_negative_tail_price_rejected(self):
        self.recent.loc[self.recent.index[-1],'raw_close']=-1.0
        with self.assertRaisesRegex(ValueError,'RECOVERY_INVALID_TAIL'):
            self.merge()

    def test_multiple_tail_sessions_rejected(self):
        self.full=self.full.iloc[:-1]
        with self.assertRaisesRegex(ValueError,'RECOVERY_EXPECTED_ONE_SESSION'):
            self.merge()

    def test_unsorted_recent_history_rejected(self):
        self.recent=self.recent.iloc[::-1]
        with self.assertRaisesRegex(ValueError,'RECOVERY_UNSORTED_HISTORY'):
            self.merge()


    def test_monitor_window_requires_five_matching_prior_sessions(self):
        from live_model import _merge_verified_recent_history
        short=self.series.iloc[-6:].copy()
        self.pd.testing.assert_frame_equal(
            _merge_verified_recent_history(self.full,short,self.expected,min_overlap=5),
            self.series)
        with self.assertRaisesRegex(ValueError,'RECOVERY_OVERLAP_INCOMPLETE'):
            _merge_verified_recent_history(self.full,short.iloc[-5:],self.expected,min_overlap=5)
        with self.assertRaisesRegex(ValueError,'RECOVERY_OVERLAP_INCOMPLETE'):
            _merge_verified_recent_history(self.full,short,self.expected)
        short.loc[short.index[0],'adj_close']=99.0
        with self.assertRaisesRegex(ValueError,'RECOVERY_HISTORY_MISMATCH'):
            _merge_verified_recent_history(self.full,short,self.expected,min_overlap=5)
