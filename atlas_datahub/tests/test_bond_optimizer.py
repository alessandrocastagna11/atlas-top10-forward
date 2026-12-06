import unittest
from importlib.util import find_spec
from atlas_datahub.bond_optimizer import prepare,optimize

def candidate(isin,kind,maturity,coupon,price):
    return {"isin":isin,"kind":kind,"maturity":maturity,"coupon_pct":coupon,
            "terms_state":"VERIFIED_REGULAR_TERMS",
            "quote":{"isin":isin,"kind":kind,"currency":"EUR","basis":"MOT_REFERENCE","session":"2026-12-04",
                     "price":price,"source":"synthetic fixture"}}
def fixture():
    return {"capital":10000,"settlement":"2026-12-08","horizon":"2028-12-08",
            "quote_session":"2026-12-04","fee_per_order":5,"max_titles":2,"reinvest_pct":2,
            "candidates":[candidate("IT0005416570","BTP","2027-09-15",4,99),
                          candidate("IT0005744930","BOT","2027-11-12",0,96)]}
class OptimizerInputs(unittest.TestCase):
    def test_expired_quote_and_terms(self):
        r=fixture();r["candidates"][0]["quote"]["session"]="2026-12-03"
        r["candidates"][1]["terms_state"]="UNKNOWN"
        self.assertEqual(len(prepare(r)[-2]),0)
    def test_duplicate(self):
        r=fixture();r["candidates"].append(r["candidates"][0])
        with self.assertRaises(ValueError):prepare(r)
@unittest.skipUnless(find_spec("scipy"),"optimizer integration dependency")
class OptimizerTests(unittest.TestCase):
    def test_budget_and_horizon(self):
        r=optimize(fixture())
        self.assertEqual(r["status"],"OPTIMAL_IN_PER_LOT_MODEL_REPRICED")
        self.assertLessEqual(float(r["outlay"]),10000)
        self.assertTrue(all(v["maturity"]<="2028-12-08" and v["nominal"]%1000==0 for v in r["selected"]))
    def test_concentration_and_buckets(self):
        a=fixture();a["max_cost_fraction"]=.6
        a["buckets"]=[{"through":"2027-10-01","min_nominal":1000},{"through":"2028-12-08","min_nominal":1000}]
        r=optimize(a);self.assertEqual(r["status"],"OPTIMAL_IN_PER_LOT_MODEL_REPRICED")
        self.assertEqual(len(r["selected"]),2)
        self.assertTrue(all(float(v["outlay"])<=6000 for v in r["selected"]))
    def test_infeasible(self):
        a=fixture();a["buckets"]=[{"through":"2027-01-01","min_nominal":1000}]
        self.assertEqual(optimize(a)["status"],"INFEASIBLE")
    def test_no_candidates(self):
        a=fixture();a["candidates"]=[]
        self.assertEqual(optimize(a)["status"],"NO_ELIGIBLE_CANDIDATES")

class ScreenerTests(unittest.TestCase):
    def test_screen_sorted_and_fee(self):
        from atlas_datahub.bond_optimizer import screen
        r=screen(fixture())
        self.assertEqual(len(r["rows"]),2)
        self.assertGreaterEqual(r["rows"][0]["net_xirr_pct"],r["rows"][1]["net_xirr_pct"])
        self.assertEqual(r["state"],"SCENARIO_ONLY")
    def test_annual_calendar(self):
        from atlas_datahub.bond_optimizer import annual_calendar
        r=annual_calendar({"status":"OPTIMAL_IN_PER_LOT_MODEL_REPRICED","cashflows":[
            {"date":"2027-01-01","coupon_net":"20","principal_net":"0","net":"20"},
            {"date":"2027-12-01","coupon_net":"20","principal_net":"1000","net":"1020"}]})
        self.assertEqual(r,[{"year":2027,"coupon_net":"40","principal_net":"1000","net":"1040"}])
