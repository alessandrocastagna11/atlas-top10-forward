"""Matched execution proof on observed dates using archived Alpha rankings.

The observed common bundle supplies adjusted EUR prices and raw availability.
Actual live orders are never replaced with synthetic adjusted-unit orders.
"""
import json,sys,datetime as dt
from pathlib import Path
from zipfile import ZipFile
import numpy as np,pandas as pd
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'alpha'))
from research.global_predictive_alpha_v2.recovered.replay_v2 import kernel
from research.global_predictive_alpha_v2.forward_kernel import advance,empty_state,serialize,deserialize,assess_live_migration
forward=ROOT/'confidence/strict_shadow/v4_exact_source/forward'
status=json.loads((forward/'latest_status.json').read_text())
desc=status['shared_input']
# Locate the pinned bundle by the verified descriptor hash, not filename guess.
import hashlib
archives=[p for p in forward.rglob('*.zip') if hashlib.sha256(p.read_bytes()).hexdigest()==desc['sha256']]
assert len(archives)==1,'Required shared snapshot not found'
with ZipFile(archives[0]) as z:
    manifest=json.loads(z.read('manifest.json'))
    frames={}
    for i,s in enumerate(manifest['frame_symbols']):
        v=json.loads(z.read('frames/'+str(i)+'.json'))
        frames[s]=pd.DataFrame(v['rows'],index=pd.DatetimeIndex(v['index']),columns=v['columns'])
days=pd.DatetimeIndex(['2026-12-02','2026-12-03','2026-12-04'])
signals=[json.loads((ROOT/'alpha/alpha_v2_live/signals'/f'{d.date()}.json').read_text()) for d in days]
symbols=sorted(set(r['symbol'] for sig in signals for r in sig['ranking']))
P=np.full((3,len(symbols)),np.nan);raw=P.copy();rank=P.copy();mask=np.zeros(P.shape,dtype=bool)
for j,s in enumerate(symbols):
    f=frames[s];currency=f['quote_currency'].iloc[-1]
    fx=pd.Series(1.,index=days) if currency=='EUR' else frames['EUR'+currency+'=X']['adj_close'].astype(float).reindex(days)
    P[:,j]=f['adj_close'].astype(float).reindex(days).div(fx).to_numpy()
    raw[:,j]=f['raw_close'].astype(float).reindex(days).div(fx).to_numpy()
for i,sig in enumerate(signals):
    rows={r['symbol']:r for r in sig['ranking']}
    for j,s in enumerate(symbols):
        if s in rows:
            mask[i,j]=True
            if rows[s]['rank'] is not None:rank[i,j]=rows[s]['rank']
order=np.argsort(np.where(np.isfinite(rank),rank,np.inf),axis=1)
years=days.year.to_numpy(dtype=np.int64)
args=(P,raw,rank,order,mask,np.ones(len(days)),years)
reference=kernel(*args,1,2,10,True)
state=empty_state(len(symbols));nav=[];exposure=[]
for i in (1,2):
    a,b,state=advance(*args,i,i,state)
    state=deserialize(serialize(state));nav.extend(a);exposure.extend(b)
np.testing.assert_allclose(nav,reference[0],rtol=1e-12,atol=1e-8)
np.testing.assert_allclose(exposure,reference[1],rtol=1e-12,atol=1e-12)
assert state['orders']==reference[2] and state['writeoffs']==reference[4] and state['missing']==reference[5]
actual=json.loads((ROOT/'alpha/alpha_v2_live/state.json').read_text())
report={'scope':'ACTUAL_ARCHIVED_RANKS_AND_SHARED_ADJUSTED_EUR_PRICE_PANEL_RESEARCH_RESET',
    'dates':[str(d.date()) for d in days[1:]],'symbols':len(symbols),'orders':state['orders'],
    'max_nav_delta_eur':float(np.max(np.abs(np.asarray(nav)-reference[0]))),
    'nav_net_eur':nav,'cash_eur':state['cash'],'missing_execution':state['missing'],
    'writeoffs':state['writeoffs'],'migration':assess_live_migration(actual),
    'release_authorized':False,'historical_pit_certified':False,
    'notes':['Synthetic reset, not the existing actual PAPER portfolio','Observed rank from archived signals, not recalculated full historical PIT ranking','Same adjusted price and FX inputs for both kernels']}
Path('alpha_equivalence.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
