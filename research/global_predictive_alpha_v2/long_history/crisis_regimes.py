"""Causal daily risk targets; no optimized parameters."""
import numpy as np
import pandas as pd

def targets(W,P,member):
    ma=pd.Series(W).rolling(200,min_periods=200).mean().to_numpy()
    # Full parent universe breadth; independent of the selected Top100/200.
    # Require >=190 observed closes in 200 sessions, and a fresh current close.
    mean=pd.DataFrame(P).rolling(200,min_periods=190).mean().to_numpy()
    eligible=member & np.isfinite(P)&np.isfinite(mean)
    count=eligible.sum(1)
    breadth=np.divide((eligible&(P>mean)).sum(1),count,out=np.full(len(W),np.nan),where=count>0)
    coverage=np.divide(count,member.sum(1),out=np.zeros(len(W)),where=member.sum(1)>0)
    breadth=np.where(coverage>=.90,breadth,np.nan)
    market_weak=np.isfinite(ma)&(W<ma)
    broad_weak=np.isfinite(breadth)&(breadth<.5)
    result={
      'no_filter':np.ones(len(W)),
      'sma200_half':np.where(market_weak,.5,1.),
      'sma200_cash':np.where(market_weak,0.,1.),
      'breadth_half':np.where(broad_weak,.5,1.),
      'dual_half':np.where(market_weak,.5,1.)*np.where(broad_weak,.5,1.),
    }
    return result,breadth,coverage,ma
