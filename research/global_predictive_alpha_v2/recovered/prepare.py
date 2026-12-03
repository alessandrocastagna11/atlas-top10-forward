"""Recovered preparation logic from 2026-12-02 execution transcript.
Path handling and loading adapted for standalone distribution. Use only trusted frozen inputs.
"""
import argparse,gzip,hashlib,io,json,pickle,zipfile
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit,prange
class ArchivedObject: pass
class AtlasUnpickler(pickle.Unpickler):
 def find_class(self,module,name):
  if (module,name) in {('equity_long_backtest','FeatureBundle'),('equity_long_bear_tax_comparison','RawMarketData'),('equity_long_backtest_v2','V2Config')}:
   return ArchivedObject
  return super().find_class(module,name)
def load(p,pat):
 with zipfile.ZipFile(p) as z:
  with gzip.GzipFile(fileobj=z.open(next(n for n in z.namelist() if n.endswith(pat)))) as f:return AtlasUnpickler(f).load()
def csvz(p,pat,**kw):
 with zipfile.ZipFile(p) as z:return pd.read_csv(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith(pat)))),**kw)
def norm(t):
 t=str(t).upper().replace('BRK-B','BRK.B').replace('BRK.A','BRK.B').replace('BRK-A','BRK.B');return 'GOOGL' if t=='GOOG' else t
@njit(parallel=True)
def robust_panel(R,mr,active):
 H=np.full(R.shape,np.nan,np.float32); A=H.copy()
 for j in prange(R.shape[1]):
  for i in range(252,R.shape[0]):
   if not active[i,j]:continue
   x=np.empty(252);y=np.empty(252);n=0
   for k in range(i-251,i+1):
    if np.isfinite(R[k,j]) and np.isfinite(mr[k]):x[n]=mr[k];y[n]=R[k,j];n+=1
   if n<200:continue
   x=x[:n];y=y[:n];w=np.ones(n);xm=np.median(x);xs=max(1.4826*np.median(np.abs(x-xm)),.002);lev=np.minimum(1.,4*xs/np.maximum(np.abs(x-xm),1e-12))
   aa=0.;beta=0.;mx=0.;ss=0.;sw=0.
   for step in range(5):
    sw=w.sum();mx=(w*x).sum()/sw;my=(w*y).sum()/sw;dx=x-mx;ss=(w*dx*dx).sum()
    if ss<=1e-12:break
    beta=(w*dx*(y-my)).sum()/ss;aa=my-beta*mx
    if step==4:break
    err=y-aa-beta*x;med=np.median(err);scale=max(1.4826*np.median(np.abs(err-med)),.0005)
    w=lev*np.minimum(1.,1.345*scale/np.maximum(np.abs(err),1e-12))
   if ss<=1e-12 or sw**2/(w*w).sum()<150:continue
   hh=1/sw-mx*(x-mx)/ss;se=np.sqrt(np.sum((w*hh*(y-aa-beta*x))**2))
   if se>1e-10:A[i,j]=252*aa;H[i,j]=aa/se
 return H,A

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--inputs',type=Path,required=True);ap.add_argument('--out',type=Path,default=Path(__file__).parent/'frozen_panel.npz');a=ap.parse_args();D=a.inputs
 def path(p):return next(D.glob(p))
 inputs=[path('*CANONICAL_R1*'),path('*REBUILT*'),path('UPLOAD*'),path('*LADDER60*')]
 print('LOAD',flush=True)
 usa=load(inputs[0],'H4_CANONICAL_R1_INPUT_BUNDLE.pkl.gz'); gl=load(inputs[1],'prepared_uniform_world.pkl.gz')
 u=usa['features'];g=gl['features'];days=u.close_eur.index
 usacap=csvz(inputs[0],'top100_monthly_raw_mcap.csv',parse_dates=['Date']); gm=csvz(inputs[2],'global_top200_annual_pit.csv'); aliases=csvz(inputs[2],'issuer_price_candidates.csv')
 ucols=list(u.close_eur.columns); ucset=set(ucols); normusa={norm(t):t for t in ucols}; normusa.update({t:t for t in ucols if t!='GOOG'})
 uid={t:norm(t) for t in ucols}
 for _,grp in usacap.groupby('gvkey'):
  ts=sorted(set(grp.ticker)&ucset)
  if len(ts)>1:
   for t in ts:uid[t]=min(norm(x) for x in ts)
 gmap={}
 for r in aliases.itertuples():
  cand=[norm(t) for t in str(r.candidate_symbols).split('|')]; matches=[t for t in cand if t in normusa]
  gmap['G::'+str(r.issuer_key)]=uid[normusa[matches[0]]] if matches else 'G::'+str(r.issuer_key)
 cols=ucols+list(g.close_eur.columns); ci={t:i for i,t in enumerate(cols)}
 P=pd.concat([u.close_eur,g.close_eur],axis=1).reindex(days).to_numpy(float); P[~np.isfinite(P)|(P<=0)]=np.nan
 raw=pd.concat([usa['raw_market'].close_eur.reindex(columns=ucols),gl['raw'].close_eur.reindex(columns=g.close_eur.columns)],axis=1).reindex(days).to_numpy(float)
 bench=csvz(inputs[3],'benchmarks/inputs/prices.csv',parse_dates=['Date']).set_index('Date').reindex(days)
 fx=csvz(inputs[3],'benchmarks/inputs/DEXUSEU.csv',parse_dates=['observation_date']).set_index('observation_date').DEXUSEU.reindex(days).ffill(limit=5)
 B=bench[['SPY','EFA','EEM']].div(fx,axis=0); br=B.pct_change(fill_method=None); world=(1+br.mul([.6,.3,.1]).sum(axis=1,min_count=3).fillna(0)).cumprod(); world[B.isna().any(axis=1)]=np.nan
 spy=B.SPY.to_numpy(); W=world.to_numpy()
 M={k:np.zeros(P.shape,bool) for k in ['USA100','Global100','Atlas100plus100','Atlas100plus200']}
 usadates=usacap.Date.sort_values().unique(); uby={pd.Timestamp(d):q.sort_values('rank') for d,q in usacap.groupby('Date')}; gb={int(y):q.sort_values('effective_rank') for y,q in gm.groupby('effective_year')}
 for ai,d in enumerate(days):
  if d<pd.Timestamp('2012-01-03'):continue
  ui=np.searchsorted(usadates,np.datetime64(d),side='right')-1
  if ui<0 or d.year not in gb:continue
  U={}; G={}
  for r in uby[pd.Timestamp(usadates[ui])].itertuples():
   if r.ticker in ci:U.setdefault(uid[r.ticker],(r.ticker,1-(r.rank-1)/100))
  for r in gb[d.year].itertuples():
   key='G::'+str(r.issuer_key)
   if key in ci:G.setdefault(gmap.get(key,key),(key,int(r.effective_rank)))
  for k,lim in [('USA100',0),('Global100',100),('Atlas100plus100',100),('Atlas100plus200',200)]:
   zz={} if k=='Global100' else dict(U)
   if lim:
    for issuer,(sym,r) in G.items():
     if r>lim:continue
     if issuer not in zz:zz[issuer]=(sym,1-(r-1)/lim)
     else:zz[issuer]=(zz[issuer][0],max(zz[issuer][1],1-(r-1)/lim))
   for sym,v in zz.values():M[k][ai,ci[sym]]=True
 print('UNIVERSES',[(k,int(v[days>=pd.Timestamp('2012-01-03')].sum(1).min()),float(np.median(v[days>=pd.Timestamp('2012-01-03')].sum(1))),int(v.sum(1).max())) for k,v in M.items()],flush=True)
 F=pd.DataFrame(P,index=days,columns=cols).ffill(limit=5); C=F.to_numpy(); log=np.log(C); R=np.diff(log,axis=0,prepend=np.nan)
 Mom12=(F.shift(21)/F.shift(252)-1).to_numpy();Mom6=(F.shift(21)/F.shift(126)-1).to_numpy()
 mr=np.diff(np.log(W),prepend=np.nan);H,A=robust_panel(R,mr,M['Atlas100plus200']|M['Global100'])
 print('HUBER DONE',flush=True)
 ma=pd.Series(W).rolling(200,min_periods=200).mean().to_numpy(); ex=np.zeros(len(days)); state=False; good=0
 for i in range(len(days)):
  if not np.isfinite(ma[i]):continue
  if W[i]<.99*ma[i]:state=False;good=0
  elif W[i]>1.01*ma[i]:
   good+=1
   if good>=10:state=True
  else:good=0
  ex[i]=state
 np.savez_compressed(a.out,days=days.to_numpy(),cols=np.asarray(cols,dtype=str),P=P,raw=raw,C=C,Mom12=Mom12,Mom6=Mom6,H=H,A=A,ex=ex,spy=spy,W=W,**M)
 a.out.with_name('input_hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},indent=2))
 print('STAGE DONE',flush=True)
if __name__=='__main__':main()
