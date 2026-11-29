"""Frozen challenger transformations from Full_Atlas_2_0_audit, no new factor."""
from __future__ import annotations
from types import MethodType
import numpy as np
import pandas as pd
from scipy.optimize import brentq

def ensemble_score(path,close,membership,zscore):
    logp=np.log(close.where(close>0))
    ensemble=pd.DataFrame(index=path.index,columns=path.columns,dtype=float)
    for names in ([t for t in path.columns if not t.startswith('G::')],
                  [t for t in path.columns if t.startswith('G::')]):
        if names:
            z=[zscore((logp[names].shift(21)-logp[names].shift(h)).where(membership[names])) for h in (63,126,252)]
            ensemble[names]=sum(z)/3
    return (.6*path+.4*ensemble).clip(-3,3).where(membership)

def robust_weights(relative,exposure,cfg,decision_date,model,inc,strength):
    if decision_date is None:raise AssertionError('decision_date required')
    tickers=relative.index.tolist()
    if not tickers or exposure<=0:return pd.Series(dtype=float)
    state=float(model.pr_regime.loc[decision_date])*float(model.pr_t8.loc[decision_date]);desired=float(exposure)
    if inc.BULL_FLOOR>0 and state>=inc.BULL_THRESHOLD and desired<inc.BULL_FLOOR:desired=inc.BULL_FLOOR
    desired=min(desired,inc.MAX_EXPOSURE)
    sv=np.array([strength.get(t,.5) for t in tickers])
    raw_relative=.5*relative.to_numpy(float)+.5/len(tickers)
    rv=raw_relative*np.exp(.35*(2*sv-1))
    rv=rv/rv.sum() if rv.sum()>0 else np.full(len(rv),1/len(rv))
    caps=np.full(len(tickers),cfg.maximum_position_weight)
    sectors=sorted({model.v1.TICKER_TO_SECTOR[t] for t in tickers})
    locs=[np.array([i for i,t in enumerate(tickers) if model.v1.TICKER_TO_SECTOR[t]==sec]) for sec in sectors]
    feas=min(desired,float(caps.sum()),sum(min(cfg.maximum_sector_weight,float(caps[g].sum())) for g in locs),inc.MAX_EXPOSURE)
    target=rv*feas
    def root_for(y,c,total):
        if total>=c.sum()-1e-12:return float(np.min(y-c)-1.)
        if total<=1e-12:return float(np.max(y)+1.)
        return brentq(lambda a:float(np.clip(y-a,0,c).sum()-total),float(np.min(y-c)-1),float(np.max(y)+1),xtol=1e-13)
    thresholds=[root_for(target[g],caps[g],min(cfg.maximum_sector_weight,float(caps[g].sum()))) for g in locs]
    def project(lam):
        out=np.zeros(len(tickers))
        for g,b in zip(locs,thresholds):out[g]=np.clip(target[g]-max(lam,b),0,caps[g])
        return out
    lo=float(np.min(target-caps)-2);hi=float(np.max(target)+2)
    w=project(lo) if project(lo).sum()<=feas+1e-11 else project(brentq(lambda a:float(project(a).sum()-feas),lo,hi,xtol=1e-13))
    assert abs(w.sum()-feas)<1e-8 and all(w[g].sum()<=cfg.maximum_sector_weight+1e-8 for g in locs) and (w<=caps+1e-8).all()
    return pd.Series(w,index=tickers)

def install(model,lm,mode):
    if mode=='ensemble40':
        # The archived challenger keeps the original alpha calibration.
        model.path_score=ensemble_score(model.path_score,model.features.close_eur,model.membership,lm.v1.robust_cross_sectional_z)
    elif mode=='robust':
        original=model.callbacks
        def callbacks(self,fundamental_score=None):
            choose,_,gate,audit=original(fundamental_score)
            strength={}
            def select(date,score_row,rank_row,eligible_row,positions,cfg):
                chosen=choose(date,score_row,rank_row,eligible_row,positions,cfg)
                strength.clear()
                if chosen:
                    values=pd.Series({t:float(score_row.get(t,np.nan)) for t in chosen}).replace([np.inf,-np.inf],np.nan)
                    pct=values.rank(method='average',pct=True)
                    if len(pct)>1 and pct.max()>pct.min():pct=(pct-pct.min())/(pct.max()-pct.min())
                    else:pct=pct*0+.5
                    strength.update({t:float(pct[t]) for t in chosen})
                return chosen
            def weights(relative,exposure,cfg,decision_date=None):
                out=robust_weights(relative,exposure,cfg,decision_date,self,lm.inc,strength)
                audit.append({'decision_date':decision_date,'allocator_target_exposure':float(out.sum())})
                return out
            return select,weights,gate,audit
        model.callbacks=MethodType(callbacks,model)
    else:raise ValueError('Unknown challenger')
    return model
