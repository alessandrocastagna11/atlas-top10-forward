"""Alpha PAPER cutover: settle previously published plans, do not create new
legacy plans. Prepare a verified synthetic-account seed, never auto-promote.
"""
from __future__ import annotations
import math
from .migration_bridge import bridge
from .preflight import require

MODE="PAPER_MIGRATION_DRAIN_ONLY"

def validate_request(request,state):
    require(request.get("mode")==MODE and request.get("real_money_authorized") is False,
            "Unexpected Alpha migration authorization")
    base=request["preserve_order_ids"]
    require([o["id"] for o in state["orders"]][:len(base)]==base,
            "Committed Alpha order prefix differs")
    pending_ids=request["preserve_pending_ids"]
    allowed=set(pending_ids)
    require(len(set(base))==len(base) and len(allowed)==len(pending_ids) and not set(base)&allowed,
            "Duplicate or overlapping Alpha migration authorization")
    filled=[o["id"] for o in state["orders"][len(base):]]
    waiting=set(state["pending"])
    cancelled=[o["id"] for o in state.get("cancellations",[]) if o["id"] in allowed]
    require(waiting.issubset(allowed),"Unexpected new legacy pending order")
    require(set(filled).issubset(allowed),"Unexpected new legacy fill during migration")
    outcomes=filled+list(waiting)+cancelled
    require(len(outcomes)==len(set(outcomes)) and set(outcomes)==allowed,
            "Sealed Alpha order lost or has multiple outcomes")
    return True

def stamp_reconciliation(state):
    """Report the existing liability without altering orders, cash or marks."""
    cash=float(state["cash_eur"]);stamp=float(state["stamp_eur"])
    require(math.isfinite(cash) and cash>=0 and math.isfinite(stamp) and stamp>=0,
            "Invalid Alpha cash or stamp obligation")
    reserved=sum(float(o.get("budget_eur",0)) for o in state["pending"].values()
                 if o.get("side")=="BUY")
    require(math.isfinite(reserved) and reserved>=0,"Invalid Alpha pending reservation")
    free=max(0.,cash-reserved)
    return {"cash_eur":cash,"reserved_buy_eur":reserved,"accrued_stamp_eur":stamp,
            "free_cash_eur":free,"stamp_shortfall_eur":max(0.,stamp-free)}

def prepare_seed(state,signal,references):
    """No synthetic conversion until all raw marks and obligations reconcile."""
    obligations=stamp_reconciliation(state)
    if state["pending"]:return {"status":"WAITING_PREEXISTING_PENDING_ORDERS",
            "pending_ids":sorted(state["pending"]),"stamp_reconciliation":obligations,"release_authorized":False}
    # The candidate can preserve a legacy stamp liability explicitly, but
    # a real forward release must still qualify the settlement policy.
    day=signal["session"]
    if state.get("last_signal_session")!=day:
        return {"status":"WAITING_VERIFIED_CURRENT_MARKS","release_authorized":False}
    symbols=sorted({x["symbol"] for x in signal["ranking"]}|set(state["positions"]))
    adjusted={}
    for s,pos in state["positions"].items():
        ref=references.get(s,{})
        if (ref.get("session")!=day or pos.get("mark_session")!=day or ref.get("carried_forward")
            or not math.isclose(float(ref.get("eur",0)),pos["mark_eur"],rel_tol=1e-10,abs_tol=1e-8)
            or not math.isfinite(float(ref.get("adjusted_eur",0))) or ref.get("adjusted_eur",0)<=0):
            return {"status":"BLOCKED_RAW_ADJUSTED_MARK_RECONCILIATION","symbol":s,
                    "release_authorized":False}
        adjusted[s]=ref["adjusted_eur"]
    try:
        seed=bridge(state,symbols,adjusted,day,0,verified=True,allow_deferred_stamp=True)
    except ValueError as exc:
        return {"status":"BLOCKED_SEED_RECONCILIATION","reason":str(exc),"release_authorized":False}
    seed.update(status="SEED_RECONCILED_WITH_LIABILITY_NOT_PROMOTED" if seed["legacy_stamp_liability_eur"]>0 else "SEED_RECONCILED_NOT_PROMOTED",
                producer_commit=signal["producer_commit"],stamp_reconciliation=obligations,
                source_archive_sha256=signal["archive_sha256"])
    return seed
