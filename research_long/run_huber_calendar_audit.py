#!/usr/bin/env python3
"""Atlas Huber T Low Turnover: fixed rules, daily PIT signals, research only."""
import argparse, json, math
from collections import defaultdict, deque
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
import run_residual_robust as robust
import run_residual_protected as base
OUT=Path(__file__).parent/'results_huber_calendar_audit'
base.OUT=robust.OUT=OUT

def stabilize(raw,binary):
    # Fast defensive response, slower recovery. All inputs at signal close.
    state=0.;out=np.zeros(len(raw))
    for i,x in enumerate(raw):
        x=float(x)
        if x<state:
            if x==0 or (i>0 and binary[i]==0 and binary[i-1]>0):
                state=x
            elif i>=2:
                state=min(state,float(np.max(raw[i-2:i+1])))
        elif x>state and i>=9:
            state=max(state,float(np.min(raw[i-9:i+1])))
        out[i]=state
    return out

def simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,exposure,s,e,N,cap=0,corr=False,recovery=0.,mode='calendar',shift=0,initial=10000.):
    cash=float(initial);pos={};loss=[];nav=[];orders=0;stamp=0.;tax_paid=0.;missing=0;stale=0;maxweight=0.;exps=[];no_rank=0
    normal=defaultdict(int);actual_normal=defaultdict(int);all_orders=defaultdict(int);emergency=0;turnover=0.;events=[];bad={};spike_blocks=0
    queue=deque();maxrolling=0;blocked=0
    shifted=days-pd.Timedelta(days=shift) if shift else days
    budget_keys=list(zip(shifted.year,shifted.month))
    for i in range(s,e+1):
        d=i-1;y=days[i].year;month=(y,days[i].month);target=float(exposure[d])
        rr=rank[d];count=len(top[d]);no_rank+=int(count<20)
        key=budget_keys[i]
        while queue and queue[0]<=i-21:queue.popleft()
        def price(j):return float(C[i,j])
        def mark(j):
            p=price(j);v=pos[j]
            return v[0]*(p if np.isfinite(p) and p>0 else v[2])
        def gross():return cash+sum(mark(j) for j in pos)
        def permitted():
            return cap==0 or (len(queue)<cap if mode=='rolling' else normal[key]<cap)
        def record_normal():
            nonlocal maxrolling
            normal[key]+=1;actual_normal[month]+=1;queue.append(i)
            maxrolling=max(maxrolling,len(queue))
        def sell(j,q,defensive):
            nonlocal cash,orders,emergency,tax_paid,missing,turnover
            if j not in pos or (not defensive and not permitted()):return False
            v=pos[j];p=price(j);q=min(q,v[0])
            if not np.isfinite(p) or p<=0:missing+=1;return False
            notional=q*p;proceeds=notional*.999-1
            if proceeds<=0:return False
            g0=gross();basis=v[1]*q/v[0];tx=base.tax(proceeds-basis,y,loss)
            cash+=proceeds-tx;tax_paid+=tx;orders+=1;all_orders[month]+=1
            turnover+=notional/max(g0,1e-12)
            if defensive:emergency+=1
            else:record_normal()
            v[0]-=q;v[1]-=basis
            if v[0]<=1e-10:del pos[j];bad.pop(j,None)
            return True
        def buy(j,budget):
            nonlocal cash,orders,turnover
            if not permitted():return False
            p=price(j);spend=min(cash,budget)
            if spend<100 or not np.isfinite(p) or p<=0:return False
            g0=gross();q=(spend-1)/1.001/p
            cash-=spend;orders+=1;record_normal();all_orders[month]+=1;turnover+=spend/max(g0,1e-12)
            if j in pos:pos[j][0]+=q;pos[j][1]+=spend
            else:pos[j]=[q,spend,p,0,i];bad[j]=0
            return True
        # Risk-off liquidation and documented membership exits bypass the cap.
        for j in list(pos):
            if target==0 or not M[d,j]:sell(j,pos[j][0],True)
        # Ordinary exit: five consecutive valid adverse observations. Missing
        # signals neither create an exit nor count as evidence of improvement.
        for j in list(pos):
            known=count>=20 and np.isfinite(ts[d,j]) and np.isfinite(ratio[d,j]) and np.isfinite(alpha[d,j])
            if known:
                rank_bad=rr[j]==0 or rr[j]>max(N,math.ceil(.3*count))
                if mode=='event' and rank_bad:
                    old_pct=rr[j]/count if rr[j]>0 else 1.
                    rank_bad=any(int(k) not in pos and M[d,k] and alpha[d,k]>0 and ratio[d,k]>1.01 and not recent[d,k] and np.isfinite(ts[d,k]) and ts[d,k]-ts[d,j]>=.25 and old_pct-rr[k]/count>=.20 for k in top[d][:max(N,math.ceil(.1*count))])
                adverse=rank_bad or alpha[d,j]<=0 or ratio[d,j]<.99
                bad[j]=bad.get(j,0)+1 if adverse else 0
            else:bad[j]=0
            if bad.get(j,0)>=5:sell(j,pos[j][0],False)
        # Defensive trimming is not a periodic equal-weight rebalance. Above
        # 25% of gross capital, trim towards 20%; leave small drift alone.
        g=gross()
        if target>0 and g>0:
            for j in sorted(list(pos),key=lambda j:-mark(j)):
                v=mark(j);p=price(j)
                if v>.25*g and v-.20*g>=100 and np.isfinite(p) and p>0:
                    sell(j,(v-.20*g)/p,True)
            # If exposure falls, trim the largest holdings first. Otherwise
            # tolerate five percentage points of portfolio drift.
            g=gross();eq=sum(mark(j) for j in pos)
            reduction=target<float(exposure[d-1]) if d>0 else False
            if eq>g*(target+(0. if reduction else .05)):
                for j in sorted(list(pos),key=lambda j:-mark(j)):
                    g=gross();eq=sum(mark(k) for k in pos);excess=eq-target*g
                    if excess<100:break
                    p=price(j);v=mark(j)
                    if np.isfinite(p) and p>0:sell(j,min(v,excess)/p,True)
        # New slots are funded with the target allocation per slot, not the
        # entire cash balance if only one candidate qualifies.
        if target>0 and count>=20:
            for j0 in top[d][:max(N,math.ceil(.1*count))]:
                j=int(j0)
                if len(pos)>=N or not permitted():break
                if j in pos or not (M[d,j] and alpha[d,j]>0 and ratio[d,j]>1.01):continue
                if recent[d,j]:spike_blocks+=1;continue
                if corr:
                    a=lr[max(0,d-62):d+1,j];blocked=False
                    for k in pos:
                        b=lr[max(0,d-62):d+1,k];ok=np.isfinite(a)&np.isfinite(b)
                        if ok.sum()<50 or np.std(a[ok])<1e-10 or np.std(b[ok])<1e-10 or np.corrcoef(a[ok],b[ok])[0,1]>.75:
                            blocked=True;break
                    if blocked:continue
                g=gross();gap=max(0.,g*target-sum(mark(k) for k in pos))
                buy(j,min(g*target/N,gap))
            # Only top up materially underweight eligible holdings when there
            # is a genuine exposure shortfall, never simply chase daily drift.
            for j in sorted(list(pos),key=lambda j:mark(j)):
                if not permitted():break
                if not (M[d,j] and rr[j]>0 and rr[j]<=max(N,math.ceil(.3*count)) and alpha[d,j]>0 and ratio[d,j]>1.01 and not recent[d,j]):continue
                g=gross();gap=g*target-sum(mark(k) for k in pos);slot=g*target/N;v=mark(j)
                if gap>=max(100,.05*g) and v<.75*slot:
                    buy(j,min(gap,slot-v))
        # Mark-to-market: observed closes only. Log missing terminal positions.
        for j in list(pos):
            v=pos[j];p=price(j)
            if np.isfinite(p) and p>0:v[2]=p;v[3]=0
            else:
                stale+=1;v[3]+=1
                if v[3]>20:
                    last_value=v[0]*v[2]
                    future=np.flatnonzero(np.isfinite(C[i+1:,j])&(C[i+1:,j]>0))
                    next_obs=i+1+int(future[0]) if len(future) else None
                    # Next observation is EX POST diagnostic only; not used
                    # in decisions, recovery, or NAV. No fabricated settlement.
                    events.append(dict(ticker=names[j],writeoff_date=str(days[i].date()),last_observed_date=str(days[i-v[3]].date()),last_observed_value=float(last_value),cost_basis=float(v[1]),member_at_writeoff=bool(M[d,j]),next_observed_date=str(days[next_obs].date()) if next_obs is not None else '',recovery_assumption=recovery,assumed_proceeds=float(recovery*last_value)))
                    if recovery>0:
                        proceeds=recovery*last_value
                        cash+=proceeds-base.tax(proceeds-v[1],y,loss)
                    del pos[j];bad.pop(j,None)
        eq=sum(v[0]*v[2] for v in pos.values());levy=eq*.002/252
        paid=min(cash,levy);cash-=paid
        if eq>0 and levy>paid:
            factor=1-(levy-paid)/eq
            for v in pos.values():v[0]*=factor
            eq*=factor
        stamp+=levy;g=cash+eq
        exps.append(eq/g if g>0 else 0.)
        if pos and g>0:maxweight=max(maxweight,max(v[0]*v[2]/g for v in pos.values()))
        net=cash;l=[x.copy() for x in loss]
        for gain,proceeds in sorted((max(0.,v[0]*v[2]*.999-1)-v[1],max(0.,v[0]*v[2]*.999-1)) for v in pos.values()):
            net+=proceeds-base.tax(gain,y,l)
        if not np.isfinite(net) or net<=0 or cash< -1e-6:raise RuntimeError('Invalid NAV '+str(days[i]))
        nav.append(net)
    years=max((days[e]-days[s]).days/365.25,1/252)
    extras=dict(positions=N,exposure=100*float(np.mean(exps)),max_weight=100*maxweight,
        ordinary_orders=sum(normal.values()),protective_orders=emergency,max_ordinary_month=max(actual_normal.values(),default=0),max_ordinary_budget_period=max(normal.values(),default=0),max_ordinary_rolling21=maxrolling,
        max_total_month=max(all_orders.values(),default=0),months_above_3=sum(v>3 for v in all_orders.values()),
        turnover_pct_annual=100*turnover/years,writeoffs=len(events),writeoff_last_value=sum(x['last_observed_value'] for x in events),
        missing_execution=missing,stale_marks=stale,stamp=stamp,realized_tax=tax_paid,no_rank_days=no_rank,spike_blocks=spike_blocks)
    result=base.metrics(np.asarray(nav)*10000/initial,days,s,e,orders,extras)
    result['final']=float(nav[-1]);result['initial']=initial
    return result,nav,events,np.asarray(exps)

def selftest():
    days=pd.bdate_range('2020-01-01',periods=45);k=20;n=len(days)
    C=np.full((n,k),100.,float);M=np.ones((n,k),bool);lr=np.zeros((n,k));ratio=np.full((n,k),1.1);a=np.ones((n,k));recent=np.zeros((n,k),bool)
    rank=np.tile(np.arange(1,k+1),(n,1));top=[np.arange(k) for _ in range(n)]
    raw=np.r_[np.ones(15),np.zeros(30)]
    ex=stabilize(raw,raw)
    assert np.all(ex[:9]==0) and ex[9]==1 and ex[15]==0
    r,nav,events,_=simulate(days,[str(j) for j in range(k)],C,M,lr,ratio,recent,a,a,rank,top,ex,1,n-1,5,cap=3)
    assert r['protective_orders']==3 and r['max_ordinary_month']<=3 and not events and min(nav)>0,r
    # Lower exposure confirmation and slow re-entry.
    raw=np.r_[np.ones(15),np.full(2,.75),np.ones(3),np.full(5,.5),np.ones(12)]
    ex=stabilize(raw,np.ones(len(raw)))
    assert ex[16]==1 and ex[22]==.5 and ex[-1]==1
    print('SELFTEST passed',flush=True)


def matched(days,F,exps,s,e,initial,trade=False):
    # Previous close's actual Atlas equity weight is the exposure for the
    # next session. First session has zero market return for the matched
    # comparator. Exact daily weighted return is frictionless diagnostic.
    w=np.r_[0.,exps[:-1]]
    ret=F[s:e+1]/F[s-1:e]-1.
    frictionless=initial*np.cumprod(1+w*ret)
    r=base.metrics(frictionless*10000/initial,days,s,e,0,{})
    out=dict(matched_exact_cagr=r['cagr'],matched_exact_dd=r['maxdd'])
    if not trade:return out
    # Approximate investable control: rebalance to the observed previous
    # Atlas weight only if discrepancy >=5 percentage points or target zero.
    # No order cap; include same hypothetical tax, stamp, fees and slippage.
    cash=float(initial);q=0.;basis=0.;loss=[];nav=[];orders=0;ex=[]
    for j,i in enumerate(range(s,e+1)):
        p=F[i];y=days[i].year;eq=q*p;g=cash+eq;target=w[j]*g;diff=target-eq
        if q>0 and diff<0 and (-diff>=max(100,.05*g) or target==0):
            units=min(q,-diff/p);cost=basis*units/q;proceeds=max(0.,units*p*.999-1)
            cash+=proceeds-base.tax(proceeds-cost,y,loss);q-=units;basis-=cost;orders+=1
        if diff>=max(100,.05*g):
            spend=min(cash,diff)
            if spend>=100:q+=(spend-1)/1.001/p;basis+=spend;cash-=spend;orders+=1
        eq=q*p;levy=eq*.002/252;paid=min(cash,levy);cash-=paid
        if eq>0 and levy>paid:q*=1-(levy-paid)/eq;eq=q*p
        ex.append(eq/(cash+eq))
        proceeds=max(0.,eq*.999-1) if q else 0.
        nav.append(cash+proceeds-base.tax(proceeds-basis,y,[x.copy() for x in loss]))
    r=base.metrics(np.asarray(nav)*10000/initial,days,s,e,orders,{})
    out.update(matched_costed_cagr=r['cagr'],matched_costed_dd=r['maxdd'],matched_costed_orders_month=r['orders_month'],matched_costed_exposure=100*float(np.mean(ex)))
    return out

def alt_fit(days,C,M,lr,F,window):
    # Reuse price features. Same Huber tuning; proportional observation floor.
    a=np.full(C.shape,np.nan,np.float32);ts=a.copy()
    mr=np.diff(np.log(F),prepend=np.nan)
    old=robust.MINOBS;robust.MINOBS=math.ceil(window*200/252)
    try:
        for i in range(window,len(days)):
            j=np.flatnonzero(M[i]&np.isfinite(C[i]))
            if len(j)<20:continue
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',RuntimeWarning)
                aa,tt,_=robust.fit(mr[i-window+1:i+1],lr[i-window+1:i+1,j],True)
            a[i,j]=aa;ts[i,j]=tt
            if i%1000==0:print('ALT REGRESSION',window,str(days[i].date()),flush=True)
    finally:robust.MINOBS=old
    return a,ts

def main(data):
    selftest();OUT.mkdir(exist_ok=True)
    days,names,C,O,V,M,F,coverage,members=base.load(data)
    lr,ratio,adv,vol,recent,ols,alpha,ts,beta,binary,progressive=robust.features(days,C,V,M,F)
    del ols,beta,O,V,vol,progressive
    ex=stabilize(binary,binary)
    configs=[('Calendar',3,'calendar',0),('Calendar_shift7',3,'calendar',7),
             ('Calendar_shift14',3,'calendar',14),('Calendar_shift21',3,'calendar',21),
             ('Rolling21',3,'rolling',0),('Event',0,'event',0),('Unconstrained',0,'calendar',0)]
    windows=[('full','1972-01-01','2025-12-10'),('early','1972-01-01','1999-12-31'),
             ('oil','1973-01-01','1974-12-31'),('dotcom','2000-01-01','2002-12-31'),
             ('gfc','2007-01-01','2009-12-31'),('covid','2020-01-01','2020-12-31'),
             ('bear2022','2022-01-01','2022-12-31'),('modern','2016-02-01','2025-11-30'),
             ('recent','2021-01-01','2025-11-30')]
    results=[];cohorts=[];audits=[];errs=[]
    def save():
        pd.DataFrame(results).to_csv(OUT/'comparison.csv',index=False)
        pd.DataFrame(cohorts).to_csv(OUT/'daily_cohorts.csv',index=False)
        pd.DataFrame(audits).to_csv(OUT/'eligibility.csv',index=False)
        (OUT/'invalid.json').write_text(json.dumps(errs,indent=2))
    def eligible(aa,tt,univ):
        roster=robust.make_roster(M,C,adv,aa,univ)
        count=roster.sum(1)
        avail=(count>=(90 if univ=='liquid100' else 100))&(coverage>=.95)
        rank,top=robust.ranking(tt,roster)
        return avail,rank,top
    def ranges(avail):
        for label,a,b in windows:
            s=days.searchsorted(a);e=days.searchsorted(b,side='right')-1
            ok=np.flatnonzero(avail[max(1,s-1):e])+max(1,s-1)+1
            if not len(ok):continue
            s=max(s,int(ok[0]))
            if s>=e or np.mean(avail[s-1:e])<.95:continue
            yield label,s,e
    def one(univ,label,s,e,N,config,aa,tt,rank,top,initial=10000.,window=252,cohort=False,bp=None):
        nm,cap,mode,shift=config
        try:
            r,nav,events,weights=simulate(days,names,C,M,lr,ratio,recent,aa,tt,rank,top,ex,s,e,N,cap,False,0.,mode,shift,initial)
            if cap and mode=='rolling' and r['max_ordinary_rolling21']>cap:raise RuntimeError('rolling cap violated')
            if cap and mode=='calendar' and r['max_ordinary_budget_period']>cap:raise RuntimeError('calendar cap violated')
            b=matched(days,F,weights,s,e,initial,trade=not cohort)
            x=dict(universe=univ,window=label,strategy=nm,regression_window=window,**r,**b)
            if bp is not None:x.update(common_benchmark_cagr=bp['cagr'],common_benchmark_dd=bp['maxdd'],excess_common=r['cagr']-bp['cagr'])
            x['excess_matched_exact']=r['cagr']-b['matched_exact_cagr']
            if not cohort:x['excess_matched_costed']=r['cagr']-b['matched_costed_cagr']
            return x
        except RuntimeError as err:
            errs.append(dict(universe=univ,window=label,strategy=nm,start=str(days[s]),positions=N,initial=initial,regression_window=window,error=str(err)))
            return None
    def benchmark(s,e):
        return robust.passive_scaled(days,F,ex,s,e)
    primary_ranges={}
    for univ in ('full','liquid100'):
        available,rank,top=eligible(alpha,ts,univ)
        primary_ranges[univ]=list(ranges(available))
        for year in sorted(set(days.year)):
            k=days.year==year
            audits.append(dict(universe=univ,regression_window=252,year=int(year),valid_fraction=float(available[k].mean())))
        for label,s,e in primary_ranges[univ]:
            bp=benchmark(s,e)
            for config in configs:
                for N in (5,10):
                    r=one(univ,label,s,e,N,config,alpha,ts,rank,top,bp=bp)
                    if r is not None:results.append(r)
            # Capital-size audit: actual currency fees and minimum order unchanged.
            if label in ('full','modern','recent'):
                for capital in (1000.,2500.,100000.):
                    for config in (configs[0],configs[4],configs[5],configs[6]):
                        r=one(univ,label,s,e,10,config,alpha,ts,rank,top,initial=capital)
                        if r is not None:results.append(r)
            save();print('WINDOW',univ,label,len(results),flush=True)
        # Exact calendar-phase audit on all sessions of selected entry years,
        # not just month starts. Top100 begins in 1995. All cohorts have the
        # same three-year horizon; overlapped observations are not independent.
        for year in (1972,1999,2007,2016,2021):
            n=0
            for s in np.flatnonzero(days.year==year):
                e=days.searchsorted(days[s]+pd.DateOffset(years=3),side='right')-1
                if s<1 or e>=len(days) or not available[s-1] or np.mean(available[s-1:e])<.95:continue
                bp=benchmark(s,e)
                for config in (configs[0],configs[4],configs[5],configs[6]):
                    r=one(univ,'cohort',s,e,10,config,alpha,ts,rank,top,cohort=True,bp=bp)
                    if r is not None:cohorts.append(dict(entry_year=year,**r))
                n+=1
                if n%50==0:print('COHORT',univ,year,n,flush=True)
            save()
        del rank,top
    # Window sensitivity uses the same dates as the 252-session comparison,
    # whenever adequate observations exist; otherwise explicitly skip.
    for window in (126,504):
        aa,tt=alt_fit(days,C,M,lr,F,window)
        for univ in ('full','liquid100'):
            available,rank,top=eligible(aa,tt,univ)
            for year in sorted(set(days.year)):
                k=days.year==year
                audits.append(dict(universe=univ,regression_window=window,year=int(year),valid_fraction=float(available[k].mean())))
            for label,s,e in primary_ranges[univ]:
                if label not in ('full','modern','recent','dotcom','gfc'):continue
                if not available[s-1] or np.mean(available[s-1:e])<.95:
                    errs.append(dict(universe=univ,window=label,regression_window=window,status='INSUFFICIENT_SIGNAL_COVERAGE_ON_MATCHED_DATES'));continue
                bp=benchmark(s,e)
                for config in (configs[0],configs[4],configs[5],configs[6]):
                    r=one(univ,label,s,e,10,config,aa,tt,rank,top,window=window,bp=bp)
                    if r is not None:results.append(r)
                save();print('HORIZON',window,univ,label,flush=True)
            del rank,top
        del aa,tt
    if cohorts:
        df=pd.DataFrame(cohorts)
        df.groupby(['universe','strategy','entry_year']).agg(n=('cagr','size'),mean_cagr=('cagr','mean'),min_cagr=('cagr','min'),max_cagr=('cagr','max'),mean_excess_common=('excess_common','mean'),win_rate_common=('excess_common',lambda x:(x>0).mean()),mean_excess_matched_exact=('excess_matched_exact','mean'),win_rate_matched_exact=('excess_matched_exact',lambda x:(x>0).mean()),worst_dd=('maxdd','min')).to_csv(OUT/'cohort_summary.csv')
    (OUT/'manifest.json').write_text(json.dumps(dict(input_sha256={p.name:base.digest(p) for p in data.iterdir() if p.is_file()},
        params=dict(primary_huber_sessions=252,alternative_sessions=[126,504],positions=[5,10],capital=[1000,2500,10000,100000],calendar_shift_days=[0,7,14,21],rolling_sessions=21,ordinary_cap=3,event_rank_percentile_gap=.20,event_tscore_gap=.25,protective_sales_exempt=True),
        limitations=['Same Low Turnover strategy and cost assumptions; calendar phases shift reset convention only, not signal date or actual fiscal calendar. Event threshold is a rank/score hysteresis proxy, not a calibrated economic expected-return model.',
        'Exact matched benchmark uses prior close actual Atlas equity weights times next-day market return; frictionless, no tax, not a fair net-to-net comparison. Costed matched benchmark uses previous close Atlas equity weight, 5pp rebalance band, minimum 100, fees, tax, stamp, no cap. Actual exposure may differ. These controls are conditional on strategy exposures, not independent strategies.',
        'Daily three-year cohorts in selected years, overlapping, no independent OOS inference. Main full-universe starts 1972 and liquid100 1995 subject to signal coverage. Alternative windows use identical dates or skip.',
        'USD total-return data, no cash yield, approximate tax and stamp, next close fills, unverified zero recovery after missing prices, no real-time PIT certificate. Source is a dated S&P500 roster, not original Atlas global universe. Fixed rules, retrospective hypothesis selection.']),indent=2))
    print('ALL DONE',len(results),len(cohorts),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);main(ap.parse_args().data)
