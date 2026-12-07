import datetime as dt,unittest,tempfile
from pathlib import Path
import runner as r
class Cohort(unittest.TestCase):
    def test_six_independent_accounts(self):
        m={'archives':{x:{'commit':x} for x in r.ALL}}
        a=[r.blank(x,m) for x in r.FIVE]
        self.assertEqual(len(r.ALL),6)
        self.assertTrue(all(x['ledger']['cash_eur']==10000 and not x['ledger']['orders'] for x in a))
        a[0]['ledger']['orders'].append('x');self.assertEqual(a[1]['ledger']['orders'],[])
    def test_quarantine_does_not_replace_targets(self):
        q={'instruments':{'BP.L':{'rank_allowed_if_price_features_verified':True}}}
        r.qgate(q,['AAPL'],{})
        with self.assertRaises(ValueError):r.qgate(q,['G::BP.L'],{})
    def test_prefix_rejects_rewrites(self):
        a={'orders':[1],'tax_ledger':[],'equity_history':{'a':10000}}
        with self.assertRaises(ValueError):r.check_prefix(a,dict(a,orders=[]))
    def test_release_missing_fails(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(FileNotFoundError):r.validate_release(Path(td),dt.datetime.now(dt.timezone.utc))
