"""Content-addressed, append-only snapshots of PAC macro inputs.
A snapshot records what Atlas had acquired at capture time, not original
publication vintages of old observations. No impact on financial decisions.
"""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import tempfile

SERIES=('aaa','baa','gs10','rf_annualized','six')

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def utc(stamp):
    if stamp.tzinfo is None or stamp.utcoffset() is None:raise ValueError('TIMEZONE_REQUIRED')
    return stamp.astimezone(dt.timezone.utc).isoformat(timespec='microseconds')

def put(root,kind,obj):
    raw=canonical(obj);key=digest(raw);p=Path(root)/kind/(key+'.json')
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if p.read_bytes()!=raw:raise ValueError('ARCHIVE_INTEGRITY_FAILURE')
    else:
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
            f.write(raw);tmp=Path(f.name)
        try:
            # Never replace an existing content-addressed object.
            import os
            try:os.link(tmp,p)
            except FileExistsError:
                if p.read_bytes()!=raw:raise ValueError('ARCHIVE_INTEGRITY_FAILURE')
        finally:tmp.unlink(missing_ok=True)
    return key

def read_verified(root,kind,key):
    if len(key)!=64 or any(c not in '0123456789abcdef' for c in key):raise ValueError('BAD_DIGEST')
    raw=(Path(root)/kind/(key+'.json')).read_bytes()
    if digest(raw)!=key:raise ValueError('ARCHIVE_INTEGRITY_FAILURE')
    return json.loads(raw)

def capture(root,macro,session,observed_at,source_sha):
    requested=macro['source_audit']['requested_completed_month']
    providers=macro['source_audit']['providers']
    references={}
    for name in SERIES:
        values=macro[name]
        for month,value in values.items():
            if dt.date.fromisoformat(month+'-01').isoformat()[:7]!=month or month>requested:
                raise ValueError('INVALID_OR_FUTURE_MONTH')
            nums=value if name=='six' else [value]
            if len(nums)!=(6 if name=='six' else 1) or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in nums):
                raise ValueError('INVALID_MACRO_VALUE')
        meta=providers[name]
        # Cache and live observations are distinguished; no claim of provider
        # publication date or per-row online acquisition if a cache was merged.
        series_key=put(root,'objects',{'series':name,'values':values})
        references[name]={'sha256':series_key,'last_month':max(values,default=None),
            'provider_status':meta.get('status'),'acquisition':meta.get('acquisition'),
            'online_checked':bool(meta.get('online_checked')),
            'provider_error':meta.get('error'),'api_error':meta.get('api_error'),
            'observation_scope':'MERGED_CACHE_AND_PROVIDER' if meta.get('online_checked') else 'CACHE_ONLY'}
    stamp=utc(observed_at)
    manifest={'schema':1,'kind':'PAC_MACRO_INPUT_SNAPSHOT','mode':'READ_ONLY_AUDIT',
        'session':session,'available_at':stamp,'requested_month':requested,
        'provider_checked_at':macro['source_audit'].get('checked_at_utc'),
        'source_sha256':source_sha,'historical_pit_certified':False,
        'publication_dates_known':False,'series':references}
    key=put(root,'manifests',manifest)
    return {'status':'CAPTURED','snapshot_sha256':key,'available_at':stamp,
            'historical_pit_certified':False,'requested_month':requested}

def restore(root,key,as_of):
    manifest=read_verified(root,'manifests',key)
    if dt.datetime.fromisoformat(manifest['available_at'])>as_of:raise ValueError('SNAPSHOT_NOT_AVAILABLE_AS_OF')
    out={}
    for name,ref in manifest['series'].items():
        obj=read_verified(root,'objects',ref['sha256'])
        if obj['series']!=name:raise ValueError('SERIES_MISMATCH')
        out[name]=obj['values']
    if set(out)!=set(SERIES):raise ValueError('INCOMPLETE_SNAPSHOT')
    return out,manifest
