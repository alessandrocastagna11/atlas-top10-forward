"""Post-launch lifecycle and quote provenance regressions; no network."""
import copy,datetime as dt,json,os,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pandas as pd
import run as runner
from smoke import smoke

def tm(s):return dt.datetime.fromisoformat(s)
def quote(day,price=100.,mark_day=None):
    return {'decision_session':day,'close_eur':{'KO':price},'ticker_price_dates':{'KO':mark_day or day}}

class SharedInputAvailabilityTests(unittest.TestCase):
    def test_upstream_failure_defers_smoke_and_preserves_existing_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'source'
            forward=source/'forward'
            forward.mkdir(parents=True)
            status={'status':'PENDING_EXACT_DATA_OR_PARITY','signal_engine_status':'FAILED',
                    'last_verified_shared_input':{'decision_session':'2026-12-01'}}
            (forward/'latest_status.json').write_text(json.dumps(status))
            state=root/'ledger'/'robust'/'state.json'
            state.parent.mkdir(parents=True)
            state.write_text('{"orders":[]}')
            with patch.object(runner,'ROOT',root):
                smoke(source)
                with self.assertRaisesRegex(runner.UpstreamInputUnavailable,'2026-12-01'):
                    runner.run(source,'robust',tm('2026-12-03T08:30:00+00:00'))
            self.assertEqual(state.read_text(),'{"orders":[]}')
            self.assertEqual(sorted(p.name for p in state.parent.iterdir()),['state.json'])

    def test_missing_descriptor_in_success_report_remains_an_error(self):
        with self.assertRaisesRegex(ValueError,'Missing shared input'):
            runner.verified_input_descriptor({'signal_engine_status':'SIGNAL_READY'})

class QuoteEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.day='2026-11-30'
        self.now=tm('2026-12-01T15:40:00+00:00')
        self.m=SimpleNamespace(raw=SimpleNamespace(close_eur=pd.DataFrame({'KO':[100.]},index=[pd.Timestamp(self.day)])))
        self.meta={'ticker_price_dates':{'KO':self.day}}
    def check(self,q,meta=None,expected=None,require_all=True):
        return runner.verify_quote_evidence(['KO'],q,self.m,meta or self.meta,self.day,self.now,
            expected or (lambda *a:dt.date(2026,11,30)),require_all=require_all)
    def test_exact_quote_and_venue_holiday(self):
        self.check(quote(self.day))
        self.check(quote(self.day,mark_day='2026-11-27'),{'ticker_price_dates':{'KO':'2026-11-27'}},lambda *a:dt.date(2026,11,27))
    def test_stale_held_mark_rejected(self):
        with self.assertRaisesRegex(ValueError,'Stale held'):
            self.check(quote(self.day,mark_day='2026-11-27'),{'ticker_price_dates':{'KO':'2026-11-27'}})
    def test_price_or_date_disagrees_with_snapshot(self):
        with self.assertRaisesRegex(ValueError,'snapshot mismatch'):self.check(quote(self.day,101.))
        with self.assertRaisesRegex(ValueError,'snapshot mismatch'):self.check(quote(self.day,mark_day='2026-11-27'))
    def test_missing_and_unverified_held_evidence(self):
        with self.assertRaisesRegex(ValueError,'Missing held'):self.check({'close_eur':{'KO':100.}})
        with self.assertRaisesRegex(ValueError,'Unverified held'):self.check(quote(self.day),expected=lambda *a:None)
        self.check({},require_all=False)
    def test_no_future_or_naive_run(self):
        with self.assertRaisesRegex(ValueError,'Aware'):runner.run(Path('.'),'robust',dt.datetime(2026,11,30))

class AccountLifecycleTests(unittest.TestCase):
    def test_launch_pending_fill_idempotence_and_stale_rejection(self):
        # The CI checks out the same pinned shared source as production.
        path=os.environ.get('ATLAS_TEST_SOURCE')
        if not path:
            candidate=Path(__file__).resolve().parents[2]/'confidence'/'strict_shadow'/'v4_exact_source'
            path=str(candidate) if candidate.is_dir() else None
        if not path:self.skipTest('Shared source checkout absent')
        sys.path.insert(0,path)
        import live_model as lm,paper_account as pa,shared_inputs,model_proposal
        names=['KO']+['FAKE'+str(i) for i in range(299)]
        vintages=[(None,None,None,[{'symbol':n} for n in names[:100]],[{'symbol':n} for n in names[100:]])]
        def mk(day,price,observed=None):
            date=pd.Timestamp(day)
            m=SimpleNamespace(raw=SimpleNamespace(close_eur=pd.DataFrame({'KO':[price]},index=[date])))
            return m,{'ticker_price_dates':{'KO':observed or day}}
        def proposal(*a,**k):
            day=str(pd.Timestamp(a[2]).date())
            return {'decision_session':day,'regime_multiplier':.8,'possible_candidates':[{'ticker':'KO','weight_pct':12.,'meets_minimum_order_threshold':True,'indicative_allocation_eur':1200.}]}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source';forward=source/'forward';forward.mkdir(parents=True)
            out=root/'ledger'/'robust'
            def publish(day,price,observed=None):
                d={'decision_session':day,'roster_sha256':'test'}
                status={'decision_session':day,'signal_engine_status':'SIGNAL_READY','shared_input_status':'PUBLISHED_LOSSLESS','shared_input':d,
                    'universe_transition_audit':{'status':'EXPANDED_ACTIVE','decision_session':day,'active_roster_sha256':'test','active_symbols':names}}
                runner.hybrid.save(forward/'latest_status.json',status)
                runner.hybrid.save(forward/'latest_quotes.json',quote(day,price,observed))
                return mk(day,price,observed)
            with patch.object(runner,'ROOT',root),patch.object(runner,'install',side_effect=lambda m,*a:m),patch.object(shared_inputs,'load',return_value=(vintages,{},None)),patch.object(model_proposal,'proposal',side_effect=proposal),patch.object(pa,'ENGINE',pa.ENGINE),patch.object(pa,'POLICY',pa.POLICY),patch.object(lm,'build_model') as build:
                build.return_value=publish('2026-11-27',100.)
                runner.run(source,'robust',tm('2026-11-29T17:00:00+00:00'))
                self.assertEqual(runner.hybrid.load(out/'latest.json')['status'],'WAITING_FIRST_POST_LAUNCH_SIGNAL')
                build.return_value=publish('2026-11-30',100.)
                runner.run(source,'robust',tm('2026-12-01T10:00:00+00:00'))
                first=runner.hybrid.load(out/'state.json')
                self.assertEqual(first['orders'],[])
                self.assertEqual(first['pending']['proposal']['decision_session'],'2026-11-30')
                runner.run(source,'robust',tm('2026-12-01T11:00:00+00:00'))
                self.assertEqual(runner.hybrid.load(out/'state.json')['pending'],first['pending'])
                build.return_value=publish('2026-12-01',101.)
                runner.run(source,'robust',tm('2026-12-02T15:40:00+00:00'))
                second=runner.hybrid.load(out/'state.json')
                self.assertEqual(len(second['orders']),1)
                self.assertEqual(second['orders'][0]['date'],'2026-12-02')
                self.assertIsNone(second['pending'])
                self.assertEqual(second['orders'][0]['decision_date'],'2026-11-30')
                runner.run(source,'robust',tm('2026-12-02T16:00:00+00:00'))
                self.assertEqual(runner.hybrid.load(out/'state.json')['orders'],second['orders'])
                previous=(out/'state.json').read_bytes()
                build.return_value=publish('2026-12-02',102.,'2026-12-01')
                with self.assertRaisesRegex(ValueError,'Stale held'):
                    runner.run(source,'robust',tm('2026-12-03T15:40:00+00:00'))
                self.assertEqual((out/'state.json').read_bytes(),previous)
                publish('2026-11-27',100.)
                with self.assertRaisesRegex(ValueError,'regressed'):
                    runner.run(source,'robust',tm('2026-12-03T15:40:00+00:00'))
                self.assertEqual((out/'state.json').read_bytes(),previous)

if __name__=='__main__':unittest.main()
