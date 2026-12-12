import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from atlas_datahub.bond_pipeline import join,run
from atlas_datahub.bonds import BondStore
from atlas_datahub.bond_optimizer import prepare
from datetime import datetime,timezone

def fixture():
    cat={"source":{"publication_date":"2026-11-30"},"rows":[{"isin":"IT0005416570","kind":"BTP","issue_date":"2020-07-16","maturity":"2027-09-15","coupon_annual_pct":"0.95","status":"ANNUAL_COUPON_CROSSCHECKED"}]}
    feed={"expected_session":"2026-12-04","records":[{"isin":"IT0005416570","kind":"BTP","venue":"MOTX","session":"2026-12-04","price":"98.489","currency":"EUR","basis":"DELAYED_LAST_TRADE_UNQUALIFIED","state":"REFERENCE_ONLY","trade_at":"2026-12-04T15:00:00+00:00","publication_at":"2026-12-04T15:00:01+00:00"}]}
    settings={"capital":10000,"settlement":"2026-12-08","horizon":"2028-12-08","quote_session":"2026-12-04","reinvest_pct":2,"fee_per_order":5}
    return cat,feed,settings
class PipelineTests(unittest.TestCase):
    def test_explicit_shadow_no_promotion(self):
        c,f,s=fixture();p,_=join(c,f,s,"2026-12-06T12:00:00+00:00")
        self.assertEqual(p["candidates"][0]["terms_state"],"ASSUMED_REGULAR_SHADOW")
        self.assertEqual(p["candidates"][0]["quote"]["basis"],"DELAYED_LAST_TRADE_UNQUALIFIED")
        self.assertEqual(len(prepare(p)[-2]),1)
        p["allow_indicative_shadow"]=False
        self.assertEqual(len(prepare(p)[-2]),0)
    def test_missing_and_coupon_unverified(self):
        c,f,s=fixture();f["records"]=[]
        self.assertEqual(join(c,f,s,"2026-12-06T12:00:00+00:00")[1],{"no_unambiguous_trade":1})
        c,f,s=fixture();c["rows"][0]["status"]="TERMS_REQUIRE_VERIFICATION"
        self.assertEqual(join(c,f,s,"2026-12-06T12:00:00+00:00")[1],{"coupon_unverified":1})
    def test_wrong_session_and_future_catalog(self):
        c,f,s=fixture();f["expected_session"]="2026-12-03"
        with self.assertRaises(ValueError):join(c,f,s,"2026-12-06T12:00:00+00:00")
        c,f,s=fixture();c["source"]["publication_date"]="2026-12-05"
        with self.assertRaises(ValueError):join(c,f,s,"2026-12-06T12:00:00+00:00")
    def test_wrong_source_snapshot(self):
        c,f,s=fixture()
        with TemporaryDirectory() as work:
            st=BondStore(Path(work)/"db");ck=st.save("OFFICIAL_CIRCULATION",c);fk=st.save("EURONEXT_MOT_DIAGNOSTIC",dict(f,catalog_sha256="wrong"))
            with self.assertRaises(ValueError):run(st,s,ck,fk)

    def test_user_limits_pass_through(self):
        c,f,s=fixture();s.update(max_cost_fraction=.2,max_cost_fraction_by_isin={"IT0005416570":.1},
            long_term_after="2027-01-01",max_long_term_fraction=.3)
        p,_=join(c,f,s,"2026-12-06T12:00:00+00:00")
        self.assertEqual(p["max_long_term_fraction"],.3)
        self.assertEqual(p["max_cost_fraction_by_isin"],{"IT0005416570":.1})
