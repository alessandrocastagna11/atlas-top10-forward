from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import asyncio
import unittest
from atlas_datahub.scheduler import Queue,tick

DAY=date(2025,11,28)
def t(h,m=0):
    return datetime(2025,11,28,h,m,tzinfo=timezone.utc)
class Cal:
    def session(self,l,day):
        if l["mic"]=="NSE": return "CALENDAR_UNVERIFIED",None,None
        if l["mic"]=="HOL": return "MARKET_CLOSED",None,"test"
        return "HEALTHY",day+("T06:00:00Z" if l["mic"]=="TOK" else "T21:00:00Z"),"test"
LIST={s:{"mic":s,"currency":"USD","unit":"USD"} for s in ["TOK","NY","NSE","HOL"]}
class Provider:
    name="fixture"
    def __init__(self):self.calls=[]
    async def fetch(self,r):
        self.calls.append(r.instrument)
        return {"instrument":r.instrument,"session":r.session,"currency":r.currency,
                "unit":r.unit,"kind":"EOD","raw_close":10,"adjusted_close":9,
                "available_at":t(8).isoformat()}
class QueueTests(unittest.TestCase):
    def test_async_sessions_and_idempotency(self):
        with TemporaryDirectory() as work:
            path=Path(work)/"db"
            q=Queue(path)
            self.assertEqual(q.plan(LIST,Cal(),DAY,DAY,"fixture"),{"HEALTHY":2,"CALENDAR_UNVERIFIED":1,"MARKET_CLOSED":1})
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            self.assertEqual(q.summary()["jobs"],{"PENDING":2})
            self.assertEqual(q.claim("fixture",t(6))[1],[])
            p=Provider()
            out=asyncio.run(tick(q,p,clock=lambda:t(8)))
            self.assertEqual(p.calls,["TOK"])
            self.assertEqual(out["jobs"],{"DONE":1,"PENDING":1})
            self.assertEqual(Queue(path).summary(),q.summary())
            asyncio.run(tick(Queue(path),p,clock=lambda:t(8)))
            self.assertEqual(p.calls,["TOK"])
    def test_lease_recovery_and_fencing(self):
        with TemporaryDirectory() as work:
            path=Path(work)/"db"
            q=Queue(path)
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            owner,rows=q.claim("fixture",t(8),lease_minutes=1)
            self.assertEqual(len(rows),1)
            self.assertEqual(Queue(path).claim("fixture",t(8))[1],[])
            new,again=Queue(path).claim("fixture",t(8,2))
            self.assertEqual(again[0][0],rows[0][0])
            self.assertEqual(again[0][2],2)
            with self.assertRaises(RuntimeError):q.finish(rows[0][0],owner,"HEALTHY",t(8,2),1)
            q.finish(again[0][0],new,"DEGRADED_PROVIDER",t(8,2),2)
            self.assertEqual(q.claim("fixture",t(8,3))[1],[])
    def test_backup_restore(self):
        with TemporaryDirectory() as work:
            q=Queue(Path(work)/"db")
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            backup=Path(work)/"backup"
            self.assertEqual(len(q.backup(backup)),64)
            self.assertEqual(Queue(backup).summary(),q.summary())
    def test_no_claim_wrong_provider(self):
        with TemporaryDirectory() as work:
            q=Queue(Path(work)/"db")
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            self.assertEqual(q.claim("other",t(23))[1],[])
    def test_expired_crash_retry_ceiling(self):
        with TemporaryDirectory() as work:
            q=Queue(Path(work)/"db")
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            for minute in range(5):
                owner,rows=q.claim("fixture",t(8,minute),lease_minutes=1)
                self.assertEqual(len(rows),1)
            self.assertEqual(q.claim("fixture",t(8,5),lease_minutes=1)[1],[])
            self.assertEqual(q.summary()["jobs"],{"PENDING":1,"REVIEW":1})
    def test_changed_listing_quarantined_without_request(self):
        with TemporaryDirectory() as work:
            q=Queue(Path(work)/"db")
            q.plan(LIST,Cal(),DAY,DAY,"fixture")
            p=Provider()
            p.listings={}
            out=asyncio.run(tick(q,p,clock=lambda:t(8)))
            self.assertEqual(p.calls,[])
            self.assertEqual(out["jobs"],{"PENDING":1,"REVIEW":1})
