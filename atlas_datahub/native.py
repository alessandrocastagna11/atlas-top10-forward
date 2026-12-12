"""Build native shadow snapshots without loading any decision engine."""
from datetime import date, datetime, timezone
from hashlib import sha256

from .acquisition import Acquisition, Request, validate
from .store import digest, encode, utc


async def capture(store, provider, calendar, plan, *, clock=lambda: datetime.now(timezone.utc)):
    session = date.fromisoformat(plan["session"]).isoformat()
    listings = plan["listings"]
    requirements = plan["requirements"]
    for engine, symbols in requirements.items():
        if not symbols or len(set(symbols)) != len(symbols) or not set(symbols) <= listings.keys():
            raise ValueError(f"Invalid shadow requirements for {engine}")
    started = utc(clock().isoformat())
    states = {}
    schedules = {}
    requests = []
    for instrument, listing in listings.items():
        day = date.fromisoformat(listing.get("session", session)).isoformat()
        state, close, revision = calendar.session(listing, day)
        states[instrument] = state
        schedules[instrument] = {"session": day, "close_at": close, "calendar_version": revision}
        if state == "HEALTHY":
            requests.append(Request(
                instrument, day, listing["currency"], listing["unit"], close, revision,
                listing.get("priority", 0),
            ))
    acquisition = Acquisition(store, provider)
    outcomes = await acquisition.batch(requests, started)
    cutoff = utc(clock().isoformat())
    references = {}
    for request, outcome in outcomes:
        # Database errors and programming errors abort the publication.
        if isinstance(outcome, BaseException):
            raise outcome
        state = outcome
        if outcome in ("HEALTHY", "WAITING_FOR_PROVIDER_PUBLICATION"):
            row = store.lookup(request.instrument, provider.name, request.session, cutoff)
            if row is not None:
                state = validate(request, row, cutoff)
                if state == "HEALTHY":
                    references[request.instrument] = digest(encode(row))
        states[request.instrument] = state

    manifest = {
        "schema_version": 2, "mode": "SHADOW_NATIVE", "state": "EXECUTION_BLOCKED",
        "session": session, "cutoff": cutoff, "source": provider.name,
        "universe_sha256": sha256(encode(listings)).hexdigest(),
        "requirements_sha256": digest(encode(requirements)),
        "schedule": schedules, "listing_states": states, "observations": references,
        "coverage": {"received": len(references), "requested": len(listings)},
        "engines": {
            engine: {
                "quotes_expected": len(symbols),
                "quotes_received": sum(symbol in references for symbol in symbols),
                "missing": sorted(set(symbols) - references.keys()),
                "state": "EXECUTION_BLOCKED",
            }
            for engine, symbols in requirements.items()
        },
        "fx_state": "UNVERIFIED", "macro_state": "UNVERIFIED", "fallbacks": [],
    }
    return store.publish_native(manifest)
