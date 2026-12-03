"""Adaptive sector admission audit. Preserves recovered baseline execution."""
import argparse, sys, pathlib, numpy as np, pandas as pd, zipfile
from numba import njit, prange

def build_kernel(base):
 src=pathlib.Path(base.__file__).read_text();fn=src[src.index('@njit\ndef kernel'):src.index('\ndef pct')]
 fn=fn.replace('def kernel(','def capped_kernel(').replace('initial=10000.):','initial=10000.,sector=np.zeros(1,np.int64),limits=np.zeros((1,11),np.int64),cap=1.,trim_band=.05):').replace('maxw=0.','maxw=0.;secmax=nav.copy()')
 fn=fn.replace('  if target>0:\n   for j in range(k):','  if target>0:\n   if cap<1.:\n    for sec in range(11):\n     for _ in range(n):\n      eq=np.sum(q*last);gross=cash+eq;sv=np.sum(np.where(sector==sec,q*last,0.))\n      if sv<=(cap+trim_band)*gross:break\n      vals=np.where((sector==sec)&obs,q*last,0.);j=np.argmax(vals);v=min(vals[j],sv-cap*gross)\n      if v<100:break\n      cash,o,m=sell_num(j,v/last[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m\n      if o==0:break\n   for j in range(k):',1)
 fn=fn.replace('   for j in order[d,:n]:\n    if held>=n:break\n    if not np.isfinite(rank[d,j]) or q[j]>0 or not obs[j]:continue','   considered=0\n   for j in order[d]:\n    if held>=n or considered>=n:break\n    if not np.isfinite(rank[d,j]):break\n    if q[j]<=0 and np.sum((sector==sector[j])&(q>0))>=limits[d,sector[j]]:continue\n    if q[j]<=0 and cap<1. and np.sum(np.where(sector==sector[j],q*last,0.))>=cap*(cash+np.sum(q*last))-100:continue\n    considered+=1\n    if q[j]>0 or not obs[j]:continue')
 fn=fn.replace('    if spend<100:continue','    if cap<1.:spend=min(spend,max(0.,cap*gross-np.sum(np.where(sector==sector[j],q*last,0.))))\n    if spend<100:continue')
 fn=fn.replace('  nav[i-s]=net','  nav[i-s]=net\n  secval=np.zeros(11)\n  for j in range(k):secval[sector[j]]+=q[j]*last[j]\n  secmax[i-s]=np.max(secval)/gross').replace('return nav,exps,orders,maxw,writeoffs,missing','return nav,exps,orders,maxw,writeoffs,missing,secmax')
 assert 'limits[d,sector[j]]' in fn
 ns=dict(base.__dict__);exec(fn,ns);return ns['capped_kernel']

@njit(parallel=True)
def sector_corr(P,valid,order,rank,sector,lb):
 R=np.full(P.shape,np.nan)
 for i in prange(1,len(P)):
  for j in range(P.shape[1]):
   if valid[i,j] and valid[i-1,j] and P[i,j]>0 and P[i-1,j]>0:R[i,j]=np.log(P[i,j]/P[i-1,j])
 out=np.full((len(P),11),np.nan)
 for d in prange(lb,len(P)):
  top=np.full((11,5),-1,np.int64);cnt=np.zeros(11,np.int64)
  for j in order[d]:
   if not np.isfinite(rank[d,j]):break
   sec=sector[j]
   if cnt[sec]<5:top[sec,cnt[sec]]=j;cnt[sec]+=1
  for sec in range(11):
   if cnt[sec]<3:continue
   vals=np.empty(10);n=0
   for a in range(cnt[sec]):
    for b in range(a+1,cnt[sec]):
     x=top[sec,a];y=top[sec,b];nn=0;sx=0.;sy=0.;xx=0.;yy=0.;xy=0.
     for i in range(d-lb+1,d+1):
      u=R[i,x];v=R[i,y]
      if np.isfinite(u) and np.isfinite(v):nn+=1;sx+=u;sy+=v;xx+=u*u;yy+=v*v;xy+=u*v
     if nn>=int(np.ceil(lb*2/3)):
      vx=xx-sx*sx/nn;vy=yy-sy*sy/nn
      if vx>1e-14 and vy>1e-14:vals[n]=(xy-sx*sy/nn)/np.sqrt(vx*vy);n+=1
   if n==cnt[sec]*(cnt[sec]-1)//2:out[d,sec]=np.median(vals[:n])
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--baseline-dir',type=pathlib.Path,required=True);p.add_argument('--seed',type=pathlib.Path,required=True);p.add_argument('--usa',type=pathlib.Path,required=True);p.add_argument('--global-archive',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--fixed-results',type=pathlib.Path,required=True);p.add_argument('--reference-nav',type=pathlib.Path);p.add_argument('--frequency',default='MS',choices=['MS','W-MON','B']);a=p.parse_args();sys.path.insert(0,str(a.baseline_dir));import replay_v2 as base
 kernel=build_kernel(base)
 with zipfile.ZipFile(a.usa) as z:us=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('sector_mapping.csv'))))
 with zipfile.ZipFile(a.global_archive) as z:gl=pd.read_csv(z.open('global_top200_annual_pit.csv'))
 secnames=['Energy','Basic Materials','Industrials','Consumer Cyclical','Consumer Defensive','Healthcare','Financial Services','Technology','Communication Services','Utilities','Real Estate'];code={s:i for i,s in enumerate(secnames)};usc={r.ticker:code[secnames[int(r.gsector)//5-2]] for r in us.itertuples()};gc={'G::'+r.issuer_key:code[r.marketcap_text] for r in gl.itertuples()}
 x=np.load(a.seed,allow_pickle=False);days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1);score=.5*base.pct(x['H'],mask)+.5*base.pct(M.to_numpy(),mask);rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1);sector=np.array([{**usc,**gc}[c] for c in x['cols']],np.int64);years=days.year.to_numpy();ex=np.ones(len(days));print('mapping',len(sector),np.bincount(sector),flush=True)
 start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
 original=base.kernel(P,raw,rank,order,mask,ex,years,start,end,10,True)
 check=kernel(P,raw,rank,order,mask,ex,years,start,end,10,True,sector=sector,limits=np.full((len(days),11),10,np.int64),cap=1.)
 assert np.max(np.abs(original[0]-check[0]))<1e-7 and original[2]==check[2]==604 and abs(check[0][-1]-68686.75567370452)<1e-7
 if a.reference_nav:
  ref=pd.read_csv(a.reference_nav);assert np.max(np.abs(check[0]-ref.V2_free.to_numpy()))<1e-7
 print('baseline verified',len(check[0]),np.max(np.abs(check[0]-original[0])),flush=True)
 configs=[]
 for lb in (63,126):
  corr=sector_corr(P,x['raw_valid'],order,rank,sector,lb)
  stop=start+1000;assert np.allclose(corr[:stop],sector_corr(P[:stop],x['raw_valid'][:stop],order[:stop],rank[:stop],sector,lb),equal_nan=True)
  for lo,hi in ((.35,.60),(.50,.75),(.65,.85)):
   m=np.where(~np.isfinite(corr)|(corr>=hi),3,np.where(corr>=lo,4,5)).astype(np.int64);name=f'adapt{lb}_{lo:.2f}_{hi:.2f}';configs.append((name,m,1.));print(name,'coverage',np.isfinite(corr[start:end+1]).mean(),'limits',np.bincount(m[start:end+1].ravel()),flush=True)
 full=[]
 for name,m,c in [('baseline',np.full((len(days),11),10,np.int64),1.),('max3_names',np.full((len(days),11),3,np.int64),1.),('max5_names',np.full((len(days),11),5,np.int64),1.)]+configs:
  for label,s,e in [('full',start,end),('early',start,days.searchsorted('2016-12-30',side='right')-1),('mid',days.searchsorted('2017-01-03'),days.searchsorted('2020-12-31',side='right')-1),('recent',days.searchsorted('2021-01-04'),end)]:
   nav,w,o,mw,wo,missing,secmax=kernel(P,raw,rank,order,mask,ex,years,s,e,10,True,sector=sector,limits=m,cap=c);v=np.r_[10000,nav];dur=(days[e]-days[s]).days/365.25
   full.append(dict(config=name,window=label,cagr=100*((v[-1]/10000)**(1/dur)-1),dd=100*np.min(v/np.maximum.accumulate(v)-1),orders=o,orders_month=o/(12*dur),avg_top_sector=secmax.mean()*100,max_sector=secmax.max()*100,exposure=w.mean()*100,final=v[-1]))
  print('full',name,full[-4],flush=True)
 a.out.mkdir(parents=True,exist_ok=True);pd.DataFrame(full).to_csv(a.out/'full.csv',index=False)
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
   nav,w,o,mw,wo,missing,secmax=kernel(P,raw,rank,order,mask,ex,years,ss[k],ee[k],10,True,sector=sector,limits=m,cap=c)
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
 df=pd.concat([pd.read_csv(a.fixed_results),pd.DataFrame(rows)],ignore_index=True);b=df[df.config=='baseline'];j=df.merge(b,on=['horizon','start','end'],suffixes=('','_base'));j['delta_cagr']=j.cagr-j.cagr_base;j['delta_dd']=j.dd-j.dd_base
 def summarize(g):
  return pd.Series(dict(windows=len(g),median_cagr=g.cagr.median(),median_dd=g.dd.median(),worst_dd=g.dd.min(),median_delta_cagr=g.delta_cagr.median(),p10_delta_cagr=g.delta_cagr.quantile(.1),p90_delta_cagr=g.delta_cagr.quantile(.9),cagr_win_pct=100*(g.delta_cagr>1e-8).mean(),dd_win_pct=100*(g.delta_dd>1e-8).mean(),both_win_pct=100*((g.delta_cagr>1e-8)&(g.delta_dd>1e-8)).mean(),median_delta_dd=g.delta_dd.median(),median_orders_month=g.orders_month.median(),median_max_sector=g.max_sector.median()))
 summ=j.groupby(['horizon','config']).apply(summarize,include_groups=False);summ.to_csv(a.out/'summary.csv');print(summ.round(3).to_string(),flush=True)
if __name__=='__main__':main()
