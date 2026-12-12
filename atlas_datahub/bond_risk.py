"""Exact cash-flow repricing and duration/convexity, no forecast."""
from .bonds import simulate, iso, dec, money, D

def stress(raw,shocks=(-200,-100,-50,0,50,100,200)):
    # No fees or personal tax in market-price risk.
    base=simulate(dict(raw,fee=0))
    settle=iso(base["settlement"]);y=base["gross_xirr_pct"]/100
    flows=[((iso(f["date"])-settle).days/365,float(f["gross"])) for f in base["cashflows"]]
    def pv(rate):
        if rate<=-1:raise ValueError("Yield outside price domain")
        return sum(c/(1+rate)**t for t,c in flows)
    value=pv(y)
    d=sum(t*c/(1+y)**(t+1) for t,c in flows)/value
    convex=sum(t*(t+1)*c/(1+y)**(t+2) for t,c in flows)/value
    points=[]
    for bp in shocks:
        s=float(dec(bp))/10000
        if abs(s)>.1:raise ValueError("Shock outside supported range")
        marked=pv(y+s)
        points.append({"shock_bps":float(bp),"value":str(money(D(str(marked)))),
            "change_pct":round((marked/value-1)*100,8),"duration_convexity_change_pct":round((-d*s+.5*convex*s*s)*100,8)})
    return {"state":"SCENARIO_ONLY","execution_state":"EXECUTION_BLOCKED","isin":base["isin"],"dirty_value":str(money(D(str(value)))),
        "modified_duration":round(d,8),"convexity":round(convex,8),"dv01_eur":str(money(D(str(value-pv(y+.0001))))),
        "scenarios":points,"limitations":["Instantaneous parallel yield shocks, unchanged promised cashflows",
           "Not a forecast; no default, spread decomposition or bid/ask","Market value change, not loss at maturity"]}
