"""Conservative seed for the exact historical PAC accounting research kernel.
Existing live order history, contributions and NAV observations remain
immutable. No live execution authorization, no reconstruction of old fills.
"""
from __future__ import annotations
import copy,hashlib,json,math
from pac_historical_accounting import seed

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()

def from_live(legacy,c,*,source_commit,source_blob):
    original=copy.deepcopy(legacy)
    if legacy['pending'] is not None:raise ValueError('PAC_PENDING_PLAN_MUST_DRAIN_FIRST')
    day=legacy['last_processed_session']
    if day!=legacy['last_price_session'] or not legacy['nav'] or legacy['nav'][-1]['date']!=day:
        raise ValueError('PAC_BASELINE_SESSION_MISMATCH')
    if not legacy['signal_history'] or legacy['signal_history'][-1]['decision_session']!=day:
        raise ValueError('PAC_BASELINE_SIGNAL_MISMATCH')
    signal=legacy['signal_history'][-1]
    if signal['pending_original_actions']:raise ValueError('PAC_UNSEALED_TRANSITION_REQUIRES_RECONCILIATION')
    s=seed(c)
    b=legacy['balances']
    def sleeve(x):
        result={'cash':float(x['cash_eur']),'units':float(x['units']),'basis':float(x['basis_eur'])}
        if any(not math.isfinite(v) or v<0 for v in result.values()):raise ValueError('INVALID_PAC_BALANCE')
        return result
    s['core']=sleeve(b['CORE']);s['sat']=sleeve(b['SATELLITE']);bond=sleeve(b['BOND'])
    s.update(def_cash=bond['cash'],def_units=bond['units'],def_basis=bond['basis'])
    if bool(s['core']['units'])!=bool(signal['core_in']) or bool(s['sat']['units'])!=bool(signal['satellite_in']):
        raise ValueError('PAC_HOLDINGS_SIGNAL_MISMATCH')
    if signal['core_in'] and (s['def_cash']>1e-8 or s['def_units']>0):
        raise ValueError('PAC_DEFENSIVE_BALANCE_REQUIRES_RECONCILIATION')
    s['stamp']=float(legacy['stamp_accrued_eur'])
    s['contributions']=float(c['initial_eur'])+sum(float(x['amount_eur']) for x in legacy['contributions'])
    s['month']=legacy['last_deposit_month']
    s['last_session']=day
    s['last_nav']=float(legacy['nav'][-1]['nav_eur'])
    s['twr']=float(legacy['nav'][-1]['twr_index'])
    px=float(legacy['last_quotes']['EQUITY'])
    bp=legacy['last_quotes'].get('BOND')
    if not math.isfinite(px) or px<=0 or (s['def_units'] and (bp is None or not math.isfinite(float(bp)) or float(bp)<=0)):
        raise ValueError('INVALID_PAC_SEED_MARK')
    nav=s['core']['cash']+s['sat']['cash']+s['core']['units']*px+s['sat']['units']*px+s['def_cash']+s['def_units']*float(bp or 0.)-s['stamp']
    cash=s['core']['cash']+s['sat']['cash']+s['def_cash']
    if not math.isclose(nav,s['last_nav'],rel_tol=0,abs_tol=1e-5) or not math.isclose(cash,legacy['cash_eur'],rel_tol=0,abs_tol=1e-5):
        raise ValueError('PAC_SEED_NAV_OR_CASH_MISMATCH')
    if not math.isfinite(s['stamp']) or s['stamp']<0 or digest(original)!=digest(legacy):raise ValueError('PAC_SEED_MUTATED')
    return {'mode':'PAC_EXACT_ACCOUNTING_RESEARCH_SEED_ONLY','source_commit':source_commit,'source_blob':source_blob,
            'source_ledger_sha256':digest(legacy),'archived_orders_sha256':digest(legacy['orders']),
            'archived_nav_sha256':digest(legacy['nav']),'archived_contributions_sha256':digest(legacy['contributions']),
            'archived_order_count':len(legacy['orders']),'session':day,'source_signal':copy.deepcopy(signal),
            'state':s,'source_nav_eur':s['last_nav'],'reconstructed_nav_eur':nav,'nav_rounding_delta_eur':nav-s['last_nav'],
            'cash_eur':cash,'contributed_eur':s['contributions'],'release_authorized':False,
            'real_money_orders':0,'remaining_gate':'CAUSAL_PAPER_CONDITIONAL_EXECUTION_AND_ACCOUNTING_POLICY'}
