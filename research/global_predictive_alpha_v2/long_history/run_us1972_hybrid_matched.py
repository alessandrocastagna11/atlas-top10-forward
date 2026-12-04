"""1972 US-only historical capitalization-filter comparison. Original Alpha V2 signal, daily close replay.
No market data shipped with the repository. No live/PAPER changes.
"""
import argparse, gc, hashlib, inspect, io, json, re, sys, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from security_cap_universe import build_security_masks
from hybrid_calendar_execution import last_quote_kernel
from hybrid_1972_factors import confidence_parts, confidence_regime, rank_confidence, ranking_diagnostics

EXPECTED = {
    'prices.parquet':'d078a56d7b1c36ebe5119023adc65dbce778eabf29304529607d8be417e6b395',
    'membership_intervals.parquet':'c6397dfba383aa5eee97caaf6bed2f4a84d6f94224c1988915651086fbe8dd9a',
    'recycled_tickers.csv':'58cf35bc54c5c7d93c5ea60039965bc4293cf8fdfb29bedef0b8aac369c16375',
    'verification_report.txt':'9b61a8b72f5cf2f9b283f6ce55770335d604972e9a813a14e01641c03828fce2',
}
WINDOWS = [
    ('full','1972-01-03','2024-12-31'),
    ('stagflation','1972-01-03','1981-12-31'),
    ('disinflation','1982-01-04','1999-12-31'),
    ('1987','1987-01-02','1988-12-30'),
    ('dotcom','2000-01-03','2002-12-31'),
    ('pre_GFC','2003-01-02','2007-12-31'),
    ('GFC','2008-01-02','2011-12-30'),
    ('original_overlap','2012-02-01','2024-12-31'),
    ('oil_crisis','1973-01-03','1974-12-31'),
    ('covid','2020-01-02','2020-12-31'),
    ('inflation2022','2022-01-03','2022-12-30'),
]
def hashfile(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(2**20),b''): h.update(chunk)
    return h.hexdigest()

def market_series(path):
    with zipfile.ZipFile(path) as z:
        data=z.read(z.namelist()[0]).decode('latin1')
    lines=[x for x in data.splitlines() if re.match(r'^\s*\d{8},',x)]
    ff=pd.read_csv(io.StringIO('\n'.join(lines)),header=None,names=['date','Mkt-RF','SMB','HML','RF'])
    ff.index=pd.to_datetime(ff.date.astype(str),format='%Y%m%d')
    r=(ff['Mkt-RF']+ff['RF'])/100.
    assert r.index.is_unique and r.index.is_monotonic_increasing and np.isfinite(r).all() and (r>-.95).all()
    return (1+r).cumprod()

def extended_kernel(base):
    src=inspect.getsource(base.kernel)
    assert src.count('loss=np.zeros(40)')==1
    src=src.replace('loss=np.zeros(40)','loss=np.zeros(100)').replace('def kernel(','def extended_kernel(')
    ns=dict(base.__dict__)
    # The original kernel returns no missing-execution flag on a <=fee sale.
    # Flag that case for this research audit without imputing proceeds.
    sell=inspect.getsource(base.sell_num)
    assert sell.count('if net<=0:return cash,0,0')==1
    exec(sell.replace('if net<=0:return cash,0,0','if net<=0:return cash,0,1'),ns)
    exec(src,ns)
    return ns['extended_kernel']

def metric(nav,s,e,days):
    v=np.r_[10000.,nav];dur=(days[e]-days[s]).days/365.25
    return dict(cagr=100*((v[-1]/10000)**(1/dur)-1),max_dd=100*np.min(v/np.maximum.accumulate(v)-1),final=v[-1])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--data',required=True,type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--preflight-only',action='store_true')
    ap.add_argument('--cap-csv',required=True,type=Path)
    ap.add_argument('--weekly-stride',type=int,default=13)
    ap.add_argument('--universe',choices=('all','top100','top200','full'),default='all')
    ap.add_argument('--smoke-only',action='store_true')
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    manifest={'status':'PREFLIGHT','snapshot':'snapshot-2026-12','currency':'USD nominal research account','benchmark':'Fama-French US market total return, not original global blend or historical SPY','calendar':'Fama-French US daily calendar','inputs':{},'limitations':['Different vintage and universe from original Alpha V2 and prior 1972 run','Same S&P source, nested Top100/200 securities by cap among mapped observations; NOT consolidated company cap or certified PIT; missing observations may change ranks','Hypothetical frozen fees, tax and stamp duty, not historic tax law; no FX','No sector or global-sleeve factor because unavailable on consistent historical basis','Estimated terminal recovery is not actual merger settlement; recovery may be lower, higher, delayed, or zero; no verified terminal-event ledger','Overlapping windows not independent OOS']}
    def save(): (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    manifest['cap_rule']='security-level market cap on previous month-end; retrospective label mapping; missing PERMCO and share availability dates; proxy only'
    save()
    if not a.cap_csv.is_file():
        manifest['status']='BLOCKED_CAP_DATA';save();raise SystemExit('Missing authorized historical capitalization CSV')
    manifest['inputs']['capitalization_csv']=hashfile(a.cap_csv);save()
    if manifest['inputs']['capitalization_csv']!='139c069bd2b29f8ebab6e2ef0acf939d5fdbaf13174e7394175766adea026d25':raise ValueError('Capitalization input differs from previous audit')
    for name,want in EXPECTED.items():
        got=hashfile(a.data/name);manifest['inputs'][name]=got
        if got!=want:
            manifest['status']='BLOCKED_HASH';save();raise ValueError(name+' hash mismatch')
    manifest['inputs']['ff_daily.zip']=hashfile(a.data/'ff_daily.zip');save()
    if manifest['inputs']['ff_daily.zip']!='96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89':
        manifest['status']='BLOCKED_BENCHMARK_HASH';save();raise ValueError('Benchmark differs from matched original audit')
    w=market_series(a.data/'ff_daily.zip')
    days=w.loc['1970-01-02':'2024-12-31'].index
    if len(days)==0 or days[-1]!=pd.Timestamp('2024-12-31'):
        manifest['status']='BLOCKED_CALENDAR';save();raise ValueError('incomplete independent calendar')
    W=w.loc[days].to_numpy(float)
    m=pd.read_parquet(a.data/'membership_intervals.parquet')
    m['ticker']=m.ticker.astype(str)
    for col in ('start','end'):m[col]=pd.to_datetime(m[col]).dt.normalize()
    if m.start.isna().any() or (m.end.notna()&(m.end<=m.start)).any():raise ValueError('invalid membership interval')
    m=m[(m.start<=days[-1])&(m.end.isna()|(m.end>days[0]))]
    names=sorted(m.ticker.unique());ix={t:i for i,t in enumerate(names)}
    events=np.zeros((len(days)+1,len(names)),np.int16)
    for r in m.itertuples(index=False):
        lo=days.searchsorted(r.start);hi=len(days) if pd.isna(r.end) else days.searchsorted(r.end)
        if lo<hi:events[lo,ix[r.ticker]]+=1;events[hi,ix[r.ticker]]-=1
    counts=np.cumsum(events[:-1],axis=0,dtype=np.int16)
    if (counts>1).any() or (counts<0).any():raise ValueError('overlapping membership intervals')
    mask=counts>0;del counts,events
    recycled=set(pd.read_csv(a.data/'recycled_tickers.csv').ticker.astype(str))
    p=pd.read_parquet(a.data/'prices.parquet',columns=['date','ticker','close','adj_close','source'])
    p['date']=pd.to_datetime(p.date).dt.normalize();p['ticker']=p.ticker.astype(str)
    p=p[p.ticker.isin(names)&p.date.isin(days)].copy()
    if p.duplicated(['date','ticker']).any():raise ValueError('duplicate price rows')
    observed=(p.close>0)&(p.adj_close>0)&np.isfinite(p.adj_close)&p.source.notna()&~p.source.astype(str).str.contains('carried|placeholder',case=False,regex=True)&~p.ticker.isin(recycled)
    p['px']=p.adj_close.where(observed)
    P=p.pivot(index='date',columns='ticker',values='px').reindex(index=days,columns=names).to_numpy(float)
    rawP=p.assign(raw=p.close.where(observed)).pivot(index='date',columns='ticker',values='raw').reindex(index=days,columns=names).to_numpy(np.float32)
    del p,observed;gc.collect()
    valid=np.isfinite(P);members=mask.sum(1)
    observed_n=(mask&valid).sum(1)
    fraction=np.divide(observed_n,members,out=np.zeros(len(days)),where=members>0)
    coverage=pd.DataFrame({'members':members,'observed':observed_n,'fraction':fraction},index=days)
    coverage.index.name='date'
    coverage.to_csv(a.out/'coverage_daily.csv')
    coverage.groupby(coverage.index.year).agg(sessions=('members','size'),members_min=('members','min'),mean=('fraction','mean'),minimum=('fraction','min')).to_csv(a.out/'coverage_annual.csv')
    s=days.searchsorted('1972-01-03')
    manifest.update({'sessions':len(days),'unique_labels':len(names),'quarantined_labels':len(set(names)&recycled),'mean_coverage':float(fraction[s-1:].mean()),'min_coverage':float(fraction[s-1:].min())})
    if s<253 or (members[s-1:]<450).any() or fraction[s-1:].min()<.95 or fraction[s-1:].mean()<.99:
        manifest['status']='BLOCKED_COVERAGE';save();raise SystemExit('Coverage gate failed; no historical metrics')
    manifest['status']='DATA_GATE_PASSED';save()
    print('DATA GATE',manifest['sessions'],manifest['unique_labels'],manifest['mean_coverage'],manifest['min_coverage'],flush=True)
    try:
        caps=pd.read_csv(a.cap_csv,dtype={'ticker':str})
        m100,m200,cap_audit=build_security_masks(days,names,mask,caps,'1972-01-03','2024-12-31')
    except (ValueError,KeyError) as err:
        manifest['status']='BLOCKED_CAP_DATA';manifest['cap_error']=str(err);save();raise
    cap_audit.to_csv(a.out/'cap_coverage_monthly.csv',index=False)
    manifest.update(cap_snapshots=len(cap_audit),min_cap_coverage=float(cap_audit.coverage.min()),mean_cap_coverage=float(cap_audit.coverage.mean()))
    if cap_audit.coverage.min()<.95 or cap_audit.coverage.mean()<.99:
        manifest['status']='BLOCKED_SECURITY_CAP_COVERAGE';save();raise SystemExit('Security cap coverage below exploratory gate')
    manifest['status']='SECURITY_CAP_PROXY_GATE_PASSED';save()
    if a.preflight_only:return
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
    import replay_v2 as base
    from prepare import robust_panel
    from numba import set_num_threads
    set_num_threads(4)
    kernel=extended_kernel(base)
    revised=last_quote_kernel(base)
    manifest['execution_policy']='shared Alpha V2 accounting and next observed close; 100/80% estimated terminal settlement; same rule for all arms; calendar control gates ordinary changes only';save()

    if a.weekly_stride<1:raise ValueError('invalid stride')
    years=days.year.to_numpy()+28
    ordinals=days.to_numpy(dtype='datetime64[D]').astype(np.int64)
    ex=confidence_regime(P,W,mask,days)
    np.savez_compressed(a.out/'risk_proxy.npz',days=days.to_numpy(),exposure_target=ex)
    F=pd.DataFrame(P).ffill(limit=5)
    R=np.diff(np.log(F.to_numpy()),axis=0,prepend=np.nan)
    mr=np.diff(np.log(W),prepend=np.nan)
    M=(.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1)).to_numpy()
    H,_=robust_panel(R,mr,mask)
    del F,R;gc.collect()
    parts=confidence_parts(P,rawP,W)
    # First actual market session of each ISO week, sampled deterministically.
    weekly=np.flatnonzero(~days.to_period('W-FRI').duplicated())
    weekly=weekly[weekly>=s]
    sampled=weekly[::a.weekly_stride]
    windows=[('full','full',s,len(days)-1)]
    for h in (1,3,5,10):
        for i in sampled:
            end=days[i]+pd.DateOffset(years=h)
            if end<=days[-1]:
                j=days.searchsorted(end,side='right')-1
                if j>i:windows.append(('cohort',str(h),i,j))
    # Extra weekly entries in fixed crisis/modern years, with actual reset.
    for y in (1972,1987,1999,2007,2016,2021):
        for i in weekly[days[weekly].year==y]:
            end=days[i]+pd.DateOffset(years=3)
            if end<=days[-1] and i not in sampled:
                windows.append(('stress_weekly','3',i,days.searchsorted(end,side='right')-1))
    if a.smoke_only:windows=[('full','full',s,len(days)-1),('cohort','1',s,days.searchsorted(days[s]+pd.DateOffset(years=1),side='right')-1)]
    manifest.update({'status':'RUNNING','weekly_stride':a.weekly_stride,'windows':len(windows),'method':'rank comparisons on common execution kernel, not original Confidence70 engine; C70 reconstructed price-only path score and regime; blend = equal percentiles; calendar arm = fixed 25 trading-session ordinary review, not exact original calendar; no cash yield; 35 calendar days in all matched arms except original Alpha reference','rank_diagnostics':'5/20/60 sessions from next close, finite endpoints only, complete cases; rank not same as realised portfolio','settlement_stress':'80% and 100% for full account; 100% for reset cohorts','all_cohorts_reset':True})
    save()
    rows=[];daily=[];quality=[];ones=np.ones(len(days))
    for key,universe,roster in [('top100','SP500_top100_security_cap_PROXY',m100),('top200','SP500_top200_security_cap_PROXY',m200),('full','SP500_full',mask)]:
        if a.universe not in ('all',key):continue
        ar=.5*base.pct(H,roster)+.5*base.pct(M,roster)
        cr,screen=rank_confidence(parts,roster)
        common=roster&np.isfinite(ar)&np.isfinite(cr)
        apct=base.pct(ar,common);cpct=base.pct(cr,common)
        blend=.5*apct+.5*cpct
        quality.extend(ranking_diagnostics({'Alpha':apct,'Confidence_price_proxy':cpct,'Blend':blend},common,P,days,s,universe))
        pd.DataFrame(quality).to_csv(a.out/'rank_diagnostics.csv',index=False)
        arms=[('Alpha_original_reference',ar,ones,1,0),('Alpha_matched',ar,ones,1,35),('Confidence_rank_matched',cr,ones,1,35),('Blend_rank_matched',blend,ones,1,35),('Alpha_C70risk',ar,ex,1,35),('Confidence_event_C70risk',cr,ex,1,35),('Confidence_calendar_C70risk',cr,ex,25,35),('Blend_C70risk',blend,ex,1,35)]
        # For matched rank arms restrict ranking to identical finite support;
        # membership itself stays the same, avoiding forced sale on transient score gaps.
        for tag,sc,target,review,hold in arms:
            use=roster if tag=='Alpha_original_reference' else common
            rank=pd.DataFrame(np.where(use,sc,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy(np.float32)
            order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1).astype(np.int32)
            for typ,h,i,j in windows:
                for recovery in ((1.,.8) if typ=='full' else (1.,)):
                    nv,xp,oc,_,wo,miss,events,qty,basis,last,lastday,stale=revised(P,rawP,rank,order,roster,target,years,i,j,10,True,full_member=mask,recovery=recovery,review_every=review,dayord=ordinals,hold_calendar=hold)
                    assert wo==0 and np.isfinite(nv).all()
                    if tag=='Alpha_original_reference' and typ=='full' and recovery==1.:
                        reference={'top100':(10.3443,-58.4810),'top200':(10.5094,-63.9928),'full':(11.5950,-66.2758)}[key]
                        metrics=metric(nv,i,j,days)
                        if not np.allclose([metrics['cagr'],metrics['max_dd']],reference,atol=.0002,rtol=0):raise RuntimeError('Alpha baseline parity failed: '+str(metrics))
                    rows.append(dict(universe=universe,strategy=tag,window=typ,horizon=h,start=str(days[i].date()),end=str(days[j].date()),recovery=recovery,**metric(nv,i,j,days),orders=int(oc),exposure_mean=float(xp.mean()),missing_execution_attempts=int(miss),estimated_settlements=len(events),unresolved_end=int(((qty>0)&~valid[j]).sum())))
                    if typ=='full':daily.append(pd.DataFrame(dict(universe=universe,strategy=tag,recovery=recovery,date=days[i:j+1],nav=nv,exposure=xp)))
            pd.DataFrame(rows).to_csv(a.out/'cohorts.csv',index=False)
            pd.concat(daily,ignore_index=True).to_csv(a.out/'full_daily_nav.csv.gz',index=False,compression='gzip')
            print('DONE',universe,tag,flush=True)
            del rank,order;gc.collect()
        # Equal initial capital in two independent accounts, common ranking support,
        # no transfer/rebalancing between sleeves. Fixed fees charged on each sleeve.
        rA=pd.DataFrame(np.where(common,ar,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy(np.float32)
        rC=pd.DataFrame(np.where(common,cr,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy(np.float32)
        oA=np.argsort(np.where(np.isfinite(rA),rA,np.inf),axis=1).astype(np.int32)
        oC=np.argsort(np.where(np.isfinite(rC),rC,np.inf),axis=1).astype(np.int32)
        for typ,h,i,j in windows:
            for recovery in ((1.,.8) if typ=='full' else (1.,)):
                ax=revised(P,rawP,rA,oA,roster,ones,years,i,j,10,True,initial=5000.,full_member=mask,recovery=recovery,review_every=1,dayord=ordinals,hold_calendar=35)
                cx=revised(P,rawP,rC,oC,roster,ex,years,i,j,10,True,initial=5000.,full_member=mask,recovery=recovery,review_every=1,dayord=ordinals,hold_calendar=35)
                nv=ax[0]+cx[0];xp=(ax[0]*ax[1]+cx[0]*cx[1])/nv
                rows.append(dict(universe=universe,strategy='Two_sleeves_50_50',window=typ,horizon=h,start=str(days[i].date()),end=str(days[j].date()),recovery=recovery,**metric(nv,i,j,days),orders=int(ax[2]+cx[2]),exposure_mean=float(xp.mean()),missing_execution_attempts=int(ax[5]+cx[5]),estimated_settlements=len(ax[6])+len(cx[6]),unresolved_end=int(((ax[7]>0)&~valid[j]).sum()+((cx[7]>0)&~valid[j]).sum())))
                if typ=='full':daily.append(pd.DataFrame(dict(universe=universe,strategy='Two_sleeves_50_50',recovery=recovery,date=days[i:j+1],nav=nv,exposure=xp)))
        pd.DataFrame(rows).to_csv(a.out/'cohorts.csv',index=False)
        pd.concat(daily,ignore_index=True).to_csv(a.out/'full_daily_nav.csv.gz',index=False,compression='gzip')
        del ar,cr,screen,common,apct,cpct,blend,arms,rA,rC,oA,oC;gc.collect()
    # Passive on precisely the same entry/exit windows and common accounting.
    for typ,h,i,j in windows:
        px=W[i:j+1]
        v=(9999/1.001/px[0])*(1-.002/252)**np.arange(1,len(px)+1)*px*.999-1
        nav=v-.26*np.maximum(0,v-10000)
        rows.append(dict(universe='passive',strategy='passive',window=typ,horizon=h,start=str(days[i].date()),end=str(days[j].date()),recovery=1.,**metric(nav,i,j,days),orders=2,exposure_mean=1.,missing_execution_attempts=0,estimated_settlements=0,unresolved_end=0))
    df=pd.DataFrame(rows);df.to_csv(a.out/'cohorts.csv',index=False)
    # Aggregate reset cohort results, keeping ordinary and stress samples separate.
    q=df[df.window!='full'].merge(df[df.strategy=='passive'][['window','horizon','start','end','cagr']].rename(columns={'cagr':'passive_cagr'}),on=['window','horizon','start','end'],how='left')
    q['beat']=q.cagr>q.passive_cagr
    q.groupby(['universe','strategy','window','horizon']).agg(n=('cagr','size'),mean_cagr=('cagr','mean'),median_cagr=('cagr','median'),p10=('cagr',lambda v:v.quantile(.1)),p90=('cagr',lambda v:v.quantile(.9)),mean_dd=('max_dd','mean'),worst_dd=('max_dd','min'),mean_orders=('orders','mean'),win_rate=('beat','mean')).reset_index().to_csv(a.out/'summary.csv',index=False)
    manifest['status']='COMPLETED_MATCHED_RANK_PROXY_NOT_CERTIFIED';manifest['rows']=len(rows);save()
if __name__=='__main__':main()
