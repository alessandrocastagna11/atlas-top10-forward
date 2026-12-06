import inspect,unittest
import numpy as np
from research.global_predictive_alpha_v2.recovered.replay_v2 import kernel
from research.global_predictive_alpha_v2.forward_kernel import advance,advance_kernel,empty_state,serialize,deserialize,assess_live_migration

class ExactAlphaKernelTests(unittest.TestCase):
    def fixture(self,seed,n=700,k=24):
        rng=np.random.default_rng(seed)
        P=100*np.exp(np.cumsum(rng.normal(.0003,.023,(n,k)),axis=0))
        raw=P.copy()
        rank=np.argsort(np.argsort(rng.normal(size=(n,k)),axis=1),axis=1).astype(float)+1.
        # Include low-ranked holdings, membership removals, stale marks,
        # unavailable execution, and a large concentration shock.
        P[100:130,0]=np.nan;raw[100:130,0]=np.nan
        P[200:,1]*=8;raw[200:,1]*=8
        mask=np.ones((n,k),dtype=bool)
        mask[50:100,2:7]=False;rank[~mask]=np.nan
        order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
        return P,raw,rank,order,mask,np.ones(n),np.array([2012+i//252 for i in range(n)],dtype=np.int64)
    def test_frozen_loop_not_changed(self):
        a=inspect.getsource(kernel.py_func);b=inspect.getsource(advance_kernel.py_func)
        # Compare all economic operations, not just output on happy path.
        self.assertEqual(a[a.index(' for i in range'):a.index(' return nav')],b[b.index(' for i in range'):b.index(' return nav')])
    def test_stream_and_batch_match_reference(self):
        for seed in (2,18,42,121):
            x=self.fixture(seed)
            s,e=1,len(x[0])-1
            r=kernel(*x,s,e,10,True)
            state=empty_state(x[0].shape[1]);nav=[];exp=[]
            for i in range(s,e+1):
                a,b,state=advance(*x,i,i,state)
                # Roundtrip the persisted state each day.
                state=deserialize(serialize(state));nav.extend(a);exp.extend(b)
            np.testing.assert_allclose(nav,r[0],rtol=1e-12,atol=1e-8)
            np.testing.assert_allclose(exp,r[1],rtol=1e-12,atol=1e-12)
            self.assertEqual((state['orders'],state['writeoffs'],state['missing']),(r[2],r[4],r[5]))
            self.assertAlmostEqual(state['maxw'],r[3],12)
    def test_no_repeated_or_skipped_session(self):
        x=self.fixture(1);state=empty_state(x[0].shape[1])
        _,_,state=advance(*x,1,1,state)
        for day in (1,3):
            with self.assertRaisesRegex(ValueError,'NONCONTIGUOUS'):advance(*x,day,day,state)
        with self.assertRaises(ValueError):advance(*x,2,2,state,minimum=600.)
    def test_pending_blocks_migration(self):
        x=assess_live_migration({'cash_eur':3000,'positions':{'A':{}},'orders':[{}],
                                'pending':{'B':{}},'stamp_eur':.1})
        self.assertEqual(x['status'],'BLOCKED_PENDING_ORDERS')
        self.assertFalse(x['release_authorized'])
