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
