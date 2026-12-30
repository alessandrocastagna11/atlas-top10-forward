"""Small vendor readiness check. Never a source of portfolio marks or signals."""
import concurrent.futures
import datetime as dt
import json
import math
import re
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def inspect_chart(chart, symbol, expected):
    if chart['meta']['symbol'].upper()!=symbol:
        return 'WRONG_SYMBOL'
    zone=ZoneInfo(chart['meta']['exchangeTimezoneName'])
    dates=[dt.datetime.fromtimestamp(t,zone).date().isoformat() for t in chart['timestamp']]
    if expected not in dates:
        return 'LAST_BAR_'+max((d for d in dates if d<expected),default='NONE')
    indices=[i for i,d in enumerate(dates) if d==expected]
    q=chart['indicators']['quote'][0]
    adjusted=(chart['indicators'].get('adjclose') or [{}])[0].get('adjclose') or []
    def valid(i):
        missing=[]
        for key,values in [('open',q.get('open')),('close',q.get('close')),('adj',adjusted)]:
            if not values or len(values)<=i or not isinstance(values[i],(float,int)) or not math.isfinite(values[i]) or values[i]<=0:
                missing.append(key)
        return 'MISSING_'+'_'.join(missing) if missing else 'READY'
    latest=valid(indices[-1])
    if latest!='READY' and any(valid(i)=='READY' for i in indices[:-1]):
        return 'INCOMPLETE_DUPLICATE'
    return latest


def query(task):
    symbol,expected=task
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(symbol,safe='')+'?range=1mo&interval=1d&events=div%2Csplits&includeAdjustedClose=true'
    try:
        req=Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; AtlasV4ExactPaper/1.0)','Accept':'application/json','Cache-Control':'no-cache'})
        with urlopen(req,timeout=8) as r:
            chart=json.loads(r.read(300000))['chart']['result'][0]
        return inspect_chart(chart,symbol,expected)
    except Exception as exc:
        return 'ERROR_'+type(exc).__name__


def recovered(status,session,probe=query):
    audit=status.get('local_eod_quote_audit') or {}
    errors=audit.get('provider_errors') or {}
    expected=audit.get('expected_session_by_symbol') or {}
    stale=sorted(s for s,reason in errors.items() if 'STALE_REQUIRED_LOCAL_EOD' in reason)
    if status.get('requested_session')!=session or not 1<=len(stale)<=80:
        return False
    if any(not re.fullmatch(r'[A-Z0-9.^=-]{1,24}',s) or expected.get(s)!=session for s in stale):
        return False
    # Test a small cross-section before asking for the other delayed listings.
    keys=sorted(set([stale[0],stale[len(stale)//2],stale[-1]]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for batch in (keys,[s for s in stale if s not in keys]):
            if not batch:continue
            checks=dict(zip(batch,pool.map(probe,[(s,session) for s in batch])))
            print('ADJUSTED_FEED_PROBE',session,json.dumps(checks,sort_keys=True),flush=True)
            if set(checks.values())!={'READY'}:return False
    return True


def partial_return(delayed, probe=query):
    """Readiness only. The official producer must reacquire and audit every price."""
    if not 1<=len(delayed)<=80 or any(not re.fullmatch(r'[A-Z0-9.^=-]{1,24}',s) for s in delayed):
        return False
    # Keep one unavailable instrument from vetoing other recovered listings.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(probe,sorted(delayed.items())))
    current=results.count("READY")
    print("DELAYED_FEED_RETURN",current,"of",len(delayed),flush=True)
    return current>0 and len(delayed)-current<=15
