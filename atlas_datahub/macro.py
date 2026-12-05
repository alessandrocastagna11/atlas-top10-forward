"""Isolated health check of the original PAC macro inputs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from math import isfinite


def _numeric(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and isfinite(value)


def _series(values, breadth):
    result = {}
    for month, value in values.items():
        if date.fromisoformat(month + "-01").isoformat()[:7] != month:
            raise ValueError("Noncanonical macro observation month")
        if breadth:
            valid = isinstance(value, (tuple, list)) and len(value) == 6 and all(map(_numeric, value))
        else:
            valid = _numeric(value)
        if not valid:
            raise ValueError("Invalid macro value")
        result[month] = value
    return result


def capture_original(store, pac, config, session, *, clock=lambda: datetime.now(timezone.utc)):
    """Read exact original inputs without running PAC or replacing its cache."""
    session = date.fromisoformat(session).isoformat()
    required_month = pac.previous_month_key(session)
    breadth_months = int(config["breadth_return_months"])
    minimum_history = int(config["stress_min_history_months"])
    if min(breadth_months, minimum_history) < 1:
        raise ValueError("Macro history must be positive")
    sources = {
        "AAA": ("fred", lambda: pac.fred_monthly("AAA")),
        "BAA": ("fred", lambda: pac.fred_monthly("BAA")),
        "GS10": ("fred", lambda: pac.fred_monthly("GS10")),
        "FF_RF": ("ken_french", pac.french_daily_rf_monthly),
        "FF_BREADTH": ("ken_french", pac.french_six_monthly),
    }

    def collect(name, source, fetch):
        try:
            values = _series(fetch(), name == "FF_BREADTH")
        except Exception as error:
            # The diagnostic reports a bounded identifier without URLs or response content.
            return {}, {"source": source, "status": "DEGRADED_PROVIDER",
                        "error_type": type(error).__name__}, None
        observed = clock().isoformat()
        eligible = {month: value for month, value in values.items() if month <= required_month}
        status = "HEALTHY" if required_month in eligible else "MACRO_DEGRADED"
        return eligible, {
            "source": source, "status": status, "observed_at": observed,
            "latest_eligible_month": max(eligible, default=None), "observed_months": len(eligible),
        }, observed

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {name: pool.submit(collect, name, *args) for name, args in sources.items()}
    curves, statuses, references = {}, {}, {}
    for name, future in futures.items():
        curve, status, observed = future.result()
        curves[name], statuses[name] = curve, status
        if not curve:
            continue
        references[name] = store.observe({
            "instrument": "macro:" + name, "provider": status["source"],
            "session": session, "available_at": observed, "kind": "MACRO_ORIGINAL_HISTORY",
            "values": curve, "historical_pit_certified": False,
        }, "HEALTHY")

    breadth_required = {pac.add_months(required_month, -i) for i in range(breadth_months)}
    shared_credit = curves["AAA"].keys() & curves["BAA"].keys()
    shared_rates = curves["GS10"].keys() & curves["FF_RF"].keys()
    coverage = {
        "credit": required_month in shared_credit and len(shared_credit) >= max(minimum_history, 4),
        "rates": required_month in shared_rates and len(shared_rates) >= minimum_history,
        "breadth": breadth_required <= curves["FF_BREADTH"].keys(),
    }
    manifest = {
        "schema_version": 2, "mode": "SHADOW_PAC_ORIGINAL_MACRO", "state": "EXECUTION_BLOCKED",
        "session": session, "cutoff": clock().isoformat(), "required_month": required_month,
        "sources": statuses, "component_coverage": coverage, "observations": references,
        "macro_state": "INPUTS_OBSERVED" if all(coverage.values()) else "MACRO_DEGRADED",
        "historical_pit_certified": False,
    }
    return store.publish_native(manifest)
