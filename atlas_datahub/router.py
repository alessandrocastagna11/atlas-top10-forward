"""Shadow raw-close fallback router. No executable prices, no ledger writes."""
import argparse
import asyncio
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
from .provider_probe import fetch, positive, epoch_day, ProbeError, NY
from .store import Store, encode, digest, utc
from .scheduler import Queue, stamp, now_utc

# Deliberately conservative allocation for this router, not provider-wide account usage.
LIMITS = {"massive": (13, 1000), "alpaca": (1, 2000), "insightsentry": (13, 600)}
# Candidate mappings for a small, reviewed diagnostic sample. Never certify identity.
MAPPINGS = {
    "IBM": {"mic":"XNYS","currency":"USD","unit":"USD","timezone":"America/New_York",
            "massive":"IBM","alpaca":"IBM"},
    "7203.T": {"mic":"XTKS","currency":"JPY","unit":"JPY","timezone":"Asia/Tokyo",
               "insightsentry":"TSE:7203"},
}

class Budget:
    def __init__(self, store):
        self.store = store
        with store.transaction() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS router_requests (
                id INTEGER PRIMARY KEY, provider TEXT NOT NULL, reserved_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS router_request_time ON router_requests(provider,reserved_at);
            CREATE TABLE IF NOT EXISTS router_circuit (
                provider TEXT PRIMARY KEY, until_at TEXT NOT NULL, reason TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS router_reports (
                digest TEXT PRIMARY KEY REFERENCES objects(digest), instrument TEXT NOT NULL,
                session TEXT NOT NULL, observed_at TEXT NOT NULL);
            """)
    def reserve(self, provider, now):
        interval, cap = LIMITS[provider]
        current = stamp(now)
        month = stamp(now.astimezone(timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0))
        with self.store.transaction() as con:
            con.execute("BEGIN IMMEDIATE")
            c=con.execute("SELECT until_at FROM router_circuit WHERE provider=?",(provider,)).fetchone()
            if c and c[0]>current:
                return "CIRCUIT_OPEN"
            count,last=con.execute("""SELECT count(*),max(reserved_at) FROM router_requests
                WHERE provider=? AND reserved_at>=?""",(provider,month)).fetchone()
            if count>=cap:
                return "MONTHLY_BUDGET_EXHAUSTED"
            # Check spacing across month boundaries too.
            last=con.execute("SELECT max(reserved_at) FROM router_requests WHERE provider=?",(provider,)).fetchone()[0]
            if last and now<datetime.fromisoformat(last)+timedelta(seconds=interval):
                return "RATE_WAIT"
            con.execute("INSERT INTO router_requests(provider,reserved_at) VALUES(?,?)",(provider,current))
        return "RESERVED"
    def trip(self, provider, now, reason):
        delay=timedelta(minutes=30 if reason=="HTTP_429" else 60 if reason in ("HTTP_401","HTTP_403") else 5)
        with self.store.transaction() as con:
            con.execute("""INSERT INTO router_circuit VALUES(?,?,?)
                ON CONFLICT(provider) DO UPDATE SET until_at=max(until_at,excluded.until_at),reason=excluded.reason""",
                (provider,stamp(now+delay),reason))
    def report(self, report):
        # Only statuses, mapping identity and times. No vendor prices or credentials.
        with self.store.transaction() as con:
            key=self.store._put(con,encode(report))
            con.execute("INSERT OR IGNORE INTO router_reports VALUES(?,?,?,?)",
                        (key,report["instrument"],report["session"],report["observed_at"]))
        return key

def mapping_for(instrument, listing):
    m=MAPPINGS.get(instrument)
    if not m or listing.get("ticker")!=instrument:
        return None
    if any(listing.get(k)!=m[k] for k in ("mic","currency","unit","timezone")):
        return None
    return m

def route_raw(provider, code, day, listing, get):
    zone=ZoneInfo(listing["timezone"])
    if provider=="massive":
        token=os.getenv("MASSIVE_API_KEY")
        if not token: raise ProbeError("NOT_CONFIGURED")
        obj=get("https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/"+day,
                {"adjusted":"false","include_otc":"false"},{"Authorization":"Bearer "+token})
        if obj.get("status") not in ("OK","DELAYED") or not isinstance(obj.get("results"),list):
            raise ProbeError("INVALID_SCHEMA")
        rows=[r for r in obj["results"] if r.get("T")==code and epoch_day(r.get("t"),zone)==day]
        field="c"
    elif provider=="alpaca":
        key,secret=os.getenv("ALPACA_API_KEY"),os.getenv("ALPACA_SECRET_KEY")
        if not key or not secret: raise ProbeError("NOT_CONFIGURED")
        start=datetime.combine(date.fromisoformat(day),datetime.min.time(),NY)
        end=start+timedelta(days=1)
        obj=get("https://data.alpaca.markets/v2/stocks/bars",
                {"symbols":code,"timeframe":"1Day","feed":"sip","adjustment":"raw",
                 "start":start.isoformat(),"end":end.isoformat(),"limit":1000},
                {"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
        if not isinstance(obj.get("bars"),dict) or obj.get("next_page_token"):
            raise ProbeError("INVALID_OR_PAGINATED_RESPONSE")
        rows=[]
        for r in obj["bars"].get(code,[]):
            t=datetime.fromisoformat(r["t"].replace("Z","+00:00"))
            if t.tzinfo is None: raise ProbeError("INVALID_TIME")
            if t.astimezone(zone).date().isoformat()==day: rows.append(r)
        field="c"
    elif provider=="insightsentry":
        token=os.getenv("INSIGHTS_API_KEY") or os.getenv("INSIGHTSENTRY_API_KEY")
        if not token: raise ProbeError("NOT_CONFIGURED")
        obj=get("https://api.insightsentry.com/v3/symbols/"+quote(code,safe="")+"/series",
                {"bar_type":"day","bar_interval":1,"dp":10,"extended":"false","split":"false","dadj":"false"},
                {"Authorization":"Bearer "+token})
        if obj.get("code")!=code or obj.get("bar_type")!="1D" or not isinstance(obj.get("series"),list):
            raise ProbeError("INVALID_SCHEMA")
        rows=[r for r in obj["series"] if epoch_day(r.get("time"),zone)==day]
        field="close"
    else:
        raise ProbeError("UNKNOWN_PROVIDER")
    if len(rows)>1: raise ProbeError("DUPLICATE_SESSION")
    if not rows: raise ProbeError("MISSING_EXPECTED_SESSION")
    return positive(rows[0].get(field))

def route(budget,calendar,instrument,listing,day,primary,*,get=fetch,clock=now_utc,reader=route_raw):
    now=clock()
    state,close,version=calendar.session(listing,day)
    report={"state":"EXECUTION_BLOCKED","instrument":instrument,"session":day,
            "observed_at":stamp(now),"calendar_version":version,"providers":{},
            "mode":"RAW_CLOSE_SHADOW_ONLY","price_publication":False}
    def finish(result):
        report["result"]=result
        return dict(report,report_sha256=budget.report(report))
    if state!="HEALTHY": return finish(state)
    if now<datetime.fromisoformat(utc(close))+timedelta(minutes=30):
        return finish("WAITING_FOR_PUBLICATION")
    mapping=mapping_for(instrument,listing)
    if not mapping: return finish("MAPPING_UNVERIFIED")
    values={}
    # Primary supplies a validated raw-only observation or explicit unavailability.
    if primary is not None:
        try:
            if (primary["session"]!=day or primary["instrument"]!=instrument
                or any(primary.get(k)!=listing.get(k) for k in ("ticker","mic","currency","unit"))
                or primary.get("kind")!="EOD"
                or not utc(close)<=utc(primary["available_at"])<=stamp(now)):
                raise ProbeError("PRIMARY_INVALID")
            values["yahoo"]=positive(primary["raw_close"])
            report["providers"]["yahoo"]="RAW_PRESENT"
        except (ProbeError,ValueError,TypeError,KeyError):
            return finish("PRIMARY_QUARANTINED")
    else:
        report["providers"]["yahoo"]="PRIMARY_UNAVAILABLE"
    for provider in ("alpaca","massive","insightsentry"):
        if provider not in mapping: continue
        if provider=="massive":
            # Basic grouped EOD is available after 20:15 New York time.
            due=datetime.combine(date.fromisoformat(day),datetime.min.time(),NY)+timedelta(hours=20,minutes=15)
            if clock()<due:
                report["providers"][provider]="WAITING_FOR_PUBLICATION"
                continue
        status=budget.reserve(provider,clock())
        if status!="RESERVED":
            report["providers"][provider]=status
            continue
        try:
            values[provider]=positive(reader(provider,mapping[provider],day,listing,get))
            report["providers"][provider]="RAW_PRESENT"
        except (ProbeError,ValueError,KeyError,TypeError,AttributeError) as exc:
            status=str(exc) if isinstance(exc,ProbeError) else "INVALID_SCHEMA"
            report["providers"][provider]=status
            if status in ("HTTP_401","HTTP_403","HTTP_429","TRANSPORT_ERROR") or status.startswith("HTTP_5"):
                budget.trip(provider,clock(),status)
    if not values: return finish("NO_VALID_RAW_CLOSE")
    if len(values)==1: return finish("SINGLE_SOURCE_RAW_UNCERTIFIED")
    if max(values.values())/min(values.values())-1>.01:
        return finish("DISAGREEMENT_QUARANTINED")
    if "yahoo" not in values:
        return finish("FALLBACK_RAW_CORROBORATED_UNCERTIFIED")
    return finish("PRIMARY_RAW_CORROBORATED_UNCERTIFIED")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,type=Path)
    parser.add_argument("--session",required=True)
    args=parser.parse_args()
    from .calendars import ExchangeCalendars
    calendar=ExchangeCalendars()
    day=date.fromisoformat(args.session)
    queue=Queue(args.db)
    # This is a deliberate simulation of a primary outage with live alternative calls.
    listings={s:{"ticker":s,**{k:m[k] for k in ("mic","currency","unit","timezone")}}
              for s,m in MAPPINGS.items()}
    queue.plan(listings,calendar,day,day,"router")
    budget=Budget(queue.store)
    owner,jobs=queue.claim("router",now_utc(),cap=2)
    reports=[]
    for key,payload,attempts in jobs:
        s=payload["instrument"]
        state,close,version=calendar.session(payload["listing"],payload["session"])
        if state!="HEALTHY" or utc(close)!=payload["close_at"] or version!=payload["calendar_version"]:
            queue.finish(key,owner,"DATA_QUARANTINED",now_utc(),attempts)
            continue
        report=route(budget,calendar,s,payload["listing"],payload["session"],None)
        reports.append(report)
        # Completion is a diagnostic only, never HEALTHY in native acquisition.
        queue.finish(key,owner,report["result"],now_utc(),attempts)
    print(json.dumps({"state":"EXECUTION_BLOCKED","scenario":"SIMULATED_PRIMARY_OUTAGE",
                      "reports":reports,"queue":queue.summary()},sort_keys=True,indent=2))

if __name__=="__main__":
    main()
