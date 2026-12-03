"""Research challenger: frozen V2 free replay with sector limits.
Uses the recovered baseline kernel, without modifying it.
Run with the private replay seed and two original archives.
"""
import argparse, sys, pathlib, numpy as np, pandas as pd, zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base

def build_kernel():
    src=pathlib.Path(base.__file__).read_text()
    fn=src[src.index('@njit\ndef kernel'):src.index('\ndef pct')]
    fn=fn.replace('def kernel(','def capped_kernel(').replace('initial=10000.):','initial=10000.,sector=np.zeros(1,np.int64),max_names=10,cap=1.,trim_band=.05):').replace('maxw=0.','maxw=0.;secmax=nav.copy();nhhi=nav.copy();violations=0')
    fn=fn.replace('  if target>0:\n   for j in range(k):','  if target>0:\n   if cap<1.:\n    for sec in range(11):\n     for _ in range(n):\n      eq=np.sum(q*last);gross=cash+eq;sv=np.sum(np.where(sector==sec,q*last,0.))\n      if sv<=(cap+trim_band)*gross:break\n      vals=np.where((sector==sec)&obs,q*last,0.);j=np.argmax(vals);v=min(vals[j],sv-cap*gross)\n      if v<100:break\n      cash,o,m=sell_num(j,v/last[j],i,y,P,obs,q,basis,bad,loss,cash);orders+=o;missing+=m\n      if o==0:break\n   for j in range(k):',1)
    fn=fn.replace('   for j in order[d,:n]:\n    if held>=n:break\n    if not np.isfinite(rank[d,j]) or q[j]>0 or not obs[j]:continue','   considered=0\n   for j in order[d]:\n    if held>=n or considered>=n:break\n    if not np.isfinite(rank[d,j]):break\n    if q[j]<=0 and np.sum((sector==sector[j])&(q>0))>=max_names:continue\n    if q[j]<=0 and cap<1. and np.sum(np.where(sector==sector[j],q*last,0.))>=cap*(cash+np.sum(q*last))-100:continue\n    considered+=1\n    if q[j]>0 or not obs[j]:continue')
    fn=fn.replace('    if spend<100:continue','    if cap<1.:spend=min(spend,max(0.,cap*gross-np.sum(np.where(sector==sector[j],q*last,0.))))\n    if spend<100:continue')
    fn=fn.replace('  nav[i-s]=net','  nav[i-s]=net\n  secval=np.zeros(11)\n  for j in range(k):secval[sector[j]]+=q[j]*last[j]\n  secmax[i-s]=np.max(secval)/gross\n  nhhi[i-s]=np.sum((secval/eq)**2) if eq>0 else 0.\n  if secmax[i-s]>cap+trim_band+1e-10:violations+=1').replace('return nav,exps,orders,maxw,writeoffs,missing','return nav,exps,orders,maxw,writeoffs,missing,secmax,nhhi,violations')
    ns=dict(base.__dict__);exec(fn,ns);return ns['capped_kernel']

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=pathlib.Path,required=True)
    p.add_argument('--usa',type=pathlib.Path,required=True)
    p.add_argument('--global-archive',type=pathlib.Path,required=True)
    p.add_argument('--out',type=pathlib.Path,required=True)
    a=p.parse_args()
    kernel=build_kernel()
    with zipfile.ZipFile(a.usa) as z:us=pd.read_csv(z.open(next(n for n in z.namelist() if n.endswith('sector_mapping.csv'))))
    with zipfile.ZipFile(a.global_archive) as z:gl=pd.read_csv(z.open('global_top200_annual_pit.csv'))
    secnames=['Energy','Basic Materials','Industrials','Consumer Cyclical','Consumer Defensive','Healthcare','Financial Services','Technology','Communication Services','Utilities','Real Estate'];code={s:i for i,s in enumerate(secnames)};usc={r.ticker:code[secnames[int(r.gsector)//5-2]] for r in us.itertuples()};gc={'G::'+r.issuer_key:code[r.marketcap_text] for r in gl.itertuples()}
    x=np.load(a.seed,allow_pickle=False);days=pd.DatetimeIndex(x['days']);P=x['P'];raw=np.where(x['raw_valid'],1.,np.nan);mask=x['Atlas100plus200'];F=pd.DataFrame(P).ffill(limit=5);M=.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1);score=.5*base.pct(x['H'],mask)+.5*base.pct(M.to_numpy(),mask);rank=pd.DataFrame(np.where(mask,score,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy();order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1);sector=np.array([{**usc,**gc}[c] for c in x['cols']],np.int64);years=days.year.to_numpy();ex=np.ones(len(days));print('mapping',len(sector),np.bincount(sector),flush=True)
    windows=[('full','2012-02-01','2025-11-28'),('early','2012-02-01','2016-12-30'),('mid','2017-01-03','2020-12-31'),('recent','2021-01-04','2025-11-28')]
    rows=[]
    for name,m,c in [('baseline',10,1.),('max5_names',5,1.),('max4_names',4,1.),('max3_names',3,1.),('max5_weight50',5,.5),('max4_weight40',4,.4),('max3_weight30',3,.3)]:
        for label,start,end in windows:
            s=days.searchsorted(start);e=days.searchsorted(end,side='right')-1
            nav,w,o,mw,wo,missing,secmax,hhi,viol=kernel(P,raw,rank,order,mask,ex,years,s,e,10,True,sector=sector,max_names=m,cap=c)
            if name=='baseline':
                orig=base.kernel(P,raw,rank,order,mask,ex,years,s,e,10,True)
                assert np.max(np.abs(orig[0]-nav))<1e-7 and orig[2]==o
                if label=='full':assert abs(nav[-1]-68686.75567370452)<1e-7 and o==604
            dur=(days[e]-days[s]).days/365.25;v=np.r_[10000,nav];cagr=100*((v[-1]/10000)**(1/dur)-1);dd=100*np.min(v/np.maximum.accumulate(v)-1)
            row=dict(name=name,window=label,cagr=cagr,dd=dd,orders=int(o),orders_month=o/(12*dur),final=v[-1],avg_exposure=w.mean()*100,avg_top_sector=secmax.mean()*100,max_sector=secmax.max()*100,avg_hhi=hhi.mean(),violations=int(viol),volatility=np.std(np.diff(v)/v[:-1],ddof=1)*np.sqrt(252)*100)
            rows.append(row);print(row,flush=True)
        a.out.parent.mkdir(parents=True,exist_ok=True)
        pd.DataFrame(rows).to_csv(a.out,index=False)
if __name__=='__main__':main()
