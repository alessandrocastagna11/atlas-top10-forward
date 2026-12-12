"""Comparison with manually reviewed public reference values; not fiscal certification."""
from .bonds import simulate
import json
# Reference session 2026-12-04. Settlement 2026-12-08 inferred from published accrual.
# No order fee; compare before and after the simplified tax model, not to an executable quote.
SAMPLES=[
    ("IT0005416570","BTP","2027-09-15",0.95,98.489,0.22044,2.96,2.84),
    ("IT0005534141","BTP","2053-10-01",4.5,96.32,0.84066,4.8,4.21),
    ("IT0005744930","BOT","2027-11-12",0,97.138,0,3.17,2.76),
]
def run():
    out=[]
    for s,k,m,c,p,a,g,n in SAMPLES:
        r=simulate({"isin":s,"kind":k,"maturity":m,"settlement":"2026-12-08","coupon_pct":c,"price":p,"nominal":10000,"fee":0,"gross_accrued_per100":a})
        out.append({"isin":s,"gross_model_pct":r["gross_xirr_pct"],"gross_reference_pct":g,
                    "net_model_pct":r["net_xirr_pct"],"net_reference_pct":n,
                    "gross_difference_bps":round((r["gross_xirr_pct"]-g)*100,4),
                    "net_difference_bps":round((r["net_xirr_pct"]-n)*100,4)})
    return {"state":"COMPARISON_ONLY_NOT_FISCAL_CERTIFICATION","reference_session":"2026-12-04","settlement_assumption":"2026-12-08","results":out}
if __name__=="__main__":print(json.dumps(run(),indent=2))
