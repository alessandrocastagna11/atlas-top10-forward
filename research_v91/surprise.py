"""Research only. First-filed, same-tag quarterly net income and revenue surprises."""
from collections import defaultdict
from datetime import date
import math, statistics

TAGS = {"income": ("NetIncomeLoss","ProfitLoss","NetIncomeLossAvailableToCommonStockholdersBasic"),
        "revenue": ("RevenueFromContractWithCustomerExcludingAssessedTax","Revenues","SalesRevenueNet")}
def day(s): return date.fromisoformat(s)
def duration(a,b): return (day(b)-day(a)).days+1
def extract(company):
    result=[]
    for metric,tags in TAGS.items():
        for tag in tags:
            rows=company.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[])
            grouped=defaultdict(list)
            for x in rows:
                try:
                    a,b,f=x["start"],x["end"],x["filed"]
                    d=duration(a,b); lag=(day(f)-day(b)).days
                    v=float(x["val"])
                    if x["form"] not in ("10-Q","10-K") or not 0<=lag<=150 or not math.isfinite(v): continue
                    if not (70<=d<=112 or 340<=d<=385): continue
                    if d>=340 and x["form"]!="10-K": continue
                    if b<"2008-01-01" or f>"2025-12-10": continue
                    grouped[(a,b)].append((f,str(x.get("accn","")),v))
                except (KeyError,ValueError,TypeError): continue
            first=[]
            for (a,b),vals in grouped.items():
                f=min(x[0] for x in vals)
                same=[x for x in vals if x[0]==f]
                if len({x[2] for x in same})!=1: continue
                _,acc,v=min(same)
                first.append(dict(start=a,end=b,filed=f,value=v,tag=tag,metric=metric,accession=acc,source="DIRECT"))
            quarters=[x for x in first if duration(x["start"],x["end"])<=112]
            # Infer Q4 only for additive dollar metrics, with contiguous known Q1-Q3.
            for annual in [x for x in first if duration(x["start"],x["end"])>=340]:
                q=sorted([x for x in quarters if x["source"]=="DIRECT" and
                   annual["start"]<=x["start"]<=x["end"]<annual["end"] and
                   x["filed"]<=annual["filed"]],key=lambda x:x["start"])
                if len(q)!=3 or q[0]["start"]!=annual["start"]: continue
                if any((day(y["start"])-day(x["end"])).days!=1 for x,y in zip(q,q[1:])): continue
                from datetime import timedelta
                start=(day(q[-1]["end"])+timedelta(days=1)).isoformat()
                if not 70<=duration(start,annual["end"])<=112: continue
                if any(x["end"]==annual["end"] and x["filed"]<=annual["filed"] for x in quarters):continue
                quarters.append(dict(annual,start=start,value=annual["value"]-sum(x["value"] for x in q),
                    source="ANNUAL_MINUS_Q1_Q2_Q3",components=[x["accession"] for x in q]))
            result.extend(quarters)
    return sorted(result,key=lambda x:(x["filed"],x["metric"],x["end"],x["tag"]))

def signals(rows):
    # Rebuild history independently at each first publication; future rows cannot
    # change old estimates. Use same accounting tag, not a mix of definitions.
    out=[]
    for metric,tags in TAGS.items():
        bytag={t:[r for r in rows if r["tag"]==t and r["metric"]==metric] for t in tags}
        ends=sorted({r["end"] for t in tags for r in bytag[t]})
        for end in ends:
            candidates=[r for t in tags for r in bytag[t] if r["end"]==end]
            if not candidates: continue
            # Choose first published compatible concept. Do not select a later
            # concept merely because it has better historical coverage.
            cur=min(candidates,key=lambda x:(x["filed"],tags.index(x["tag"]),x.get("start","")))
            hist=[r for r in bytag[cur["tag"]] if r["end"]<end and r["filed"]<cur["filed"]]
            byend={}
            for r in sorted(hist,key=lambda x:(x["filed"],x.get("start",""))):byend.setdefault(r["end"],r)
            hist=list(byend.values())
            def prior(r):
                options=[p for p in hist if p["filed"]<r["filed"] and 340<=(day(r["end"])-day(p["end"])).days<=390]
                return min(options,key=lambda p:abs((day(r["end"])-day(p["end"])).days-365)) if options else None
            prev=prior(cur)
            if prev is None:continue
            changes=[]
            for r in sorted(hist,key=lambda x:x["end"]):
                p=prior(r)
                if p is not None:changes.append((r["end"],r["value"]-p["value"]))
            changes=changes[-8:]
            if len(changes)<6:continue
            vals=[x[1] for x in changes]
            scale=statistics.stdev(vals)
            if not math.isfinite(scale) or scale<=max(1.,abs(prev["value"])*1e-8):continue
            forecast=prev["value"]+statistics.median(vals)
            sue=max(-5.,min(5.,(cur["value"]-forecast)/scale))
            out.append(dict(metric=metric,end=end,filed=cur["filed"],tag=cur["tag"],accession=cur["accession"],
                 source=cur["source"],surprise=sue,forecast=forecast,actual=cur["value"],history_n=len(vals)))
    return sorted(out,key=lambda x:(x["filed"],x["metric"],x["end"]))
