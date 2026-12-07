import datetime as dt, json,io,hashlib
from pathlib import Path
from urllib.request import urlopen,Request
import pandas as pd,numpy as np
import shared_inputs,market_sessions
from atlas_datahub.equity_parity import history,metadata,RateGate,compare_history
url='https://www.compass-group.com/dam/Investors/Shareholders/compass-share-price-historic.xlsx'
d=Path('reference/strict_shadow/v4_exact_source/forward')
s=json.loads((d/'latest_status.json').read_text())['shared_input']
day=s['decision_session'];_,frames,_=shared_inputs.load(d,s,day,s['roster_sha256'])
ref=frames['CPG.L']
gate=RateGate()
result={'session':day,'source':url,'source_reference_sha256':s['sha256'],'metadata':metadata(ref),'vendor':[]}
for host in ('query1','query2'):
    frame,a=history('CPG.L',dt.date.fromisoformat(day),metadata(ref),market_sessions,gate,str(ref.index[-1].date()),hosts=(host,))
    if frame is None:
        result['vendor'].append(a);continue
    aligned=ref.index.equals(frame.index)
    v={'host':host,'audit':compare_history(ref,frame),'index_match':aligned}
    if aligned:
        ratio=frame.raw_close/ref.raw_close
        changed=ratio[abs(ratio-1)>1e-6]
        v.update(first_difference=str(changed.index.min()),last_difference=str(changed.index.max()),
            ratio_min=float(changed.min()) if len(changed) else None,ratio_max=float(changed.max()) if len(changed) else None,
            sample=[{'date':str(t.date()),'reference':float(ref.raw_close.loc[t]),'native':float(frame.raw_close.loc[t]),
                     'ratio':float(ratio.loc[t])} for t in (ref.index[0],pd.Timestamp('2026-03-31'),pd.Timestamp('2026-04-01'),ref.index[-1]) if t in ratio.index])
    result['vendor'].append(v)
try:
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as f:raw=f.read(10_000_001)
    if len(raw)>10_000_000:raise ValueError('oversize workbook')
    workbook=pd.ExcelFile(io.BytesIO(raw))
    result['issuer_sha256']=hashlib.sha256(raw).hexdigest()
    result['sheets']=[]
    for name in workbook.sheet_names:
        tab=pd.read_excel(workbook,sheet_name=name,header=None)
        result['sheets'].append({'name':name,'rows':len(tab),'columns':len(tab.columns),
            'first_rows':tab.head(12).astype(str).values.tolist(),'last_rows':tab.tail(4).astype(str).values.tolist()})
except Exception as e:result['issuer_acquisition_error']=str(e)
Path('cpg-audit.json').write_text(json.dumps(result,indent=2,allow_nan=False))
print(json.dumps(result,allow_nan=False))
