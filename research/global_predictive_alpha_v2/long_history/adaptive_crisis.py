"""Predeclared causal research overlays. Never imported by PAPER.
V4 uses a continuous unprotected shadow account; V5 uses the current
top-ten ranking candidates (not actual executed holdings).
"""
import numpy as np
import pandas as pd

def confirm(raw, down=3, up=10):
    state=1.; count=0; direction=0; out=np.ones(len(raw))
    for i,t in enumerate(raw):
        d=int(t>state)-int(t<state)
        if d==0: count=0;direction=0
        else:
            count=count+1 if d==direction else 1;direction=d
            if count >= (down if d<0 else up):
                state=t;count=0;direction=0
        out[i]=state
    return out

def adaptive(W,P,order,rank,breadth,shadow):
    w=pd.Series(W,dtype=float); ma=w.rolling(200,min_periods=200).mean()
    dd=w/w.cummax()-1
    r=np.log(w).diff()
    vol=r.rolling(20,min_periods=20).std()/r.rolling(126,min_periods=126).std()
    weak=(w<ma).to_numpy(); shock=(vol>1.5).to_numpy()
    depth=np.asarray(weak,dtype=int)*(1+(dd<-.10).to_numpy().astype(int)+(dd<-.20).to_numpy().astype(int))
    bweak=np.isfinite(breadth)&(breadth<.40)
    rel=pd.Series(shadow,dtype=float)/w
    relative=(rel/rel.shift(63)-1).to_numpy()
    logp=np.log(np.where(P>0,P,np.nan))
    ret=np.diff(logp,axis=0,prepend=np.nan)
    corr=np.full(len(W),np.nan)
    for i in range(60,len(W)):
        ix=order[i,:10]
        if not np.isfinite(rank[i,ix]).all():continue
        a=pd.DataFrame(ret[i-59:i+1,ix]).corr(min_periods=40).to_numpy()
        v=a[np.triu_indices(10,1)]; valid=np.isfinite(v)
        if valid.sum()>=36:corr[i]=v[valid].mean()
    # Volatility/breadth/relative weakness confirm stress; no sale from
    # correlation alone in otherwise healthy market. One point = 25%.
    p1=depth
    p2=depth+(shock&((dd<-.05).to_numpy()|weak))
    p3=p2+(bweak&((dd<-.05).to_numpy()|weak))
    p4=p3+(np.isfinite(relative)&(relative<-.05))
    p5=p4+(np.isfinite(corr)&(corr>.65)&shock&((dd<-.05).to_numpy()|weak))
    out={f'adaptive_v{i}':confirm(1.-.25*np.clip(p,0,3)) for i,p in enumerate((p1,p2,p3,p4,p5),1)}
    diag=dict(relative63=relative,correlation60=corr,vol_ratio=vol.to_numpy(),market_dd=dd.to_numpy())
    return out,diag

def matched_gross(W,xp,s,e):
    # Frictionless exposure-matched benchmark, NOT net alpha proof.
    r=pd.Series(W).pct_change(fill_method=None).to_numpy()[s:e+1]
    if not np.isfinite(r[1:]).all():return np.full(len(xp),np.nan)
    return 10000*np.cumprod(1+np.r_[0.,xp[:-1]*r[1:]])

def test():
    assert np.array_equal(confirm(np.array([1.,.5,.5,.5,1.,1.])),[1.,1.,1.,.5,.5,.5])
    assert confirm(np.r_[np.ones(2),np.full(3,.25),np.ones(10)])[-1]==1.
    rng=np.random.default_rng(42);n=450;k=10
    W=np.exp(np.cumsum(rng.normal(0,.01,n)));P=np.exp(np.cumsum(rng.normal(0,.02,(n,k)),axis=0))
    order=np.tile(np.arange(k),(n,1));rank=order+1.;b=np.ones(n)*.6;shadow=W.copy()
    a,_=adaptive(W,P,order,rank,b,shadow)
    W[350:]*=.5;P[350:]*=.4;shadow[350:]*=.3
    c,_=adaptive(W,P,order,rank,b,shadow)
    for key in a:
        assert np.array_equal(a[key][:350],c[key][:350]),key
        assert set(a[key]).issubset({.25,.5,.75,1.})
    assert np.allclose(matched_gross(np.array([1.,1.,2.,4.]),np.array([.5,.5,.5]),1,3),[10000,15000,22500])
    print('adaptive synthetic causal tests passed',flush=True)

if __name__=='__main__':test()
