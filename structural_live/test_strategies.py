import unittest
from types import SimpleNamespace
import numpy as np,pandas as pd
from scipy.optimize import minimize
from strategies import ensemble_score,robust_weights,install

class FrozenChallengerTests(unittest.TestCase):
    def test_exact_ensemble_formula_and_no_recent_or_future_data(self):
        dates=pd.bdate_range('2024-01-01',periods=320)
        rng=np.random.default_rng(42)
        cols=['A','B','C','G::D','G::E','G::F']
        close=pd.DataFrame(np.exp(rng.normal(0,.01,(320,6)).cumsum(0))*100,index=dates,columns=cols)
        path=pd.DataFrame(.5,index=dates,columns=cols)
        mem=path.notna()
        def z(x):return x.sub(x.mean(axis=1),axis=0).div(x.std(axis=1),axis=0)
        got=ensemble_score(path,close,mem,z)
        ref=pd.DataFrame(index=dates,columns=cols,dtype=float)
        for group in (cols[:3],cols[3:]):
            ref[group]=sum(z(np.log(close[group]).shift(21)-np.log(close[group]).shift(h)) for h in (63,126,252))/3
        pd.testing.assert_frame_equal(got,(.6*path+.4*ref).clip(-3,3))
        altered=close.copy();altered.iloc[-21:]*=30
        pd.testing.assert_frame_equal(got,ensemble_score(path,altered,mem,z))
        mem.loc[dates[-1],'A']=False
        self.assertTrue(np.isnan(ensemble_score(path,close,mem,z).iloc[-1]['A']))
    def test_robust_projection_matches_constrained_optimizer(self):
        date=pd.Timestamp('2026-11-30')
        names=['A','B','C','D','E','F']
        sectors=dict(zip(names,['X','X','X','Y','Y','Z']))
        model=SimpleNamespace(pr_regime=pd.Series(1.,index=[date]),pr_t8=pd.Series(1.,index=[date]),v1=SimpleNamespace(TICKER_TO_SECTOR=sectors))
        inc=SimpleNamespace(BULL_FLOOR=.0,BULL_THRESHOLD=.75,MAX_EXPOSURE=1.)
        cfg=SimpleNamespace(maximum_position_weight=.15,maximum_sector_weight=.30)
        relative=pd.Series([.4,.2,.1,.15,.1,.05],index=names);strength=dict(zip(names,np.linspace(0,1,6)))
        w=robust_weights(relative,.68,cfg,date,model,inc,strength)
        r=(.5*relative+.5/6)*np.exp(.35*(2*pd.Series(strength)-1));target=r/r.sum()*.68
        cons=[{'type':'eq','fun':lambda x:x.sum()-.68}]
        for sec in set(sectors.values()):
            ids=[i for i,t in enumerate(names) if sectors[t]==sec]
            cons.append({'type':'ineq','fun':lambda x,ids=ids:.30-x[ids].sum()})
        result=minimize(lambda x:np.square(x-target.to_numpy()).sum(),np.full(6,.68/6),bounds=[(0,.15)]*6,constraints=cons,method='SLSQP',options={'ftol':1e-12})
        self.assertTrue(result.success)
        np.testing.assert_allclose(w.to_numpy(),result.x,atol=2e-6)
        self.assertAlmostEqual(w.sum(),.68)
    def test_robust_install_does_not_change_score_or_alpha(self):
        model=SimpleNamespace(path_score=object(),expected_alpha=object(),callbacks=lambda f: (None,None,{},[]))
        score,alpha=model.path_score,model.expected_alpha
        self.assertIs(install(model,None,'robust'),model)
        self.assertIs(model.path_score,score);self.assertIs(model.expected_alpha,alpha)

if __name__=='__main__':unittest.main()
