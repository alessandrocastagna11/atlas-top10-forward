import datetime as dt
import hashlib,json,tempfile,unittest
from pathlib import Path
from atlas_datahub.store import Store
from atlas_datahub.macro_archive import ingest_archive,SERIES

def put(root,kind,obj):
    raw=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
    key=hashlib.sha256(raw).hexdigest()
    p=root/kind/(key+'.json');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    return key

class MacroArchiveTest(unittest.TestCase):
    def test_causal_import_idempotence_cache_and_revisions(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'archive';db=Store(Path(d)/'db.sqlite')
            for day,val in [(6,3.0),(7,3.1)]:
                refs={}
                for name in SERIES:
                    values={'2026-09':[.01]*6 if name=='six' else val}
                    refs[name]={'sha256':put(root,'objects',{'series':name,'values':values}),
                                'online_checked':name=='aaa','last_month':'2026-09'}
                put(root,'manifests',{'kind':'PAC_MACRO_INPUT_SNAPSHOT','session':'2026-12-04',
                    'available_at':f'2026-12-{day:02d}T20:00:00+00:00','requested_month':'2026-11',
                    'series':refs,'historical_pit_certified':False,'publication_dates_known':False})
            x=ingest_archive(db,root,'2026-12-06T21:00:00+00:00')
            self.assertEqual(len(x),1)
            self.assertEqual(x[0]['macro_state'],'MACRO_DEGRADED')
            self.assertEqual(x[0]['state'],'EXECUTION_BLOCKED')
            self.assertIsNone(db.lookup('macro:six','PAC_ORIGINAL_ARCHIVE','2026-12-04','2026-12-06T21:00:00+00:00'))
            self.assertEqual(db.lookup('macro:aaa','PAC_ORIGINAL_ARCHIVE','2026-12-04','2026-12-06T21:00:00+00:00')['values']['2026-09'],3.0)
            y=ingest_archive(db,root,'2026-12-07T21:00:00+00:00')
            self.assertEqual(len(y),2)
            self.assertEqual(y[0]['snapshot_sha256'],x[0]['snapshot_sha256'])
            self.assertEqual(db.lookup('macro:aaa','PAC_ORIGINAL_ARCHIVE','2026-12-04','2026-12-07T21:00:00+00:00')['values']['2026-09'],3.1)
            (root/'objects'/next(iter(refs.values()))['sha256']).with_suffix('.json').write_text('{}')
            with self.assertRaises(ValueError):ingest_archive(db,root,'2026-12-07T21:00:00+00:00')
