"""Temporary public-source extraction; security caps, not issuer caps or certified PIT."""
import argparse, hashlib, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from run_us1972 import market_series, hashfile

def main():
    ap=argparse.ArgumentParser()
    for arg in ('data','archive','map','out'):ap.add_argument('--'+arg,type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    report={'status':'EXTRACTING_SECURITY_CAPS','archive_sha256':hashfile(a.archive),'identity_map_sha256':hashfile(a.map),'limitations':['PERMNO only; issuer PERMCO missing','Retrospective mapping, no independent publication-date certification','SHROUT is a historical reported observation, availability date absent','Raw source retained only in temporary runner storage']}
    def save(): (a.out/'extraction_manifest.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    save()
    assert report['identity_map_sha256']=='368dee9787cf50d2c6db4cad7c25979c8c0d4431ca8ac2e7db8313c639f589f3'
    days=market_series(a.data/'ff_daily.zip').loc['1970-01-02':'2024-12-31'].index
    decisions=days[:-1][days[:-1].to_period('M')!=days[1:].to_period('M')]
    decisions=decisions[decisions>=pd.Timestamp('1971-12-01')]
    m=pd.read_parquet(a.data/'membership_intervals.parquet')
    m['start']=pd.to_datetime(m.start);m['end']=pd.to_datetime(m.end)
    mapping=pd.read_csv(a.map,dtype={'label':str})
    good=(mapping.n==-1)|((mapping['corr']>=.90)&(mapping['match']>=.80))
    mapping=mapping[good].dropna(subset=['permno']).copy()
    mapping['permno']=mapping.permno.astype('int64')
    mapping=mapping[['label','year','month','permno']].drop_duplicates()
    # Ambiguous labels are excluded rather than choosing an identity retrospectively.
    mapping=mapping[~mapping.duplicated(['label','year','month'],keep=False)]
    active=[]
    for d in decisions:
        q=m[(m.start<=d)&(m.end.isna()|(m.end>d))][['ticker']].drop_duplicates()
        q=q.assign(date=d,year=d.year,month=d.month)
        active.append(q)
    active=pd.concat(active,ignore_index=True)
    wanted=active.merge(mapping,left_on=['ticker','year','month'],right_on=['label','year','month'],how='left')
    # Do not let duplicate PERMNOs occupy two slots.
    amb=wanted.permno.notna()&wanted.duplicated(['date','permno'],keep=False)
    wanted.loc[amb,'permno']=np.nan
    ids=set(wanted.permno.dropna().astype(int));date_set=set(decisions)
    parts=[];nrows=0
    with zipfile.ZipFile(a.archive) as z:
        members=[n for n in z.namelist() if n.lower().endswith('.csv')]
        if len(members)!=1:raise ValueError('Expected exactly one CRSP CSV')
        report['member']=members[0]
        with z.open(members[0]) as f:
            for chunk in pd.read_csv(f,usecols=lambda c:c.strip().lower() in {'permno','date','prc','shrout'},chunksize=2_000_000,low_memory=False):
                chunk.columns=[c.strip().lower() for c in chunk.columns]
                nrows+=len(chunk)
                chunk=chunk[chunk.permno.isin(ids)].copy()
                chunk['date']=pd.to_datetime(chunk.date.astype(str),format='mixed',errors='coerce')
                chunk=chunk[chunk.date.isin(date_set)].copy()
                chunk['market_cap_usd']=pd.to_numeric(chunk.prc,errors='coerce').abs()*pd.to_numeric(chunk.shrout,errors='coerce')*1000
                chunk=chunk[np.isfinite(chunk.market_cap_usd)&(chunk.market_cap_usd>0)]
                parts.append(chunk[['date','permno','market_cap_usd']])
                if nrows%10_000_000==0:print('SCANNED',nrows,flush=True)
    caps=pd.concat(parts,ignore_index=True)
    if caps.duplicated(['date','permno']).any():raise ValueError('Duplicate cap observations')
    data=wanted.merge(caps,on=['date','permno'],how='left',validate='many_to_one')
    audit=data.assign(mapped=data.permno.notna(),covered=data.market_cap_usd.notna()).groupby('date').agg(members=('ticker','size'),mapped=('mapped','sum'),covered=('covered','sum')).reset_index()
    audit['coverage']=audit.covered/audit.members
    audit.to_csv(a.out/'cap_extraction_coverage.csv',index=False)
    report.update(rows_scanned=nrows,decision_months=len(audit),required_listing_months=len(data),covered_listing_months=int(data.market_cap_usd.notna().sum()),min_coverage=float(audit.coverage.min()),mean_coverage=float(audit.coverage.mean()),complete_months=int((audit.coverage==1).sum()),status='SECURITY_CAP_EXTRACTED_NOT_ISSUER_PIT')
    save()
    print(json.dumps(report,indent=2),flush=True)
    # Private runner input, never in the published artifact.
    data.dropna(subset=['market_cap_usd','permno'])[['date','ticker','permno','market_cap_usd']].to_csv(a.data/'security_caps.csv',index=False)
if __name__=='__main__':main()
