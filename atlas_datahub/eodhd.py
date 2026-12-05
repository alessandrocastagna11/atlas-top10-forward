"""EODHD transport and overlap diagnostics for explicitly mapped listings."""
import asyncio
from datetime import date, datetime, timezone
from functools import partial
from hashlib import sha256
import json
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


class EODHD:
    name = "eodhd"

    def __init__(self, token, listings, *, opener=urlopen, timeout=8):
        if not token:
            raise ValueError("EODHD credentials required")
        self.token = token
        self.listings = listings
        self.opener = opener
        self.timeout = timeout

    def _history(self, instrument, start, end):
        listing = self.listings.get(instrument)
        if listing is None:
            return None, None, None
        ticker = quote(listing["ticker"], safe="")
        query = urlencode({"api_token": self.token, "fmt": "json", "from": start, "to": end})
        url = f"https://eodhd.com/api/eod/{ticker}?{query}"
        with self.opener(Request(url), timeout=self.timeout) as response:
            payload = response.read(8_000_001)
        if len(payload) > 8_000_000:
            raise ValueError("EODHD response too large")
        rows = json.loads(payload)
        if not isinstance(rows, list):
            raise ValueError("EODHD expected a list of EOD rows")
        sessions = [date.fromisoformat(row["date"]) for row in rows]
        if len(set(sessions)) != len(sessions):
            raise ValueError("EODHD duplicate session")
        if any(not date.fromisoformat(start) <= day <= date.fromisoformat(end) for day in sessions):
            raise ValueError("EODHD unexpected session")
        return listing, rows, sha256(payload).hexdigest()

    async def fetch(self, request):
        listing, rows, hash_value = await asyncio.to_thread(
            partial(self._history, request.instrument, request.session, request.session)
        )
        if not rows:
            return None
        row = rows[0]
        return {
            "instrument": request.instrument, "ticker": listing["ticker"],
            "mic": listing["mic"], "currency": listing["currency"], "unit": listing["unit"],
            "session": row["date"], "available_at": datetime.now(timezone.utc).isoformat(),
            "kind": "EOD", "raw_close": row["close"], "adjusted_close": row["adjusted_close"],
            "volume": row.get("volume"), "source_sha256": hash_value,
        }

    async def overlap(self, instrument, legacy_frame, expected, adjusted_overlap):
        """Delegate return comparison to the existing pinned Atlas diagnostic."""
        if legacy_frame is None or legacy_frame.empty:
            return {"status": "INSUFFICIENT_OVERLAP", "overlap_sessions": 0}
        start = legacy_frame.index[0].date().isoformat()
        _, rows, _ = await asyncio.to_thread(self._history, instrument, start, expected)
        return adjusted_overlap(legacy_frame, rows, expected)
