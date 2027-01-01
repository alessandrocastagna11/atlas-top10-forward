"""Regression cases for calendar waits and immutable decision replays."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Record
from unittest.mock import patch

import pandas as pd
import point_in_time as pit
import runner


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / '2026-12-31.json'
        self.path.write_bytes(b'original')
        self.p = dict(decision_session=self.path.stem, source_sha256=pit.LEGACY_SOURCE)

    def test_only_exact_original_may_use_legacy_runner(self):
        with patch.object(pit, 'git_bytes', side_effect=[pit.LEGACY_PUBLICATION.encode(), b'original']):
            self.assertEqual(pit.identity(self.root,self.path,self.p,'new'),
                             (pit.LEGACY_PRODUCER,pit.LEGACY_RUNNER))
        for changed in (dict(self.p,source_sha256='0'*64),dict(self.p,decision_session='2026-12-30')):
            with patch.object(pit, 'git_bytes', side_effect=[pit.LEGACY_PUBLICATION.encode(),b'original']):
                with self.assertRaises(ValueError):
                    pit.identity(self.root,self.path,changed,'new')

    def test_modified_republished_or_missing_proof_is_rejected(self):
        for result in ([b''], [b'a\nb'], [b'a',b'changed'], [b'new',b'original']):
            with patch.object(pit,'git_bytes',side_effect=result):
                with self.assertRaises(ValueError):
                    pit.identity(self.root,self.path,self.p,'new')

    def test_new_proofs_require_pinned_code_and_producer(self):
        day='2027-01-08'
        path=self.root/(day+'.json')
        path.write_bytes(b'new')
        for origin,runner_id,valid in [('a'*40,'b',True),('a'*40,'old',False),('main','b',False)]:
            p=dict(decision_session=day,producer_commit=origin)
            with patch.object(pit,'git_bytes',side_effect=[b'sha', b'new',runner_id.encode()]):
                if valid:
                    self.assertEqual(pit.identity(self.root,path,p,'b'),(origin,'b'))
                else:
                    with self.assertRaises(ValueError):
                        pit.identity(self.root,path,p,'b')

    def test_archive_may_not_fall_back_to_current_input(self):
        import json
        status={'shared_input_status':'PUBLISHED_LOSSLESS','shared_input':dict(
            lossless_roundtrip_verified=True,decision_session=self.path.stem,sha256='other')}
        with patch.object(pit.subprocess,'run',return_value=Record(returncode=0)), \
             patch.object(pit,'git_bytes',side_effect=[b'2026-12-31T23:00:00+00:00',json.dumps(status).encode()]):
            with self.assertRaisesRegex(ValueError,'HISTORICAL_PRODUCER_MISMATCH'):
                pit.load_archive(self.root,pit.LEGACY_PRODUCER,self.path.stem,pit.LEGACY_SOURCE,None)


class Replay(unittest.TestCase):
    def test_only_sealed_dates_use_original_signals_and_risk(self):
        date,today=pd.Timestamp('2026-12-31'),pd.Timestamp('2027-01-04')
        def model(price):
            values=pd.Series([price,price+1],index=[date,today])
            return Record(pr_regime=values,pr_t8=values,bear_floor=values,
                          features=Record(close_eur=values),raw=object(),cash_rate=object(),
                          callbacks=lambda _: (lambda *a: 'new',lambda *a,**kw:'new',None,None))
        current=model(10)
        prior=model(1)
        sealed={date:Record(model=prior,select=lambda p,c:'prior',allocate=lambda *a:'prior')}
        replay=pit.replay_model(current,sealed)
        self.assertIs(replay.raw,current.raw)
        self.assertIs(replay.cash_rate,current.cash_rate)
        self.assertEqual(list(replay.pr_regime),[1,11])
        self.assertEqual(list(current.pr_regime),[10,11])
        select,weights,_,_=replay.callbacks(None)
        risk=pit.DatedRisk(Record(estimate_risky_volatility=lambda d,t,c,l:c.loc[d]),sealed)
        for day,label,expected in [(date,'prior',1),(today,'new',11)]:
            self.assertEqual(select(day,None,None,None,None,None),label)
            self.assertEqual(weights(None,None,None,decision_date=day),label)
            self.assertEqual(risk.estimate_risky_volatility(day,[],current.features.close_eur,10),expected)

    def test_global_state_restored_on_failure(self):
        lm=Record(v1=Record(TICKER_TO_SECTOR='a'), frozen=Record(usa_cols='b',region_strength='c'))
        with self.assertRaises(RuntimeError):
            with pit.globals_for(lm,('x','y','z')):
                self.assertEqual(lm.frozen.usa_cols,'y')
                raise RuntimeError()
        self.assertEqual((lm.v1.TICKER_TO_SECTOR,lm.frozen.usa_cols,lm.frozen.region_strength),('a','b','c'))

    def test_wait_is_not_a_waiver_for_any_engine(self):
        outcomes={k:dict(status='OK') for k in runner.FIVE}
        outcomes['alpha_v2']=dict(status='DEFERRED_ENGINE_ONLY',last_verified_ledger_unchanged=True,
            reason='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION',
            waiting_until_session='2027-01-04',requested_session='2026-12-31',real_money_orders=0)
        s=dict(session='2026-12-31',status='COHORT_PARTIAL_ACTIVE',paper_flex_enabled=True,
               release_publication_verified=True,real_money_orders=0,released=True,engine_outcomes=outcomes)
        holiday=dt.datetime(2027,1,1,9,tzinfo=dt.timezone.utc)
        self.assertTrue(runner.flex_wait_only(s,holiday))
        self.assertFalse(runner.flex_wait_only(s,holiday+dt.timedelta(days=3)))
        self.assertFalse(runner.flex_wait_only(dict(s,release_publication_verified=False),holiday))
        outcomes['robust']['status']='DEFERRED_ENGINE_ONLY'
        self.assertFalse(runner.flex_wait_only(s,holiday))
        outcomes['robust']['status']='OK'
        outcomes['alpha_v2']['reason']='PRICE_COVERAGE_BELOW_95_PERCENT'
        self.assertFalse(runner.flex_wait_only(s,holiday))

class CalendarCoverage(unittest.TestCase):
    def test_singapore_calendar_reaches_next_execution(self):
        import exchange_calendars as xc
        self.assertEqual(str(xc.get_calendar('XSES').next_session('2026-12-31').date()),
                         '2027-01-04')
