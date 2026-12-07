"""Use only the current independently acquired native input in Alpha SHADOW.

The original observer and financial kernel run unchanged except the declared
execution quarantine. Reference roster, FX and corporate-action controls are
disclosed in native_audit.json. No remote native archive is claimed.
"""
from __future__ import annotations
import datetime as dt,os,subprocess,sys
from pathlib import Path
from research.global_predictive_alpha_v2 import live_observer as o,fresh_cycle as f
from research.global_predictive_alpha_v2.preflight import file_sha256
def main():
    directory=Path(os.environ['ATLAS_NATIVE_FORWARD'])
    st=o.json.loads((directory/'latest_status.json').read_text())
    desc=st['shared_input'];bundle=directory/'shared_inputs/latest.zip'
    assert file_sha256(bundle)==desc['sha256']
    commit=os.environ['ATLAS_REFERENCE_COMMIT']
    orig=o.fetch
    def fetch(url,limit):
        prefix=f'https://raw.githubusercontent.com/{o.REPOSITORY}/{commit}/{o.SOURCE_DIR}/'
        if url==prefix+'latest_status.json':p=directory/'latest_status.json'
        elif url==prefix+'shared_inputs/latest.zip':p=bundle
        else:return orig(url,limit)
        data=p.read_bytes()
        if len(data)>limit:raise ValueError('NATIVE_INPUT_TOO_LARGE')
        return data
    def get_shared(root,day):
        if desc['decision_session']!=day.isoformat():raise ValueError('NATIVE_SESSION_MISMATCH')
        return commit,directory/'latest_status.json',bundle,o.utc_now(),desc['roster_sha256']
    o.fetch=fetch;o.get_shared=get_shared
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args()
    rc=f.run(a.root,dt.datetime.now(dt.timezone.utc))
    # Explicitly label the native account non-authoritative.
    latest=a.root/'alpha_v2_dec08/latest.json';j=o.json.loads(latest.read_text());j['authoritative']=False;j['input_mode']='NATIVE_SHADOW_WITH_DISCLOSED_CONTROLS';o.save(latest,j)
    raise SystemExit(rc)
if __name__=='__main__':main()
