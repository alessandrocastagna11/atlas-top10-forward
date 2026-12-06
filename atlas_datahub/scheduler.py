"""Persistent native acquisition queue; no decision or broker interfaces."""
import argparse
import asyncio
from datetime import date, datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .acquisition import Acquisition, Request, validate
from .store import Store, encode, digest, utc

def now_utc():
    return datetime.now(timezone.utc)

def stamp(t):
    return utc(t.isoformat())

class Queue:
    def __init__(self, path):
        self.store = Store(path)
        with self.store.transaction() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS shadow_jobs (
                key TEXT PRIMARY KEY, payload BLOB NOT NULL,
                due TEXT NOT NULL, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                lease_until TEXT, owner TEXT, last_result TEXT);
            CREATE INDEX IF NOT EXISTS shadow_due ON shadow_jobs(state,due);
            """)
    def plan(self, listings, calendar, start, end, provider, delay=30):
        if not 0 <= delay <= 1440 or end < start or (end-start).days > 31:
            raise ValueError("Invalid planning interval")
        counts = {}
        with self.store.transaction() as con:
            for offset in range((end-start).days+1):
                day = (start+timedelta(days=offset)).isoformat()
                for instrument, listing in sorted(listings.items()):
                    state, close, version = calendar.session(listing,day)
                    counts[state] = counts.get(state,0)+1
                    if state!="HEALTHY":
                        continue
                    payload = {"instrument":instrument,"session":day,"listing":listing,
                               "provider":provider,"close_at":utc(close),"calendar_version":version}
                    key = digest(encode(payload))
                    due = stamp(datetime.fromisoformat(utc(close))+timedelta(minutes=delay))
                    con.execute("INSERT OR IGNORE INTO shadow_jobs(key,payload,due,state) VALUES(?,?,?,'PENDING')",
                                (key,encode(payload),due))
        return counts
    def claim(self, provider, now, cap=8, lease_minutes=20):
        if not 1 <= cap <= 20 or lease_minutes < 1:
            raise ValueError("Invalid queue limits")
        owner = uuid4().hex
        current = stamp(now)
        expiry = stamp(now+timedelta(minutes=lease_minutes))
        with self.store.transaction() as con:
            con.execute("BEGIN IMMEDIATE")
            # Crash loops must not evade the retry ceiling.
            con.execute("""UPDATE shadow_jobs SET state='REVIEW',owner=NULL,lease_until=NULL,
                last_result='RETRY_LIMIT_AFTER_LEASE_EXPIRY'
                WHERE state='RUNNING' AND lease_until<=? AND attempts>=5""",(current,))
            rows = con.execute("""SELECT key,payload,attempts FROM shadow_jobs
              WHERE due<=? AND (state='PENDING' OR (state='RUNNING' AND lease_until<=?))
              ORDER BY due,key""",(current,current)).fetchall()
            selected = []
            for key, raw, attempts in rows:
                if digest(raw)!=key:
                    raise ValueError("Queue integrity failure")
                payload=json.loads(raw)
                if payload["provider"]!=provider:
                    continue
                if len(selected)>=cap:
                    break
                con.execute("""UPDATE shadow_jobs SET state='RUNNING',owner=?,lease_until=?,
                            attempts=attempts+1 WHERE key=?""",(owner,expiry,key))
                selected.append((key,payload,attempts+1))
        return owner,selected
    def finish(self,key,owner,result,now,attempts):
        done=result in ("HEALTHY","FALLBACK_RAW_CORROBORATED_UNCERTIFIED","PRIMARY_RAW_CORROBORATED_UNCERTIFIED")
        # Bounded automatic retries; failed/quarantined work remains visible.
        terminal=done or attempts>=5 or result in ("DATA_QUARANTINED","CALENDAR_UNVERIFIED","DISAGREEMENT_QUARANTINED","MAPPING_UNVERIFIED","PRIMARY_QUARANTINED","SINGLE_SOURCE_RAW_UNCERTIFIED")
        state="DONE" if done else "REVIEW" if terminal else "PENDING"
        delay=min(360,15*2**min(attempts-1,5))
        with self.store.transaction() as con:
            updated=con.execute("""UPDATE shadow_jobs SET state=?,due=?,last_result=?,
                owner=NULL,lease_until=NULL WHERE key=? AND owner=? AND state='RUNNING' AND lease_until>?""",
                (state,stamp(now+timedelta(minutes=delay)),result,key,owner,stamp(now))).rowcount
            if updated!=1:
                raise RuntimeError("Expired or lost lease")
    def summary(self):
        with self.store.transaction() as con:
            counts=dict(con.execute("SELECT state,count(*) FROM shadow_jobs GROUP BY state"))
            results=dict(con.execute("SELECT last_result,count(*) FROM shadow_jobs WHERE last_result IS NOT NULL GROUP BY last_result"))
        return {"state":"EXECUTION_BLOCKED","jobs":counts,"results":results}
    def backup(self,destination):
        dest=Path(destination)
        if dest.resolve()==self.store.path.resolve() or dest.exists():
            raise ValueError("Backup destination must be new")
        with sqlite3.connect(self.store.path) as source, sqlite3.connect(dest) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()!=("ok",):
                raise ValueError("Backup integrity failure")
        return digest(dest.read_bytes())

async def tick(queue,provider,*,cap=8,clock=now_utc):
    owner,jobs=queue.claim(provider.name,clock(),cap)
    # A single batch shares throttling and circuit state within the cycle.
    acq=Acquisition(queue.store,provider,concurrency=2,attempts=2,timeout=12,minimum_interval=.3)
    for key,payload,attempts in jobs:
        listing=payload["listing"]
        # Never route a queued job through a changed vendor listing mapping.
        configured=getattr(provider,"listings",None)
        if configured is not None and configured.get(payload["instrument"])!=listing:
            queue.finish(key,owner,"DATA_QUARANTINED",clock(),attempts)
            continue
        req=Request(payload["instrument"],payload["session"],listing["currency"],listing["unit"],
                    payload["close_at"],payload["calendar_version"])
        # A previous in-flight request may have completed before interruption.
        cutoff=stamp(clock())
        state=await acq.acquire(req,cutoff)
        after=stamp(clock())
        if state in ("HEALTHY","WAITING_FOR_PROVIDER_PUBLICATION"):
            row=queue.store.lookup(req.instrument,provider.name,req.session,after)
            if row is not None:
                state=validate(req,row,after)
                if configured is not None and any(row.get(k)!=listing.get(k) for k in ("ticker","mic","exchange")):
                    state="DATA_QUARANTINED"
        queue.finish(key,owner,state,clock(),attempts)
    return queue.summary()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,type=Path)
    parser.add_argument("--plan",required=True,type=Path)
    parser.add_argument("--start",required=True,type=date.fromisoformat)
    parser.add_argument("--end",required=True,type=date.fromisoformat)
    parser.add_argument("--cap",type=int,default=8)
    parser.add_argument("--plan-only",action="store_true")
    parser.add_argument("--backup",type=Path)
    args=parser.parse_args()
    from .calendars import ExchangeCalendars
    from .yahoo import Yahoo
    listings=json.loads(args.plan.read_text())["listings"]
    queue=Queue(args.db)
    counts=queue.plan(listings,ExchangeCalendars(),args.start,args.end,"yahoo")
    output=queue.summary()
    if not args.plan_only:
        normalize=importlib.import_module("market_sessions").normalize_currency
        output=asyncio.run(tick(queue,Yahoo(listings,normalize),cap=args.cap))
    output["planned_session_states"]=counts
    if args.backup:
        output["backup_sha256"]=queue.backup(args.backup)
    print(json.dumps(output,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
