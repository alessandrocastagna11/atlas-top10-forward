"""Original Atlas frozen EUR panel; fixed rules shared with historical experiment."""
import argparse,sys,json
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'recovered'))
import replay_v2 as base
from hybrid_calendar_execution import last_quote_kernel
from hybrid_1972_factors import confidence_regime
from alpha_protection import windows,run_universe,save_summary

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--panel',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with np.load(a.panel,allow_pickle=False) as z:d={k:z[k] for k in z.files}
    days=pd.DatetimeIndex(d['days']);P=d['P'];raw=d['raw'];W=d['W'];years=days.year.to_numpy()
    start=days.searchsorted('2012-02-01');end=days.searchsorted('2025-11-28',side='right')-1
    mom=.5*d['Mom12']+.5*d['Mom6'];ones=np.ones(len(days))
    # Verify original free replay first, then use matched execution for challengers.
    parent=d['Atlas100plus200']
    if 'Global100' in d:parent=parent|d['Global100']
    m=d['Atlas100plus200'];sc=.5*base.pct(d['H'],m)+.5*base.pct(mom,m)
    rank=pd.DataFrame(np.where(m,sc,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy()
    order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
    nv,xp,oc,*_=base.kernel(P,raw,rank,order,m,ones,years,start,end,10,True)
    assert np.isclose(nv[-1],68686.75567370452,rtol=1e-8) and oc==604,(nv[-1],oc)
    # Benchmark history may contain initial missing values; preserve only past observed values.
    W=pd.Series(W).ffill().to_numpy()
    assert np.isfinite(W[start-1:end+1]).all()
    ex=confidence_regime(P,W,parent,days)
    win=windows(days,start,end,13,stress=(2016,2021))
    # Original frozen panel: parent roster is only the reconstructed union, not true delisting proof.
    revised=last_quote_kernel(base);rows=[]
    wanted=('USA100','Global100','Atlas100plus100','Atlas100plus200')
    avail=[u for u in wanted if u in d]
    manifest=dict(status='RUNNING',available=avail,missing=[u for u in wanted if u not in d],baseline_final=float(nv[-1]),baseline_orders=int(oc),windows=len(win),limits=['Frozen original derived EUR panel, not exact original live Confidence70; common new simulator uses 35-day position lock, original baseline uses no lock.','Off-union stale recovery is only a terminal approximation, not proof of delisting. Raw quote magnitudes unavailable.','No sector taxonomy, correlation cap on candidates only, no actual sector constraint. No independent OOS.','Passivo in this run is 60/30/10 global blend proxy, not SPY, synthetic costs.'])
    (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    for uni in avail:
        m=d[uni];sc=.5*base.pct(d['H'],m)+.5*base.pct(mom,m)
        rank=pd.DataFrame(np.where(m,sc,np.nan)).rank(axis=1,ascending=False,method='first').to_numpy(np.float32)
        order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1).astype(np.int32)
        rows.extend(run_universe(a.out,uni,days,P,raw,m,parent,rank,order,ex,revised,win,0))
        save_summary(a.out,rows,days,win,W)
    manifest.update(status='COMPLETED_ORIGINAL_PANEL_DIAGNOSTIC_NOT_CERTIFIED',rows=len(rows))
    (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
