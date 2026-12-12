"""Euronext delayed CSV import contract; do not guess undocumented endpoints.

An official user-downloaded file and explicitly verified header mapping are required.
This is a trades file, not an order book, reference price, or official closing price.
"""
import csv, io, json, argparse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import Counter
import zipfile
from .bonds import isin_valid,dec,BondStore
from .store import digest,utc
from .provider_probe import NoRedirect
from urllib.request import Request, build_opener
from urllib.error import HTTPError,URLError
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

PAGE="https://marketdata.euronext.com/data-reporting-service/trades-file"
class Page(HTMLParser):
    def __init__(self):super().__init__();self.forms=[];self.scripts=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="form":self.forms.append({"method":a.get("method","get"),"action":a.get("action","")})
        if tag=="script" and a.get("src"):self.scripts.append(a["src"])
def probe():
    try:
        with build_opener(NoRedirect()).open(Request(PAGE,headers={"User-Agent":"Atlas Bond research/1.0"}),timeout=15) as r:
            raw=r.read(3_000_001)
        if len(raw)>3_000_000:raise ValueError("PAYLOAD_LIMIT")
        p=Page();p.feed(raw.decode("utf-8"))
        # No invocation of unreviewed download endpoints.
        return {"state":"PAGE_REACHED_DOWNLOAD_UNVERIFIED","page":PAGE,"forms":len(p.forms),
                "script_count":len(p.scripts),"same_origin_scripts":[urlsplit(urljoin(PAGE,s)).path for s in p.scripts if urlsplit(urljoin(PAGE,s)).hostname=="marketdata.euronext.com"][:20]}
    except (HTTPError,URLError,TimeoutError,OSError,ValueError) as e:
        return {"state":"PAGE_UNAVAILABLE","error_type":type(e).__name__}

def download(window="SINCE_PREVIOUS_TRADING_DAY"):
    # Exact URL observed in public downloadFile() UI.
    if window not in ("PREVIOUS_TRADING_DAY","SINCE_PREVIOUS_TRADING_DAY","CURRENT_TRADING_DAY"):
        raise ValueError("Unsupported window")
    url=PAGE+"/download/FIXED_INCOME/"+window+"/MIL"
    try:
        req=Request(url,headers={"User-Agent":"Atlas Bond research/1.0","Accept":"application/zip,text/csv,application/octet-stream"})
        with build_opener(NoRedirect()).open(req,timeout=25) as r:
            raw=r.read(20_000_001)
            mime=r.headers.get_content_type()
        if len(raw)>20_000_000:raise ValueError("PAYLOAD_LIMIT")
        if not raw or mime in ("text/html","application/json"):raise ValueError("NO_CSV_RESPONSE")
        return raw,mime
    except HTTPError as e:raise ValueError("HTTP_"+str(e.code)) from None
    except (URLError,TimeoutError,OSError):raise ValueError("TRANSPORT_ERROR") from None

def download_probe():
    try:
        raw,mime=download()
        data=unpack(raw)
        text=data.decode("utf-8-sig")
        delimiter=csv.Sniffer().sniff(text[:16384],delimiters=";,|\t").delimiter
        reader=csv.reader(io.StringIO(text),delimiter=delimiter)
        header=next(reader)
        if len(header)<5 or len(header)>100 or any(len(h)>160 for h in header):raise ValueError("UNEXPECTED_HEADER")
        count=0; isins=set(); samples={}
        for row in reader:
            if len(row)!=len(header):continue
            count+=1
            for i,v in enumerate(row):
                if isin_valid(v.strip()):isins.add(v.strip());samples.setdefault("isin_column",header[i])
        return {"state":"FILE_SCHEMA_OBSERVED","mime":mime,"sha256":digest(raw),"delimiter":delimiter,"columns":header,"rows":count,"italian_isins":len(isins),**samples}
    except (ValueError,UnicodeError,zipfile.BadZipFile,csv.Error,StopIteration) as e:
        return {"state":"DOWNLOAD_UNVERIFIED","reason":str(e) if str(e) in ("NO_CSV_RESPONSE","PAYLOAD_LIMIT","TRANSPORT_ERROR","UNEXPECTED_HEADER") or str(e).startswith("HTTP_") else type(e).__name__}

def unpack(raw):
    if len(raw)>20_000_000:raise ValueError("Input size limit")
    if not raw.startswith(b"PK"):return raw
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=[i for i in z.infolist() if not i.is_dir()]
        if len(members)!=1 or not members[0].filename.lower().endswith(".csv") or members[0].file_size>50_000_000:
            raise ValueError("Unexpected archive")
        return z.read(members[0])

def normalize(raw,config,asof):
    if asof.utcoffset() is None:raise ValueError("Timezone required")
    asof=asof.astimezone(timezone.utc)
    if config.get("mapping_state")!="REVIEWED_SOURCE_SCHEMA":raise ValueError("Unreviewed source schema")
    cols=config["columns"];needed={"isin","price","currency","timestamp","venue","trade_id","price_notation"}
    if set(cols)!=needed or len(set(cols.values()))!=len(cols):raise ValueError("Invalid mapping")
    if not config.get("allowed_venues") or not config.get("percent_notation_values"):raise ValueError("Explicit venue and notation required")
    data=unpack(raw); reader=csv.DictReader(io.StringIO(data.decode("utf-8-sig")),delimiter=config["delimiter"])
    if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or not set(cols.values())<=set(reader.fieldnames):
        raise ValueError("Header drift")
    last={};seen={};conflict=set();skips=Counter()
    for r in reader:
        v={k:r[col] for k,col in cols.items()}
        ident=v["isin"]
        if not isin_valid(ident) or v["currency"]!="EUR" or v["venue"] not in config["allowed_venues"] or v["price_notation"] not in config["percent_notation_values"]:
            skips["not_supported_listing_or_notation"]+=1;continue
        t=datetime.fromisoformat(v["timestamp"].replace("Z","+00:00"))
        if t.utcoffset() is None:raise ValueError("Missing UTC timestamp")
        t=t.astimezone(timezone.utc)
        if t>asof or not v["trade_id"]:raise ValueError("Invalid trade timestamp or ID")
        # No claim of live freshness; delayed publication is different from trade time.
        if asof-t>timedelta(days=7):skips["old_trade"]+=1;continue
        p=dec(v["price"])
        if not 0<p<=200:raise ValueError("Invalid percentage price")
        key=(v["venue"],v["trade_id"])
        record={"isin":ident,"price":str(p),"trade_at":utc(t.isoformat()),"venue":v["venue"],
                "currency":"EUR","basis":"DELAYED_LAST_TRADE_UNQUALIFIED","state":"REFERENCE_ONLY"}
        if key in seen and seen[key]!=record:
            conflict.update((ident,seen[key]["isin"]))
        seen[key]=record
        old=last.get(ident)
        if old is None or record["trade_at"]>old["trade_at"]:last[ident]=record
        elif record["trade_at"]==old["trade_at"] and record["price"]!=old["price"]:conflict.add(ident)
    for ident in conflict:last.pop(ident,None)
    return {"state":"EXECUTION_BLOCKED","source":PAGE,"source_sha256":digest(raw),
            "records":list(last.values()),"skips":dict(skips),"conflicting_isins":len(conflict),
            "warning":"Post-trade indicative only; cancellations, amendments, terms and price basis require source qualification"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",type=Path,required=True)
    p.add_argument("--csv",type=Path);p.add_argument("--mapping",type=Path);p.add_argument("--asof")
    a=p.parse_args();s=BondStore(a.db)
    if a.csv:
        if not a.mapping or not a.asof:raise ValueError("Explicit mapping and observation time required")
        r=normalize(a.csv.read_bytes(),json.loads(a.mapping.read_text()),datetime.fromisoformat(a.asof))
        key=s.save("EURONEXT_DELAYED_PRIVATE",r)
        print(json.dumps({"state":r["state"],"records":len(r["records"]),"skips":r["skips"],"snapshot_sha256":key}))
    else:print(json.dumps(probe(),indent=2))
if __name__=="__main__":main()
