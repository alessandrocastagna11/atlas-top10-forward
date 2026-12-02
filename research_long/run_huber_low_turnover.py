#!/usr/bin/env python3
"""Atlas Huber T Low Turnover: fixed rules, daily PIT signals, research only."""
import argparse, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import run_residual_robust as robust
import run_residual_protected as base
OUT=Path(__file__).parent/'results_huber_low_turnover'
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

def simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,exposure,s,e,N,cap=0,corr=False,recovery=0.):
    cash=10000.;pos={};loss=[];nav=[];orders=0;stamp=0.;tax_paid=0.;missing=0;stale=0;maxweight=0.;exps=[];no_rank=0
    normal=defaultdict(int);all_orders=defaultdict(int);emergency=0;turnover=0.;events=[];bad={};spike_blocks=0
    for i in range(s,e+1):
        d=i-1;y=days[i].year;month=(y,days[i].month);target=float(exposure[d])
        rr=rank[d];count=len(top[d]);no_rank+=int(count<20)
        def price(j):return float(C[i,j])
        def mark(j):
            p=price(j);v=pos[j]
            return v[0]*(p if np.isfinite(p) and p>0 else v[2])
        def gross():return cash+sum(mark(j) for j in pos)
        def permitted():return cap==0 or normal[month]<cap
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
            else:normal[month]+=1
            v[0]-=q;v[1]-=basis
            if v[0]<=1e-10:del pos[j];bad.pop(j,None)
            return True
        def buy(j,budget):
            nonlocal cash,orders,turnover
            if not permitted():return False
            p=price(j);spend=min(cash,budget)
            if spend<100 or not np.isfinite(p) or p<=0:return False
            g0=gross();q=(spend-1)/1.001/p
            cash-=spend;orders+=1;normal[month]+=1;all_orders[month]+=1;turnover+=spend/max(g0,1e-12)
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
                adverse=rr[j]==0 or rr[j]>max(N,math.ceil(.3*count)) or alpha[d,j]<=0 or ratio[d,j]<.99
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
        ordinary_orders=sum(normal.values()),protective_orders=emergency,max_ordinary_month=max(normal.values(),default=0),
        max_total_month=max(all_orders.values(),default=0),months_above_3=sum(v>3 for v in all_orders.values()),
        turnover_pct_annual=100*turnover/years,writeoffs=len(events),writeoff_last_value=sum(x['last_observed_value'] for x in events),
        missing_execution=missing,stale_marks=stale,stamp=stamp,realized_tax=tax_paid,no_rank_days=no_rank,spike_blocks=spike_blocks)
    return base.metrics(nav,days,s,e,orders,extras),nav,events

def selftest():
    days=pd.bdate_range('2020-01-01',periods=45);k=20;n=len(days)
    C=np.full((n,k),100.,float);M=np.ones((n,k),bool);lr=np.zeros((n,k));ratio=np.full((n,k),1.1);a=np.ones((n,k));recent=np.zeros((n,k),bool)
    rank=np.tile(np.arange(1,k+1),(n,1));top=[np.arange(k) for _ in range(n)]
    raw=np.r_[np.ones(15),np.zeros(30)]
    ex=stabilize(raw,raw)
    assert np.all(ex[:9]==0) and ex[9]==1 and ex[15]==0
    r,nav,events=simulate(days,[str(j) for j in range(k)],C,M,lr,ratio,recent,a,a,rank,top,ex,1,n-1,5,cap=3)
    assert r['protective_orders']==3 and r['max_ordinary_month']<=3 and not events and min(nav)>0,r
    # Lower exposure confirmation and slow re-entry.
    raw=np.r_[np.ones(15),np.full(2,.75),np.ones(3),np.full(5,.5),np.ones(12)]
    ex=stabilize(raw,np.ones(len(raw)))
    assert ex[16]==1 and ex[22]==.5 and ex[-1]==1
    print('SELFTEST passed',flush=True)

def main(data):
    selftest();OUT.mkdir(exist_ok=True)
    days,names,C,O,V,M,F,coverage,members=base.load(data)
    lr,ratio,adv,vol,recent,ols,alpha,ts,beta,binary,progressive=robust.features(days,C,V,M,F)
    del ols,beta
    bslow=stabilize(binary,binary);pslow=stabilize(progressive,binary)
    pd.DataFrame(dict(date=days,binary=binary,progressive=progressive,binary_confirmed=bslow,progressive_confirmed=pslow)).to_csv(OUT/'exposure_audit.csv',index=False)
    configs=[('LT_binary',bslow,0,False),('LT_progressive',pslow,0,False),
             ('LT_binary_cap3',bslow,3,False),('LT_progressive_cap3',pslow,3,False),
             ('LT_progressive_corr',pslow,0,True)]
    windows=[('full','1972-01-01','2025-12-10'),('early','1972-01-01','1999-12-31'),('oil','1973-01-01','1974-12-31'),
             ('dotcom','2000-01-01','2002-12-31'),('gfc','2007-01-01','2009-12-31'),('covid','2020-01-01','2020-12-31'),
             ('bear2022','2022-01-01','2022-12-31'),('modern','2016-02-01','2025-11-30'),('recent','2021-01-01','2025-11-30')]
    results=[];cohorts=[];audits=[];errs=[];events=[]
    def save():
        pd.DataFrame(results).to_csv(OUT/'comparison.csv',index=False)
        pd.DataFrame(cohorts).to_csv(OUT/'cohorts.csv',index=False)
        pd.DataFrame(audits).to_csv(OUT/'eligibility.csv',index=False)
        pd.DataFrame(events).to_csv(OUT/'delisting_audit.csv',index=False)
        (OUT/'invalid.json').write_text(json.dumps(errs,indent=2))
    for univ in ('full','liquid100'):
        roster=robust.make_roster(M,C,adv,alpha,univ);count=roster.sum(1)
        available=(count>=(90 if univ=='liquid100' else 100))&(coverage>=.95)
        rank,top=robust.ranking(ts,roster)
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
            benchmarks=[('Passive',base.passive(days,F,s,e)),('Passive_binary',robust.passive_scaled(days,F,binary,s,e)),
                ('Passive_progressive',robust.passive_scaled(days,F,progressive,s,e)),
                ('Passive_binary_confirmed',robust.passive_scaled(days,F,bslow,s,e)),
                ('Passive_progressive_confirmed',robust.passive_scaled(days,F,pslow,s,e))]
            for nm,r in benchmarks:results.append(dict(universe=univ,window=label,strategy=nm,**r))
            for nm,ex,cap,corr in configs:
                for N in (5,10):
                    try:r,nav,ev=simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,ex,s,e,N,cap,corr)
                    except RuntimeError as err:
                        errs.append(dict(universe=univ,window=label,strategy=nm,positions=N,error=str(err)));continue
                    results.append(dict(universe=univ,window=label,strategy=nm,**r))
                    events.extend(dict(universe=univ,window=label,strategy=nm,positions=N,**x) for x in ev)
                    if label=='full' and nm=='LT_progressive':
                        # Stress sensitivity only: arbitrary 50% of last mark,
                        # not verified corporate-action proceeds.
                        try:
                            r,_,ev=simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,ex,s,e,N,cap,corr,recovery=.5)
                            results.append(dict(universe=univ,window=label,strategy=nm+'_recovery50_proxy',**r))
                            events.extend(dict(universe=univ,window=label,strategy=nm+'_recovery50_proxy',positions=N,**x) for x in ev)
                        except RuntimeError as err:errs.append(dict(universe=univ,window=label,strategy=nm+'_recovery50_proxy',positions=N,error=str(err)))
                print('DONE',univ,label,nm,flush=True)
            # Exact same-input controls from the preceding Robust V1 code.
            for nm,ex,trend,risk in [('Huber_T_control',binary,False,False),('Integrated_control',progressive,True,True)]:
                for N in (5,10):
                    try:r,_=robust.simulate(days,names,C,lr,ratio,vol,recent,alpha,rank,top,ex,s,e,N,trend,risk,ex is progressive)
                    except RuntimeError as err:
                        errs.append(dict(universe=univ,window=label,strategy=nm,positions=N,error=str(err)));continue
                    results.append(dict(universe=univ,window=label,strategy=nm,**r))
            save()
        for nm,ex,cap,corr in [configs[0],configs[1],configs[3]]:
            for year in (1972,1999,2007,2016,2021):
                for month in range(1,13):
                    s=days.searchsorted(pd.Timestamp(year,month,1));e=days.searchsorted(days[s]+pd.DateOffset(years=3),side='right')-1
                    if e>=len(days) or s<1 or np.mean(available[s-1:e])<.95 or not available[s-1]:continue
                    try:r,_,ev=simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,ex,s,e,5,cap,corr)
                    except RuntimeError as err:
                        errs.append(dict(universe=univ,strategy=nm,entry=str(days[s]),error=str(err)));continue
                    p=robust.passive_scaled(days,F,ex,s,e)
                    cohorts.append(dict(universe=univ,strategy=nm,entry_year=year,excess=r['cagr']-p['cagr'],**r))
                save()
                print('COHORT',univ,nm,year,flush=True)
        del rank,top,roster
    if cohorts:
        pd.DataFrame(cohorts).groupby(['universe','strategy','entry_year']).agg(n=('cagr','size'),mean_cagr=('cagr','mean'),mean_excess=('excess','mean'),win_rate=('excess',lambda x:(x>0).mean()),worst_dd=('maxdd','min')).to_csv(OUT/'cohort_summary.csv')
    (OUT/'manifest.json').write_text(json.dumps(dict(input_sha256={p.name:base.digest(p) for p in data.iterdir() if p.is_file()},
        params=dict(entry='top 10%, positive robust alpha, SMA200 +1%, no recent spike',exit='rank beyond top 30%, nonpositive alpha or SMA200 -1% for five valid consecutive sessions; membership and zero regime immediate',regime='increase after 10 consecutive signals, decrease after 3 except zero exposure and transition to market risk-off immediate',positions=[5,10],max_weight='trim above 25% towards 20%, minimum 100 currency units',allocation='equal target per slot; topups only below 75% of slot with portfolio exposure gap >=5 percentage points',normal_order_cap=[0,3],protective_sales_exempt=True,correlation_challenger=.75),
        limitations=['Same Huber features as Robust V1; no parameter optimization; retrospective model selection, not independent OOS','PIT-like dated S&P500 membership, not original Atlas global universe; USD, total-return adjusted closes, hypothetical tax and stamp, cash yield zero','Next observed session close, fractional units and same-close sizing approximation; missing prices not fabricated','Protective orders bypass cap, including membership exits and concentration reductions; 3 is not a hard cap on all trades','Target weights/exposure are not hard guarantees; missing prices, drift, min order, limited cash and ordinary cap may prevent targets','Zero writeoff is a conservative unverified convention after 20 missing sessions; 50% last-mark recovery is arbitrary sensitivity, not actual delisting cash','Ex post next quote used only in diagnostic audit; no future information in trades','Cohorts overlap, only 12 starts per selected year; check realized exposure and turnover'] ),indent=2))
    print('ALL DONE',len(results),len(cohorts),len(events),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);main(ap.parse_args().data)
