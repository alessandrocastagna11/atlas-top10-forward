"""Fixed, causal protection challengers. No changes to Alpha rank or live execution."""
import numpy as np
import pandas as pd

def hysteresis(x,band=.15):
    out=np.zeros(len(x));state=0.
    for i,v in enumerate(x):
        if not np.isfinite(v):raise ValueError('nonfinite target')
        if abs(v-state)>=band:state=v
        out[i]=state
    return out

def asymmetric(x):
    out=np.zeros(len(x));state=0.;up=0
    for i,v in enumerate(x):
        if not np.isfinite(v):raise ValueError('nonfinite target')
        if v<state-.10 or (v<=.35 and v<state):state=v;up=0
        elif v>=state+.15:
            up+=1
            if up>=5:state=min(v,state+.25);up=0
        else:up=0
        out[i]=state
    return out

def concentration(P,rank,order):
    """Absolute portfolio exposure cap, based on the candidates, NOT sectors/actual holdings.
    No price forward fill. 63 past close-to-close returns, >=42 complete cases.
    At least four names incl. self correlated >=.70 with one name -> cap .75;
    at least six -> cap .50. Unavailable estimate -> neutral cap, explicitly audited.
    """
    cap=np.ones(len(P));valid=np.zeros(len(P),bool);cluster=np.zeros(len(P),np.int16)
    for i in range(63,len(P)):
        ix=order[i,:10]
        if len(ix)!=10 or not np.isfinite(rank[i,ix]).all():continue
        X=P[i-63:i+1,ix]
        with np.errstate(divide='ignore',invalid='ignore'):
            r=np.diff(np.log(X),axis=0)
        r=r[np.isfinite(r).all(axis=1)]
        if len(r)<42 or np.any(r.std(0)<=1e-10):continue
        c=np.corrcoef(r,rowvar=False)
        if not np.isfinite(c).all():continue
        valid[i]=True
        cluster[i]=int((c>=.70).sum(axis=1).max())
        if cluster[i]>=6:cap[i]=.50
        elif cluster[i]>=4:cap[i]=.75
    return cap,valid,cluster

def policies(ex,cap):
    raw=np.clip(ex,0,1)
    return [('Alpha_free',np.ones(len(raw)),.10),
            ('C70_raw',raw,.10),
            ('Hysteresis15',hysteresis(raw),.10),
            ('Asymmetric',asymmetric(raw),.10),
            ('Asymmetric_band15',asymmetric(raw),.15),
            ('Correlation_cap',np.minimum(raw,cap),.10),
            ('Asymmetric_corr',asymmetric(np.minimum(raw,cap)),.10)]

def windows(days,start,end,stride=13,stress=(1972,1987,1999,2007,2016,2021)):
    weekly=np.flatnonzero(~days.to_period('W-FRI').duplicated())
    weekly=weekly[(weekly>=start)&(weekly<=end)]
    sampled=weekly[::stride]
    rows=[('full','full',start,end)]
    for h in (1,3,5,10):
        for i in sampled:
            date=days[i]+pd.DateOffset(years=h)
            if date<=days[end]:
                j=days.searchsorted(date,side='right')-1
                if j>i:rows.append(('cohort',str(h),i,j))
    for y in stress:
        for i in weekly[days[weekly].year==y]:
            date=days[i]+pd.DateOffset(years=3)
            if date<=days[end] and i not in sampled:rows.append(('stress_weekly','3',i,days.searchsorted(date,side='right')-1))
    for tag,lo,hi in [('oil','1973-01-03','1974-12-31'),('crash87','1987-01-02','1988-12-30'),('dotcom','2000-01-03','2002-12-31'),('gfc','2008-01-02','2011-12-30'),('covid','2020-01-02','2020-12-31'),('inflation','2022-01-03','2022-12-30')]:
        i=days.searchsorted(lo);j=days.searchsorted(hi,side='right')-1
        if start<=i<j<=end:rows.append(('crisis',tag,i,j))
    return rows

def metrics(nav,days,i,j):
    v=np.r_[10000.,nav];dur=(days[j]-days[i]).days/365.25
    return dict(cagr=100*((v[-1]/10000)**(1/dur)-1),max_dd=100*np.min(v/np.maximum.accumulate(v)-1),final=float(v[-1]),years=dur)

def run_universe(out,universe,days,P,raw,roster,parent,rank,order,ex,kernel,windows,year_shift,hold=35,reference=None):
    cap,valid,cluster=concentration(P,rank,order)
    start=windows[0][2]
    pd.DataFrame(dict(date=days,raw_target=ex,cap=cap,valid=valid,cluster=cluster,**{name:target for name,target,band in policies(ex,cap)})).to_csv(out/f'{universe}_targets.csv.gz',index=False,compression='gzip')
    rows=[];daily=[]
    years=days.year.to_numpy()+year_shift
    ordinals=days.to_numpy(dtype='datetime64[D]').astype(np.int64)
    for name,target,band in policies(ex,cap):
        for kind,h,i,j in windows:
            for recovery in ((1.,.8) if kind=='full' else (1.,)):
                nv,xp,oc,_,wo,miss,events,q,basis,last,lastday,stale=kernel(P,raw,rank,order,roster,target,years,i,j,10,True,band=band,full_member=parent,recovery=recovery,review_every=1,dayord=ordinals,hold_calendar=hold)
                m=metrics(nv,days,i,j)
                assert wo==0 and np.isfinite(nv).all()
                if reference and kind=='full' and recovery==1. and name in reference:
                    want=reference[name]
                    if not np.allclose([m['cagr'],m['max_dd'],oc],want,atol=.0002,rtol=0):raise RuntimeError('Baseline parity failed '+str((universe,name,m,oc,want)))
                t=target[i-1:j]
                rows.append(dict(universe=universe,strategy=name,window=kind,horizon=h,start=str(days[i].date()),end=str(days[j].date()),recovery=recovery,**m,orders=int(oc),orders_month=oc/(12*m['years']),mean_exposure=float(xp.mean()),mean_target=float(t.mean()),signal_changes=int(np.count_nonzero(np.abs(np.diff(t))>1e-8)),target_turnover=float(np.abs(np.diff(t)).sum()),missing_attempts=int(miss),estimated_settlements=len(events),unresolved_end=int(((q>0)&~np.isfinite(P[j])).sum()),corr_coverage=float(valid[i-1:j].mean())))
                if kind=='full':daily.append(pd.DataFrame(dict(universe=universe,strategy=name,recovery=recovery,date=days[i:j+1],nav=nv,exposure=xp)))
        pd.DataFrame(rows).to_csv(out/f'{universe}_cohorts.csv',index=False)
        pd.concat(daily,ignore_index=True).to_csv(out/f'{universe}_nav.csv.gz',index=False,compression='gzip')
        print('DONE',universe,name,flush=True)
    return rows

def save_summary(out,rows,days,windows,W):
    df=pd.DataFrame(rows)
    bm=[]
    for kind,h,i,j in windows:
        px=W[i:j+1]
        v=(9999/1.001/px[0])*(1-.002/252)**np.arange(1,len(px)+1)*px*.999-1
        nav=v-.26*np.maximum(0,v-10000)
        bm.append(dict(window=kind,horizon=h,start=str(days[i].date()),end=str(days[j].date()),passive_cagr=metrics(nav,days,i,j)['cagr'],passive_dd=metrics(nav,days,i,j)['max_dd']))
    df=df.merge(pd.DataFrame(bm),on=['window','horizon','start','end'],how='left',validate='many_to_one')
    df['beat']=df.cagr>df.passive_cagr
    df.to_csv(out/'cohorts.csv',index=False)
    df.groupby(['universe','strategy','window','horizon','recovery']).agg(n=('cagr','size'),mean_cagr=('cagr','mean'),median_cagr=('cagr','median'),p10=('cagr',lambda v:v.quantile(.1)),p90=('cagr',lambda v:v.quantile(.9)),mean_dd=('max_dd','mean'),worst_dd=('max_dd','min'),mean_orders_month=('orders_month','mean'),win_rate=('beat','mean'),mean_exposure=('mean_exposure','mean'),mean_signal_changes=('signal_changes','mean'),mean_corr_coverage=('corr_coverage','mean')).reset_index().to_csv(out/'summary.csv',index=False)

def selftest():
    x=np.array([0.,.3,.31,.29,.45,.46,.12,.32,.32,.32,.32,.32,.7,.7,.7,.7,.7])
    h=hysteresis(x);a=asymmetric(x)
    assert h[1]==.3 and h[2]==.3
    assert a[6]<=.12 and a[11]==.32
    for i in range(1,len(x)):
        np.testing.assert_array_equal(h[:i],hysteresis(x[:i]))
        np.testing.assert_array_equal(a[:i],asymmetric(x[:i]))
    rng=np.random.default_rng(42)
    f=rng.normal(.001,.01,100)
    P=np.exp(np.cumsum(np.tile(f[:,None],(1,10)),axis=0))
    rank=np.tile(np.arange(1,11),(100,1)).astype(float);order=np.argsort(rank,axis=1)
    cap,valid,cluster=concentration(P,rank,order)
    assert valid[-1] and cap[-1]==.5 and cluster[-1]==10
    np.testing.assert_array_equal(cap[:80],concentration(P[:80],rank[:80],order[:80])[0])
    P[50:99,0]=np.nan
    assert not concentration(P,rank,order)[1][-1]
    print('PROTECTION_CAUSALITY_AND_CAP_TESTS_OK')
if __name__=='__main__':selftest()
