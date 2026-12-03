"""Verify byte-exact replay outputs against the original recovered run."""
import argparse,hashlib,json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--replay',type=Path,required=True)
    a=p.parse_args()
    expected=json.loads((ROOT/'RECOVERY_MANIFEST.json').read_text())
    for name in ('comparison.csv','nav.csv'):
        actual=digest(a.replay/name)
        assert actual==expected['expected_output_sha256'][name],(name,actual,'Byte parity failed: inspect numeric differences and runtime before claiming equivalence')
    df=pd.read_csv(a.replay/'nav.csv')
    r=pd.read_csv(a.replay/'comparison.csv')
    assert len(df)==3478 and df.date.is_unique and len(r)==4
    assert int(r.loc[r.window=='full','orders'].iloc[0])==604
    print(json.dumps({'status':'REPLAY_BYTE_PARITY_VERIFIED','nav_rows':len(df),'orders_full':604},indent=2))
if __name__=='__main__':main()
