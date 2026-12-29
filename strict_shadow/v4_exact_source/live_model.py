"""V4 Confidence70 original-source forward data adapter (research PAPER only).

Frozen RegionSlotAtlas chooser/sizer, original H4 rolling two-factor OLS,
original V2 continuous regime, T8, panic/rebound and tax-aware simulator.
The *universe provider*, not the strategy, is a current timestamped ACWI
holding-value proxy until independently verifiable 2026 rank panels exist.
No source can be backdated earlier than its actual recording time.
"""
from __future__ import annotations
import concurrent.futures, datetime as dt, hashlib, io, json, math, os, sys, time, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import optimize
HERE=Path(__file__).resolve().parent
LIVE=HERE.parent/'live_v4'
# Use a single exchange-session/quote-unit policy for research downloader and
# original-engine market adapter; no strategy weights or decision rules change.
if str(LIVE) not in sys.path:sys.path.insert(0,str(LIVE))
from market_sessions import is_final_bar,normalize_currency,venue
CODE=HERE/'code';E=CODE/'engine'
for directory in (str(E),str(CODE),str(HERE)):
    if directory not in sys.path:sys.path.insert(0,directory)
import equity_long_backtest as v1
import equity_long_backtest_v2 as v2
import equity_long_overlay_comparison as overlays
import equity_long_bear_tax_comparison as t9
import equity_long_v4_research as v4
import incumbent_engine as inc
import frozen_region as frozen
import live_simulator as live_sim
from dataclasses import replace

CACHE=HERE/'cache_adjusted'
FXC={'EUR':'EUR','USD':'EURUSD=X'}
SECTOR={
'Information Technology':'XLK','Financials':'XLF','Consumer Discretionary':'XLY',
'Communication':'XLC','Communication Services':'XLC','Health Care':'XLV',
'Industrials':'XLI','Consumer Staples':'XLP','Energy':'XLE','Utilities':'XLU',
'Materials':'XLB','Real Estate':'XLRE'}
ENGINE='ATLAS_UNIFIED_REGION_ROTATE_V4_CONFIDENCE_BETA070_2026-10-07'
INITIAL=10000.0
START_PAPER=pd.Timestamp('2026-11-10') # no retroactive paper fills


def latest_vintages(asof, excluded_symbols=None):
    """Only cohorts actually recorded by this decision date; no backdating.

    From the first validated 100-USA/200-RoW market-cap observation onward,
    switch the candidate ordering to issuer-cap within the ACWI candidate pool.
    This is NOT the unrestricted historically certified Top200-by-market-cap.
    """
    excluded={str(x).upper() for x in (excluded_symbols or ())}
    expanded_effective=dt.date(2026,11,30)
    last_legacy_session=dt.date(2026,11,27)
    expanded_max_age_days=3  # weekend/short outage; never silently use a 10-day-old expanded ranking
    # Last published pre-migration snapshot (Nov 27) excluded SPCX for short
    # history, with no currency exclusions. Freeze that historical selection
    # policy across the migration, independently of new candidate failures.
    legacy_excluded={'SPCX'}
    def exclusions_for(recorded):
        return legacy_excluded if asof>=expanded_effective and recorded<expanded_effective else excluded
    folder=LIVE/'dataset'/'universe'/'snapshots'
    byday={}
    for source in folder.glob('*/source.json'):
        try:
            meta=json.loads(source.read_text())
            recorded=dt.date.fromisoformat(meta['recorded_on'])
            observed=dt.datetime.strptime(meta['source_as_of'],'%b %d, %Y').date()
            if recorded>asof or observed>recorded or meta.get('type')!='ETF_HOLDING_VALUE_PROXY_NOT_MARKET_CAP':continue
            if asof>=expanded_effective and recorded>last_legacy_session:continue
            df=pd.read_csv(source.parent/'global500.csv')
            if len(df)!=500:continue
            rows=[r for r in df.to_dict('records') if pd.notna(r['symbol']) and str(r['symbol']).strip()]
            if len(rows)<450:continue
            historical_exclusions=exclusions_for(recorded)
            u=[r for r in rows if r['country']=='United States' and str(r['symbol']).upper() not in historical_exclusions][:100]
            g=[r for r in rows if r['country']!='United States' and str(r['symbol']).upper() not in historical_exclusions][:200]
            if len(u)!=100 or len(g)!=200:continue
            h=hashlib.sha256((source.parent/'global500.csv').read_bytes()).hexdigest()
            byday[recorded]=(recorded,observed,h,u,g)
        except (KeyError,ValueError,FileNotFoundError):continue
    # First verified vendor observation for a date is immutable once it is
    # accepted. Incomplete matches do not replace the existing ETF universe.
    capdir=LIVE/'dataset'/'marketcap_observed'/'observations'
    cap_kind='MARKET_CAP_USD_AS_RECORDED_WITHIN_ACWI_NOT_HISTORICAL_PIT'
    # Prospective migration only. The first expanded capture was Saturday
    # 2026-11-28, after the last published Friday decision. Preserve all
    # already observed vintages; activate expanded ranking on Monday 30.
    expanded_byday={}
    expanded_seen=False
    for source in sorted(capdir.glob('*/source.json')):
        try:
            meta=json.loads(source.read_text(encoding='utf8'))
            recorded=dt.date.fromisoformat(meta['capture_day'])
            observed=dt.datetime.fromisoformat(meta['observed_at_utc'])
            if observed.tzinfo is None:continue
            if observed.date()!=recorded or recorded>asof:continue
            if not meta.get('sufficient_for_100_usa_200_nonusa',False):continue
            if meta.get('historical_pit_market_cap_verified') is not False:continue
            is_expanded=(asof>=expanded_effective and recorded>=dt.date(2026,11,28)
                         and meta.get('candidate_pool_status')=='EXPANDED_UP_TO_750_VERIFIED_CANDIDATES'
                         and int(meta.get('candidate_pool_size',0))>=750
                         and int(meta.get('crosswalk_non_usa',0))>=200)
            if is_expanded:expanded_seen=True
            datafile=source.parent/'ranking.csv'
            df=pd.read_csv(datafile)
            if not {'market_cap_usd','symbol','sector','country','currency','market_cap_vendor_rank'}.issubset(df.columns):continue
            if df.symbol.duplicated().any() or df.market_cap_vendor_rank.duplicated().any():continue
            df['market_cap_usd']=pd.to_numeric(df['market_cap_usd'],errors='coerce')
            if df.market_cap_usd.isna().any() or not (df.market_cap_usd>0).all():continue
            ordered=df.sort_values('market_cap_usd',ascending=False).to_dict('records')
            historical_exclusions=exclusions_for(recorded)
            u=[r for r in ordered if r['country']=='United States' and str(r['symbol']).upper() not in historical_exclusions][:100]
            g=[r for r in ordered if r['country']!='United States' and str(r['symbol']).upper() not in historical_exclusions][:200]
            if len(u)!=100 or len(g)!=200:continue
            h=hashlib.sha256(datafile.read_bytes()).hexdigest()
            # Keep the first qualifying expanded observation per effective
            # date. Its capture date remains distinct from activation date.
            if is_expanded:
                effective=max(recorded,expanded_effective)
                if effective<=asof:
                    new_u=[r for r in ordered if r['country']=='United States' and str(r['symbol']).upper() not in excluded][:100]
                    new_g=[r for r in ordered if r['country']!='United States' and str(r['symbol']).upper() not in excluded][:200]
                    if len(new_u)==100 and len(new_g)==200:
                        expanded_byday.setdefault(effective,(effective,recorded,h,new_u,new_g,cap_kind))
                # Never insert the weekend expansion into the pre-cutover vintage history.
                continue
            if asof>=expanded_effective and recorded>last_legacy_session:continue
            old=byday.get(recorded)
            # Prefer the FIRST qualifying market-cap observation of the day.
            if old is None or len(old)==5:
                byday[recorded]=(recorded,recorded,h,u,g,cap_kind)
        except (KeyError,ValueError,TypeError,FileNotFoundError):continue
    if expanded_seen and not expanded_byday:
        raise ValueError('Expanded universe observed but no valid 100/200 cohort after exclusions; no narrow fallback')
    if expanded_byday:
        activation=min(expanded_byday)
        # A temporary narrow-pool acquisition must not undo the expanded
        # universe. Carry the last qualifying expanded vintage, subject to
        # the existing maximum age gate.
        for day in list(byday):
            if day>=activation:del byday[day]
        byday.update(expanded_byday)
    # Once the cap-ranked source has activated, use its most recent dated
    # observation during temporary vendor gaps. Never silently revert to the
    # ETF-weight ranking on an ordinary day just because today's cap page fails.
    cap_days=[date for date,item in byday.items() if len(item)>5]
    if cap_days:
        cap_start=min(cap_days)
        for date,item in list(byday.items()):
            if date>cap_start and len(item)==5:
                del byday[date]
    groups=sorted(byday.values(),key=lambda x:x[0])
    if not groups:raise ValueError('No as-recorded contemporary universe snapshots')
    if asof>=expanded_effective:
        if not expanded_byday:raise ValueError('Expanded universe not available; no legacy fallback after cutover')
        if (asof-groups[-1][1]).days>expanded_max_age_days:
            raise ValueError('Expanded universe vintage stale >3 calendar days; no new model signal')
    elif (asof-groups[-1][1]).days>10:raise ValueError('Universe vintage stale >10 days')
    return groups


def universe_transition_audit(vintages,asof):
    """Report the actual selected roster, not just vendor pool counts."""
    latest=vintages[-1]
    def symbols(v,region):return {str(row['symbol']).upper() for row in v[region]}
    u,g=symbols(latest,3),symbols(latest,4)
    if len(u)!=100 or len(g)!=200 or u&g:
        raise ValueError('Active universe must have 300 unique listing symbols')
    effective=dt.date(2026,11,30)
    before=[v for v in vintages if v[0]<effective]
    baseline=before[-1] if before else None
    result={'decision_session':str(asof),'activation_not_before':str(effective),
            'active_roster_effective_date':str(latest[0]),'active_source_date':str(latest[1]),
            'active_roster_sha256':latest[2],'active_usa':len(u),'active_nonusa':len(g),
            'source_age_calendar_days':(asof-latest[1]).days,
            'source_freshness':'CURRENT_DATE' if latest[1]==asof else 'CARRIED_DATED_OBSERVATION',
            'active_symbols':sorted(u|g),'historical_pit_certified':False,
            'status':'LEGACY_PRE_CUTOVER' if asof<effective else 'EXPANDED_SOURCE_NOT_CONFIRMED'}
    if baseline:
        old_u,old_g=symbols(baseline,3),symbols(baseline,4)
        result.update({'baseline_roster_effective_date':str(baseline[0]),
            'baseline_roster_sha256':baseline[2],
            'common_usa':len(u&old_u),'common_nonusa':len(g&old_g),
            'entered':sorted((u|g)-(old_u|old_g)),'exited':sorted((old_u|old_g)-(u|g))})
    # Resolve the selected source by hash; metadata distinguishes candidate
    # coverage from the final cohort. No mutable latest file is trusted here.
    for source in sorted((LIVE/'dataset'/'marketcap_observed'/'observations').glob('*/source.json')):
        try:
            path=source.parent/'ranking.csv'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=latest[2]:continue
            meta=json.loads(source.read_text())
            result.update({'capture_timestamp_utc':meta.get('observed_at_utc'),
                'candidate_pool_size':meta.get('candidate_pool_size',500),
                'matched_issuers':meta.get('crosswalk_total_verified'),
                'nonusa_reserve_before_price_filters':meta.get('nonusa_ranked_replacement_buffer')})
            if (latest[0]>=effective and meta.get('candidate_pool_status')=='EXPANDED_UP_TO_750_VERIFIED_CANDIDATES'):
                result['status']='EXPANDED_ACTIVE'
            break
        except (OSError,ValueError,TypeError):continue
    return result


def _quote_unit_scale(symbol, vendor_currency):
    """Vendor metadata decides quote units; GBp/GBX is 1/100 GBP."""
    _,scale=normalize_currency(vendor_currency)
    return scale


def _cache_filename(symbol):
    return hashlib.sha1(symbol.encode()).hexdigest()[:12]+'.csv.gz'


def requires_same_us_close(symbol):
    """SPY establishes the session; every other US stock/ETF must match it.

    Unlike international listings, US constituents share the benchmark's
    session date. A missing bar is NOT evidence of an exchange holiday.
    """
    return symbol.upper() != 'SPY' and venue(symbol)[0] == 'USA'


def check_required_us_closes(frames, symbols, asof):
    """Reject stale US charts before any common snapshot or signal is released."""
    asof = pd.Timestamp(asof)
    stale = {}
    for symbol in sorted(set(symbols)):
        if not requires_same_us_close(symbol):
            continue
        frame = frames.get(symbol)
        if frame is None or frame.empty or 'raw_close' not in frame:
            stale[symbol] = 'MISSING'
            continue
        close = pd.to_numeric(frame['raw_close'].loc[:asof], errors='coerce').dropna()
        actual = str(close.index.max().date()) if len(close) else 'MISSING'
        if actual != str(asof.date()):
            stale[symbol] = actual
    if stale:
        raise ValueError('STALE_REQUIRED_US_EOD expected='+str(asof.date())+
                         ' observed='+str(stale))
    return {'expected_session':str(asof.date()),
            'us_symbols_verified':sum(requires_same_us_close(s) for s in set(symbols)),
            'stale_or_missing_us':{},'status':'COMPLETE'}


# Current-roster freshness is exchange-local, not simply SPY's date.
LOCAL_CALENDARS={
    'USA':'XNYS','.T':'XTKS','.HK':'XHKG','.KS':'XKRX','.KQ':'XKRX',
    '.TW':'XTAI','.L':'XLON','.SW':'XSWX','.TO':'XTSE','.V':'XTSX',
    '.AS':'XAMS','.PA':'XPAR','.BR':'XBRU','.DE':'XETR','.F':'XFRA',
    '.AX':'XASX','.BO':'XBOM','.ST':'XSTO','.CO':'XCSE',
    '.OL':'XOSL','.HE':'XHEL','.MI':'XMIL','.MC':'XMAD','.SI':'XSES',
    '.SR':'XSAU','.SA':'BVMF',
}

def expected_fx_close(end_day,observed_utc=None):
    observed_utc=observed_utc or dt.datetime.now(dt.timezone.utc)
    day=pd.Timestamp(end_day).date()
    while day.weekday()>=5 or not is_final_bar('EURUSD=X',day,observed_utc):
        day-=dt.timedelta(days=1)
    return day

def fx_missed_weekdays(actual,expected):
    if actual is None or actual>expected:return 999
    return sum((actual+dt.timedelta(days=i)).weekday()<5
               for i in range(1,(expected-actual).days+1))

def check_fx_freshness(frames,symbols,asof,observed_utc=None):
    expected=expected_fx_close(asof,observed_utc)
    audit={'expected_weekday_close':str(expected),'calendar_policy':'FX_WEEKDAYS_NO_EXACT_HOLIDAY_CALENDAR',
           'pairs':{},'blocked':[],'degraded':[]}
    for symbol in sorted(set(symbols)):
        frame=frames.get(symbol)
        x=(pd.to_numeric(frame['adj_close'].loc[:pd.Timestamp(asof)],errors='coerce')
           if frame is not None and 'adj_close' in frame else pd.Series(dtype=float))
        x=x[(x>0)&np.isfinite(x)]
        x=x[x.index.dayofweek<5] if len(x) else x
        actual=x.index.max().date() if len(x) else None
        lag=fx_missed_weekdays(actual,expected)
        audit['pairs'][symbol]={'observed':str(actual) if actual else None,'missed_weekdays':lag}
        if lag>1:audit['blocked'].append(symbol)
        elif lag:audit['degraded'].append(symbol)
    audit['status']='BLOCKED' if audit['blocked'] else 'DEGRADED' if audit['degraded'] else 'COMPLETE'
    return audit

def expected_local_close(symbol,end_day,observed_utc=None):
    """Last scheduled and released local session on or before decision date.
    NSE has no exact calendar in the pinned package; never certify its proxy.
    """
    import exchange_calendars as xcals
    name,_=venue(symbol)
    if name=='FOREX_NY_ROLLOVER':return expected_fx_close(end_day,observed_utc)
    if name not in LOCAL_CALENDARS:return None
    observed_utc=observed_utc or dt.datetime.now(dt.timezone.utc)
    cal=xcals.get_calendar(LOCAL_CALENDARS[name])
    session=cal.date_to_session(pd.Timestamp(end_day),direction='previous')
    while not is_final_bar(symbol,session.date(),observed_utc):
        session=cal.previous_session(session)
    return session.date()

def check_required_local_closes(frames,symbols,asof,observed_utc=None):
    audit={'expected_session_by_symbol':{},'observed_session_by_symbol':{},
           'stale_or_missing':{},'calendar_unverified':[]}
    for symbol in sorted(set(symbols)):
        expected=expected_local_close(symbol,asof,observed_utc)
        frame=frames.get(symbol)
        close=(pd.to_numeric(frame['raw_close'].loc[:pd.Timestamp(asof)],
                             errors='coerce').dropna()
               if frame is not None and not frame.empty and 'raw_close' in frame
               else pd.Series(dtype=float))
        close=close[close>0]
        actual=close.index.max().date() if len(close) else None
        audit['observed_session_by_symbol'][symbol]=str(actual) if actual else None
        if expected is None:
            audit['calendar_unverified'].append(symbol)
            continue
        audit['expected_session_by_symbol'][symbol]=str(expected)
        if actual!=expected:
            audit['stale_or_missing'][symbol]={'expected':str(expected),'observed':str(actual)}
    audit['status']=('BLOCKED' if audit['stale_or_missing'] else
                     'PARTIAL_CALENDAR_COVERAGE' if audit['calendar_unverified'] else 'COMPLETE')
    return audit

def _equity_chart_upper_bound(end_day, now, attempt=0, stale_close_seen=False):
    """Exclusive Yahoo bound; never future-dated, even in a late retry."""
    if now.tzinfo is None:
        raise ValueError('UTC-aware observation required')
    midnight=dt.datetime.combine(end_day,dt.time(0),dt.timezone.utc)
    cap=midnight+dt.timedelta(days=2)
    if attempt>=2 and stale_close_seen:
        # Distinct bounded key without cutting off the requested local day.
        cap=midnight+dt.timedelta(days=1,hours=12)
    # Keep a rolling key even after the cap has passed, but never cut off
    # the requested day or ask for a future bar.
    if now>cap:
        cap-=dt.timedelta(seconds=int(now.timestamp())%3600)
    return int(min(now.astimezone(dt.timezone.utc),cap).timestamp())


def _merge_verified_recent_history(full, recent, expected, *, min_overlap=10):
    """Same-provider recovery; no synthetic adjustments or incomplete history."""
    if full is None or full.empty or recent.empty:
        raise ValueError('RECOVERY_NO_HISTORY')
    if not full.index.is_unique or not recent.index.is_unique:
        raise ValueError('RECOVERY_DUPLICATE_SESSION')
    if not full.index.is_monotonic_increasing or not recent.index.is_monotonic_increasing:
        raise ValueError('RECOVERY_UNSORTED_HISTORY')
    if recent.index[-1].date()!=expected or recent.index[-1]<=full.index[-1]:
        raise ValueError('RECOVERY_NOT_CURRENT')
    overlap=recent.loc[:full.index[-1]]
    reference=full.loc[overlap.index[0]:full.index[-1]] if len(overlap) else full.iloc[:0]
    if min_overlap not in (5,10) or len(overlap)<min_overlap or not overlap.index.equals(reference.index):
        raise ValueError('RECOVERY_OVERLAP_INCOMPLETE')
    for field in ('quote_currency','listing_exchange_vendor','quote_unit_scale','adjustment_source'):
        if not reference[field].eq(overlap[field]).all():
            raise ValueError('RECOVERY_BASIS_MISMATCH '+field)
    for field in ('adj_open','adj_close','raw_close','dividend','volume'):
        left=pd.to_numeric(reference[field],errors='coerce').to_numpy()
        right=pd.to_numeric(overlap[field],errors='coerce').to_numpy()
        if not np.allclose(left,right,rtol=0 if field=='volume' else 1e-9,atol=0 if field=='volume' else 1e-10,equal_nan=False):
            raise ValueError('RECOVERY_HISTORY_MISMATCH '+field)
    tail=recent.loc[recent.index>full.index[-1]].copy()
    if len(tail)!=1:
        raise ValueError('RECOVERY_EXPECTED_ONE_SESSION')
    for field in ('adj_open','adj_close','raw_close','volume','dividend'):
        values=pd.to_numeric(tail[field],errors='coerce').to_numpy()
        if not np.isfinite(values).all() or (values<0).any() or (field in ('adj_open','adj_close','raw_close') and (values<=0).any()):
            raise ValueError('RECOVERY_INVALID_TAIL '+field)
    if not tail['dividend'].eq(0).all():
        raise ValueError('RECOVERY_NEW_CORPORATE_ACTION')
    for field in ('quote_currency','listing_exchange_vendor','quote_unit_scale','adjustment_source'):
        if not tail[field].eq(reference[field].iloc[-1]).all():
            raise ValueError('RECOVERY_TAIL_BASIS_MISMATCH '+field)
    return pd.concat([full,tail]).sort_index()


def _chart(symbol,end_day,refresh=True,require_current_us=False,alternate_ranges=False):
    import gzip
    CACHE.mkdir(parents=True,exist_ok=True)
    path=CACHE/_cache_filename(symbol)
    existing=None
    if path.is_file():
        try:
            existing=pd.read_csv(path,parse_dates=['Date'],index_col='Date')
            if 'adj_close' not in existing.columns:existing=None
        except Exception: existing=None
    # Keep the legacy keyword for callers, but it now requests local-session freshness.
    expected=expected_local_close(symbol,end_day) if require_current_us else None
    if os.environ.get('ATLAS_EXACT_OFFLINE')=='1':
        if existing is None:raise RuntimeError('Missing offline adjusted chart: '+symbol)
        return existing.loc[:str(end_day)].sort_index()
    # Refresh the entire calibration window: dividend-adjustment factors can
    # revise old rows after ex-dates. Do NOT mix changed bases silently.
    beg=int(dt.datetime(2023,1,1,tzinfo=dt.timezone.utc).timestamp())
    end=int((dt.datetime.combine(end_day,dt.time(0),dt.timezone.utc)+dt.timedelta(days=3)).timestamp())
    params={'period1':beg,'period2':end,'interval':'1d','events':'div,splits','includeAdjustedClose':'true'}
    last=None
    fx_pair=venue(symbol)[0]=='FOREX_NY_ROLLOVER'
    recent_fx=None
    stale_close_seen=False
    stale_full=None
    attempts=4 if fx_pair or expected is None else 6
    for attempt in range(attempts):
        host='query1.finance.yahoo.com' if attempt%2==0 else 'query2.finance.yahoo.com'
        # Never request an upper bound in the future. The independent EOD
        # fetch uses a current-time-capped query and recovered many of the
        # same sessions. Keep the full adjustment window and all date gates.
        # Alternate a bounded rolling key and the completed-day boundary.
        if not fx_pair:
            params['period2']=_equity_chart_upper_bound(end_day, dt.datetime.fromtimestamp(time.time(),dt.timezone.utc), attempt, stale_close_seen)
        # A long chart may be cached independently from a recent chart.
        # First retry alternate full-window cache keys, then use a recent
        # chart ONLY if its historical overlap certifies the same basis.
        short_recovery=not fx_pair and expected is not None and stale_full is not None and attempt>=4
        if attempt>=4 and not short_recovery:
            break
        if not fx_pair:
            params['period1']=beg
            if short_recovery:
                # The read-only monitor has repeatedly observed current EOD
                # while the bounded long-history endpoint returned yesterday.
                # Match its explicit short request window as the final fallback.
                # The vendor query may include future boundaries, but all rows
                # are clipped to end_day and independently checked for finality.
                query_now=dt.datetime.fromtimestamp(time.time(),dt.timezone.utc)
                params['period1']=int((query_now-dt.timedelta(days=30 if attempt==4 else 12)).timestamp())
                params['period2']=int((query_now+dt.timedelta(days=2)).timestamp())
                if attempt==5:host='query1.finance.yahoo.com'
        # If a complete dated chart is stale, try the vendor's alternate
        # chart windows within the same request budget. Never use raw-only
        # quotes to approximate total return or a future/incomplete daily bar.
        window=None
        if alternate_ranges and stale_full is not None and not fx_pair:
            window={1:'5y',3:'5y',4:'3mo',5:'1mo'}.get(attempt)
        request_params=params
        if window:
            request_params={'range':window,'interval':'1d','events':'div,splits','includeAdjustedClose':'true'}
            if attempt==1:host='query1.finance.yahoo.com'
        query=urllib.parse.urlencode(request_params)
        url=f'https://{host}/v8/finance/chart/{urllib.parse.quote(symbol,safe="")}?{query}'
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; AtlasV4ExactPaper/1.0)','Accept':'application/json','Cache-Control':'no-cache','Pragma':'no-cache'})
            with urllib.request.urlopen(req,timeout=22) as f: body=f.read(12_000_001)
            if len(body)>12_000_000:raise RuntimeError('oversized chart response')
            payload=json.loads(body)
            raw=payload['chart']['result'][0]
            if not raw:raise RuntimeError('empty result')
            if window and str(raw.get('meta',{}).get('symbol','')).upper()!=symbol.upper():
                raise ValueError('RECOVERY_WRONG_SYMBOL')
            timestamps=raw.get('timestamp') or []
            q=(raw['indicators'].get('quote') or [{}])[0]
            aj=(raw['indicators'].get('adjclose') or [{}])[0].get('adjclose')
            adjustment_source='VENDOR_ADJUSTED_CLOSE'
            if not aj and fx_pair:
                aj=q.get('close')
                adjustment_source='FX_RAW_CLOSE_NO_CORPORATE_ACTIONS'
            if not aj or len(aj)!=len(timestamps):
                raise RuntimeError('ADJUSTED_SERIES_MISSING_OR_MALFORMED')
            minimum_rows=(6 if attempt==5 and short_recovery else 11 if short_recovery else 300)
            if len(timestamps)<minimum_rows:raise RuntimeError('insufficient history')
            zone=raw.get('meta',{}).get('exchangeTimezoneName','UTC')
            try:timezone=ZoneInfo(zone)
            except Exception:raise RuntimeError('unknown exchange timezone '+str(zone))
            index=pd.DatetimeIndex([pd.Timestamp(x,unit='s',tz='UTC').tz_convert(timezone).date() for x in timestamps],name='Date')
            clos=pd.to_numeric(pd.Series(q.get('close')),errors='coerce')
            adj=pd.to_numeric(pd.Series(aj),errors='coerce')
            factor=adj/clos.replace(0,np.nan)
            opened=pd.to_numeric(pd.Series(q.get('open')),errors='coerce')
            vol=pd.to_numeric(pd.Series(q.get('volume')),errors='coerce')
            frame=pd.DataFrame({'adj_open':(opened*factor).to_numpy(),
                                'adj_close':adj.to_numpy(),
                                'raw_close':clos.to_numpy(),
                                'volume':vol.to_numpy(),
                                'dividend':np.zeros(len(index))},index=pd.to_datetime(index))
            for ev in (raw.get('events',{}).get('dividends') or {}).values():
                stamp=int(ev['date']);day=pd.Timestamp(stamp,unit='s',tz='UTC').tz_convert(timezone).tz_localize(None).normalize()
                if day in frame.index:
                    # Split-adjust historical dividend; source is explicit event.
                    frame.loc[day,'dividend']+=float(ev['amount'])
            frame=frame[~frame.index.duplicated(keep='last')].sort_index()
            # Yahoo returns many London Stock Exchange prices in GBp, while
            # the security roster and FX feed correctly specify GBP.
            # Vendor currency/quote unit is audited against the dated roster
            # before any instrument is allowed into the 300-stock selection.
            quote_ccy,unit=normalize_currency(raw.get('meta',{}).get('currency',''))
            if unit!=1.0:
                frame[['adj_open','adj_close','raw_close','dividend']]*=unit
            frame['adjustment_source']=adjustment_source
            frame['source_host']=host
            frame['source_sha256']=hashlib.sha256(body).hexdigest()
            frame['observed_at_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
            frame['listing_exchange_vendor']=str(raw.get('meta',{}).get('exchangeName') or 'UNKNOWN')
            frame['quote_currency']=quote_ccy
            frame['quote_unit_scale']=unit
            # Prevent an incomplete local stock/FX daily bar entering the
            # signal just because the US benchmark already closed.
            observed_utc=dt.datetime.now(dt.timezone.utc)
            complete=[is_final_bar(symbol,day.date(),observed_utc)
                      for day in frame.index]
            frame=frame.loc[complete]
            frame=frame.loc[pd.Timestamp('2023-01-01'):pd.Timestamp(end_day)].dropna(subset=['adj_open','adj_close'])
            frame=frame[(frame.adj_open>0)&(frame.adj_close>0)&(frame.raw_close>0)&np.isfinite(frame.adj_open)&np.isfinite(frame.adj_close)&np.isfinite(frame.raw_close)]
            if fx_pair:frame=frame[frame.index.dayofweek<5]
            if len(frame)<minimum_rows:raise RuntimeError('few clean adjusted closes')
            if short_recovery:
                if str(raw.get('meta',{}).get('symbol','')).upper()!=symbol.upper():
                    raise ValueError('RECOVERY_WRONG_SYMBOL')
                previous=expected_local_close(symbol,expected-dt.timedelta(days=1),observed_utc)
                if previous is None or stale_full.index[-1].date()!=previous:
                    raise ValueError('RECOVERY_HISTORY_GAP')
                # The overlap check protects adjusted price basis. A split or
                # distribution in the new tail still requires a complete chart.
                for label in ('splits','dividends','capitalGains'):
                    for event in (raw.get('events',{}).get(label) or {}).values():
                        day=pd.Timestamp(int(event['date']),unit='s',tz='UTC').tz_convert(timezone).date()
                        if day>stale_full.index[-1].date():
                            raise ValueError('RECOVERY_NEW_CORPORATE_ACTION '+label)
                frame=_merge_verified_recent_history(stale_full,frame,expected,min_overlap=5 if attempt==5 else 10)
                frame.loc[frame.index[-1],'recovery_policy']='MONITOR_WINDOW_VERIFIED_OVERLAP_'+str(5 if attempt==5 else 10)
            if expected is not None:
                latest=frame.index[-1].date() if len(frame) else None
                if latest!=expected:
                    if fx_pair and fx_missed_weekdays(latest,expected)==1:
                        recent_fx=frame
                    stale_close_seen=True
                    if not fx_pair and not short_recovery and (stale_full is None or frame.index[-1]>stale_full.index[-1]):
                        stale_full=frame.copy()
                    raise RuntimeError('STALE_REQUIRED_LOCAL_EOD '+symbol+
                                       ' expected='+str(expected)+' observed='+str(latest)+
                                       ' provider='+host)
            if window and not short_recovery:
                # The full chart replaces the dated one only when it has at
                # least the full calibration history, same listing and units.
                history=frame.loc[:stale_full.index[-1]]
                if not stale_full.index.isin(history.index).all():
                    raise ValueError('RECOVERY_HISTORY_GAP')
                for k in ('listing_exchange_vendor','quote_currency','quote_unit_scale','adjustment_source'):
                    if frame[k].iloc[-1]!=stale_full[k].iloc[-1]:
                        raise ValueError('RECOVERY_BASIS_MISMATCH '+k)
                frame.loc[frame.index[-1],'recovery_policy']='VENDOR_FULL_5Y_CONFIRMED_SESSION'
            temporary=path.with_suffix('.tmp')
            frame.to_csv(temporary,compression='gzip',float_format='%.10g')
            os.replace(temporary,path)
            return frame
        except Exception as exc:
            last=exc
            import random
            retry_after=0
            if getattr(exc,'code',None)==429:
                try:retry_after=min(30,max(0,int(exc.headers.get('Retry-After','0'))))
                except (TypeError,ValueError,AttributeError):pass
            if attempt<attempts-1 and (attempt<3 or stale_full is not None):time.sleep(max(retry_after,min(12,2**attempt+random.random())))
    if recent_fx is not None:
        temporary=path.with_suffix('.tmp')
        recent_fx.to_csv(temporary,compression='gzip',float_format='%.10g')
        os.replace(temporary,path)
        return recent_fx
    if existing is not None:
        old=existing.loc[:str(end_day)].sort_index()
        now_utc=dt.datetime.now(dt.timezone.utc)
        old=old.loc[[is_final_bar(symbol,day.date(),now_utc) for day in old.index]]
        # Cached charts are acceptable only when they contain the required
        # closed US session. Never quietly substitute yesterday's US quote.
        if (not old.empty and (end_day-old.index[-1].date()).days<=4
                and 'adjustment_source' in old.columns
                and (expected is None or old.index[-1].date()==expected
                     or (fx_pair and fx_missed_weekdays(old.index[-1].date(),expected)==1))):
            return old
    if stale_full is not None and os.environ.get('ATLAS_SELECTIVE_PAPER')=='1' and not fx_pair:
        # Keep the actual dated frame. Never create an OHLC row for the missing day.
        if (stale_full.index[-1].date()<expected and 'RECOVERY_NOT_CURRENT' in str(last)
            and str(raw.get('meta',{}).get('symbol','')).upper()==symbol.upper()):
            return stale_full
    if stale_full is not None:
        raise RuntimeError(f'Yahoo adjusted chart unavailable: {symbol}: STALE_REQUIRED_LOCAL_EOD expected={expected} observed={stale_full.index[-1].date()}; recovery rejected: {type(last).__name__}: {str(last)[:180]}')
    raise RuntimeError(f'Yahoo adjusted chart unavailable: {symbol}: {last}')


def get_adjusted(symbols,asof,max_workers=8,require_current_us=None):
    unique=sorted(set(symbols));d={};failed={}
    strict=set(require_current_us or ())
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        jobs={pool.submit(_chart,s,asof,True,s in strict,True):s for s in unique}
        for future in concurrent.futures.as_completed(jobs):
            symbol=jobs[future]
            try:d[symbol]=future.result()
            except Exception as exc:failed[symbol]=str(exc)
    # Recover direct EUR crosses from the mathematically inverse instrument
    # only if the historical direct cache independently validates the basis.
    # This is still Yahoo, not an independent provider.
    from fx_recovery import inverse_symbol,validate_inverse
    for symbol in sorted(set(failed)&strict):
        inverse=inverse_symbol(symbol)
        if not inverse:continue
        try:
            path=CACHE/_cache_filename(symbol)
            if not path.exists():continue
            primary=pd.read_csv(path,parse_dates=['Date'],index_col='Date')
            expected=expected_fx_close(asof)
            candidate=_chart(inverse,asof,True,True)
            d[symbol]=validate_inverse(symbol,candidate,primary,expected)
            failed.pop(symbol,None)
        except Exception as exc:
            failed[symbol]+='; inverse recovery rejected: '+str(exc)[:180]
    return d,failed


def refresh_ecb_cash_cache(asof):
    """Refresh outside the frozen engine; never replace a validated cache on error."""
    path=CACHE/'ecb_deposit_facility_rate.csv'
    CACHE.mkdir(parents=True,exist_ok=True)
    cutoff=pd.Timestamp(asof)
    def validate(raw):
        table=pd.read_csv(io.BytesIO(raw),usecols=['TIME_PERIOD','OBS_VALUE'])
        dates=pd.to_datetime(table['TIME_PERIOD'],errors='coerce')
        rates=pd.to_numeric(table['OBS_VALUE'],errors='coerce')
        good=dates[(dates<=cutoff)&rates.notna()&np.isfinite(rates)]
        if good.empty:raise ValueError('ECB DFR has no valid observation')
        latest=good.max()
        if (cutoff-latest).days>7:raise ValueError('ECB DFR stale: '+str(latest.date()))
        return str(latest.date())
    error=None
    if os.environ.get('ATLAS_EXACT_OFFLINE')!='1':
        for attempt in range(2):
            try:
                req=urllib.request.Request(v2.ECB_DFR_URL,headers={'User-Agent':'AtlasV4Paper/1.0','Accept':'text/csv'})
                with urllib.request.urlopen(req,timeout=30) as f:raw=f.read(8_000_001)
                if len(raw)>8_000_000:raise ValueError('ECB DFR response too large')
                date=validate(raw)
                tmp=path.with_suffix('.tmp');tmp.write_bytes(raw);os.replace(tmp,path)
                return {'status':'REFRESHED','last_observation':date,'sha256':hashlib.sha256(raw).hexdigest()}
            except Exception as exc:
                error=str(exc);time.sleep(attempt+1)
    if path.exists():
        raw=path.read_bytes();date=validate(raw)
        return {'status':'VERIFIED_CACHE','last_observation':date,
                'sha256':hashlib.sha256(raw).hexdigest(),'refresh_error':error}
    raise ValueError('ECB DFR unavailable without valid cache: '+str(error))

def _fx(frames,code,index):
    if code=='EUR':return pd.Series(1.0,index=index)
    key='EUR'+code+'=X'
    if key not in frames:raise ValueError('Missing FX: '+key)
    observations=frames[key]['adj_close'].loc[:index[-1]].dropna()
    if observations.empty:raise ValueError('Missing settled FX close '+key)
    # Five SPY sessions may be longer than five calendar days across holidays.
    # Report the actual observation, refuse indefinitely carried exchange rates.
    latest=observations.index[-1].date()
    if (index[-1].date()-latest).days>7:
        raise ValueError('Stale FX '+key+' last='+str(latest))
    vals=frames[key]['adj_close'].reindex(index).ffill(limit=5)
    if vals.loc[index[-1]]<=0 or not np.isfinite(vals.loc[index[-1]]):
        raise ValueError('Stale FX '+key)
    return vals


def asof_membership(index,snapshots,symbols_us,row_assets):
    """Point-in-time recorded roster, never replaced retroactively."""
    cols=list(symbols_us)+list(row_assets)
    out=pd.DataFrame(False,index=index,columns=cols,dtype=bool)
    for n,v in enumerate(snapshots):
        start=pd.Timestamp(v[0])
        stop=pd.Timestamp(snapshots[n+1][0]) if n+1<len(snapshots) else pd.Timestamp.max
        days=index[(index>=start)&(index<stop)]
        names=[str(r['symbol']).upper() for r in v[3]]
        names+=['G::'+str(r['symbol']).upper() for r in v[4]]
        if any(k not in cols for k in names):
            raise ValueError('Roster contains unmapped ticker')
        out.loc[days,names]=True
    return out


def build_model(snapshot,asof,frames,*,shared_cash_rate=None):
    """Construct the exact replay's H4 features/regime/RegionSlotAtlas callbacks.
    The 2026 membership datasource is explicitly NOT the historical PIT market-cap roster.
    """
    # A roster is effective from its actual recorded date, never earlier.
    # Preserve earlier memberships while new daily snapshots are appended.
    snapshots=([snapshot] if isinstance(snapshot,tuple) else list(snapshot))
    if not snapshots:raise ValueError('No recorded roster vintage')
    snapshots.sort(key=lambda v:v[0])
    if len({v[0] for v in snapshots})!=len(snapshots):
        raise ValueError('Duplicate roster date would make the forward ledger non-deterministic')
    last,observed,vintage_hash,us,global_non=snapshots[-1][:5]
    latest_kind=(snapshots[-1][5] if len(snapshots[-1])>5 else 'ETF_HOLDING_VALUE_PROXY_NOT_MARKET_CAP')
    symbols_us=list(dict.fromkeys(str(x['symbol']).upper() for v in snapshots for x in v[3]))
    symbols_row=list(dict.fromkeys(str(x['symbol']).upper() for v in snapshots for x in v[4]))
    if set(symbols_us)&set(symbols_row):raise ValueError('Regional symbol overlap')
    # Asset identities, sector mappings and currencies must not mutate silently.
    seen={}
    for vintage in snapshots:
        for row in vintage[3]+vintage[4]:
            symbol=str(row['symbol']).upper()
            ident=(str(row['currency']).upper(),SECTOR.get(str(row['sector'])))
            if symbol in seen and seen[symbol]!=ident:
                raise ValueError('Issuer symbol mapping changed; manual corporate-action review: '+symbol)
            seen[symbol]=ident
    sp=frames['SPY'];index=sp.index[(sp.index>=pd.Timestamp('2023-01-01'))&(sp.index<=pd.Timestamp(asof))]
    if len(index)<500:raise ValueError('Benchmark calibration shorter than 500 sessions')
    # Do not substitute present constituents for actual historical investible membership.
    # Only recorded forward vintages are tradable; backwards prices are for factors.
    row_assets=['G::'+s for s in symbols_row]
    cols=symbols_us+row_assets
    currency={symbol:ident[0] for symbol,ident in seen.items()}
    sector={symbol:ident[1] for symbol,ident in seen.items()}
    if any(not sector[s] for s in symbols_us+symbols_row):raise ValueError('Unknown sector in roster')
    for s in symbols_us+symbols_row:
        if s not in frames:raise ValueError('Missing adjusted price '+s)
    fx={c:_fx(frames,c,index) for c in set(currency.values())|{'USD'}}
    fx_prev={c:series.shift(1) for c,series in fx.items()}
    # Pre-close data: model is computed only after complete US close.
    close_usd={};close_eur={};open_eur={};local_close={};vol={};div={}
    execution_close_eur={};execution_open_eur={};local_price_dates={}
    for symbol in symbols_us+symbols_row:
        a=frames[symbol].reindex(index)
        # Different exchanges have different holidays. Carry the LAST known
        # close for marking and rolling signals (never a fabricated open).
        # A missed trading session is not a zero-value position.
        usable_adj_close=a.adj_close.ffill(limit=5)
        usable_raw_close=a.raw_close.ffill(limit=5)
        eur_close=usable_adj_close/fx[currency[symbol]]
        usd_close=eur_close*fx['USD']
        eur_open=a.adj_open/fx_prev[currency[symbol]]
        key=symbol if symbol in symbols_us else 'G::'+symbol
        known=a.raw_close.loc[:pd.Timestamp(asof)].dropna()
        if not known.empty:local_price_dates[key]=str(known.index[-1].date())
        # Signal prices use dividend-adjusted total-return history.
        # PAPER executions and cash-dividend accounting MUST instead use
        # actual split-adjusted exchange prices. Combining adjusted close
        # with cash dividends would count the same dividend twice.
        dividend_factor=usable_adj_close/usable_raw_close.replace(0,np.nan)
        execution_close_eur[key]=usable_raw_close/fx[currency[symbol]]
        execution_open_eur[key]=(a.adj_open/dividend_factor)/fx_prev[currency[symbol]]
        close_usd[key]=usd_close
        close_eur[key]=eur_close
        open_eur[key]=eur_open
        local_close[key]=a.adj_close
        vol[key]=usable_raw_close*a.volume.fillna(0.)*fx['USD']/fx[currency[symbol]]
        div[key]=a.dividend/fx[currency[symbol]]
    stock_us=pd.DataFrame({s:close_usd[s] for s in symbols_us},index=index)
    dollar_vol=pd.DataFrame({s:vol[s] for s in cols},index=index)
    # Original US sector factors: real SPY & original sector ETFs in adjusted USD.
    v1.TICKER_TO_SECTOR.update({s:sector[s] for s in symbols_us})
    v1.TICKER_TO_SECTOR.update({'G::'+s:sector[s] for s in symbols_row})
    d={'SPY':pd.DataFrame({'Open':sp.adj_open.reindex(index),'Close':sp.adj_close.reindex(index),
                           'RawClose':sp.raw_close.reindex(index),'Volume':sp.volume.reindex(index)},index=index)}
    usd_raw=frames['EURUSD=X']
    d['EURUSD=X']=pd.DataFrame({'Open':usd_raw.adj_open.reindex(index),'Close':usd_raw.adj_close.reindex(index)},index=index)
    for factor in set(sector.values()):
        if factor not in frames:raise ValueError('Missing original sector benchmark '+factor)
        q=frames[factor].reindex(index)
        d[factor]=pd.DataFrame({'Open':q.adj_open,'Close':q.adj_close},index=index)
    for s in symbols_us:
        q=frames[s].reindex(index)
        d[s]=pd.DataFrame({'Open':q.adj_open,'Close':q.adj_close,'RawClose':q.raw_close,'Volume':q.volume},index=index)
    cfg=v1.StrategyConfig()
    usf=v1.build_features(d,cfg)
    # The archived replay's exact RoW feature mathematics, using OLS residuals
    # against the equal-weight RoW market and sector panels (not proxy half-return).
    roclose=pd.DataFrame({a:close_usd[a] for a in row_assets},index=index)
    roeur=pd.DataFrame({a:close_eur[a] for a in row_assets},index=index)
    roopen=pd.DataFrame({a:open_eur[a] for a in row_assets},index=index)
    # Membership changes only on each snapshot's RECORDED day. Historical
    # calibration bars are usable before first capture, but never tradeable.
    membership=asof_membership(index,snapshots,symbols_us,row_assets)
    factor_mem=membership[row_assets].copy()
    historical=index<pd.Timestamp(snapshots[0][0])
    if historical.any():
        factor_mem.loc[historical,['G::'+str(r['symbol']).upper() for r in snapshots[0][4]]]=True
    us_factor_mem=membership[symbols_us].copy()
    if historical.any():
        us_factor_mem.loc[historical,[str(r['symbol']).upper() for r in snapshots[0][3]]]=True
    logp=np.log(roclose.where(roclose>0));ret=logp.diff();masked=ret.where(factor_mem)
    market=masked.mean(axis=1,skipna=True)
    secs={a:sector[a[3:]] for a in row_assets}
    sector_factor={name:masked[[a for a in row_assets if secs[a]==name]].mean(axis=1,skipna=True)
                   for name in sorted(set(secs.values()))}
    residual=pd.DataFrame({a:v1.rolling_two_factor_residual(ret[a],market,sector_factor[secs[a]]) for a in row_assets},index=index)
    res12=residual.shift(21).rolling(231,min_periods=160).sum()
    res6=residual.shift(21).rolling(105,min_periods=80).sum()
    raw12=logp.shift(21)-logp.shift(252);raw6=logp.shift(21)-logp.shift(126);raw3=logp.shift(21)-logp.shift(63)
    sma50=roclose.rolling(50,min_periods=40).mean();sma200=roclose.rolling(200,min_periods=160).mean()
    vol63=ret.rolling(63,min_periods=42).std()*math.sqrt(252)
    dv20=ret.rolling(20,min_periods=15).std()
    trend=np.log(roclose/sma200)/vol63.replace(0,np.nan)
    ext=(logp-logp.shift(5))/(dv20*math.sqrt(5)).replace(0,np.nan)
    mdv=dollar_vol[row_assets].rolling(20,min_periods=15).median()
    rz=v1.robust_cross_sectional_z
    row_score=(.35*rz(res12.where(factor_mem))+.20*rz(res6.where(factor_mem))
               +.15*rz(raw12.where(factor_mem))+.10*rz(raw6.where(factor_mem))
               +.05*rz(raw3.where(factor_mem))+.075*rz(trend.where(factor_mem))
               +.075*rz((-vol63).where(factor_mem)))
    row_elig=(roclose>=cfg.minimum_price_usd)&(mdv>=cfg.minimum_median_dollar_volume)&(roclose>sma200)&(sma50>sma200)&(raw12>0)&(ext<=cfg.maximum_extension_z)&(ext>=cfg.minimum_extension_z)&(res12>0)&row_score.notna()
    # Recalculate ONLY the US cross-sectional z-scores against each day's
    # historically observed roster. Otherwise adding a new symbol today
    # would silently re-rank last week's holdings and corrupt the ledger.
    def uz(name):return rz(usf.feature_tables[name][symbols_us].where(us_factor_mem))
    # The original low-volatility signal z-scores the NEGATIVE volatility.
    us_score=(cfg.score_residual_12_1*uz('residual_12_1')
              +cfg.score_residual_6_1*uz('residual_6_1')
              +cfg.score_raw_12_1*uz('raw_12_1')
              +cfg.score_trend*uz('trend_strength')
              +cfg.score_low_volatility*rz((-usf.feature_tables['annual_vol_63'][symbols_us]).where(us_factor_mem)))
    raw_close=pd.DataFrame(execution_close_eur,index=index)
    raw_open=pd.DataFrame(execution_open_eur,index=index)
    dividends=pd.DataFrame(div,index=index).fillna(0)
    score=pd.concat([us_score,row_score],axis=1)
    elig=pd.concat([usf.eligible[symbols_us] & membership[symbols_us],
                    row_elig & membership[row_assets]],axis=1)
    close_eur_all=pd.DataFrame(close_eur,index=index)
    open_eur_all=pd.DataFrame(open_eur,index=index)
    close_usd_all=pd.DataFrame(close_usd,index=index)
    ft={}
    for key in set(usf.feature_tables)|{'residual_12_1','residual_6_1','raw_12_1','raw_6_1','trend_strength','extension_5','annual_vol_63','median_dollar_volume'}:
        left=usf.feature_tables.get(key,pd.DataFrame(index=index,columns=symbols_us)).reindex(index).reindex(columns=symbols_us)
        right={'residual_12_1':res12,'residual_6_1':res6,'raw_12_1':raw12,'raw_6_1':raw6,'trend_strength':trend,'extension_5':ext,'annual_vol_63':vol63,'median_dollar_volume':mdv}.get(key,pd.DataFrame(index=index,columns=row_assets))
        ft[key]=pd.concat([left,right],axis=1)
    features=v1.FeatureBundle(close_usd_all,open_eur_all,close_eur_all,score,
             score.where(elig).rank(axis=1,ascending=False,method='min'),elig,
             score,score.where(elig).rank(axis=1,ascending=False,method='min'),elig,
             pd.Series(True,index=index),ft)
    def eq_index(series,allowed):
        # A new vintage must not alter an earlier regime classification.
        logrets=np.log(series.where(series>0)).diff().where(allowed)
        return 100*np.exp(logrets.mean(axis=1,skipna=True).fillna(0).cumsum())
    usa_index=eq_index(close_eur_all[symbols_us],us_factor_mem)
    row_index=eq_index(close_eur_all[row_assets],factor_mem)
    logrel=np.log(usa_index/row_index)
    relvol=logrel.diff().rolling(252,min_periods=126).std()
    region_strength=(.6*(logrel.shift(21)-logrel.shift(252))/(relvol*np.sqrt(231))+.4*(logrel.shift(21)-logrel.shift(126))/(relvol*np.sqrt(105))).clip(-2.5,2.5).fillna(0)
    frozen.usa_cols=symbols_us
    frozen.region_strength=region_strength
    # Exactly 100 US + 200 rest-of-world are eligible per vintage.
    # This threshold cannot depend on the growing number of historic symbols.
    frozen.SCALED_EXIT=120
    frozen.SCALED_POOL=120
    inc.STRENGTH_BETA=.70
    m=object.__new__(frozen.RegionSlotAtlas)
    m.schedule='ROTATE';m.region_slot_audit=[]
    m.v1=v1;m.v2=v2;m.v4=v4;m.t9=t9
    m.bundle={'cfg':replace(v2.V2Config(),maximum_position_weight=.15,maximum_sector_weight=.30,
                 decision_interval_weeks=5,minimum_holding_calendar_days=35,
                 max_positions=10,rebalance_band_weight=.06,minimum_trade_eur=500),
              'start':str(START_PAPER.date())}
    m.features=features;m.base_score=score;m.eligible=elig;m.membership=membership
    raw_close['SPY']=sp.raw_close.reindex(index)/fx['USD']
    sp_factor=sp.adj_close.reindex(index)/sp.raw_close.reindex(index).replace(0,np.nan)
    raw_open['SPY']=(sp.adj_open.reindex(index)/sp_factor)/fx_prev['USD']
    dividends['SPY']=sp.dividend.reindex(index).fillna(0)/fx['USD']
    taxable=dividends.ge(0)
    m.raw=t9.RawMarketData(raw_open,raw_close,dividends,taxable,pd.DataFrame(columns=['date','ticker','classification']))
    m.base_regime=v2.continuous_regime(usf,d)
    m.base_t8=overlays.t8_volatility_overlay(d,index)[0]
    bear=t9.bear_exposure_signals(d,usf,m.base_t8)
    m.bear_floor=bear['t9a_exposure_floor']
    cash_rate_audit={'status':'SHARED_INPUT'}
    if shared_cash_rate is None:
        cash_rate_audit=refresh_ecb_cash_cache(asof)
        m.cash_rate,ecb_source=v2.fetch_ecb_cash_rate(index,CACHE,refresh=False,haircut_bps=50)
        if ecb_source.startswith('cash yield disabled'):
            raise ValueError('Cannot replicate frozen EUR cash model without ECB: '+ecb_source)
    else:
        if not shared_cash_rate.index.equals(index):
            raise ValueError('Shared cash rate does not align with model sessions')
        m.cash_rate=shared_cash_rate.copy()
    m.tax=t9.TaxConfig('italian_tax',True)
    m.net_cash=t9.net_cash_rate(m.cash_rate,m.tax)
    m._build_path_score();m._build_panic_rebound()
    # Historical calibration uses the first prospectively observed cohort;
    # each following day uses ONLY that day's as-recorded cohort. Otherwise
    # cross-sectional path quality / breadth / alpha regressions would
    # retroactively change when a future constituent entered the universe.
    calibration_mask=membership.copy()
    if historical.any():
        first_names=[str(r['symbol']).upper() for r in snapshots[0][3]]
        first_names+=['G::'+str(r['symbol']).upper() for r in snapshots[0][4]]
        calibration_mask.loc[historical,first_names]=True
    log_price=np.log(m.features.close_eur.where(m.features.close_eur>0))
    absret=log_price.diff().abs()
    denominator=absret.shift(21).rolling(231,min_periods=180).sum()
    efficiency=((log_price.shift(21)-log_price.shift(252)).abs()/denominator.replace(0,np.nan)).clip(0,1)
    jump_share=(absret.shift(21).rolling(231,min_periods=180).max()/denominator.replace(0,np.nan)).clip(0,1)
    quality=(efficiency.where(calibration_mask).rank(axis=1,pct=True)
             -jump_share.where(calibration_mask).rank(axis=1,pct=True)).clip(-1,1)
    m.path_score=(m.base_score+0.20*quality).clip(-3,3)
    spy=m.raw.close_eur['SPY'];return20=spy.pct_change(20);return10=spy.pct_change(10)
    drawdown63=spy/spy.rolling(63,min_periods=42).max()-1.0
    sma50=m.features.close_eur.rolling(50,min_periods=40).mean()
    breadth=((m.features.close_eur>sma50)&calibration_mask).sum(axis=1)/calibration_mask.sum(axis=1).replace(0,np.nan)
    breadth_change10=breadth-breadth.shift(10)
    m.panic=((drawdown63<=-.10)&(return20<=-.05)&(breadth<.35)).fillna(False)
    recent=m.panic.shift(1).rolling(42,min_periods=1).max().fillna(0).astype(bool)
    m.rebound=(recent&(return10>=.05)&(breadth>=.50)&(breadth_change10>=.15)).fillna(False)
    m.pr_t8=m.base_t8.copy();m.pr_t8.loc[m.panic]=np.minimum(m.pr_t8.loc[m.panic],.50)
    m.pr_regime=m.base_regime.copy();m.pr_regime.loc[m.rebound]=np.maximum(m.pr_regime.loc[m.rebound],.65)
    m.pr_t8.loc[m.rebound]=np.maximum(m.pr_t8.loc[m.rebound],.90)
    m._returns=m.features.close_eur.pct_change(fill_method=None);m._corr_cache={}
    # First fill on START_PAPER uses the PREVIOUS complete market session's
    # decision. The 63-session PIT alpha calibration must already exist then.
    decision_history=index[index<START_PAPER]
    signal_start=decision_history[-1] if len(decision_history) else START_PAPER
    m.expected_alpha,_=v4.build_expected_alpha(
        m.path_score.where(calibration_mask),
        m.features.close_eur.where(calibration_mask),
        str(signal_start.date()))
    fx_source_dates={}
    fx_rates_eur={}
    for c in set(currency.values())|{'USD'}:
        if c=='EUR':
            fx_source_dates[c]='NATIVE_EUR'
            fx_rates_eur[c]=1.0
            continue
        fx_symbol='EUR'+c+'=X'
        observed_fx=frames[fx_symbol]['adj_close'].loc[:pd.Timestamp(asof)].dropna()
        fx_source_dates[c]=str(observed_fx.index[-1].date())
        fx_rates_eur[c]=round(float(fx[c].loc[pd.Timestamp(asof)]),10)
    return m,{'roster_recorded_date':str(last),'roster_source_asof':str(observed),'roster_sha256':vintage_hash,
                'cash_rate_audit':cash_rate_audit,
                'fx_currency_source_sessions':fx_source_dates,
                'fx_units_per_eur_asof':fx_rates_eur,
                'fx_rate_source':'YAHOO_DAILY_FX_COMPLETED_EOD_NOT_BROKER_CONVERSION',
                'exchange_local_eod_enforced':True,
               'universe_kind':latest_kind,
               'ticker_price_dates':local_price_dates,
               'ticker_to_market_symbol':{x:x for x in symbols_us}|{'G::'+x:x for x in symbols_row},
               'active_roster_names':300,'known_historical_symbols':len(cols),
               'dated_vintages_applied':len(snapshots),
               'first_roster_recorded_date':str(snapshots[0][0]),
               'last_benchmark_date':str(index[-1].date())}


def evaluate_model(m,provenance):
    if m.features.close_eur.index[-1]<START_PAPER:
        return None,{'status':'WAITING_FIRST_EXECUTION_QUOTES',
                     'reason':'First paper session 2026-11-10: no verified actual execution-session market bar yet; the preceding close signal is recorded',
                     'first_execution_session':str(START_PAPER.date())}
    selector,weight_builder,_,_=m.callbacks(None)
    inc.CAPITAL=INITIAL
    cfg=replace(m.bundle['cfg'],target_volatility=inc.TARGET_VOL,
                max_positions=10,default_slippage_bps_per_side=inc.SLIPPAGE_BPS)
    policy=t9.ExecutionPolicy(name=f'corrected_coreband{inc.CORE_BAND}',core_risk_band_weight=inc.CORE_BAND)
    result=live_sim.simulate_tax_aware(m.features,m.path_score,m.eligible,m.membership,
             m.pr_regime,m.cash_rate,None,cfg,m.raw,str(START_PAPER.date()),INITIAL,
             'UNIFIED_REGION_THRESHOLD_ROTATE',m.tax,weekly_risk_overlay=m.pr_t8,
             bear_floor=m.bear_floor,execution_policy=policy,cash_reserve_fraction=inc.CASH_RESERVE,
             name_selector=selector,target_weight_builder=weight_builder,liquidate_on_final_session=False)
    return result,{'status':'PAPER_REPLAYED_EXACT_CODE_PATH','source':'frozen RegionSlotAtlas + t9 tax engine no terminal liquidation',
                   **provenance}
