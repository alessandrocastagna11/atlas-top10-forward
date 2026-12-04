"""Approximate terminal settlement, research only; never backdate a fill."""
import inspect
import numpy as np

def last_quote_kernel(base):
    src=inspect.getsource(base.kernel)
    def replace(old,new):
        nonlocal src
        if src.count(old)!=1:raise ValueError('kernel source mismatch: '+old)
        src=src.replace(old,new)
    replace('def kernel(','def proxy_kernel(')
    replace('initial=10000.):','initial=10000.,full_member=None,recovery=1.,wait=21,review_every=1,dayord=None,hold_calendar=0):')
    replace('loss=np.zeros(40)','loss=np.zeros(100)')
    replace('maxw=0.','maxw=0.;lastday=np.full(k,-1,np.int64);events=np.empty(((e-s+1)*n,10));ne=0')
    replace('if obs[j]:last[j]=P[i,j]','if obs[j]:last[j]=P[i,j];lastday[j]=i')
    replace('if target==0 or not mask[d,j] or (bad[j]>=confirm and i-entered[j]>=hold_min):','if target==0 or not mask[d,j] or ((i-s)%review_every==0 and bad[j]>=confirm and i-entered[j]>=hold_min and (hold_calendar==0 or dayord[i]-dayord[entered[j]]>=hold_calendar)):')
    replace('   for j in order[d,:n]:','   for j in order[d,:n]:\n    if (i-s)%review_every!=0:break')
    replace('   for j in order[d,:max(n,math.ceil(buffer*n))]:','   for j in order[d,:max(n,math.ceil(buffer*n))]:\n    if (i-s)%review_every!=0:break')
    # Only an actual departure from the parent index (not the cap-filtered
    # roster), plus consecutive missing sessions, permits estimated recovery.
    # No future prices or knowledge of a subsequent permanent delisting used.
    replace('   if q[j]>0 and stale[j]>20:q[j]=0;basis[j]=0;bad[j]=0;writeoffs+=1',
'''   if q[j]>0 and stale[j]>=wait and not full_member[d,j] and not obs[j]:
    gross_recovery=q[j]*last[j]*recovery
    net=max(0.,gross_recovery*.999-1.)
    old=basis[j];gain=net-old;tax=0.
    if gain<0:loss[y-2000]+=-gain
    else:
     for yy in range(max(0,y-2004),y-2000+1):
      use=min(loss[yy],gain);loss[yy]-=use;gain-=use
     tax=.26*gain
    events[ne,0]=i;events[ne,1]=j;events[ne,2]=lastday[j];events[ne,3]=q[j];events[ne,4]=last[j];events[ne,5]=old;events[ne,6]=gross_recovery;events[ne,7]=net;events[ne,8]=tax;events[ne,9]=stale[j];ne+=1
    cash+=net-tax;q[j]=0.;basis[j]=0.;bad[j]=0;stale[j]=0;orders+=1''')
    replace('return nav,exps,orders,maxw,writeoffs,missing','return nav,exps,orders,maxw,writeoffs,missing,events[:ne],q,basis,last,lastday,stale')
    sell=inspect.getsource(base.sell_num)
    if sell.count('if net<=0:return cash,0,0')!=1:raise ValueError('sale source mismatch')
    # Retain exact legacy sale behavior and count failed below-fee attempts.
    sell=sell.replace('if net<=0:return cash,0,0','if net<=0:return cash,0,1')
    ns=dict(base.__dict__);exec(sell,ns);exec(src,ns)
    return ns['proxy_kernel']
