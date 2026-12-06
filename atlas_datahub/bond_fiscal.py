"""Explicit fiscal cash-flow scenarios; no inferred tax certification."""
from datetime import date
from collections import defaultdict
from decimal import Decimal as D
from .bonds import simulate, money, dec, iso, xirr
TAX=D("0.125")

def tariff(clean, spec):
    if set(spec)-{"fixed","percent","min","max"}:raise ValueError("Unknown tariff field")
    fixed,rate,minimum=(dec(spec.get(k,0)) for k in ("fixed","percent","min"))
    maximum=dec(spec.get("max",1000000))
    if min(fixed,rate,minimum,maximum)<0 or rate>100 or minimum>maximum:raise ValueError("Invalid tariff")
    return money(min(maximum,max(minimum,fixed+clean*rate/100)))

def fiscal_scenario(raw):
    """Use actual broker tax amounts OR explicitly labeled limited conventions.
    Costs are EUR for the whole position, not per lot. No invented tax bases."""
    if "actual_tax" in raw or "net_accrued_per100" in raw:raise ValueError("Use fiscal fields, not legacy overrides")
    mode=raw.get("tax_mode","BROKER_EXPLICIT")
    if mode not in ("BROKER_EXPLICIT","BTP_COUPON_ONLY_BENCHMARK","BOT_PRIMARY_ISSUE"):raise ValueError("Unknown tax mode")
    n=dec(raw["nominal"]);p=dec(raw["price"])
    clean=money(n*p/100)
    if "tariff" in raw and "fee" in raw:raise ValueError("Specify fee or tariff, not both")
    fee=tariff(clean,raw["tariff"]) if "tariff" in raw else money(dec(raw.get("fee",0)))
    base=simulate(dict(raw,fee=str(fee)))
    settle=iso(base["settlement"]);maturity=iso(base["maturity"])
    gross_accr=dec(base["gross_accrued"]);coupon=dec(base["cashflows"][0]["coupon_gross"])
    credit=D(0)
    if mode=="BROKER_EXPLICIT":
        tax=raw["fiscal"]
        required={"net_accrued","purchase_tax_adjustment","coupon_tax","redemption_income_tax","redemption_gain_tax","used_gain_tax_credit"}
        if set(tax)!=required:raise ValueError("Explicit complete tax cashflows required")
        net_accr,purchase,coupon_tax,income_tax,gain_tax,credit=(money(dec(tax[k])) for k in ("net_accrued","purchase_tax_adjustment","coupon_tax","redemption_income_tax","redemption_gain_tax","used_gain_tax_credit"))
        # Purchase adjustment may be a credit on accrued issue discount.
    elif mode=="BTP_COUPON_ONLY_BENCHMARK":
        if raw["kind"]!="BTP" or "fiscal" in raw:raise ValueError("BTP benchmark only")
        net_accr=money(gross_accr*(1-TAX));coupon_tax=money(coupon*TAX)
        purchase=income_tax=gain_tax=D(0)
    else:
        if raw["kind"]!="BOT" or raw.get("issue_date")!=raw["settlement"] or dec(raw["issue_price"])!=p or p>100 or "fiscal" in raw:
            raise ValueError("BOT primary issue only, explicit issue date and issue price")
        net_accr=coupon_tax=income_tax=gain_tax=D(0)
        purchase=money((n-clean)*TAX)
    if not 0<=net_accr<=gross_accr or not 0<=coupon_tax<=coupon or not 0<=credit<=gain_tax or min(income_tax,gain_tax)<0 or income_tax+gain_tax-credit>n:
        raise ValueError("Invalid fiscal amounts")
    outlay=clean+net_accr+fee+purchase
    if outlay<=0:raise ValueError("Invalid fiscal outlay")
    flows=defaultdict(lambda:D(0));components=[]
    for f in base["cashflows"]:
        day=iso(f["date"]);face=dec(f["principal_gross"])
        income=income_tax if face else D(0);gain=gain_tax if face else D(0);used=credit if face else D(0)
        value=dec(f["gross"])-coupon_tax-income-gain+used
        flows[day]+=value
        components.append({"date":day.isoformat(),"net":str(money(value)),"coupon_tax":str(coupon_tax),
            "redemption_income_tax":str(income),"redemption_gain_tax":str(gain),"used_gain_tax_credit":str(used)})
    before_bollo=xirr(outlay,sorted(flows.items()),settle)
    bollo=raw.get("bollo_payments",[])
    if not isinstance(bollo,list):raise ValueError("Explicit dated bollo payments required")
    total_bollo=D(0)
    for row in bollo:
        if set(row)!={"date","amount"}:raise ValueError("Invalid bollo payment")
        day=iso(row["date"]);amount=money(dec(row["amount"]))
        if not settle<day<=maturity or amount<0:raise ValueError("Invalid bollo payment")
        flows[day]-=amount;total_bollo+=amount
    # Signed interim outflows can produce multiple IRR roots; do not invent one.
    after_bollo=xirr(outlay,sorted(flows.items()),settle) if all(v>=0 for v in flows.values()) and any(v>0 for v in flows.values()) else None
    rate=dec(raw.get("reinvest_pct",0))
    if not 0<=rate<=20:raise ValueError("Invalid reinvestment assumption")
    terminal=money(sum(D(str(float(v)*(1+float(rate)/100)**((maturity-t).days/365))) for t,v in flows.items()))
    return {"schema_version":1,"state":"SCENARIO_ONLY","execution_state":"EXECUTION_BLOCKED","tax_mode":mode,
        "isin":base["isin"],"gross_xirr_pct":base["gross_xirr_pct"],"gross_outlay":base["gross_outlay"],
        "net_outlay":str(money(outlay)),"fee":str(fee),"net_accrued":str(net_accr),"purchase_tax_adjustment":str(purchase),
        "net_xirr_before_bollo_pct":round(before_bollo*100,8),"net_xirr_after_bollo_pct":None if after_bollo is None else round(after_bollo*100,8),
        "bollo_total":str(money(total_bollo)),"bollo_state":"USER_SUPPLIED" if bollo else "NOT_MODELED",
        "terminal_net":str(terminal),"terminal_profit":str(terminal-outlay),
        "reinvest_pct":str(rate),"tax_components":components,
        "net_cashflows":[{"date":t.isoformat(),"net":str(money(v))} for t,v in sorted(flows.items())],
        "limitations":["Broker inputs are not independently certified","No automatic fiscal issue-discount basis or loss-offset calculation",
          "BTP benchmark excludes issue-discount and capital-gain tax","Bollo only as explicitly supplied cashflows",
          "Signed interim costs use assumed financing/reinvestment rate; no ambiguous IRR reported"]}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);a=p.parse_args()
    print(json.dumps(fiscal_scenario(json.loads(a.input.read_text())),indent=2,sort_keys=True))
