"""ETF comparator: observed adjusted-close USD prices; same research ledger.
GEM-style monthly signal and 35d minimum lot age. No broker orders.
"""
import json, math, time, urllib.request, hashlib
from dataclasses import replace
from pathlib import Path
import numpy as np
import pandas as pd
import equity_long_backtest as v1
import equity_long_backtest_v2 as v2
import equity_long_bear_tax_comparison as t9
import research_simulator as sim

def adjusted(symbol):
    lo=int(pd.Timestamp('2008-01-01',tz='UTC').timestamp())
    hi=int(pd.Timestamp('2025-12-11',tz='UTC').timestamp())
    last=None
    for attempt in range(4):
        for host in ('query1.finance.yahoo.com','query2.finance.yahoo.com'):
            try:
                url=f'https://{host}/v8/finance/chart/{symbol}?period1={lo}&period2={hi}&interval=1d&includeAdjustedClose=true'
                req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 Atlas Research'})
                raw=urllib.request.urlopen(req,timeout=45).read()
                q=json.loads(raw)['chart']['result'][0]
                if q['meta']['currency']!='USD':raise ValueError('Non-USD series')
                idx=pd.to_datetime(q['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
                v=pd.Series(q['indicators']['adjclose'][0]['adjclose'],index=idx,dtype=float,name=symbol)
                if v.index.has_duplicates or (v.dropna()<=0).any():raise ValueError('Invalid price series')
                return v.dropna().sort_index(),hashlib.sha256(raw).hexdigest()
            except Exception as e:last=e
        time.sleep(2**attempt)
    raise RuntimeError(f'{symbol}: adjusted-close source unavailable: {last}')

def metric(equity, exposure, name, orders):
    ret=equity.pct_change().dropna()
    years=(equity.index[-1]-equity.index[0]).days/365.25
    return dict(strategy=name,start=str(equity.index[0].date()),end=str(equity.index[-1].date()),
        trading_sessions=len(equity),net_cagr_pct=100*((equity.iloc[-1]/10000)**(1/years)-1),
        max_drawdown_pct=100*(equity/equity.cummax()-1).min(),
        sharpe_zero_cash=float(ret.mean()/ret.std()*math.sqrt(252)),final_nav_usd_proxy=float(equity.iloc[-1]),
        orders=int(orders),average_exposure_pct=float(exposure))

def run_etf_comparison(data,out,calendar):
    dates=calendar[(calendar>=pd.Timestamp('2009-01-01'))&(calendar<=pd.Timestamp('2025-12-10'))]
    start=pd.Timestamp('2012-01-03'); ix=dates[dates>=start]
    prices={};hashes={}
    for s in ('SPY','VEU','AGG','BIL'):
        prices[s],hashes[s]=adjusted(s)
    close=pd.DataFrame(prices).reindex(dates)
    # No interpolation of missing trading bars; fail if the common panel is incomplete.
    if close.isna().any().any():
        raise ValueError('ETF data not aligned: '+str(close.isna().sum().to_dict()))
    close.to_csv(out/'ETF_adjusted_close_usd.csv')
    (out/'ETF_manifest.json').write_text(json.dumps({
        'source':'Yahoo adjusted close, USD; ETF expenses embedded; distributions assumed reinvested',
        'sha256':hashes,'period':['2012-01-03','2025-12-10'],
        'signal':'Last session of month; US 12m vs BIL, then US vs VEU; else AGG',
        'execution':'next completed trading close, 35 calendar days per lot, 3 actual orders/month, 1 unit fee, 10bps, 500 or 6% NAV buy, 1% cash reserve',
        'tax':'Same research tax simulator and historical rates; common simplified taxable gains/loss accounting, not an exact Italian ETF fiscal replication',
        'limits':'GEM on ETFs not single stocks, monthly review, ETF costs already embedded, no historical FX; passive is direct SPY buy and hold'
    },indent=2)+'\n')
    # Passive buy-and-hold: same historical gain/stamp schedule and 1-unit/10bps costs,
    # no extra TER on adjusted ETF prices. Use net liquidation NAV at each close.
    rows=[]
    for symbol in ('SPY','VEU'):
        value=(10000-1)/1.001
        points=[]; prev=None
        for day in ix:
            if prev is not None:
                value*=float(close.at[day,symbol]/close.at[prev,symbol])*math.exp(-t9.historical_stamp_rate(prev)*(day-prev).days/365.25)
            proceeds=value*.999-1
            points.append(proceeds-max(0.,proceeds-10000)*t9.italian_financial_rate(day))
            prev=day
        eq=pd.Series(points,index=ix,name='net_liquidation_nav_usd_proxy')
        eq.to_csv(out/f'{symbol}_ETF_BH_nav.csv')
        rows.append(metric(eq,100.,symbol+'_ETF_BH',2))
    # Rename SPY because original simulator treats the literal SPY ticker
    # as a special defensive sleeve, not an ordinary core instrument.
    core=close[['SPY','VEU','AGG']].rename(columns={'SPY':'SPY_ETF'})
    for s in core.columns:v1.TICKER_TO_SECTOR[s]='ETF_'+s
    membership=pd.DataFrame(True,index=dates,columns=core.columns)
    # Month-end return uses exact earlier month-end, not 252-day approximation.
    eom=close.groupby(close.index.to_period('M')).tail(1)
    twelve=eom/eom.shift(12)-1
    signals={}
    for day,ret in twelve.iterrows():
        if ret.isna().any():continue
        signals[day]='AGG' if ret.SPY<=ret.BIL else ('SPY_ETF' if ret.SPY>=ret.VEU else 'VEU')
    score=pd.DataFrame(0.,index=dates,columns=core.columns)
    execution_map={}
    for day,s in signals.items():
        i=dates.searchsorted(day,side='right')
        if i<len(dates) and dates[i]>=start:
            score.loc[day,s]=1.
            execution_map[dates[i]]=day
    # No same-close fills; final partial month has no later session in sample.
    oldmap=v1._weekly_execution_map
    v1._weekly_execution_map=lambda index,begin:execution_map.copy()
    eligible=score.gt(0)
    rank=score.where(eligible).rank(axis=1,ascending=False)
    features=v1.FeatureBundle(core,core,core,score,rank,eligible,score,rank,eligible,pd.Series(True,index=dates),{})
    zeros=pd.DataFrame(0.,index=dates,columns=core.columns)
    raw=t9.RawMarketData(core,core,zeros,zeros.astype(bool),pd.DataFrame(columns=['date','ticker','classification']))
    cfg=replace(v2.V2Config(),max_positions=1,maximum_position_weight=1.,maximum_sector_weight=1.,
        target_volatility=5.,minimum_holding_calendar_days=35,decision_interval_weeks=1,
        minimum_trade_eur=500.,rebalance_band_weight=.06,fixed_fee_eur=1.,default_slippage_bps_per_side=10.)
    def select(day,s,r,valid,positions,cfg):
        return list(s.where(valid).dropna().sort_values(ascending=False).index[:1])
    try:
        result=sim.simulate_tax_aware(features,score,eligible,membership,pd.Series(1.,index=dates),
            pd.Series(0.,index=dates),None,cfg,raw,str(start.date()),10000.,'GEM_ETF_MATCHED',t9.TaxConfig('italian_tax',True),
            cash_reserve_fraction=.01,name_selector=select,liquidate_on_final_session=False,max_monthly_orders=3)
    finally:v1._weekly_execution_map=oldmap
    result.equity.rename('net_liquidation_nav_usd_proxy').to_csv(out/'GEM_ETF_MATCHED_nav.csv')
    result.orders.to_csv(out/'GEM_ETF_MATCHED_orders.csv',index=False)
    monthly=pd.to_datetime(result.orders.date).dt.to_period('M').value_counts()
    assert monthly.max()<=3
    rows.append(metric(result.equity,100*result.exposure.mean(),'GEM_ETF_MATCHED',len(result.orders)))
    pd.DataFrame(rows).to_csv(out/'ETF_comparison.csv',index=False)
    print('ETF RESULTS',json.dumps(rows,default=float),flush=True)
