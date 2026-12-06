"""Observed public Euronext Milan post-trade schema: diagnostic only."""
import csv,io,json,re
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys
from .bond_feed import download,unpack
from .bonds import BondStore,dec,isin_valid
from .store import digest,utc

HEADER="TradingDateTime,PublicationDateTime,MifidInstrumentID,MifidPrice,MifidQuantity,MifidPriceNotation,MifidCurrency,MifidQtyInMeasurementUnitNotation,MifidQuantityMeasurementUnit,MifidNotionalAmount,NotionalCurrency,MifidClearingFlag,MmtPostTradeDeferral,NumberOfTransactions,MmtMarketMechanism,MmtNegotiationIndicator,MmtModificationIndicator,MmtBenchMarkIndicator,MmtContributionToPrice,MmtAlgorithmicIndicator,MmtPublicationMode,Venue,ThirdCountryTradingVenueExecution,TradeUniqueIdentifier,MissingPrice,MmtContingentTransactionIndicator,VenueOfPublication".split(",")
def stamp(s):
    s=s.strip()
    # ISO-8601 and compact calendar dates. Reject ambiguous locale date formats.
    if re.fullmatch(r"\d{8}-\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z?",s):
        s=s[:4]+"-"+s[4:6]+"-"+s[6:8]+"T"+s[9:]
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    # Euronext explicitly states file timestamps are UTC; preserve source assumption.
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)

def parse(raw,catalog,asof,expected):
    if asof.utcoffset() is None:raise ValueError("Timezone required")
    text=io.StringIO(unpack(raw).decode("utf-8-sig"))
    preamble=text.readline()
    if "Euronext" not in preamble or "Terms" not in preamble:raise ValueError("Preamble drift")
    reader=csv.DictReader(text)
    if reader.fieldnames!=HEADER:raise ValueError("Header drift")
    candidates={x["isin"]:x for x in catalog}
    seen={};blocked=set();latest_ties=set();last={};stats=Counter();formats=Counter();flags={k:Counter() for k in ("Venue","MifidPriceNotation","MifidCurrency","NotionalCurrency","MmtModificationIndicator","MmtNegotiationIndicator","MissingPrice","MmtContributionToPrice","MmtContingentTransactionIndicator")}
    for row in reader:
        stats["rows"]+=1
        if None in row or any(v is None for v in row.values()):raise ValueError("Row width drift")
        s=row["MifidInstrumentID"]
        if s not in candidates:continue
        stats["catalog_rows"]+=1
        for k in flags:flags[k][row[k]]+=1
        if row["Venue"]!="MOTX":stats["other_venue"]+=1;continue
        # Quarantine corrections rather than treating amended trades as new.
        if row["MmtModificationIndicator"] not in ("-",""):
            blocked.add(s);stats["modification_or_unknown"]+=1;continue
        if row["MifidPriceNotation"]!="PERC":stats["not_percent"]+=1;continue
        # In percentage notation currency may be blank, but require corroborated EUR notional.
        if row["MifidCurrency"] not in ("EUR","","-") or row["NotionalCurrency"] not in ("EUR","","-") or "EUR" not in (row["MifidCurrency"],row["NotionalCurrency"]):
            stats["currency_unverified"]+=1;continue
        if any(row[k] not in ("-","") for k in ("MmtNegotiationIndicator","MmtBenchMarkIndicator","MmtContingentTransactionIndicator","MissingPrice")):
            stats["nonordinary_or_missing"]+=1;continue
        if row["NumberOfTransactions"] not in ("1","","-"):
            stats["aggregated_trade"]+=1;continue
        for k in ("TradingDateTime","PublicationDateTime","MifidQuantity","MifidNotionalAmount","MifidPrice"):
            formats[k+":"+re.sub(r"\d","#",row[k])[:60]]+=1
        try:
            t=stamp(row["TradingDateTime"]);pub=stamp(row["PublicationDateTime"])
        except (ValueError,TypeError):
            stats["invalid_timestamp"]+=1;continue
        try:
            if not t<=pub<=asof or asof-pub<timedelta(minutes=15) or t.date().isoformat()!=expected:
                stats["wrong_session_or_publication"]+=1;continue
            p=dec(row["MifidPrice"])
            # Bonds can report nominal in the notional amount rather than quantity.
            quantity=row["MifidQuantity"].strip()
            qty=dec(quantity if quantity not in ("","-") else row["MifidNotionalAmount"])
            if not 0<p<=200 or qty<=0:raise ValueError("Price or quantity")
            key=(s,expected,row["Venue"],row["TradeUniqueIdentifier"])
            if not key[-1] or key[-1]=="-":raise ValueError("Missing id")
            item={"isin":s,"kind":candidates[s]["kind"],"price":str(p),"trade_at":utc(t.isoformat()),
                  "publication_at":utc(pub.isoformat()),"venue":"MOTX","session":expected,
                  "basis":"DELAYED_LAST_TRADE_UNQUALIFIED","currency":"EUR","state":"REFERENCE_ONLY"}
            # Keep genuine conflicting IDs quarantined. Different IDs at the same
            # timestamp are valid distinct trades; only ambiguity at the latest
            # timestamp prevents identifying a unique last price.
            fingerprint=(item,str(qty))
            if key in seen and seen[key]!=fingerprint:
                blocked.add(s);stats["conflicting_trade_id"]+=1
            seen[key]=fingerprint
            if s not in last or item["trade_at"]>last[s]["trade_at"]:
                last[s]=item;latest_ties.discard(s)
            elif item["trade_at"]==last[s]["trade_at"] and dec(item["price"])!=dec(last[s]["price"]):
                latest_ties.add(s);stats["simultaneous_price_difference"]+=1
            stats["accepted_rows"]+=1
        except (ValueError,TypeError,KeyError):stats["invalid_trade"]+=1
    for s in blocked|latest_ties:last.pop(s,None)
    return list(last.values()),{"counts":dict(stats),"flag_counts":{k:dict(v) for k,v in flags.items()},
        "format_counts":dict(formats),"quarantined_isins":len(blocked|latest_ties),"id_or_correction_quarantine":len(blocked),"latest_timestamp_ambiguity":len(latest_ties),"coverage":dict(Counter(r["kind"] for r in last.values())),
        "catalog_size":len(candidates),"source_sha256":digest(raw)}

def run(store,expected,window="PREVIOUS_TRADING_DAY",catalog_key=None):
    with store.store.transaction() as con:
        row=con.execute("SELECT digest FROM bond_snapshots WHERE kind='OFFICIAL_CIRCULATION' AND (? IS NULL OR digest=?) ORDER BY observed_at DESC LIMIT 1",(catalog_key,catalog_key)).fetchone()
    if not row:return {"state":"CATALOG_MISSING"}
    catalog=json.loads(store.store.read(row[0]))["data"]["rows"]
    try:
        raw,mime=download(window)
        records,stats=parse(raw,catalog,datetime.now(timezone.utc),expected)
        key=store.save("EURONEXT_MOT_DIAGNOSTIC",{"records":records,"statistics":stats,"expected_session":expected,"catalog_sha256":row[0]})
        return {"state":"EXECUTION_BLOCKED","feed_state":"DELAYED_TRADES_OBSERVED" if records else "NO_QUALIFIED_ROWS",
                "expected_session":expected,"snapshot_sha256":key,**stats}
    except (ValueError,TypeError,KeyError,UnicodeError,csv.Error) as e:
        return {"state":"EXECUTION_BLOCKED","feed_state":"IMPORT_BLOCKED","error_type":type(e).__name__}
if __name__=="__main__":
    print(json.dumps(run(BondStore(Path(sys.argv[1])),sys.argv[2]),sort_keys=True,indent=2))
