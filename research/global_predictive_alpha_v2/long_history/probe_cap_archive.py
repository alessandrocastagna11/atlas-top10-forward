"""Inspect a public archive with a bounded HTTP read; no redistribution of raw data."""
import csv, json, struct, urllib.request, urllib.error, zlib
from pathlib import Path
URL='https://www.kaggle.com/api/v1/datasets/download/meliodaz/crsp-with-mkt-ret-68-24'
LIMIT=2*1024*1024
out=Path('cap_archive_probe');out.mkdir(exist_ok=True)
report={'url':URL,'status':'UNVERIFIED','download_limit_bytes':LIMIT,'raw_data_published':False}
try:
    req=urllib.request.Request(URL,headers={'Range':f'bytes=0-{LIMIT-1}','User-Agent':'Atlas historical research','Accept':'application/zip,application/octet-stream','Accept-Encoding':'identity'})
    with urllib.request.urlopen(req,timeout=45) as r:
        report.update(http_status=r.status,content_type=r.headers.get('Content-Type'),content_range=r.headers.get('Content-Range'),content_length=r.headers.get('Content-Length'))
        blob=r.read(LIMIT)
    report['bytes_read']=len(blob)
    if blob[:4]!=b'PK\x03\x04':
        raise ValueError('Response is not a ZIP local header (download may require authentication)')
    magic,version,flags,method,mtime,mdate,crc,compressed,uncompressed,nlen,xlen=struct.unpack_from('<IHHHHHIIIHH',blob)
    name=blob[30:30+nlen].decode('utf-8',errors='replace')
    offset=30+nlen+xlen
    report.update(first_member=name,compression=method,zip_flags=flags)
    if flags&1:raise ValueError('Encrypted ZIP member; no bypass attempted')
    if not name.lower().endswith('.csv'):raise ValueError('First ZIP member not CSV; inspect separately')
    if method==8:plain=zlib.decompressobj(-15).decompress(blob[offset:],65536)
    elif method==0:plain=blob[offset:offset+65536]
    else:raise ValueError(f'Unsupported compression {method}')
    header=plain.split(b'\n',1)[0].decode('utf-8-sig')
    columns=[x.strip().lower() for x in next(csv.reader([header]))]
    required=['permno','date','prc','shrout']
    report.update(columns=columns,security_cap_fields_present=set(required)<=set(columns),issuer_id_present='permco' in columns,shares_known_date_present=any(x in columns for x in ['shrenddt','shrout_known_date','known_date','shrsdt']),status='SCHEMA_OBSERVED')
    report['exact_issuer_cap_ready']=False
    report['reason']='Schema only; verify availability, dated identity, corporate aggregation, rights and coverage before publication.'
except Exception as e:
    report['error']=str(e)
    report['status']='BLOCKED_ARCHIVE_ACCESS_OR_SCHEMA'
(out/'schema.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
