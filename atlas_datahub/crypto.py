"""Read-only crypto data for private SHADOW monitoring, not trading."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError

from .provider_probe import NoRedirect, ProbeError
from .store import Store, encode, digest, utc

UTC=timezone.utc
DAY=86400
# Explicit identity crosswalk; never merge by ticker alone. Unknown coins retain a provider namespace.
IDS={
    "bitcoin":("btc-bitcoin","BTC"), "ethereum":("eth-ethereum","ETH"),
    "solana":("sol-solana","SOL"), "tether":("usdt-tether","USDT"),
    "usd-coin":("usdc-usd-coin","USDC"), "ripple":("xrp-xrp","XRP"),
    "binancecoin":("bnb-binance-coin","BNB"), "dogecoin":("doge-dogecoin","DOGE"),
    "cardano":("ada-cardano","ADA"), "tron":("trx-tron","TRX"),
    "dai":("dai-dai","DAI"), "euro-coin":("eurc-euro-coin","EURC"),
}
PEGS={"tether":"USD","usd-coin":"USD","dai":"USD","euro-coin":"EUR"}
PAIRS={
    "bitcoin":("XBTEUR",{"XXBTZEUR","XBTEUR"},"BTCEUR"),
    "ethereum":("ETHEUR",{"XETHZEUR","ETHEUR"},"ETHEUR"),
    "solana":("SOLEUR",{"SOLEUR"},"SOLEUR"),
}
# Private process allocation, not vendor-wide actual billing.
# 10-min market polling uses <=4464 calls/provider in a 31-day month.
LIMITS={"CoinGecko":(5,5000),"CoinPaprika":(5,5000),"Kraken":(2,1000),"Binance":(2,1000)}
def clock():return datetime.now(UTC)
def stamp(t):return utc(t.isoformat())
def number(x,zero=False):
    if isinstance(x,bool):raise ProbeError("INVALID_NUMBER")
    try:v=float(x)
    except (ValueError,TypeError,OverflowError):raise ProbeError("INVALID_NUMBER") from None
    if not math.isfinite(v) or v<0 or (v==0 and not zero):raise ProbeError("INVALID_NUMBER")
    return v
def timestamp(x):
    try:
        d=datetime.fromisoformat(x.replace("Z","+00:00"))
        if d.utcoffset() is None:raise ValueError()
        return d.astimezone(UTC)
    except (ValueError,TypeError,AttributeError):raise ProbeError("INVALID_TIMESTAMP") from None

def transport(url,params,headers=None):
    try:
        req=Request(url+"?"+urlencode(params),headers={"Accept":"application/json","User-Agent":"Atlas-DataHub-shadow",**(headers or {})})
        with build_opener(NoRedirect()).open(req,timeout=15) as response:
            raw=response.read(12_000_001)
        if len(raw)>12_000_000:raise ProbeError("PAYLOAD_LIMIT")
        return json.loads(raw)
    except HTTPError as e:raise ProbeError("HTTP_"+str(e.code)) from None
    except (URLError,TimeoutError,OSError):raise ProbeError("TRANSPORT_ERROR") from None
    except (ValueError,UnicodeError):raise ProbeError("INVALID_JSON") from None

class CryptoStore:
    def __init__(self,path):
        self.store=Store(path)
        with self.store.transaction() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS crypto_requests(
              id INTEGER PRIMARY KEY,provider TEXT NOT NULL,reserved_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS crypto_request_time ON crypto_requests(provider,reserved_at);
            CREATE TABLE IF NOT EXISTS crypto_circuit(provider TEXT PRIMARY KEY,until_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS crypto_snapshots(
              digest TEXT PRIMARY KEY REFERENCES objects(digest),kind TEXT NOT NULL,
              provider TEXT NOT NULL,observed_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS crypto_snapshot_time ON crypto_snapshots(kind,provider,observed_at);
            """)
    def reserve(self,provider,now):
        interval,cap=LIMITS[provider]
        current=stamp(now)
        month=stamp(now.astimezone(UTC).replace(day=1,hour=0,minute=0,second=0,microsecond=0))
        with self.store.transaction() as con:
            con.execute("BEGIN IMMEDIATE")
            c=con.execute("SELECT until_at FROM crypto_circuit WHERE provider=?",(provider,)).fetchone()
            if c and c[0]>current:raise ProbeError("CIRCUIT_OPEN")
            count=con.execute("SELECT count(*) FROM crypto_requests WHERE provider=? AND reserved_at>=?",(provider,month)).fetchone()[0]
            if count>=cap:raise ProbeError("MONTHLY_BUDGET_EXHAUSTED")
            last=con.execute("SELECT max(reserved_at) FROM crypto_requests WHERE provider=?",(provider,)).fetchone()[0]
            if last and now<datetime.fromisoformat(last)+timedelta(seconds=interval):raise ProbeError("RATE_WAIT")
            con.execute("INSERT INTO crypto_requests(provider,reserved_at) VALUES(?,?)",(provider,current))
    def request(self,provider,url,params,headers=None,*,get=transport,now=clock):
        self.reserve(provider,now())
        try:return get(url,params,headers)
        except ProbeError as e:
            status=str(e)
            if status in ("HTTP_401","HTTP_403","HTTP_429","HTTP_451","TRANSPORT_ERROR") or status.startswith("HTTP_5"):
                delay=3600 if status in ("HTTP_401","HTTP_403","HTTP_451") else 1800 if status=="HTTP_429" else 300
                with self.store.transaction() as con:
                    con.execute("INSERT INTO crypto_circuit VALUES(?,?) ON CONFLICT(provider) DO UPDATE SET until_at=max(until_at,excluded.until_at)",(provider,stamp(now()+timedelta(seconds=delay))))
            raise
    def save(self,kind,provider,data,observed):
        payload={"schema_version":1,"kind":kind,"provider":provider,"currency":"EUR",
                 "state":"EXECUTION_BLOCKED","data":data}
        # Same exact data has same hash; never republish old data as newly observed.
        with self.store.transaction() as con:
            key=self.store._put(con,encode(payload))
            con.execute("INSERT OR IGNORE INTO crypto_snapshots VALUES(?,?,?,?)",(key,kind,provider,stamp(observed)))
        return key
    def latest_market(self,now,max_age=1800):
        with self.store.transaction() as con:
            rows=con.execute("SELECT digest,observed_at FROM crypto_snapshots WHERE kind='MARKET_TOP30' AND observed_at<=? ORDER BY observed_at DESC,digest",(stamp(now),)).fetchall()
        for key,observed in rows:
            payload=json.loads(self.store.read(key))
            coins=payload["data"]
            if len(coins)==30 and all(-60<=(now-timestamp(c["time"])).total_seconds()<=max_age for c in coins):
                return {"provider":payload["provider"],"coins":coins,"state":"SHADOW_FRESH",
                        "observed_at":observed,"snapshot_sha256":key,"execution_state":"EXECUTION_BLOCKED"}
        return {"state":"STALE_OR_MISSING","coins":[],"execution_state":"EXECUTION_BLOCKED"}

def identity(provider,id_,symbol):
    if provider=="CoinGecko":
        return id_ if id_ in IDS and IDS[id_][1]==symbol else None
    matches=[k for k,(p,s) in IDS.items() if p==id_ and s==symbol]
    return matches[0] if len(matches)==1 else None

def parse_market(obj,provider,now,max_age=1800):
    if not isinstance(obj,list):raise ProbeError("INVALID_MARKET_SCHEMA")
    rows=[]
    for r in obj:
        if not isinstance(r,dict):raise ProbeError("INVALID_MARKET_SCHEMA")
        if provider=="CoinPaprika":
            q=r.get("quotes",{}).get("EUR",{})
            rank,price,cap,change=r.get("rank"),q.get("price"),q.get("market_cap"),q.get("percent_change_24h")
        else:
            rank,price,cap,change=r.get("market_cap_rank"),r.get("current_price"),r.get("market_cap"),r.get("price_change_percentage_24h")
        if not isinstance(rank,int) or isinstance(rank,bool) or rank<=0:continue
        rows.append((rank,r,price,cap,change))
    # Do not silently fill missing top-ranked coins with lower-ranked ones.
    rows.sort(key=lambda x:x[0])
    rows=rows[:30]
    if len(rows)!=30 or [r[0] for r in rows]!=list(range(1,31)):raise ProbeError("INCOMPLETE_TOP30")
    coins=[];seen=set()
    for rank,r,price,cap,change in rows:
        ident,name,symbol=r.get("id"),r.get("name"),r.get("symbol")
        if not all(isinstance(v,str) and v.strip() for v in (ident,name,symbol)) or ident in seen:
            raise ProbeError("INVALID_OR_DUPLICATE_ID")
        seen.add(ident);symbol=symbol.upper()
        t=timestamp(r.get("last_updated"))
        if not -60<=(now-t).total_seconds()<=max_age:raise ProbeError("STALE_OR_FUTURE_TOP30")
        p,c=number(price),number(cap)
        change=change if isinstance(change,(int,float)) and not isinstance(change,bool) and math.isfinite(change) else None
        canonical=identity(provider,ident,symbol)
        coins.append({"id":ident,"name":name,"symbol":symbol,"rank":rank,"price":p,"cap":c,"change":change,"time":stamp(t),
            "asset_id":"crypto:"+canonical if canonical else "crypto:"+provider.lower()+":"+ident,
            "identity_state":"EXPLICIT_CANDIDATE_CROSSWALK" if canonical else "PROVIDER_SCOPED",
            "peg_currency":PEGS.get(canonical),"stablecoin_state":"KNOWN_PEG" if canonical in PEGS else "UNCLASSIFIED"})
    return coins

def market(store,provider,*,get=transport,now=clock):
    if provider=="CoinGecko":
        token=os.getenv("COINGECKO_API_KEY")
        if not token:raise ProbeError("NOT_CONFIGURED")
        data=store.request(provider,"https://api.coingecko.com/api/v3/coins/markets",
            {"vs_currency":"eur","order":"market_cap_desc","per_page":30,"page":1,"sparkline":"false"},
            {"x-cg-demo-api-key":token},get=get,now=now)
    else:
        data=store.request(provider,"https://api.coinpaprika.com/v1/tickers",{"quotes":"EUR","limit":30},get=get,now=now)
    observed=now()
    coins=parse_market(data,provider,observed)
    key=store.save("MARKET_TOP30",provider,coins,observed)
    return coins,key

def completed_bar(start,o,h,l,c,v,now):
    if isinstance(start,bool) or not isinstance(start,int) or start%DAY!=0 or start<0:
        raise ProbeError("INVALID_UTC_SESSION")
    if start+DAY>int(now.timestamp()):return None
    o,h,l,c,v=(number(o),number(h),number(l),number(c),number(v,zero=True))
    if not l<=min(o,c)<=max(o,c)<=h:raise ProbeError("INVALID_OHLC")
    return {"session":datetime.fromtimestamp(start,UTC).date().isoformat(),
            "start_utc":stamp(datetime.fromtimestamp(start,UTC)),"end_utc":stamp(datetime.fromtimestamp(start+DAY,UTC)),
            "open":o,"high":h,"low":l,"close":c,"volume":v}

def parse_bars(obj,provider,asset,now):
    kp,keys,bp=PAIRS[asset]
    if provider=="Kraken":
        if not isinstance(obj,dict) or obj.get("error")!=[]:raise ProbeError("KRAKEN_API_ERROR")
        result=obj.get("result",{})
        actual=set(result)-{"last"}
        if len(actual)!=1 or not actual<=keys:raise ProbeError("PAIR_MISMATCH")
        rows=result[next(iter(actual))]
    else:rows=obj
    if not isinstance(rows,list):raise ProbeError("INVALID_BAR_SCHEMA")
    out={}
    for r in rows:
        if not isinstance(r,list) or len(r)<(8 if provider=="Kraken" else 12):raise ProbeError("INVALID_BAR_SCHEMA")
        if provider=="Kraken":
            if not isinstance(r[0],int):raise ProbeError("INVALID_TIMESTAMP")
            start=r[0];v=r[6]
        else:
            if not isinstance(r[0],int) or r[0]%1000 or r[6]!=r[0]+DAY*1000-1:raise ProbeError("INVALID_TIMESTAMP")
            start=r[0]//1000;v=r[5]
        if start>int(now.timestamp()):raise ProbeError("FUTURE_BAR")
        bar=completed_bar(start,*r[1:5],v,now)
        if bar:
            day=bar["session"]
            if day in out:raise ProbeError("DUPLICATE_SESSION")
            out[day]=bar
    expected=[(now.date()-timedelta(days=i)).isoformat() for i in range(7,0,-1)]
    if not all(d in out for d in expected):raise ProbeError("MISSING_COMPLETED_SESSION")
    return [out[d] for d in expected]

def bars(store,provider,asset,*,get=transport,now=clock):
    kp,_,bp=PAIRS[asset]
    if provider=="Kraken":
        start=int((now().replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=8)).timestamp())
        data=store.request(provider,"https://api.kraken.com/0/public/OHLC",{"pair":kp,"interval":1440,"since":start},get=get,now=now)
    else:
        data=store.request(provider,"https://data-api.binance.vision/api/v3/klines",{"symbol":bp,"interval":"1d","limit":10},get=get,now=now)
    observed=now()
    rows=parse_bars(data,provider,asset,observed)
    return rows,store.save("DAILY_EUR:"+asset,provider,rows,observed)

def compare_bars(a,b):
    if [r["session"] for r in a]!=[r["session"] for r in b]:raise ProbeError("SESSION_MISMATCH")
    errors=[abs(x["close"]/y["close"]-1) for x,y in zip(a,b)]
    return {"sessions":len(errors),"within_1_percent":sum(e<=.01 for e in errors),
            "max_difference_bps":round(max(errors)*10000,4),
            "state":"VENUE_COMPARISON_ONLY"}

def run(store,*,get=transport,now=clock,pause=None):
    import time
    pause=pause or time.sleep
    report={"state":"EXECUTION_BLOCKED","market":{},"daily":{}}
    markets={}
    for p in ("CoinGecko","CoinPaprika"):
        try:
            rows,key=market(store,p,get=get,now=now)
            markets[p]=rows
            report["market"][p]={"state":"SHADOW_FRESH","count":len(rows),"sha256":key}
        except ProbeError as e:report["market"][p]={"state":str(e)}
        except (ValueError,TypeError,KeyError,AttributeError):report["market"][p]={"state":"INVALID_SCHEMA"}
    if len(markets)==2:
        a={r["asset_id"]:r for r in markets["CoinGecko"] if r["identity_state"]=="EXPLICIT_CANDIDATE_CROSSWALK"}
        b={r["asset_id"]:r for r in markets["CoinPaprika"] if r["identity_state"]=="EXPLICIT_CANDIDATE_CROSSWALK"}
        common=set(a)&set(b)
        comparable=[s for s in common if abs((timestamp(a[s]["time"])-timestamp(b[s]["time"])).total_seconds())<=300]
        report["market_comparison"]={"mapped_overlap":len(common),"time_comparable":len(comparable),
          "within_1_percent":sum(abs(a[s]["price"]/b[s]["price"]-1)<=.01 for s in comparable),
          "state":"AGGREGATE_COMPARISON_ONLY"}
    for i,asset in enumerate(PAIRS):
        if i:pause(2.1)
        result={};report["daily"][asset]=result;both={}
        for p in ("Kraken","Binance"):
            try:
                rows,key=bars(store,p,asset,get=get,now=now)
                both[p]=rows;result[p]={"state":"COMPLETED_UTC_BARS","count":len(rows),"sha256":key}
            except ProbeError as e:result[p]={"state":str(e)}
            except (ValueError,TypeError,KeyError,AttributeError,IndexError):result[p]={"state":"INVALID_SCHEMA"}
        if len(both)==2:result["comparison"]=compare_bars(both["Kraken"],both["Binance"])
    report["market_read_state"]=store.latest_market(now())["state"]
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,type=Path)
    parser.add_argument("--mode",choices=("probe","market","read"),default="probe")
    parser.add_argument("--export",type=Path,help="Private local JSON only; verify data rights first")
    args=parser.parse_args();store=CryptoStore(args.db)
    if args.mode=="probe":result=run(store)
    elif args.mode=="read":result={"state":store.latest_market(clock())["state"]}
    else:
        result={"state":"EXECUTION_BLOCKED","market":{}}
        for p in ("CoinGecko","CoinPaprika"):
            try:
                rows,key=market(store,p)
                result["market"][p]={"state":"SHADOW_FRESH","count":len(rows),"sha256":key}
                break
            except ProbeError as e:result["market"][p]={"state":str(e)}
            except (ValueError,TypeError,KeyError,AttributeError):result["market"][p]={"state":"INVALID_SCHEMA"}
    if args.export:
        # Atomic replacement, owner-only permission, no upload.
        tmp=args.export.with_name(args.export.name+".tmp")
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as stream:stream.write(encode(store.latest_market(clock())))
        os.replace(tmp,args.export)
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=="__main__":main()
