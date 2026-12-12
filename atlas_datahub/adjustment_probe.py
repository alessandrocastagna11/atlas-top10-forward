"""Adjusted-series diagnostics; never publishes prices or enables trading."""
import json, os, time, sys
from datetime import date, datetime, timedelta, timezone
from statistics import median
from urllib.parse import quote
from zoneinfo import ZoneInfo
from .provider_probe import fetch, positive, epoch_day, ProbeError, NY

US={"NFLX":("NMS","XNAS"),"IBM":("NYQ","XNYS"),"SPY":("PCX","XNYS")}
INTL={"7203.T":("JPX","XTKS","JPY","Asia/Tokyo","TSE:7203"),
      "SAP.DE":("GER","XETR","EUR","Europe/Berlin","XETR:SAP")}
START="2025-08-01"; END="2025-12-05"
RECENT_START="2026-08-01"; RECENT_END="2026-12-04"

def series(rows, expected, day_of, value_of):
    result={}
    for row in rows:
        day=day_of(row)
        if day not in expected: continue
        if day in result: raise ProbeError("DUPLICATE_SESSION")
        result[day]=positive(value_of(row))
    return result

def compare(a,b,expected,events=()):
    days=sorted(expected)
    # Never bridge a missing session by comparing a multi-day return as daily.
    pairs=[(x,y) for x,y in zip(days,days[1:]) if x in a and y in a and x in b and y in b]
    diff={y:abs(a[y]/a[x]-b[y]/b[x]) for x,y in pairs}
    result={"expected_sessions":len(days),"left_sessions":len(set(a)&set(days)),
            "right_sessions":len(set(b)&set(days)),"return_pairs":len(pairs),
            "missing_left":len(set(days)-a.keys()),"missing_right":len(set(days)-b.keys()),
            "events_tested":sum(x in diff for x in events),
            "event_errors_bps":{x:round(diff[x]*10000,4) for x in events if x in diff}}
    if not diff:
        return dict(result,status="NO_OVERLAP")
    maxerr=max(diff.values()); med=median(diff.values())
    result.update(max_error_bps=round(maxerr*10000,4),median_error_bps=round(med*10000,4),
                  outliers_over_50bps=sum(v>.005 for v in diff.values()))
    result["status"]=("SCREEN_PASS" if len(pairs)>=60 and len(pairs)==len(days)-1
                       and maxerr<=.005 and med<=.0005 and all(x in diff for x in events)
                       else "REVIEW")
    return result

def yahoo(symbol,exchange,currency,tz,start,end,expected,get=fetch):
    zone=ZoneInfo(tz)
    a=int(datetime.combine(date.fromisoformat(start),datetime.min.time(),timezone.utc).timestamp())
    z=int(datetime.combine(date.fromisoformat(end)+timedelta(days=1),datetime.min.time(),timezone.utc).timestamp())
    obj=get("https://query1.finance.yahoo.com/v8/finance/chart/"+quote(symbol,safe=""),
        {"period1":a,"period2":z,"interval":"1d","events":"div,splits","includeAdjustedClose":"true"},
        {"User-Agent":"Mozilla/5.0 (Atlas DataHub shadow)","Accept":"application/json"})
    chart=obj["chart"]
    if chart.get("error") or len(chart.get("result") or [])!=1: raise ProbeError("INVALID_YAHOO")
    r=chart["result"][0]; m=r["meta"]
    if (m["symbol"]!=symbol or m["exchangeName"]!=exchange or m["currency"]!=currency
        or m["exchangeTimezoneName"]!=tz): raise ProbeError("IDENTITY_MISMATCH")
    ts=r["timestamp"]; close=r["indicators"]["quote"][0]["close"]
    adj=r["indicators"]["adjclose"][0]["adjclose"]
    if len(ts)!=len(close) or len(ts)!=len(adj): raise ProbeError("INVALID_SCHEMA")
    base=list(zip(ts,close,adj))
    raw=series([x for x in base if x[1] is not None],expected,lambda x:epoch_day(x[0],zone),lambda x:x[1])
    adjusted=series([x for x in base if x[2] is not None],expected,lambda x:epoch_day(x[0],zone),lambda x:x[2])
    actions={}
    for k in ("splits","dividends"):
        actions[k]={}
        for e in (r.get("events",{}).get(k) or {}).values():
            d=epoch_day(e["date"],zone)
            if d in expected:
                if d in actions[k]: raise ProbeError("DUPLICATE_EVENT")
                actions[k][d]=positive(e["numerator"])/positive(e["denominator"]) if k=="splits" else positive(e["amount"])
    return raw,adjusted,actions

def alpaca(symbols,mode,start,end,expected,get=fetch):
    key,secret=os.getenv("ALPACA_API_KEY"),os.getenv("ALPACA_SECRET_KEY")
    if not key or not secret: raise ProbeError("NOT_CONFIGURED")
    params={"symbols":",".join(symbols),"timeframe":"1Day","feed":"sip","adjustment":mode,
            "start":start+"T00:00:00-04:00","end":(date.fromisoformat(end)+timedelta(days=1)).isoformat()+"T06:00:00Z",
            "limit":1000}
    out={s:[] for s in symbols}; seen=set()
    for _ in range(5):
        obj=get("https://data.alpaca.markets/v2/stocks/bars",params,
                {"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
        for s,rows in obj["bars"].items():
            if s in out: out[s].extend(rows)
        page=obj.get("next_page_token")
        if not page: break
        if page in seen: raise ProbeError("DUPLICATE_PAGE")
        seen.add(page);params["page_token"]=page
    else: raise ProbeError("PAGINATION_LIMIT")
    def day(r):
        t=datetime.fromisoformat(r["t"].replace("Z","+00:00"))
        if t.tzinfo is None: raise ProbeError("INVALID_TIME")
        return t.astimezone(NY).date().isoformat()
    return {s:series(rows,expected,day,lambda r:r["c"]) for s,rows in out.items()}

class Paced:
    def __init__(self,get=fetch):
        self.get=get;self.last=None;self.calls=0;self.blocked=False
    def __call__(self,*args):
        if self.blocked: raise ProbeError("CIRCUIT_OPEN")
        if self.calls>=10: raise ProbeError("BUDGET_EXHAUSTED")
        if self.last is not None: time.sleep(max(0,13-(time.monotonic()-self.last)))
        self.last=time.monotonic();self.calls+=1
        try: return self.get(*args)
        except ProbeError as e:
            if str(e) in ("HTTP_401","HTTP_403","HTTP_429"): self.blocked=True
            raise

def massive(s,mode,start,end,expected,get):
    token=os.getenv("MASSIVE_API_KEY")
    if not token: raise ProbeError("NOT_CONFIGURED")
    obj=get("https://api.massive.com/v2/aggs/ticker/"+s+"/range/1/day/"+start+"/"+end,
            {"adjusted":str(mode).lower(),"sort":"asc","limit":5000},{"Authorization":"Bearer "+token})
    if obj.get("status") not in ("OK","DELAYED") or obj.get("next_url"): raise ProbeError("INVALID_SCHEMA")
    return series(obj["results"],expected,lambda r:epoch_day(r["t"],NY),lambda r:r["c"])

def massive_events(s,kind,start,end,get):
    token=os.getenv("MASSIVE_API_KEY")
    if not token: raise ProbeError("NOT_CONFIGURED")
    field="ex_dividend_date" if kind=="dividends" else "execution_date"
    obj=get("https://api.massive.com/stocks/v1/"+kind,
          {"ticker":s,field+".gte":start,field+".lte":end,"limit":100},
          {"Authorization":"Bearer "+token})
    if obj.get("status") not in ("OK","DELAYED") or obj.get("next_url") or not isinstance(obj.get("results"),list):
        raise ProbeError("INVALID_OR_PAGINATED_EVENTS")
    out={}
    for r in obj["results"]:
        d=r[field]
        if r.get("ticker")!=s or not start<=d<=end or d in out: raise ProbeError("INVALID_EVENT")
        out[d]=positive(r["split_to"])/positive(r["split_from"]) if kind=="splits" else positive(r["split_adjusted_cash_amount"])
    return out

def dividend_adjust(split,dividends,expected):
    # Backwards total-return-like price adjustment, anchored to end of window.
    # This is an explicit modeling convention, not a reconstruction of PIT data.
    days=sorted(expected); result={}; factor=1.
    for i in range(len(days)-1,-1,-1):
        d=days[i]
        if d not in split: raise ProbeError("MISSING_SPLIT_SERIES")
        result[d]=positive(split[d])*factor
        if d in dividends:
            if i==0: continue
            prev=positive(split[days[i-1]])
            f=1-positive(dividends[d])/prev
            if not 0<f<1: raise ProbeError("INVALID_DIVIDEND_FACTOR")
            factor*=f
    return result

def insights(code,tz,mode,expected,get):
    token=os.getenv("INSIGHTS_API_KEY") or os.getenv("INSIGHTSENTRY_API_KEY")
    if not token: raise ProbeError("NOT_CONFIGURED")
    obj=get("https://api.insightsentry.com/v3/symbols/"+quote(code,safe="")+"/series",
       {"bar_type":"day","bar_interval":1,"dp":150,"extended":"false","split":"true",
        "dadj":str(mode).lower()},{"Authorization":"Bearer "+token})
    if obj.get("code")!=code or obj.get("bar_type")!="1D" or not isinstance(obj.get("series"),list):
        raise ProbeError("INVALID_SCHEMA")
    return series(obj["series"],expected,lambda r:epoch_day(r["time"],ZoneInfo(tz)),lambda r:r["close"])

def safe(call):
    try:return call(),None
    except ProbeError as e:return None,str(e)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError):return None,"INVALID_SCHEMA"

def event_compare(a,b):
    common=set(a)&set(b)
    return {"left_events":len(a),"right_events":len(b),"matching_dates":len(common),
            "matching_amounts":sum(abs(a[d]/b[d]-1)<=.001 for d in common),
            "status":"MATCH" if a.keys()==b.keys() and all(abs(a[d]/b[d]-1)<=.001 for d in common) else "REVIEW"}

def run(scope):
    import exchange_calendars as xc
    def days(mic,start,end):
        return {x.date().isoformat() for x in xc.get_calendar("XNYS" if mic=="XNAS" else mic).sessions_in_range(start,end)}
    result={"state":"EXECUTION_BLOCKED","scope":"RETROSPECTIVE_ADJUSTMENT_DIAGNOSTIC","symbols":{}}
    if scope=="us":
        expected=days("XNYS",START,END)
        modes={}
        for mode in ("raw","split","all"):
            modes[mode],err=safe(lambda:alpaca(US,mode,START,END,expected))
            if err: result["alpaca_"+mode]=err
        paced=Paced()
        for s,(ex,mic) in US.items():
            r={};result["symbols"][s]=r
            y,err=safe(lambda:yahoo(s,ex,"USD","America/New_York",START,END,expected))
            if err:r["yahoo"]=err
            m,err=safe(lambda:massive(s,True,START,END,expected,paced))
            if err:r["massive_split"]=err
            kind="splits" if s=="NFLX" else "dividends"
            events,err=safe(lambda:massive_events(s,kind,START,END,paced))
            if err:r["massive_events"]=err
            if y:
                raw,adj,acts=y; event_days=sorted(set(acts["splits"])|set(acts["dividends"]))
                r["yahoo_actions"]={k:len(v) for k,v in acts.items()}
                if modes["split"]:r["alpaca_split_vs_yahoo_close"]=compare(raw,modes["split"][s],expected,acts["splits"])
                if modes["all"]:r["alpaca_all_vs_yahoo_adjusted"]=compare(adj,modes["all"][s],expected,event_days)
                if modes["raw"]:r["alpaca_raw_vs_yahoo_close_negative_control"]=compare(raw,modes["raw"][s],expected,acts["splits"])
                if m:r["massive_split_vs_yahoo_close"]=compare(raw,m,expected,acts["splits"])
                if events is not None:
                    r["event_reconciliation"]=event_compare(acts[kind],events)
                    if kind=="dividends" and m:
                        rebuilt,err=safe(lambda:dividend_adjust(m,events,expected))
                        if err:r["massive_reconstruction"]=err
                        else:r["massive_rebuilt_vs_yahoo_adjusted"]=compare(adj,rebuilt,expected,event_days)
            if m and modes["split"]:r["massive_vs_alpaca_split"]=compare(m,modes["split"][s],expected)
            if s=="NFLX":
                day="2025-11-17";prev="2025-11-14"
                if modes["raw"] and modes["split"] and all(d in modes[k][s] for d in (day,prev) for k in ("raw","split")):
                    ar=modes["raw"][s]; sp=modes["split"][s]
                    r["known_split_ratio_observed"]=round((sp[day]/sp[prev])/(ar[day]/ar[prev]),6)
                    r["known_split_ratio_matches_10"]=abs(r["known_split_ratio_observed"]/10-1)<.001
        result["massive_calls"]=paced.calls
    else:
        paced=Paced()
        for s,(ex,mic,cur,tz,code) in INTL.items():
            expected=days(mic,RECENT_START,RECENT_END)
            r={};result["symbols"][s]=r
            y,err=safe(lambda:yahoo(s,ex,cur,tz,RECENT_START,RECENT_END,expected))
            if err:r["yahoo"]=err
            for mode in (False,True):
                v,err=safe(lambda:insights(code,tz,mode,expected,paced))
                label="insights_adjusted" if mode else "insights_split"
                if err:r[label]=err
                elif y:
                    raw,adj,acts=y
                    r[label]=compare(adj if mode else raw,v,expected,
                        sorted(set(acts["splits"])|(set(acts["dividends"]) if mode else set())))
                    r["yahoo_actions"]={k:len(v) for k,v in acts.items()}
                else:r[label]={"sessions":len(v),"status":"NO_REFERENCE"}
        result["insights_calls"]=paced.calls
    return result

if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
