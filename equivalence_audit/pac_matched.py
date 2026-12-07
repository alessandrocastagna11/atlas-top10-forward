"""Research-only matched-input audit. No forward ledger or trading writes.
Run the archived historical Simulator and actual live ledger_process.
The ETF intersection is a synthetic shared calendar for this experiment, not
an assertion of exchange-specific execution availability.
"""
from __future__ import annotations
import copy,csv,datetime as dt,hashlib,inspect,json,math,sys,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'atlas_etf_pac'
sys.path.insert(0,str(P))
import engine as live
from v23_original import atlas_v23_live as signal
from v23_original import atlas_v23_pac_stress as hist
UTC=dt.timezone.utc

def read_csv(path):
    with path.open() as f:return {r['date']:float(r['close']) for r in csv.DictReader(f)}

def metric(rows,orders,initial,contrib):
    first,last=rows[0],rows[-1]
    y=(dt.date.fromisoformat(last['date'])-dt.date.fromisoformat(first['date'])).days/365.25
    return {'sessions':len(rows),'start':first['date'],'end':last['date'],'nav_eur':last['nav_eur'],
        'twr_cagr_pct':100*(last['twr_index']**(1/y)-1),
        'max_dd_pct':100*min(r['twr_index']/max(x['twr_index'] for x in rows[:i+1])-1 for i,r in enumerate(rows)),
        'orders':orders,'contributed_eur':initial+contrib}

class CommonCalendar:
    def __init__(self,days):self.days=set(days)
    def is_session(self,d):return str(pd.Timestamp(d).date()) in self.days
    def session_close(self,d):return pd.Timestamp(str(pd.Timestamp(d).date())+'T16:30:00Z')
    def sessions_in_range(self,a,b):return [pd.Timestamp(d) for d in sorted(self.days) if str(a.date())<=d<=str(b.date())]

def trace_original_signal(rows,cfg,stress):
    # Instrument the archived function to expose its internal *current-bar*
    # pending state. No altered decisions or future observations.
    src=inspect.getsource(signal.replay_strategy)
    anchor='        hist.append({'
    assert src.count(anchor)==1
    extra='''        pending_audit=[]
        if p_sat == "EXIT": pending_audit.append("SELL_SATELLITE_NEXT_SESSION")
        if p_sat == "ENTRY": pending_audit.append("BUY_SATELLITE_NEXT_SESSION")
        if p_core_exit: pending_audit.append("SELL_CORE_NEXT_SESSION")
        if p_core_entry: pending_audit.append("BUY_CORE_NEXT_SESSION")
'''
    src=src.replace(anchor,extra+anchor).replace('"stress_score": rg["score"], "executed": ";".join(executed),','"stress_score": rg["score"], "executed": ";".join(executed), "pending_audit":pending_audit,')
    ns=dict(vars(signal));exec(compile(src,'<audit-only-instrumentation>','exec'),ns)
    result=ns['replay_strategy'](rows,cfg,stress)
    exact=signal.replay_strategy(rows,cfg,stress)
    assert result.events==exact.events
    assert {k:v for k,v in result.latest.items() if k!='pending_audit'}==exact.latest
    return result.history

def run_window(days,E,B,macro,rf,cfg0,hcfg0,variant):
    eq=[{'date':d,'close':E[d]} for d in days]
    bd=[{'date':d,'close':B[d]} for d in days]
    cfg=copy.deepcopy(cfg0);cfg.update(initial_cash_eur=10000.,activation_date=days[0],monthly_contribution_first_month=days[0][:7])
    hcfg=copy.deepcopy(hcfg0);hcfg.update(start_date=days[0],end_date=days[-1],initial_eur=10000.,monthly_pac_eur=250.)
    histrows=[{'date':d,'ret':0. if i==0 else E[d]/E[days[i-1]]-1,
               'rf':rf.get(d,0.) if variant!='zero_rf' else 0.} for i,d in enumerate(days)]
    with patch.object(hist,'load_ff',return_value=histrows),patch.object(hist,'load_shiller_monthly',return_value=({},macro['gs10'])),patch.object(hist,'load_fred_monthly',side_effect=lambda n:macro['aaa'] if n=='AAA.csv' else macro['baa']),patch.object(hist,'load_six_portfolios_monthly',return_value=macro['six']):
        h=hist.Simulator(hcfg,Path('.'))
    # Same actual equity, bond and macro vintages, not the historical proxies.
    h.price=[E[d] for d in days];h.bond=[B[d] for d in days]
    h.rf_month_annualized=macro['rf_annualized']
    h.term_months=[(k,macro['gs10'][k]-macro['rf_annualized'][k]) for k in sorted(macro['gs10']) if k in macro['rf_annualized']]
    h.term_index={k:i for i,(k,_) in enumerate(h.term_months)}
    h.dd=[];h.dd5=[];h.dd10=[];h.sma150=[];h.bull=[];h.r10=[];peak=-math.inf
    for i,p in enumerate(h.price):
        peak=max(peak,p);h.dd.append(p/peak-1);h.dd5.append(hist.rolling_mean(h.dd,i,5));h.dd10.append(hist.rolling_mean(h.dd,i,10))
        s=hist.sma(h.price,i,150);h.sma150.append(s);h.bull.append(i>=154 and math.isfinite(s) and p>s and s>h.sma150[i-5]);h.r10.append(hist.mom(h.price,i,10))
    hr,hnav,_=h.run()
    stress=live.CausalStress(cfg,macro)
    traced=trace_original_signal(eq,cfg,stress)
    from pac_historical_accounting import audit as accounting_audit
    exact_accounting=accounting_audit(h,histrows,traced,signal.replay_strategy(eq,cfg,stress).events,hnav)
    if variant=='zero_rf':
        result=metric(hnav,hr['orders_total'],10000,hr['total_contributions_eur']-10000)
        result['historical_accounting_candidate']=exact_accounting
        return result
    calendar=CommonCalendar(days)
    state=live.seed(cfg)
    # Synchronize invested starting state, not the different real launch dates.
    for sleeve in ('CORE','SATELLITE'):
        live.trade(state,cfg,sleeve,'BUY','INITIAL',E[days[0]],days[0],days[0],'MATCHED_RESEARCH_OPENING_SEED')
    state['last_processed_session']=days[0];state['last_price_session']=days[0]
    val=live.value(state,{'EQUITY':E[days[0]],'BOND':B[days[0]]})
    state['nav']=[{'date':days[0],'nav_eur':val['nav_eur'],'cash_eur':val['cash_eur'],'holdings_eur':val['invested_eur'],
      'equity_eur':val['equity_eur'],'bond_eur':val['bond_eur'],'twr_index':1.,'drawdown_pct':0.,'twr_day_pct':0.}]
    state['last_deposit_month']=days[0][:7]
    n=len(days)
    with patch.object(live,'listing_calendar',return_value=calendar),patch.object(live,'completed_cutoff',side_effect=lambda now,ticker='EUNL.DE':now.date()):
        for i,d in enumerate(days):
            r=traced[i];now=dt.datetime.fromisoformat(d+'T20:00:00+00:00')
            rg=stress.regime(d)
            mom=hist.mom(h.bond,i,126)
            defensive={'recommendation':'BOND' if math.isfinite(mom) and mom>0 else 'CASH','momentum_126':mom if math.isfinite(mom) else None}
            sig={'decision_session':d,'state_label':'CORE+SATELLITE' if r['core_in'] and r['satellite_in'] else 'CORE_ONLY' if r['core_in'] else 'SATELLITE_ONLY' if r['satellite_in'] else 'DEFENSIVE/CASH',
                 'core_in':r['core_in'],'satellite_in':r['satellite_in'],'bull':r['bull'],'stress':rg,
                 'pending_original_actions':r['pending_audit'],'defensive':defensive,'method':'AUDIT_ORIGINAL_LIVE_KERNEL'}
            if i==0:
                acts=live.plan(state,cfg,sig,defensive)
                if acts:state['pending']={'decision_session':d,'created_at_utc':now.isoformat(),'proposed_orders':acts}
                continue
            feeds={'equity':[eq[i]],'bond':[bd[i]],'bond_usable':True,'macro':macro,'session':d}
            state,_=live.ledger_process(cfg,state,d,feeds,sig,now)
    # Check every historical signal state rather than assume signal parity.
    differences=[{'date':d,'backtest':[a['core_in'],a['satellite_in'],a['stress_score']],
                  'live':[b['core_in'],b['satellite_in'],b['stress_score']]}
                 for d,a,b in zip(days,hnav,traced) if (a['core_in'],a['satellite_in'],a['stress_score'])!=(b['core_in'],b['satellite_in'],b['stress_score'])]
    live_result=metric(state['nav'],len(state['orders']),10000,sum(x['amount_eur'] for x in state['contributions']))
    live_result.update(fees=sum(x['fee_eur'] for x in state['orders']),tax=sum(x['tax_proxy_eur'] for x in state['orders']),stamp=state['stamp_accrued_eur'],blocked_actions=len(state['blocked_actions']))
    back=metric(hnav,hr['orders_total'],10000,hr['total_contributions_eur']-10000)
    back.update(fees=hr['fixed_fees_eur'],tax=hr['realized_taxes_eur'],stamp=hr['stamp_proxy_eur'])
    return {'historical':back,'live':live_result,'historical_accounting_candidate':exact_accounting,'signal_mismatches':len(differences),'first_signal_differences':differences[:10],
            'max_daily_nav_difference_eur':max(abs(a['nav_eur']-b['nav_eur']) for a,b in zip(hnav,state['nav']))}

def main():
    out=ROOT/'equivalence_audit';out.mkdir(exist_ok=True)
    cfg=live.read(P/'config.json');macro=live.read(P/'live_cache/macro_v23.json')
    E=read_csv(P/'live_cache/yahoo_EUNL_DE.csv');B=read_csv(P/'live_cache/yahoo_CSBGE3_MI.csv')
    with tempfile.TemporaryDirectory() as d:
        with zipfile.ZipFile(P/'v23_original/pinned_reference.zip') as z:
            z.extract('data/F-F_Research_Data_Factors_daily.csv',d);hcfg=json.loads(z.read('config.json'))
        with patch.object(hist,'DATA',Path(d)/'data'):rf={r['date']:r['rf'] for r in hist.load_ff('2010-01-01','2025-12-31')}
    result={'method':'ORIGINAL_AND_ZERO_CASH_INTEREST_MATCHED_INPUTS_MACRO_UNCHANGED','research_only':True,
        'assumptions':['Common ETF date intersection; artificial completed-session calendar for research only',
                       'Revised observed macro history, not historical publication vintage',
                       'Real daily FF RF on dates available, zero on missing US dates',
                       'Synchronized invested 10000 EUR initial state; 250 EUR monthly thereafter',
                       'No modification of frozen strategy, audit instrumentation only exposes pending actions',
                       'Not actual historical live execution; not a certified PIT backtest'],
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (P/'engine.py',P/'v23_original/atlas_v23_live.py',P/'v23_original/atlas_v23_pac_stress.py')},'windows':[]}
    for start in ('2012-01-01','2016-01-01','2020-01-01','2022-01-01'):
        days=sorted(d for d in E if d in B and start<=d<='2025-12-31')
        r=run_window(days,E,B,macro,rf,cfg,hcfg,'base')
        r['historical_zero_rf']=run_window(days,E,B,macro,rf,cfg,hcfg,'zero_rf')
        result['windows'].append(r)
        (out/'pac_matched.json').write_text(json.dumps(result,indent=2,allow_nan=False))
        a=r['historical_zero_rf']['historical_accounting_candidate']
        assert a['order_mismatches']==0 and a['daily_field_mismatches']==0
        print(json.dumps({'start':start,'original':r['historical'],'zero_rf':r['historical_zero_rf']},allow_nan=False),flush=True)
if __name__=='__main__':main()
