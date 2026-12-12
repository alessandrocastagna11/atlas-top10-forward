import datetime as dt,unittest
import pandas as pd
from atlas_datahub.parallel import same_holdings_nav,compare_frame,due,top5_holdings

class ParallelTests(unittest.TestCase):
    def test_same_holdings_uses_exact_session_and_fx(self):
        h=[{'symbol':'X','quantity':2,'session':'2026-12-04'}]
        row={'session':'2026-12-04','currency':'USD','unit':'USD','raw_close':110}
        fx={'EURUSD=X':{'session':'2026-12-04','raw_close':1.1}}
        r=same_holdings_nav(500,h,'2026-12-04',{'X':row},fx,700,1000)
        self.assertAlmostEqual(r['shadow_same_holdings_nav_eur'],700)
        self.assertIsNone(same_holdings_nav(500,h,'2026-12-04',{'X':row},{},700,1000)['shadow_same_holdings_nav_eur'])
        self.assertIsNone(r['independent_orders'])
    def test_raw_adjusted_basis_differ(self):
        f=pd.DataFrame({'raw_close':[100.],'adj_close':[90.]},index=pd.to_datetime(['2026-12-04']))
        r={'session':'2026-12-04','unit':'USD','raw_close':100.,'adjusted_close':91.}
        self.assertEqual(compare_frame(f,r),'ADJUSTED_CLOSE_DISAGREES')
    def test_sunday_saudi_does_not_replace_friday_reference(self):
        from atlas_datahub.calendars import ExchangeCalendars
        cal=ExchangeCalendars()
        self.assertEqual(cal.session({'mic':'XSAU','timezone':'Asia/Riyadh'},'2026-12-04')[0],'MARKET_CLOSED')
    def test_top5_holding_uses_attested_source_date(self):
        self.assertEqual(top5_holdings({'positions':{'G::X':{'shares':2}}},{'source':{'ticker_price_dates':{'G::X':'2026-12-04'},'ticker_to_market_symbol':{'G::X':'X'}}}),[{'symbol':'X','quantity':2,'session':'2026-12-04'}])
    def test_weekend(self):
        self.assertEqual(due(dt.datetime(2026,12,6,20,tzinfo=dt.timezone.utc)),'2026-12-04')
