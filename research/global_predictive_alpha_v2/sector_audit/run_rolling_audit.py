"""Rolling start-date sector audit. Uses the same sector kernel and frozen inputs as the full-period study."""
import argparse, pathlib, numpy as np, pandas as pd, zipfile
from numba import njit, prange
from run_sector_audit import build_kernel, base

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=pathlib.Path,required=True)
    p.add_argument('--usa',type=pathlib.Path,required=True)
    p.add_argument('--global-archive',type=pathlib.Path,required=True)
    p.add_argument('--out',type=pathlib.Path,required=True)
    p.add_argument('--reference-nav',type=pathlib.Path)
    p.add_argument('--frequency',default='MS',choices=['MS','W-MON','B'])
    a=p.parse_args()
    kernel=build_kernel()
    with zipfile.ZipFile(a.usa) as z:us=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('sector_mapping.csv'))))
    with zipfile.ZipFile(a.global_archive) as z:gl=pd.read_csv(z.open('global_top200_annual_pit.csv'))
    secnames=['Energy','Basic Materials','Industrials','Consumer Cyclical','Consumer Defensive','Healthcare','Financial Services','Technology','Communication Services','Utilities','Real Estate'];code={s:i for i,s in enumerate(secnames)};usc={r.ticker:code[secnames[int(r.gsector)//5-2]] for r in us.itertuples()};gc={'G::'+r.issuer_key:code[r.marketcap_text] for r in gl.itertuples()}
    x=np.load(a.seed,allow_pickle=False);days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1);score=.5*base.pct(x['H'],mask)+.5*base.pct(M.to_numpy(),mask);rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1);sector=np.array([{**usc,**gc}[c] for c in x['cols']],np.int64);years=days.year.to_numpy();ex=np.ones(len(days));print('mapping',len(sector),np.bincount(sector),flush=True)
    start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
    original=base.kernel(P,raw,rank,order,mask,ex,years,start,end,10,True)
    check=kernel(P,raw,rank,order,mask,ex,years,start,end,10,True,sector=sector,max_names=10,cap=1.)
    assert np.max(np.abs(original[0]-check[0]))<1e-7 and original[2]==check[2]==604 and abs(check[0][-1]-68686.75567370452)<1e-7
    if a.reference_nav:
        reference=pd.read_csv(a.reference_nav)
        assert np.max(np.abs(check[0]-reference.V2_free.to_numpy()))<1e-7
    print('baseline verified',len(check[0]),flush=True)
    configs=[('baseline',10,1.),('max5_names',5,1.),('max4_names',4,1.),('max3_names',3,1.),('max3_weight30',3,.3)]
    windows=[]
    starts=sorted(set(days.searchsorted(pd.date_range(days[start],days[end],freq=a.frequency))))
    for h in (1,3,5):
        for s in starts:
            if s>end:continue
            target=days[s]+pd.DateOffset(years=h)
            if target>days[end]:continue
            e=days.searchsorted(target,side='right')-1;windows.append((h,s,e))
    for s in starts:
        if s<=end and days[s]+pd.DateOffset(years=5)<=days[end]:windows.append((0,s,end))
    ss=np.array([v[1] for v in windows],np.int64);ee=np.array([v[2] for v in windows],np.int64)
    print('windows',pd.Series([v[0] for v in windows]).value_counts().to_dict(),flush=True)
    @njit(parallel=True)
    def batch(m,c):
        result=np.empty((len(ss),8))
        for k in prange(len(ss)):
            nav,w,o,mw,wo,missing,secmax,hhi,viol=kernel(P,raw,rank,order,mask,ex,years,ss[k],ee[k],10,True,sector=sector,max_names=m,cap=c)
            peak=10000.;dd=0.
            for value in nav:peak=max(peak,value);dd=min(dd,value/peak-1.)
            result[k,0]=nav[-1];result[k,1]=dd*100;result[k,2]=o;result[k,3]=secmax.mean()*100;result[k,4]=secmax.max()*100;result[k,5]=w.mean()*100;result[k,6]=wo;result[k,7]=missing
        return result
    rows=[]
    for name,m,c in configs:
        result=batch(m,c)
        for (h,s,e),r in zip(windows,result):
            dur=(days[e]-days[s]).days/365.25
            rows.append(dict(config=name,horizon=h,start=str(days[s].date()),end=str(days[e].date()),cagr=100*((r[0]/10000)**(1/dur)-1),dd=r[1],orders=int(r[2]),orders_month=r[2]/(12*dur),avg_top_sector=r[3],max_sector=r[4],exposure=r[5],writeoffs=int(r[6]),missing_execution=int(r[7]),final=r[0]))
        a.out.mkdir(parents=True,exist_ok=True);pd.DataFrame(rows).to_csv(a.out/'rolling_results.csv',index=False);print('DONE',name,flush=True)
    df=pd.DataFrame(rows);b=df[df.config=='baseline'];j=df.merge(b,on=['horizon','start','end'],suffixes=('','_base'));j['delta_cagr']=j.cagr-j.cagr_base;j['delta_dd']=j.dd-j.dd_base
    def summarize(g):
        return pd.Series(dict(windows=len(g),median_cagr=g.cagr.median(),median_dd=g.dd.median(),worst_dd=g.dd.min(),median_delta_cagr=g.delta_cagr.median(),p10_delta_cagr=g.delta_cagr.quantile(.1),p90_delta_cagr=g.delta_cagr.quantile(.9),cagr_win_pct=100*(g.delta_cagr>1e-8).mean(),dd_win_pct=100*(g.delta_dd>1e-8).mean(),both_win_pct=100*((g.delta_cagr>1e-8)&(g.delta_dd>1e-8)).mean(),median_delta_dd=g.delta_dd.median(),median_orders_month=g.orders_month.median(),median_max_sector=g.max_sector.median()))
    summ=j.groupby(['horizon','config']).apply(summarize,include_groups=False);summ.to_csv(a.out/'summary.csv');print(summ.round(3).to_string(),flush=True)

if __name__=='__main__':main()
