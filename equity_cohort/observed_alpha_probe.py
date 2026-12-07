"""Native Alpha ranking qualification on the actual independently acquired bundle."""
import datetime as dt,sys
from pathlib import Path
from research.global_predictive_alpha_v2 import live_observer as o
w=Path(sys.argv[1]).resolve();directory=w/'native/strict_shadow/v4_exact_source/forward'
desc=o.json.loads((directory/'latest_status.json').read_text())['shared_input']
def get_shared(root,day):
    assert day.isoformat()==desc['decision_session']
    return 'cbeb973a0d45dfc35d523e45602c87c45266d56a',directory/'latest_status.json',directory/'shared_inputs/latest.zip',o.utc_now(),desc['roster_sha256']
o.get_shared=get_shared
r=o.calculate_signal(dt.date.fromisoformat(desc['decision_session']))
assert r['active_count']==300 and r['eligible_count']>=10
print('NATIVE_RANKING_AVAILABLE','alpha_v2',r['eligible_count'],r['archive_sha256'])
