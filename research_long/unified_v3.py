"""Research-only V3: confidence-gated residual ranks, ridge and peer agreement.
All fits use trailing five years and labels ending strictly before fit date.
No future data, no search over hyperparameters. Each cross-section weighted equally.
"""
import numpy as np
import pandas as pd

def corr(a,b):
    if len(a)<12 or np.std(a)<1e-10 or np.std(b)<1e-10:return np.nan
    return float(np.corrcoef(a,b)[0,1])

def confidence(values):
    x=np.asarray(values,dtype=float);x=x[np.isfinite(x)]
    if len(x)<8:return 0.
    sd=x.std(ddof=1)
    if sd<1e-10:return 0.
    # Require positive t statistic above 1; full 40% weight at t>=3.
    return float(np.clip((x.mean()*np.sqrt(len(x))/sd-1)/2,0,1))

def fit_ridge(blocks,keys,penalty=.25):
    if not keys or len(blocks)<8:return None
    ids=keys
    C=np.mean([x[:,ids].T@x[:,ids]/len(x) for _,_,x,y in blocks],axis=0)
    b=np.mean([x[:,ids].T@y/len(x) for _,_,x,y in blocks],axis=0)
    beta=np.linalg.solve(C+penalty*np.eye(len(ids)),b)
    return beta

def make_v3(path,close,mask,brank,residuals,ic,walk,out,start,end,peer):
    names=list(residuals);dates=path.index
    y=close.shift(-64).div(close.shift(-1)).sub(1)
    blocks=[]
    for d,le in ic[['date','label_end']].drop_duplicates().itertuples(index=False,name=None):
        f=pd.DataFrame({k:r.loc[d] for k,r in residuals.items()})
        f['b']=brank.loc[d];f['y']=y.loc[d].where(mask.loc[d])
        f=f.replace([np.inf,-np.inf],np.nan).dropna()
        if len(f)<12:continue
        X=f[names].to_numpy(dtype=float);b=f.b.to_numpy(dtype=float)
        yy=2*f.y.rank(pct=True).to_numpy()-1
        D=np.c_[np.ones(len(b)),b]
        X=X-D@np.linalg.lstsq(D,X,rcond=None)[0]
        yy=yy-D@np.linalg.lstsq(D,yy,rcond=None)[0]
        blocks.append((d,le,X,yy))
    # Float32 storage; no change in underlying incumbent score if no signal.
    scores={k:path.copy() for k in ['V3_CONFIDENCE','V3_RIDGE','V3_PEER']}
    audit=[]
    def apply(tag,year,keys,weights,conf,validation_n,method):
        audit.append(dict(year=year,variant=tag,factors=';'.join(keys),
            coefficients=';'.join(f'{v:.8g}' for v in weights),confidence=conf,
            max_incremental_weight=.4*conf,validation_dates=validation_n,method=method))
        if conf<=0 or not keys:return
        dm=(dates>=pd.Timestamp(f'{year}-01-01'))&(dates<pd.Timestamp(f'{year+1}-01-01'))
        if not dm.any():return
        raw=sum(float(w)*residuals[k].loc[dm] for k,w in zip(keys,weights))
        # Residualize again to remove base rank dependence introduced by reranking.
        if tag!='V3_CONFIDENCE':
            b=brank.loc[dm].where(raw.notna());xc=raw.sub(raw.mean(axis=1),axis=0);bc=b.sub(b.mean(axis=1),axis=0)
            slope=(xc*bc).sum(axis=1).div(bc.pow(2).sum(axis=1).replace(0,np.nan))
            raw=xc-bc.mul(slope,axis=0)
        signal=(2*raw.rank(axis=1,pct=True)-1) if tag!='V3_CONFIDENCE' else raw
        w=.4*conf
        # Mix with the actual base score, not a rescaled rank; exact fallback.
        z=((1-w)*path.loc[dm]+3*w*signal).clip(-3,3)
        scores[tag].loc[dm]=z.combine_first(path.loc[dm])
    for year in range(pd.Timestamp(start).year,pd.Timestamp(end).year+1):
        begin=pd.Timestamp(f'{year}-01-01');lo=begin-pd.DateOffset(years=5)
        train=[b for b in blocks if lo<=b[0] and b[1]<begin]
        wrow=next((x for x in walk if x['year']==year),{})
        selected=[k for k in wrow.get('selected','').split(';') if k]
        # V3.1 confidence for the pre-existing V2 selections. In-sample,
        # conservative shrinkage but not independent validation.
        ids=[names.index(k) for k in selected]
        vals=[corr(x[:,ids].mean(axis=1),yy) for _,_,x,yy in train] if ids else []
        apply('V3_CONFIDENCE',year,selected,[1/len(ids)]*len(ids) if ids else [],confidence(vals),len(vals),'training IC shrinkage')
        for tag in ['V3_RIDGE','V3_PEER']:
            keys=names.copy()
            if tag=='V3_PEER':
                # Require sign-consistent peer IC for the same available history.
                # Peer dataset is overlapping (not an independent market).
                p=peer[(peer.date>=lo)&(peer.label_end<begin)].groupby('factor').partial_ic.mean()
                own=ic[(ic.date>=lo)&(ic.label_end<begin)].groupby('factor').partial_ic.mean()
                keys=[k for k in names if np.isfinite(own.get(k,np.nan)) and np.isfinite(p.get(k,np.nan)) and own[k]*p[k]>0]
            ids=[names.index(k) for k in keys]
            vals=[]
            # Prequential fit: every validation date is strictly after all labels in its fit.
            # Peer mask chosen at year boundary; recompute at each validation cutoff below.
            for d,le,x,yy in train:
                past=[b for b in train if b[1]<d]
                val_ids=ids
                if tag=='V3_PEER':
                    op=ic[(ic.date>=lo)&(ic.label_end<d)].groupby('factor').partial_ic.mean()
                    pp=peer[(peer.date>=lo)&(peer.label_end<d)].groupby('factor').partial_ic.mean()
                    val_ids=[i for i,k in enumerate(names) if np.isfinite(op.get(k,np.nan)) and np.isfinite(pp.get(k,np.nan)) and op[k]*pp[k]>0]
                beta=fit_ridge(past,val_ids)
                if beta is not None:vals.append(corr(x[:,val_ids]@beta,yy))
            beta=fit_ridge(train,ids)
            c=confidence(vals) if beta is not None else 0.
            # Normalize L1 to avoid inadvertently amplifying scale.
            if beta is not None and np.abs(beta).sum()>1e-12:beta=beta/np.abs(beta).sum()
            else:c=0.;beta=np.zeros(len(keys))
            apply(tag,year,keys,beta,c,len(vals),'purged prequential ridge, penalty .25')
    pd.DataFrame(audit).to_csv(out/'v3_weights.csv',index=False)
    return scores
