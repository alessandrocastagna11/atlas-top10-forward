"""Frozen-data sensitivity audit; predefined perturbations, no winner optimization."""
import argparse, sys, pathlib, itertools, zipfile, inspect
import numpy as np,pandas as pd
from numba import njit,prange,set_num_threads

def main():
 p=argparse.ArgumentParser()
 for arg in ('seed','baseline-dir','combined-dir','usa','global-archive','reference-nav','out'):p.add_argument('--'+arg,required=True)
 a=p.parse_args();set_num_threads(4)
 sys.path.insert(0,a.baseline_dir);import replay_v2 as base;import prepare
 sys.path.insert(0,a.combined_dir);from run_combined import leadership
 out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True)
 with np.load(a.seed,allow_pickle=False) as z:x={k:z[k] for k in z.files}
 days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1);R=np.diff(np.log(F.to_numpy()),axis=0,prepend=np.nan);mr=np.diff(np.log(x['W']),prepend=np.nan);years=days.year.to_numpy();ex=np.ones(len(days));start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
 with zipfile.ZipFile(a.usa) as z:us=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('sector_mapping.csv'))))
 with zipfile.ZipFile(a.global_archive) as z:gl=pd.read_csv(z.open('global_top200_annual_pit.csv'))
 names=['Energy','Basic Materials','Industrials','Consumer Cyclical','Consumer Defensive','Healthcare','Financial Services','Technology','Communication Services','Utilities','Real Estate'];mapping={r.ticker:names[int(r.gsector)//5-2] for r in us.itertuples()};mapping.update({'G::'+r.issuer_key:r.marketcap_text for r in gl.itertuples()});sector=np.array([names.index(mapping[c]) for c in x['cols']]);sleeve=np.array([int(c.startswith('G::')) for c in x['cols']]);g,_,_=leadership(P,x['raw_valid'],mask,sleeve,x['W'])
 def ranks(score):
  r=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();return r,np.argsort(np.where(np.isfinite(r),r,np.inf),axis=1)
 m=base.pct(M.to_numpy(),mask);h={252:base.pct(x['H'],mask)};r,o=ranks(.5*h[252]+.5*m);nav,w,n,*_=base.kernel(P,raw,r,o,mask,ex,years,start,end,10,True)
 ref=pd.read_csv(a.reference_nav);assert n==604 and np.max(np.abs(nav-ref.V2_free.to_numpy()))<1e-7
 print('BASELINE VERIFIED',len(nav),n,nav[-1],flush=True)
 keys=['huber_window','huber_weight','n','confirm','buffer','market_weight','sector_cap'];levels=[(189,252,315),(.3,.5,.7),(8,10,12,15),(5,10,15,20),(2.,2.5,3.),(0.,.05,.10,.15),(3,4,5,99)]
 centers={'original':(252,.5,10,10,2.5,0.,99),'market_max3':(252,.5,10,10,2.5,.1,3)}
 configs={v:{'center':k,'changed':'center'} for k,v in centers.items()};neighbors=[]
 for name,c in centers.items():
  neighbors.append((name,c,'center',None))
  for i,lev in enumerate(levels):
   for v in lev:
    if v==c[i]:continue
    q=list(c);q[i]=v;q=tuple(q);configs.setdefault(q,{'center':name,'changed':keys[i]});neighbors.append((name,q,keys[i],v))
 rng=np.random.default_rng(20261203);grid=list(itertools.product(*levels));pool=[q for q in grid if q not in configs];joint=[pool[i] for i in rng.choice(len(pool),96,replace=False)]
 for q in joint:configs[q]={'center':'joint','changed':'joint'}
 ids={q:i for i,q in enumerate(configs)}
 pd.DataFrame([{'id':i,**dict(zip(keys,q)),**configs[q]} for q,i in ids.items()]).to_csv(out/'design.csv',index=False)
 pd.DataFrame([{'center':c,'id':ids[q],'parameter':k,'level':v} for c,q,k,v in neighbors]).to_csv(out/'neighbors.csv',index=False)
 src=inspect.getsource(prepare.robust_panel).replace('def robust_panel(R,mr,active):','def varied_huber(R,mr,active,lb,min_obs,min_eff):').replace('range(252,R.shape[0])','range(lb,R.shape[0])').replace('np.empty(252)','np.empty(lb)').replace('range(i-251,i+1)','range(i-lb+1,i+1)').replace('n<200','n<min_obs').replace('sum()<150','sum()<min_eff')
 ns=dict(prepare.__dict__);exec(src,ns);fit=ns['varied_huber'];active=mask|x['Global100']
 cut=start+160;hh,_=fit(R[:cut],mr[:cut],active[:cut],252,200,150);assert np.allclose(hh,x['H'][:cut],equal_nan=True,rtol=1e-6,atol=1e-7)
 print('HUBER PREFIX PARITY',flush=True)
 for lb in (189,315):
  H,_=fit(R,mr,active,lb,int(np.ceil(200*lb/252)),int(np.ceil(150*lb/252)));h[lb]=base.pct(H,mask);print('HUBER',lb,'coverage',np.isfinite(h[lb][start:end+1]).sum()/mask[start:end+1].sum(),flush=True)
 src=inspect.getsource(base.kernel).replace('def kernel(','def capped(').replace('initial=10000.):','initial=10000.,sector=np.zeros(1,np.int64),sector_cap=99):')
 old='   for j in order[d,:n]:\n    if held>=n:break\n    if not np.isfinite(rank[d,j]) or q[j]>0 or not obs[j]:continue'
 new='   considered=0\n   for j in order[d]:\n    if held>=n or considered>=n:break\n    if not np.isfinite(rank[d,j]):break\n    if q[j]<=0 and np.sum((sector==sector[j])&(q>0))>=sector_cap:continue\n    considered+=1\n    if q[j]>0 or not obs[j]:continue'
 assert src.count(old)==1;src=src.replace(old,new);ns=dict(base.__dict__);exec(src,ns);kernel=ns['capped']
 v=kernel(P,raw,r,o,mask,ex,years,start,end,10,True,sector=sector,sector_cap=99);assert v[2]==604 and np.max(np.abs(v[0]-nav))<1e-7
 windows=[('full',start,end),('early',start,days.searchsorted('2016-12-30',side='right')-1),('mid',days.searchsorted('2017-01-03'),days.searchsorted('2020-12-31',side='right')-1),('recent',days.searchsorted('2021-01-04'),end)]
 for horizon in (3,5):
  starts=[int(s) for s in sorted(set(days.searchsorted(pd.date_range(days[start],days[end],freq='MS')))) if days[s]+pd.DateOffset(years=horizon)<=days[end]]
  for s in np.array(starts)[np.linspace(0,len(starts)-1,12).round().astype(int)]:
   e=days.searchsorted(days[s]+pd.DateOffset(years=horizon),side='right')-1;windows.append((f'{horizon}y',s,e))
 ss=np.array([s for _,s,e in windows]);ee=np.array([e for _,s,e in windows])
 @njit(parallel=True)
 def batch(r,o,n,confirm,buffer,cap):
  result=np.empty((len(ss),5))
  for k in prange(len(ss)):
   nav,w,orders,mw,wo,missing=kernel(P,raw,r,o,mask,ex,years,ss[k],ee[k],n,True,buffer,confirm,sector=sector,sector_cap=cap);peak=10000.;dd=0.
   for val in nav:peak=max(peak,val);dd=min(dd,val/peak-1)
   result[k,0]=nav[-1];result[k,1]=dd*100;result[k,2]=orders;result[k,3]=missing;result[k,4]=wo
  return result
 rows=[]
 for i,(q,meta) in enumerate(configs.items()):
  lb,wt,n,confirm,buffer,market,cap=q;r,o=ranks((1-market)*(wt*h[lb]+(1-wt)*m)+market*g);result=batch(r,o,n,confirm,buffer,cap)
  for (label,s,e),v in zip(windows,result):
   dur=(days[e]-days[s]).days/365.25;rows.append(dict(id=ids[q],window=label,start=str(days[s].date()),end=str(days[e].date()),cagr=100*((v[0]/10000)**(1/dur)-1),dd=v[1],orders_month=v[2]/(12*dur),orders=int(v[2]),missing=int(v[3]),writeoffs=int(v[4]),final=v[0]))
  if i%10==0 or i==len(configs)-1:pd.DataFrame(rows).to_csv(out/'results.csv',index=False);print('DONE',i+1,'/',len(configs),flush=True)
 print('COMPLETE',len(configs),len(rows),flush=True)
if __name__=='__main__':main()
