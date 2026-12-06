"""Bounded local EOD acquisition. Run once from a private external scheduler."""
from datetime import date,datetime,time,timedelta,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import argparse,json,uuid
from .bonds import BondStore
from .bond_catalog import run as import_catalog
from .bond_euronext import run as import_trades
from .store import utc

ROME=ZoneInfo("Europe/Rome")
# Reviewed official Borsa Italiana 2026 PDF (full-market closures only) and
# published 2027 list. Weekend closures apply. No guessing beyond coverage.
CLOSED={date.fromisoformat(x) for x in ("2026-01-01","2026-04-03","2026-04-06","2026-05-01",
          "2026-12-24","2026-12-25","2026-12-31","2027-01-01","2027-03-26","2027-03-29")}
def target(now):
    if now.utcoffset() is None:raise ValueError("Timezone required")
    local=now.astimezone(ROME);today=local.date()
    if not 2026<=today.year<=2027:raise ValueError("CALENDAR_UNVERIFIED")
    def open_day(d):
        if not 2026<=d.year<=2027:raise ValueError("CALENDAR_UNVERIFIED")
        return d.weekday()<5 and d not in CLOSED
    # Conservative capture after 18:30 local, not assertion of official close.
    if open_day(today) and local.time()>=time(18,30):
        return today.isoformat(),"SINCE_PREVIOUS_TRADING_DAY"
    d=today-timedelta(days=1)
    while not open_day(d):d-=timedelta(days=1)
    return d.isoformat(),"PREVIOUS_TRADING_DAY"

class Refresh:
    def __init__(self,store):
        self.store=store
        with store.store.transaction() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS bond_refresh(
              session TEXT PRIMARY KEY, attempts INTEGER NOT NULL, state TEXT NOT NULL,
              owner TEXT NOT NULL, next_at TEXT NOT NULL, snapshot TEXT)""")
    def claim(self,session,now):
        stamp=utc(now.isoformat());owner=uuid.uuid4().hex
        with self.store.store.transaction() as con:
            con.execute("BEGIN IMMEDIATE")
            row=con.execute("SELECT attempts,state,next_at FROM bond_refresh WHERE session=?",(session,)).fetchone()
            if row:
                if row[1]=="COMPLETE":return None,"ALREADY_CAPTURED"
                if row[0]>=3:return None,"RETRY_LIMIT"
                if row[2]>stamp:return None,"LEASE_OR_BACKOFF"
            attempts=(row[0] if row else 0)+1
            con.execute("""INSERT INTO bond_refresh VALUES(?,?,?,?,?,NULL)
              ON CONFLICT(session) DO UPDATE SET attempts=excluded.attempts,state=excluded.state,
                owner=excluded.owner,next_at=excluded.next_at,snapshot=NULL""",
                (session,attempts,"RUNNING",owner,utc((now+timedelta(minutes=10)).isoformat())))
        return owner,"CLAIMED"
    def finish(self,session,owner,now,state,key=None):
        with self.store.store.transaction() as con:
            c=con.execute("UPDATE bond_refresh SET state=?,next_at=?,snapshot=? WHERE session=? AND owner=? AND state='RUNNING'",
                (state,utc((now+timedelta(minutes=15)).isoformat()),key,session,owner))
            if c.rowcount!=1:raise ValueError("LEASE_LOST")
    def tick(self,now=None,*,catalog_fn=import_catalog,trades_fn=import_trades):
        now=now or datetime.now(timezone.utc)
        try:session,window=target(now)
        except ValueError as e:return {"state":str(e),"execution_state":"EXECUTION_BLOCKED"}
        owner,status=self.claim(session,now)
        if not owner:return {"state":status,"session":session,"execution_state":"EXECUTION_BLOCKED"}
        state="DEGRADED";key=None;report={}
        try:
            cat=catalog_fn(self.store)["sources"]["circulation"]
            if cat["status"]!="IMPORTED_SHADOW":raise ValueError("CATALOG_NOT_IMPORTED")
            age=(date.fromisoformat(session)-date.fromisoformat(cat["publication_date"])).days
            if not 0<=age<=45:raise ValueError("CATALOG_STALE_OR_FUTURE")
            report=trades_fn(self.store,session,window=window,catalog_key=cat["snapshot_sha256"])
            observed=sum(report.get("coverage",{}).values());total=cat["count"]
            if total>0 and report.get("feed_state")=="DELAYED_TRADES_OBSERVED" and report.get("expected_session")==session and observed/total>=.9:
                state="COMPLETE";key=report["snapshot_sha256"]
            report={"coverage_count":observed,"catalog_count":total,"feed_state":report.get("feed_state")}
        except (ValueError,TypeError,KeyError,OSError) as exc:report={"failure":str(exc) if str(exc) in ("CATALOG_NOT_IMPORTED","CATALOG_STALE_OR_FUTURE") else type(exc).__name__}
        self.finish(session,owner,datetime.now(timezone.utc) if now is None else max(now,datetime.now(timezone.utc)),state,key)
        return {"state":state,"session":session,"window":window,"snapshot_sha256":key,
                "execution_state":"EXECUTION_BLOCKED",**report}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",required=True,type=Path);a=p.parse_args()
    print(json.dumps(Refresh(BondStore(a.db)).tick(),indent=2,sort_keys=True))
