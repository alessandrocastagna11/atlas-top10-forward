"""Scheduled, isolated native EOD audit; no order execution, no vendor data publication.
The frozen legacy roster defines scope only. Fresh quotes come from the DataHub
Yahoo adapter, without invoking or waiting for the financial model.
"""
import argparse,asyncio,datetime as dt,hashlib,json,math,os
from pathlib import Path
from zoneinfo import ZoneInfo
from collections import Counter
import pandas as pd
import exchange_calendars as xc
from .store import Store,digest,encode
from .native import capture
from .calendars import ExchangeCalendars
from .yahoo import Yahoo
from .acquisition import Request

UTC=dt.timezone.utc
SUFFIX={'.T':'XTKS','.HK':'XHKG','.KS':'XKRX','.TW':'XTAI','.L':'XLON',
 '.SW':'XSWX','.TO':'XTSE','.AS':'XAMS','.PA':'XPAR','.DE':'XETR',
 '.AX':'XASX','.MI':'XMIL','.MC':'XMAD','.SI':'XSES',
 '.OL':'XOSL','.CO':'XCSE','.HE':'XHEL','.SR':'XSAU','.NS':'XNSE'}
US_EXCHANGES={'NYQ':'XNYS','NMS':'XNAS','NGM':'XNAS','NCM':'XNAS','ASE':'XNYS','PCX':'XNYS','BTS':'XNYS'}

def due(now):
    cal=xc.get_calendar('XNYS')
    day=cal.date_to_session(now.astimezone(ZoneInfo('America/New_York')).date(),direction='previous')
    if now<cal.session_close(day).to_pydatetime()+dt.timedelta(minutes=90):
        day=cal.previous_session(day)
    return day.date().isoformat()

def read(p):return json.loads(Path(p).read_text())
def finite(v):return isinstance(v,(int,float)) and math.isfinite(v)
def save(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    raw=encode(obj)
    tmp=p.with_suffix('.tmp');tmp.write_bytes(raw);tmp.replace(p)
def last_value(frame,key):
    if key not in frame or frame[key].dropna().empty:return None
    return frame[key].dropna().iloc[-1].item() if hasattr(frame[key].dropna().iloc[-1],'item') else frame[key].dropna().iloc[-1]

def build_plan(frames,target,cal,sessions):
    listings={};unsupported={};fx={}
    for s,frame in sorted(frames.items()):
        ticker=s.removeprefix('G::')
        try:venue,market=sessions.venue(ticker)
        except ValueError:unsupported[s]='UNKNOWN_VENUE';continue
        exchange=last_value(frame,'listing_exchange_vendor')
        currency=last_value(frame,'quote_currency')
        scale=last_value(frame,'quote_unit_scale')
        if not exchange or not currency or scale not in (1,.01):
            unsupported[s]='UNVERIFIED_LISTING_METADATA';continue
        if ticker.endswith('=X'):
            fx[s]={'ticker':ticker,'exchange':exchange,'mic':'FX_WEEKDAY_DIAGNOSTIC',
                   'timezone':market.zone,'currency':currency,'unit':currency,'session':target}
            continue
        mic=US_EXCHANGES.get(exchange) if venue=='USA' else SUFFIX.get(venue)
        if not mic or (mic=='XNSE' and exchange!='NSI'):unsupported[s]='CALENDAR_UNVERIFIED';continue
        listing={'ticker':ticker,'exchange':exchange,'mic':mic,'timezone':market.zone,
                 'currency':currency,'unit':'GBp' if scale==.01 else currency}
        # Different exchange holidays use the last actual local session <= US target.
        day=dt.date.fromisoformat(target)
        for _ in range(8):
            state,close,_=cal.session(listing,day.isoformat())
            if state=='HEALTHY':
                listing['session']=day.isoformat();listings[s]=listing;break
            if state!='MARKET_CLOSED':
                unsupported[s]=state;break
            day-=dt.timedelta(days=1)
        else:unsupported[s]='NO_LOCAL_SESSION'
    return listings,fx,unsupported

def compare_frame(frame,row):
    day=row['session']
    if pd.Timestamp(day) not in frame.index:return 'REFERENCE_SESSION_MISSING'
    ref=frame.loc[pd.Timestamp(day)]
    scale=.01 if row['unit']=='GBp' else 1.
    raw=row['raw_close']*scale
    adj=row.get('adjusted_close')
    if not finite(adj) or not finite(float(ref['raw_close'])) or not finite(float(ref['adj_close'])):
        return 'ADJUSTED_BASIS_UNAVAILABLE'
    if not math.isclose(raw,float(ref['raw_close']),rel_tol=1e-6,abs_tol=1e-6):
        return 'RAW_CLOSE_DISAGREES'
    if not math.isclose(adj*scale,float(ref['adj_close']),rel_tol=1e-6,abs_tol=1e-6):
        return 'ADJUSTED_CLOSE_DISAGREES'
    return 'MATCH'

async def fx_observe(listings,target,sessions):
    # FX uses vendor date labeling rather than an equity MIC. No official
    # FX calendar is certified; exact date, direct cross identity, currency
    # and conservative NY rollover are mandatory. Never use an inverse proxy.
    import urllib.parse,urllib.request
    from zoneinfo import ZoneInfo
    sem=asyncio.Semaphore(3)
    day=dt.date.fromisoformat(target)
    def fetch(symbol,listing):
        if dt.datetime.now(UTC)<sessions.release_time_utc(symbol,day):
            return None
        midnight=dt.datetime.combine(day,dt.time.min,UTC)
        args=urllib.parse.urlencode({'period1':int((midnight-dt.timedelta(days=3)).timestamp()),
            'period2':int(min(midnight+dt.timedelta(days=2),dt.datetime.now(UTC)).timestamp()),'interval':'1d'})
        for host in ('query1','query2'):
            try:
                url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+urllib.parse.quote(symbol,safe='')+'?'+args
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 Atlas DataHub','Cache-Control':'no-cache'}),timeout=10) as f:
                    payload=f.read(2000000)
                data=json.loads(payload)['chart']['result'][0];meta=data['meta']
                currency,scale=sessions.normalize_currency(meta['currency'])
                if meta['symbol'].upper()!=symbol or currency!=symbol[3:6] or currency!=listing['currency'] or scale!=1:
                    continue
                zone=ZoneInfo(meta['exchangeTimezoneName'])
                dates=[dt.datetime.fromtimestamp(x,UTC).astimezone(zone).date() for x in data['timestamp']]
                if dates.count(day)!=1:continue
                i=dates.index(day);p=data['indicators']['quote'][0]['close'][i]
                if not finite(p) or p<=0:continue
                return {'session':target,'currency':currency,'unit':currency,'raw_close':p,
                    'adjusted_close':p,'source_sha256':hashlib.sha256(payload).hexdigest(),
                    'observed_at':dt.datetime.now(UTC).isoformat(),'calendar_certified':False}
            except Exception:continue
        return None
    async def one(symbol,listing):
        async with sem:return symbol,await asyncio.to_thread(fetch,symbol,listing)
    return dict(await asyncio.gather(*(one(s,l) for s,l in listings.items())))


def same_holdings_nav(cash,holdings,session,rows,fx,legacy_nav,base):
    missing=[];total=cash
    for h in holdings:
        s=h['symbol'];r=rows.get(s)
        if r is None or r['session']!=h['session']:
            missing.append(s);continue
        c=r['currency'];rate=1.
        if c!='EUR':
            f=fx.get('EUR'+c+'=X')
            if not f or f['session']!=session or f['raw_close']<=0:
                missing.append(s+' FX');continue
            rate=f['raw_close']
        p=r.get(h.get('basis','raw_close'))
        if not finite(p) or p<=0:
            missing.append(s+' BASIS');continue
        total+=h['quantity']*p*(.01 if r['unit']=='GBp' else 1.)/rate
    value=None if missing else total
    return {'legacy_nav_eur':legacy_nav,'shadow_same_holdings_nav_eur':value,
            'delta_eur':None if value is None else value-legacy_nav,
            'legacy_index_100':100*legacy_nav/base if base else None,
            'shadow_same_holdings_index_100':100*value/base if value is not None and base else None,
            'missing':missing,'positions':len(holdings),
            'mode':'SAME_HOLDINGS_REVALUATION_ONLY','independent_orders':None,
            'financial_parity':'NOT_TESTED'}

def top5_holdings(state,status):
    source=status.get('source') or {}
    dates=source.get('ticker_price_dates') or {}
    mapping=source.get('ticker_to_market_symbol') or {}
    return [{'symbol':mapping.get(s,s.removeprefix('G::')),'quantity':x['shares'],
             'session':dates[s]} for s,x in state['positions'].items()]

def alpha_fx_bridge(state,rows,session,shadow):
    # For positions still marked at an actual entry-day fill, independently
    # compare the native close using the exact FX conversion stored in the ledger.
    # This explains differences without changing the execution/accounting policy.
    if shadow is None:return None
    total=state['cash_eur']
    for symbol,h in state['positions'].items():
        candidates=[o for o in state['orders'] if o['symbol']==symbol and
            o['side']=='BUY' and o['local_session']==h['mark_session']]
        row=rows.get(symbol)
        if len(candidates)!=1 or not row or row['session']!=h['mark_session']:
            return None
        order=candidates[0];rate=order['currency_per_eur'];q=order['quote']
        if not math.isclose(order['quantity'],h['quantity'],rel_tol=1e-10):return None
        if not math.isclose(q['native_close']*q['unit_scale']/rate,h['mark_eur'],rel_tol=1e-8):return None
        if row['currency']!=h['currency']:return None
        total+=h['quantity']*row['raw_close']*(.01 if row['unit']=='GBp' else 1.)/rate
    legacy=state['cash_eur']+sum(x['quantity']*x['mark_eur'] for x in state['positions'].values())
    return {'same_recorded_fx_nav_eur':total,'native_close_delta_eur':total-legacy,
            'fx_basis_delta_eur':shadow-total,'interpretation':'ENTRY_DAY_RECORDED_FX_BRIDGE_NOT_REACCOUNTING'}

def portfolio_rows(root,session,rows,fx):
    result={}
    specs=[('confidence70','original/strict_shadow/v4_exact_source/forward/portfolio.json',None),
        ('hybrid_v66','hybrid/hybrid_v66/ledger/latest.json','portfolio'),
        ('ensemble40','structural/structural_live/ledger/ensemble40/latest.json','portfolio'),
        ('robust_allocation','structural/structural_live/ledger/robust/latest.json','portfolio')]
    for name,p,k in specs:
        try:
            a=read(root/p);a=a[k] if k else a
            assert a['real_orders']==0 and a['real_money_orders']==0
            if a['valuation_session']!=session:raise ValueError('DIFFERENT_SESSION')
            h=[{'symbol':x['market_symbol'],'quantity':x['shares'],'session':x['price_source_date']} for x in a['holdings']]
            result[name]=same_holdings_nav(a['cash_eur'],h,session,rows,fx,a['nav_mark_to_market_eur'],a['initial_capital_eur'])
            result[name].update(orders_legacy=a['orders_total'],state_sha256=digest(encode(a)),session=session)
        except Exception as e:result[name]={'status':'PENDING','error_type':type(e).__name__}
    try:
        a=read(root/'top5/challenger_top5/state.json')
        if a['valuation_session']!=session:raise ValueError('DIFFERENT_SESSION')
        latest=read(root/'top5/challenger_top5/latest_status.json')
        if a['positions'] and latest.get('nav_valuation_session')!=session:raise ValueError('TOP5_MARK_SESSION_UNVERIFIED')
        h=top5_holdings(a,latest)
        result['top5_mom10']=same_holdings_nav(a['cash_eur'],h,session,rows,fx,a['nav_eur'],a['capital_initial_eur'])
        result['top5_mom10'].update(orders_legacy=len(a['orders']),state_sha256=digest(encode(a)),session=session)
    except Exception as e:result['top5_mom10']={'status':'PENDING','error_type':type(e).__name__}
    try:
        a=read(root/'alpha/alpha_v2_live/state.json')
        latest=read(root/'alpha/alpha_v2_live/latest.json')
        assert latest['real_money_authorized'] is False
        p=latest['portfolio'];h=[{'symbol':s,'quantity':x['quantity'],'session':x['mark_session']} for s,x in a['positions'].items()]
        if any(x['session']!=session for x in h):raise ValueError('DIFFERENT_SESSION')
        if p['valuation_session']!=session:raise ValueError('DIFFERENT_SESSION')
        legacy_nav=p['nav_mark_to_market_eur']
        result['alpha_v2']=same_holdings_nav(a['cash_eur'],h,session,rows,fx,legacy_nav,a['initial_eur'])
        result['alpha_v2'].update(orders_legacy=len(a['orders']),state_sha256=digest(encode(a)),session=session,
                                  legacy_basis='PUBLISHED_GROSS_MARK_TO_MARKET',
                                  fx_bridge=alpha_fx_bridge(a,rows,session,result['alpha_v2']['shadow_same_holdings_nav_eur']))
    except Exception as e:result['alpha_v2']={'status':'PENDING','error_type':type(e).__name__}
    try:
        a=read(root/'pac/atlas_etf_pac/state.json');r=read(root/'pac/atlas_etf_pac/reports/latest_status.json')
        assert r['real_broker_orders']==0
        if a['last_processed_session']!=session:raise ValueError('DIFFERENT_SESSION')
        h=[{'symbol':'CSBGE3.MI' if k=='BOND' else 'EUNL.DE','quantity':v['units'],'session':session,'basis':'adjusted_close'}
           for k,v in a['balances'].items() if v['units']>0]
        cash=sum(v['cash_eur'] for v in a['balances'].values())-a.get('stamp_accrued_eur',0)
        result['etf_pac']=same_holdings_nav(cash,h,session,rows,fx,r['nav_eur'],None)
        result['etf_pac'].update(orders_legacy=len(a['orders']),state_sha256=digest(encode(a)),session=session,
            legacy_twr_pct=r['cumulative_twr_pct'],contributed_eur=r['contributed_eur'])
    except Exception as e:result['etf_pac']={'status':'PENDING','error_type':type(e).__name__}
    return result

async def run(root,out,db):
    import market_sessions as sessions,shared_inputs
    now=dt.datetime.now(UTC);target=due(now)
    forward=root/'original/strict_shadow/v4_exact_source/forward'
    status=read(forward/'latest_status.json');desc=status.get('last_verified_shared_input') or status['shared_input']
    _,frames,cash=shared_inputs.load(forward,desc,desc['decision_session'],desc['roster_sha256'])
    cal=ExchangeCalendars();listings,fx_list,unsupported=build_plan(frames,target,cal,sessions)
    # PAC listings explicitly scoped, no dependency on Confidence70 success.
    for s,mic,exchange,zone in [('EUNL.DE','XETR','GER','Europe/Berlin'),('CSBGE3.MI','XMIL','MIL','Europe/Rome')]:
        if s not in listings:
            state,_,_=cal.session({'mic':mic,'timezone':zone},target)
            if state=='HEALTHY':listings[s]={'ticker':s,'mic':mic,'exchange':exchange,'timezone':zone,'currency':'EUR','unit':'EUR','session':target}
    store=Store(db)
    plan={'session':target,'listings':listings,'requirements':{'comparison_scope':list(listings)}}
    adapter=Yahoo(listings,sessions.normalize_currency)
    key=await capture(store,adapter,cal,plan)
    snap=store.status(key)
    rows={s:json.loads(store.read(k)) for s,k in snap['observations'].items()}
    fx=await fx_observe(fx_list,target,sessions)
    checks={}
    for s,frame in frames.items():
        row=rows.get(s) or fx.get(s)
        if row is None:checks[s]=unsupported.get(s,snap['listing_states'].get(s,'FX_MISSING'))
        elif desc['decision_session']!=target:checks[s]='LEGACY_NOT_SAME_SESSION'
        else:checks[s]=compare_frame(frame,row)
    observed=dt.datetime.now(UTC).isoformat()
    result={'schema':1,'mode':'SHADOW_NATIVE_EOD_AUDIT','state':'EXECUTION_BLOCKED',
      'session':target,'started_at_utc':now.isoformat(),'finished_at_utc':observed,
      'reference_session':desc['decision_session'],'reference_sha256':desc['sha256'],
      'reference_roster_sha256':desc['roster_sha256'],'reference_series_count':len(frames),
      'independent_acquisition_same_vendor':True,'native_snapshot_sha256':key,
      'native_coverage':snap['coverage'],'fx_received':sum(v is not None for v in fx.values()),
      'provider_diagnostics':dict(adapter.diagnostics),
      'fx_source_sha256':{s:v['source_sha256'] for s,v in fx.items() if v},
      'fx_expected':len(fx_list),'fx_calendar_certified':False,
      'comparison_counts':dict(Counter(checks.values())),'comparison_by_symbol':checks,
      'unsupported':unsupported,'portfolios':portfolio_rows(root,target,rows,fx),
      'financial_parity':'NOT_TESTED','formal_30_session_window_started':False,
      'raw_storage':'EPHEMERAL_SQLITE_NO_VENDOR_DATA_PUBLISHED','public_audit_only':True}
    save(out/'latest.json',result)
    save(out/'runs'/(observed.replace(':','').replace('+','_')+'.json'),result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('comparison_by_symbol','unsupported')},allow_nan=False))

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--db',type=Path,required=True)
    a=p.parse_args()
    try:asyncio.run(run(a.root,a.out,a.db))
    except Exception as e:
        observed=dt.datetime.now(UTC).isoformat()
        result={'mode':'SHADOW_NATIVE_EOD_AUDIT','state':'EXECUTION_BLOCKED','status':'FAILED','error_type':type(e).__name__,'finished_at_utc':observed,'formal_30_session_window_started':False}
        save(a.out/'latest.json',result);save(a.out/'runs'/(observed.replace(':','').replace('+','_')+'.json'),result)
        raise
if __name__=='__main__':main()
