import datetime as dt,unittest
from atlas_datahub.yahoo import select_daily_bar
from atlas_datahub.calendars import ExchangeCalendars
class DataQualityTests(unittest.TestCase):
    def test_exact_duplicates_and_conflicts(self):
        day=dt.date(2026,12,4)
        f={'open':[99,99],'high':[101,101],'low':[98,98],'close':[100,100],'volume':[8,8]}
        self.assertEqual(select_daily_bar([day,day],[1,2],f,[100,100],day),(day,0,2))
        f['close'][1]=101
        with self.assertRaisesRegex(ValueError,'Duplicate Yahoo session'):
            select_daily_bar([day,day],[1,2],f,[100,100],day)
    def test_nse_cas_and_scope(self):
        c=ExchangeCalendars();l={'mic':'XNSE','timezone':'Asia/Kolkata'}
        self.assertIn('T10:00:00',c.session(l,'2026-12-04')[1])
        self.assertIn('T10:15:00',c.session(l,'2026-12-07')[1])
        self.assertEqual(c.session(l,'2026-12-25')[0],'MARKET_CLOSED')
        self.assertEqual(c.session(l,'2027-01-04')[0],'CALENDAR_UNVERIFIED')
