"""Use the pinned original Alpha kernel in its own dependency environment."""
import argparse,datetime as dt,json,sys
from pathlib import Path
import pandas as pd
from .pac_pair import read,save
from .store import digest,encode
def run(root,work,out):
    sys.path.insert(0,str((root/'alpha_code').resolve()))
    from research.global_predictive_alpha_v2.ranking import rank_as_of
    m=read(work/'alpha_manifest.json');day=pd.Timestamp(m['session'])
    result=read(out/'latest.json')
    if m['native_input_sha256']!=result['native_input_sha256']:raise ValueError('INPUT_DIGEST_MISMATCH')
    ranks={}
    for kind in ('legacy','native'):
        p=pd.read_csv(work/(kind+'.csv'),index_col=0,parse_dates=True)
        a=rank_as_of(p[m['roster']],p[['SPY','EFA','EEM']],day).dropna(subset=['rank'])
        ranks[kind]={'eligible':len(a),'rank_sha256':digest(encode({s:int(v) for s,v in a['rank'].items()})),
          'top10':[{'symbol':s,'rank':int(r['rank']),'score':float(r['score'])} for s,r in a.head(10).iterrows()]}
    published=read(root/'alpha_code/alpha_v2_live/latest.json')['signal']
    if published['session']!=m['session']:raise ValueError('ALPHA_REFERENCE_SESSION_MISMATCH')
    same=ranks['legacy']['rank_sha256']==ranks['native']['rank_sha256']
    pub=[x['symbol'] for x in ranks['legacy']['top10']]==[x['symbol'] for x in published['top']]
    result['engines']['alpha_v2']={'status':'SIGNAL_PARITY_VERIFIED' if same and pub else 'REVIEW_REQUIRED',
        'ranking_match':same,'reference_top10_matches_published':pub,'legacy':ranks['legacy'],'native':ranks['native'],
        'supplemental_benchmarks_shared_control':m['supplemental_benchmarks_shared_control'],'independent_ledger':'NOT_RUNNING','new_orders':0}
    save(out/'latest.json',result)
    print(json.dumps(result['engines']['alpha_v2']))
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if not (a.work/'alpha_manifest.json').exists():return
    run(a.root,a.work,a.out)
if __name__=='__main__':main()
