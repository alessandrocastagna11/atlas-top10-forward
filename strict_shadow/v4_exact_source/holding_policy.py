"""Prospective execution-policy cutover; never change a committed historical decision.

The relaxed research backtest retains the original selector's 35-day
position-age protection during ordinary rotation, but removes the extra
per-purchase-lot execution veto. FIFO accounting is not changed.
"""
from datetime import date

FLEX35_FROM = date(2026, 11, 30)
ROTATION_HOLD_DAYS = 35

def flex35(decision_date):
    return date.fromisoformat(str(decision_date)[:10]) >= FLEX35_FROM

def policy_metadata(asof):
    flexible = bool(asof is not None and flex35(asof))
    return {
        "holding_policy": "FLEX35_ROTATION_ONLY" if flexible else "LEGACY_ABSOLUTE_FIFO35",
        "holding_policy_effective_decision_date": FLEX35_FROM.isoformat(),
        "ordinary_rotation_min_hold_calendar_days": ROTATION_HOLD_DAYS,
        "absolute_lot_holding_calendar_days": 0 if flexible else ROTATION_HOLD_DAYS,
        "defensive_sales_exempt_from_lot_lock": flexible,
        "max_monthly_orders": None,
    }
