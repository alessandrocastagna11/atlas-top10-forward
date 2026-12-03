"""Compare original Atlas universes on the EXACT 1972-run USD/FF protocol.
Uses private frozen Atlas input locally and independently retrieved public FF zip.
Only the overlap period can be compared; no new model fitting/parameter selection.
"""
import argparse,sys,zipfile,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from run_us1972 import market_series, extended_kernel, metric
def main():
 p=argparse.ArgumentParser()
 for k in ('panel','fx-archive','ff-zip','coverage','historical-results','out'):p.add_argument('--'+k,type=Path,required=True)
 p.add_argument('--all-modes',action='store_true')
 a=p.parse_args()
 assert hashlib.sha256(a.ff_zip.read_bytes()).hexdigest()=='96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89'
 sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
 import replay_v2 as base
 from prepare import robust_panel
 from numba import set_num_threads
 set_num_threads(4)
 x=np.load(a.panel,allow_pickle=False);days=pd.DatetimeIndex(x['days'])
 with zipfile.ZipFile(a.fx_archive) as z:
  fx=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('DEXUSEU.csv'))),parse_dates=['observation_date']).set_index('observation_date').DEXUSEU.reindex(days).ffill(limit=5)
 assert np.isfinite(fx).all() and (fx>0).all()
 P=x['P']*fx.to_numpy()[:,None]
 P=np.where(np.isfinite(x['raw']),P,np.nan);valid=np.isfinite(P)
 W=market_series(a.ff_zip).reindex(days).to_numpy(float)
 assert np.isfinite(W).all() and (W>0).all()
 s=days.searchsorted('2012-02-01');e=days.searchsorted('2025-11-28',side='right')-1
 coverage=pd.read_csv(a.coverage,parse_dates=['date']);dates=pd.DatetimeIndex(coverage.date)
 assert days[s-252:e+1].equals(dates[(dates>=days[s-252])&(dates<=days[e])])
 hist=pd.read_csv(a.historical_results)
 windows=[('original_overlap','2012-02-01','2025-11-28')]
 years=days.year.to_numpy()+28;ex=np.ones(len(days));kernel=extended_kernel(base)
 union=x['Atlas100plus200']|x['Global100']|x['USA100']|x['Atlas100plus100']
 rows=[]
 for mode in (('original_fill','strict_observed') if a.all_modes else ('original_fill',)):
  F=pd.DataFrame(P).ffill(limit=5) if mode=='original_fill' else pd.DataFrame(P)
  R=np.diff(np.log(F.to_numpy()),axis=0,prepend=np.nan)
  if mode=='strict_observed':R[1:]=np.where(valid[1:]&valid[:-1],R[1:],np.nan)
  M=(.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1)).to_numpy()
  H,_=robust_panel(R,np.diff(np.log(W),prepend=np.nan),union)
  for uni in ('USA100','Global100','Atlas100plus100','Atlas100plus200'):
   mask=x[uni];h=base.pct(H,mask);m=base.pct(M,mask)
   for wt in ((.3,.5,.7) if a.all_modes else (.5,)):
    score=wt*h+(1-wt)*m
    if mode=='strict_observed':score=np.where(valid,score,np.nan)
    rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy()
    order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
    if (np.isfinite(rank[s-1:e+1]).sum(1)<10).any():raise ValueError('Insufficient rank coverage')
    nav,exp,orders,_,wo,missing=kernel(P,P,rank,order,mask,ex,years,s,e,10,True)
    rows.append(dict(universe=uni,mode=mode,huber_weight=wt,window='original_overlap',start=str(days[s].date()),end=str(days[e].date()),**metric(nav,s,e,days),orders=int(orders),missing_execution_attempts=int(missing),writeoffs=int(wo),exposure_mean=float(exp.mean()),status='EXPLORATORY_UNRECONCILED_EXECUTION' if missing or wo else 'RESEARCH_PROXY_ONLY'))
  print('DONE',mode,flush=True)
 comp=hist[hist.window=='original_overlap'].copy()
 comp.insert(0,'universe',np.where(comp['mode']=='passive_US','passive_US','S&P500_PIT'))
 # Check passive reference exactly against historical row.
 px=W[s:e+1];v=(9999/1.001/px[0])*(1-.002/252)**np.arange(1,len(px)+1)*px*.999-1
 expected=metric(v-.26*np.maximum(0,v-10000),s,e,days)
 ref=comp[comp['mode']=='passive_US'].iloc[0]
 for k,val in expected.items():assert abs(val-ref[k])<1e-7
 a.out.mkdir(parents=True,exist_ok=True)
 df=pd.concat([pd.DataFrame(rows),comp],ignore_index=True);df.to_csv(a.out/'uniform_overlap.csv',index=False);print(df.round(4).to_string(index=False),flush=True)
if __name__=='__main__':main()
