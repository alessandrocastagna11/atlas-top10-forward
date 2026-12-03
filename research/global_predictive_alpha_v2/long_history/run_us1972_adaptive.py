"""1972 US-only historical capitalization-filter comparison. Original Alpha V2 signal, daily close replay.
No market data shipped with the repository. No live/PAPER changes.
"""
import argparse, gc, hashlib, inspect, io, json, re, sys, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from security_cap_universe import build_security_masks
from last_quote_execution import last_quote_kernel
from crisis_regimes import targets
from adaptive_crisis import adaptive, matched_gross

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
    manifest['execution_policy']='same last quote kernel; 100% recovery baseline and 80% stress, parent-index exit plus 21 missing sessions; no claim of actual proceeds';save()
    ledger=[]
    daily=[]
    # 1972 maps to tax bucket 2000. Only relative year and four-year
    # expiration matter; array enlarged to 100. No negative indexing.
    years=days.year.to_numpy()+28
    regimes,breadth,breadth_coverage,ma=targets(W,P,mask)
    if np.isfinite(breadth[s-1:]).mean()<.95:raise ValueError('Insufficient breadth coverage')
    pd.DataFrame(dict(date=days,market=W,ma200=ma,breadth=breadth,breadth_coverage=breadth_coverage,**regimes)).to_csv(a.out/'regime_daily.csv.gz',index=False,compression='gzip')
    manifest['regimes']={'no_filter':'100%','sma200_half':'50% below 200-session market SMA','sma200_cash':'0% below SMA','breadth_half':'50% if <50% parent members above own SMA200','dual_half':'multiply two half-risk signals'};manifest['breadth_valid_fraction']=float(np.isfinite(breadth[s-1:]).mean());save()
    mr=np.diff(np.log(W),prepend=np.nan)
    rows=[]
    for mode in ('original_fill',):
        F=pd.DataFrame(P).ffill(limit=5) if mode=='original_fill' else pd.DataFrame(P)
        R=np.diff(np.log(F.to_numpy()),axis=0,prepend=np.nan)
        if mode=='strict_observed':
            R[1:]=np.where(valid[1:]&valid[:-1],R[1:],np.nan)
        M=(.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1)).to_numpy()
        H,A=robust_panel(R,mr,mask)
        del R,A,F;gc.collect()
        for universe,roster in [('SP500_full',mask),('SP500_top100_security_cap_PROXY',m100),('SP500_top200_security_cap_PROXY',m200)]:
            wt=.5
            hr=base.pct(H,roster);mp=base.pct(M,roster)
            score=wt*hr+(1-wt)*mp
            del hr,mp
            if mode=='strict_observed':score=np.where(valid,score,np.nan)
            rank=pd.DataFrame(np.where(roster,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy()
            order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1);del score
            if (np.isfinite(rank[s-1:-1]).sum(1)<10).any():
                manifest['status']='BLOCKED_RANK_COVERAGE';save();raise SystemExit('Insufficient scores')
            # The shadow runs continuously; reset windows inherit only
            # signals already observable at their start. Match recovery stress.
            adaptive_by_recovery={}
            for rec in (1.,.8,.5):
                shadow_run=revised(P,P,rank,order,roster,regimes['no_filter'],years,s,len(days)-1,10,True,full_member=mask,recovery=rec)
                shadow=np.full(len(days),np.nan);shadow[s:]=shadow_run[0]
                ex_new,diag=adaptive(W,P,order,rank,breadth,shadow)
                adaptive_by_recovery[rec]={**regimes,**ex_new}
                pd.DataFrame(dict(date=days,**diag,**ex_new)).to_csv(a.out/f'adaptive_{universe}_{rec}.csv.gz',index=False,compression='gzip')
            for label,lo,hi in WINDOWS:
                i=days.searchsorted(lo);j=days.searchsorted(hi,side='right')-1
                for recovery in ((1.,.8,.5) if label=='full' else (1.,)):
                    for regime,ex in adaptive_by_recovery[recovery].items():
                        nv,xp,oc,_,wo,miss,events,qty,basis,last,lastday,stale=revised(P,P,rank,order,roster,ex,years,i,j,10,True,full_member=mask,recovery=recovery)
                        assert wo==0
                        unresolved=int(((qty>0)&~valid[j]).sum())
                        v=np.r_[10000.,nv]
                        dd=v/np.maximum.accumulate(v)-1
                        trough=int(np.argmin(dd));peak=int(np.argmax(v[:trough+1]))
                        rows.append(dict(policy=regime,recovery=recovery,universe=universe,mode=mode,huber_weight=wt,window=label,start=str(days[i].date()),end=str(days[j].date()),**metric(nv,i,j,days),orders=int(oc),missing_execution_attempts=int(miss),writeoffs=int(wo),estimated_settlements=len(events),unresolved_end=unresolved,exposure_mean=float(xp.mean()),target_mean=float(ex[i-1:j].mean()),dd_peak=str(days[i+max(0,peak-1)].date()),dd_trough=str(days[i+max(0,trough-1)].date()),status='APPROXIMATE_TERMINAL_SETTLEMENT_NOT_CERTIFIED'))
                        bm=matched_gross(W,xp,i,j)
                        rows[-1]['orders_month']=int(oc)/(12*((days[j]-days[i]).days/365.25))
                        rows[-1].update({f'matched_gross_{k}':v for k,v in metric(bm,i,j,days).items()})
                        if label=='full':
                            daily.append(pd.DataFrame(dict(policy=regime,recovery=recovery,universe=universe,date=days[i:j+1],nav=nv,exposure=xp,matched_gross_nav=bm)))
                            for ev in events:
                                d,k,prev=map(int,ev[:3])
                                ledger.append(dict(policy=regime,recovery=recovery,universe=universe,ticker=names[k],settlement_date=str(days[d].date()),last_observed=str(days[prev].date()),net_proceeds=float(ev[7]),tax=float(ev[8])))
            del rank,order;gc.collect()
            pd.DataFrame(ledger).to_csv(a.out/'estimated_settlement_ledger.csv',index=False)
            pd.concat(daily,ignore_index=True).to_csv(a.out/'full_daily_nav.csv.gz',index=False,compression='gzip')
            pd.DataFrame(rows).to_csv(a.out/'results_diagnostic.csv',index=False)
            print('DONE',mode,universe,wt,flush=True)
        del H,M;gc.collect()
    for label,lo,hi in WINDOWS:
        i=days.searchsorted(lo);j=days.searchsorted(hi,side='right')-1
        px=W[i:j+1]
        v=(9999/1.001/px[0])*(1-.002/252)**np.arange(1,len(px)+1)*px*.999-1
        passive=v-.26*np.maximum(0,v-10000)
        rows.append(dict(policy='passive',recovery=1.,universe='passive_US',mode='passive_US',huber_weight=np.nan,window=label,start=str(days[i].date()),end=str(days[j].date()),**metric(passive,i,j,days),orders=2,missing_execution_attempts=0,writeoffs=0,exposure_mean=1.,status='RESEARCH_PROXY_ONLY'))
    pd.DataFrame(rows).to_csv(a.out/'results_diagnostic.csv',index=False)
    expected={'SP500_full':(11.594960,-66.275825),'SP500_top100_security_cap_PROXY':(10.344276,-58.480967),'SP500_top200_security_cap_PROXY':(10.509394,-63.992801)}
    for row in rows:
        if row['policy']=='no_filter' and row['window']=='full' and row['recovery']==1.:
            assert np.allclose([row['cagr'],row['max_dd']],expected[row['universe']],atol=2e-5,rtol=0),row
    manifest['adaptive']='V1-V5 fixed thresholds; V4 continuous shadow; V5 top-ten candidate correlation, not executed holdings; gross frictionless exposure matched control; 50/80/100 recovery'
    manifest['status']='COMPLETED_ADAPTIVE_DIAGNOSTIC_NOT_CERTIFIED';manifest['rows']=len(rows);save()
if __name__=='__main__':main()
