"""Exploratory top securities by dated cap, explicitly NOT consolidated company cap."""
import numpy as np
import pandas as pd

def build_security_masks(days,names,member,caps,start,end):
    caps=caps.copy();caps['date']=pd.to_datetime(caps.date)
    caps['ticker']=caps.ticker.astype(str)
    if caps.duplicated(['date','ticker']).any() or caps.duplicated(['date','permno']).any():raise ValueError('Ambiguous security cap observations')
    if not(np.isfinite(caps.market_cap_usd).all() and (caps.market_cap_usd>0).all()):raise ValueError('Invalid cap')
    dates=pd.DatetimeIndex(days);s=dates.searchsorted(start);e=dates.searchsorted(end,side='right')-1
    boundaries=np.flatnonzero(dates[:-1].to_period('M')!=dates[1:].to_period('M'))
    first=boundaries[boundaries<=s-1][-1];cuts=boundaries[(boundaries>=first)&(boundaries<e)]
    groups=dict(tuple(caps.groupby('date')));ix={t:i for i,t in enumerate(names)}
    a=np.zeros_like(member,dtype=bool);b=a.copy();rows=[]
    for k,i in enumerate(cuts):
        d=dates[i];active={names[j] for j in np.flatnonzero(member[i])}
        f=groups.get(d,caps.iloc[:0]);f=f[f.ticker.isin(active)].sort_values(['market_cap_usd','permno','ticker'],ascending=[False,True,True])
        rows.append(dict(date=str(d.date()),members=len(active),covered=len(f),coverage=len(f)/len(active) if active else 0))
        if len(f)<200:continue
        hi=cuts[k+1] if k+1<len(cuts) else e
        top=[ix[t] for t in f.ticker.iloc[:200]]
        a[i:hi,top[:100]]=member[i:hi,top[:100]];b[i:hi,top]=member[i:hi,top]
    assert np.all(~a|b) and np.all(~b|member)
    return a,b,pd.DataFrame(rows)
