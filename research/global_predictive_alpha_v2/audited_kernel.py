"""Audit trace of the unchanged original Alpha V2 financial loop.
Every run is independently checked against the pinned compiled kernel before
a prospective candidate may persist. No broker quantity is inferred.
"""
import math
import numpy as np
from .recovered.replay_v2 import sell_num
from .forward_kernel import advance
def traced_kernel(P,raw,rank,order,mask,ex,years,s,e,n,protect,
                   q,basis,bad,last,stale,entered,loss,cash,
                   buffer=2.5,confirm=10,band=.10,hold_min=0,events=None):
 if events is None:events=[]
 def sell(j,amt,i,y,P,obs,q,basis,bad,loss,cash,reason):
  old_q,old_basis,old_cash=float(q[j]),float(basis[j]),float(cash)
  new,o,m=sell_num(j,amt,i,y,P,obs,q,basis,bad,loss,cash)
  if o:
   sold=old_q-float(q[j]);proceeds=sold*P[i,j]*.999-1
   events.append({'index':i,'column':j,'action':'SELL','reason':reason,'synthetic_units':sold,'adjusted_price_eur':float(P[i,j]),'commission_eur':1.,'slippage_eur':sold*P[i,j]*.001,'tax_eur':float(proceeds-(new-old_cash)),'basis_removed_eur':old_basis-float(basis[j]),'cash_change_eur':float(new-old_cash)})
  return new,o,m
 k=P.shape[1];nav=np.zeros(e-s+1);exps=nav.copy();orders=0;writeoffs=0;missing=0;maxw=0.
 for i in range(s,e+1):
  d=i-1;y=years[i];target=ex[d] if protect else 1.;obs=np.isfinite(P[i])&(P[i]>0)&np.isfinite(raw[i]);
  for j in range(k):
   if obs[j]:last[j]=P[i,j]
   if q[j]<=0:continue
   stale[j]=0 if obs[j] else stale[j]+1
   if np.isfinite(rank[d,j]):bad[j]=bad[j]+1 if rank[d,j]>math.ceil(buffer*n) else 0
   elif mask[d,j]:bad[j]=0
   if target==0 or not mask[d,j] or (bad[j]>=confirm and i-entered[j]>=hold_min):
    cash,o,m=sell(j,q[j],i,y,P,obs,q,basis,bad,loss,cash,'EXIT_RANK_OR_MEMBERSHIP');orders+=o;missing+=m
   if q[j]>0 and stale[j]>20:
    events.append({'index':i,'column':j,'action':'WRITE_OFF','synthetic_units':float(q[j]),'basis_eur':float(basis[j])});q[j]=0;basis[j]=0;bad[j]=0;writeoffs+=1
  eq=np.sum(q*last);gross=cash+eq
  if target>0:
   for j in range(k):
    if q[j]>0 and obs[j] and q[j]*last[j]>.25*gross and q[j]*last[j]-.20*gross>=100:
     cash,o,m=sell(j,(q[j]*last[j]-.20*gross)/last[j],i,y,P,obs,q,basis,bad,loss,cash,'CONCENTRATION');orders+=o;missing+=m
   eq=np.sum(q*last);gross=cash+eq
   if eq>(target+band)*gross:
    for _ in range(n):
     eq=np.sum(q*last);gross=cash+eq;excess=eq-target*gross
     if excess<100:break
     vals=np.where(obs,q*last,0.);j=np.argmax(vals);v=min(vals[j],excess)
     if v<100:break
     cash,o,m=sell(j,v/last[j],i,y,P,obs,q,basis,bad,loss,cash,'EXPOSURE');orders+=o;missing+=m
     if o==0:break
   held=np.sum(q>0)
   for j in order[d,:n]:
    if held>=n:break
    if not np.isfinite(rank[d,j]) or q[j]>0 or not obs[j]:continue
    gross=cash+np.sum(q*last);spend=min(cash,gross*target/n,max(0.,gross*target-np.sum(q*last)))
    if spend<100:continue
    events.append({'index':i,'column':int(j),'action':'BUY','reason':'TOP10','synthetic_units':float((spend-1)/1.001/P[i,j]),'adjusted_price_eur':float(P[i,j]),'commission_eur':1.,'slippage_eur':float((spend-1)*.001/1.001),'tax_eur':0.,'cash_change_eur':float(-spend)});q[j]=(spend-1)/1.001/P[i,j];basis[j]=spend;cash-=spend;orders+=1;stale[j]=0;bad[j]=0;held+=1;entered[j]=i
  if target>0:
   for j in order[d,:max(n,math.ceil(buffer*n))]:
    if q[j]<=0 or not obs[j]:continue
    eq=np.sum(q*last);gross=cash+eq;slot=gross*target/n;gap=gross*target-eq
    if gap<=band*gross or q[j]*last[j]>=.7*slot:continue
    spend=min(cash,slot-q[j]*last[j],gap)
    if spend<100:continue
    events.append({'index':i,'column':int(j),'action':'BUY','reason':'TOPUP','synthetic_units':float((spend-1)/1.001/P[i,j]),'adjusted_price_eur':float(P[i,j]),'commission_eur':1.,'slippage_eur':float((spend-1)*.001/1.001),'tax_eur':0.,'cash_change_eur':float(-spend)});q[j]+=(spend-1)/1.001/P[i,j];basis[j]+=spend;cash-=spend;orders+=1
  eq=np.sum(q*last);levy=eq*.002/252;paid=min(cash,levy);cash-=paid
  events.append({'index':i,'action':'STAMP','amount_eur':float(levy),'cash_paid_eur':float(paid),'synthetic_unit_reduction_eur':float(levy-paid)})
  if eq>0 and levy>paid:q*=1-(levy-paid)/eq;eq-=levy-paid
  gross=cash+eq;exps[i-s]=eq/gross;maxw=max(maxw,np.max(q*last/gross));proceeds=0.;gains=0.
  for j in range(k):
   if q[j]>0:
    proc=max(0.,q[j]*last[j]*.999-1);proceeds+=proc;gains+=proc-basis[j]
  tax=.26*max(0.,gains-loss[max(0,y-2004):y-1999].sum());net=cash+proceeds-tax
  if net<=0:raise ValueError('invalid NAV')
  nav[i-s]=net
 return nav,exps,orders,maxw,writeoffs,missing,cash,q,basis,bad,last,stale,entered,loss


def advance_audited(P,raw,rank,order,mask,ex,years,s,e,state):
    nav,exp,new=advance(P,raw,rank,order,mask,ex,years,s,e,state)
    events=[]
    a=traced_kernel(P,raw,rank,order,mask,ex,years,s,e,10,True,
      *[state[x].copy() for x in ('q','basis','bad','last','stale','entered','loss')],state['cash'],events=events)
    np.testing.assert_allclose(a[0],nav,rtol=1e-12,atol=1e-8)
    np.testing.assert_allclose(a[1],exp,rtol=1e-12,atol=1e-12)
    assert a[2]==new['orders']-state['orders'] and a[4]==new['writeoffs']-state['writeoffs'] and a[5]==new['missing']-state['missing']
    assert math.isclose(a[3],new['maxw'] if new['maxw']>=state['maxw'] and a[3]>=state['maxw'] else a[3],rel_tol=1e-12,abs_tol=1e-12)
    assert math.isclose(a[6],new['cash'],rel_tol=1e-12,abs_tol=1e-8)
    for k,v in zip(('q','basis','bad','last','stale','entered','loss'),a[7:]):
        np.testing.assert_allclose(v,new[k],rtol=1e-12,atol=1e-8)
    assert sum(x['action'] in ('BUY','SELL') for x in events)==a[2]
    return nav,exp,new,events
