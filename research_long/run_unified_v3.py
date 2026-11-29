#!/usr/bin/env python3
"""2012–2025 matched external strategy research, not exact global parity.
Uses dated S&P 500 constituents and real daily prices. No future membership,
no survivor-only filter. Market-only residual when historical sectors unavailable.
Liquidity-ranked Top100 proxy, USD accounting (no historical EUR), adjusted
total-return units, no separate dividends, original FIFO execution and tax code.
No real orders. Never writes a live branch.
"""
import gc, hashlib, json, math, sys, zipfile, re, io
from pathlib import Path
from dataclasses import replace
from types import MethodType
import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'strict_shadow'/'v4_exact_source'
for p in [SRC,SRC/'code',SRC/'code'/'engine']:sys.path.insert(0,str(p))
import equity_long_backtest as v1
import equity_long_backtest_v2 as v2
import equity_long_bear_tax_comparison as t9
import equity_long_v4_research as v4
import equity_long_overlay_comparison as overlays
import incumbent_engine as inc
import frozen_region as frozen
import research_simulator as sim
from fast_risk import make_estimator, check_parity
from time import perf_counter
from external_benchmarks import run_etf_comparison
import faulthandler
faulthandler.enable()
faulthandler.dump_traceback_later(180,repeat=True)
ORIGINAL_RISK=v2.estimate_risky_volatility
check_parity(ORIGINAL_RISK)
T0=perf_counter()
def progress(message):print(f'PROGRESS {perf_counter()-T0:.1f}s {message}',flush=True)
OUT=ROOT/'research_long'/'results_unified_v3';OUT.mkdir(parents=True,exist_ok=True)
DATA=Path(sys.argv[1])
MODE=sys.argv[2] if len(sys.argv)>2 else 'full'
OUT=OUT/MODE;OUT.mkdir(parents=True,exist_ok=True)
LIMIT=int(re.search(r'\d+',MODE).group()) if MODE!='full' else 500
CAP_SOURCE=DATA/'caps.json'
def norm_ticker(t):return re.sub(r'[^A-Z0-9]','',str(t).upper())
cap_records={}
for slug,row in json.loads(CAP_SOURCE.read_text())['companies'].items():
    if not row.get('ticker'):continue
    for y,v in row['yearend_marketcap_usd'].items():
        if 1996<=int(y)<=2025 and v>0:
            k=(norm_ticker(row['ticker']),int(y))
            cap_records.setdefault(k,[]).append((float(v),slug))
cap_records={k:v[0][0] for k,v in cap_records.items() if len(v)==1}
def dump(p,x):p.write_text(json.dumps(x,indent=2,default=str,allow_nan=False)+'\n')
def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def finite(x):return float(x) if np.isfinite(x) else None
# Independent, public capitalization-weighted US market total return
# (Mkt-RF + RF; not S&P 500 exact and not actual historical ETF).
with zipfile.ZipFile(DATA/'ff_daily.zip') as z:
    rawtext=z.read(z.namelist()[0]).decode('latin1')
lines=[l for l in rawtext.splitlines() if re.match(r'^\s*\d{8},',l)]
ff=pd.read_csv(io.StringIO('\n'.join(lines)),header=None,names=['date','Mkt-RF','SMB','HML','RF'])
ff.index=pd.to_datetime(ff.date.astype(str),format='%Y%m%d')
ff_market=(ff['Mkt-RF']+ff['RF'])/100.
assert ff_market.index.is_unique and ff_market.notna().all() and (ff_market>-.95).all()
prices=pd.read_parquet(DATA/'prices.parquet',columns=['date','ticker','open','close','adj_close','volume','source'])
intervals=pd.read_parquet(DATA/'membership_intervals.parquet')
print('SCHEMA',intervals.columns.tolist(),prices.shape,flush=True)
assert {'ticker','start','end'}<=set(intervals)
prices['date']=pd.to_datetime(prices.date).dt.normalize()
prices['ticker']=prices.ticker.astype(str)
intervals['ticker']=intervals.ticker.astype(str)
intervals['start']=pd.to_datetime(intervals.start).dt.normalize()
intervals['end']=pd.to_datetime(intervals['end']).dt.normalize()
assert not prices.duplicated(['date','ticker']).any(), 'Duplicate ticker/date prices'
recycled=pd.read_csv(DATA/'recycled_tickers.csv')
assert 'ticker' in recycled
excluded=set(recycled.ticker.astype(str))
intervals=intervals[~intervals.ticker.isin(excluded)].dropna(subset=['start'])
names_all=sorted(intervals.ticker.unique())
prices=prices[prices.ticker.isin(names_all)&(prices.date>=pd.Timestamp('1970-01-01'))].copy()
fresh=~prices.source.astype(str).str.contains('carried|placeholder',case=False,regex=True)
hasclose=fresh&(prices.close>0)&(prices.adj_close>0)
hasopen=hasclose&(prices.open>0)
actual=hasclose&(prices.volume>0)
prices['valid']=actual
prices['open_verified']=hasopen
# A real next-session close is an explicitly approximate execution reference
# when the source has no actual opening price, never a backdated prior close.
prices['adj_open']=prices.adj_close.where(~hasopen,prices.open*prices.adj_close/prices.close).where(hasclose)
prices['tradable_close']=prices.adj_close.where(hasclose)
prices['dollar_volume']=(prices.close*prices.volume).where(actual)
prices['raw_trade_close']=prices.close.where(hasclose)
# Build actual session calendar from dated price observations, NOT sparse
# membership change events. Require at least 100 observed prices to define a
# market session (no empty weekends/holidays/artificial dates).
calendar=pd.DatetimeIndex(prices.loc[hasclose].groupby('date').size().loc[lambda x:x>=100].index).sort_values().intersection(ff_market.index)
if calendar.empty:raise RuntimeError('No trading calendar')
events=np.zeros((len(calendar)+1,len(names_all)),dtype=np.int16)
name_ix={t:i for i,t in enumerate(names_all)}
for row in intervals.itertuples(index=False):
    lo=calendar.searchsorted(row.start,side='left')
    hi=calendar.searchsorted(row.end,side='left') if pd.notna(row.end) else len(calendar)
    if lo<hi:
        col=name_ix[row.ticker]
        events[lo,col]+=1;events[hi,col]-=1
member_arr=np.cumsum(events[:-1],axis=0,dtype=np.int16)>0
del events
daily_mem=pd.DataFrame(member_arr,index=calendar,columns=names_all)
# Coverage of price/volume and opening observations among actual members.
pday=calendar.get_indexer(prices.date)
pname=pd.Index(names_all).get_indexer(prices.ticker)
mask=(pday>=0)&(pname>=0)
ix=np.flatnonzero(mask)
ix=ix[member_arr[pday[ix],pname[ix]]]
def observed_count(m):
    return np.bincount(pday[ix[m.to_numpy()[ix]]],minlength=len(calendar))
coverage=pd.DataFrame({'count':observed_count(actual),'size':member_arr.sum(axis=1),
                       'close_count':observed_count(hasclose),'open_count':observed_count(hasopen)},index=calendar)
coverage.index.name='date'
coverage['fraction']=coverage['count']/coverage['size']
coverage['close_fraction']=coverage['close_count']/coverage['size']
coverage['open_fraction']=coverage['open_count']/coverage['size']
coverage.to_csv(OUT/'coverage_daily.csv')
annual_cov=coverage.groupby(coverage.index.year).agg(sessions=('size','size'),mean=('fraction','mean'),min=('fraction','min'),close_mean=('close_fraction','mean'),open_mean=('open_fraction','mean'),members_mean=('size','mean'))
annual_cov.to_csv(OUT/'coverage_annual.csv')
good=coverage.index[(coverage.close_fraction>=.95)&(coverage['size']>=450)]
if len(good)==0:raise RuntimeError('No adequately covered member close dates')
first=good.min()
print('calendar',calendar.min(),calendar.max(),'sessions',len(calendar),'first >=95% close coverage',first,flush=True)
manifest={'dataset':'Johnbrick123/sp500-data release data + Kenneth French daily US market research factors','method_version':'UNIFIED_V3_LONG_2007_V1','sha256':{p.name:hashfile(p) for p in DATA.glob('*') if p.is_file()},'calendar_start':str(calendar.min().date()),'calendar_end':str(calendar.max().date()),'calendar_sessions':len(calendar),'first_adequate_date':str(first.date()),'recycled_excluded':len(excluded),'limitations':['USA only; dated S&P500 membership instead of global market-cap universe; all contemporaneous members rather than Top100','No historical liquidity or sector constraints; retain price/trend/momentum screens','Market-only OLS residual with independent Fama-French broad-US total return','USD nominal account, zero cash yield; no historical EUR','Adjusted total-return units, no separate dividend withholding, historical engine tax schedule extrapolated before 2012','Execution at observed next weekly session close across entire sample; no carried-patch trading','Research-only observed exits after membership removal and 60-day stale off-index settlement at last known quote; cash recovery assumed, not verified; marks carried up to 60 sessions; 35-day lot lock preserved','Passive ETF proxy is Fama-French cap-weighted US market, synthetic 0.07% TER, 10bps each side, 1 currency-unit each side and same stamp/tax schedule; no fund-level withholding','Algos original risk sizing and tax simulator reused; not exact global Atlas replay; no tuning']}
manifest['limitations'] += ['Clean common 2012-2025 inception, 5-week review, 35 calendar days, minimum buy 500 or 6% NAV; compare original cadence with separate hard 3 orders/month challenger including initial purchases and defensive sales; forced stale off-index settlement is a research accounting event, not an ordinary order','V6.6 uses the original Confidence70 alpha calibration, as in live source; sector factor zero due to unavailable historical sectors; all stock strategies USD, no FX conversion','Clenow 90-day regression x R squared, SMA100 stock and SMA200 market, 15% close gap screen, same Atlas volatility target, caps and cadence; no ATR, no literal replication','Dual Momentum uses a separately aligned ETF adjusted-close panel, SPY/VEU/AGG/BIL; cash and tax treatment documented in separate manifest; not same constituent universe']
manifest['variants']='Same historical gross cash-rate schedule as canonical global archive, 35-day ordinary rotation holding; no absolute lot lock in FLEX35; no monthly cap in UNCAPPED; comparison in nominal USD with same cash rate scenario, not actual historical USD deposit yield.'
manifest['expected_baseline_sha256']={'prices.parquet':'841e56d682c18ab868f79a01c36bfd4499393ca17c6b7f5e6e0a7c8f4d10824b','ff_daily.zip':'96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89','recycled_tickers.csv':'58cf35bc54c5c7d93c5ea60039965bc4293cf8fdfb29bedef0b8aac369c16375','membership_intervals.parquet':'83141f0c7d9eb69793db60694432426ea94eaa8c92e7e50c741bb5f605c48d54'}
manifest['dataset_parity']=all(manifest['sha256'].get(k)==v for k,v in manifest['expected_baseline_sha256'].items())
manifest['universe_size']={'mode':MODE,'target':LIMIT,'rank':'Prior calendar year-end USD capitalization from retrospective reconstruction, exact normalized ticker only, ambiguous/missing excluded; alternatively prior-session trailing 60-session median dollar volume (NOT market cap); full membership for market risk breadth in all variants; exit and pool both 24% of nominal universe, min 10; sector unavailable. Cap-ranked subsets are provisional and not certified actual top N.'}
manifest['unified_method']='2007-2026 inception; 2002-2026 causal annual 5-year selection; early cap coverage incomplete; pre-2012 cash yield zero per inherited schedule; retrospective membership and adjusted-close price proxy; 13 available factors, omit historical sector relative, USD adjusted prices; preserve independent base score/risk/alpha, no new factor; 60/40 rank blend and same-scale control.'
manifest['v3_definitions']='Confidence gating: 0 to 40% incremental weight; ridge fixed penalty .25 with purged prequential validation; peer sign agreement on nested cap100/cap200; cost variants use 8% full-rotation rebalancing band instead of 6%, risk-only threshold unchanged; all else frozen.'
manifest['challenger_definitions']='ADAPTIVE: daily optional swap outside weekly decisions, once/week, hold35, alpha hurdle including taxes and round-trip costs plus 0.5%, risk>=.5, correlation<=.85; no sector matching available. ENSEMBLE: 40/50/60% raw momentum robust z average 3/6/12 months blended with original score, alpha calibration frozen. ROBUST: inverse volatility blended 50/50 equal weight, beta .35, exact bounded projection. All keep original cadence and relaxed constraints.'
dump(OUT/'manifest.json',manifest)
if not manifest['dataset_parity']:raise RuntimeError('Frozen dataset changed')
del member_arr,ix,pday,pname,mask
gc.collect()
summary=[]
def test_window(label,begin,end,first_coverage):
    begin=pd.Timestamp(begin);end=pd.Timestamp(end)
    start=max(begin,first_coverage+pd.DateOffset(years=2))
    if start>=end:return
    st=max(first_coverage,start-pd.DateOffset(years=3))
    dates=coverage.index[(coverage.index>=st)&(coverage.index<=end)].sort_values()
    full_mem=daily_mem.loc[dates]
    names=full_mem.columns[full_mem.any(axis=0)].tolist()
    if len(names)<100:raise RuntimeError('Insufficient symbols')
    pp=prices[(prices.date>=st)&(prices.date<=end)&prices.ticker.isin(names)]
    def panel(key):return pp.pivot(index='date',columns='ticker',values=key).reindex(index=dates,columns=names).astype('float32')
    mem=full_mem[names].copy()
    close=panel('tradable_close');op=close
    rawprice=panel('raw_trade_close')
    # Common macro breadth across every universe: full dated S&P 500 roster.
    market_roster=mem.copy()
    if MODE.startswith('cap'):
        cap=pd.DataFrame(index=dates,columns=names,dtype=float)
        for y in sorted(set(dates.year)):
            caps=[cap_records.get((norm_ticker(t),y-1),np.nan) for t in names]
            cap.loc[dates.year==y,:]=np.array(caps)
        rank_value=cap.where(mem)
    elif MODE.startswith('liq'):
        # Previous session's trailing 60-session median USD dollar volume.
        # Same candidate data and calendar; missing values never fabricated.
        rank_value=panel('dollar_volume').rolling(60,min_periods=40).median().shift(1).where(mem)
    else:
        rank_value=None
    if rank_value is not None:
        roster=mem & (rank_value.rank(axis=1,ascending=False,method='first')<=LIMIT)
        pd.DataFrame({'members':mem.sum(axis=1),'rankable':rank_value.notna().sum(axis=1),'selected':roster.sum(axis=1)}).to_csv(OUT/'universe_coverage.csv')
        del rank_value
    else:
        roster=mem
        pd.DataFrame({'members':mem.sum(axis=1),'rankable':mem.sum(axis=1),'selected':mem.sum(axis=1)}).to_csv(OUT/'universe_coverage.csv')
    del full_mem,pp
    logp=np.log(close.where(close>0))
    logret=logp.diff()
    market=np.log1p(ff_market.reindex(dates))
    assert market.notna().all()
    index_tr=100*np.exp(market.cumsum())
    progress('Preparing historical residuals')
    resid=pd.DataFrame(index=dates,columns=names,dtype=np.float32)
    variance=market.rolling(252,min_periods=160).var().replace(0,np.nan)
    for t in names:
        beta=(logret[t].rolling(252,min_periods=160).cov(market)/variance).shift(1)
        resid[t]=(logret[t]-beta*market).astype('float32')
    progress('Historical residuals ready')
    r12=resid.shift(21).rolling(231,min_periods=160).sum().astype('float32')
    r6=resid.shift(21).rolling(105,min_periods=80).sum().astype('float32');del resid
    raw12=logp.shift(21)-logp.shift(252)
    fast=close.rolling(50,min_periods=40).mean();slow=close.rolling(200,min_periods=160).mean()
    vol=logret.rolling(63,min_periods=42).std()*math.sqrt(252)
    ext=(logp-logp.shift(5))/(logret.rolling(20,min_periods=15).std().replace(0,np.nan)*math.sqrt(5))
    trend=np.log(close/slow)/vol.replace(0,np.nan)
    def z(x):return v1.robust_cross_sectional_z(x.where(roster)).astype('float32')
    base=.40*z(r12)+.25*z(r6)+.15*z(raw12)+.10*z(trend)+.10*z(-vol)
    eligible=(rawprice>=5)&(close>slow)&(fast>slow)&(raw12>0)&(ext<=2.5)&(ext>=-2)&(r12>0)&roster&base.notna()
    price_ok=rawprice>=5
    # Retain exactly the available original factor definitions (USD proxy).
    factors={'res12':r12,'res6':r6,'raw12_local':raw12,
      'raw6_local':logp.shift(21)-logp.shift(126),'raw3_local':logp.shift(21)-logp.shift(63),
      'trend':trend,'low_vol':-vol}
    del rawprice,fast,slow,ext
    # Fixed path penalty and MOM10, with PIT roster for cross-sectional ranks.
    absret=logret.abs();denom=absret.shift(21).rolling(231,min_periods=180).sum().replace(0,np.nan)
    eff=((logp.shift(21)-logp.shift(252)).abs()/denom).clip(0,1)
    jump=(absret.shift(21).rolling(231,min_periods=180).max()/denom).clip(0,1)
    quality=(eff.where(roster).rank(axis=1,pct=True)-jump.where(roster).rank(axis=1,pct=True)).clip(-1,1)
    path=(base+.20*quality).clip(-3,3).astype('float32')
    factors['path_quality']=quality.copy()
    quality=((path-base)/.20).clip(-1,1)
    mom=close.pct_change(63,fill_method=None).shift(21).where(eligible).rank(axis=1,pct=True)
    score=(base+.20*quality+.10*(2*mom-1)).clip(-3,3).astype('float32')
    factors['mom10']=close.pct_change(63,fill_method=None).shift(21)
    del absret,denom,eff,jump,quality,mom
    # Clenow 90-session log regression: annualized growth times R².
    # No high/low data in the shared archive: volatility-based Atlas sizing,
    # close-to-close 15% gap screen, not Clenow's literal ATR sizing.
    x=np.arange(90,dtype=float); x-=x.mean()
    slope=logp.rolling(90,min_periods=90).apply(lambda v: float(np.dot(x,v)/np.dot(x,x)),raw=True)
    corr90=logp.rolling(90,min_periods=90).corr(pd.Series(np.arange(len(dates),dtype=float),index=dates))
    clenow=(np.expm1(slope*252)*corr90.pow(2)).astype('float32')
    clenow_ok=(roster&(close>close.rolling(100,min_periods=100).mean())&
               (close.pct_change(fill_method=None).abs().rolling(90,min_periods=90).max()<.15)&
               (clenow>0)&clenow.notna()&price_ok)
    # Clenow is ranked by its own signal, not forced through Atlas momentum filters.
    active_clenow=clenow_ok.loc[start:].any(axis=0)
    del slope,corr90,logp,price_ok
    down=z(-logret.clip(upper=0).pow(2).rolling(63,min_periods=42).mean().pow(.5)).fillna(0.)
    rev=z(-np.log(close/close.shift(21))).fillna(0.)
    near=z(np.log(close/close.rolling(252,min_periods=160).max())).fillna(0.)
    del logret
    counts=pd.DataFrame({'roster':roster.sum(axis=1),'eligible':eligible.sum(axis=1)})
    counts.to_csv(OUT/f'{label}_counts.csv')
    eligible_counts=counts.loc[start:,'eligible']
    active=eligible.loc[start:].any(axis=0)|active_clenow
    active_names=active[active].index.tolist()
    print(label,'start',start,'end',end,'eligible names',len(active_names),'first eligible',counts.index[counts.eligible>0].min(),flush=True)
    if not active_names:return
    # Use membership-normalized breadth before limiting names to historical
    # eligible candidates (a future eligibility test must not change breadth).
    def breadth_for(w,minimum):
        sm=close.rolling(w,min_periods=minimum).mean()
        return ((close>sm)&market_roster).sum(axis=1)/market_roster.sum(axis=1).replace(0,np.nan)
    breadth50=breadth_for(50,40)
    breadth80=breadth_for(80,64)
    breadth200=breadth_for(200,160)
    ret20=index_tr.pct_change(20);ret10=index_tr.pct_change(10)
    dd63=index_tr/index_tr.rolling(63,min_periods=42).max()-1
    panic=((dd63<=-.10)&(ret20<=-.05)&(breadth50<.35)).fillna(False)
    recent=panic.shift(1).rolling(42,min_periods=1).max().fillna(0).astype(bool)
    rebound=(recent&(ret10>=.05)&(breadth50>=.50)&((breadth50-breadth50.shift(10))>=.15)).fillna(False)
    sma50=index_tr.rolling(50,min_periods=40).mean()
    sma200=index_tr.rolling(200,min_periods=160).mean()
    annual_vol=market.rolling(63,min_periods=42).std()*math.sqrt(252)
    trend_score=(.65+1.5*np.log(index_tr/sma200)/annual_vol.replace(0,np.nan)).clip(0,1)
    slope_score=(.5+10*(sma50/sma200-1)).clip(0,1)
    risk=(.5*trend_score+.25*slope_score+.25*((breadth200-.35)/.30).clip(0,1)).fillna(0).clip(0,1)
    structural=(index_tr<sma200)&(sma50<sma200)
    risk.loc[structural]=risk.loc[structural].clip(upper=.25)
    rr=market.rolling(63,min_periods=42).std()/market.rolling(20,min_periods=15).std().replace(0,np.nan)
    t8=rr.clip(.5,1).fillna(1)
    t8.loc[panic]=np.minimum(t8.loc[panic],.50)
    risk.loc[rebound]=np.maximum(risk.loc[rebound],.65)
    t8.loc[rebound]=np.maximum(t8.loc[rebound],.90)
    dd=index_tr/index_tr.cummax()-1
    floor=pd.Series(0.,index=dates);floor.loc[structural]=.25;floor.loc[structural&(dd<=-.2)]=.35;floor.loc[structural&(dd<=-.3)]=.45
    state=(risk*t8).clip(0,1)
    w=pd.DataFrame(np.where((state>=.75).to_numpy()[:,None],np.array([.0875,.0625,.05]),
           np.where((state<=.25).to_numpy()[:,None],np.array([.125,.075,.025]),np.array([.075,.10,.025]))),
           index=dates,columns=['down','rev','near'])
    # Sector factor neutral zero: no historical sectors in shared archive.
    hybrid=(.75*path+down.mul(w.down,axis=0)+rev.mul(w.rev,axis=0)+near.mul(w.near,axis=0)).clip(-3,3).astype('float32')
    factors['downside_low']=-close.pct_change(fill_method=None).clip(upper=0).pow(2).rolling(63,min_periods=42).mean().pow(.5)
    factors['reversal21']=-np.log(close/close.shift(21))
    factors['near_high']=np.log(close/close.rolling(252,min_periods=160).max())
    p=np.log(close.where(close>0))
    factors['ensemble_eur']=sum(z(p.shift(21)-p.shift(h)) for h in (63,126,252))/3.
    del p,down,rev,near
    close=close[active_names];op=close;roster=roster[active_names];eligible=eligible[active_names];score=score[active_names];path=path[active_names];base=base[active_names]
    hybrid=hybrid[active_names];clenow=clenow[active_names];clenow_ok=clenow_ok[active_names]
    factors={k:x[active_names] for k,x in factors.items()}
    from unified_factors import unified
    unified_score,rank_control,v3_scores=unified(path,close,roster,eligible,factors,OUT,'2007-01-03',end)
    del factors,mem
    gc.collect()
    progress('Building exact rolling-volatility cache')
    v2.estimate_risky_volatility=make_estimator(close,ORIGINAL_RISK)
    progress('Volatility cache ready')
    rank=score.where(eligible).rank(axis=1,ascending=False,method='min')
    features=v1.FeatureBundle(close,op,close,score,rank,eligible,score,rank,eligible,pd.Series(True,index=dates),{})
    # Source supplies total return series. Use synthetic adjusted-price units,
    # no additional cash dividend to avoid double counting.
    exec_prices=close.assign(SPY=index_tr)
    raw=t9.RawMarketData(exec_prices,exec_prices,pd.DataFrame(0.,index=dates,columns=exec_prices.columns,dtype=np.float32),
             pd.DataFrame(False,index=dates,columns=exec_prices.columns),pd.DataFrame(columns=['date','ticker','classification']))
    v1.TICKER_TO_SECTOR.update({t:'UNCLASSIFIED_'+t for t in active_names})
    frozen.usa_cols=active_names;frozen.region_strength=pd.Series(0.,index=dates)
    frozen.SCALED_EXIT=max(10,int(LIMIT*.24));frozen.SCALED_POOL=frozen.SCALED_EXIT;inc.STRENGTH_BETA=.70;inc.CASH_RESERVE=.01
    model=object.__new__(frozen.RegionSlotAtlas)
    model.schedule='ROTATE';model.region_slot_audit=[];model.v1=v1;model.v2=v2;model.v4=v4;model.t9=t9
    model.features=features;model.base_score=base;model.path_score=score;model.eligible=eligible;model.membership=roster
    model.pr_regime=pd.Series(1.,index=dates);model.pr_t8=model.pr_regime.copy()
    alpha_atlas,_=v4.build_expected_alpha(path.where(roster),close.where(roster),str(start.date()))
    model._returns=close.pct_change(fill_method=None)
    # Same pairwise Pearson correlation with 126-session window and >=63
    # paired observations; NumPy reduction in place of pandas corrwith loop.
    ret_array=model._returns.to_numpy(dtype=np.float64)
    column={t:i for i,t in enumerate(active_names)}
    def corr(self,date,chosen,candidates):
        if not chosen or not candidates:return dict.fromkeys(candidates,0.)
        ix=dates.get_loc(date)
        r=ret_array[max(0,ix-125):ix+1]
        X=r[:,[column[t] for t in candidates]]
        out=np.zeros(len(candidates))
        for t in chosen:
            y=r[:,column[t]][:,None]
            valid=np.isfinite(X)&np.isfinite(y)
            n=valid.sum(axis=0)
            a=np.where(valid,X,0.);b=np.where(valid,y,0.)
            sa=a.sum(axis=0);sb=b.sum(axis=0)
            denom=np.sqrt(np.maximum(0.,(a*a).sum(axis=0)*n-sa*sa)*np.maximum(0.,(b*b).sum(axis=0)*n-sb*sb))
            v=np.divide((a*b).sum(axis=0)*n-sa*sb,denom,out=np.zeros_like(denom),where=(denom>0)&(n>=63))
            out=np.maximum(out,np.clip(v,-1.,1.))
        return dict(zip(candidates,out))
    model.correlations=MethodType(corr,model)
    def slots(self,date,n):return 0,0.,0.
    model.row_slots_at=MethodType(slots,model)
    # Exact same cash rate schedule archived in the original global canonical bundle.
    cash_changes={'2012-01-03':0.,'2022-09-14':.0025,'2022-11-02':.01,'2022-12-21':.015,'2023-02-08':.02,'2023-03-22':.025,'2023-05-10':.0275,'2023-06-21':.03,'2023-08-02':.0325,'2023-09-20':.035,'2024-06-12':.0325,'2024-09-18':.03,'2024-10-23':.0275,'2024-12-18':.025,'2025-02-05':.0225,'2025-03-12':.02,'2025-04-23':.0175,'2025-06-11':.015}
    rate=pd.Series(cash_changes,dtype=float);rate.index=pd.to_datetime(rate.index);rate=rate.reindex(dates,method='ffill').fillna(0.)
    tax=t9.TaxConfig('italian_tax',True)
    policy=t9.ExecutionPolicy(name='coreband0.05',core_risk_band_weight=.05)
    # Passive ETF proxy: reinvested US market, consistent cost model,
    # 7bp annual TER plus original same stamp schedule. Terminal-only tax
    # is reflected every day for comparison with hypothetical liquidation NAV.
    test_start=pd.Timestamp('2007-01-03')
    ix=dates[dates>=test_start]
    gross=10000*index_tr.loc[ix]/index_tr.loc[ix[0]]
    portfolio=(10000-1)/1.001
    nav=[];equity_gross=[];prev=None
    for day in ix:
        if prev is not None:
            elapsed=(day-prev).days/365.25
            portfolio*=float(index_tr.at[day]/index_tr.at[prev])*math.exp(-(.0007+t9.historical_stamp_rate(prev))*elapsed)
        gross_sale=portfolio*.999-1
        terminal_tax=max(0.,gross_sale-10000)*t9.italian_financial_rate(day)
        nav.append(gross_sale-terminal_tax)
        equity_gross.append(portfolio)
        prev=day
    passive=pd.Series(nav,index=ix,name='net_liquidation_nav_usd_proxy')
    passive.to_csv(OUT/'PASSIVE_US_ETF_PROXY_nav.csv')
    gross.rename('gross_market_index').to_csv(OUT/'PASSIVE_US_market_gross_nav.csv')
    pd.DataFrame({'regime':risk,'T8':t8,'bear_floor':floor,'breadth50':breadth50,'breadth200':breadth200}).to_csv(OUT/'confidence70_regime.csv')
    def metrics(equity,exposure,name,n,orders,total_tax):
        equity=equity.dropna()
        dd=equity/equity.cummax()-1
        years=(equity.index[-1]-equity.index[0]).days/365.25
        rr=equity.pct_change().dropna()
        row={'strategy':name,'n':n,'start':str(equity.index[0].date()),'end':str(equity.index[-1].date()),'net_cagr_pct':finite(((equity.iloc[-1]/10000)**(1/years)-1)*100),'max_drawdown_pct':finite(dd.min()*100),'sharpe_zero_cash':finite(rr.mean()/rr.std()*math.sqrt(252)),'final_nav_usd_proxy':finite(equity.iloc[-1]),'orders':orders,'average_exposure_pct':finite(exposure),'total_tax_usd_proxy':finite(total_tax),'mean_close_coverage_pct':finite(100*coverage.loc[equity.index,'close_fraction'].mean()),'trading_sessions':len(equity)}
        for sub,lo,hi in [('pre2012','1972-01-01','2011-12-31'),('modern','2012-01-01','2025-12-10'),('dotcom','2000-01-01','2002-12-31'),('gfc','2007-01-01','2009-12-31'),('oil','1973-01-01','1974-12-31'),('2020','2020-01-01','2020-12-31')]:
            q=equity.loc[lo:hi]
            if len(q)>1:
                pre=equity.loc[equity.index<q.index[0]]
                initial=float(pre.iloc[-1]) if len(pre) else 10000
                yr=(q.index[-1]-q.index[0]).days/365.25
                row[sub+'_cagr_pct']=finite(((q.iloc[-1]/initial)**(1/yr)-1)*100) if yr>0 else None
                arr=np.r_[initial,q.to_numpy()];row[sub+'_max_drawdown_pct']=finite((arr/np.maximum.accumulate(arr)-1).min()*100)
        summary.append(row)
        pd.DataFrame(summary).to_csv(OUT/'comparison.csv',index=False);dump(OUT/'comparison.json',summary)
        print('RESULT',json.dumps(row),flush=True)
    metrics(passive,100.,'PASSIVE_US_ETF_PROXY',None,2,max(0.,portfolio*.999-1-10000)*t9.italian_financial_rate(ix[-1]))
    momentum_log=np.log(close.where(close>0))
    ensemble=sum(v1.robust_cross_sectional_z((momentum_log.shift(21)-momentum_log.shift(h)).where(roster)) for h in (63,126,252))/3.
    for tag,cap,absolute,remunerated in [(t,None,False,True) for t in ('ROBUST','UNIFIED_V2','ROBUST_RANK_CONTROL','V3_CONFIDENCE','V3_RIDGE','V3_PEER','V3_PEER_COST','ROBUST_COST','UNIFIED_V2_COST')]:
        progress('Starting '+tag+' cap='+str(cap))
        is_clenow=tag=='CLENOW_90_MATCHED'
        n=10
        name=MODE.upper()+'_'+tag+('_CAP3' if cap else '_UNCAPPED')+('_FIFO35' if absolute else '_FLEX35')+('_CASH_HIST' if remunerated else '_CASH0')
        cfg=replace(v2.V2Config(),max_positions=n,target_volatility=inc.TARGET_VOL,maximum_position_weight=.15,
                 maximum_sector_weight=.30,minimum_holding_calendar_days=35,
                 decision_interval_weeks=5,minimum_trade_eur=500,rebalance_band_weight=.08 if tag.endswith('_COST') else .06,default_slippage_bps_per_side=10.)
        model.bundle={'cfg':cfg,'start':str(start.date())}
        sc=clenow if is_clenow else (hybrid if tag=='V66_HYBRID_PROXY' else path)
        blend=.4 if tag=='ENSEMBLE40' else .6 if tag=='ENSEMBLE60' else .5
        if tag.startswith('ENSEMBLE'):sc=((1-blend)*path+blend*ensemble).clip(-3,3).where(roster)
        if tag in ('UNIFIED_V2','UNIFIED_V2_COST'):sc=unified_score
        if tag=='ROBUST_RANK_CONTROL':sc=rank_control
        if tag in v3_scores:sc=v3_scores[tag]
        if tag=='V3_PEER_COST':sc=v3_scores['V3_PEER']
        model.robust_allocation=True
        ok=eligible
        model.expected_alpha=pd.DataFrame(0.,index=dates,columns=active_names) if is_clenow else alpha_atlas
        model.pr_regime=(index_tr>sma200).astype(float) if is_clenow else risk
        model.pr_t8=pd.Series(1.,index=dates) if is_clenow else t8
        sel,alloc,_,_=model.callbacks(None)
        if is_clenow:
            # Retain matured incumbents only if still top 20% and eligible;
            # rank strictly by Clenow rather than Atlas's correlation penalty.
            def sel(day,scores,ranks,valid,positions,config):
                good=scores.where(valid).dropna().sort_values(ascending=False)
                protected=[t for t,p in positions.items() if (day-p.first_entry_date).days<35]
                cutoff=int(math.ceil(float(roster.loc[day].sum())*.20))
                keep=[t for t in positions if t not in protected and t in good.index[:cutoff]]
                names=list(dict.fromkeys(protected+keep+list(good.index)))
                return names[:config.max_positions]
            def alloc(relative,exposure,config,decision_date=None):
                # Same volatility target, inverse risk and caps, but no Atlas confidence tilt.
                return v2.constrained_target_weights(relative,exposure,config)
        last_swap=[None]
        def adaptive(prior,day,positions,cfg):
            week=day.to_period('W-FRI')
            if week==last_swap[0] or float(risk.at[prior])*float(t8.at[prior])<.5:return None
            owned=[t for t in positions if t!=v1.BENCHMARK]
            if len(owned)<5:return None
            alpha=alpha_atlas.loc[prior]
            good=path.loc[prior].where(eligible.loc[prior]&roster.loc[prior]).dropna().sort_values(ascending=False)
            best=None;benefit=0.
            for old in owned:
                p=positions[old]
                if (prior-p.first_entry_date).days<35:continue
                value=p.shares*close.at[prior,old]
                if not np.isfinite(value) or value<500 or not np.isfinite(alpha.get(old,np.nan)):continue
                tax_est=max(0.,value-p.cost_basis_eur)*t9.italian_financial_rate(prior)
                hurdle=(tax_est+2*cfg.fixed_fee_eur)/value+.002+.005
                for new in good.index[:15]:
                    if new in positions or not np.isfinite(alpha.get(new,np.nan)):continue
                    delta=float(alpha[new]-alpha[old])-hurdle
                    if delta<=benefit:continue
                    if model.correlations(prior,[t for t in owned if t!=old],[new]).get(new,0.)>.85:continue
                    best=(old,new);benefit=delta
            if best:last_swap[0]=week
            return best
        result=sim.simulate_tax_aware(features,sc,ok,roster,model.pr_regime,rate if remunerated else pd.Series(0.,index=dates),None,cfg,raw,str(test_start.date()),10000.,name,tax,
                  weekly_risk_overlay=model.pr_t8,bear_floor=None if is_clenow else floor,execution_policy=policy,cash_reserve_fraction=.01,
                  name_selector=sel,target_weight_builder=alloc,liquidate_on_final_session=False,max_monthly_orders=cap,absolute_fifo_lock=absolute,adaptive_swap=adaptive if tag=='ADAPTIVE' else None)
        # Record actual cadence, not an assumed hard cap.
        dates_orders=pd.to_datetime(result.orders['date']) if len(result.orders) else pd.Series([],dtype='datetime64[ns]')
        monthly=dates_orders.dt.to_period('M').value_counts()
        if cap and len(monthly) and monthly.max()>cap:raise AssertionError('monthly cap breached')
        dump(OUT/f'{name}_operations.json',{'orders':len(result.orders),'max_orders_month':int(monthly.max()) if len(monthly) else 0,'months_over_three_orders':int((monthly>3).sum()),'ordinary_rotation_hold_days':35,'absolute_fifo_lock':absolute,'monthly_cap':cap,'cash_interest':result.cash_interest_eur,'settlement_proxies':len(result.research_settlements)})
        result.equity.rename('net_liquidation_nav_usd_proxy').to_csv(OUT/f'{name}_nav.csv')
        result.exposure.rename('exposure').to_csv(OUT/f'{name}_exposure.csv')
        result.orders.to_csv(OUT/f'{name}_orders.csv',index=False)
        result.research_settlements.to_csv(OUT/f'{name}_settlements.csv',index=False)
        activity=result.exposure.groupby(result.exposure.index.year).mean()
        activity.rename('average_exposure').to_csv(OUT/f'{name}_annual_exposure.csv')
        print('AUDIT',name,'settlements',len(result.research_settlements),'years_no_exposure',activity[activity<=1e-8].index.tolist(),flush=True)
        metrics(result.equity,100*result.exposure.mean(),name,n,len(result.orders),result.total_tax_eur)
        if tag=='CONFIDENCE70' and MODE=='full':
            b=summary[-1]
            assert abs(b['net_cagr_pct']-6.090518664691857)<1e-7 and abs(b['max_drawdown_pct']+26.909106606903453)<1e-7 and b['orders']==708, b
        progress('Completed '+tag)
        del result
        gc.collect()
    v2.estimate_risky_volatility=ORIGINAL_RISK
    del model,features,close,op,raw,base
    gc.collect()
test_window('full','2002-01-02','2026-09-30',first)
if len(summary)!=10:raise RuntimeError('Incomplete universe-size comparison')
print('COMPLETED',len(summary),'equity configurations plus ETF comparison',flush=True)
