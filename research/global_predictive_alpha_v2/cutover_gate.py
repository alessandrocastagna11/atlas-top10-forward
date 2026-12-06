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
    allowed=set(request["preserve_pending_ids"])
    require(set(state["pending"]).issubset(allowed),"Unexpected new legacy pending order")
    require(all(o["id"] in allowed for o in state["orders"][len(base):]),
            "Unexpected new legacy fill during migration")
    return True

def prepare_seed(state,signal,references):
    """No synthetic conversion until all raw marks and obligations reconcile."""
    if state["pending"]:return {"status":"WAITING_PREEXISTING_PENDING_ORDERS",
            "pending_ids":sorted(state["pending"]),"release_authorized":False}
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
        seed=bridge(state,symbols,adjusted,day,0,verified=True)
    except ValueError as exc:
        return {"status":"BLOCKED_SEED_RECONCILIATION","reason":str(exc),"release_authorized":False}
    seed.update(status="SEED_RECONCILED_NOT_PROMOTED",producer_commit=signal["producer_commit"],
                source_archive_sha256=signal["archive_sha256"])
    return seed
