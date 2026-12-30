"""Reconcile sealed EOD data and replay unchanged custody only. No fills."""
from __future__ import annotations
import copy
import datetime as dt
import math
import pandas as pd

# Dec 18 original source precision. EUNL is the recorded ledger's core mark.
# CSBGE3 is the quoted 117.24 EUR Milan close, represented as Yahoo float32.
# Both MUST reproduce the complete two-series digest published in 6669aa6.
# https://www.marketscreener.com/quote/etf/ISHARES-CORE-MSCI-WORLD-U-14115895/quotes/
# https://stockanalysis.com/quote/bit/CSBGE3/history/
DAY = '2026-12-18'
SEAL = 'fa23663ee98d9f25942298acb7f90bc3aa3af019783c86c4ce829d9b3deb0a31'
CLOSE = {'equity': 130.15499877929688, 'bond': 117.23999786376953}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def reconcile(a, c, feeds, plans=None):
    if feeds['session'] < DAY:
        return feeds
    require((c['signal_ticker'], c['equity_ticker'], c['defensive_ticker']) ==
            ('EUNL.DE', 'EUNL.DE', 'CSBGE3.MI'), 'RECOVERY_LISTING_CHANGED')
    fixed = dict(feeds)
    missing = []
    for key, price in CLOSE.items():
        rows = list(feeds[key])
        dates = [r['date'] for r in rows]
        require(dates == sorted(set(dates)) and dates and dates[-1] <= feeds['session'],
                'BAD_HISTORY_ORDER_' + key)
        if DAY not in dates:
            require(dates[0] < DAY < dates[-1], 'NO_CLOSED_OVERLAP_' + key)
            rows.append({'date': DAY, 'close': price})
            fixed[key] = sorted(rows, key=lambda x: x['date'])
            missing.append(key)
    if missing:
        require(a.history_hash(fixed, DAY) == SEAL, 'RESTORED_HISTORY_DIFFERS_FROM_SEAL')
        fixed['verified_restoration'] = {'session': DAY, 'fields': missing, 'sha256': SEAL}
    if plans is not None:
        fixed=restore_sealed_pairs(a,fixed,plans)
    return fixed


def restore_sealed_pairs(a, feeds, plans):
    """Repair only a missing row from a dated plan. Never overwrite observed data."""
    fixed=dict(feeds)
    proof=[]
    if feeds.get('verified_restoration'):
        proof.append(feeds['verified_restoration'])
    for path in sorted(plans.glob('????-??-??.json')):
        day=path.stem
        if not '2026-12-29'<=day<=feeds['session']:
            continue
        absent=[k for k in ('equity','bond') if not any(r['date']==day for r in fixed[k])]
        if not absent:
            continue
        plan=a.legacy.read(path)
        require(plan['decision_session']==day and plan['real_broker_orders']==0,'BAD_PRICE_SEAL')
        marks=plan.get('observed_closes',{})
        if day=='2026-12-29':
            # Yahoo chartPreviousClose, 30 Dec single-day XETR / XMIL charts,
            # represented as vendor float32. Bound to the 29 Dec pre-existing seal.
            require(plan['prior_history_sha256']=='6857d3e6a9149ac0cd792f5915be60c7d74bf92246e052c2443c65a522a54362',
                    'CHANGED_DEC29_SEAL')
            marks={'equity':132.66000366210938,'bond':117.18000030517578}
        if not marks:
            continue
        for key in absent:
            if key not in marks:
                continue
            value=marks[key]
            require(type(value) in (float,int) and math.isfinite(value) and value>0,'INVALID_SEALED_CLOSE')
            fixed[key]=sorted(fixed[key]+[dict(date=day,close=value)],key=lambda r:r['date'])
        seal=plan['prior_history_sha256']
        require(a.history_hash(fixed,day)==seal,'PAIR_DIFFERS_FROM_SEAL_'+day)
        proof.append(dict(session=day,fields=[k for k in absent if k in marks],sha256=seal))
    if proof:
        fixed['verified_restoration']={'source':'SEALED_HISTORY','pairs':proof}
    return fixed


def recover(a, c, env, feeds, root, now):
    """No synthetic plans or clocks. Reject any transition or missing session.

    The only inputs to each historical valuation are its prefix of observed
    prices and the prior published macro vintage for that same decision month.
    The actual clock is used for any new prospective plan by the caller.
    """
    p = a.legacy
    result = copy.deepcopy(env)
    st = result['state']
    day, end = st['last_session'], feeds['session']
    require(a.digest(st) == env['state_sha256'], 'LEDGER_HASH_MISMATCH')
    require(end == p.completed_cutoff(now, c['equity_ticker']).isoformat()
            and end > a.next_session(c, day), 'INVALID_RECOVERY_RANGE')
    require(st['month'] == day[:7] == end[:7] and not st['def_units'],
            'RECOVERY_REQUIRES_CONTRIBUTION_OR_BOND_REVIEW')
    path = root / 'plans' / (day + '.json')
    plan = p.read(path)
    issued = a.publication(path)
    limit = a.cutoff(c, a.next_session(c, day))
    require(plan['policy'] == a.POLICY and plan['real_broker_orders'] == 0
            and plan['decision_session'] == day
            and plan['execution_session'] == a.next_session(c, day)
            and plan['cutoff_utc'] == limit.isoformat()
            and dt.datetime.fromisoformat(plan['created_at_utc']) <= issued < limit <= now,
            'UNVERIFIED_START_PLAN')
    require(plan['state_sha256'] == env['state_sha256'] and plan['config_sha256'] == a.digest(c)
            and plan['macro_sha256'] == a.digest(plan['macro'])
            and plan['prior_history_sha256'] == a.history_hash(feeds, day)
            and plan['rf'] == a.rf_proxy(plan['macro'], day)
            and plan['rf']['daily_rate'] == 0, 'START_PLAN_REVISED')
    require(plan['pending_original_actions'] == [], 'PENDING_ORDER_NO_BACKFILL')
    require(not result['nav'] or (result['nav'][-1]['date'] == day and
            result['nav'][-1]['nav_eur'] == st['last_nav']), 'NAV_TAIL_MISMATCH')
    calendar = p.listing_calendar(c['equity_ticker'])
    dates = [str(d.date()) for d in calendar.sessions_in_range(day, end)]
    require(dates == [r['date'] for r in feeds['equity'] if r['date'] >= day],
            'GAP_IN_EQUITY_HISTORY')
    for target in dates:
        if target != day:
            require(not (root / 'plans' / (target + '.json')).exists(), 'EXISTING_PLAN_CONFLICT')
        prefix = {k: [r for r in feeds[k] if r['date'] <= target] for k in CLOSE}
        prefix.update(session=target, bond_usable=feeds['bond_usable'], macro=plan['macro'])
        price = p.prices_for_session(prefix, target)
        require(math.isfinite(price['EQUITY']) and price['EQUITY'] > 0, 'INVALID_EQUITY_PRICE')
        if p.listing_calendar(c['defensive_ticker']).is_session(pd.Timestamp(target)):
            require(price['BOND'] and math.isfinite(price['BOND']) and price['BOND'] > 0,
                    'MISSING_DEFENSIVE_CLOSE_' + target)
        sig = p.v23.replay_strategy(prefix['equity'], c, p.CausalStress(c, plan['macro'])).latest
        require(sig['date'] == target and not sig['pending_actions']
                and (target == day or not sig['executed'])
                and bool(st['core']['units']) == sig['core_in']
                and bool(st['sat']['units']) == sig['satellite_in'],
                'STRATEGY_TRANSITION_NO_BACKFILL_' + target)
        if target == day:
            continue
        st, point = a.advance(st, a.cfg_exact(c), dict(date=target, equity=price['EQUITY'],
            bond=price['BOND'] if price['BOND'] is not None else float('nan'), rf=0.),
            transitions=[], core_in=sig['core_in'], sat_in=sig['satellite_in'], defensive='CASH')
        require(all(st[k] == env['state'][k] for k in ('orders','contributions','sat','core',
                'def_units','def_basis','def_cash')) and math.isfinite(st['last_nav'])
                and st['last_nav'] > 0, 'UNEXPECTED_CUSTODY_CHANGE')
        point.update(provenance='RECONSTRUCTED_PAPER', plan_session=day,
                     valuation_only=True, recorded_at_utc=now.isoformat(),
                     history_sha256=a.history_hash(prefix, target), macro_sha256=plan['macro_sha256'],
                     equity_close=price['EQUITY'], bond_close=price['BOND'])
        result['nav'].append(point)
    result.update(state=st, state_sha256=a.digest(st))
    return result
