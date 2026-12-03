"""Two-factor Huber research challenger; requires the original private replay seed."""
import numpy as np,pandas as pd,pathlib,sys,zipfile,argparse
from numba import njit,prange,set_num_threads
@njit
def fit_one(R,mr,S,i,j):
 x=np.empty(252);z=np.empty(252);y=np.empty(252);n=0
 for k in range(i-251,i+1):
  if np.isfinite(R[k,j]) and np.isfinite(mr[k]) and np.isfinite(S[k,j]):
   x[n]=mr[k];z[n]=S[k,j]-mr[k];y[n]=R[k,j];n+=1
 if n<200:return np.nan
 x=x[:n];z=z[:n];y=y[:n];w=np.ones(n)
 xm=np.median(x);zm=np.median(z);xs=max(1.4826*np.median(np.abs(x-xm)),.002);zs=max(1.4826*np.median(np.abs(z-zm)),.002)
 lev=np.minimum(1.,4/np.maximum(np.maximum(np.abs(x-xm)/xs,np.abs(z-zm)/zs),1e-12))
 det=0.
 for step in range(5):
  sw=w.sum();mx=(w*x).sum()/sw;mz=(w*z).sum()/sw;my=(w*y).sum()/sw;dx=x-mx;dz=z-mz
  xx=(w*dx*dx).sum();zz=(w*dz*dz).sum();xz=(w*dx*dz).sum();xy=(w*dx*(y-my)).sum();zy=(w*dz*(y-my)).sum();det=xx*zz-xz*xz
  if det<=1e-12 or det<1e-6*xx*zz:break
  b=(zz*xy-xz*zy)/det;c=(xx*zy-xz*xy)/det;aa=my-b*mx-c*mz;err=y-aa-b*x-c*z
  if step==4:break
  med=np.median(err);scale=max(1.4826*np.median(np.abs(err-med)),.0005);w=lev*np.minimum(1.,1.345*scale/np.maximum(np.abs(err),1e-12))
 if det<=1e-12 or det<1e-6*xx*zz or sw**2/(w*w).sum()<150:return np.nan
 hh=1/sw-((mx*zz-mz*xz)*dx+(mz*xx-mx*xz)*dz)/det;se=np.sqrt(np.sum((w*hh*err)**2))
 if se>1e-10:return aa/se
 return np.nan
@njit(parallel=True)
def fit2(R,mr,S,active):
 H=np.full(R.shape,np.nan,np.float32)
 for j in prange(R.shape[1]):
  for i in range(252,R.shape[0]):
   if active[i,j]:H[i,j]=fit_one(R,mr,S,i,j)
 return H
def sector_panel(R,raw,mask,sector):
 valid=np.zeros_like(raw);valid[1:]=raw[1:]&raw[:-1]&mask[:-1];valid &= np.isfinite(R)
 simple=np.expm1(R);S=np.full(R.shape,np.nan)
 for s in range(11):
  ids=np.flatnonzero(sector==s);ok=valid[:,ids];v=np.where(ok,simple[:,ids],0.);total=v.sum(1)[:,None]-v;count=ok.sum(1)[:,None]-ok
  with np.errstate(divide='ignore',invalid='ignore'):S[:,ids]=np.where(count>=5,np.log1p(total/count),np.nan)
 return S
def main():
 p=argparse.ArgumentParser();p.add_argument('--seed',required=True);p.add_argument('--usa',required=True);p.add_argument('--global-archive',required=True);p.add_argument('--baseline-dir',required=True);p.add_argument('--out',required=True);p.add_argument('--reference-nav');a=p.parse_args();set_num_threads(4);sys.path.insert(0,a.baseline_dir);import replay_v2 as base
 out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(a.usa) as z:us=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('sector_mapping.csv'))))
 with zipfile.ZipFile(a.global_archive) as z:gl=pd.read_csv(z.open('global_top200_annual_pit.csv'))
 names=['Energy','Basic Materials','Industrials','Consumer Cyclical','Consumer Defensive','Healthcare','Financial Services','Technology','Communication Services','Utilities','Real Estate'];mapping={r.ticker:names[int(r.gsector)//5-2] for r in us.itertuples()};mapping.update({'G::'+r.issuer_key:r.marketcap_text for r in gl.itertuples()})
 with np.load(a.seed) as z:x={k:z[k] for k in z.files}
 days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];sector=np.array([names.index(mapping[c]) for c in x['cols']]);F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1);R=np.diff(np.log(F.to_numpy()),axis=0,prepend=np.nan);mr=np.diff(np.log(x['W']),prepend=np.nan);years=days.year.to_numpy();ex=np.ones(len(days));start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
 def ranks(score):
  r=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();return r,np.argsort(np.where(np.isfinite(r),r,np.inf),axis=1)
 h=base.pct(x['H'],mask);m=base.pct(M.to_numpy(),mask);r,o=ranks(.5*h+.5*m);nav,w,n,*_=base.kernel(P,raw,r,o,mask,ex,years,start,end,10,True)
 assert n==604 and abs(nav[-1]-68686.75567370452)<1e-7
 if a.reference_nav:assert np.max(np.abs(nav-pd.read_csv(a.reference_nav).V2_free.to_numpy()))<1e-7
 print('BASELINE VERIFIED',len(nav),n,nav[-1],flush=True)
 S=sector_panel(R,x['raw_valid'],mask,sector);cut=start+350;assert np.allclose(S[:cut],sector_panel(R[:cut],x['raw_valid'][:cut],mask[:cut],sector),equal_nan=True)
 H=fit2(R,mr,S,mask);print('FIT DONE',flush=True)
 assert np.allclose(H[:cut],fit2(R[:cut],mr[:cut],S[:cut],mask[:cut]),equal_nan=True)
 np.savez_compressed(out/'huber_sector.npz',H=H)
 coverage=np.isfinite(H)&np.isfinite(x['H'])&mask;den=np.isfinite(x['H'])&mask
 h2=base.pct(np.where(np.isfinite(H),H,x['H']),mask); print('coverage',coverage[start:end+1].sum()/den[start:end+1].sum(),flush=True)
 configs={'baseline':(.5*h+.5*m),'sector_half':(.25*h+.25*h2+.5*m),'sector_full':(.5*h2+.5*m)}
 rows=[];rolling=[];windows=[('full',start,end),('early',start,days.searchsorted('2016-12-30',side='right')-1),('mid',days.searchsorted('2017-01-03'),days.searchsorted('2020-12-31',side='right')-1),('recent',days.searchsorted('2021-01-04'),end),('covered',days.searchsorted('2013-02-01'),end)]
 starts=sorted(set(days.searchsorted(pd.date_range(days[start],days[end],freq='QS'))));rw=[]
 for horizon in (1,3,5):
  for s in starts:
   t=days[s]+pd.DateOffset(years=horizon)
   if t<=days[end]:rw.append((horizon,s,days.searchsorted(t,side='right')-1))
 def metrics(nav,n,s,e):
  v=np.r_[10000,nav];dur=(days[e]-days[s]).days/365.25;return dict(cagr=100*((v[-1]/10000)**(1/dur)-1),dd=100*np.min(v/np.maximum.accumulate(v)-1),orders=n,orders_month=n/(12*dur),final=v[-1])
 import inspect
 src=inspect.getsource(base.kernel).replace('def kernel(','def monitored(').replace('initial=10000.):','initial=10000.,sector=np.zeros(1,np.int64)):').replace('maxw=0.','maxw=0.;secmax=nav.copy()').replace('  nav[i-s]=net','  nav[i-s]=net\n  secval=np.zeros(11)\n  for j in range(k):secval[sector[j]]+=q[j]*last[j]\n  secmax[i-s]=np.max(secval)/gross').replace('return nav,exps,orders,maxw,writeoffs,missing','return nav,exps,orders,maxw,writeoffs,missing,secmax');ns=dict(base.__dict__);exec(src,ns);kernel=ns['monitored']
 ss=np.array([s for _,s,e in rw]);ee=np.array([e for _,s,e in rw])
 @njit(parallel=True)
 def batch(r,o):
  arr=np.empty((len(ss),5))
  for k in prange(len(ss)):
   nav,w,n,mw,wo,missing,sc=kernel(P,raw,r,o,mask,ex,years,ss[k],ee[k],10,True,sector=sector);peak=10000.;dd=0.
   for v in nav:peak=max(peak,v);dd=min(dd,v/peak-1)
   arr[k,0]=nav[-1];arr[k,1]=100*dd;arr[k,2]=n;arr[k,3]=100*sc.mean();arr[k,4]=100*sc.max()
  return arr
 for name,score in configs.items():
  r,o=ranks(score)
  for label,s,e in windows:
   nav,w,n,mw,wo,missing,sc=kernel(P,raw,r,o,mask,ex,years,s,e,10,True,sector=sector)
   if name=='baseline' and label=='full':assert n==604 and abs(nav[-1]-68686.75567370452)<1e-7
   rows.append(dict(config=name,window=label,**metrics(nav,n,s,e),avg_sector=sc.mean()*100,max_sector=sc.max()*100,coverage=coverage[s:e+1].sum()/den[s:e+1].sum(),missing=missing,writeoffs=wo))
  print('FULL',rows[-5],flush=True);pd.DataFrame(rows).to_csv(out/'full.csv',index=False)
  result=batch(r,o)
  for (horizon,s,e),v in zip(rw,result):
   dur=(days[e]-days[s]).days/365.25;rolling.append(dict(config=name,horizon=horizon,start=str(days[s].date()),end=str(days[e].date()),cagr=100*((v[0]/10000)**(1/dur)-1),dd=v[1],orders_month=v[2]/(12*dur),avg_sector=v[3],max_sector=v[4]))
  pd.DataFrame(rolling).to_csv(out/'rolling.csv',index=False);print('ROLL DONE',name,len(rw),flush=True)
 df=pd.DataFrame(rolling);j=df.merge(df[df.config=='baseline'],on=['horizon','start','end'],suffixes=('','_base'));j['dc']=j.cagr-j.cagr_base;j['ddelta']=j.dd-j.dd_base
 def summary(g):return pd.Series(dict(windows=len(g),cagr_median=g.cagr.median(),delta_cagr=g.dc.median(),delta_dd=g.ddelta.median(),win_cagr=100*(g.dc>1e-8).mean(),win_dd=100*(g.ddelta>1e-8).mean(),worst_dd=g.dd.min(),orders_month=g.orders_month.median(),max_sector=g.max_sector.median()))
 summ=j.groupby(['horizon','config']).apply(summary,include_groups=False);summ.to_csv(out/'summary.csv');print(summ.round(3).to_string(),flush=True)
if __name__=='__main__':main()
