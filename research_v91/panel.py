"""Integrate with original Atlas feature panels, no live trading."""
import numpy as np
import pandas as pd

def build_panels(events, close, membership, max_age_days=120):
    dates=close.index
    result={}
    events=events.copy()
    events["filed"]=pd.to_datetime(events.filed)
    events["end"]=pd.to_datetime(events.end)
    for metric in ("income","revenue"):
        panel=pd.DataFrame(np.nan,index=dates,columns=close.columns)
        for ticker,group in events[events.metric.eq(metric)].groupby("ticker"):
            if ticker not in panel:continue
            # Strictly after filed calendar day, regardless of report time.
            g=group.sort_values(["filed","end"])
            seen_end=pd.Timestamp.min
            for row in g.itertuples():
                if row.end<=seen_end:continue
                seen_end=row.end
                i=dates.searchsorted(row.filed,side="right")
                j=dates.searchsorted(row.filed+pd.Timedelta(days=max_age_days),side="right")
                panel.iloc[i:j,panel.columns.get_loc(ticker)]=float(row.surprise)
        result[metric]=panel.where(membership)
    return result

def centered_rank(panel, eligible, membership, min_names=8):
    x=panel.where(eligible & membership)
    ranks=x.rank(axis=1,method="average",pct=True)
    # Symmetric neutral center even for odd/very small cross sections.
    n=x.notna().sum(axis=1)
    return ranks.mul(2).sub(1+1/n.replace(0,np.nan),axis=0).where(n.ge(min_names),axis=0)

def variants(base,panels,eligible,membership):
    a=centered_rank(panels["income"],eligible,membership)
    b=centered_rank(panels["revenue"],eligible,membership)
    # Missing data retains exact baseline score, no exclusion or hidden penalty.
    combo=(a+b)/2
    return {"V91_A_INCOME":(base+.4*a.fillna(0)).clip(-3,3),
            "V91_B_INCOME_REVENUE":(base+.4*combo.fillna(0)).clip(-3,3)}
