#!/usr/bin/env python3
"""Matched public-ETF benchmark audit. Research only; no PAPER state."""
import argparse, hashlib, importlib.util, json, math, sys, types, urllib.request, urllib.parse
from pathlib import Path
import numpy as np
import pandas as pd
import run_huber_calendar_audit as audit
import run_residual_robust as robust
import run_residual_protected as base
OUT=Path(__file__).parent/'results_huber_benchmark_audit'
audit.OUT=robust.OUT=base.OUT=OUT
ROOT=Path(__file__).resolve().parents[1]
def optional_etf(ticker,meta):
    start=int(pd.Timestamp('2008-01-01',tz='UTC').timestamp());end=int(pd.Timestamp('2025-12-13',tz='UTC').timestamp())
    errors=[]
    for host in ('query1.finance.yahoo.com','query2.finance.yahoo.com'):
        try:
            url=f'https://{host}/v8/finance/chart/{urllib.parse.quote(ticker)}?period1={start}&period2={end}&interval=1d&includeAdjustedClose=true'
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(req,timeout=45) as r:raw=r.read()
            item=json.loads(raw)['chart']['result'][0]
            vals=item['indicators']['adjclose'][0]['adjclose']
            ix=pd.to_datetime(item['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
            p=pd.Series(vals,index=ix,dtype=float).dropna()
            p=p[~p.index.duplicated(keep='last') & (p>0)].sort_index()
            if len(p)<250:raise ValueError('Insufficient adjusted close history')
            meta[ticker]=dict(source=url,sha256=hashlib.sha256(raw).hexdigest(),first=str(p.index[0].date()),last=str(p.index[-1].date()),n=len(p))
            return p
        except Exception as exc:errors.append(str(exc))
    meta[ticker]=dict(status='UNAVAILABLE',errors=errors)
    return None

def equal_index(C,roster):
    # At prior close equal-weight the then-eligible roster; no lookahead
    # renormalization on today's missing returns. Flat mark is a diagnostic
    # convention for missing names, not an actual corporate action recovery.
    p=np.asarray(C,dtype=float);ret=np.zeros(len(p));missing=np.zeros(len(p));n=np.zeros(len(p),int)
    for i in range(1,len(p)):
        j=np.flatnonzero(roster[i-1]);n[i]=len(j)
        if not len(j):continue
        ok=np.isfinite(p[i,j])&np.isfinite(p[i-1,j])&(p[i-1,j]>0)
        missing[i]=1-ok.mean()
        ret[i]=np.sum(p[i,j[ok]]/p[i-1,j[ok]]-1)/len(j)
    return np.cumprod(1+ret),missing,n

def v23_replay(vdir,windows):
    # Frozen engine hash checked before adding NAV-only instrumentation.
    # No changes to its decision or fill logic; native bond tax and risk-free
    # yield differ from Huber. Label this separate native-accounting control.
    spec=importlib.util.spec_from_file_location('v23_runner',vdir/'run_extended.py')
    vrun=importlib.util.module_from_spec(spec);sys.modules[spec.name]=vrun;spec.loader.exec_module(vrun)
    engine,sha=vrun.check_reference()
    src=engine.read_text()
    marker='            nv=total_nav(i);daily_ret='
    assert src.count(marker)==1
    diag='''            diag_net=core.cash+sat.cash+def_cash-stamp
            for sl in (core,sat):
                if sl.units>0:
                    gross=sl.units*self.price[i]*(1-c["slippage_each_side"])-c["strategy_fixed_fee_eur"]
                    diag_net+=gross-max(gross-sl.basis,0)*c["tax_equity"]
            if def_units>0:
                gross=def_units*self.bond[i]*(1-c["slippage_each_side"])-c["strategy_fixed_fee_eur"]
                diag_net+=gross-max(gross-def_basis,0)*c["tax_bond"]
            diagnostic.append(diag_net)
'''
    # A local list on module, reset each run; no effect on state machine.
    mod=types.ModuleType('v23_diagnostic');mod.__file__=str(engine);sys.modules[mod.__name__]=mod
    exec(compile(src.replace(marker,diag+marker),str(engine),'exec'),mod.__dict__)
    mod.xirr=vrun.stable_xirr_factory(mod)
    cfg0=json.loads((vrun.EXTRACT/'config.json').read_text())
    pinned=json.loads((vrun.EXTRACT/'data/stress_scores_precomputed.json').read_text())
    yy,mm=map(int,pinned['start'].split('-'));scores={}
    for val in pinned['scores']:
        scores[f'{yy:04}-{mm:02}']=int(val);mm+=1
        if mm==13:mm=1;yy+=1
    rows=vrun.load_ff_csv((vrun.EXTRACT/'data/F-F_Research_Data_Factors_daily.csv').read_bytes())
    out=[]
    for label,a,b in windows:
        cfg=dict(cfg0,start_date=a,end_date=b,initial_eur=10000.,monthly_pac_eur=0.,strategy_fixed_fee_eur=1.,slippage_each_side=.001,tax_equity=.26,annual_stamp_proxy=.002)
        data=[dict(r) for d,r in sorted(rows.items()) if a<=d<=b]
        if not data or data[0]['date']!=a or data[-1]['date']!=b:continue
        for mode in ('native','zero_cash_yield'):
            rr=[dict(r,rf=0.) if mode=='zero_cash_yield' else dict(r) for r in data]
            mod.load_ff=lambda start,end:[dict(r) for r in rr if start<=r['date']<=end]
            missing=vrun.stress_override(mod,'carry',scores)
            mod.diagnostic=[]
            sim=mod.Simulator(cfg,OUT)
            result,nav,flows=sim.run()
            assert abs(mod.diagnostic[-1]-result['final_liquidated_eur'])<1e-6
            assert result['total_contributions_eur']==10000.
            dts=pd.DatetimeIndex([r['date'] for r in rr])
            m=base.metrics(mod.diagnostic,dts,0,len(dts)-1,result['orders_total'],{})
            out.append(dict(window=label,strategy='V23_original_'+mode,engine_sha256=sha,**m,native_twr_cagr=100*result['twr_cagr_net'],native_twr_dd=100*result['max_drawdown'],pac_orders=result['orders_pac'],tax_bond=cfg['tax_bond'],unknown_stress_months=';'.join(sorted(missing))))
    return out

def main(data,vdir):
    OUT.mkdir(exist_ok=True)
    days,names,C,O,V,M,F,coverage,members=base.load(data)
    # Features need only modern period but keep all history so signal and
    # confirmed regime match the previous research exactly.
    lr,ratio,adv,vol,recent,ols,alpha,ts,beta,binary,progressive=robust.features(days,C,V,M,F)
    del O,V,vol,ols,beta,progressive
    ex=audit.stabilize(binary,binary)
    roster=robust.make_roster(M,C,adv,alpha,'liquid100')
    rank,top=robust.ranking(ts,roster)
    available=(roster.sum(1)>=90)&(coverage>=.95)
    snapshot=ROOT/'research_long/results_external_matched/ETF_adjusted_close_usd.csv'
    archived=pd.read_csv(snapshot,parse_dates=['date']).set_index('date')
    meta={'archive':dict(path=str(snapshot.relative_to(ROOT)),sha256=base.digest(snapshot),columns=list(archived.columns),first=str(archived.index[0].date()),last=str(archived.index[-1].date()))}
    etfs={'SPY':archived.SPY}
    for ticker in ('RSP','URTH','VT'):
        p=optional_etf(ticker,meta)
        if p is not None:etfs[ticker]=p
    # Save actual downloaded adjusted closes; missing values remain missing.
    pd.DataFrame(etfs).to_csv(OUT/'etf_adjusted_close.csv',index_label='date')
    P={k:p.reindex(days).to_numpy(float) for k,p in etfs.items()}
    ew,missing,n=equal_index(C,roster)
    pd.DataFrame(dict(date=days,top100_count=n,missing_return_fraction=missing,index=ew)).to_csv(OUT/'top100_equal_weight_audit.csv',index=False)
    windows=[('2012_2025','2012-02-01','2025-11-28'),('modern','2016-02-01','2025-11-28'),('recent','2021-01-04','2025-11-28'),('covid','2020-01-02','2020-12-31'),('bear2022','2022-01-03','2022-12-30')]
    configs=[('Calendar',3,'calendar',0),('Rolling21',3,'rolling',0),('Event',0,'event',0),('Unconstrained',0,'calendar',0)]
    rows=[];skips=[];vwin=[]
    def record(label,strategy,r,**extra):rows.append(dict(window=label,strategy=strategy,**r,**extra))
    for label,a,b in windows:
        s=days.searchsorted(a);e=days.searchsorted(b,side='right')-1
        if not available[s-1] or np.mean(available[s-1:e])<.95:raise RuntimeError('Insufficient roster '+label)
        vwin.append((label,str(days[s].date()),str(days[e].date())))
        record(label,'FF_passive',base.passive(days,F,s,e))
        record(label,'FF_protected',robust.passive_scaled(days,F,ex,s,e))
        # Equal weighted synthetic index is gross before internal rebalances.
        g=10000*ew[s:e+1]/ew[s]
        record(label,'Top100_equal_weight_gross',base.metrics(g,days,s,e,0,{}),mean_missing_return_pct=100*np.mean(missing[s+1:e+1]),max_missing_return_pct=100*np.max(missing[s+1:e+1]),note='Daily equal weight, missing marks flat, no constituent costs/tax; diagnostic only')
        record(label,'Top100_equal_weight_hypothetical_index_net',base.passive(days,ew,s,e),note='Hypothetical index wrapper, internal turnover free; not investable backtest')
        for ticker,p in P.items():
            if not np.all(np.isfinite(p[s:e+1])&(p[s:e+1]>0)):
                skips.append(dict(window=label,strategy=ticker,status='INCOMPLETE_ADJUSTED_CLOSE'));continue
            record(label,ticker+'_BH',base.passive(days,p,s,e))
            record(label,ticker+'_FF_protected',robust.passive_scaled(days,p,ex,s,e),note='Same Fama-French regime as Atlas, not ETF-specific')
            # Own-index protection if 200 previous observed closes available.
            if s>=200 and np.all(np.isfinite(p[s-200:e+1])):
                start=np.flatnonzero(np.isfinite(p)&(p>0))[0]
                local=base.market_regime(p[start:e+1]).astype(float)
                own=np.zeros(len(days));own[start:e+1]=audit.stabilize(local,local)
                record(label,ticker+'_own_protected',robust.passive_scaled(days,p,own,s,e))
        for nm,cap,mode,shift in configs:
            r,nav,events,weights=audit.simulate(days,names,C,M,lr,ratio,recent,alpha,ts,rank,top,ex,s,e,10,cap,False,0.,mode,shift,10000.)
            if np.all(np.isfinite(P['SPY'][s-1:e+1])):
                r.update({'spy_'+k:v for k,v in audit.matched(days,P['SPY'],weights,s,e,10000.,trade=True).items()})
            record(label,'Atlas_'+nm,r)
        pd.DataFrame(rows).to_csv(OUT/'comparison.csv',index=False)
        print('DONE',label,flush=True)
    try:
        vrows=v23_replay(vdir,vwin)
        pd.DataFrame(vrows).to_csv(OUT/'v23_native_comparison.csv',index=False)
    except Exception as exc:
        skips.append(dict(strategy='V23_original',status='REPLAY_FAILED',error=repr(exc)))
        print('V23 REPLAY FAILED',repr(exc),flush=True)
    (OUT/'manifest.json').write_text(json.dumps(dict(data_sha256={p.name:base.digest(p) for p in data.iterdir() if p.is_file()},etf_sources=meta,skips=skips,limitations=['Same USD adjusted-price units, cash zero for main comparison, hypothetical 26% tax/1 unit fee/10bp slippage/0.2% stamp; historical dividend withholding and FX not modeled','SPY is ETF adjusted close proxy for S&P500 Total Return, RSP for S&P500 Equal Weight, URTH for MSCI World, VT for FTSE Global All Cap; optional data skipped rather than imputed','Top100 daily equal-weight hypothetical index lacks internal execution costs and corporate action settlement; missing returns marked flat and audited','V2.3 frozen code SHA verified; NAV instrumentation only, zero PAC, native accounting differs (tax loss offsets, bond tax, stamp convention, risk-free cash). Native and zero-cash-yield variants separately labeled. V2.3 retains frozen proxy returns and macro scores; not same ETF instrument. No exact common fiscal engine claim.','Historical period restricted to actual available ETF data, no synthetic pre-inception returns; no independent OOS inference']),indent=2))
    print('ALL DONE',len(rows),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('vdir',type=Path);args=ap.parse_args();main(args.data,args.vdir)
