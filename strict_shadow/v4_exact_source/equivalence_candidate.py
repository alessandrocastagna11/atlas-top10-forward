"""Confidence70 controlled equivalence candidate, PAPER only.

Reuses the original RegionSlotAtlas and T9 cash/tax calculations.
The original frozen research engine remains untouched. This module never
writes the operational state, and never authorizes fills from old previews.
"""
from __future__ import annotations
import datetime as dt, json, math, hashlib
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
import pandas as pd
import numpy as np

def validate_seed(state):
    if state.get('real_money_authorized') is not False:
        raise ValueError('PAPER_ONLY_REQUIRED')
    if state.get('holdings') or state.get('orders') or state.get('pending'):
        raise ValueError('NONEMPTY_OR_PENDING_LEDGER_REQUIRES_MIGRATION')
    cash=float(state['cash_eur'])
    if not math.isfinite(cash) or cash<=0 or not math.isclose(cash,float(state['last_nav_eur']),abs_tol=1e-8):
        raise ValueError('CASH_NAV_MISMATCH')
    return cash

def verify_execution(rows,proofs,first_session,asof):
    for row in rows:
        decision=str(row['decision_date'])[:10]
        execution=str(row['date'])[:10]
        if not first_session<=execution<=asof or decision>=execution or row.get('reason')=='end_of_test':
            raise ValueError('INVALID_OR_RETROACTIVE_EXECUTION')
        proof=proofs.get(decision,{})
        if proof.get('market_data_first_observed_before_open') is not True or proof.get('execution_session')!=execution:
            raise ValueError('MISSING_PREOPEN_PROOF')
    return True

def inputs(model, minimum=500):
    import live_model as lm
    cfg=replace(model.bundle['cfg'],target_volatility=lm.inc.TARGET_VOL,max_positions=10,
        default_slippage_bps_per_side=lm.inc.SLIPPAGE_BPS,minimum_trade_eur=minimum)
    if cfg.rebalance_band_weight!=.06 or cfg.minimum_holding_calendar_days!=35 or cfg.decision_interval_weeks!=5:
        raise ValueError('UNEXPECTED_TRADE_CONSTRAINTS')
    policy=lm.t9.ExecutionPolicy(name=f'corrected_coreband{lm.inc.CORE_BAND}',core_risk_band_weight=lm.inc.CORE_BAND)
    return cfg,policy

def calculate(model,start,cash,*,historical=False,minimum=500,seed=False,prior_count=0,terminal=False):
    import live_model as lm
    cfg,policy=inputs(model,minimum)
    choose,alloc,_,_=model.callbacks(None)
    args=(model.features,model.path_score,model.eligible,model.membership,
        model.pr_regime,model.cash_rate,None,cfg,model.raw,start,cash,
        'UNIFIED_REGION_THRESHOLD_ROTATE',model.tax)
    kw=dict(weekly_risk_overlay=model.pr_t8,bear_floor=model.bear_floor,
        execution_policy=policy,cash_reserve_fraction=lm.inc.CASH_RESERVE,
        name_selector=choose,target_weight_builder=alloc)
    if historical:
        if seed or prior_count or not terminal:raise ValueError('FROZEN_RESEARCH_REFERENCE_REQUIRES_ORIGINAL_SETTINGS')
        return lm.t9.simulate_tax_aware(*args,**kw)
    return lm.live_sim.simulate_tax_aware(*args,**kw,
        liquidate_on_final_session=terminal,weekly_core_entries=False,
        seed_cash_session=seed,prior_weekly_decisions=prior_count,
        minimum_normal_order_eur=600. if minimum==600 else 0.)

def compare_financial(reference,candidate):
    """No tolerance inflation. Compare the same execution policy, including
    terminal liquidation when testing the original reference. Lot age metadata
    is audited separately; only the monetary/trading columns are compared.
    """
    import run_live as rl
    a,b=rl.serialize(reference),rl.serialize(candidate)
    if len(a)!=len(b):raise AssertionError('ORDER_COUNT_DIFFERS')
    for x,y in zip(a,b):
        for k in x:
            if isinstance(x[k],(int,float)) and isinstance(y[k],(int,float)):
                if not math.isclose(x[k],y[k],rel_tol=1e-10,abs_tol=1e-8):
                    raise AssertionError('ORDER_FIELD_DIFFERS_'+k)
            elif x[k]!=y[k]:raise AssertionError('ORDER_FIELD_DIFFERS_'+k)
    pd.testing.assert_series_equal(reference.equity,candidate.equity,check_exact=False,rtol=1e-10,atol=1e-8)
    pd.testing.assert_series_equal(reference.exposure,candidate.exposure,check_exact=False,rtol=1e-10,atol=1e-10)
    fields=('total_fees_eur','estimated_slippage_eur','cash_interest_eur','total_traded_eur',
        'capital_gains_tax_eur','foreign_dividend_tax_eur','italian_dividend_tax_eur',
        'interest_tax_eur','stamp_duty_eur','gross_dividends_eur','gross_interest_eur',
        'losses_used_eur','losses_expired_eur','ending_loss_credit_nominal_eur','ending_loss_credit_usable_eur')
    for k in fields:
        if not math.isclose(float(getattr(reference,k)),float(getattr(candidate,k)),rel_tol=1e-10,abs_tol=1e-8):
            raise AssertionError('ACCOUNTING_DIFFERS_'+k)
    for k in ('allocations','tax_ledger'):
        pd.testing.assert_frame_equal(getattr(reference,k),getattr(candidate,k),check_exact=False,rtol=1e-10,atol=1e-8)
    return {'sessions':len(reference.equity),'orders':len(a),
        'max_nav_delta_eur':float((reference.equity-candidate.equity).abs().max()),
        'financial_fields_matched':list(fields),'allocations_match':True,'tax_ledger_match':True}

def model_audit(model,start,cash):
    # This research comparison tests the original financial core under
    # exactly matched rules. It does NOT certify historical PIT input data.
    import live_model as lm
    ref=calculate(model,start,cash,historical=True,terminal=True)
    with patch.object(lm.live_sim,'flex35',return_value=True):
        live=calculate(model,start,cash,terminal=True)
    matched=compare_financial(ref,live)
    # The operational profile is a separate comparison, not disguised parity.
    continuing=calculate(model,start,cash,minimum=500)
    guarded=calculate(model,start,cash,minimum=600)
    def metrics(x):
        return {'orders':len(x.orders),'nav_net_eur':float(x.equity.iloc[-1]),
            'cash_eur':float(x.paper_cash_eur),'cash_interest_eur':float(x.cash_interest_eur),
            'stamp_eur':float(x.stamp_duty_eur),'capital_tax_eur':float(x.capital_gains_tax_eur),
            'dividend_tax_eur':float(x.foreign_dividend_tax_eur+x.italian_dividend_tax_eur)}
    return {'matched_original_financial_core':matched,'continuing_original_parameters':metrics(continuing),
            'continuing_600_eur_normal_purchase_floor':metrics(guarded),
            'historical_pit_certified':False,'release_authorized':False}

def evaluate(model,meta,state,first_session,asof,proofs):
    """Prospective research candidate using the original W-FRI review phase.

    The legacy account is a frozen cash seed; no historical orders are copied
    into a different economic model. Actual target/market proofs must be
    qualified before any operational release.
    """
    import live_model as lm
    import run_live as rl
    cash=validate_seed(state)
    seed=state['last_valuation_session']
    if first_session<=seed:raise ValueError('CANDIDATE_MUST_START_AFTER_LEGACY_VALUATION')
    if asof<first_session:return {'status':'AWAITING_FIRST_PROSPECTIVE_SESSION','real_money_orders':0}
    index=model.features.close_eur.index
    if str(index[-1].date())!=asof:raise ValueError('MODEL_CUTOFF_MISMATCH')
    historical_map=lm.v1._weekly_execution_map(index,pd.Timestamp('2026-11-10'))
    prior_count=sum(d<=pd.Timestamp(seed) for d in historical_map)
    result=calculate(model,seed,cash,minimum=600,seed=True,prior_count=prior_count)
    rows=rl.serialize(result)
    verify_execution(rows,proofs,first_session,asof)
    return {'status':'RESEARCH_REPLAY_ONLY_TARGET_ATTESTATION_PENDING',
        'nav_net_liquidation_eur':float(result.equity.iloc[-1]),'orders':len(rows),
        'fees_eur':float(result.total_fees_eur),'cash_interest_tax_eur':float(result.interest_tax_eur),
        'stamp_eur':float(result.stamp_duty_eur),'real_money_orders':0,
        'release_authorized':False,'first_session':first_session,'asof':asof,
        'original_weekly_decisions_before_seed':prior_count}
