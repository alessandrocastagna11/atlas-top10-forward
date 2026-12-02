#!/usr/bin/env python3
"""Frozen Residual Event audit: dated US constituents, no live trading.
Daily adjusted-close marks and next observed close executions; USD total-return units.
Monthly 12-observation OLS replica and daily rolling 12x21-session challenger.
"""
import argparse, io, json, zipfile, hashlib, math
from pathlib import Path
import numpy as np
import pandas as pd

OUT=Path(__file__).parent/'results_residual_protected'
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.hexdigest()
def load(data):
    p=pd.read_parquet(data/'prices.parquet',columns=['date','ticker','open','close','adj_close','volume','source'])
    iv=pd.read_parquet(data/'membership_intervals.parquet')
    p.date=pd.to_datetime(p.date).dt.normalize(); p.ticker=p.ticker.astype(str)
    iv.start=pd.to_datetime(iv.start).dt.normalize(); iv.end=pd.to_datetime(iv.end).dt.normalize(); iv.ticker=iv.ticker.astype(str)
    banned=set(pd.read_csv(data/'recycled_tickers.csv').ticker.astype(str))
    iv=iv[~iv.ticker.isin(banned)].dropna(subset=['start'])
    names=sorted(iv.ticker.unique())
    p=p[p.ticker.isin(names)&p.date.between('1970-01-01','2025-12-10')].copy()
    assert not p.duplicated(['date','ticker']).any()
    fresh=~p.source.astype(str).str.contains('carried|placeholder',case=False,regex=True)
    good=fresh&(p.close>0)&(p.adj_close>0)
    p['C']=p.adj_close.where(good)
    p['O']=(p.open*p.adj_close/p.close).where(good&(p.open>0))
    p['V']=(p.close*p.volume).where(good&(p.volume>0))
    with zipfile.ZipFile(data/'ff_daily.zip') as z:
        lines=z.read(z.namelist()[0]).decode('latin1').splitlines()
    ff={}
    for l in lines:
        a=l.split(',')
        if len(a)>=5 and a[0].strip().isdigit() and len(a[0].strip())==8:
            ff[pd.to_datetime(a[0].strip(),format='%Y%m%d')]=(float(a[1])+float(a[4]))/100
    days=pd.DatetimeIndex(sorted(ff))
    days=days[(days>='1970-01-01')&(days<='2025-12-10')]
    p=p[p.date.isin(days)]
    def panel(k):
        return p.pivot(index='date',columns='ticker',values=k).reindex(index=days,columns=names).to_numpy(dtype=np.float32)
    C,O,V=panel('C'),panel('O'),panel('V')
    ix={s:i for i,s in enumerate(names)}
    ev=np.zeros((len(days)+1,len(names)),dtype=np.int16)
    for r in iv.itertuples():
        lo=days.searchsorted(r.start); hi=days.searchsorted(r.end) if pd.notna(r.end) else len(days)
        if lo<hi: ev[lo,ix[r.ticker]]+=1;ev[hi,ix[r.ticker]]-=1
    M=np.cumsum(ev[:-1],axis=0,dtype=np.int16)>0
    count=M.sum(axis=1); covered=(M&np.isfinite(C)).sum(axis=1)
    coverage=covered/np.maximum(count,1)
    pd.DataFrame({'date':days,'members':count,'observed':covered,'coverage':coverage}).to_csv(OUT/'coverage_daily.csv',index=False)
    F=np.cumprod(1+np.array([ff[d] for d in days]))
    return days,names,C,O,V,M,F,coverage,count
def rank_scores(days,C,V,M,F,kind,universe):
    n,k=C.shape
    logC=np.log(C.astype(np.float64)); logF=np.log(F)
    rankings=np.zeros((n,k),np.uint16)
    top=np.full((n, max(20,int(k*.1)+1)),-1,np.int32)
    counts=np.zeros(n,np.int32)
    monthends=np.flatnonzero(np.r_[days[:-1].month!=days[1:].month,True])
    adv=pd.DataFrame(V).rolling(20,min_periods=15).median().to_numpy(dtype=np.float32) if universe=='liquid100' else None
    lastscore=None
    for t in range(n):
        if kind=='daily':
            if t<252:continue
            endpoints=np.arange(t-252,t+1,21)
        else:
            e=monthends[monthends<=t]
            if len(e)<13:continue
            endpoints=e[-13:]
        if kind=='daily' or lastscore is None or t in monthends:
            rr=np.diff(logC[endpoints],axis=0)
            br=np.diff(logF[endpoints])
            var=np.mean((br-br.mean())**2)
            if var<=0:continue
            beta=np.mean((rr-rr.mean(axis=0))*(br-br.mean())[:,None],axis=0)/var
            lastscore=12*(rr.mean(axis=0)-beta*br.mean())
        ok=M[t]&np.isfinite(lastscore)&np.isfinite(C[t])
        if adv is not None:
            v=np.where(ok,adv[t],-np.inf)
            eligible=np.flatnonzero(np.isfinite(v))
            elig=eligible[np.argsort(-v[eligible],kind='stable')[:100]]
        else:elig=np.flatnonzero(ok)
        if len(elig)<20:continue
        order=elig[np.argsort(-lastscore[elig],kind='stable')]
        rankings[t,order]=np.arange(1,len(order)+1,dtype=np.uint16)
        counts[t]=len(order);top[t,:min(len(order),top.shape[1])]=order[:top.shape[1]]
    return rankings,top,counts
def tax(pnl,y,loss):
    loss[:]=[x for x in loss if x[0]>=y and x[1]>1e-8]
    if pnl<0:loss.append([y+4,-pnl]);return 0.
    for x in loss:
        used=min(pnl,x[1]);x[1]-=used;pnl-=used
    return .26*max(0.,pnl)
def metrics(nav,days,start,end,orders,extra):
    a=np.asarray(nav)
    return dict(start=str(days[start].date()),end=str(days[end].date()),cagr=100*((a[-1]/10000)**(365.25/max(1,(days[end]-days[start]).days+1))-1),maxdd=100*np.min(a/np.maximum.accumulate(np.r_[10000.,a])[1:]-1),final=float(a[-1]),orders=orders,orders_month=orders/((days[end]-days[start]).days/30.4375+1),**extra)
def passive(days,F,start,end):
    # Same close reference at entry; small next-open mismatch disclosed.
    gross=(10000-1)/1.001*F[start:end+1]/F[start]
    gross=gross*np.exp(-.002*np.arange(len(gross))/252)
    proceeds=gross*.999-1
    nav=proceeds-.26*np.maximum(proceeds-10000,0)
    return metrics(nav,days,start,end,1,{})
def simulate(days,names,C,O,M,rank,top,count,start,end,N,cap=1.,excluded=(),regime=None):
    cash=10000.;pos={};loss=[];orders=0;bollo=0.;nav=[];stale_marks=0;writeoffs=0;missing_open=0;maxweight=0.;pnl_by={};gross_exp=[];fees=0.;realized=0.
    excluded=set(excluded)
    for t in range(start,end+1):
        y=days[t].year
        if t>0 and (count[t-1]>=20 or (regime is not None and not regime[t-1])):
            r=rank[t-1];n=count[t-1]
            enter=max(N,math.ceil(.1*n));exit=max(N,math.ceil(.3*n))
            keep=[s for s in pos if 0<r[s]<=exit and s not in excluded]
            entrants=[int(s) for s in top[t-1,:enter] if s>=0 and s not in keep and s not in excluded]
            target=set((keep+entrants)[:N])
            if regime is not None and not regime[t-1]:target=set()
            def sell(s,q):
                nonlocal cash,orders,fees,realized
                price=float(O[t,s])
                if not np.isfinite(price) or price<=0:return False
                v=pos[s];basis=v[1]*q/v[0];proceeds=q*price*.999-1.
                if proceeds<=0:return False
                profit=proceeds-basis;tx=tax(profit,y,loss)
                cash+=proceeds-tx;realized+=tx;orders+=1;fees+=1
                pnl_by[s]=pnl_by.get(s,0.)+profit
                v[0]-=q;v[1]-=basis
                if v[0]<=1e-10:del pos[s]
                return True
            for s in sorted(set(pos)-target):
                if not sell(s,pos[s][0]):missing_open+=1
            equity_open=sum(v[0]*(float(O[t,s]) if np.isfinite(O[t,s]) else v[2]) for s,v in pos.items())
            gross=cash+equity_open
            if cap<1:
                for s in list(pos):
                    p=float(O[t,s]);v=pos[s]
                    if np.isfinite(p) and p>0 and v[0]*p-gross*cap>=100:sell(s,v[0]-gross*cap/p)
            new=[s for s in entrants if s in target and s not in pos and np.isfinite(O[t,s]) and O[t,s]>0]
            new=new[:max(0,N-len(pos))]
            budget=cash/len(new) if new else 0
            for s in new:
                spend=min(budget,cash,gross*cap)
                if spend<100:continue
                p=float(O[t,s]);q=(spend-1)/1.001/p
                cash-=spend;pos[s]=[q,spend,p,0];orders+=1;fees+=1
            if cap<1 and (regime is None or regime[t-1]):
                for s,v in pos.items():
                    p=float(O[t,s])
                    if not np.isfinite(p) or p<=0:continue
                    spend=min(cash,max(0.,gross/N-v[0]*p))
                    if spend>=100:
                        v[0]+=(spend-1)/1.001/p;v[1]+=spend;cash-=spend;orders+=1;fees+=1
        for s in list(pos):
            v=pos[s];p=float(C[t,s])
            if np.isfinite(p) and p>0:v[2]=p;v[3]=0
            else:
                v[3]+=1;stale_marks+=1
                if v[3]>20:
                    # Conservative terminal loss; no assumed delisting recovery/tax credit.
                    pnl_by[s]=pnl_by.get(s,0.)-v[1];del pos[s];writeoffs+=1
        equity=sum(v[0]*v[2] for v in pos.values())
        # Approximate stamp duty as a daily portfolio expense, not a multi-decade
        # unpaid liability. Cash first; remaining cost is a proportional haircut
        # to units (embedded expense approximation, no separate taxable sale).
        levy=equity*.002/252
        cash_payment=min(max(0.,cash),levy)
        cash-=cash_payment
        if equity>0 and levy>cash_payment:
            factor=1-(levy-cash_payment)/equity
            for v in pos.values():v[0]*=factor
            equity*=factor
        bollo+=levy
        if cash+equity>0:
            gross_exp.append(equity/(cash+equity))
            if pos:maxweight=max(maxweight,max(v[0]*v[2]/(cash+equity) for v in pos.values()))
        l=[x.copy() for x in loss];net=cash
        liq=sorted((v[0]*v[2]*.999-1-v[1],v[0]*v[2]*.999-1) for v in pos.values())
        for gain,proceeds in liq:net+=proceeds-tax(gain,y,l)
        nav.append(max(0.,net))
        if not np.isfinite(net) or net<=0:
            raise RuntimeError('nonpositive NAV '+json.dumps(dict(date=str(days[t]),cash=float(cash),equity=float(equity),nav=float(net),stamp_paid=float(bollo),orders=orders,writeoffs=writeoffs,positions={names[k]:[float(x) for x in v] for k,v in pos.items()})))
    for s,v in pos.items():pnl_by[s]=pnl_by.get(s,0.)+v[0]*v[2]*.999-1-v[1]
    contributors=sorted(pnl_by,key=pnl_by.get,reverse=True)
    return metrics(nav,days,start,end,orders,dict(positions=N,cap=cap,exposure=100*float(np.mean(gross_exp)),max_weight=100*maxweight,missing_execution=missing_open,stale_marks=stale_marks,writeoffs=writeoffs,fees=fees,realized_tax=realized,stamp=bollo,top_contributors=';'.join(names[s] for s in contributors[:5]))),contributors,nav
def market_regime(F):
    ma=pd.Series(F).rolling(200,min_periods=200).mean().to_numpy()
    state=False;out=np.zeros(len(F),dtype=bool)
    for i in range(len(F)):
        if np.isfinite(ma[i]):
            if F[i]<.99*ma[i]:state=False
            elif F[i]>1.01*ma[i]:state=True
        out[i]=state
    return out

def passive_filtered(days,F,regime,start,end):
    cash=10000.;q=0.;basis=0.;bollo=0.;loss=[];nav=[];orders=0;exposure=[];paid=0.
    for t in range(start,end+1):
        p=F[t];y=days[t].year
        desired=t>0 and regime[t-1]
        if q and not desired:
            proceeds=q*p*.999-1
            tx=tax(proceeds-basis,y,loss);paid+=tx
            cash+=proceeds-tx;q=0.;basis=0.;orders+=1
        if not q and desired and cash>=100:
            basis=cash;q=(cash-1)/1.001/p;cash=0.;orders+=1
        eq=q*p
        levy=eq*.002/252
        cash_payment=min(max(0.,cash),levy)
        cash-=cash_payment
        if eq>0 and levy>cash_payment:
            q*=1-(levy-cash_payment)/eq
            eq=q*p
        bollo+=levy
        exposure.append(eq/(eq+cash) if eq+cash>0 else 0.)
        l=[x.copy() for x in loss];net=cash
        if q:
            proceeds=eq*.999-1;net+=proceeds-tax(proceeds-basis,y,l)
        nav.append(net)
    return metrics(nav,days,start,end,orders,dict(exposure=100*float(np.mean(exposure)),realized_tax=paid,stamp=bollo))

def checked_simulate(label,*args,**kwargs):
    try:
        return simulate(*args,**kwargs)
    except RuntimeError as err:
        if not str(err).startswith('nonpositive NAV '):raise
        diagnostic=dict(scenario=label,error=str(err))
        with (OUT/'invalid_scenarios.jsonl').open('a') as f:f.write(json.dumps(diagnostic)+'\n')
        print('INVALID SCENARIO',json.dumps(diagnostic),flush=True)
        return None,None,None

def main(data):
    OUT.mkdir(exist_ok=True)
    (OUT/'invalid_scenarios.jsonl').write_text('')
    days,names,C,O,V,M,F,coverage,members=load(data)
    valid=np.flatnonzero((coverage>=.95)&(members>=450)&(days>='1972-01-01'))
    if len(valid)==0:raise RuntimeError('No adequately covered dates')
    first=valid[0];last=len(days)-1
    regime=market_regime(F)
    # Use next-session observed close for ALL trades, not just missing opens.
    # This preserves temporal ordering, and avoids pretending that historical
    # closing prices were known at the opening. Cash settlement at same close
    # is modeled, as is fractional-share execution.
    X=C
    windows=[('full','1972-01-01','2025-12-10'),('early','1972-01-01','1999-12-31'),('oil','1973-01-01','1974-12-31'),('dotcom','2000-01-01','2002-12-31'),('gfc','2007-01-01','2009-12-31'),('covid','2020-01-01','2020-12-31'),('bear2022','2022-01-01','2022-12-31'),('modern','2016-02-01','2025-11-30'),('recent','2021-01-01','2025-11-30')]
    results=[];phases=[];curves=[];diag=[]
    for kind in ('monthly','daily'):
        for universe in ('full','liquid100'):
            rank,top,count=rank_scores(days,C,V,M,F,kind,universe)
            # Audit both coverage and actual eligibility/tradability. Coverage
            # alone cannot certify that the account is able to trade.
            for year in sorted(set(days.year)):
                ii=np.flatnonzero(days.year==year)
                diag.append(dict(kind=kind,universe=universe,year=int(year),sessions=len(ii),mean_rank_count=float(count[ii].mean()),rank_days=int((count[ii]>=20).sum()),mean_open_coverage=float(np.mean((M[ii]&np.isfinite(O[ii])).sum(axis=1)/np.maximum(members[ii],1))),mean_close_coverage=float(coverage[ii].mean()),risk_on_fraction=float(regime[ii].mean())))
            pd.DataFrame(diag).to_csv(OUT/'eligibility_audit.csv',index=False)
            for label,a,b in windows:
                s=max(first,days.searchsorted(a));e=min(last,days.searchsorted(b,side='right')-1)
                if s>=e or np.min(coverage[s:e+1])<.90:continue
                for strategy,bp in [('passive',passive(days,F,s,e)),('passive_protected',passive_filtered(days,F,regime,s,e))]:
                    results.append(dict(kind=kind,universe=universe,window=label,strategy=strategy,**bp))
                for N in (5,10,20):
                    for protected in (False,True):
                        strategy='residual_protected' if protected else 'residual'
                        rr,_,nav=checked_simulate(f'{kind}/{universe}/{label}/{strategy}/{N}',days,names,C,X,M,rank,top,count,s,e,N,regime=regime if protected else None)
                        if rr is None:
                            results.append(dict(kind=kind,universe=universe,window=label,strategy=strategy,positions=N,status='INVALID_NAV'))
                            continue
                        results.append(dict(kind=kind,universe=universe,window=label,strategy=strategy,**rr))
                        if label=='full':
                            curves.extend(dict(kind=kind,universe=universe,strategy=strategy,positions=N,date=str(d.date()),nav=v) for d,v in zip(days[s:e+1],nav))
                            if N==5:
                                v,_,_=checked_simulate(f'{kind}/{universe}/{label}/{strategy}/{N}/cap30',days,names,C,X,M,rank,top,count,s,e,N,cap=.30,regime=regime if protected else None)
                                if v is not None:results.append(dict(kind=kind,universe=universe,window=label,strategy=strategy+'_cap30',**v))
                                else:results.append(dict(kind=kind,universe=universe,window=label,strategy=strategy+'_cap30',positions=N,status='INVALID_NAV'))
                pd.DataFrame(results).to_csv(OUT/'comparison.csv',index=False)
            # Daily start sensitivity for the primary monthly signal and both regimes.
            if kind=='monthly':
                for year in (1972,1999,2007,2016,2021):
                    for s in np.flatnonzero(days.year==year):
                        e=days.searchsorted(days[s]+pd.DateOffset(years=3),side='right')-1
                        if s<first or e>=last or np.min(coverage[s:e+1])<.90 or count[s-1]<20:continue
                        for protected in (False,True):
                            v,_,_=checked_simulate(f'{kind}/{universe}/cohort/{days[s]}/{protected}/5',days,names,C,X,M,rank,top,count,s,e,5,regime=regime if protected else None)
                            if v is None:continue
                            bp=passive_filtered(days,F,regime,s,e) if protected else passive(days,F,s,e)
                            phases.append(dict(kind=kind,universe=universe,protected=protected,entry_year=year,excess=v['cagr']-bp['cagr'],**v))
            pd.DataFrame(results).to_csv(OUT/'comparison.csv',index=False)
            pd.DataFrame(diag).to_csv(OUT/'eligibility_audit.csv',index=False)
            pd.DataFrame(phases).to_csv(OUT/'daily_entry_cohorts.csv',index=False)
            pd.DataFrame(curves).to_csv(OUT/'daily_nav.csv',index=False)
            print('DONE',kind,universe,len(results),len(phases),flush=True)
    if phases:
        pd.DataFrame(phases).groupby(['kind','universe','protected','entry_year']).agg(n=('cagr','size'),mean_cagr=('cagr','mean'),min_cagr=('cagr','min'),max_cagr=('cagr','max'),worst_dd=('maxdd','min'),mean_excess=('excess','mean'),win_rate=('excess',lambda x:(x>0).mean())).to_csv(OUT/'cohort_summary.csv')
    (OUT/'manifest.json').write_text(json.dumps(dict(first_adequate=str(days[first]),end=str(days[last]),input_sha256={p.name:digest(p) for p in data.iterdir() if p.is_file()},regime='SMA200 market total-return index, exit below 0.99 SMA, enter above 1.01 SMA, previous close signal, next observed close execution',limitations=['USD, total-return adjusted units, no separate dividend withholding; hypothetical gain tax and losses; stamp modeled as daily paid portfolio expense, cash first then proportional unit haircut without a separate taxable sale','Fama-French market total return proxy, not SPY; no cash yield','Dated S&P500 membership, not original Atlas capitalizations; liquid100 uses trailing dollar-volume proxy','Monthly score uses 12 calendar monthly observations; daily challenger uses 12 trailing non-overlapping 21-session returns','Conservative writeoff after 20 sessions without observed close; all stale marks and missing executions counted','Same-close sales before buys, fractional shares, no intraday slippage model beyond fixed 10bps','Coverage and signal eligibility are different; audit exposure before trusting results','Cohorts overlap, not independent; selected entry years only; no parameter tuning']),indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);main(ap.parse_args().data)
