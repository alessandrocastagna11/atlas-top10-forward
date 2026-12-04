"""Synthetic guards for the shared execution and factor research code."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base
from last_quote_execution import last_quote_kernel as old_kernel
from hybrid_calendar_execution import last_quote_kernel
from hybrid_1972_factors import confidence_parts,confidence_regime,rank_confidence

def main():
    days=pd.bdate_range('1970-01-02',periods=630)
    rng=np.random.default_rng(1972)
    P=100*np.exp(np.cumsum(rng.normal(.0003,.012,(len(days),30)),axis=0))
    W=100*np.exp(np.cumsum(rng.normal(.0002,.009,len(days))))
    member=np.ones(P.shape,bool)
    f=confidence_parts(P,P,W);score,_=rank_confidence(f,member)
    short,_=rank_confidence(confidence_parts(P[:590],P[:590],W[:590]),member[:590])
    np.testing.assert_allclose(score[:590],short,rtol=1e-5,atol=1e-6,equal_nan=True)
    assert np.isfinite(score[-1]).sum()==30
    ex=confidence_regime(P,W,member,days)
    np.testing.assert_allclose(ex[:590],confidence_regime(P[:590],W[:590],member[:590],days[:590]),rtol=1e-10,atol=1e-10)
    assert ((ex>=0)&(ex<=1)).all()
    # Price paths are constant here so the terminal holdings test is exact.
    X=np.full((50,2),100.);m=np.ones(X.shape,bool)
    rank=np.tile([1.,2.],(50,1));rank[4:]=[2.,1.]
    order=np.argsort(rank,axis=1).astype(np.int32)
    dates=np.arange(50,dtype=np.int64);years=np.full(50,2000);target=np.full(50,.1)
    old=old_kernel(base);new=last_quote_kernel(base)
    args=(X,X,rank,order,m,target,years,1,20,1,True)
    opts=dict(buffer=1.,confirm=1,full_member=m)
    a=old(*args,**opts);b=new(*args,**opts,review_every=1,dayord=dates,hold_calendar=0)
    np.testing.assert_allclose(a[0],b[0]);assert a[2]==b[2]
    assert b[7][1]>0 and b[7][0]==0
    c=new(*args,**opts,review_every=25,dayord=dates,hold_calendar=0)
    d=new(*args,**opts,review_every=1,dayord=dates,hold_calendar=35)
    assert c[7][0]>0 and c[7][1]==0
    assert d[7][0]>0 and d[7][1]==0
    # Protective sale exempt from ordinary holding restriction.
    target[10:]=0
    e=new(*args,**opts,review_every=25,dayord=dates,hold_calendar=35)
    assert (e[7]==0).all()
    print('SYNTHETIC_CAUSALITY_AND_KERNEL_PARITY_OK')
if __name__=='__main__':main()
