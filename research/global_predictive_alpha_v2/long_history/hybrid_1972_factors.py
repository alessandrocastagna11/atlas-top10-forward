"""Matched historical research factors; no claim of exact global Confidence70."""
import numpy as np
import pandas as pd
def confidence_parts(P,raw,W):
    C=pd.DataFrame(P); L=np.log(C.where(C>0)); R=L.diff()
    market=pd.Series(np.log(W)).diff()
    variance=market.rolling(252,min_periods=160).var().replace(0,np.nan)
    residual=pd.DataFrame(index=C.index,columns=C.columns,dtype=np.float32)
    for t in C:
        beta=(R[t].rolling(252,min_periods=160).cov(market)/variance).shift(1)
        residual[t]=(R[t]-beta*market).astype(np.float32)
    r12=residual.shift(21).rolling(231,min_periods=160).sum().astype(np.float32)
    r6=residual.shift(21).rolling(105,min_periods=80).sum().astype(np.float32)
    raw12=L.shift(21)-L.shift(252)
    fast=C.rolling(50,min_periods=40).mean();slow=C.rolling(200,min_periods=160).mean()
    vol=R.rolling(63,min_periods=42).std()*np.sqrt(252)
    ext=(L-L.shift(5))/(R.rolling(20,min_periods=15).std().replace(0,np.nan)*np.sqrt(5))
    trend=np.log(C/slow)/vol.replace(0,np.nan)
    screen=(raw>=5)&(C>slow)&(fast>slow)&(raw12>0)&(ext<=2.5)&(ext>=-2)&(r12>0)
    absret=R.abs();denom=absret.shift(21).rolling(231,min_periods=180).sum().replace(0,np.nan)
    eff=((L.shift(21)-L.shift(252)).abs()/denom).clip(0,1)
    jump=(absret.shift(21).rolling(231,min_periods=180).max()/denom).clip(0,1)
    return tuple(x.astype(np.float32) for x in (r12,r6,raw12,trend,-vol,eff,jump)),screen.to_numpy()
def rank_confidence(parts,roster):
    values,screen=parts
    def z(frame):
        x=frame.where(roster); med=x.median(axis=1); mad=x.sub(med,axis=0).abs().median(axis=1)
        robust=x.sub(med,axis=0).div((1.4826*mad).replace(0,np.nan),axis=0)
        fallback=x.sub(x.mean(axis=1),axis=0).div(x.std(axis=1).replace(0,np.nan),axis=0)
        return robust.fillna(fallback).clip(-3,3).astype(np.float32)
    r12,r6,raw12,trend,nvol,eff,jump=values
    base=.40*z(r12)+.25*z(r6)+.15*z(raw12)+.10*z(trend)+.10*z(nvol)
    quality=(eff.where(roster).rank(axis=1,pct=True)-jump.where(roster).rank(axis=1,pct=True)).clip(-1,1)
    return (base+.20*quality).clip(-3,3).to_numpy(np.float32),screen
def confidence_regime(P,W,member,days):
    C=pd.DataFrame(P,index=days); W=pd.Series(W,index=days); mr=np.log(W).diff()
    def breadth(n,m):
        ma=C.rolling(n,min_periods=m).mean()
        return ((C>ma)&member).sum(axis=1)/np.maximum(member.sum(axis=1),1)
    b50=breadth(50,40);b200=breadth(200,160)
    dd63=W/W.rolling(63,min_periods=42).max()-1
    panic=((dd63<=-.10)&(W.pct_change(20)<=-.05)&(b50<.35)).fillna(False)
    recent=panic.shift(1).rolling(42,min_periods=1).max().fillna(0).astype(bool)
    rebound=recent&(W.pct_change(10)>=.05)&(b50>=.50)&(b50-b50.shift(10)>=.15)
    s50=W.rolling(50,min_periods=40).mean();s200=W.rolling(200,min_periods=160).mean()
    vol=mr.rolling(63,min_periods=42).std()*np.sqrt(252)
    risk=(.5*(.65+1.5*np.log(W/s200)/vol.replace(0,np.nan)).clip(0,1)+.25*(.5+10*(s50/s200-1)).clip(0,1)+.25*((b200-.35)/.30).clip(0,1)).fillna(0).clip(0,1)
    structural=(W<s200)&(s50<s200)
    risk.loc[structural]=risk.loc[structural].clip(upper=.25)
    t8=(mr.rolling(63,min_periods=42).std()/mr.rolling(20,min_periods=15).std().replace(0,np.nan)).clip(.5,1).fillna(1)
    t8.loc[panic]=np.minimum(t8.loc[panic],.5);risk.loc[rebound]=np.maximum(risk.loc[rebound],.65);t8.loc[rebound]=np.maximum(t8.loc[rebound],.9)
    dd=W/W.cummax()-1
    floor=pd.Series(0.,index=days);floor.loc[structural]=.25;floor.loc[structural&(dd<=-.2)]=.35;floor.loc[structural&(dd<=-.3)]=.45
    return np.maximum(risk*t8,floor).clip(0,1).to_numpy()
def ranking_diagnostics(scores,common,P,days,start,universe):
    rows=[]
    for h in (5,20,60):
        for name,sc in scores.items():
            ics=[];spreads=[];tops=[];coverage=[];dates=[]
            for d in range(start-1,len(days)-h-1,5):
                sel=np.flatnonzero(common[d]&np.isfinite(sc[d])&np.isfinite(P[d+1])&(P[d+1]>0))
                if len(sel)<20:continue
                ordered=sel[np.argsort(sc[d,sel],kind='stable')[::-1]]
                top=ordered[:10];end=P[d+h+1,sel];ok=np.isfinite(end)&(end>0)
                cov=ok.mean()
                if cov<.9 or not np.isfinite(P[d+h+1,top]).all():continue
                ret=P[d+h+1,sel[ok]]/P[d+1,sel[ok]]-1
                ic=pd.Series(sc[d,sel[ok]]).rank().corr(pd.Series(ret).rank())
                rt=np.mean(P[d+h+1,top]/P[d+1,top]-1)
                if np.isfinite(ic):ics.append(ic);spreads.append(rt-ret.mean());tops.append(rt);coverage.append(cov);dates.append(days[d])
            rows.append(dict(universe=universe,ranking=name,horizon_sessions=h,n=len(ics),mean_spearman_ic=np.mean(ics) if ics else np.nan,mean_top10_return=np.mean(tops) if tops else np.nan,mean_top10_excess=np.mean(spreads) if spreads else np.nan,mean_endpoint_coverage=np.mean(coverage) if coverage else np.nan))
    return rows
