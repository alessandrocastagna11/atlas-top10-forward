"""Bounded real-provider cross-sectional and multi-session diagnostics."""
import csv
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from .provider_probe import (INSIGHTS, NY, ProbeError, alpaca, epoch_day, fetch,
                             insights, massive, positive, reference, safely)

# Historical observations, not prospective data and not PIT reconstruction.
DAYS = ("2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04")
# Additional candidate codes, not a certified listing crosswalk.
EXTRA = {
    "9984.T": ("TSE:9984", "JPY", "Asia/Tokyo"),
    "8306.T": ("TSE:8306", "JPY", "Asia/Tokyo"),
    "6501.T": ("TSE:6501", "JPY", "Asia/Tokyo"),
    "3690.HK": ("HKEX:3690", "HKD", "Asia/Hong_Kong"),
    "1299.HK": ("HKEX:1299", "HKD", "Asia/Hong_Kong"),
    "ALV.DE": ("XETR:ALV", "EUR", "Europe/Berlin"),
    "ENI.MI": ("MIL:ENI", "EUR", "Europe/Rome"),
    "UCG.MI": ("MIL:UCG", "EUR", "Europe/Rome"),
    "HDFCBANK.NS": ("NSE:HDFCBANK", "INR", "Asia/Kolkata"),
    "INFY.NS": ("NSE:INFY", "INR", "Asia/Kolkata"),
}

def candidate_symbols(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    # ACWI recorded roster is not historical point-in-time; identities unqualified.
    symbols = {r["symbol"].strip() for r in rows if r["country"] == "United States"
               and r["currency"] == "USD"
               and re.fullmatch(r"[A-Z][A-Z0-9-]{0,9}", r["symbol"].strip())}
    return sorted(symbols), len(rows)

def vendor_raw(obj, symbols, day):
    if obj.get("status") not in ("OK", "DELAYED") or not isinstance(obj.get("results"), list):
        raise ProbeError("INVALID_OR_EMPTY_RESPONSE")
    mapping = {("BRK.B" if s == "BRK-B" else s): s for s in symbols}
    rows = {}
    for item in obj["results"]:
        s = mapping.get(item.get("T"))
        if s is None:
            continue
        if s in rows:
            raise ProbeError("DUPLICATE_SYMBOL")
        if epoch_day(item.get("t"), NY) == day:
            rows[s] = positive(item.get("c"))
    return rows

def compare_day(day, active, candidates, legacy, token, key, secret, get=fetch):
    if not token or not key or not secret:
        return {"session": day, "status": "NOT_CONFIGURED"}
    symbols = sorted(set(active) | set(candidates))
    obj = get("https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/"+day,
              {"adjusted":"false", "include_otc":"false"}, {"Authorization":"Bearer "+token})
    rows = vendor_raw(obj, symbols, day)
    q = {"close_eur": rows, "ticker_price_dates": {s: day for s in rows},
         "fx_units_per_eur_asof": {"USD":1}}
    # Batch cap keeps request URLs bounded; no raw vendor prices are emitted.
    outcomes = {}
    request_count = 0
    for start in range(0, len(symbols), 100):
        result = alpaca(symbols[start:start+100], day, q, key, secret, get)
        outcomes.update(result["symbols"])
        request_count += result["requests"]
    def stats(group):
        return {"requested":len(group), "massive_exact_session":sum(s in rows for s in group),
                "counts":dict(Counter(outcomes[s] for s in group)),
                "exceptions":{s:outcomes[s] for s in group if outcomes[s]!="WITHIN_1_PERCENT"}}
    report = {"session":day,"status":"DIAGNOSTIC_ONLY","active":stats(active),
              "massive_requests":1, "alpaca_requests":request_count}
    if candidates:
        report["candidate_ticker_probe"] = stats(candidates)
    if legacy is not None:
        # Reuse the grouped response; compare only archived matching reference symbols.
        refs = [s for s in active if reference(legacy,s,day,"USD") is not None]
        m = massive(refs,day,legacy,token,lambda *a: obj)
        report["massive_vs_legacy"] = {"requested":len(refs),"counts":m["counts"]}
    return report

def run(forward, roster):
    status = json.loads((forward/"latest_status.json").read_text())
    q = json.loads((forward/"latest_quotes.json").read_text())
    if status["decision_session"] != DAYS[-1] or q["decision_session"] != DAYS[-1]:
        raise RuntimeError("Unexpected frozen reference")
    audit = status["local_eod_quote_audit"]
    expected, unknown = audit["expected_session_by_symbol"], set(audit["calendar_unverified"])
    active = sorted(s for s in expected if "." not in s and s not in unknown)
    candidates, roster_rows = candidate_symbols(roster)
    env = os.environ
    us = []
    for day in DAYS:
        try:
            result = compare_day(day, active, candidates if day==DAYS[-1] else [],
                                 q if day==DAYS[-1] else None, env.get("MASSIVE_API_KEY"),
                                 env.get("ALPACA_API_KEY"),env.get("ALPACA_SECRET_KEY"))
        except ProbeError as exc:
            result = {"session":day,"status":str(exc)}
        us.append(result)
        if result["status"] in ("HTTP_401","HTTP_403","HTTP_429","NOT_CONFIGURED"):
            break
    international = safely(lambda: insights(expected, unknown, q,
                env.get("INSIGHTS_API_KEY") or env.get("INSIGHTSENTRY_API_KEY"),
                mapping={**INSIGHTS,**EXTRA},cap=20))
    return {"state":"EXECUTION_BLOCKED","scope":"HISTORICAL_DIAGNOSTIC_NOT_PIT",
            "observed_at":datetime.now(timezone.utc).isoformat(),
            "roster_rows":roster_rows,"candidate_us_tickers":len(candidates),
            "active_us_tickers":len(active),"us":us,"international":international}

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
