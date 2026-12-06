"""Resolve session closes only for an explicitly reviewed venue mapping."""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo
from importlib.metadata import version

from .store import utc


# Each entry requires explicit matching listing metadata.
# NSE December 2026 regular-session schedule separately reviewed; no inferred 2027 dates.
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
        if mic=="XNSE":
            # Official circular NSE/CMTR/71775 (2025-12-12), plus CAS phase 1
            # effective 2026-12-07. December-only scope avoids unreviewed
            # extraordinary sessions and never extrapolates the 2027 calendar.
            d=date.fromisoformat(day)
            if listing.get("timezone")!="Asia/Kolkata" or not date(2026,12,1)<=d<=date(2026,12,31):
                return "CALENDAR_UNVERIFIED",None,None
            rev="NSE_CMTR_71775_DEC2026_CAS_20261207_CONSERVATIVE"
            if d.weekday()>=5 or d==date(2026,12,25):
                return "MARKET_CLOSED",None,rev
            # Use end of CAS matching for every listing, even non-CAS stocks.
            close=time(15,45) if d>=date(2026,12,7) else time(15,30)
            return "HEALTHY",utc(datetime.combine(d,close,ZoneInfo("Asia/Kolkata")).isoformat()),rev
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
