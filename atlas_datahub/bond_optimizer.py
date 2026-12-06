"""Integer-lot optimization for explicitly supplied, non-executable bond scenarios.

No live orders. No automatic interpretation of official coupon units.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal as D
import argparse
import json
from pathlib import Path
from .bonds import simulate, dec, money, iso, validate_quote, BondStore, isin_valid

def cents(x):return int(money(dec(x))*100)
def growth(rate,days):return (1+float(rate)/100)**(days/365)
def final_cashflows(sim,horizon,rate):
    return sum(float(f["net"])*growth(rate,(horizon-iso(f["date"])).days) for f in sim["cashflows"])

def allocation_limits(raw,settle,horizon):
    # All limits use initial available capital, including accrued interest and
    # purchase costs. A cap of 1 disables that particular constraint.
    default=dec(raw.get("max_cost_fraction",1))
    if not 0<default<=1:raise ValueError("Invalid default ISIN cap")
    overrides=raw.get("max_cost_fraction_by_isin",{})
    if not isinstance(overrides,dict):raise ValueError("Invalid ISIN caps")
    specific={}
    for s,value in overrides.items():
        f=dec(value)
        if not isin_valid(s) or not 0<=f<=1:raise ValueError("Invalid ISIN cap")
        specific[s]=f
    after=raw.get("long_term_after")
    fraction=raw.get("max_long_term_fraction")
    if (after is None)!=(fraction is None):raise ValueError("Long-term cutoff and cap must be supplied together")
    if after is not None:
        after=iso(after);fraction=dec(fraction)
        if not settle<=after<=horizon or not 0<=fraction<=1:raise ValueError("Invalid long-term cap")
    return default,specific,after,fraction

def effective_cap(default,specific,isin):
    # Individual overrides can tighten, but never silently relax, the global cap.
    return min(default,specific.get(isin,default))

def prepare(raw):
    budget=cents(raw["capital"]);settle=iso(raw["settlement"]);horizon=iso(raw["horizon"])
    asof=iso(raw["quote_session"]);rate=dec(raw.get("reinvest_pct",0));cashrate=dec(raw.get("cash_pct",rate))
    fee=cents(raw.get("fee_per_order",0));max_titles=raw.get("max_titles",8)
    concentration,specific,long_after,long_fraction=allocation_limits(raw,settle,horizon)
    if not 100000<=budget<=10000000000 or not 0<(horizon-settle).days<=80*366:
        raise ValueError("Invalid capital or horizon")
    if not 0<=(settle-asof).days<=7 or not 0<=rate<=20 or not 0<=cashrate<=20 or not 0<=fee<100000:
        raise ValueError("Invalid quote session, rate or fee")
    if type(max_titles)!=int or not 1<=max_titles<=100 or not 0<concentration<=1:raise ValueError("Invalid constraints")
    indicative=raw.get("allow_indicative_shadow",False)
    if type(indicative)!=bool:raise ValueError("Invalid shadow flag")
    candidates=raw["candidates"]
    if not isinstance(candidates,list) or len(candidates)>500:raise ValueError("Invalid candidate universe")
    items=[];excluded=defaultdict(int);seen=set()
    for row in candidates:
        ident=row["isin"]
        if ident in seen:raise ValueError("Duplicate candidate ISIN")
        seen.add(ident)
        if row.get("terms_state")!="VERIFIED_REGULAR_TERMS" and not (indicative and row.get("terms_state")=="ASSUMED_REGULAR_SHADOW"):
            excluded["unverified_terms"]+=1;continue
        maturity=iso(row["maturity"])
        if not settle<maturity<=horizon:
            excluded["outside_horizon"]+=1;continue
        q=row["quote"]
        if q["isin"]!=ident or q["kind"]!=row["kind"]:raise ValueError("Quote identity mismatch")
        if q.get("basis")=="DELAYED_LAST_TRADE_UNQUALIFIED" and indicative:
            if q.get("venue")!="MOTX" or q.get("assumed_price_convention")!=("CLEAN" if row["kind"]=="BTP" else "TEL_QUEL"):
                raise ValueError("Missing explicit price convention")
            # Validate an ephemeral view only; original provenance remains unchanged.
            checked=dict(q,basis="MOT_REFERENCE")
        else:checked=q
        if checked.get("basis") not in ("MOT_REFERENCE","BROKER_MANUAL_CLEAN","BOT_TEL_QUEL"):
            excluded["unsupported_price_basis"]+=1;continue
        if validate_quote(checked,asof)["state"]!="REFERENCE_ONLY":
            excluded["older_quote"]+=1;continue
        # The supplied session is a scenario reference, not a live freshness certification.
        params={k:row[k] for k in ("isin","kind","maturity","coupon_pct")}
        for k in ("end_of_month","gross_accrued_per100"):
            if k in row:params[k]=row[k]
        params.update(settlement=settle.isoformat(),price=q["price"],nominal=1000,fee=0)
        sim=simulate(params);cost=cents(sim["net_outlay"])
        final=cents(final_cashflows(sim,horizon,rate))
        cap=int(D(budget)*effective_cap(concentration,specific,ident))
        if cap==0:excluded["isin_cap_zero"]+=1;continue
        upper=(cap-fee)//cost
        if upper<1:excluded["unaffordable"]+=1;continue
        items.append({"params":params,"quote":q,"cost":cost,"final":final,"upper":upper,
                      "coupon":sum(cents(f["coupon_net"]) for f in sim["cashflows"]),
                      "maturity":maturity,"yield":sim["net_xirr_pct"]})
    return budget,settle,horizon,rate,cashrate,fee,max_titles,concentration,items,dict(excluded)

def optimize(raw):
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint
    budget,settle,horizon,rate,cashrate,fee,k,concentration,items,excluded=prepare(raw)
    _,specific,long_after,long_fraction=allocation_limits(raw,settle,horizon)
    n=len(items);cashfactor=growth(cashrate,(horizon-settle).days)
    result={"state":"SCENARIO_ONLY","execution_state":"EXECUTION_BLOCKED",
            "model":"INTEGER_LOTS_SIMPLIFIED_TAX_PER_LOT","eligible_candidates":n,"excluded":excluded,
            "capital":str(D(budget)/100),"horizon":horizon.isoformat(),"quote_session":raw["quote_session"],
            "reinvest_pct":str(rate),"cash_pct":str(cashrate),"fee_per_order":str(D(fee)/100),
            "tax_basis":"SIMPLIFIED_12_5_PERCENT_NOT_FISCAL_CERTIFIED",
            "indicative_shadow":raw.get("allow_indicative_shadow",False),
            "allocation_limits":{"basis":"INITIAL_CAPITAL_INCLUDING_ACCRUAL_AND_FEES","max_cost_fraction":str(concentration),
                "max_cost_fraction_by_isin":{s:str(v) for s,v in specific.items()},
                "long_term_after":long_after.isoformat() if long_after is not None else None,
                "max_long_term_fraction":str(long_fraction) if long_fraction is not None else None},
            "warnings":["Input prices are references, not executable asks","Per-lot rounding; actual broker tax and fees may differ",
                        "Future reinvestment rates are assumptions","No bollo, special taxes, credit/default or price-slippage model"]}
    if not n:return dict(result,status="NO_ELIGIBLE_CANDIDATES")
    # x = number of lots; y = whether the order is used.
    cost=np.array([v["cost"] for v in items]+[fee]*n,dtype=float)
    final=np.array([v["final"] for v in items]+[0]*n,dtype=float)
    objective=final-cost*cashfactor
    mode=raw.get("objective","terminal")
    if mode not in ("terminal","income"):raise ValueError("Invalid objective")
    if mode=="income":objective=np.array([v["coupon"] for v in items]+[0]*n,dtype=float)
    rows=[cost,np.array([0]*n+[1]*n,dtype=float)];lo=[-np.inf,-np.inf];hi=[budget,k]
    for i,v in enumerate(items):
        a=np.zeros(2*n);a[i]=1;a[n+i]=-v["upper"];rows.append(a);lo.append(-np.inf);hi.append(0)
        a=np.zeros(2*n);a[i]=-1;a[n+i]=1;rows.append(a);lo.append(-np.inf);hi.append(0)
    # Aggregate long-term cap applies to ALL bonds maturing strictly after
    # the chosen cutoff; cash is not long-term exposure. Include order fees.
    if long_after is not None and long_fraction<1:
        mask=np.array([v["maturity"]>long_after for v in items]*2,dtype=bool)
        rows.append(cost*mask);lo.append(-np.inf);hi.append(int(D(budget)*long_fraction))
    # Optional non-overlapping maturity buckets, each with a minimum principal.
    buckets=raw.get("buckets",[]);prior=settle
    if len(buckets)>k:raise ValueError("Too many buckets")
    for bucket in buckets:
        end=iso(bucket["through"]);minimum=dec(bucket.get("min_nominal",1000))
        if not prior<end<=horizon or minimum<=0 or minimum%1000:raise ValueError("Invalid maturity bucket")
        a=np.array([1 if prior<v["maturity"]<=end else 0 for v in items]+[0]*n,dtype=float)
        rows.append(a);lo.append(float(minimum/1000));hi.append(np.inf);prior=end
    A=np.vstack(rows)
    solved=milp(-objective,integrality=np.ones(2*n),bounds=Bounds(np.zeros(2*n),np.array([v["upper"] for v in items]+[1]*n)),
                constraints=LinearConstraint(A,lo,hi),options={"time_limit":20,"mip_rel_gap":0.0})
    if solved.status!=0 or solved.x is None:
        return dict(result,status="INFEASIBLE" if solved.status==2 else "NOT_PROVEN_OPTIMAL",solver_status=int(solved.status))
    x=np.rint(solved.x).astype("int64")
    if np.max(np.abs(x-solved.x))>1e-5 or np.any(A@x<np.array(lo)-1e-5) or np.any(A@x>np.array(hi)+1e-5):
        raise RuntimeError("Solver solution failed constraints")
    selected=[];cashflows=defaultdict(lambda:{"coupon_net":0,"principal_net":0,"net":0})
    spent=0;terminal=0.;nominal=0;long_spent=0;per_lot_model_spent=int(cost@x)
    for i,v in enumerate(items):
        lots=int(x[i])
        if lots==0:continue
        sim=simulate(dict(v["params"],nominal=lots*1000,fee=str(D(fee)/100)))
        actual_cost=cents(sim["net_outlay"])
        spent+=actual_cost;terminal+=final_cashflows(sim,horizon,rate);nominal+=lots*1000
        if long_after is not None and v["maturity"]>long_after:long_spent+=actual_cost
        selected.append({"isin":v["params"]["isin"],"kind":v["params"]["kind"],"nominal":lots*1000,
                         "maturity":v["maturity"].isoformat(),"outlay":sim["net_outlay"],
                         "capital_fraction":round(actual_cost/budget,10),
                         "effective_max_cost_fraction":str(effective_cap(concentration,specific,v["params"]["isin"])),
                         "gross_xirr_pct":sim["gross_xirr_pct"],"net_xirr_pct":sim["net_xirr_pct"],
                         "price_basis":v["quote"]["basis"],"price_source":v["quote"]["source"],"trade_at":v["quote"].get("trade_at"),"price_convention_assumption":v["quote"].get("assumed_price_convention")})
        for f in sim["cashflows"]:
            for key in ("coupon_net","principal_net","net"):cashflows[f["date"]][key]+=cents(f[key])
        if actual_cost>int(D(budget)*effective_cap(concentration,specific,v["params"]["isin"])):
            return dict(result,status="ROUNDING_REVIEW",reason="ACTUAL_COST_CONCENTRATION")
    if spent>budget:return dict(result,status="ROUNDING_REVIEW",reason="ACTUAL_COST_BUDGET")
    if long_after is not None and long_spent>int(D(budget)*long_fraction):
        return dict(result,status="ROUNDING_REVIEW",reason="ACTUAL_LONG_TERM_CAP")
    terminal+=(budget-spent)/100*cashfactor
    annual=((terminal/(budget/100))**(365/(horizon-settle).days)-1)*100
    return dict(result,status="OPTIMAL_IN_PER_LOT_MODEL_REPRICED",objective=mode,
                selected=selected,nominal=nominal,outlay=str(D(spent)/100),remaining_cash=str(D(budget-spent)/100),
                per_lot_rounding_delta=str(D(spent-per_lot_model_spent)/100),
                long_term_outlay=str(D(long_spent)/100) if long_after is not None else None,
                long_term_capital_fraction=round(long_spent/budget,10) if long_after is not None else None,
                max_selected_capital_fraction=max((v["capital_fraction"] for v in selected),default=0),
                terminal_net=str(money(D(str(terminal)))),annualized_terminal_pct=round(annual,6),
                cashflows=[{"date":d,**{k:str(D(v)/100) for k,v in f.items()}} for d,f in sorted(cashflows.items())])

def screen(raw):
    budget,settle,horizon,rate,cashrate,fee,k,concentration,items,excluded=prepare(raw)
    out=[]
    for item in items:
        # Comparable per EUR1000 nominal, with explicit order fee.
        sim=simulate(dict(item["params"],fee=str(D(fee)/100)))
        out.append({"isin":sim["isin"],"kind":sim["kind"],"maturity":sim["maturity"],
                    "net_outlay_per_lot":sim["net_outlay"],
                    "gross_xirr_pct":sim["gross_xirr_pct"],"net_xirr_pct":sim["net_xirr_pct"],
                    "modified_duration":sim["modified_duration_act365_scenario"],
                    "coupon_net_total_per_lot":str(D(item["coupon"])/100),
                    "terminal_net_per_lot":str(money(D(str(final_cashflows(sim,horizon,rate))))),
                    "price_basis":item["quote"]["basis"],"price_source":item["quote"]["source"],
                    "quote_session":raw["quote_session"],"trade_at":item["quote"].get("trade_at"),"price_convention_assumption":item["quote"].get("assumed_price_convention")})
    return {"state":"SCENARIO_ONLY","execution_state":"EXECUTION_BLOCKED","excluded":excluded,
            "tax_basis":"SIMPLIFIED_12_5_PERCENT_NOT_FISCAL_CERTIFIED",
            "rows":sorted(out,key=lambda r:(-r["net_xirr_pct"],r["isin"]))}

def annual_calendar(result):
    if result.get("status")!="OPTIMAL_IN_PER_LOT_MODEL_REPRICED":
        raise ValueError("No completed scenario")
    years=defaultdict(lambda:{"coupon_net":0,"principal_net":0,"net":0})
    for f in result["cashflows"]:
        year=iso(f["date"]).year
        for key in years[year]:years[year][key]+=cents(f[key])
    return [{"year":year,**{key:str(D(value)/100) for key,value in flows.items()}}
            for year,flows in sorted(years.items())]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input",type=Path);p.add_argument("--db",type=Path,required=True);p.add_argument("--screen",action="store_true")
    a=p.parse_args();raw=json.loads(a.input.read_text());r=screen(raw) if a.screen else optimize(raw)
    if r.get("status")=="OPTIMAL_IN_PER_LOT_MODEL_REPRICED":r["annual_calendar"]=annual_calendar(r)
    r["snapshot_sha256"]=BondStore(a.db).save("SCREENER" if a.screen else "OPTIMIZER",r)
    print(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
