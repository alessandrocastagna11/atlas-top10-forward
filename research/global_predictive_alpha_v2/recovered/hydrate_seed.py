"""Expand a reduced exact-replay seed; no network or new market data."""
import argparse, hashlib
from pathlib import Path
import numpy as np
import pandas as pd

SEED_SHA256 = "446b7ed02beec7a739e26bd82fd3819a2d8ce3712bf37de6cd321878bce31a20"
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--seed',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
with a.seed.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=SEED_SHA256:
        raise ValueError('Frozen reduced seed SHA-256 mismatch')
with np.load(a.seed,allow_pickle=False) as z:
    d={k:z[k] for k in z.files}
P=d['P']; F=pd.DataFrame(P).ffill(limit=5)
raw=np.where(d.pop('raw_valid'),1.0,np.nan)
d.update(raw=raw,C=F.to_numpy(),Mom12=(F.shift(21)/F.shift(252)-1).to_numpy(),Mom6=(F.shift(21)/F.shift(126)-1).to_numpy())
np.savez_compressed(a.out,**d)
print('Expanded reduced panel:',a.out)
