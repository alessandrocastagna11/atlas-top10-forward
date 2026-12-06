"""Yahoo Chart transport for exact-session shadow observations."""
import asyncio
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def select_daily_bar(sessions, timestamps, fields, adj, target):
    """Deduplicate only economically identical bars, never pick a conflicting close."""
    eligible=[i for i,d in enumerate(sessions) if d<=target]
    if not eligible:return None
    day=max(sessions[i] for i in eligible)
    indexes=[i for i in eligible if sessions[i]==day]
    def signature(i):
        return tuple((fields.get(k) or [])[i] if i<len(fields.get(k) or []) else None
                     for k in ('open','high','low','close','volume'))+(adj[i] if i<len(adj) else None,)
    if len(indexes)>1 and any(signature(i)!=signature(indexes[0]) for i in indexes[1:]):
        raise ValueError("Duplicate Yahoo session")
    return day,min(indexes,key=lambda i:timestamps[i]),len(indexes)


class Yahoo:
    name = "yahoo"

    def __init__(self, listings, normalize_currency, *, opener=urlopen, timeout=8):
        self.listings = listings
        self.normalize_currency = normalize_currency
        self.opener = opener
        self.timeout = timeout
        self.diagnostics = {}

    async def fetch(self, request):
        try:
            return await asyncio.to_thread(self._fetch, request)
        except (ValueError, KeyError, TypeError) as exc:
            # Static error codes only: never write raw provider response content.
            allowed={'Unexpected Yahoo listing','Unexpected Yahoo exchange timezone','Duplicate Yahoo session','Unsupported quote unit','Ambiguous Yahoo chart','Oversized Yahoo chart','Yahoo chart returned an error'}
            self.diagnostics[request.instrument]=str(exc) if str(exc) in allowed else type(exc).__name__
            raise

    def _fetch(self, request):
        listing = self.listings[request.instrument]
        ticker = listing["ticker"]
        target = date.fromisoformat(request.session)
        midnight = datetime.combine(target, time.min, timezone.utc)
        now = datetime.now(timezone.utc)
        # A rolling cache key lets a later run recheck a delayed Yahoo publication.
        upper = min(midnight + timedelta(days=2), now.replace(second=0, microsecond=0))
        params = urlencode({
            "period1": int((midnight - timedelta(days=2)).timestamp()),
            "period2": int(upper.timestamp()), "interval": "1d",
            "events": "div,splits", "includeAdjustedClose": "true",
        })
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}?{params}"
        query = Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Atlas DataHub shadow)",
            "Accept": "application/json", "Cache-Control": "no-cache",
        })
        with self.opener(query, timeout=self.timeout) as response:
            payload = response.read(2_000_001)
        observed = datetime.now(timezone.utc)
        if len(payload) > 2_000_000:
            raise ValueError("Oversized Yahoo chart")
        chart = json.loads(payload)["chart"]
        if chart.get("error"):
            raise ValueError("Yahoo chart returned an error")
        results = chart.get("result") or []
        if not results:
            return None
        if len(results) != 1:
            raise ValueError("Ambiguous Yahoo chart")
        series = results[0]
        meta = series["meta"]
        if meta["symbol"].upper() != ticker.upper() or meta["exchangeName"] != listing["exchange"]:
            raise ValueError("Unexpected Yahoo listing")
        zone = ZoneInfo(listing["timezone"])
        if meta["exchangeTimezoneName"] != zone.key:
            raise ValueError("Unexpected Yahoo exchange timezone")
        currency, scale = self.normalize_currency(meta["currency"])
        if scale not in (1, 0.01):
            raise ValueError("Unsupported quote unit")
        unit = "GBp" if scale == 0.01 else currency
        timestamps = series.get("timestamp") or []
        sessions = [datetime.fromtimestamp(ts, timezone.utc).astimezone(zone).date() for ts in timestamps]
        indicators = series["indicators"]
        fields = indicators["quote"][0]
        adj = (indicators.get("adjclose") or [{}])[0].get("adjclose") or []
        selected=select_daily_bar(sessions,timestamps,fields,adj,target)
        if selected is None:return None
        session,index,duplicates=selected
        if duplicates>1:self.diagnostics[request.instrument]="IDENTICAL_DAILY_BARS_COLLAPSED"
        raw_close = fields["close"][index]
        if raw_close is None:
            return None
        actions = {}
        for label in ("dividends", "splits"):
            actions[label] = [
                event for event in (series.get("events", {}).get(label) or {}).values()
                if datetime.fromtimestamp(event["date"], timezone.utc).astimezone(zone).date() == session
            ]
        adjusted_close = adj[index] if index < len(adj) else None
        return {
            "instrument": request.instrument, "ticker": ticker, "exchange": meta["exchangeName"],
            "mic": listing["mic"], "currency": currency, "unit": unit,
            "session": session.isoformat(), "available_at": observed.isoformat(),
            "observed_at": observed.isoformat(), "kind": "EOD", "raw_close": raw_close,
            "adjusted_close": adjusted_close,
            "price_basis": "YAHOO_VENDOR_CLOSE_AND_ADJUSTED_CLOSE",
            "finality": "VENDOR_DAILY_CANDLE_UNCERTIFIED",
            "historical_pit_certified": False,
            "bar_at": datetime.fromtimestamp(timestamps[index], timezone.utc).isoformat(),
            "source_sha256": sha256(payload).hexdigest(),
            "corporate_actions_reported": actions,
            "identical_daily_bars": duplicates,
            **{name: fields[name][index] for name in ("open", "high", "low", "volume")
               if fields.get(name) and index < len(fields[name])},
        }
