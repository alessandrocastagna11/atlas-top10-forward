"""Frozen annual SEC and monthly prices: export point-in-time exploratory value panel."""
import csv, json, hashlib
from pathlib import Path
import pandas as pd
from pit_backtest import input_data, sec_snapshot, DATA

out=Path('research_v113_data')
out.mkdir(exist_ok=True)
market,facts,prices,_=input_data()
rows=[]
for month in pd.period_range('2014-02','2025-12',freq='M'):
    prior=month-1
    asof=str(prior.end_time.date())
    for sym,p in prices.items():
        # Known multiple share classes with especially ambiguous denominator.
        if sym in {'BRK-B','BRK-A','GOOG','GOOGL','FOX','FOXA','NWS','NWSA'}:continue
        obs=p.get(str(prior))
        if not obs:continue
        try:raw=float(obs[7])
        except (ValueError,TypeError,IndexError):continue
        snap,why=sec_snapshot(sym,asof,facts,raw)
        if snap is None:continue
        if snap['filing_known_by']>asof:raise AssertionError('future filing')
        rows.append(dict(ticker=sym,available_month=str(month),asof=asof,
                         fiscal_end=snap['fiscal_end'],filed=snap['filing_known_by'],
                         earnings_yield=snap['earnings_yield'],book_to_market=snap['book_to_market'],
                         roa=snap['roa'],market_cap_proxy_usd=snap['market_cap_proxy_usd']))
p=out/'value_monthly.csv'
with p.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['ticker','available_month','asof','fiscal_end','filed','earnings_yield','book_to_market','roa','market_cap_proxy_usd']);w.writeheader();w.writerows(rows)
if not rows:raise SystemExit('Empty value data')
manifest={'source_commit':'5c1052d978375a97983e461f6632d08cf326d0c7',
 'rows':len(rows),'tickers':len({r['ticker'] for r in rows}),
 'source_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in DATA.glob('*') if f.is_file()},
 'csv_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
 'limits':['SEC annual observations with filed dates, prior month close, as-filed shares and vendor historical splits, not certified issuer-level capitalizations.',
 'Archived mapping and data coverage not independently PIT certified; complete-accounting-data requirement inherited from sec_snapshot.',
 'Known ambiguous classes excluded but not exhaustive; no guarantee of exact historical share count between filings. No analyst consensus.']}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('VALUE_EXPORT',len(rows),manifest['tickers'],flush=True)
