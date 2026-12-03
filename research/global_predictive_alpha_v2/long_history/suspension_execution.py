"""Research-only suspension-aware execution. No presumed terminal proceeds."""
import inspect
import numpy as np

def corrected_kernel(base):
    src=inspect.getsource(base.kernel)
    def replace(old,new):
        nonlocal src
        if src.count(old)!=1:raise ValueError('kernel source mismatch: '+old)
        src=src.replace(old,new)
    replace('def kernel(','def suspension_kernel(')
    replace('initial=10000.):','initial=10000.,pocket=False):')
    replace('loss=np.zeros(40)','loss=np.zeros(100)')
    replace('maxw=0.','maxw=0.; pending=np.zeros(k,np.bool_); frozen=np.zeros(k,np.bool_); episodes=np.zeros(k,np.int64); stale_events=np.zeros(k,np.int64); delayed=np.zeros(k,np.int64); blocked=np.zeros(k,np.int64); maxstale=np.zeros(k,np.int64); lastday=np.full(k,-1,np.int64); requested=np.full(k,-1,np.int64); zero_nav=nav.copy(); frozen_value=nav.copy()')
    replace('if obs[j]:last[j]=P[i,j]','if obs[j]:last[j]=P[i,j];lastday[j]=i')
    replace('   if target==0 or not mask[d,j] or (bad[j]>=confirm and i-entered[j]>=hold_min):\n    cash,o,m=sell_num(j,q[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m\n   if q[j]>0 and stale[j]>20:q[j]=0;basis[j]=0;bad[j]=0;writeoffs+=1',
'''   maxstale[j]=max(maxstale[j],stale[j])
   if stale[j]==21:
    stale_events[j]+=1
    if pocket:frozen[j]=True
   if obs[j] and not pending[j]:frozen[j]=False
   wants=target==0 or not mask[d,j] or (bad[j]>=confirm and i-entered[j]>=hold_min)
   if wants or pending[j]:
    cash,o,m=sell_num(j,q[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m
    if o>0 and q[j]<=0:
     if pending[j]:delayed[j]+=1
     pending[j]=False;frozen[j]=False;requested[j]=-1
    elif q[j]>0:
     blocked[j]+=1
     if not pending[j]:episodes[j]+=1;requested[j]=i
     pending[j]=True
     if pocket and stale[j]>20:frozen[j]=True''')
    # Frozen claims stay in the ledger and receive no spending power.
    # Strict policy keeps original slots. Side-pocket policy is explicitly a
    # separate operational sensitivity; only frees slots, not any cash.
    src=src.replace('eq=np.sum(q*last);gross=cash+eq','eq=np.sum(np.where(frozen,0.,q*last));gross=cash+eq')
    src=src.replace('eq=np.sum(q*last);gross=cash+eq','eq=np.sum(np.where(frozen,0.,q*last));gross=cash+eq')
    replace('q[j]>0 and obs[j] and q[j]*last[j]>.25*gross','q[j]>0 and obs[j] and not pending[j] and not frozen[j] and q[j]*last[j]>.25*gross')
    replace('vals=np.where(obs,q*last,0.)','vals=np.where(obs&~pending&~frozen,q*last,0.)')
    replace('held=np.sum(q>0)','held=np.sum((q>0)&~frozen)')
    replace('gross=cash+np.sum(q*last);spend=min(cash,gross*target/n,max(0.,gross*target-np.sum(q*last)))','gross=cash+np.sum(np.where(frozen,0.,q*last));spend=min(cash,gross*target/n,max(0.,gross*target-np.sum(np.where(frozen,0.,q*last))))')
    replace('if q[j]<=0 or not obs[j]:continue','if q[j]<=0 or not obs[j] or pending[j] or frozen[j]:continue')
    # Preserve the frozen original levy and in-kind accounting proxy across all
    # claims; the investable-equity exclusion above is only for order sizing.
    replace('nav[i-s]=net','''nav[i-s]=net
  mark=np.sum(np.where((q>0)&~obs,q*last,0.));frozen_value[i-s]=mark
  liquid_proceeds=0.;liquid_gains=0.
  for j in range(k):
   if q[j]>0 and obs[j]:
    proc=max(0.,q[j]*last[j]*.999-1);liquid_proceeds+=proc;liquid_gains+=proc-basis[j]
  zero_nav[i-s]=cash+liquid_proceeds-.26*max(0.,liquid_gains-loss[max(0,y-2004):y-1999].sum())''')
    replace('return nav,exps,orders,maxw,writeoffs,missing','return nav,exps,orders,maxw,writeoffs,missing,zero_nav,frozen_value,episodes,stale_events,delayed,blocked,maxstale,q,basis,last,lastday,requested,pending,frozen')
    sell=inspect.getsource(base.sell_num)
    old='if net<=0:return cash,0,0'
    if sell.count(old)!=1:raise ValueError('sale source mismatch')
    # A real observed full sale whose proceeds do not cover the fee can
    # settle only if existing cash covers the shortfall. No fabricated cash.
    sell=sell.replace(old,'if net<=0 and (amt<q[j] or cash+net<0):return cash,0,1')
    ns=dict(base.__dict__);exec(sell,ns);exec(src,ns)
    return ns['suspension_kernel']
