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
    def test_late_alpha_preserves_empty_cash_and_records_missed_decision(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);d=root/'alpha_v2_dec08'
            state={'session':None,'kernel':{'cash':10000.,'orders':0,'q':[]},
                   'events':[],'equity':{}}
            original={'state':state,'state_sha256':r.digest(state)}
            r.save(d/'ledger.json',original)
            def fail():
                r.save(d/'ledger.json',{'state':{'cash':1}})
                r.save(d/'proofs/2026-12-08.json',{'unpublished':True})
                r.save(d/'latest.json',{'status':'BLOCKED','reason':'ALPHA_PROOF_AFTER_CLOSE_CUTOFF','state_sha256':original['state_sha256']})
                r.save(d/'observation/latest.json',{'signal':{'session':'2026-12-08','ranking':[]}})
                raise ValueError('ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF')
            for _ in range(2):
                result=r.isolated(root,'alpha_v2',fail,target='2026-12-08')
                self.assertEqual(result['status'],'DEFERRED_ENGINE_ONLY')
                self.assertEqual(r.read(d/'ledger.json'),original)
                self.assertFalse((d/'proofs/2026-12-08.json').exists())
                self.assertEqual(r.read(d/'latest.json')['reason'],'ALPHA_PROOF_AFTER_CLOSE_CUTOFF')
                receipt=r.read(d/'missed_decisions/2026-12-08.json')
                self.assertFalse(receipt['financial_state_changed'])
                self.assertEqual(receipt['next_action'],'ARM_ON_NEXT_TIMELY_CURRENT_SIGNAL')
                if _==0:first=receipt
                else:self.assertEqual(first,receipt)

    def test_alpha_with_existing_positions_is_never_rearmed(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);d=root/'alpha_v2_dec08'
            state={'session':'2026-12-07','kernel':{'cash':9000.,'orders':1,'q':[1.]},
                   'events':[{'action':'BUY'}],'equity':{'2026-12-07':10000.}}
            original={'state':state,'state_sha256':r.digest(state)}
            r.save(d/'ledger.json',original)
            def fail():
                r.save(d/'latest.json',{'status':'BLOCKED','reason':'ALPHA_PROOF_AFTER_CLOSE_CUTOFF','state_sha256':original['state_sha256']})
                r.save(d/'observation/latest.json',{'signal':{'session':'2026-12-08','ranking':[]}})
                raise ValueError('ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF')
            r.isolated(root,'alpha_v2',fail,target='2026-12-08')
            self.assertEqual(r.read(d/'ledger.json'),original)
            self.assertFalse((d/'missed_decisions/2026-12-08.json').exists())

    def test_alpha_current_frozen_observation_survives_financial_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);d=root/'alpha_v2_dec08'
            state={'session':None,'kernel':{'cash':10000.,'orders':0,'q':[]},
                   'events':[],'equity':{}}
            original={'state':state,'state_sha256':r.digest(state)}
            r.save(d/'ledger.json',original)
            signal={'session':'2026-12-09','archive_sha256':'a'*64,'producer_commit':'b'*40,'ranking':[]}
            def fail():
                r.save(d/'ledger.json',{'state':{'cash':1}})
                r.save(d/'observation/signals/2026-12-09.json',signal)
                r.save(d/'observation/latest.json',{'status':'OBSERVING_SIGNALS','requested_session':'2026-12-09','signal':signal})
                r.save(d/'proofs/2026-12-09.json',{'unpublished':True})
                raise ValueError('late')
            r.isolated(root,'alpha_v2',fail,target='2026-12-09')
            self.assertEqual(r.read(d/'ledger.json'),original)
            self.assertEqual(r.read(d/'observation/signals/2026-12-09.json'),signal)
            self.assertFalse((d/'proofs/2026-12-09.json').exists())
            def changed():
                bad=dict(signal,archive_sha256='c'*64)
                r.save(d/'observation/signals/2026-12-09.json',bad)
                r.save(d/'observation/latest.json',{'status':'OBSERVING_SIGNALS','requested_session':'2026-12-09','signal':bad})
                raise ValueError('late')
            r.isolated(root,'alpha_v2',changed,target='2026-12-09')
            self.assertEqual(r.read(d/'observation/signals/2026-12-09.json'),signal)
            self.assertEqual(r.read(d/'ledger.json'),original)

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

class CashRecovery(unittest.TestCase):
    def setUp(self):
        import pandas as pd
        from types import SimpleNamespace
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.folder=Path(self.t.name)
        self.now=dt.datetime.fromisoformat('2026-12-28T17:00:00+00:00')
        self.old=dict(cash_eur=100.,nav_net_eur=100.,orders=[],positions={},session='2026-12-10',
                      equity_history={'2026-12-10':100.},tax_ledger=[])
        self.index=pd.to_datetime(['2026-12-10','2026-12-11','2026-12-14'])
        self.cash=pd.Series([0.,0.,0.],index=self.index)
        self.status=dict(signal_engine_status='SIGNAL_READY',decision_session='2026-12-14',
                         cash_rate_audit={'status':'REFRESHED'},fx_freshness_audit={'blocked':[]},
                         local_eod_quote_audit={'stale_or_missing':{}})
        self.desc=dict(lossless_roundtrip_verified=True,sha256='s')
        self.core=SimpleNamespace(next_session=lambda d:'2026-12-11')
        r.save(self.folder/'execution_quarantine.json',{'2026-12-10':{'skip_all':False}})

    def start(self):
        return r.cash_gap(self.folder,self.old,'2026-12-14',self.cash,self.desc,self.status,self.core,self.now)

    def test_skip_missing_proof_only(self):
        days=self.start()
        self.assertEqual(len(days),3)
        j=r.read(self.folder/'execution_quarantine.json')
        self.assertFalse(j['2026-12-11']['skip_all'])
        self.assertTrue(j['2026-12-14']['skip_all'])
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):self.start()
        new=dict(self.old,session='2026-12-14',equity_history={str(d.date()):100. for d in days})
        r.verify_cash_gap(self.folder,self.old,new,days,self.cash,lambda d:.26,self.desc,self.now)
        receipts=r.read(self.folder/'reconstructed_sessions.json')
        self.assertEqual(len(receipts),2)
        self.assertTrue(r.missed_close(self.folder,'2026-12-11','2026-12-14',self.now))
        self.assertFalse(r.missed_close(self.folder,'2026-12-11','2026-12-14',self.now-dt.timedelta(days=16)))

    def test_do_not_skip_a_proof_or_holding(self):
        self.old['positions']={'X':1}
        with self.assertRaisesRegex(ValueError,'NON_CASH'):self.start()
        self.old['positions']={}
        r.save(self.folder/'proofs/2026-12-11.json',{})
        with self.assertRaisesRegex(ValueError,'PROOF_EXISTS'):self.start()

    def test_hole_and_nav_mismatch_block(self):
        self.cash.iloc[1]=float('nan')
        with self.assertRaisesRegex(ValueError,'INCOMPLETE'):self.start()
        self.cash.iloc[1]=0.
        days=self.start()
        with self.assertRaisesRegex(ValueError,'CASH_PATH'):
            r.verify_cash_gap(self.folder,self.old,self.old,days,self.cash,lambda d:.26,self.desc,self.now)
