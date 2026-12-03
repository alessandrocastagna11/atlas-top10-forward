"""Pre-2012 exploratory partial S&P membership proxy; NOT original Atlas PIT."""
import argparse, sys, pathlib, numpy as np,pandas as pd
from numba import set_num_threads
p=argparse.ArgumentParser()
for k in ('seed','baseline-dir','reference-nav','membership','out'):p.add_argument('--'+k,required=True)
a=p.parse_args();sys.path.insert(0,a.baseline_dir);import replay_v2 as base;from prepare import robust_panel
set_num_threads(4)
x=np.load(a.seed,allow_pickle=False);days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];cols=list(x['cols']);years=days.year.to_numpy();ex=np.ones(len(days));F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1)
def rank(score,mask):
 r=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();return r,np.argsort(np.where(np.isfinite(r),r,np.inf),axis=1)
def bounds(s,e):return days.searchsorted(s),days.searchsorted(e,side='right')-1
def metrics(nav,s,e):
 v=np.r_[10000,nav];dur=(days[e]-days[s]).days/365.25
 return dict(cagr=100*((v[-1]/10000)**(1/dur)-1),dd=100*np.min(v/np.maximum.accumulate(v)-1),final=v[-1])
def passive(s,e):
 px=x['spy'][s:e+1]; assert np.isfinite(px).all();q=(10000-1)/1.001/px[0];units=q*(1-.002/252)**np.arange(1,len(px)+1);val=units*px*.999-1;return val-.26*np.maximum(0,val-10000)
orig_r,orig_o=rank(.5*base.pct(x['H'],mask)+.5*base.pct(M.to_numpy(),mask),mask)
s,e=bounds('2012-02-01','2025-11-28');nav,w,o,*_=base.kernel(P,raw,orig_r,orig_o,mask,ex,years,s,e,10,True)
ref=pd.read_csv(a.reference_nav); assert o==604 and np.max(np.abs(nav-ref.V2_free.to_numpy()))<1e-7
print('BASELINE',len(nav),o,nav[-1],flush=True)
rows=[]
for label,end in [('original','2025-11-28'),('extended_december','2025-12-10')]:
 s,e=bounds('2012-02-01',end);nav,w,o,mw,wo,missing=base.kernel(P,raw,orig_r,orig_o,mask,ex,years,s,e,10,True);rows.append(dict(model=label,start=str(days[s].date()),end=str(days[e].date()),**metrics(nav,s,e),orders=o,exposure=w.mean()*100,missing=missing,writeoffs=wo))
mask2=np.zeros_like(mask);seen=set()
for line in pathlib.Path(a.membership).read_text().splitlines():
 st,en,tickers=line.split(',');s=days.searchsorted(st);e=days.searchsorted(en)
 for t in tickers.split():
  j=cols.index(t);assert not t.startswith('G::');mask2[s:e,j]=True;seen.add(t)
cut=days.searchsorted('2012-01-03');P2=P[:cut];raw2=raw[:cut];m2=mask2[:cut];years2=years[:cut];ex2=ex[:cut];M2=M.to_numpy()[:cut];R=np.diff(np.log(F.to_numpy()[:cut]),axis=0,prepend=np.nan);mr=np.diff(np.log(x['W'][:cut]),prepend=np.nan)
H,_=robust_panel(R,mr,m2);h=base.pct(H,m2);m=base.pct(M2,m2);eligible=np.isfinite(h)&np.isfinite(m)&m2
first=np.flatnonzero(eligible.sum(1)>=10)[0];print('PROXY',len(seen),'first 10 eligible',days[first],flush=True)
coverage=pd.DataFrame({'membership':m2.sum(1),'observed':(m2&np.isfinite(raw2)).sum(1),'rankable':eligible.sum(1)},index=days[:cut]);print(coverage.loc['2008':'2011'].groupby(coverage.loc['2008':'2011'].index.year).agg(['min','median','max']).to_string(),flush=True)
windows=[('2008-01-02','2011-12-30'),('2008-05-01','2011-12-30'),('2008-09-02','2009-03-09'),('2008-09-02','2011-12-30'),('2009-01-02','2011-12-30'),('2010-01-04','2011-12-30')]
configs=[('alpha_original',.5,10,10,2.5),('huber30',.3,10,10,2.5),('huber70',.7,10,10,2.5),('n8',.5,8,10,2.5),('n12',.5,12,10,2.5),('n15',.5,15,10,2.5),('exit5',.5,10,5,2.5),('exit20',.5,10,20,2.5),('buffer2',.5,10,10,2.),('buffer3',.5,10,10,3.)]
for label,wt,n,confirm,buffer in configs:
 r,o=rank(wt*h+(1-wt)*m,m2)
 for st,en in windows:
  s,e=bounds(st,en);nav,w,o2,mw,wo,missing=base.kernel(P2,raw2,r,o,m2,ex2,years2,s,e,n,True,buffer,confirm);rows.append(dict(model=label,start=str(days[s].date()),end=str(days[e].date()),**metrics(nav,s,e),orders=o2,exposure=w.mean()*100,missing=missing,writeoffs=wo))
for st,en in windows:
 s,e=bounds(st,en);rows.append(dict(model='SPY_net_proxy',start=str(days[s].date()),end=str(days[e].date()),**metrics(passive(s,e),s,e),orders=2,exposure=100,missing=0,writeoffs=0))
out=pathlib.Path(a.out);out.mkdir(exist_ok=True,parents=True);df=pd.DataFrame(rows);df.to_csv(out/'extension_results.csv',index=False);coverage.to_csv(out/'coverage.csv');print(df.round(3).to_string(index=False),flush=True)
