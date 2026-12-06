"""Italian government bonds: explicit-input scenarios and official document discovery.

No order endpoints or automatic secondary market scraping.
"""
import argparse
import calendar
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from html.parser import HTMLParser
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
import zipfile
from .provider_probe import NoRedirect
from .store import Store, encode, utc

ROOT="https://www.bancaditalia.it/compiti/operazioni-mef/"
PAGES={"circulation":ROOT+"titoli-circolazione/","results":ROOT+"risultati-aste/",
       "announcements":ROOT+"annunci-operazioni/"}
D=Decimal
CENT=D("0.01")
def money(x): return x.quantize(CENT,rounding=ROUND_HALF_UP)
def dec(x):
    if isinstance(x,bool):raise ValueError("Invalid number")
    try:v=D(str(x))
    except InvalidOperation:raise ValueError("Invalid number") from None
    if not v.is_finite():raise ValueError("Invalid number")
    return v
def iso(x):
    d=date.fromisoformat(x)
    if d.isoformat()!=x:raise ValueError("Expected YYYY-MM-DD")
    return d

def isin_valid(isin):
    if not isinstance(isin,str) or not re.fullmatch(r"IT[0-9A-Z]{9}[0-9]",isin):return False
    digits="".join(str(ord(c)-55) if c.isalpha() else c for c in isin)
    total=0
    for i,c in enumerate(reversed(digits)):
        v=int(c)*(2 if i%2 else 1);total+=v//10+v%10
    return total%10==0

def shift_month(anchor,offset,eom=False):
    year,month=divmod(anchor.year*12+anchor.month-1+offset,12)
    last=calendar.monthrange(year,month+1)[1]
    return date(year,month+1,last if eom else min(anchor.day,last))

def schedule(settle,maturity,frequency,eom=False):
    if frequency==0:return [maturity],D(0)
    if frequency!=2:raise ValueError("Only regular semiannual BTP supported")
    if eom and maturity.day!=calendar.monthrange(maturity.year,maturity.month)[1]:
        raise ValueError("Maturity is not end of month")
    dates=[maturity]; n=1
    while True:
        previous=shift_month(maturity,-6*n,eom)
        if previous<=settle:break
        dates.append(previous);n+=1
    dates.reverse()
    fraction=D((settle-previous).days)/D((dates[0]-previous).days)
    return dates,fraction

def xirr(outlay,flows,settle):
    if outlay<=0 or not flows or any(v<0 or t<=settle for t,v in flows):raise ValueError("Invalid cashflows")
    if not any(v>0 for _,v in flows):raise ValueError("No positive payments")
    # Solve log(1+y), safe bracket for supported retail bond scenarios.
    def balance(x):
        return sum(float(v)*math.exp(max(-745,min(700,-x*((t-settle).days/365)))) for t,v in flows)-float(outlay)
    lo,hi=-20.,20.
    if balance(lo)<0 or balance(hi)>0:raise ValueError("Yield outside supported range")
    for _ in range(120):
        mid=(lo+hi)/2
        if balance(mid)>0:lo=mid
        else:hi=mid
    return math.expm1((lo+hi)/2)

def simulate(raw):
    kind=raw["kind"];isin=raw["isin"]
    if kind not in ("BOT","BTP") or not isin_valid(isin):raise ValueError("Unsupported kind or invalid Italian ISIN")
    settle,maturity=iso(raw["settlement"]),iso(raw["maturity"])
    if not 0<(maturity-settle).days<=80*366:raise ValueError("Invalid maturity")
    n,p,c,fee=[dec(raw.get(k,0)) for k in ("nominal","price","coupon_pct","fee")]
    if not 0<n<=D("100000000") or n%1000 or not 0<p<=200 or not 0<=c<=20 or not 0<=fee<n:
        raise ValueError("Unsupported input range or lot")
    if kind=="BOT" and (c or (maturity-settle).days>366):raise ValueError("BOT must be zero-coupon, residual maturity <=366 days")
    if kind=="BTP" and c<=0:raise ValueError("Positive fixed coupon required")
    eom=raw.get("end_of_month",False)
    if not isinstance(eom,bool):raise ValueError("Invalid EOM setting")
    dates,fraction=schedule(settle,maturity,0 if kind=="BOT" else 2,eom)
    clean=money(n*p/100); coupon=money(n*c/200) if kind=="BTP" else D(0)
    accr=money(n*c/200*fraction)
    if "gross_accrued_per100" in raw:
        accr=money(n*dec(raw["gross_accrued_per100"])/100)
    if not 0<=accr<=coupon or kind=="BOT" and accr:raise ValueError("Invalid accrued amount")
    # Net is an explicitly labeled simplified estimate, or actual broker-provided tax inputs.
    tax=D("0.125"); coupon_tax=money(coupon*tax)
    tax_redemption=money(max(D(0),n-clean)*tax)
    actual=raw.get("actual_tax")
    # Optional exact known tax on purchase, coupon and redemption; no inference.
    if actual is not None:
        if set(actual)!={"purchase","coupon","redemption"}:raise ValueError("Incomplete tax breakdown")
        purchase_tax,coupon_tax,tax_redemption=(money(dec(actual[k])) for k in ("purchase","coupon","redemption"))
        tax_basis="USER_SUPPLIED_TAX_CASHFLOWS"
    else:
        purchase_tax=D(0)
        tax_basis="SIMPLIFIED_12_5_PERCENT_NOT_FISCAL_CERTIFIED"
    if not 0<=coupon_tax<=coupon or not 0<=tax_redemption<=n or not 0<=purchase_tax<=n:
        raise ValueError("Invalid tax amount")
    net_accr=accr
    if "net_accrued_per100" in raw:
        if actual is None:raise ValueError("Net accrued override requires explicit tax cashflows")
        net_accr=money(n*dec(raw["net_accrued_per100"])/100)
        if not 0<=net_accr<=accr:raise ValueError("Invalid net accrued")
    gross_out=clean+accr+fee;net_out=clean+net_accr+fee+purchase_tax
    gross=[];net=[];payments=[]
    for day in dates:
        face=n if day==maturity else D(0)
        ntax=tax_redemption if day==maturity else D(0)
        g=coupon+face; v=coupon-coupon_tax+face-ntax
        gross.append((day,g));net.append((day,v))
        payments.append({"date":day.isoformat(),"coupon_gross":str(money(coupon)),
            "coupon_net":str(money(coupon-coupon_tax)),"principal_gross":str(money(face)),
            "principal_net":str(money(face-ntax)),"gross":str(money(g)),"net":str(money(v))})
    yg=xirr(gross_out,gross,settle);yn=xirr(net_out,net,settle)
    pv=[(float(v)/(1+yg)**((t-settle).days/365),(t-settle).days/365) for t,v in gross]
    duration=sum(v*t for v,t in pv)/sum(v for v,t in pv)/(1+yg)
    reinvest=dec(raw.get("reinvest_pct",0))
    if not 0<=reinvest<=20:raise ValueError("Invalid reinvestment rate")
    final=money(sum(D(str(float(v)*(1+float(reinvest)/100)**((maturity-t).days/365))) for t,v in net))
    result={"schema_version":1,"state":"SCENARIO_ONLY","isin":isin,"kind":kind,
            "settlement":settle.isoformat(),"maturity":maturity.isoformat(),
            "tax_basis":tax_basis,"gross_outlay":str(money(gross_out)),
            "net_outlay":str(money(net_out)),"clean_amount":str(clean),
            "gross_accrued":str(accr),"net_accrued":str(net_accr),"fee":str(money(fee)),
            "gross_xirr_pct":round(yg*100,8),"net_xirr_pct":round(yn*100,8),
            "modified_duration_act365_scenario":round(duration,8),
            "net_final_with_reinvestment":str(final),"net_profit_with_reinvestment":str(final-net_out),
            "cashflows":payments,"excluded":["bollo","minusvalenze","fiscalita_specifica_scarto_emissione_non_fornita",
            "adjustment_business_days","irregular_first_last_coupon","reinvestment_uncertainty"]}
    if kind=="BOT":
        result["gross_simple_act360_pct"]=round(float((n-gross_out)/gross_out*360/D((maturity-settle).days)*100),8)
    return result

def validate_quote(raw,asof):
    if raw["kind"] not in ("BOT","BTP") or not isin_valid(raw["isin"]):raise ValueError("Invalid instrument")
    if raw["currency"]!="EUR" or raw["basis"] not in ("MOT_REFERENCE","BROKER_MANUAL_CLEAN","BOT_TEL_QUEL"):
        raise ValueError("Unsupported price basis")
    if raw["kind"]=="BTP" and raw["basis"]=="BOT_TEL_QUEL":raise ValueError("Price basis mismatch")
    if raw["kind"]=="BOT" and raw["basis"]=="BROKER_MANUAL_CLEAN":raise ValueError("Use BOT_TEL_QUEL or MOT_REFERENCE")
    session=iso(raw["session"])
    if not 0<dec(raw["price"])<=200 or session>asof:raise ValueError("Invalid or future quote")
    if not isinstance(raw.get("source"),str) or not raw["source"].strip():raise ValueError("Missing quote provenance")
    return dict(raw,state="REFERENCE_ONLY" if session==asof else "OLDER_REFERENCE_NOT_CURRENT",
                execution_state="EXECUTION_BLOCKED")

class Anchors(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.href=None;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":self.href=dict(attrs).get("href");self.parts=[]
    def handle_data(self,data):
        if self.href:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="a" and self.href:
            self.links.append((self.href," ".join(" ".join(self.parts).split())))
            self.href=None;self.parts=[]

def official_url(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname=="www.bancaditalia.it" and not u.username and not u.password and u.port in (None,443) and u.path.startswith("/compiti/operazioni-mef/") and not u.fragment

def discover(html,page):
    if page not in PAGES:raise ValueError("Invalid page")
    parser=Anchors();parser.feed(html)
    results={}
    for href,label in parser.links:
        url=urljoin(PAGES[page],href)
        if not official_url(url):continue
        dates=re.findall(r"(?<!\d)(\d{2})\.(\d{2})\.(\d{4})(?!\d)",label)
        if len(dates)!=1:continue
        d,m,y=dates[0];day=iso(y+"-"+m+"-"+d).isoformat()
        low=label.lower()
        if page=="circulation" and "titoli di stato in circolazione al" in low and urlsplit(url).path.lower().endswith(".zip"):
            kind="CIRCULATION_ARCHIVE"
        elif page=="results" and "aste dell'anno corrente al" in low and urlsplit(url).path.lower().endswith(".zip"):
            kind="AUCTION_RESULTS_ARCHIVE"
        elif page=="announcements" and "annuncio" in low and urlsplit(url).path.lower().endswith(".pdf"):
            kind="REPURCHASE_NOTICE" if "riacquisto" in low or "acquisto" in low else "ISSUANCE_NOTICE" if "emissione" in low else "OTHER_NOTICE"
        else:continue
        results[url]={"kind":kind,"publication_date":day,"source_url":url}
    return sorted(results.values(),key=lambda x:(x["publication_date"],x["source_url"]),reverse=True)

def get(url,limit):
    if not official_url(url):raise ValueError("Unapproved source URL")
    try:
        req=Request(url,headers={"User-Agent":"Atlas Bond research/1.0","Accept":"*/*"})
        with build_opener(NoRedirect()).open(req,timeout=20) as response:
            data=response.read(limit+1)
        if len(data)>limit:raise ValueError("SOURCE_SIZE_LIMIT")
        return data
    except HTTPError as exc:raise ValueError("HTTP_"+str(exc.code)) from None
    except (URLError,TimeoutError,OSError):raise ValueError("TRANSPORT_ERROR") from None

def archive_inventory(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=[x for x in z.infolist() if not x.is_dir()]
        if not files or len(files)>30 or sum(x.file_size for x in files)>50_000_000:raise ValueError("Archive limit")
        if any(x.flag_bits&1 for x in files):raise ValueError("Encrypted archive")
        return {"sha256":sha256(raw).hexdigest(),"members":[{"name":Path(x.filename).name,"bytes":x.file_size} for x in files]}

class BondStore:
    def __init__(self,path):
        self.store=Store(path)
        with self.store.transaction() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS bond_snapshots(
                digest TEXT PRIMARY KEY REFERENCES objects(digest),kind TEXT NOT NULL, observed_at TEXT NOT NULL)""")
    def save(self,kind,data):
        payload={"schema_version":1,"state":"EXECUTION_BLOCKED","kind":kind,"data":data}
        with self.store.transaction() as con:
            key=self.store._put(con,encode(payload))
            con.execute("INSERT OR IGNORE INTO bond_snapshots VALUES(?,?,?)",
                (key,kind,utc(datetime.now(timezone.utc).isoformat())))
        return key

def probe(store,fetch=get):
    report={"state":"EXECUTION_BLOCKED","sources":{}}
    for page,url in PAGES.items():
        try:
            html=fetch(url,3_000_000)
            docs=discover(html.decode("utf-8"),page)
            if not docs:raise ValueError("NO_DOCUMENT_LINKS")
            latest=docs[0]
            r={"status":"LINKS_FOUND","count":len(docs),"latest":latest}
            if page!="announcements":
                r["archive"]=archive_inventory(fetch(latest["source_url"],5_000_000))
            else:
                r["issuance_notices"]=sum(x["kind"]=="ISSUANCE_NOTICE" for x in docs)
                r["repurchase_notices"]=sum(x["kind"]=="REPURCHASE_NOTICE" for x in docs)
            r["snapshot_sha256"]=store.save("SOURCE_INDEX:"+page,docs)
            report["sources"][page]=r
        except (ValueError,UnicodeError,zipfile.BadZipFile) as exc:
            report["sources"][page]={"status":"SOURCE_UNAVAILABLE_OR_SCHEMA_CHANGED","error_type":type(exc).__name__}
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,type=Path)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("probe")
    s=sub.add_parser("simulate");s.add_argument("input",type=Path)
    q=sub.add_parser("quote");q.add_argument("input",type=Path);q.add_argument("--asof",required=True,type=iso)
    args=parser.parse_args();store=BondStore(args.db)
    if args.command=="probe":result=probe(store)
    else:
        raw=json.loads(args.input.read_text())
        result=simulate(raw) if args.command=="simulate" else validate_quote(raw,args.asof)
        result["snapshot_sha256"]=store.save(args.command,result)
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=="__main__":main()
