"""Stateful form of recovered/replay_v2.kernel, research and PAPER candidate only.

The loop body is intentionally unchanged. Inputs are adjusted EUR total-return
units, not executable raw share prices. Persisted state is explicitly synthetic.
Keep recovered reference frozen; CI checks the loop identity and numerical parity.
"""
from __future__ import annotations
import numpy as np
from numba import njit
import math
from .recovered.replay_v2 import sell_num

@njit
def advance_kernel(P,raw,rank,order,mask,ex,years,s,e,n,protect,
                   q,basis,bad,last,stale,entered,loss,cash,
                   buffer=2.5,confirm=10,band=.10,hold_min=0):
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
 return nav,exps,orders,maxw,writeoffs,missing,cash,q,basis,bad,last,stale,entered,loss

def empty_state(k,initial=10000.):
    return {'q':np.zeros(k),'basis':np.zeros(k),'bad':np.zeros(k,np.int64),
            'last':np.zeros(k),'stale':np.zeros(k,np.int64),
            'entered':np.zeros(k,np.int64),'loss':np.zeros(40),'cash':float(initial),
            'last_index':None,'orders':0,'writeoffs':0,'missing':0,'maxw':0.}

def advance(P,raw,rank,order,mask,ex,years,s,e,state,*,minimum=100.):
    """Continue the exact free reference profile. Never mutate the caller's state.
    No alternative minimum is silently accepted: that is a different backtest.
    """
    if minimum!=100.:raise ValueError('REFERENCE_ALPHA_MINIMUM_IS_100')
    if not (1<=s<=e<len(P)) or not np.all((years[s:e+1]>=2000)&(years[s:e+1]<2040)):
        raise ValueError('INVALID_OR_UNSUPPORTED_SESSION_RANGE')
    if state['last_index'] is not None and s!=state['last_index']+1:
        raise ValueError('NONCONTIGUOUS_SESSION_NO_BACKFILL')
    k=P.shape[1]
    if any(len(state[x])!=k for x in ('q','basis','bad','last','stale','entered')) or len(state['loss'])!=40:
        raise ValueError('STATE_UNIVERSE_MISMATCH')
    if not np.isfinite(state['cash']) or state['cash']<0 or any(not np.isfinite(state[x]).all() for x in ('q','basis','last','loss')):
        raise ValueError('INVALID_FINANCIAL_STATE')
    out=advance_kernel(P,raw,rank,order,mask,ex,years,s,e,10,True,
      *[state[x].copy() for x in ('q','basis','bad','last','stale','entered','loss')],state['cash'])
    nav,exp,orders,maxw,writeoffs,missing,cash,*arrays=out
    new=dict(zip(('q','basis','bad','last','stale','entered','loss'),arrays))
    new.update(cash=float(cash),last_index=e,orders=state['orders']+int(orders),
        maxw=max(state['maxw'],float(maxw)),writeoffs=state['writeoffs']+int(writeoffs),missing=state['missing']+int(missing))
    return nav,exp,new

def serialize(state):
    return {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in state.items()}

def deserialize(state):
    return {k:np.asarray(v,dtype=np.int64 if k in ('bad','stale','entered') else float) if isinstance(v,list) else v for k,v in state.items()}

def assess_live_migration(ledger):
    """Never reinterpret actual share lots, pending plans or accrued tax as
    adjusted synthetic units without a separately verified conversion bridge.
    """
    return {'status':'BLOCKED_PENDING_ORDERS' if ledger['pending'] else
              'BLOCKED_RAW_TO_TOTAL_RETURN_BRIDGE' if ledger['positions'] else
              'CASH_ONLY_SEED_REQUIRES_PROSPECTIVE_ATTESTATION',
            'cash_eur':ledger['cash_eur'],'positions':len(ledger['positions']),
            'orders':len(ledger['orders']),'pending':len(ledger['pending']),
            'stamp_accrued_eur':ledger['stamp_eur'],'real_money_orders':0,
            'release_authorized':False}
