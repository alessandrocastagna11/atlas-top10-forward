"""Original frozen EUR replay; separate research runner."""
import argparse,sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base
from crisis_regimes import targets
from adaptive_crisis import adaptive,matched_gross

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--panel',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with np.load(a.panel,allow_pickle=False) as z:d={k:z[k] for k in z.files}
    days=pd.DatetimeIndex(d['days']);P=d['P'];raw=d['raw'];W=d['W'];years=days.year.to_numpy()
    start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
    old,breadth,coverage,ma=targets(W,P,d['Atlas100plus200'])
    mom=.5*d['Mom12']+.5*d['Mom6'];rows=[];daily=[]
    windows=[('full','2012-02-01','2025-11-28'),('early','2012-02-01','2016-12-30'),('mid','2017-01-03','2020-12-31'),('recent','2021-01-04','2025-11-28'),('covid','2020-01-02','2020-12-31'),('inflation2022','2022-01-03','2022-12-30')]
    def metrics(v,s,e):
        if not np.isfinite(v).all():return dict(cagr=np.nan,max_dd=np.nan,final=np.nan)
        x=np.r_[10000.,v];dur=(days[e]-days[s]).days/365.25
        return dict(cagr=100*((x[-1]/10000)**(1/dur)-1),max_dd=100*np.min(x/np.maximum.accumulate(x)-1),final=x[-1])
    wanted=('USA100','Atlas100plus100','Atlas100plus200')
    available=[k for k in wanted if k in d]
    missing_universes=[k for k in wanted if k not in d]
    (a.out/'coverage.txt').write_text('Available masks: '+str(available)+'\nUnavailable masks: '+str(missing_universes)+'\n')
    assert 'Atlas100plus200' in available
    for universe in available:
        mask=d[universe]
        score=.5*base.pct(d['H'],mask)+.5*base.pct(mom,mask)
        rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy()
        order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
        def run(ex,s,e):
            return base.kernel(P,raw,rank,order,mask,ex,years,s,e,10,True)
        shadow=np.full(len(days),np.nan)
        nv,xp,oc,*_=run(old['no_filter'],start,end);shadow[start:end+1]=nv
        if universe=='Atlas100plus200':
            assert np.isclose(nv[-1],68686.75567370452,rtol=1e-8) and oc==604,(nv[-1],oc)
        new,diag=adaptive(W,P,order,rank,breadth,shadow)
        all_reg={**old,'original_progressive':base.reg(W),**new}
        pd.DataFrame(dict(date=days,breadth=breadth,breadth_coverage=coverage,**diag,**new)).to_csv(a.out/f'regimes_{universe}.csv.gz',index=False,compression='gzip')
        for label,lo,hi in windows:
            s=days.searchsorted(lo);e=days.searchsorted(hi,side='right')-1
            for key,ex in all_reg.items():
                nv,xp,oc,mw,wo,missing=run(ex,s,e)
                bm=matched_gross(W,xp,s,e)
                rows.append(dict(universe=universe,policy=key,window=label,**metrics(nv,s,e),orders=int(oc),orders_month=oc/(12*((days[e]-days[s]).days/365.25)),exposure_mean=xp.mean(),writeoffs=wo,missing_execution=missing,breadth_valid_fraction=np.isfinite(breadth[s-1:e]).mean(),**{f'matched_gross_{k}':v for k,v in metrics(bm,s,e).items()}))
                if label=='full':
                    daily.append(pd.DataFrame(dict(date=days[s:e+1],universe=universe,policy=key,nav=nv,exposure=xp,matched_gross_nav=bm)))
        pd.DataFrame(rows).to_csv(a.out/'results.csv',index=False)
        pd.concat(daily,ignore_index=True).to_csv(a.out/'full_daily_nav.csv.gz',index=False,compression='gzip')
        print('DONE',universe,flush=True)
    print(pd.DataFrame(rows).query("window=='full'").to_string(index=False),flush=True)

if __name__=='__main__':main()
