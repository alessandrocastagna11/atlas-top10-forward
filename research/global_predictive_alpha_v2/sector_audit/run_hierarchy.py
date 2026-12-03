"""Hierarchical sector and sleeve ranking research; requires the original private replay seed."""
import numpy as np,pandas as pd,pathlib,sys,zipfile,argparse
from numba import njit,prange,set_num_threads
def leadership(P,raw,mask,groups,W):
 R=np.full(P.shape,np.nan)
 with np.errstate(divide='ignore',invalid='ignore'):
  R[1:]=np.where(raw[1:]&raw[:-1]&mask[:-1],P[1:]/P[:-1]-1,np.nan)
 market=pd.Series(W).pct_change(fill_method=None).to_numpy();G=[]
 for g in np.unique(groups):
  a=R[:,groups==g];count=np.isfinite(a).sum(1)
  avg=np.divide(np.nansum(a,axis=1),count,out=np.full(len(P),np.nan),where=count>=5)
  G.append(np.log1p(avg)-np.log1p(market))
 rel=pd.DataFrame(np.array(G).T)
 long=.5*rel.shift(21).rolling(231,min_periods=185).sum()+.5*rel.shift(21).rolling(105,min_periods=84).sum()
 short=rel.rolling(21,min_periods=17).sum();r=long.rank(axis=1,pct=True).to_numpy();n=long.notna().sum(1).to_numpy()[:,None]
 score=np.where(n>1,(r*n-1)/np.maximum(n-1,1),.5);score=np.where(np.isfinite(score),score,.5)
 gated=np.where((score>.5)&((short.to_numpy()<0)|~np.isfinite(short.to_numpy())),.5,score)
 return score[:,groups],gated[:,groups],np.isfinite(long.to_numpy())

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
 sleeve=np.array([int(c.startswith('G::')) for c in x['cols']]);s,sg,sc=leadership(P,x['raw_valid'],mask,sector,x['W']);g,gg,gc=leadership(P,x['raw_valid'],mask,sleeve,x['W']);cut=start+600
 for groups,expected,gated in [(sector,s,sg),(sleeve,g,gg)]:
  q,qg,_=leadership(P[:cut],x['raw_valid'][:cut],mask[:cut],groups,x['W'][:cut]);assert np.allclose(expected[:cut],q) and np.allclose(gated[:cut],qg)
 print('PREFIX CHECK PASSED; coverage',sc[start:end+1].mean(),gc[start:end+1].mean(),flush=True)
 b=.5*h+.5*m
 configs={'baseline':b,'sector10':.9*b+.1*s,'sleeve10':.9*b+.1*g,'hier80':.8*b+.1*s+.1*g,'hier80_gate':.8*b+.1*sg+.1*gg,'hier60_gate':.6*b+.2*sg+.2*gg}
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
   rows.append(dict(config=name,window=label,**metrics(nav,n,s,e),avg_sector=sc.mean()*100,max_sector=sc.max()*100,missing=missing,writeoffs=wo))
  print('FULL',rows[-5],flush=True);pd.DataFrame(rows).to_csv(out/'full.csv',index=False)
  result=batch(r,o)
  for (horizon,s,e),v in zip(rw,result):
   dur=(days[e]-days[s]).days/365.25;rolling.append(dict(config=name,horizon=horizon,start=str(days[s].date()),end=str(days[e].date()),cagr=100*((v[0]/10000)**(1/dur)-1),dd=v[1],orders_month=v[2]/(12*dur),avg_sector=v[3],max_sector=v[4]))
  pd.DataFrame(rolling).to_csv(out/'rolling.csv',index=False);print('ROLL DONE',name,len(rw),flush=True)
 df=pd.DataFrame(rolling);j=df.merge(df[df.config=='baseline'],on=['horizon','start','end'],suffixes=('','_base'));j['dc']=j.cagr-j.cagr_base;j['ddelta']=j.dd-j.dd_base
 def summary(g):return pd.Series(dict(windows=len(g),cagr_median=g.cagr.median(),delta_cagr=g.dc.median(),delta_dd=g.ddelta.median(),win_cagr=100*(g.dc>1e-8).mean(),win_dd=100*(g.ddelta>1e-8).mean(),worst_dd=g.dd.min(),orders_month=g.orders_month.median(),max_sector=g.max_sector.median()))
 summ=j.groupby(['horizon','config']).apply(summary,include_groups=False);summ.to_csv(out/'summary.csv');print(summ.round(3).to_string(),flush=True)
if __name__=='__main__':main()
