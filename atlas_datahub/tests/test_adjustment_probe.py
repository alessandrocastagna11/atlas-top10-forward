import unittest
from atlas_datahub.adjustment_probe import compare, dividend_adjust, series, event_compare, ProbeError

class AdjustmentTests(unittest.TestCase):
    def test_scale_invariance(self):
        dates=[f"d{i:03}" for i in range(65)]
        a={d:100+i for i,d in enumerate(dates)}
        b={d:v/10 for d,v in a.items()}
        self.assertEqual(compare(a,b,set(dates))["status"],"SCREEN_PASS")
    def test_no_bridge_over_missing_session(self):
        a={"a":100,"b":105,"c":110};b={"a":100,"c":110}
        self.assertEqual(compare(a,b,set(a))["return_pairs"],0)
    def test_split_negative_control(self):
        a={"a":1000,"b":100};b={"a":100,"b":100}
        self.assertAlmostEqual(compare(a,b,set(a),["b"])["event_errors_bps"]["b"],9000)
    def test_dividend_adjustment(self):
        a={"a":100,"b":98,"c":99}
        b=dividend_adjust(a,{"b":2},set(a))
        self.assertAlmostEqual(b["a"],98)
        self.assertAlmostEqual(b["b"],98)
    def test_missing_data_blocks_rebuild(self):
        with self.assertRaises(ProbeError): dividend_adjust({"a":100},{"b":2},{"a","b"})
    def test_event_reconciliation(self):
        self.assertEqual(event_compare({"a":10},{"a":10})["status"],"MATCH")
        self.assertEqual(event_compare({"a":10},{"b":10})["status"],"REVIEW")
    def test_duplicate_session(self):
        with self.assertRaises(ProbeError):series([("a",10),("a",11)],{"a"},lambda x:x[0],lambda x:x[1])
