"""Research-only Alpha raw-custody -> adjusted total-return unit bridge.

A migrated synthetic account is NOT an executable-share portfolio. No order
may be emitted from this module. Preserve raw order/lot history separately,
and require full mark and corporate-action verification before a future release.
"""
from __future__ import annotations
import copy,hashlib,json,math
import numpy as np
from .forward_kernel import empty_state,serialize

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def bridge(ledger,symbols,adjusted_marks,session,session_index,*,verified=False,allow_deferred_stamp=False):
    """Produce a synthetic candidate seed only, with identical marked wealth.

    adjusted_marks contains verified *same-session EUR* total-return prices.
    Old raw quantity, execution history, basis and tax liabilities are preserved
    in the immutable source ledger. The candidate pays already accrued stamp
    from cash once; never silently scales existing raw shares.
    """
    if not verified:raise ValueError('EXPLICIT_MARK_VERIFICATION_REQUIRED')
    if ledger['pending']:raise ValueError('PENDING_ORDERS_MUST_SETTLE_FIRST')
    if ledger.get('last_signal_session')!=session:raise ValueError('SEED_SESSION_MISMATCH')
    if len(set(symbols))!=len(symbols) or session_index<0:raise ValueError('INVALID_SEED_INDEX')
    original=copy.deepcopy(ledger)
    year=int(session[:4])
    if not 2000<=year<2040:raise ValueError('UNSUPPORTED_TAX_YEAR')
    cash=float(ledger['cash_eur']);stamp=float(ledger['stamp_eur'])
    if not all(math.isfinite(x) and x>=0 for x in (cash,stamp)) or (stamp>cash and not allow_deferred_stamp):
        raise ValueError('ACCRUED_STAMP_REQUIRES_EXPLICIT_RECONCILIATION')
    paid=min(cash,stamp);deferred=stamp-paid
    state=empty_state(len(symbols),cash-paid)
    state['last_index']=session_index;state['orders']=len(ledger['orders'])
    positions=ledger['positions']
    gross=cash;net_proceeds=0.;gains=0.;conversion={}
    for symbol,p in positions.items():
        if symbol not in symbols or p['mark_session']!=session or symbol not in adjusted_marks:
            raise ValueError('MISSING_OR_STALE_HELD_MARK_'+symbol)
        qty,raw,basis,adj=map(float,(p['quantity'],p['mark_eur'],p['cost_eur'],adjusted_marks[symbol]))
        if not all(math.isfinite(v) and v>0 for v in (qty,raw,basis,adj)):
            raise ValueError('INVALID_HELD_MARK_'+symbol)
        j=symbols.index(symbol)
        state['q'][j]=qty*raw/adj;state['basis'][j]=basis;state['last'][j]=adj
        state['bad'][j]=int(p['rank_misses']);state['entered'][j]=session_index
        if state['bad'][j]<0:raise ValueError('INVALID_RANK_MISSES')
        value=qty*raw;gross+=value;proceeds=max(0.,value*.999-1)
        net_proceeds+=proceeds;gains+=proceeds-basis
        conversion[symbol]={'raw_quantity':qty,'raw_mark_eur':raw,'adjusted_mark_eur':adj,
            'synthetic_units':state['q'][j],'basis_eur':basis,'market_value_eur':value}
    available=0.
    for vintage,v in ledger['loss_eur_by_year'].items():
        y=int(vintage);amount=float(v)
        if not math.isfinite(amount) or amount<0 or y>year:raise ValueError('INVALID_LOSS_VINTAGE')
        if year-4<=y<=year:
            if y<2000:raise ValueError('UNSUPPORTED_LOSS_VINTAGE')
            state['loss'][y-2000]=amount;available+=amount
    old_net=cash+net_proceeds-.26*max(0.,gains-available)-stamp
    values=state['q']*state['last']
    proc=np.where(state['q']>0,np.maximum(0.,values*.999-1),0.)
    new_net=state['cash']+float(proc.sum())-.26*max(0.,float((proc-state['basis']).sum())-available)-deferred
    new_gross=state['cash']+float(values.sum())-deferred
    if not math.isclose(new_net,old_net,rel_tol=1e-12,abs_tol=1e-8) or not math.isclose(new_gross,gross-stamp,rel_tol=1e-12,abs_tol=1e-8):
        raise ValueError('MIGRATION_NAV_RECONCILIATION_FAILED')
    if fingerprint(original)!=fingerprint(ledger):raise ValueError('SOURCE_LEDGER_MUTATED')
    return {'mode':'SYNTHETIC_TOTAL_RETURN_RESEARCH_SEED_ONLY','source_ledger_sha256':fingerprint(original),
        'source_orders_sha256':fingerprint(original['orders']),'session':session,'symbols':symbols,
        'state':serialize(state),'conversion':conversion,'stamp_paid_in_seed_eur':paid,
        'legacy_stamp_liability_eur':deferred,'stamp_policy':'SEGREGATED_LEGACY_LIABILITY_NO_UNIT_OR_TAX_BASIS_CHANGE',
        'old_nav_net_eur':old_net,'new_nav_net_eur':new_net,'gross_after_stamp_eur':new_gross,
        'nav_delta_eur':new_net-old_net,'real_money_orders':0,'release_authorized':False,
        'remaining_gate':('LEGACY_STAMP_SETTLEMENT_AND_PROSPECTIVE_EXECUTION_ATTESTATION_REQUIRED' if deferred else 'FROZEN_ADJUSTED_PRICE_ANCHOR_AND_PROSPECTIVE_EXECUTION_ATTESTATION_REQUIRED')}
