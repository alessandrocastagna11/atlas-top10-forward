"""Connect official bond catalog and observed trades to explicit private scenarios.

No live orders, no inferred executable asks, no publication of source rows.
"""
import argparse,json,os
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from .bonds import BondStore,iso,dec,isin_valid,shift_month,simulate
from .bond_optimizer import optimize,screen,annual_calendar
from .store import utc

def load(store,kind,key):
    with store.store.transaction() as con:
        row=con.execute("SELECT kind,observed_at FROM bond_snapshots WHERE digest=?",(key,)).fetchone()
    if not row or row[0]!=kind:raise ValueError("Snapshot type mismatch")
    payload=json.loads(store.store.read(key))
    if payload["kind"]!=kind or payload["state"]!="EXECUTION_BLOCKED":raise ValueError("Invalid snapshot")
    return payload["data"],row[1]

def join(catalog,feed,settings,observed_at):
    session=iso(settings["quote_session"]);settle=iso(settings["settlement"]);horizon=iso(settings["horizon"])
    if not session<=settle<horizon or (settle-session).days>7:raise ValueError("Invalid scenario dates")
    if feed["expected_session"]!=session.isoformat():raise ValueError("Trade session mismatch")
    published=iso(catalog["source"]["publication_date"])
    if published>session or (session-published).days>45:raise ValueError("Catalog date outside permitted shadow window")
    obs=datetime.fromisoformat(observed_at)
    if obs.utcoffset() is None:raise ValueError("Observation timestamp required")
    quotes={q["isin"]:q for q in feed["records"]}
    if len(quotes)!=len(feed["records"]):raise ValueError("Duplicate feed identity")
    ids={r["isin"] for r in catalog["rows"]}
    if len(ids)!=len(catalog["rows"]) or not set(quotes)<=ids:raise ValueError("Catalog identity mismatch")
    exclusions=Counter();candidates=[]
    for r in catalog["rows"]:
        s=r["isin"];kind=r["kind"]
        if not isin_valid(s) or kind not in ("BOT","BTP"):raise ValueError("Unexpected catalog instrument")
        if not iso(r["issue_date"])<=published:raise ValueError("Invalid issue date")
        maturity=iso(r["maturity"])
        if not settle<maturity<=horizon:exclusions["outside_horizon"]+=1;continue
        q=quotes.get(s)
        if q is None:exclusions["no_unambiguous_trade"]+=1;continue
        if q["kind"]!=kind or q["session"]!=session.isoformat() or q["venue"]!="MOTX" or q["currency"]!="EUR" or q["basis"]!="DELAYED_LAST_TRADE_UNQUALIFIED" or q["state"]!="REFERENCE_ONLY":raise ValueError("Unqualified feed identity")
        trade=datetime.fromisoformat(q["trade_at"]);pub=datetime.fromisoformat(q["publication_at"])
        if trade.utcoffset() is None or pub.utcoffset() is None or not trade<=pub<=obs or trade.date()!=session or (obs-pub).total_seconds()<900:raise ValueError("Trade timestamp mismatch")
        if kind=="BTP":
            if r["status"]!="ANNUAL_COUPON_CROSSCHECKED" or r["coupon_annual_pct"] is None:
                exclusions["coupon_unverified"]+=1;continue
            # Exclude newly issued/near-final bonds whose initial/final schedule may be irregular.
            # Ordinary regular coupons remain a modeled assumption, never a certification.
            if iso(r["issue_date"])>shift_month(settle,-12):
                exclusions["recent_issue_schedule_unverified"]+=1;continue
            if maturity.day not in (1,15):
                exclusions["nonstandard_coupon_day"]+=1;continue
        elif r["status"]!="ZERO_COUPON_CATALOG_ONLY" or r["coupon_annual_pct"]!="0":
            exclusions["bot_terms_unverified"]+=1;continue
        if kind=="BOT" and (maturity-settle).days>366:
            exclusions["bot_maturity_unsupported"]+=1;continue
        candidate={"isin":s,"kind":kind,"maturity":r["maturity"],"coupon_pct":r["coupon_annual_pct"],
          "terms_state":"ASSUMED_REGULAR_SHADOW",
          "quote":dict(q,source="Euronext Milan delayed last trade",assumed_price_convention="CLEAN" if kind=="BTP" else "TEL_QUEL")}
        try:simulate(dict(isin=s,kind=kind,maturity=r["maturity"],coupon_pct=r["coupon_annual_pct"],nominal=1000,fee=0,settlement=settle.isoformat(),price=q["price"]))
        except ValueError:exclusions["unsupported_cashflow_model"]+=1;continue
        candidates.append(candidate)
    # Caller cannot override the candidate list or the explicit shadow restriction.
    allowed={"capital","settlement","horizon","quote_session","fee_per_order","max_titles","reinvest_pct","cash_pct","max_cost_fraction","max_cost_fraction_by_isin","long_term_after","max_long_term_fraction","buckets","objective"}
    if set(settings)-allowed:raise ValueError("Unknown scenario parameters")
    return dict(settings,allow_indicative_shadow=True,candidates=candidates),dict(exclusions)

def run(store,settings,catalog_key,feed_key):
    catalog,cat_obs=load(store,"OFFICIAL_CIRCULATION",catalog_key)
    feed,feed_obs=load(store,"EURONEXT_MOT_DIAGNOSTIC",feed_key)
    if feed.get("catalog_sha256")!=catalog_key or cat_obs>feed_obs:raise ValueError("Source snapshots do not match")
    inputs,excluded=join(catalog,feed,settings,feed_obs)
    screener=screen(inputs)
    result=optimize(inputs)
    if result.get("status")=="OPTIMAL_IN_PER_LOT_MODEL_REPRICED":
        result["annual_calendar"]=annual_calendar(result)
    payload={"schema_version":1,"state":"INDICATIVE_SHADOW_ONLY","execution_state":"EXECUTION_BLOCKED",
      "catalog_sha256":catalog_key,"feed_sha256":feed_key,"source_observed_at":feed_obs,
      "catalog_count":len(catalog["rows"]),"observed_prices":len(feed["records"]),
      "join_exclusions":excluded,"eligible_by_kind":dict(Counter(r["kind"] for r in inputs["candidates"])),
      "settings":settings,"screener":screener,"optimizer":result,
      "limitations":["Ordinary regular coupon schedule assumed, not individually certified",
      "Clean BTP and tel quel BOT conventions assumed from public market examples",
      "Historical last trades, not executable asks; no liquidity size guarantee",
      "Simplified tax including redemption gain, no issue discount, bollo or loss offsets",
      "Settlement and reinvestment scenario assumptions; no sovereign diversification"]}
    key=store.save("BOND_CONNECTED_SHADOW",payload)
    # Log aggregate diagnostics only, no vendor prices or personal data.
    summary={"state":payload["state"],"catalog_count":payload["catalog_count"],"observed_prices":payload["observed_prices"],
      "join_exclusions":excluded,"eligible_by_kind":payload["eligible_by_kind"],"screener_rows":len(screener["rows"]),
      "optimizer_status":result["status"],"eligible_candidates":result["eligible_candidates"],"sha256":key,
      "capital":settings["capital"],"horizon":settings["horizon"],"fee_per_order":settings["fee_per_order"],
      "reinvest_pct":settings["reinvest_pct"]}
    if result["status"]=="OPTIMAL_IN_PER_LOT_MODEL_REPRICED":
        summary.update(selected_count=len(result["selected"]),remaining_cash=result["remaining_cash"],
            outlay=result["outlay"],terminal_net=result["terminal_net"],annualized_terminal_pct=result["annualized_terminal_pct"],
            annual_calendar=result["annual_calendar"],allocation_limits=result["allocation_limits"],
            long_term_outlay=result["long_term_outlay"],long_term_capital_fraction=result["long_term_capital_fraction"],
            max_selected_capital_fraction=result["max_selected_capital_fraction"])
    return summary,payload

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True,type=Path)
    p.add_argument("--settings",required=True,type=Path);p.add_argument("--catalog",required=True);p.add_argument("--feed",required=True)
    p.add_argument("--private-export",type=Path)
    a=p.parse_args();summary,payload=run(BondStore(a.db),json.loads(a.settings.read_text()),a.catalog,a.feed)
    if a.private_export:
        tmp=a.private_export.with_name(a.private_export.name+".tmp")
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(payload,f,sort_keys=True,allow_nan=False)
        os.replace(tmp,a.private_export)
    print(json.dumps(summary,indent=2,sort_keys=True))
if __name__=="__main__":main()
