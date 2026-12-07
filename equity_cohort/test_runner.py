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

    def test_isolation_rollback_keeps_sibling_and_rank(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for name in ('confidence70','hybrid'):
                r.save(root/'equity_cohort'/name/'ledger.json',{'cash':10000})
            def fail():
                f=root/'equity_cohort/confidence70'
                r.save(f/'ledger.json',{'cash':1})
                r.save(f/'ranking_latest.json',{'ranking':['AAPL']})
                raise ValueError('bad data')
            a=r.isolated(root,'confidence70',fail,target='2026-12-08')
            self.assertEqual(a['status'],'DEFERRED_ENGINE_ONLY')
            self.assertEqual(r.read(root/'equity_cohort/confidence70/ledger.json')['cash'],10000)
            self.assertEqual(r.read(root/'equity_cohort/hybrid/ledger.json')['cash'],10000)
            self.assertEqual(r.read(root/'equity_cohort/confidence70/ranking_latest.json')['ranking'],['AAPL'])
    def test_unrelated_price_quarantine_does_not_block_reference_engine(self):
        q={'instruments':{'BP.L':{'rank_allowed_if_price_features_verified':False}}}
        r.qgate(q,['AAPL'],{})
        with self.assertRaises(ValueError):r.qgate(q,['BP.L'],{})

    def test_guard_masks_trade_not_valuation(self):
        import types
        from datetime import date
        class D:
            def date(self):return date(2026,12,8)
        sim=types.SimpleNamespace(simulate_tax_aware=fixture_sim)
        j={'2026-12-08':{'symbols':['BP.L']}};d=[]
        original,guarded=r.guarded_simulator(sim,j,{},d)
        self.assertEqual(guarded(D()),['SELL:AAPL','BUY:AAPL'])
        self.assertEqual(len(d),2)
        self.assertEqual(original(D()),['SELL:BP.L','BUY:BP.L','SELL:AAPL','BUY:AAPL'])

def fixture_sim(date):
    cash=total_fees=total_slippage=total_traded=capital_tax=0
    events=[]
    def sell(date,ticker,reason):
        nonlocal cash, total_fees, total_slippage, total_traded, capital_tax
        events.append('SELL:'+ticker)
    def buy(date,ticker,reason):
        nonlocal cash, total_fees, total_slippage, total_traded
        events.append('BUY:'+ticker)
    for t in ('BP.L','AAPL'):
        sell(date,t,'test');buy(date,t,'test')
    return events

    # End-to-end cash-epoch release is tested separately with actual archive.

class ReleaseTests(unittest.TestCase):
    def test_cash_epoch_no_alpha_signal_does_not_authorize_trades(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);d=root/'equity_cohort'
            m={'archives':{k:{'commit':k} for k in r.ALL}}
            for n in r.FIVE:
                r.save(d/n/'ledger.json',r.blank(n,m))
                r.save(d/n/'latest.json',{'status':'RESET_CASH_READY_WAITING_COMMON_START'})
            r.save(root/'alpha_v2_dec08/ledger.json',{'state':{'session':None,'kernel':{'cash':10000.,'orders':0,'q':[]}}})
            r.save(root/'alpha_v2_dec08/latest.json',{'proof_status':None})
            z=r.release_gate(root,dt.datetime(2026,12,7,12,tzinfo=dt.timezone.utc),{},None)
            self.assertTrue(z['cash_baseline_only'])
            self.assertFalse(any(z['engine_trade_readiness'].values()))
            self.assertEqual(z['meaning'],'CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION')
            self.assertTrue(all(r.read(d/n/'ledger.json')['ledger']['session'] is None for n in r.FIVE))
            self.assertEqual(r.read(root/'alpha_v2_dec08/cohort_release.json'),z)
