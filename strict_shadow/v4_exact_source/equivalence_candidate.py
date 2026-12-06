"""Research candidate: use the frozen historical tax-aware simulator instead
of the approximate close ledger. Never write the operational account.

Migration is intentionally cash-only, explicit and prospective. A nonempty
lot inventory requires a separately validated state importer.
"""
from __future__ import annotations
import datetime as dt, json, math, hashlib
from pathlib import Path
import pandas as pd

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
        # A separate target/weight fingerprint audit is mandatory before release.
    return True

def evaluate(model,meta,state,first_session,asof,proofs):
    import live_model as lm
    import run_live as rl
    from dataclasses import replace
    cash=validate_seed(state)
    if first_session<=state['last_valuation_session']:
        raise ValueError('CANDIDATE_MUST_START_AFTER_LEGACY_VALUATION')
    if asof<first_session:
        return {'status':'AWAITING_FIRST_PROSPECTIVE_SESSION','real_money_orders':0}
    cfg=replace(model.bundle['cfg'],target_volatility=lm.inc.TARGET_VOL,max_positions=10,
        default_slippage_bps_per_side=lm.inc.SLIPPAGE_BPS)
    if cfg.minimum_trade_eur!=500 or cfg.rebalance_band_weight!=.06 or cfg.minimum_holding_calendar_days!=35:
        raise ValueError('UNEXPECTED_TRADE_CONSTRAINTS')
    choose,alloc,_,_=model.callbacks(None)
    policy=lm.t9.ExecutionPolicy(name=f'corrected_coreband{lm.inc.CORE_BAND}',core_risk_band_weight=lm.inc.CORE_BAND)
    result=lm.live_sim.simulate_tax_aware(model.features,model.path_score,model.eligible,model.membership,
        model.pr_regime,model.cash_rate,None,cfg,model.raw,first_session,cash,
        'UNIFIED_REGION_THRESHOLD_ROTATE',model.tax,weekly_risk_overlay=model.pr_t8,
        bear_floor=model.bear_floor,execution_policy=policy,cash_reserve_fraction=lm.inc.CASH_RESERVE,
        name_selector=choose,target_weight_builder=alloc,liquidate_on_final_session=False)
    rows=rl.serialize(result)
    verify_execution(rows,proofs,first_session,asof)
    return {'status':'RESEARCH_REPLAY_ONLY_TARGET_ATTESTATION_PENDING',
        'nav_net_liquidation_eur':float(result.equity.iloc[-1]),'orders':len(rows),
        'fees_eur':float(result.total_fees_eur),'cash_interest_tax_eur':float(result.interest_tax_eur),
        'stamp_eur':float(result.stamp_duty_eur),'real_money_orders':0,
        'release_authorized':False,'first_session':first_session,'asof':asof}
