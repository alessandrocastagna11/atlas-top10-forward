import datetime as dt
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock
import numpy as np
import pandas as pd
from atlas_datahub.recovery_v3 import (Request,Candidate,Qualification,recover,recover_batch,
    RecoveryJournal,history_digest)
from atlas_datahub.store import Store
from atlas_datahub.equity_parity import NUMERIC

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.days=tuple(x.date().isoformat() for x in pd.bdate_range(end="2026-12-07",periods=310))
        self.now=dt.datetime(2026,12,7,23,tzinfo=dt.timezone.utc)
        self.listing=dict(ticker="IBM",mic="XNYS",currency="USD",unit="USD",timezone="America/New_York")
        self.r=Request("IBM",self.listing,self.days,"2026-12-07T21:00:00+00:00","fixture-calendar",
                       "2026-12-08T14:30:00+00:00")
        self.f=pd.DataFrame(np.tile([100.,101.,102.,1000.,0.],(310,1)),
                            columns=NUMERIC,index=pd.DatetimeIndex(self.days))
        self.prefix=self.f.iloc[:-1].copy()
        self.c={}
        self.q={}
        for name in ("alpha","beta","gamma"):
            self.c[name]=Candidate(name,name,name,self.listing,self.f.copy(),self.now.isoformat(),
                                   "a"*64,"b"*64,"TEST_BASIS",True)
            self.q[name]=Qualification(name,self.listing,name,name,"TEST_BASIS","c"*64,
                                       "2026-12-09T00:00:00+00:00",True,False)
    def run_recovery(self,primary=None,previous=True,names=("alpha","beta"),**kw):
        loaders={name:Mock(return_value=self.c[name]) for name in names}
        f,r=recover(self.r,primary,self.prefix if previous else None,loaders,self.q,self.now,**kw)
        return f,r,loaders
    def test_primary_healthy_no_secondary_requests(self):
        f,r,loaders=self.run_recovery(self.f)
        self.assertIs(f,self.f)
        self.assertEqual(r["status"],"PRIMARY_HEALTHY")
        for load in loaders.values():load.assert_not_called()
    def test_two_independent_full_histories_recover_shadow(self):
        f,r,_=self.run_recovery()
        self.assertEqual(r["status"],"SHADOW_RECOVERED")
        self.assertFalse(r["execution_authorized"])
        self.assertEqual(r["history_sha256"],history_digest(f))
        self.assertFalse(r["storage_authorized"])
    def test_missing_qualification_never_calls(self):
        self.q={}
        f,r,loaders=self.run_recovery()
        self.assertIsNone(f)
        for load in loaders.values():load.assert_not_called()
    def test_raw_only_rejected(self):
        self.c["beta"]=replace(self.c["beta"],frame=self.f[["raw_close"]])
        f,r,_=self.run_recovery()
        self.assertIsNone(f)
        self.assertEqual(r["attempts"]["beta"],"INCOMPLETE_HISTORY_FIELDS")
    def test_shared_provider_family_rejected(self):
        self.c["beta"]=replace(self.c["beta"],action_family="alpha")
        self.q["beta"]=replace(self.q["beta"],action_family="alpha")
        f,r,_=self.run_recovery()
        self.assertIsNone(f)
        self.assertEqual(r["status"],"SHARED_UPSTREAM_NOT_INDEPENDENT")
    def test_current_disagreement_not_majority_vote(self):
        b=self.f.copy();b.iloc[-1,0]+=1
        self.c["gamma"]=replace(self.c["gamma"],frame=b)
        f,r,_=self.run_recovery(names=("alpha","beta","gamma"))
        self.assertIsNone(f)
        self.assertEqual(r["status"],"DISAGREEMENT_QUARANTINED")
    def test_history_revision_blocked(self):
        b=self.f.copy();b.iloc[1,4]=.5
        self.c["beta"]=replace(self.c["beta"],frame=b)
        f,r,_=self.run_recovery()
        self.assertIsNone(f)
        self.assertEqual(r["attempts"]["beta"],"HISTORICAL_REVISION_REVIEW")
        f,r,loads=self.run_recovery(b)
        self.assertEqual(r["status"],"QUARANTINED_REVISION")
        for load in loads.values():load.assert_not_called()
    def test_calendar_gap_and_wrong_currency(self):
        self.c["alpha"]=replace(self.c["alpha"],frame=self.f.drop(self.f.index[1]))
        self.c["beta"]=replace(self.c["beta"],listing=dict(self.listing,currency="JPY"))
        f,r,_=self.run_recovery()
        self.assertIsNone(f)
        self.assertEqual(r["attempts"]["alpha"],"HISTORY_SESSION_GAP_OR_EXTRA")
        self.assertEqual(r["attempts"]["beta"],"LISTING_IDENTITY_MISMATCH")
    def test_after_cutoff_no_recovery(self):
        self.now=dt.datetime(2026,12,8,15,tzinfo=dt.timezone.utc)
        f,r,loads=self.run_recovery()
        self.assertEqual(r["status"],"MISSED_DECISION_WINDOW")
        for load in loads.values():load.assert_not_called()
    def test_future_and_unverified_actions(self):
        self.c["alpha"]=replace(self.c["alpha"],observed_at="2026-12-08T00:00:00+00:00")
        self.c["beta"]=replace(self.c["beta"],actions_complete=False)
        f,r,_=self.run_recovery()
        self.assertIsNone(f)
        self.assertEqual(r["attempts"]["alpha"],"OBSERVATION_OUTSIDE_CAUSAL_WINDOW")
        self.assertEqual(r["attempts"]["beta"],"CORPORATE_ACTION_EVIDENCE_MISSING")
    def test_budget_and_no_prefix(self):
        f,r,loads=self.run_recovery(max_attempts=1)
        self.assertIsNone(f)
        loads["beta"].assert_not_called()
        f,r,loads=self.run_recovery(previous=False)
        self.assertEqual(r["status"],"NO_CANONICAL_PREFIX")
        for load in loads.values():load.assert_not_called()
    def test_batch_isolates_failed_symbol_and_preserves_primary(self):
        other=replace(self.r,instrument="SPY",listing=dict(self.listing,ticker="SPY"))
        f,r=recover_batch({"IBM":self.r,"SPY":other},{"IBM":self.f},{"IBM":self.prefix},{},{},self.now)
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(r["received"],1)
        self.assertIs(f["IBM"],self.f)
    def test_journal_requires_storage_permission_and_hash(self):
        f,r,_=self.run_recovery()
        with tempfile.TemporaryDirectory() as td:
            store=Store(Path(td)/"test.db");journal=RecoveryJournal(store)
            key=journal.record(r,self.now)
            self.assertEqual(journal.record(r,self.now),key)
            with self.assertRaisesRegex(ValueError,"PRIVATE_STORAGE_NOT_AUTHORIZED"):
                journal.record(r,self.now,f)
            self.q={k:replace(v,private_storage_authorized=True) for k,v in self.q.items()}
            f,r,_=self.run_recovery()
            b=f.copy();b.iloc[-1,0]+=1
            with self.assertRaisesRegex(ValueError,"HISTORY_HASH_MISMATCH"):
                journal.record(r,self.now,b)
            journal.record(r,self.now,f)
            with store.transaction() as con:
                self.assertEqual(con.execute("select count(*) from v3_recovery_receipts").fetchone()[0],2)
