"""Apply V9.1 A/B to frozen Atlas EUR reconstructed baseline. Research only."""
from pathlib import Path
import argparse, hashlib, json, zipfile, tempfile, warnings
from dataclasses import replace
import numpy as np
import pandas as pd
from panel import build_panels, variants, centered_rank
warnings.filterwarnings('ignore')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(2**20),b''):h.update(chunk)
    return h.hexdigest()
parser=argparse.ArgumentParser()
parser.add_argument('archive',type=Path)
parser.add_argument('events',type=Path,help='surprises.csv, with manifest.json in the same folder')
parser.add_argument('universe',choices=['USA100','GLOBAL'])
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args()
archive_hash='671bcc0cf48afa294d3de9a710e3e5c70cfb3e66d3ea466c4d0f646ea3fb38c8'
if sha(args.archive)!=archive_hash:raise SystemExit('Wrong Atlas archive SHA256')
manifest=json.loads((args.events.parent/'manifest.json').read_text())
if sha(args.events)!=manifest['surprises.csv_sha256']:raise SystemExit('Wrong SEC event file SHA256')
events=pd.read_csv(args.events)
if events.empty:raise SystemExit('No quarterly data; backtest refused')
temp=tempfile.TemporaryDirectory(prefix='atlas-v91-')
with zipfile.ZipFile(args.archive) as z:z.extractall(temp.name)
ROOT=Path(temp.name)/'ATLAS_V4_REBUILT_RECOVERY_2026-10-06'
MODE=args.universe; OUT=args.out.resolve()/MODE; OUT.mkdir(parents=True,exist_ok=True)
source=ROOT/'scripts/run_unified_region_rotation_v4.py'
s=source.read_text().split('# preregistered coarse structural schedules')[0]
s=s.replace("WORK=Path('/mnt/data/u300work')",'WORK=ROOT/"inputs"').replace("PKG=Path('/mnt/data/atlas_v11pkg/extract/ATLAS_GLOBAL_FLEX_V1_1_LIVE_INTEGRATED_RESEARCH_2026-09-22')",'PKG=next((ROOT/"engine").iterdir())').replace("OUT=Path('/mnt/data/atlas_unified_region_rotation_v4'); OUT.mkdir(exist_ok=True)",'')
s=s.replace("'/mnt/data/atlas_uniform_world_v11/prepared_uniform_world.pkl.gz'",'WORK/"prepared_uniform_world.pkl.gz"')
s=s[:s.index('# exact control first')]+s[s.index('# ---------- load prepared global panels'):]
s=s.replace('rv=relative.to_numpy(float)*np.exp(inc.STRENGTH_BETA*(2*sv-1))','rv=(.5*relative.to_numpy(float)+.5/len(tickers))*np.exp(.35*(2*sv-1))')
a=s.index('            res=__import__');b=s.index('            allocator_audit.append',a)
s=s[:a]+'''            from scipy.optimize import brentq
            locs=[np.array([i for i,t in enumerate(tickers) if self.v1.TICKER_TO_SECTOR[t]==sec]) for sec in sectors]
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
            out=pd.Series(w,index=tickers)
'''+s[b:]
if MODE=='USA100':
    start=s.index('# ---------- load prepared global panels'); end=s.index('class RegionSlotAtlas')
    s=s[:start]+'''usa_cols=list(base.features.close_eur.columns)
region_strength=pd.Series(0.,index=idx)
SCALED_EXIT=40;SCALED_POOL=40
'''+s[end:s.index('def configure_slots')]
exec(compile(s,str(source),'exec'),globals())
if MODE=='USA100':
    model=object.__new__(RegionSlotAtlas);model.__dict__.update(base.__dict__);model.schedule='ROTATE';model.region_slot_audit=[]
else:model=configure_slots('ROTATE')
close=model.features.close_eur;mem=model.membership;eligible=model.eligible;path=model.path_score
fs=build_panels(events,close,mem)
scores=variants(path,fs,eligible,mem)
coverage=pd.DataFrame({'membership':mem.sum(axis=1),'eligible':(eligible&mem).sum(axis=1),
  **{k+'_eligible':(v.notna()&eligible&mem).sum(axis=1) for k,v in fs.items()}})
coverage.to_csv(OUT/'coverage.csv')
if not any(centered_rank(v,eligible,mem).notna().any().any() for v in fs.values()):
    raise SystemExit('No actionable cross sections; backtest refused')
if not centered_rank(fs['income'],eligible,mem).notna().any().any():raise SystemExit('No actionable income data')
if not (centered_rank(fs['income'],eligible,mem).notna()&centered_rank(fs['revenue'],eligible,mem).notna()).any().any():raise SystemExit('No actionable joint data')
refs={'USA100':(9.417944405503498,-14.471701300598793,603),'GLOBAL':(10.040449519791729,-13.03204143737825,654)}
rows=[]
for name,sc in [('Robust',path),*scores.items()]:
    cfg=replace(model.bundle['cfg'],target_volatility=inc.TARGET_VOL,max_positions=10,minimum_holding_calendar_days=35,rebalance_band_weight=.06,minimum_trade_eur=500,default_slippage_bps_per_side=10.)
    sel,alloc,_,_=model.callbacks(None)
    res=t9.simulate_tax_aware(model.features,sc,eligible,mem,model.pr_regime,model.cash_rate,None,cfg,model.raw,model.bundle['start'],10000.,name,model.tax,weekly_risk_overlay=model.pr_t8,bear_floor=model.bear_floor,execution_policy=t9.ExecutionPolicy(name='coreband0.05',core_risk_band_weight=.05),cash_reserve_fraction=.01,name_selector=sel,target_weight_builder=alloc)
    eq=res.equity;years=(eq.index[-1]-eq.index[0]).days/365.25
    monthly=pd.to_datetime(res.orders['date']).dt.to_period('M').value_counts() if len(res.orders) else pd.Series(dtype=int)
    row={'engine':name,'universe':MODE,'start':str(eq.index[0].date()),'end':str(eq.index[-1].date()),'cagr_pct':100*((eq.iloc[-1]/10000)**(1/years)-1),'maxdd_pct':100*(eq/eq.cummax()-1).min(),'orders':len(res.orders),'ending_value_eur':float(eq.iloc[-1]),'average_exposure_pct':100*res.exposure.mean(),'total_tax_eur':res.total_tax_eur,'sharpe_zero_rf':eq.pct_change().mean()/eq.pct_change().std()*np.sqrt(252),'max_orders_month':int(monthly.max()) if len(monthly) else 0,'months_above_3':int((monthly>3).sum())}
    rows.append(row);eq.to_csv(OUT/(name+'_nav.csv'));res.orders.to_csv(OUT/(name+'_orders.csv'),index=False);res.exposure.to_csv(OUT/(name+'_exposure.csv'));pd.DataFrame(rows).to_csv(OUT/'comparison.csv',index=False)
    print(row,flush=True)
    if name=='Robust':
        expected=refs[MODE]
        if abs(row['cagr_pct']-expected[0])>1e-4 or abs(row['maxdd_pct']-expected[1])>1e-4 or row['orders']!=expected[2]:raise SystemExit('Reconstructed Robust baseline mismatch; challengers blocked')
        if row['start']!='2012-01-03' or row['end']!='2025-12-10':raise SystemExit('Unexpected backtest dates')
(OUT/'run_manifest.json').write_text(json.dumps({'archive_sha256':archive_hash,'events_sha256':manifest['surprises.csv_sha256'],'comparison_sha256':sha(OUT/'comparison.csv'),'status':'reconstructed baseline, not original lost runner','monthly_hard_cap':False},indent=2))
