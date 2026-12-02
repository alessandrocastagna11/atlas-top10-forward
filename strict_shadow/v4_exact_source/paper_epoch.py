"""Temporal boundary for a prospectively restarted PAPER account."""

import datetime as dt


def permits(simulation, session, recorded_at):
    if not simulation:
        return True
    if not session or not recorded_at:
        return False
    decision = dt.date.fromisoformat(str(session)[:10])
    start = dt.date.fromisoformat(simulation["first_decision_session"])
    recorded = dt.datetime.fromisoformat(recorded_at)
    created = dt.datetime.fromisoformat(simulation["created_at"])
    if recorded.utcoffset() is None or created.utcoffset() is None:
        raise ValueError("PAPER restart requires timezone-aware evidence")
    return decision >= start and recorded >= created
