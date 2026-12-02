#!/usr/bin/env python3
"""Atlas Residual Robust: fixed-parameter, staged ablation; research only."""
import argparse, json, math
from pathlib import Path
import numpy as np
import pandas as pd
import warnings
import run_residual_protected as base
OUT=Path(__file__).parent/'results_residual_robust'
base.OUT=OUT
NOBS=252; MINOBS=200; HUBER=1.345
# Never modify execution prices or realized returns based on statistical spikes.
# Huber is fitted on paired daily returns; extreme market leverage is downweighted.
def fit(x,y,robust):
    valid=np.isfinite(y)&np.isfinite(x[:,None])
    x=np.broadcast_to(x[:,None],y.shape)
    x=np.where(valid,x,0.); y=np.where(valid,y,0.)
    w=valid.astype(float)
    def solve(w):
        sw=w.sum(0); sw=np.maximum(sw,1e-12)
        mx=(w*x).sum(0)/sw; my=(w*y).sum(0)/sw
        dx=x-mx; dy=y-my
        sxx=(w*dx*dx).sum(0)
        b=np.divide((w*dx*dy).sum(0),sxx,out=np.full_like(mx,np.nan),where=sxx>1e-12)
        a=my-b*mx
        return a,b,mx,sxx,sw
    a,b,mx,sxx,sw=solve(w)
    if robust:
        # Downweight leverage in market return, not just response residuals.
        xx=np.where(valid,x,np.nan)
        xm=np.nanmedian(xx,axis=0)
        xs=np.maximum(1.4826*np.nanmedian(np.abs(xx-xm),axis=0),.002)
        lev=np.minimum(1.,4*xs/np.maximum(np.abs(x-xm),1e-12))
        for _ in range(4):
            err=np.where(valid,y-a-b*x,np.nan)
            med=np.nanmedian(err,axis=0)
            scale=np.maximum(1.4826*np.nanmedian(np.abs(err-med),axis=0),.0005)
            w=np.where(valid,lev*np.minimum(1.,HUBER*scale/np.maximum(np.abs(err),1e-12)),0.)
            a,b,mx,sxx,sw=solve(w)
    e=np.where(valid,y-a-b*x,0.)
    # Approximate heteroskedasticity-consistent sandwich SE for the weighted
    # intercept, not a calibrated hypothesis test or a forecast probability.
    h=np.divide(1.,sw,out=np.zeros_like(sw),where=sw>0)-np.divide(mx*(x-mx),sxx,out=np.zeros_like(x),where=sxx>1e-12)
    se=np.sqrt(np.sum((w*h*e)**2,axis=0))
    n=valid.sum(0); neff=sw**2/np.maximum((w*w).sum(0),1e-12)
    ok=(n>=MINOBS)&(neff>=MINOBS*.75)&np.isfinite(a)&(se>1e-10)
    return np.where(ok,252*a,np.nan),np.where(ok,a/se,np.nan),np.where(ok,b,np.nan)

def features(days,C,V,M,F):
    lr=np.diff(np.log(C.astype(np.float64)),axis=0,prepend=np.nan)
    mr=np.diff(np.log(F),prepend=np.nan)
    ma=pd.DataFrame(C).rolling(200,min_periods=180).mean().to_numpy(dtype=np.float32)
    ratio=C/ma
    adv=pd.DataFrame(V).rolling(20,min_periods=15).median().to_numpy(dtype=np.float32)
    vol=pd.DataFrame(lr).rolling(63,min_periods=50).std().to_numpy(dtype=np.float32)*np.sqrt(252)
    # Flag current abrupt moves versus only previous observations. No forward
    # reversal confirmation and no silent deletion of real losses.
    lrdf=pd.DataFrame(lr)
    median=lrdf.shift(1).rolling(63,min_periods=40).median().to_numpy(dtype=np.float32)
    # Robust lagged IQR, equivalent scale proxy for spike quarantine.
    q=lrdf.shift(1).rolling(63,min_periods=40)
    scale=np.maximum((q.quantile(.75).to_numpy(dtype=np.float32)-q.quantile(.25).to_numpy(dtype=np.float32))/1.349,.003)
    spike=np.isfinite(lr)&(np.abs(lr-median)>np.maximum(.15,8*scale))
    recent=np.zeros_like(spike)
    for lag in range(5):
        if lag==0:recent|=spike
        else:recent[lag:]|=spike[:-lag]
    del median,scale
    shape=C.shape
    ols=np.full(shape,np.nan,np.float32); alpha=ols.copy(); tscore=ols.copy(); beta=ols.copy()
    for i in range(NOBS,len(days)):
        # Current membership only; historical returns must be available as of i.
        j=np.flatnonzero(M[i]&np.isfinite(C[i]))
        if len(j)<20:continue
        y=lr[i-NOBS+1:i+1,j]
        x=mr[i-NOBS+1:i+1]
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            a,_,_=fit(x,y,False); h,t,b=fit(x,y,True)
        ols[i,j]=a;alpha[i,j]=h;tscore[i,j]=t;beta[i,j]=b
        if i%500==0:print('REGRESSION',str(days[i].date()),i,'/',len(days),flush=True)
    broad=np.sum(M&np.isfinite(ratio),axis=1)
    breadth=np.sum(M&(ratio>1),axis=1)/np.maximum(broad,1)
    breadth=np.where(broad>=.8*np.maximum(M.sum(1),1),breadth,np.nan)
    binary=base.market_regime(F).astype(float)
    progressive=np.where(binary>0,.5+.25*(breadth>=.5)+.25*(breadth>=.6),.25*(breadth>=.4))
    progressive=np.where(np.isfinite(breadth),progressive,binary)
    pd.DataFrame({'date':days,'breadth':breadth,'binary':binary,'progressive':progressive,'spike_members':(spike&M).sum(1)}).to_csv(OUT/'regime_audit.csv',index=False)
    return lr,ratio,adv,vol,recent,ols,alpha,tscore,beta,binary,progressive

def make_roster(M,C,adv,alpha,universe):
    valid=M&np.isfinite(C)&np.isfinite(alpha)
    if universe=='full':return valid
    out=np.zeros_like(M)
    for i in range(len(M)):
        j=np.flatnonzero(valid[i]&np.isfinite(adv[i]))
        if len(j)>=90:
            j=j[np.argsort(-adv[i,j],kind='stable')[:100]]
            out[i,j]=True
    return out

def ranking(scores,roster):
    # Store sorted candidates only; all held titles use the same ordinal ranks.
    rank=np.zeros(roster.shape,np.uint16)
    top=[]
    for i in range(len(scores)):
        j=np.flatnonzero(roster[i]&np.isfinite(scores[i]))
        order=j[np.argsort(-scores[i,j],kind='stable')]
        rank[i,order]=np.arange(1,len(order)+1,dtype=np.uint16)
        top.append(order)
    return rank,top

def simulate(days,names,C,lr,ratio,vol,recent,alpha,rank,top,exposure,s,e,N,trend=False,risk=False,progressive_mode=False):
    cash=10000.;pos={};loss=[];nav=[];orders=0;stamp=0.;tax_paid=0.;miss=0;stale=0;writeoffs=0;maxweight=0.;exp=[];no_rank=0;spike_blocks=0
    for i in range(s,e+1):
        d=i-1; y=days[i].year; target_exp=float(exposure[d])
        rr=rank[d];count=len(top[d]);prior=list(pos)
        if count<20:no_rank+=1
        def price(j):return float(C[i,j])
        def sell(j,q):
            nonlocal cash,orders,tax_paid,miss
            p=price(j);v=pos[j];q=min(q,v[0])
            if not np.isfinite(p) or p<=0:miss+=1;return
            net=q*p*.999-1
            if net<=0:return
            basis=v[1]*q/v[0];tx=base.tax(net-basis,y,loss)
            cash+=net-tx;tax_paid+=tx;orders+=1;v[0]-=q;v[1]-=basis
            if v[0]<=1e-10:del pos[j]
        def buy(j,budget):
            nonlocal cash,orders
            p=price(j);spend=min(cash,budget)
            if spend<100 or not np.isfinite(p) or p<=0:return
            q=(spend-1)/1.001/p;cash-=spend;orders+=1
            if j in pos:pos[j][0]+=q;pos[j][1]+=spend
            else:pos[j]=[q,spend,p,0]
        if target_exp==0:
            keep=[];candidates=[]
        elif count<20:
            # Missing rank is not a bear signal. Don't force turnover on feed gaps.
            keep=list(pos);candidates=[]
        else:
            keep=[j for j in pos if 0<rr[j]<=max(N,math.ceil(.3*count)) and
                  (not trend or (np.isfinite(alpha[d,j]) and alpha[d,j]>0 and ratio[d,j]>=.99))]
            candidates=[]
            for j in top[d][:max(N,math.ceil(.1*count))]:
                j=int(j)
                if j in keep:continue
                if trend and recent[d,j]:spike_blocks+=1;continue
                if trend and not (alpha[d,j]>0 and ratio[d,j]>1.01):continue
                if risk:
                    if not np.isfinite(vol[d,j]) or vol[d,j]<=0:continue
                    # Pairwise trailing return correlation only as of signal date.
                    too_close=False
                    a=lr[max(0,d-62):d+1,j]
                    for k in keep+candidates:
                        b=lr[max(0,d-62):d+1,k];ok=np.isfinite(a)&np.isfinite(b)
                        if ok.sum()<50 or np.std(a[ok])<1e-10 or np.std(b[ok])<1e-10:
                            too_close=True;break
                        if np.corrcoef(a[ok],b[ok])[0,1]>.75:too_close=True;break
                    if too_close:continue
                candidates.append(j)
                if len(keep)+len(candidates)>=N:break
        wanted=(keep+candidates)[:N]
        for j in list(pos):
            if j not in wanted:sell(j,pos[j][0])
        def marked(j,v):
            p=price(j)
            return v[0]*(p if np.isfinite(p) and p>0 else v[2])
        gross=cash+sum(marked(j,v) for j,v in pos.items())
        if gross<=0:raise RuntimeError('No assets '+str(days[i]))
        # Full allocation variant retains winner drift. Progressive and risk
        # variants use a target exposure and asymmetric transaction bands.
        if target_exp>0 and wanted:
            if risk:
                inv=np.array([1/max(float(vol[d,j]),.10) if np.isfinite(vol[d,j]) else 0. for j in wanted])
                inv=inv/inv.sum() if inv.sum()>0 else np.ones(len(wanted))/len(wanted)
                w=.5/len(wanted)+.5*inv
                w=np.minimum(w, min(.25,1.5/N))
                # Don't concentrate remaining capital in fewer names; hold cash.
                w=w*min(1.,len(wanted)/N)
                desired={j:gross*target_exp*weight for j,weight in zip(wanted,w)}
            else:
                desired={j:gross*target_exp/N for j in wanted}
            is_progressive=progressive_mode
            reduction=(d>0 and exposure[d]<exposure[d-1]) or sum(marked(j,v) for j,v in pos.items())>gross*(target_exp+.05)
            if risk or is_progressive:
                for j in list(pos):
                    if j not in desired:continue
                    p=price(j);diff=marked(j,pos[j])-desired[j]
                    if np.isfinite(p) and p>0 and diff>=max(100,0. if reduction else .05*gross):sell(j,diff/p)
                for j in wanted:
                    if j not in pos and len(pos)>=N:continue
                    current=marked(j,pos[j]) if j in pos else 0.
                    diff=desired[j]-current
                    if diff>=max(100,.05*gross if j in pos else 100):buy(j,diff)
            else:
                entrants=[j for j in wanted if j not in pos and np.isfinite(price(j)) and price(j)>0][:max(0,N-len(pos))]
                budget=cash/len(entrants) if entrants else 0
                for j in entrants:buy(j,budget)
        for j in list(pos):
            v=pos[j];p=price(j)
            if np.isfinite(p) and p>0:v[2]=p;v[3]=0
            else:
                stale+=1;v[3]+=1
                if v[3]>20:del pos[j];writeoffs+=1
        eq=sum(v[0]*v[2] for v in pos.values());levy=eq*.002/252
        paid=min(cash,levy);cash-=paid
        if eq>0 and levy>paid:
            factor=1-(levy-paid)/eq
            for v in pos.values():v[0]*=factor
            eq*=factor
        stamp+=levy
        gross=cash+eq
        exp.append(eq/gross if gross>0 else 0.)
        if pos and gross>0:maxweight=max(maxweight,max(v[0]*v[2]/gross for v in pos.values()))
        l=[x.copy() for x in loss];net=cash
        for g,p in sorted((max(0.,v[0]*v[2]*.999-1)-v[1],max(0.,v[0]*v[2]*.999-1)) for v in pos.values()):net+=p-base.tax(g,y,l)
        if not np.isfinite(net) or net<=0:raise RuntimeError('Nonpositive NAV '+str(days[i]))
        nav.append(net)
    return base.metrics(nav,days,s,e,orders,dict(positions=N,exposure=100*np.mean(exp),max_weight=100*maxweight,missing_execution=miss,stale_marks=stale,writeoffs=writeoffs,stamp=stamp,realized_tax=tax_paid,no_rank_days=no_rank,spike_blocks=spike_blocks)),nav

def passive_scaled(days,F,exposure,s,e):
    cash=10000.;q=0.;basis=0.;loss=[];nav=[];orders=0;exps=[]
    for i in range(s,e+1):
        p=F[i];y=days[i].year;eq=q*p;gross=cash+eq
        target=gross*float(exposure[i-1]);diff=target-eq
        if diff<0 and q>0 and (-diff>=max(100,.05*gross) or target==0):
            sell=min(q,-diff/p);cost=basis*sell/q;proceeds=max(0.,sell*p*.999-1)
            cash+=proceeds-base.tax(proceeds-cost,y,loss);q-=sell;basis-=cost;orders+=1
        if diff>=max(100,.05*gross):
            spend=min(cash,diff)
            if spend>=100:q+=(spend-1)/1.001/p;basis+=spend;cash-=spend;orders+=1
        eq=q*p;levy=eq*.002/252;paid=min(cash,levy);cash-=paid
        if eq>0 and levy>paid:q*=1-(levy-paid)/eq;eq=q*p
        exps.append(eq/(cash+eq))
        proceeds=max(0.,eq*.999-1) if q else 0.
        net=cash+proceeds-base.tax(proceeds-basis,y,[x.copy() for x in loss])
        nav.append(net)
    return base.metrics(nav,days,s,e,orders,dict(exposure=100*np.mean(exps)))

def main(data):
    OUT.mkdir(exist_ok=True)
    days,names,C,O,V,M,F,coverage,members=base.load(data)
    lr,ratio,adv,vol,recent,ols,alpha,ts,beta,binary,progressive=features(days,C,V,M,F)
    # Freeze all variants before inspecting results. No grid optimization.
    configs=[('OLS_daily',ols,binary,False,False),('Huber_alpha',alpha,binary,False,False),
             ('Huber_t',ts,binary,False,False),('Huber_t_trend_spike',ts,binary,True,False),
             ('Huber_progressive',ts,progressive,True,False),('Robust_integrated',ts,progressive,True,True)]
    windows=[('full','1972-01-01','2025-12-10'),('early','1972-01-01','1999-12-31'),('oil','1973-01-01','1974-12-31'),('dotcom','2000-01-01','2002-12-31'),('gfc','2007-01-01','2009-12-31'),('covid','2020-01-01','2020-12-31'),('bear2022','2022-01-01','2022-12-31'),('modern','2016-02-01','2025-11-30'),('recent','2021-01-01','2025-11-30')]
    results=[];cohorts=[];audits=[];errs=[]
    def save():
        pd.DataFrame(results).to_csv(OUT/'comparison.csv',index=False)
        pd.DataFrame(cohorts).to_csv(OUT/'cohorts.csv',index=False)
        pd.DataFrame(audits).to_csv(OUT/'eligibility.csv',index=False)
        (OUT/'invalid.json').write_text(json.dumps(errs,indent=2))
    for univ in ('full','liquid100'):
        roster=make_roster(M,C,adv,alpha,univ);count=roster.sum(1)
        available=(count>=(90 if univ=='liquid100' else 100))&(coverage>=.95)
        # No 1972 liquid100 claim if volume histories do not exist.
        for year in sorted(set(days.year)):
            k=days.year==year
            audits.append(dict(universe=univ,year=int(year),valid_fraction=float(available[k].mean()),mean_count=float(count[k].mean())))
        ranges=[]
        for label,a,b in windows:
            s=days.searchsorted(a);e=days.searchsorted(b,side='right')-1
            ok=np.flatnonzero(available[max(1,s-1):e])+max(1,s-1)+1
            if not len(ok):continue
            s=max(s,int(ok[0]))
            if s>=e or np.mean(available[s-1:e])<.95:
                errs.append(dict(universe=univ,window=label,status='INSUFFICIENT_SIGNAL_COVERAGE'));continue
            ranges.append((label,s,e))
            for nm,r in [('Passive',base.passive(days,F,s,e)),('Passive_binary',passive_scaled(days,F,binary,s,e)),('Passive_progressive',passive_scaled(days,F,progressive,s,e))]:
                results.append(dict(universe=univ,window=label,strategy=nm,**r))
        for nm,score,ex,trend,risk in configs:
            rank,top=ranking(score,roster)
            for label,s,e in ranges:
                for N in (5,10,20):
                    try:r,_=simulate(days,names,C,lr,ratio,vol,recent,alpha,rank,top,ex,s,e,N,trend,risk,ex is progressive)
                    except RuntimeError as err:
                        errs.append(dict(universe=univ,window=label,strategy=nm,positions=N,error=str(err)));continue
                    results.append(dict(universe=univ,window=label,strategy=nm,**r))
                save()
                print('DONE',univ,nm,label,flush=True)
            if nm in ('OLS_daily','Robust_integrated'):
                # Initial staggered cohort audit: 12 monthly entry points in each
                # of five years; daily ranking still updated every session.
                for year in (1972,1999,2007,2016,2021):
                    for month in range(1,13):
                        s=days.searchsorted(pd.Timestamp(year,month,1));e=days.searchsorted(days[s]+pd.DateOffset(years=3),side='right')-1
                        if e>=len(days) or s<1 or np.mean(available[s-1:e])<.95 or not available[s-1]:continue
                        try:r,_=simulate(days,names,C,lr,ratio,vol,recent,alpha,rank,top,ex,s,e,5,trend,risk,ex is progressive)
                        except RuntimeError as err:
                            errs.append(dict(universe=univ,strategy=nm,entry=str(days[s]),error=str(err)));continue
                        p=passive_scaled(days,F,ex,s,e)
                        cohorts.append(dict(universe=univ,strategy=nm,entry_year=year,excess=r['cagr']-p['cagr'],**r))
                save()
            del rank,top
    (OUT/'manifest.json').write_text(json.dumps(dict(input_sha256={p.name:base.digest(p) for p in data.iterdir() if p.is_file()},params=dict(window=252,min_obs=200,huber=1.345,iterations=4,market_leverage_scale=4,spike_threshold='max(0.15 log return, 8 lagged robust IQR sigma)',quarantine_sessions=5,stock_trend='SMA200 +/-1%, positive alpha',correlation_max=.75,correlation_window=63,risk_weights='half equal half inverse vol, capped at min(25%,1.5/N)',rebalance_band=.05,regime='binary SMA200 +/-1%, progressive breadth levels .4/.5/.6',min_order=100),limitations=['Signal spike flags never repair raw prices; true splits/data errors and delisting settlements still require independent audit','Huber SE is approximate weighted sandwich, not autocorrelation corrected or calibrated probability','All daily execution uses next observed adjusted close; same-close sizing approximation; USD total return units, hypothetical tax and stamp, no cash yield','Universe starts at adequate coverage, full period not necessarily identical across universes; actual dates in CSV','Correlation constraint applies to new entrants, not forced liquidation of existing correlated holdings','Progressive allocation approximate with trade bands; no formal mean-variance optimization; no hard order cap','Staggered starts monthly in selected years only, not all sessions; no claim of independent OOS performance']),indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);main(ap.parse_args().data)
