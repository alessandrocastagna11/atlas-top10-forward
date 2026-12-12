"""Bounded shadow EOD acquisition. Providers supply observations for an exact listing."""
import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import isfinite
import random
from time import monotonic
from typing import Protocol
from urllib.error import HTTPError, URLError

from .store import utc


@dataclass(frozen=True)
class Request:
    instrument: str
    session: str
    currency: str
    unit: str
    close_at: str
    calendar_version: str
    priority: int = 0


class Provider(Protocol):
    name: str

    async def fetch(self, request: Request) -> dict | None: ...


def validate(request, row, as_of):
    if row["session"] != request.session:
        return "STALE_REQUIRED_DATA"
    if (
        row["instrument"] != request.instrument
        or row["currency"] != request.currency
        or row["unit"] != request.unit
        or row["kind"] != "EOD"
    ):
        return "DATA_QUARANTINED"
    for field in ("raw_close", "adjusted_close"):
        value = row.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return "DATA_QUARANTINED"
        if not isfinite(value) or value <= 0:
            return "DATA_QUARANTINED"
    if utc(row["available_at"]) < utc(request.close_at):
        return "DATA_QUARANTINED"
    if utc(row["available_at"]) > utc(datetime.now(timezone.utc).isoformat()):
        return "DATA_QUARANTINED"
    if utc(row["available_at"]) > utc(as_of):
        return "WAITING_FOR_PROVIDER_PUBLICATION"
    return "HEALTHY"


class Acquisition:
    def __init__(
        self, store, provider, *, concurrency=4, attempts=3, timeout=15,
        cooldown=60, minimum_interval=0.1, backoff=0.5,
    ):
        if min(concurrency, attempts, timeout, cooldown) <= 0 or min(minimum_interval, backoff) < 0:
            raise ValueError("Invalid acquisition limits")
        self.store = store
        self.provider = provider
        self.slots = asyncio.Semaphore(concurrency)
        self.attempts = attempts
        self.timeout = timeout
        self.cooldown = cooldown
        self.minimum_interval = minimum_interval
        self.backoff = backoff
        self.next_request = 0.0
        self.open_until = 0.0
        self.failures = 0
        self.inflight = {}

    async def _fetch(self, request):
        for attempt in range(self.attempts):
            async with self.slots:
                now = monotonic()
                if now < self.open_until:
                    break
                due = max(now, self.next_request)
                self.next_request = due + self.minimum_interval
                if due > now:
                    await asyncio.sleep(due - now)
                if monotonic() < self.open_until:
                    break
                try:
                    row = await asyncio.wait_for(self.provider.fetch(request), self.timeout)
                except HTTPError as error:
                    if error.code != 429 and not 500 <= error.code < 600:
                        return "DEGRADED_PROVIDER", None
                    retry_after = error.headers.get("Retry-After", "") if error.headers else ""
                    if error.code == 429:
                        delay = int(retry_after) if retry_after.isascii() and retry_after.isdigit() else self.cooldown
                        self.open_until = max(self.open_until, monotonic() + delay)
                        return "DEGRADED_PROVIDER", None
                except (TimeoutError, URLError, OSError):
                    pass
                except (ValueError, KeyError, TypeError):
                    return "DATA_QUARANTINED", None
                else:
                    self.failures = 0
                    return ("WAITING_FOR_PROVIDER_PUBLICATION" if row is None else "HEALTHY"), row
                self.failures += 1
                if self.failures >= self.attempts:
                    self.open_until = max(self.open_until, monotonic() + self.cooldown)
                    break
            if self.backoff and attempt + 1 < self.attempts:
                await asyncio.sleep(self.backoff * 2**attempt * random.uniform(0.5, 1.5))
        return "DEGRADED_PROVIDER", None

    async def _resolve(self, request, cutoff):
        cached = self.store.lookup(
            request.instrument, self.provider.name, request.session, cutoff
        )
        if cached is not None:
            return validate(request, cached, cutoff)
        state, row = await self._fetch(request)
        if row is None:
            return state
        try:
            state = validate(request, row, cutoff)
        except (KeyError, TypeError, ValueError):
            return "DATA_QUARANTINED"
        if row["instrument"] == request.instrument and state != "STALE_REQUIRED_DATA":
            persisted = "HEALTHY" if state == "WAITING_FOR_PROVIDER_PUBLICATION" else state
            self.store.observe(dict(row, provider=self.provider.name), persisted)
        return state

    async def acquire(self, request, cutoff):
        date.fromisoformat(request.session)
        if not request.calendar_version:
            return "CALENDAR_UNVERIFIED"
        cutoff = utc(cutoff)
        if cutoff < utc(request.close_at):
            return "WAITING_FOR_LOCAL_CLOSE"
        key = (request.instrument, request.session, request.currency, request.unit,
               utc(request.close_at), request.calendar_version, cutoff)
        task = self.inflight.get(key)
        if task is None:
            task = asyncio.create_task(self._resolve(request, cutoff))
            self.inflight[key] = task

            def clear(completed):
                self.inflight.pop(key)
                if not completed.cancelled():
                    completed.exception()

            task.add_done_callback(clear)
        return await asyncio.shield(task)

    async def batch(self, requests, cutoff):
        ordered = sorted(requests, key=lambda request: request.priority)
        return list(zip(ordered, await asyncio.gather(
            *(self.acquire(request, cutoff) for request in ordered), return_exceptions=True
        )))
