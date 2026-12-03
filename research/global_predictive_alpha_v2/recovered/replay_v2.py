"""Standalone recovery of the original analyze_fast.py + v2_test.py kernel.
The original dynamic string substitutions are expanded into a readable function.
This preserves the research accounting; it is not an approval for live trading.
"""
import argparse,json,math
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
@njit
def sell_num(j,amt,i,y,P,obs,q,basis,bad,loss,cash):
 if not obs[j]:return cash,0,1
 amt=min(amt,q[j]);net=amt*P[i,j]*.999-1
 if net<=0:return cash,0,0
 old=basis[j]*amt/q[j];gain=net-old;tax=0.
 if gain<0:loss[y-2000]+=-gain
 else:
  for yy in range(max(0,y-2004),y-2000+1):
   use=min(loss[yy],gain);loss[yy]-=use;gain-=use
  tax=.26*gain
 q[j]-=amt;basis[j]-=old;cash+=net-tax
 if q[j]<1e-10:q[j]=0.;basis[j]=0.;bad[j]=0
 return cash,1,0
@njit
def kernel(P,raw,rank,order,mask,ex,years,s,e,n,protect,buffer=2.5,confirm=10,band=.10,hold_min=0,initial=10000.):
 k=P.shape[1];q=np.zeros(k);basis=np.zeros(k);bad=np.zeros(k,np.int64);last=np.zeros(k);stale=np.zeros(k,np.int64);entered=np.zeros(k,np.int64);loss=np.zeros(40);cash=initial;nav=np.zeros(e-s+1);exps=nav.copy();orders=0;writeoffs=0;missing=0;maxw=0.
 for i in range(s,e+1):
  d=i-1;y=years[i];target=ex[d] if protect else 1.;obs=np.isfinite(P[i])&(P[i]>0)&np.isfinite(raw[i]);
  for j in range(k):
   if obs[j]:last[j]=P[i,j]
   if q[j]<=0:continue
   stale[j]=0 if obs[j] else stale[j]+1
   if np.isfinite(rank[d,j]):bad[j]=bad[j]+1 if rank[d,j]>math.ceil(buffer*n) else 0
   elif mask[d,j]:bad[j]=0
   if target==0 or not mask[d,j] or (bad[j]>=confirm and i-entered[j]>=hold_min):
    cash,o,m=sell_num(j,q[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m
   if q[j]>0 and stale[j]>20:q[j]=0;basis[j]=0;bad[j]=0;writeoffs+=1
  eq=np.sum(q*last);gross=cash+eq
  if target>0:
   for j in range(k):
    if q[j]>0 and obs[j] and q[j]*last[j]>.25*gross and q[j]*last[j]-.20*gross>=100:
     cash,o,m=sell_num(j,(q[j]*last[j]-.20*gross)/last[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m
   eq=np.sum(q*last);gross=cash+eq
   if eq>(target+band)*gross:
    for _ in range(n):
     eq=np.sum(q*last);gross=cash+eq;excess=eq-target*gross
     if excess<100:break
     vals=np.where(obs,q*last,0.);j=np.argmax(vals);v=min(vals[j],excess)
     if v<100:break
     cash,o,m=sell_num(j,v/last[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m
     if o==0:break
   held=np.sum(q>0)
   for j in order[d,:n]:
    if held>=n:break
    if not np.isfinite(rank[d,j]) or q[j]>0 or not obs[j]:continue
    gross=cash+np.sum(q*last);spend=min(cash,gross*target/n,max(0.,gross*target-np.sum(q*last)))
    if spend<100:continue
    q[j]=(spend-1)/1.001/P[i,j];basis[j]=spend;cash-=spend;orders+=1;stale[j]=0;bad[j]=0;held+=1;entered[j]=i
  if target>0:
   for j in order[d,:max(n,math.ceil(buffer*n))]:
    if q[j]<=0 or not obs[j]:continue
    eq=np.sum(q*last);gross=cash+eq;slot=gross*target/n;gap=gross*target-eq
    if gap<=band*gross or q[j]*last[j]>=.7*slot:continue
    spend=min(cash,slot-q[j]*last[j],gap)
    if spend<100:continue
    q[j]+=(spend-1)/1.001/P[i,j];basis[j]+=spend;cash-=spend;orders+=1
  eq=np.sum(q*last);levy=eq*.002/252;paid=min(cash,levy);cash-=paid
  if eq>0 and levy>paid:q*=1-(levy-paid)/eq;eq-=levy-paid
  gross=cash+eq;exps[i-s]=eq/gross;maxw=max(maxw,np.max(q*last/gross));proceeds=0.;gains=0.
  for j in range(k):
   if q[j]>0:
    proc=max(0.,q[j]*last[j]*.999-1);proceeds+=proc;gains+=proc-basis[j]
  tax=.26*max(0.,gains-loss[max(0,y-2004):y-1999].sum());net=cash+proceeds-tax
  if net<=0:raise ValueError('invalid NAV')
  nav[i-s]=net
 return nav,exps,orders,maxw,writeoffs,missing

def pct(v,mask):return pd.DataFrame(np.where(mask,v,np.nan)).rank(axis=1,pct=True).to_numpy()
def reg(W,ma=200,dd1=.08,dd2=.16,delay=5,floor=.25):
 w=pd.Series(W);avg=w.rolling(ma).mean().to_numpy();dd=(w/w.cummax()-1).to_numpy();out=np.ones(len(w));state=1.;up=0
 for i in range(len(w)):
  if not np.isfinite(avg[i]) or not np.isfinite(W[i]):out[i]=state;continue
  t=1. if W[i]>=avg[i] else (.75 if dd[i]>-dd1 else .5 if dd[i]>-dd2 else floor)
  if t<state:state=t;up=0
  elif t>state:
   up+=1
   if up>=delay:state=t;up=0
  else:up=0
  out[i]=state
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--panel',type=Path,default=Path(__file__).parent/'frozen_panel.npz');ap.add_argument('--out',type=Path,default=Path(__file__).parent/'replay');ap.add_argument('--all-configs',action='store_true');a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 with np.load(a.panel,allow_pickle=False) as f:d={k:f[k] for k in f.files}
 days=pd.DatetimeIndex(d['days']);P=d['P'];raw=d['raw'];mask=d['Atlas100plus200'];H=d['H'];Mom12=d['Mom12'];Mom6=d['Mom6'];F=pd.DataFrame(d['C']);W=d['W'];spy=d['spy'];ex=d['ex']
 Hrank=pct(H,mask);mom={k:pct(v,mask) for k,v in [('blend',.5*Mom12+.5*Mom6),('6m',Mom6),('12m',Mom12),('3m',(F.shift(5)/F.shift(63)-1).to_numpy())]}
 risk={'progressive':reg(W),'free':np.ones(len(days)),'binary_v1':ex,'ma150':reg(W,ma=150),'ma250':reg(W,ma=250),'tight_dd':reg(W,dd1=.06,dd2=.12),'loose_dd':reg(W,dd1=.10,dd2=.20),'fast_return':reg(W,delay=2),'slow_return':reg(W,delay=10),'floor0':reg(W,floor=0.),'floor50':reg(W,floor=.5)}
 base=dict(n=10,weight=.5,momentum='blend',buffer=2.5,confirm=10,risk='progressive',band=.10,hold_min=0)
 configs=[('reference',base)]
 for key,vals in [('n',[5,15,20]),('weight',[0.,.25,.75,1.]),('momentum',['3m','6m','12m']),('buffer',[1.5,2.,3.,4.]),('confirm',[3,5,15,20]),('risk',[k for k in risk if k!='progressive']),('band',[.05,.15,.20]),('hold_min',[10,20,35])]:
  for v in vals:configs.append((f'{key}={v}',dict(base,**{key:v})))
 for n in (10,20):
  for wt in (.25,.5,.75):
   for b in (2.,3.):
    for c in (5,15):configs.append((f'joint_{n}_{wt}_{b}_{c}',dict(base,n=n,weight=wt,buffer=b,confirm=c)))
 if not a.all_configs:configs=[(name,c) for name,c in configs if name=='risk=free']
 windows=[('full','2012-02-01','2025-11-28'),('early','2012-02-01','2016-12-30'),('mid','2017-01-03','2020-12-31'),('recent','2021-01-04','2025-11-28')]
 def metric(nav,s,e,orders,**kw):
  x=np.r_[10000,np.array(nav)];years=(days[e]-days[s]).days/365.25
  return dict(start=str(days[s].date()),end=str(days[e].date()),cagr=100*((x[-1]/10000)**(1/years)-1),maxdd=100*np.min(x/np.maximum.accumulate(x)-1),final=x[-1],orders=orders,orders_month=orders/(12*years),**kw)
 rows=[];cache={};yrs=days.year.to_numpy()
 for name,c in configs:
  key=(c['weight'],c['momentum'])
  if key not in cache:
   w=c['weight'];m=mom[c['momentum']];score=(1-w)*m+w*Hrank if 0<w<1 else (m if w==0 else Hrank)
   rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1);cache[key]=(rank,order)
  rank,order=cache[key]
  for label,start,end in windows:
   s=days.searchsorted(start);e=days.searchsorted(end,side='right')-1
   nav,w,o,mw,wo,missing=kernel(P,raw,rank,order,mask,risk[c['risk']],yrs,s,e,c['n'],True,c['buffer'],c['confirm'],c['band'],c['hold_min'])
   ret=spy[s:e+1]/spy[s-1:e]-1;match=10000*np.cumprod(1+np.r_[0.,w[:-1]]*ret)
   r=metric(nav,s,e,o,exposure=100*w.mean(),max_weight=100*mw,writeoffs=wo,missing_execution=missing)
   bm=metric(match,s,e,0);rows.append(dict(config=name,window=label,**c,**r,spy_matched_gross_cagr=bm['cagr'],spy_matched_gross_dd=bm['maxdd']))
   if name=='risk=free' and label=='full':pd.DataFrame({'date':days[s:e+1],'V2_free':nav,'exposure':w}).to_csv(a.out/'nav.csv',index=False)
  pd.DataFrame(rows).to_csv(a.out/'comparison.csv',index=False)
  print('DONE',name,flush=True)
 print(pd.DataFrame(rows).to_string(index=False),flush=True)
if __name__=='__main__':main()
