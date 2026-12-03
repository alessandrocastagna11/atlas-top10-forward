"""Frozen Alpha V2 on an independent US historical universe. Research only.
CSV inputs must be licensed and security identities reconciled by the provider.
This runner does not claim to reconstruct original global Atlas membership.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd


def load_panel(root, start, end):
    p = pd.read_csv(root / 'prices.csv', dtype={'security_id': str}, parse_dates=['date'])
    m = pd.read_csv(root / 'membership.csv', dtype={'security_id': str}, parse_dates=['start', 'end'])
    b = pd.read_csv(root / 'benchmark.csv', parse_dates=['date']).set_index('date').sort_index()
    if p[['date', 'security_id']].duplicated().any() or b.index.has_duplicates:
        raise ValueError('Duplicate observations')
    if m.security_id.isna().any() or m.start.isna().any():
        raise ValueError('Missing security identity or membership start')
    if (m.end.notna() & (m.end <= m.start)).any():
        raise ValueError('Invalid membership interval')
    days = b.index[b.index <= end]
    if len(days) == 0 or days[-1] < end - pd.Timedelta(days=4):
        raise ValueError('Missing end of benchmark calendar')
    s = days.searchsorted(start)
    if s < 253:
        raise ValueError('Insufficient warm-up: require 253 prior trading observations')
    W = b.loc[days, 'market_tr_eur'].to_numpy(float)
    spy = b.loc[days, 'passive_tr_eur'].to_numpy(float)
    if not (np.isfinite(W).all() and np.isfinite(spy).all() and (W > 0).all() and (spy > 0).all()):
        raise ValueError('Incomplete benchmark or FX data')
    m = m[(m.start <= days[-1]) & (m.end.isna() | (m.end > days[0]))]
    cols = sorted(m.security_id.unique())
    if not cols:
        raise ValueError('No historical constituents')
    idx = {t: j for j, t in enumerate(cols)}
    mask = np.zeros((len(days), len(cols)), bool)
    for r in m.itertuples(index=False):
        a = days.searchsorted(r.start)
        z = len(days) if pd.isna(r.end) else days.searchsorted(r.end)
        if mask[a:z, idx[r.security_id]].any():
            raise ValueError('Overlapping membership intervals')
        mask[a:z, idx[r.security_id]] = True
    P = p.pivot(index='date', columns='security_id', values='adj_close_eur').reindex(index=days, columns=cols).to_numpy(float)
    if np.isinf(P).any() or (P[np.isfinite(P)] <= 0).any():
        raise ValueError('Invalid adjusted price; reconcile terminal events before replay')
    valid = np.isfinite(P)
    counts = mask.sum(1)
    coverage = np.divide((valid & mask).sum(1), counts, out=np.zeros(len(days)), where=counts > 0)
    audit = pd.DataFrame({'members': counts, 'observed_members': (valid & mask).sum(1), 'coverage': coverage}, index=days)
    return days, P, mask, W, spy, audit, s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inputs', type=Path, required=True)
    ap.add_argument('--baseline-dir', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--start', default='2000-01-03')
    ap.add_argument('--end', default='2025-11-28')
    a = ap.parse_args()
    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    if start.year < 2000 or end.year > 2039 or start >= end:
        raise ValueError('Original tax kernel supports trading years 2000–2039 only')
    a.out.mkdir(parents=True, exist_ok=True)
    paths = [a.inputs / n for n in ('prices.csv', 'membership.csv', 'benchmark.csv')]
    if not all(p.is_file() for p in paths):
        raise SystemExit('BLOCKED_EXTERNAL_DATA: missing normalized input CSV(s)')
    days, P, mask, W, spy, audit, s = load_panel(a.inputs, start, end)
    audit.to_csv(a.out / 'coverage.csv')
    # Strict data gate, fixed before examining performance; full S&P500 proxy only.
    if (audit.members.iloc[s-1:] < 450).any() or (audit.coverage.iloc[s-1:] < .99).any():
        raise SystemExit('BLOCKED_COVERAGE: fewer than 450 members or <99% observed per session; inspect coverage.csv')
    sys.path.insert(0, str(a.baseline_dir))
    import replay_v2 as base
    from prepare import robust_panel
    F = pd.DataFrame(P).ffill(limit=5)
    R = np.diff(np.log(F.to_numpy()), axis=0, prepend=np.nan)
    H, _ = robust_panel(R, np.diff(np.log(W), prepend=np.nan), mask)
    M = (.5*(F.shift(21)/F.shift(252)-1)+.5*(F.shift(21)/F.shift(126)-1)).to_numpy()
    score = .5*base.pct(H, mask)+.5*base.pct(M, mask)
    rank = pd.DataFrame(np.where(mask, score, np.nan)).rank(axis=1, ascending=False, method='first').to_numpy()
    order = np.argsort(np.where(np.isfinite(rank), rank, np.inf), axis=1)
    if (np.isfinite(rank[s-1:]).sum(1) < 10).any():
        raise SystemExit('BLOCKED_RANK_COVERAGE: fewer than ten rankable names')
    years = days.year.to_numpy()
    raw = np.where(np.isfinite(P), 1., np.nan)
    rows = []
    windows = [('full', start, end), ('dotcom', pd.Timestamp('2000-01-03'), pd.Timestamp('2002-12-31')), ('pre_atlas', pd.Timestamp('2000-01-03'), pd.Timestamp('2011-12-30')), ('GFC', pd.Timestamp('2008-01-02'), pd.Timestamp('2011-12-30')), ('overlap', pd.Timestamp('2012-02-01'), pd.Timestamp('2025-11-28'))]
    for label, lo, hi in windows:
        if lo < start or hi > end:
            continue
        i, j = days.searchsorted(lo), days.searchsorted(hi, side='right')-1
        nav, exp, orders, _, writeoffs, missing = base.kernel(P, raw, rank, order, mask, np.ones(len(days)), years, i, j, 10, True)
        if missing or writeoffs:
            raise SystemExit(f'BLOCKED_EXECUTION: {label}: {missing} missing executions, {writeoffs} writeoffs; no publishable performance')
        px = spy[i:j+1]
        v = (9999/1.001/px[0])*(1-.002/252)**np.arange(1,len(px)+1)*px*.999-1
        passive = v-.26*np.maximum(0,v-10000)
        for model, series in [('alpha_original_US_proxy', nav), ('passive_US', passive)]:
            v = np.r_[10000, series]
            dur = (days[j]-days[i]).days/365.25
            rows.append(dict(window=label, model=model, start=str(days[i].date()), end=str(days[j].date()), cagr=100*((v[-1]/10000)**(1/dur)-1), max_dd=100*np.min(v/np.maximum.accumulate(v)-1), final_eur=v[-1], orders=orders if model.startswith('alpha') else 2))
    pd.DataFrame(rows).to_csv(a.out/'results.csv', index=False)
    (a.out/'manifest.json').write_text(json.dumps({'status': 'RESEARCH_PROXY_ONLY', 'input_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}, 'benchmark': 'same US total return EUR reference throughout; not original SPY/EFA/EEM blend', 'accounting': 'frozen simulation; not real historical tax law'}, indent=2))


if __name__ == '__main__':
    main()
