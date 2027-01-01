"""Protect producer freshness checks from a year-end calendar cutoff."""
import datetime as dt
import unittest
import exchange_calendars as xc


class CalendarHorizon(unittest.TestCase):
    def test_singapore_crosses_year_end(self):
        cal = xc.get_calendar('XSES')
        self.assertEqual(cal.next_session('2026-12-31').date(), dt.date(2027, 1, 4))
        self.assertFalse(cal.is_session('2027-01-01'))
