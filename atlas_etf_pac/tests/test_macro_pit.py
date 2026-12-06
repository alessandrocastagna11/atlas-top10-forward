import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import macro_pit as p

class TestMacroPIT(unittest.TestCase):
    def fixture(self):
        m={k:{'2026-09':[.01]*6 if k=='six' else 3.0} for k in p.SERIES}
        m['source_audit']={'requested_completed_month':'2026-11','checked_at_utc':'2026-12-06T19:00:00+00:00',
          'providers':{k:{'online_checked':k=='aaa','status':'ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH' if k=='aaa' else 'CACHED_PROVIDER_ERROR'} for k in p.SERIES}}
        return m
    def test_roundtrip_revisions_and_availability(self):
        with tempfile.TemporaryDirectory() as d:
            m=self.fixture();t=dt.datetime(2026,12,6,20,tzinfo=dt.timezone.utc)
            a=p.capture(d,m,'2026-12-04',t,'frozen')
            m['aaa']['2026-09']=3.1
            b=p.capture(d,m,'2026-12-04',t+dt.timedelta(days=1),'frozen')
            x,manifest=p.restore(d,a['snapshot_sha256'],t)
            self.assertEqual(x['aaa']['2026-09'],3.0)
            self.assertFalse(manifest['historical_pit_certified'])
            self.assertEqual(manifest['series']['six']['observation_scope'],'CACHE_ONLY')
            with self.assertRaises(ValueError):p.restore(d,b['snapshot_sha256'],t)
            self.assertEqual(len(list((Path(d)/'objects').glob('*.json'))),6)
    def test_no_future_month(self):
        with tempfile.TemporaryDirectory() as d:
            m=self.fixture();m['aaa']['2026-12']=9
            with self.assertRaises(ValueError):p.capture(d,m,'2026-12-04',dt.datetime.now(dt.timezone.utc),'frozen')
    def test_hash_tamper_detected(self):
        with tempfile.TemporaryDirectory() as d:
            t=dt.datetime.now(dt.timezone.utc)
            a=p.capture(d,self.fixture(),'2026-12-04',t,'frozen')
            path=Path(d)/'manifests'/(a['snapshot_sha256']+'.json')
            path.write_text('{}')
            with self.assertRaises(ValueError):p.restore(d,a['snapshot_sha256'],t)
