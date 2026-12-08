"""Bounded real-provider outage drill. Diagnostic only: no vendor-price publication."""
import datetime as dt
import json
import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from .provider_probe import (fetch, ProbeError, NY, insights, safely)
from .extended_probe import compare_day
from .adjustment_probe import compare, massive_events, Paced

def alpaca_bars(symbols,start,end,mode,get=fetch):
    key,secret=os.getenv("ALPACA_API_KEY"),os.getenv("ALPACA_SECRET_KEY")
    if not key or not secret:raise ProbeError("NOT_CONFIGURED")
    headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret}
    # Exchange-local midnight (DST-aware), not a hardcoded offset.
    lower=dt.datetime.combine(dt.date.fromisoformat(start),dt.time.min,NY)
    upper=dt.datetime.combine(dt.date.fromisoformat(end)+dt.timedelta(days=1),dt.time.min,NY)
    params={"symbols":",".join(symbols),"timeframe":"1Day","feed":"sip","adjustment":mode,
            "start":lower.isoformat(),"end":upper.isoformat(),"limit":1000}
    out={s:{} for s in symbols};seen=set()
    for _ in range(5):
        obj=get("https://data.alpaca.markets/v2/stocks/bars",params,headers)
        if not isinstance(obj.get("bars"),dict):raise ProbeError("INVALID_SCHEMA")
        for s,bars in obj["bars"].items():
            if s not in out:raise ProbeError("UNEXPECTED_SYMBOL")
            for row in bars:
                t=dt.datetime.fromisoformat(row["t"].replace("Z","+00:00"))
                if t.tzinfo is None:raise ProbeError("INVALID_TIME")
                day=t.astimezone(NY).date().isoformat()
                if not start<=day<=end:continue
                if day in out[s]:raise ProbeError("DUPLICATE_SESSION")
                vals=[float(row[k]) for k in ("o","c","v")]
                if not all(np.isfinite(vals)) or min(vals[:2])<=0 or vals[2]<0:raise ProbeError("INVALID_BAR")
                out[s][day]=vals
        page=obj.get("next_page_token")
        if not page:return out
        if page in seen:raise ProbeError("DUPLICATE_PAGE")
        seen.add(page);params["page_token"]=page
    raise ProbeError("PAGINATION_LIMIT")

def screen_fields(frame,split,adjusted,days):
    # Diagnostic only. Do not equate returns with all-field parity.
    expected=set(days)
    result={"expected":len(days),"split_sessions":len(expected&split.keys()),
            "adjusted_sessions":len(expected&adjusted.keys()),"fields":{}}
    for name,rows,i in (("raw_close",split,1),("adj_open",adjusted,0),
                        ("adj_close",adjusted,1),("volume",split,2)):
        common=[d for d in days if d in rows]
        x=np.array([frame.loc[pd.Timestamp(d),name] for d in common],dtype=float)
        y=np.array([rows[d][i] for d in common],dtype=float)
        ok=np.isclose(x,y,rtol=1e-8,atol=1e-8,equal_nan=False)
        result["fields"][name]={"compared":len(common),"exact_matches":int(ok.sum()),
                               "different_cells":int((~ok).sum())}
    reference={d:float(frame.loc[pd.Timestamp(d),"adj_close"]) for d in days}
    result["adjusted_return_screen"]=compare(reference,{d:v[1] for d,v in adjusted.items()},expected,
                         [d for d in days if float(frame.loc[pd.Timestamp(d),"dividend"])>0])
    result["all_four_fields_match"]=all(x["compared"]==len(days) and x["different_cells"]==0 for x in result["fields"].values())
    return result

def run(forward):
    import shared_inputs
    s=json.loads((forward/"latest_status.json").read_text())
    desc=s.get("shared_input")
    if not desc or s.get("shared_input_status")!="PUBLISHED_LOSSLESS":
        raise ProbeError("NO_VERIFIED_REFERENCE")
    day=desc["decision_session"]
    _,frames,_=shared_inputs.load(forward,desc,day,desc["roster_sha256"])
    q=json.loads((forward/"latest_quotes.json").read_text())
    if q["decision_session"]!=day:raise ProbeError("REFERENCE_SESSION_MISMATCH")
    active=[x for x in ("IBM","SPY","AAPL","MSFT","NVDA","BRK-B") if x in frames and
            frames[x].index[-1].date().isoformat()==day]
    if not active:raise ProbeError("NO_SAMPLE")
    result={"policy":"V3_SHADOW_DIAGNOSTIC_ONLY","session":day,"reference_sha256":desc["sha256"],
            "observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),
            "scenario":"PRIMARY_MASKED_FOR_RAW_COMPARISON_ONLY",
            "execution_authorized":False,"real_money_orders":0,
            "raw_us":safely(lambda:compare_day(day,active,[],q,os.getenv("MASSIVE_API_KEY"),
                       os.getenv("ALPACA_API_KEY"),os.getenv("ALPACA_SECRET_KEY")))}
    # The independent raw comparison above uses Massive versus Alpaca;
    # Yahoo is used only afterwards as a frozen comparison reference.
    sample=[x for x in ("IBM","SPY") if x in active]
    result["history"]={}
    if sample:
        # Full calibration prefix when the provider plan permits it, bounded
        # pagination. No missing row is filled from the reference.
        start=min(frames[x].index[0].date().isoformat() for x in sample)
        try:
            split=alpaca_bars(sample,start,day,"split")
            adjusted=alpaca_bars(sample,start,day,"split,dividend")
        except (ProbeError,ValueError,TypeError,KeyError,IndexError) as exc:
            result["history_status"]=str(exc) if isinstance(exc,ProbeError) else "INVALID_SCHEMA"
        else:
            paced=Paced()
            for x in sample:
                f=frames[x]
                days=[d.date().isoformat() for d in f.index]
                r=screen_fields(f,split[x],adjusted[x],days)
                try:
                    events=massive_events(x,"dividends",days[0],day,paced)
                    original={d:float(f.loc[pd.Timestamp(d),"dividend"]) for d in days
                              if float(f.loc[pd.Timestamp(d),"dividend"])>0}
                    common=original.keys()&events.keys()
                    r["dividend_diagnostic"]={"reference_events":len(original),"vendor_events":len(events),
                        "matching_dates":len(common),"matching_amounts":sum(
                        abs(original[d]/events[d]-1)<=.001 for d in common)}
                except (ProbeError,ValueError,TypeError,KeyError,IndexError) as exc:
                    r["dividend_status"]=str(exc) if isinstance(exc,ProbeError) else "INVALID_SCHEMA"
                r["full_recovery_qualified"]=False
                result["history"][x]=r
    audit=s["local_eod_quote_audit"]
    mappings={"SAP.DE":("XETR:SAP","EUR","Europe/Berlin"),
              "7203.T":("TSE:7203","JPY","Asia/Tokyo"),
              "ALV.DE":("XETR:ALV","EUR","Europe/Berlin")}
    result["international"]=safely(lambda:insights(audit["expected_session_by_symbol"],
        set(audit["calendar_unverified"]),q,os.getenv("INSIGHTS_API_KEY") or os.getenv("INSIGHTSENTRY_API_KEY"),
        mapping=mappings,cap=3))
    result["full_fallback_authorized"]=False
    return result

if __name__=="__main__":
    try:print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
    except ProbeError as exc:
        print(json.dumps({"status":str(exc),"execution_authorized":False}))
        raise SystemExit(2)
