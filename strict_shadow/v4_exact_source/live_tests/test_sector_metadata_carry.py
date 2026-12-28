import datetime as dt
import unittest
from run_live import carry_missing_sector_metadata

def vintage(day,sector,company='BROOKFIELD CORP LTD',currency='CAD',country='Canada'):
    row={'symbol':'BN.TO','company_name':company,'country':country,'currency':currency,'sector':sector,'market_cap_usd':1.}
    return (dt.date.fromisoformat(day),dt.date.fromisoformat(day),'sha-'+day,[],[row],'MARKET_CAP')

class SectorMetadataCarry(unittest.TestCase):
    def test_missing_sector_same_listing_preserves_source_and_history(self):
        old=vintage('2026-12-09','Financials')
        new=vintage('2026-12-10','Other')
        v,a=carry_missing_sector_metadata([old,new])
        self.assertEqual(v[0],old)
        self.assertEqual(new[4][0]['sector'],'Other')
        self.assertEqual(v[1][4][0]['sector'],'Financials')
        self.assertEqual(v[1][2],new[2])
        self.assertEqual(len(a),1)
        self.assertEqual(a[0]['prior_roster_sha256'],old[2])
    def test_never_suppress_known_sector_change(self):
        old=vintage('2026-12-09','Financials')
        new=vintage('2026-12-10','Industrials')
        v,a=carry_missing_sector_metadata([old,new])
        self.assertEqual(v[1],new)
        self.assertEqual(a,[])
    def test_never_carry_across_identity_or_currency_change(self):
        old=vintage('2026-12-09','Financials')
        for new in (vintage('2026-12-10','Other',company='OTHER ISSUER'),
                    vintage('2026-12-10','Other',currency='USD'),
                    vintage('2026-12-10','Other',country='United States')):
            v,a=carry_missing_sector_metadata([old,new])
            self.assertEqual(v[1],new)
            self.assertEqual(a,[])
    def test_no_future_sector_fill(self):
        old=vintage('2026-12-09','Other')
        new=vintage('2026-12-10','Financials')
        v,a=carry_missing_sector_metadata([old,new])
        self.assertEqual(v[0],old)
        self.assertEqual(a,[])

class ReviewedBrookfield(unittest.TestCase):
    def test_exact_vintages_only(self):
        def stamp(v,sha):
            return (*v[:2],sha,*v[3:])
        old=stamp(vintage('2026-12-09','Financials'),'d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041')
        sha='285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843'
        new=stamp(vintage('2026-12-11','Other','BROOKFIELD CLASS A'),sha)
        v,a=carry_missing_sector_metadata([old,new])
        self.assertEqual(v[1][4][0]['sector'],'Financials')
        self.assertEqual(new[4][0]['sector'],'Other')
        self.assertEqual(a[0]['policy'],'REVIEWED_TSX_BN_G16237102_20261211')
        for wrong in [stamp(new,'revised'),stamp(vintage('2026-12-12','Other','BROOKFIELD CLASS A'),sha),
                      stamp(vintage('2026-12-11','Other','BROOKFIELD CLASS A','USD'),sha),
                      stamp(vintage('2026-12-11','Industrials','BROOKFIELD CLASS A'),sha),
                      stamp(vintage('2026-12-11','Other','BNCC'),sha)]:
            self.assertEqual(carry_missing_sector_metadata([old,wrong]),([old,wrong],[]))
        self.assertEqual(carry_missing_sector_metadata([stamp(old,'revised'),new])[1],[])
