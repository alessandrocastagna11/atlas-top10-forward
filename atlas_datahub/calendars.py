"""Resolve session closes only for an explicitly reviewed venue mapping."""
from datetime import date
from importlib.metadata import version

from .store import utc


# Each entry requires explicit matching listing metadata. NSE remains gated.
VENUES = {
    "XNYS": "XNYS", "XNAS": "XNYS", "XLON": "XLON", "XSWX": "XSWX",
    "XPAR": "XPAR", "XETR": "XETR", "XTSE": "XTSE", "XTKS": "XTKS",
    "XHKG": "XHKG", "XKRX": "XKRX", "XTAI": "XTAI", "XASX": "XASX",
    "XSES": "XSES", "XMAD": "XMAD", "XMIL": "XMIL", "XAMS": "XAMS",
    "XOSL": "XOSL", "XCSE": "XCSE", "XHEL": "XHEL", "XSAU": "XSAU",
}


class ExchangeCalendars:
    def __init__(self):
        import exchange_calendars
        self.library = exchange_calendars
        self.version = f"exchange_calendars/{version('exchange-calendars')}"

    def session(self, listing, day):
        mic = listing["mic"]
        name = VENUES.get(mic)
        if name is None:
            return "CALENDAR_UNVERIFIED", None, None
        date.fromisoformat(day)
        calendar = self.library.get_calendar(name)
        if str(calendar.tz) != listing["timezone"]:
            return "CALENDAR_UNVERIFIED", None, None
        if day < calendar.first_session.date().isoformat() or day > calendar.last_session.date().isoformat():
            return "CALENDAR_UNVERIFIED", None, None
        revision = f"{self.version}:{name}"
        if not calendar.is_session(day):
            return "MARKET_CLOSED", None, revision
        return "HEALTHY", utc(calendar.session_close(day).isoformat()), revision
