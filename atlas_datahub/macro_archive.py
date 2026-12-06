"""Import durable PAC macro input snapshots into the existing DataHub Store.
No historical publication date is inferred. No influence on execution.
"""
import json
from pathlib import Path
from datetime import datetime
from hashlib import sha256
from .store import utc

SERIES={'aaa','baa','gs10','rf_annualized','six'}

def verified(root,kind,key):
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
        raise ValueError('INVALID_ARCHIVE_DIGEST')
    raw=(Path(root)/kind/(key+'.json')).read_bytes()
    if sha256(raw).hexdigest()!=key:
        raise ValueError('ARCHIVE_DIGEST_MISMATCH')
    return json.loads(raw)

def ingest_archive(store,root,as_of):
    """Import only manifests actually captured on or before the supplied cutoff."""
    cutoff=utc(as_of);results=[]
    for p in sorted((Path(root)/'manifests').glob('*.json')):
        m=verified(root,'manifests',p.stem)
        stamp=utc(m['available_at'])
        if stamp>cutoff:continue
        if m['kind']!='PAC_MACRO_INPUT_SNAPSHOT' or set(m['series'])!=SERIES:
            raise ValueError('INVALID_PAC_MACRO_MANIFEST')
        if m['historical_pit_certified'] is not False or m['publication_dates_known'] is not False:
            raise ValueError('UNSUPPORTED_HISTORICAL_CERTIFICATION')
        refs={}
        for name,meta in sorted(m['series'].items()):
            obj=verified(root,'objects',meta['sha256'])
            if obj['series']!=name or any(k>m['requested_month'] for k in obj['values']):
                raise ValueError('INVALID_SERIES_REFERENCE')
            refs[name]=store.observe({
                'instrument':'macro:'+name,'provider':'PAC_ORIGINAL_ARCHIVE',
                'session':m['session'],'available_at':stamp,'kind':'MACRO_INPUT_SNAPSHOT',
                'values':obj['values'],'origin_sha256':meta['sha256'],
                'source_metadata':meta,'historical_pit_certified':False,
                'publication_dates_known':False,
            },'HEALTHY' if meta['online_checked'] else 'CACHED')
        manifest={'schema_version':2,'mode':'SHADOW_PAC_MACRO_ARCHIVE',
                  'state':'EXECUTION_BLOCKED','session':m['session'],'cutoff':stamp,
                  'requested_month':m['requested_month'],'observations':refs,
                  'archive_sha256':p.stem,'historical_pit_certified':False,
                  'macro_state':'INPUTS_OBSERVED' if all(x['last_month']==m['requested_month'] and x['online_checked'] for x in m['series'].values()) else 'MACRO_DEGRADED'}
        results.append(store.status(store.publish_native(manifest)))
    return sorted(results,key=lambda x:(x['cutoff'],x['archive_sha256']))
