"""Frozen Unified V2 rules from the original audit, sector factor omitted
because independent dataset does not supply historical sector labels."""
import numpy as np
import pandas as pd

def unified(path,close,roster,eligible,factors,out,start,end):
    dates=close.index;mask=roster&eligible
    ranks={k:2*f.where(mask).rank(axis=1,pct=True)-1 for k,f in factors.items()}
    brank=2*path.where(mask).rank(axis=1,pct=True)-1
    residuals={}
    for k,x in ranks.items():
        b=brank.where(x.notna());xc=x.sub(x.mean(axis=1),axis=0);bc=b.sub(b.mean(axis=1),axis=0)
        beta=(xc*bc).sum(axis=1).div(bc.pow(2).sum(axis=1).replace(0,np.nan))
        residuals[k]=2*(xc-bc.mul(beta,axis=0)).rank(axis=1,pct=True)-1
    rows=[];cors=[];coverage=[]
    h=63;y=close.shift(-(h+1)).div(close.shift(-1)).sub(1)
    # Same nonoverlapping samples as original audit, anchored to first 2002 session.
    for i in range(dates.searchsorted(pd.Timestamp('2002-01-02')),len(dates)-h-1,h):
        d=dates[i];label_end=dates[i+h+1]
        f=pd.DataFrame({k:r.loc[d] for k,r in ranks.items()});f['base']=brank.loc[d];f['y']=y.loc[d].where(mask.loc[d])
        f=f.replace([np.inf,-np.inf],np.nan)
        coverage.append(dict(date=d,label_end=label_end,eligible=int(mask.loc[d].sum()),with_label=int(f.y.notna().sum()),complete=len(f.dropna())))
        z=f.dropna().rank(pct=True);n=len(z)
        if n<12:continue
        C=z.corr();b=z.base.to_numpy();target=z.y.to_numpy();X=np.c_[np.ones(n),b]
        yr=target-X@np.linalg.lstsq(X,target,rcond=None)[0]
        for k in factors:
            x=z[k].to_numpy();xr=x-X@np.linalg.lstsq(X,x,rcond=None)[0]
            p=float(np.corrcoef(xr,yr)[0,1]) if np.std(xr)>1e-10 and np.std(yr)>1e-10 else np.nan
            rows.append(dict(date=d,label_end=label_end,factor=k,partial_ic=p,ic=C.loc[k,'y'],n=n))
            for j in factors:cors.append((d,label_end,k,j,C.loc[k,j]))
    ic=pd.DataFrame(rows);co=pd.DataFrame(cors,columns=['date','label_end','factor','other','rho'])
    ic.to_csv(out/'ic_by_date.csv',index=False);co.to_csv(out/'correlation_by_date.csv',index=False);pd.DataFrame(coverage).to_csv(out/'factor_coverage.csv',index=False)
    score=path.copy();control=path.copy();walk=[]
    for year in range(pd.Timestamp(start).year,pd.Timestamp(end).year+1):
        begin=pd.Timestamp(f'{year}-01-01');finish=pd.Timestamp(f'{year+1}-01-01');lo=begin-pd.DateOffset(years=5)
        train=ic[(ic.date>=lo)&(ic.label_end<begin)]
        cm=co[(co.date>=lo)&(co.label_end<begin)].groupby(['factor','other']).rho.mean().unstack()
        means=train.groupby('factor').partial_ic.mean().sort_values(ascending=False,kind='stable')
        chosen=[]
        for k,val in means.items():
            g=train[train.factor==k].dropna(subset=['partial_ic'])
            if not np.isfinite(val) or val<.015 or len(g)<12 or (g.groupby(g.date.dt.year).partial_ic.mean()>0).sum()<3:continue
            if any(not np.isfinite(cm.loc[k,j]) or abs(cm.loc[k,j])>=.75 for j in chosen):continue
            chosen.append(k)
            if len(chosen)==2:break
        walk.append(dict(year=year,train_start=str(lo.date()),last_label_end=str(train.label_end.max()),train_dates=train.date.nunique(),selected=';'.join(chosen),mean_train_ic=';'.join(str(means[k]) for k in chosen)))
        if not chosen:continue
        dm=(dates>=begin)&(dates<finish)
        combined=sum(residuals[k] for k in chosen)/len(chosen)
        z=(3*(.6*brank+.4*combined)).clip(-3,3)
        score.loc[dm]=z.loc[dm].combine_first(path.loc[dm])
        control.loc[dm]=(1.8*brank).where(z.notna()).loc[dm].combine_first(path.loc[dm])
    pd.DataFrame(walk).to_csv(out/'walkforward_selection.csv',index=False)
    from unified_v3 import make_v3
    peer_mode='cap200' if out.name=='cap100' else 'cap100'
    peer=pd.read_csv(out.parents[1]/'results_unified_long'/('atlas-unified-long-'+peer_mode)/'ic_by_date.csv',parse_dates=['date','label_end'])
    variants=make_v3(path,close,mask,brank,residuals,ic,walk,out,start,end,peer)
    return score,control,variants
