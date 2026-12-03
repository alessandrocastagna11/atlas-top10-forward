"""Monthly point-in-time issuer-cap selection; never substitute price/volume or current cap."""
import numpy as np
import pandas as pd

REQUIRED = {'date', 'ticker', 'issuer_id', 'market_cap_usd', 'known_date'}


def build_cap_masks(days, names, member, caps, start, end):
    """Use month-end info for the next execution session; nested 100/200 issuers.

    Input cap is issuer total cap, repeated for each contemporaneous listing.
    Membership of the previous close defines the candidates. Each listing must
    be present with a valid point-in-time value; ambiguous or missing data fail.
    Select lexically first ticker per issuer, deterministic and not future-based.
    Remove index departures intra-month; no replacement until next refresh.
    """
    days = pd.DatetimeIndex(days)
    if not days.is_unique or not days.is_monotonic_increasing:
        raise ValueError('invalid session calendar')
    if len(set(names)) != len(names) or member.shape != (len(days), len(names)):
        raise ValueError('invalid membership panel')
    if not REQUIRED <= set(caps):
        raise ValueError('missing cap fields: ' + str(sorted(REQUIRED-set(caps))))
    c = caps.copy()
    for key in ('date','known_date'):
        c[key] = pd.to_datetime(c[key], errors='raise').dt.normalize()
    if c[['date','known_date','ticker','issuer_id']].isna().any().any():
        raise ValueError('missing date/identity')
    c['ticker'] = c.ticker.astype(str)
    c['issuer_id'] = c.issuer_id.astype(str)
    c['market_cap_usd'] = pd.to_numeric(c.market_cap_usd, errors='coerce')
    if c.duplicated(['date','ticker']).any():
        raise ValueError('ambiguous duplicate snapshot')
    group = dict(tuple(c.groupby('date', sort=True)))
    ix = {t:j for j,t in enumerate(names)}
    s = days.searchsorted(pd.Timestamp(start))
    e = days.searchsorted(pd.Timestamp(end), side='right')-1
    if s < 1 or e < s or e >= len(days):
        raise ValueError('invalid requested window')
    # First decision can use the latest previous month-end (including d=s-1).
    months = days.to_period('M')
    boundaries = np.flatnonzero(months[:-1] != months[1:])
    candidates = boundaries[boundaries <= s-1]
    if not len(candidates):
        raise ValueError('missing preceding month-end')
    first = candidates[-1]
    cuts = boundaries[(boundaries >= first) & (boundaries < e)]
    if len(cuts) == 0:
        raise ValueError('no eligible snapshot')
    m100 = np.zeros_like(member, dtype=bool)
    m200 = np.zeros_like(member, dtype=bool)
    audit = []
    for k,i in enumerate(cuts):
        day = days[i]
        active = {names[j] for j in np.flatnonzero(member[i])}
        if day not in group:
            raise ValueError('BLOCKED_CAP: missing snapshot '+str(day.date()))
        frame = group[day].loc[lambda f: f.ticker.isin(active)].copy()
        if set(frame.ticker) != active:
            raise ValueError('BLOCKED_CAP: incomplete membership coverage '+str(day.date())+f' ({len(frame)}/{len(active)})')
        if (frame.known_date > day).any():
            raise ValueError('BLOCKED_CAP: future data '+str(day.date()))
        if not (np.isfinite(frame.market_cap_usd).all() and (frame.market_cap_usd > 0).all()):
            raise ValueError('BLOCKED_CAP: missing or nonpositive cap '+str(day.date()))
        if (frame.groupby('issuer_id').market_cap_usd.nunique() != 1).any():
            raise ValueError('BLOCKED_CAP: inconsistent issuer cap '+str(day.date()))
        issuers = frame.sort_values(['market_cap_usd','issuer_id','ticker'], ascending=[False,True,True]).drop_duplicates('issuer_id')
        if len(issuers)<200:
            raise ValueError('BLOCKED_CAP: fewer than 200 issuers '+str(day.date()))
        until = cuts[k+1] if k+1<len(cuts) else e
        top200 = [ix[t] for t in issuers.ticker.iloc[:200]]
        top100 = top200[:100]
        # Membership mask is for the decision date: original kernel executes i=d+1.
        m100[i:until,top100] = member[i:until,top100]
        m200[i:until,top200] = member[i:until,top200]
        audit.append(dict(decision_date=str(day.date()),first_execution=str(days[i+1].date()),member_listings=len(active),covered_listings=len(frame),issuer_count=len(issuers),cap100=float(issuers.market_cap_usd.iloc[99]),cap200=float(issuers.market_cap_usd.iloc[199])))
    assert np.all(~m100|m200) and np.all(~m200|member)
    return m100,m200,pd.DataFrame(audit)
