"""Import the reviewed Banca d'Italia XLS schemas into a private shadow database."""
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from .bonds import PAGES, get, discover, archive_inventory, isin_valid, dec, BondStore

CATALOG_HEADERS={0:"isin",1:"descrizione",2:"tipo titolo",3:"data emissione",4:"data scadenza",
                 5:"tasso fisso (f)/ variabile (v)",6:"importo in circolazione",7:"cedola per il semestre corrente"}
AUCTION_HEADERS={0:"data asta",1:"data regolamento",2:"isin",3:"numero tranche",
                 4:"ordinaria (o) / supplementare (s)",5:"descrizione",6:"data scadenza",
                 7:"coefficiente di indicizzazione",8:"tipo titolo",14:"prezzo aggiudicazione",
                 15:"rendimento aggiudicazione (bot)",16:"rendimento aggiudicazione (altri titoli)",
                 17:"numero operatori partecipanti"}
def text(x):
    return " ".join(str(x).strip().lower().split())
def as_date(x,datemode):
    if isinstance(x,(int,float)) and not isinstance(x,bool):
        if float(x).is_integer() and 19000101<=x<=21991231:
            x=str(int(x))
        elif 1<=x<=110000:
            import xlrd
            return xlrd.xldate_as_datetime(x,datemode).date().isoformat()
        else:raise ValueError("Invalid source date")
    x=str(x).strip()
    for fmt in ("%d/%m/%Y","%d.%m.%Y","%Y-%m-%d","%d/%m/%y","%d.%m.%y","%d-%m-%Y","%d-%m-%y","%Y/%m/%d","%Y%m%d","%Y-%m-%d %H:%M:%S","%d/%m/%Y %H:%M:%S"):
        try:
            d=datetime.strptime(x,fmt).date()
            if 1900<=d.year<=2199:return d.isoformat()
        except ValueError:pass
    raise ValueError("Invalid source date")
def num(x,nullable=False):
    if nullable and (x is None or str(x).strip() in ("","-","--","n.d.","N.D.","n.a.")):return None
    if isinstance(x,str):
        x=x.strip().replace("\u00a0"," ").replace("\u202f"," ")
        # Explicit Italian numeric grouping, never guess a coupon's annual units.
        if x.endswith("%"): x=x[:-1].strip()
        if re.fullmatch(r"[+-]?\d{1,3}(?:[ .]\d{3})+(?:,\d+)?",x):
            x=x.replace(" ","").replace(".","").replace(",",".")
        elif re.fullmatch(r"[+-]?\d+,\d+",x):
            x=x.replace(",",".")
    return str(dec(x))
def read_sheet(raw,source):
    import xlrd
    archive_inventory(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=[i for i in z.infolist() if i.filename.lower().endswith(".xls")]
        if len(members)!=1:raise ValueError("Expected one reviewed XLS")
        book=xlrd.open_workbook(file_contents=z.read(members[0]),on_demand=True)
        if book.nsheets!=1:raise ValueError("Unexpected workbook sheet count")
        sheet=book.sheet_by_index(0)
        expected="Titoli di Stato in circolazione" if source=="circulation" else "Aste dell'anno corrente"
        if sheet.name!=expected:raise ValueError("Unexpected sheet")
        heads=CATALOG_HEADERS if source=="circulation" else AUCTION_HEADERS
        if any(text(sheet.cell_value(1,i))!=v for i,v in heads.items()):raise ValueError("Header drift")
        return [sheet.row_values(i) for i in range(2 if source=="circulation" else 3,sheet.nrows)],book.datemode

def kind_of(value,description):
    v=text(value); d=text(description)
    # Strictly exclude variable/step-up/indexed/future/value/italia/inflation issues.
    if v=="bot":return "BOT"
    if v in ("btp","btp short term") and not any(x in d for x in ("italia","valore","futura","€i"," indicizz"," step","più","plus","green")):
        return "BTP"
    return None

def annual_coupon(description,semester):
    m=re.fullmatch(r"BTP\s+(\d+(?:[,.]\d+)?)%\s+\d{1,2}\.\d{1,2}\.\d{4}\s*-\s*\d{1,2}\.\d{1,2}\.\d{4}",description.strip(),re.I)
    if not m or semester is None:return None
    annual=dec(m.group(1).replace(",","."))
    return str(annual) if 0<annual<=20 and annual==2*dec(semester) else None

def catalog(rows,datemode,published):
    seen=set();out=[];types=Counter();skips=Counter()
    for r in rows:
        ident=str(r[0]).strip().upper()
        if not re.fullmatch(r"[A-Z]{2}[0-9A-Z]{9}[0-9]",ident):
            skips["non_instrument_row"]+=1;continue
        types[text(r[2])]+=1
        if not isin_valid(ident):
            skips["not_valid_italian_isin"]+=1;continue
        kind=kind_of(r[2],r[1])
        if kind is None or kind=="BTP" and text(r[5])!="f":
            skips["outside_supported_scope"]+=1;continue
        try:issue,maturity=as_date(r[3],datemode),as_date(r[4],datemode)
        except ValueError:
            skips["invalid_source_date"]+=1;continue
        if not issue<=published<maturity:
            skips["not_outstanding_at_source_date"]+=1;continue
        if ident in seen:raise ValueError("Duplicate catalog ISIN")
        seen.add(ident)
        try:
            amount=num(r[6]);coupon="0" if kind=="BOT" and text(r[7])=="zero coupon" else num(r[7],nullable=True)
            if kind=="BOT" and coupon is not None and Decimal(coupon)!=0:raise ValueError("Unexpected BOT coupon")
            if Decimal(amount)<=0:raise ValueError("Nonpositive circulating amount")
        except ValueError:
            skips["invalid_source_number"]+=1;continue
        annual=annual_coupon(str(r[1]),coupon) if kind=="BTP" else "0"
        out.append({"isin":ident,"kind":kind,"description":str(r[1]),"issue_date":issue,"maturity":maturity,
                    "source_type":str(r[2]),"source_fixed_variable":str(r[5]),
                    "outstanding_source_value":amount,"current_semester_coupon_source_value":coupon,
                    "coupon_annual_pct":annual,
                    "status":("ANNUAL_COUPON_CROSSCHECKED" if annual is not None else "TERMS_REQUIRE_VERIFICATION") if kind=="BTP" else "ZERO_COUPON_CATALOG_ONLY"})
    if not out:raise ValueError("No supported catalog rows")
    return out,{"types":dict(types),"skips":dict(skips),"supported_counts":dict(Counter(r["kind"] for r in out)),"annual_coupon_crosschecked":sum(r["kind"]=="BTP" and r["coupon_annual_pct"] is not None for r in out)}

def auctions(rows,datemode,published):
    out=[];skips=Counter();types=Counter();seen=set()
    for r in rows:
        ident=str(r[2]).strip().upper()
        if not re.fullmatch(r"[A-Z]{2}[0-9A-Z]{9}[0-9]",ident):
            skips["non_instrument_row"]+=1;continue
        types[text(r[8])]+=1
        kind=kind_of(r[8],r[5])
        if not isin_valid(ident) or kind is None:
            skips["outside_supported_scope"]+=1;continue
        try:auction,settlement,maturity=(as_date(r[i],datemode) for i in (0,1,6))
        except ValueError:
            skips["invalid_source_date"]+=1;continue
        if not auction<=published or not auction<=settlement<maturity:
            skips["invalid_date_or_not_yet_held"]+=1;continue
        tranche=str(r[3]).strip();category=str(r[4]).strip().upper()
        if category not in ("O","S"):skips["unrecognized_auction_category"]+=1;continue
        key=(ident,auction,tranche,category)
        if key in seen:raise ValueError("Duplicate auction key")
        seen.add(key)
        price=num(r[14],nullable=True);yield_=num(r[15 if kind=="BOT" else 16],nullable=True)
        if price is None and yield_ is None:
            skips["no_award_price_or_yield"]+=1;continue
        if price is not None and not 0<Decimal(price)<=200:raise ValueError("Invalid auction price")
        out.append({"isin":ident,"kind":kind,"auction_date":auction,"settlement":settlement,
                    "maturity":maturity,"tranche":tranche,"category":category,"description":str(r[5]),
                    "auction_price_source_value":price,"auction_yield_source_value":yield_,
                    "yield_convention":"SOURCE_BOT" if kind=="BOT" else "SOURCE_OTHER",
                    "basis":"AUCTION_RESULT_NOT_SECONDARY_QUOTE"})
    if not out:raise ValueError("No supported auction results")
    return out,{"types":dict(types),"skips":dict(skips),"supported_counts":dict(Counter(r["kind"] for r in out))}

def run(store):
    report={"state":"EXECUTION_BLOCKED","sources":{}}
    for source,parser in (("circulation",catalog),("results",auctions)):
        try:
            item=discover(get(PAGES[source],3000000).decode("utf-8"),source)[0]
            raw=get(item["source_url"],5000000)
            rows,mode=read_sheet(raw,source)
            type_index=2 if source=="circulation" else 8
            isin_index=0 if source=="circulation" else 2
            relevant=[r for r in rows if re.fullmatch(r"[A-Z]{2}[0-9A-Z]{9}[0-9]",str(r[isin_index]).strip().upper())]
            date_columns=(3,4) if source=="circulation" else (0,1,6)
            masks=Counter(type(r[i]).__name__+":"+re.sub(r"[0-9]","#",str(r[i]).strip())[:40] for r in relevant for i in date_columns)
            report["sources"][source]={"source_rows":len(relevant),"source_type_counts":dict(Counter(text(r[type_index]) for r in relevant)),"date_format_counts":dict(masks)}
            if source=="circulation":
                report["sources"][source]["number_format_counts"]={
                    str(i):dict(Counter(type(r[i]).__name__+":"+re.sub(r"[0-9]","#",str(r[i]).strip())[:40] for r in relevant))
                    for i in (6,7)}
            data,stats=parser(rows,mode,item["publication_date"])
            # Private local database only; source values never printed or uploaded.
            key=store.save("OFFICIAL_"+source.upper(),{"source":item,"archive_sha256":archive_inventory(raw)["sha256"],"rows":data})
            report["sources"][source].update({"status":"IMPORTED_SHADOW","count":len(data),"snapshot_sha256":key,
                                       "publication_date":item["publication_date"],**stats})
        except (ValueError,IndexError,KeyError,TypeError,zipfile.BadZipFile) as exc:
            report["sources"].setdefault(source,{}).update(status="IMPORT_BLOCKED",error_type=type(exc).__name__,
                reason=str(exc) if str(exc) in ("No supported catalog rows","No supported auction results","Header drift","Invalid source date","Invalid number","Nonpositive circulating amount","Duplicate catalog ISIN","Duplicate auction key","Invalid auction price","Unexpected sheet","Unexpected workbook sheet count") else "UNCLASSIFIED_PARSE_ERROR")
    return report
if __name__=="__main__":
    print(json.dumps(run(BondStore(Path(sys.argv[1]))),sort_keys=True,indent=2))
