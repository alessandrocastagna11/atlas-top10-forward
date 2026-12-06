"""Read-only, bounded provider qualification. Never used for decisions."""
import json
import math
import os
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
# Explicit candidate codes, not a certified crosswalk. No GBP/GBp ambiguity.
INSIGHTS = {
    "7203.T": ("TSE:7203", "JPY", "Asia/Tokyo"),
    "6758.T": ("TSE:6758", "JPY", "Asia/Tokyo"),
    "0700.HK": ("HKEX:700", "HKD", "Asia/Hong_Kong"),
    "9988.HK": ("HKEX:9988", "HKD", "Asia/Hong_Kong"),
    "SAP.DE": ("XETR:SAP", "EUR", "Europe/Berlin"),
    "SIE.DE": ("XETR:SIE", "EUR", "Europe/Berlin"),
    "ENEL.MI": ("MIL:ENEL", "EUR", "Europe/Rome"),
    "ISP.MI": ("MIL:ISP", "EUR", "Europe/Rome"),
    "RELIANCE.NS": ("NSE:RELIANCE", "INR", "Asia/Kolkata"),
    "TCS.NS": ("NSE:TCS", "INR", "Asia/Kolkata"),
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class ProbeError(Exception):
    pass

def fetch(url, params, headers, opener=None):
    opener = opener or build_opener(NoRedirect()).open
    try:
        with opener(Request(url + "?" + urlencode(params), headers=headers), timeout=15) as response:
            data = response.read(16_000_001)
        if len(data) > 16_000_000:
            raise ProbeError("PAYLOAD_LIMIT")
        obj = json.loads(data)
        if not isinstance(obj, dict):
            raise ProbeError("INVALID_SCHEMA")
        return obj
    except HTTPError as exc:
        raise ProbeError("HTTP_" + str(exc.code)) from None
    except (URLError, TimeoutError, OSError):
        raise ProbeError("TRANSPORT_ERROR") from None
    except (ValueError, UnicodeError):
        raise ProbeError("INVALID_JSON") from None

def positive(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProbeError("INVALID_PRICE")
    if not math.isfinite(value) or value <= 0:
        raise ProbeError("INVALID_PRICE")
    return float(value)

def epoch_day(value, zone):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ProbeError("INVALID_TIME")
    try:
        seconds = value / 1000 if value > 100_000_000_000 else value
        return datetime.fromtimestamp(seconds, timezone.utc).astimezone(zone).date().isoformat()
    except (ValueError, OverflowError, OSError):
        raise ProbeError("INVALID_TIME") from None

def reference(q, ticker, day, currency):
    keys = [k for k in (ticker, "G::" + ticker)
            if k in q["close_eur"] and q["ticker_price_dates"].get(k) == day]
    if not keys:
        return None
    values = [positive(q["close_eur"][k]) for k in keys]
    if max(values) / min(values) - 1 > 1e-8:
        return None
    return values[0] * positive(q["fx_units_per_eur_asof"][currency])

def compare(value, ref):
    value = positive(value)
    if ref is None:
        return "NO_REFERENCE"
    return "WITHIN_1_PERCENT" if abs(value / positive(ref) - 1) <= .01 else "REVIEW_DIFFERENCE"

def massive(symbols, day, q, token, get=fetch):
    if not token:
        return {"status": "NOT_CONFIGURED", "requested": len(symbols), "requests": 0}
    obj = get("https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/" + day,
              {"adjusted": "false", "include_otc": "false"},
              {"Authorization": "Bearer " + token})
    if obj.get("status") not in ("OK", "DELAYED") or not isinstance(obj.get("results"), list):
        raise ProbeError("INVALID_OR_EMPTY_RESPONSE")
    rows = {}
    mapped = {("BRK.B" if s == "BRK-B" else s): s for s in symbols}
    for row in obj["results"]:
        ticker = mapped.get(row.get("T"))
        if ticker is not None:
            if ticker in rows:
                raise ProbeError("DUPLICATE_SYMBOL")
            rows[ticker] = row
    out = {}
    for ticker in symbols:
        row = rows.get(ticker)
        if row is None:
            out[ticker] = "MISSING"
        else:
            try:
                if epoch_day(row.get("t"), NY) != day:
                    raise ProbeError("SESSION_MISMATCH")
                out[ticker] = compare(row.get("c"), reference(q, ticker, day, "USD"))
            except ProbeError as exc:
                out[ticker] = str(exc)
    return summarize(out, 1, "GROUPED_RAW_DAILY_DIAGNOSTIC")

def alpaca(symbols, day, q, key, secret, get=fetch):
    if not key or not secret:
        return {"status": "NOT_CONFIGURED", "requested": len(symbols), "requests": 0}
    start = datetime.combine(date.fromisoformat(day), datetime.min.time(), NY)
    end = start + timedelta(days=1)
    # Explicit US class-share convention; do not merge different listings.
    mapped = {("BRK.B" if s == "BRK-B" else s): s for s in symbols}
    params = {"symbols": ",".join(mapped), "timeframe": "1Day", "feed": "sip",
              "adjustment": "raw", "start": start.isoformat(), "end": end.isoformat(), "limit": 1000}
    headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
    rows, seen = {}, set()
    requests = 0
    while True:
        if requests >= 5:
            raise ProbeError("PAGINATION_LIMIT")
        obj = get("https://data.alpaca.markets/v2/stocks/bars", params, headers)
        requests += 1
        if not isinstance(obj.get("bars"), dict):
            raise ProbeError("INVALID_SCHEMA")
        for ticker, bars in obj["bars"].items():
            if ticker in mapped:
                rows.setdefault(ticker, []).extend(bars)
        page = obj.get("next_page_token")
        if not page:
            break
        if page in seen:
            raise ProbeError("DUPLICATE_PAGE")
        seen.add(page)
        params["page_token"] = page
    out = {}
    for vendor, ticker in mapped.items():
        try:
            valid = []
            for row in rows.get(vendor, []):
                t = datetime.fromisoformat(row["t"].replace("Z", "+00:00"))
                if t.tzinfo is None:
                    raise ProbeError("INVALID_TIME")
                if t.astimezone(NY).date().isoformat() == day:
                    valid.append(row)
            if not valid:
                out[ticker] = "MISSING"
            elif len(valid) != 1:
                out[ticker] = "DUPLICATE_SESSION"
            else:
                out[ticker] = compare(valid[0].get("c"), reference(q, ticker, day, "USD"))
        except (ProbeError, ValueError, KeyError, TypeError) as exc:
            out[ticker] = str(exc) if isinstance(exc, ProbeError) else "INVALID_SCHEMA"
    return summarize(out, requests, "SIP_RAW_DAILY_DIAGNOSTIC")

def insights(expected, unknown, q, token, get=fetch, pause=time.sleep, *, mapping=None, cap=10):
    if not 1 <= cap <= 20:
        raise ValueError('Invalid diagnostic request cap')
    targets = {s: v for s, v in (mapping or INSIGHTS).items() if s in expected or s in unknown}
    if not token:
        return {"status": "NOT_CONFIGURED", "requested": len(targets), "requests": 0}
    out, requests = {}, 0
    for ticker, (code, currency, tz) in targets.items():
        if requests >= cap:
            out[ticker] = "BUDGET_EXHAUSTED"
            continue
        if requests:
            # Free plan: 5 requests per minute. Leave margin between calls.
            pause(13)
        requests += 1
        try:
            obj = get("https://api.insightsentry.com/v3/symbols/" + quote(code, safe="") + "/series",
                      {"bar_type": "day", "bar_interval": 1, "dp": 10, "extended": "false",
                       "split": "false", "dadj": "false"},
                      {"Authorization": "Bearer " + token})
            if obj.get("code") != code or obj.get("bar_type") != "1D" or not isinstance(obj.get("series"), list):
                raise ProbeError("INVALID_OR_UNCONFIRMED_SCHEMA")
            # Indian venues remain blocked even when a price is returned.
            if ticker in unknown:
                out[ticker] = "CALENDAR_UNVERIFIED_DATA_PRESENT" if obj["series"] else "MISSING"
                continue
            day = expected[ticker]
            # Daily bar labeling convention still needs independent verification.
            valid = [r for r in obj["series"] if epoch_day(r.get("time"), ZoneInfo(tz)) == day]
            if not valid:
                out[ticker] = "MISSING_EXPECTED_SESSION"
            elif len(valid) != 1:
                out[ticker] = "DUPLICATE_SESSION"
            else:
                out[ticker] = compare(valid[0].get("close"), reference(q, ticker, day, currency))
        except (ProbeError, ValueError, KeyError, TypeError) as exc:
            out[ticker] = str(exc) if isinstance(exc, ProbeError) else "INVALID_SCHEMA"
            if out[ticker] in ("HTTP_401", "HTTP_429"):
                break
    for ticker in targets:
        out.setdefault(ticker, "NOT_ATTEMPTED_CIRCUIT_OPEN")
    return summarize(out, requests, "CANDIDATE_CROSSWALK_RAW_DAILY_UNCERTIFIED")

def summarize(out, requests, basis):
    return {"status": "DIAGNOSTIC_ONLY", "requested": len(out), "requests": requests,
            "basis": basis, "counts": dict(Counter(out.values())), "symbols": out}

def safely(call):
    try:
        return call()
    except ProbeError as exc:
        return {"status": str(exc)}
    except (KeyError, TypeError, ValueError, AttributeError):
        return {"status": "INVALID_SCHEMA"}

def run(forward):
    status = json.loads((forward / "latest_status.json").read_text())
    q = json.loads((forward / "latest_quotes.json").read_text())
    day = status["decision_session"]
    audit = status["local_eod_quote_audit"]
    expected = audit["expected_session_by_symbol"]
    unknown = set(audit["calendar_unverified"])
    if day != q["decision_session"] or q["price_model"] != "RAW_UNADJUSTED_EUR_LAST_COMPLETED_PER_EXCHANGE_CLOSE":
        raise RuntimeError("Reference snapshot mismatch")
    # Only audited no-suffix US listings with matching session and local reference.
    symbols = sorted(s for s, d in expected.items() if "." not in s and d == day
                     and s not in unknown and reference(q, s, day, "USD") is not None)
    if not symbols:
        raise RuntimeError("No reference symbols")
    return {"state": "EXECUTION_BLOCKED", "session": day,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "scope": "FROZEN_LEGACY_REFERENCE_DIAGNOSTIC_NO_PRICE_PUBLICATION",
            "legacy_audit_count": len(expected), "us_reference_count": len(symbols),
            "providers": {
                "massive": safely(lambda: massive(symbols, day, q, os.getenv("MASSIVE_API_KEY"))),
                "alpaca": safely(lambda: alpaca(symbols, day, q, os.getenv("ALPACA_API_KEY"), os.getenv("ALPACA_SECRET_KEY"))),
                "insightsentry": safely(lambda: insights(expected, unknown, q, os.getenv("INSIGHTS_API_KEY") or os.getenv("INSIGHTSENTRY_API_KEY"))),
            }}

if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True))
