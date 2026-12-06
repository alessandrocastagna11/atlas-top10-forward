"""Independent historical-data acquisition and frozen equity model parity gate.

A legacy snapshot supplies the comparison universe and cash-rate control only.
No legacy price is used to fill missing native observations. Raw histories stay
in temporary runner storage. No broker or legacy ledger write access.
"""
from __future__ import annotations
import argparse,concurrent.futures,datetime as dt,hashlib,io,json,math,os,sys,threading,time
from pathlib import Path
from urllib.parse import quote,urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from .store import encode,digest
from .parallel import due
from .pac_pair import git_blob,read,save
UTC=dt.timezone.utc
NUMERIC=['adj_open','adj_close','raw_close','volume','dividend']

class RateGate:
    def __init__(self):
        self.lock=threading.Lock();self.next=0.;self.blocked=0.
    def wait(self):
        with self.lock:
            now=time.monotonic()
            if now<self.blocked:raise RuntimeError('PROVIDER_RATE_LIMIT')
            slot=max(self.next,now);self.next=slot+.12
        if slot>now:time.sleep(slot-now)
        with self.lock:
            if time.monotonic()<self.blocked:raise RuntimeError('PROVIDER_RATE_LIMIT')
    def limit(self,seconds):
        with self.lock:self.blocked=max(self.blocked,time.monotonic()+max(30,min(300,seconds)))

def metadata(frame):
    row=frame.iloc[-1]
    return str(row['quote_currency']),float(row['quote_unit_scale']),str(row['listing_exchange_vendor'])

def parse_chart(raw,symbol,session,expected,clock,sessions):
    chart=json.loads(raw)['chart']
    if chart.get('error') or len(chart.get('result') or [])!=1:raise ValueError('INVALID_CHART')
    a=chart['result'][0];m=a['meta'];currency,scale=sessions.normalize_currency(m['currency'])
    fx=symbol.endswith('=X')
    _,market=sessions.venue(symbol)
    if m['symbol'].upper()!=symbol.upper() or (currency,scale,m['exchangeName'])!=expected:
        raise ValueError('LISTING_IDENTITY_MISMATCH')
    zone=ZoneInfo(m['exchangeTimezoneName'])
    if not fx and zone.key!=market.zone:raise ValueError('LISTING_TIMEZONE_MISMATCH')
    ts=a['timestamp'];q=a['indicators']['quote'][0]
    adj=(a['indicators'].get('adjclose') or [{}])[0].get('adjclose')
    source='VENDOR_ADJUSTED_CLOSE'
    if not adj and fx:adj=q['close'];source='FX_RAW_CLOSE_NO_CORPORATE_ACTIONS'
    if not adj or any(len(x)!=len(ts) for x in (adj,q['close'],q['open'],q['volume'])):
        raise ValueError('MALFORMED_HISTORY')
    dates=[dt.datetime.fromtimestamp(x,UTC).astimezone(zone).date() for x in ts]
    rows={};duplicates=0
    for i,day in enumerate(dates):
        if day>session or day<dt.date(2023,1,1) or not sessions.is_final_bar(symbol,day,clock):continue
        if fx and day.weekday()>=5:continue
        op,cl,ac=q['open'][i],q['close'][i],adj[i]
        if any(not isinstance(x,(int,float)) or not math.isfinite(x) or x<=0 for x in (op,cl,ac)):continue
        v=q['volume'][i]
        v=float(v) if isinstance(v,(int,float)) and math.isfinite(v) else None
        values=(op*ac/cl*scale,ac*scale,cl*scale,v)
        if day in rows:
            if rows[day]!=values:raise ValueError('CONFLICTING_HISTORY_DUPLICATE')
            duplicates+=1
        rows[day]=values
    if len(rows)<300:raise ValueError('HISTORY_UNDER_300_SESSIONS')
    frame=pd.DataFrame.from_dict(rows,orient='index',columns=NUMERIC[:4]).sort_index()
    frame.index=pd.DatetimeIndex(frame.index,name='Date');frame['dividend']=0.
    for event in (a.get('events',{}).get('dividends') or {}).values():
        day=pd.Timestamp(dt.datetime.fromtimestamp(int(event['date']),UTC).astimezone(zone).date())
        amount=float(event['amount'])*scale
        if not math.isfinite(amount) or amount<0:raise ValueError('INVALID_DIVIDEND_EVENT_AMOUNT')
        if frame.index[0]<=day<=frame.index[-1] and day not in frame.index:
            raise ValueError('DIVIDEND_EVENT_WITHOUT_COMPLETED_BAR')
        if day in frame.index:frame.loc[day,'dividend']+=amount
    frame['adjustment_source']=source
    frame['source_host']='DATAHUB_INDEPENDENT_TRANSPORT'
    frame['source_sha256']=digest(raw);frame['observed_at_utc']=clock.isoformat()
    frame['listing_exchange_vendor']=m['exchangeName'];frame['quote_currency']=currency;frame['quote_unit_scale']=scale
    return frame,duplicates

def history(symbol,session,expected,sessions,gate,required_date,*,hosts=('query1','query2','query1')):
    beg=int(dt.datetime(2023,1,1,tzinfo=UTC).timestamp())
    errors=[]
    for host in hosts:
        try:
            gate.wait();clock=dt.datetime.now(UTC)
            end=int(min(clock+dt.timedelta(days=1),dt.datetime.combine(session+dt.timedelta(days=3),dt.time.min,UTC)).timestamp())
            args=urlencode({'period1':beg,'period2':end,'interval':'1d','events':'div,splits','includeAdjustedClose':'true'})
            url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+quote(symbol,safe='')+'?'+args
            req=Request(url,headers={'User-Agent':'Mozilla/5.0 Atlas DataHub SHADOW','Cache-Control':'no-cache','Accept':'application/json'})
            with urlopen(req,timeout=22) as f:raw=f.read(12_000_001)
            if len(raw)>12_000_000:raise ValueError('OVERSIZED_HISTORY')
            frame,dup=parse_chart(raw,symbol,session,expected,dt.datetime.now(UTC),sessions)
            if str(frame.index[-1].date())!=required_date:raise ValueError('REQUIRED_CLOSE_MISMATCH')
            return frame,{'status':'HEALTHY','provider_host':host,'rows':len(frame),'identical_duplicates':dup,'source_sha256':digest(raw)}
        except HTTPError as e:
            errors.append('HTTP_'+str(e.code))
            if e.code==429:
                try:delay=int(e.headers.get('Retry-After','60'))
                except (ValueError,TypeError):delay=60
                gate.limit(delay);break
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:
            errors.append(str(e) if isinstance(e,(ValueError,RuntimeError)) and str(e).replace('_','').isalnum() and len(str(e))<100 else type(e).__name__)
            if 'PROVIDER_RATE_LIMIT' in errors:break
    return None,{'status':'BLOCKED','errors':errors}

def compare_history(ref,new):
    a=ref[NUMERIC];b=new[NUMERIC]
    if not a.index.equals(b.index):return {'status':'SESSION_INDEX_DIFFERS','ref_rows':len(a),'native_rows':len(b)}
    x=a.to_numpy(dtype=float);y=b.to_numpy(dtype=float)
    equal=np.isclose(x,y,rtol=1e-8,atol=1e-8,equal_nan=True)
    fields={}
    for i,name in enumerate(NUMERIC):
        u=x[:,i];v=y[:,i];valid=np.isfinite(u)&np.isfinite(v)
        delta=np.abs(u[valid]-v[valid]);relative=delta/np.maximum(np.maximum(np.abs(u[valid]),np.abs(v[valid])),1e-12)
        fields[name]={'different_cells':int((~equal[:,i]).sum()),
          'missingness_mismatch':int((np.isfinite(u)!=np.isfinite(v)).sum()),
          'max_abs_delta':float(delta.max()) if len(delta) else None,
          'max_relative_delta':float(relative.max()) if len(relative) else None,
          'relative_over_1ppm':int((relative>1e-6).sum()),
          'relative_over_1bp':int((relative>1e-4).sum()),
          'last_cell_matches':bool(equal[-1,i]) if len(u) else None}
        if name=='dividend':
            # Preserve exact dated evidence, including zero vs nonzero events.
            # Never round, substitute, or relax the parity threshold.
            fields[name]['event_differences']=[
                {'session':str(a.index[j].date()),
                 'reference':float(u[j]) if np.isfinite(u[j]) else None,
                 'native':float(v[j]) if np.isfinite(v[j]) else None,
                 'absolute_delta':float(abs(u[j]-v[j])) if valid[j] else None,
                 'native_to_reference_ratio':float(v[j]/u[j]) if valid[j] and u[j]!=0 and np.isfinite(v[j]/u[j]) else None}
                for j in np.flatnonzero(~equal[:,i])]
            fields[name]['reference_source_sha256']=str(ref['source_sha256'].iloc[-1]) if 'source_sha256' in ref and len(ref) else None
            fields[name]['native_source_sha256']=str(new['source_sha256'].iloc[-1]) if 'source_sha256' in new and len(new) else None
    return {'status':'MATCH' if equal.all() else 'VALUES_DIFFER','rows':len(a),
        'different_cells':int((~equal).sum()),'fields':fields}

def rank_hash(model,day):
    eligible=(model.eligible.loc[day]&model.membership.loc[day]).fillna(False)
    score=model.path_score.loc[day].where(eligible).dropna().sort_index()
    ranks=score.rank(ascending=False,method='min')
    return {'eligible_count':len(score),'rank_sha256':digest(encode({s:int(v) for s,v in ranks.items()})),
            'score_sha256_rounded_8dp':digest(encode({s:round(float(v),8) for s,v in score.items()}))}

def confidence_signature(proposal):
    return {'min_order_eur':proposal['min_order_eur'],'target_total_equity_value_eur':proposal['target_total_equity_value_eur'],
        'targets':[{k:x[k] for k in ('ticker','weight_pct','indicative_new_buy_eur','meets_minimum_order_threshold')} for x in proposal['possible_candidates']]}

def confidence_match(a,b):
    if a['min_order_eur']!=b['min_order_eur'] or abs(a['target_total_equity_value_eur']-b['target_total_equity_value_eur'])>.01:return False
    if [x['ticker'] for x in a['targets']]!=[x['ticker'] for x in b['targets']]:return False
    return all(abs(x['weight_pct']-y['weight_pct'])<=.001 and abs(x['indicative_new_buy_eur']-y['indicative_new_buy_eur'])<=.01 and x['meets_minimum_order_threshold']==y['meets_minimum_order_threshold'] for x,y in zip(a['targets'],b['targets']))

def run(root,out,work):
    # Frozen code checkouts; source input checkout can be rolling, but no
    # mutable code from it is imported or used to execute a model.
    conf=root/'conf_code/strict_shadow/v4_exact_source'
    sys.path[:0]=[str(conf.resolve()),str((root/'top5_code/challenger_top5').resolve())]
    import live_model as lm,run_live as rl,shared_inputs,market_sessions as sessions
    from model_proposal import proposal
    import importlib.util
    spec=importlib.util.spec_from_file_location('atlas_top5_frozen',(root/'top5_code/challenger_top5/run.py').resolve())
    top=importlib.util.module_from_spec(spec);spec.loader.exec_module(top)
    now=dt.datetime.now(UTC);target=due(now)
    forward=root/'reference/strict_shadow/v4_exact_source/forward'
    st=read(forward/'latest_status.json');desc=st.get('last_verified_shared_input') or st['shared_input']
    session=dt.date.fromisoformat(desc['decision_session']);day=pd.Timestamp(session)
    result={'schema':1,'mode':'EQUITY_FULL_HISTORY_SIGNAL_PARITY','session':str(session),'target_session':target,
      'reference_sha256':desc['sha256'],'roster_sha256':desc['roster_sha256'],
      'cash_rate_control':'SHARED_LEGACY_CASH_SERIES_NOT_INDEPENDENT','roster_control':'LEGACY_AS_RECORDED_VINTAGES_NOT_INDEPENDENT',
      'real_money_orders':0,'formal_30_session_window_started':False,'engines':{},
      'started_at_utc':now.isoformat(),'status':'BLOCKED'}
    if str(session)>target:raise ValueError('FUTURE_REFERENCE_NO_PARITY')
    result['reference_is_current']=str(session)==target
    result['qualification_scope']='CURRENT_BASELINE' if str(session)==target else 'HISTORICAL_BASELINE_RECHECK_NOT_LIVE'
    result['historical_pit_certified']=False
    vintages,ref,cash=shared_inputs.load(forward,desc,str(session),desc['roster_sha256'])
    gate=RateGate();frames={};audit={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        jobs={pool.submit(history,s,session,metadata(f),sessions,gate,str(f.index[-1].date())):s for s,f in ref.items()}
        for future in concurrent.futures.as_completed(jobs):
            s=jobs[future];f,a=future.result();audit[s]=a
            if f is not None:frames[s]=f;a.update(compare_history(ref[s],f))
    result['coverage']={'required':len(ref),'received':len(frames),'full_history_matches':sum(a['status']=='MATCH' for a in audit.values())}
    result['history_audit']=audit
    result['field_summary']={}
    for k in NUMERIC:
        records=[a['fields'][k] for a in audit.values() if 'fields' in a]
        result['field_summary'][k]={'series_compared':len(records),
            'series_with_differences':sum(x['different_cells']>0 for x in records),
            'different_cells':sum(x['different_cells'] for x in records),
            'missingness_mismatch':sum(x['missingness_mismatch'] for x in records),
            'relative_over_1ppm':sum(x['relative_over_1ppm'] for x in records),
            'relative_over_1bp':sum(x['relative_over_1bp'] for x in records),
            'max_relative_delta':max((x['max_relative_delta'] for x in records if x['max_relative_delta'] is not None),default=None)}
    result['autonomous_release_gate']={'status':'BLOCKED_PENDING_REVIEW','required':['COMPLETE_VALID_HISTORY','REVIEW_HISTORICAL_DIFFERENCES','FULL_RANK_AND_TARGET_PARITY','ISOLATED_LEDGER_REPLAY','PREOPEN_PROVENANCE','APPEND_ONLY_ACCOUNTING'],
        'tolerance_unchanged':True,'authorization':'NO_AUTOMATIC_PROMOTION'}
    if set(ref)!=set(frames):
        result['reason']='INCOMPLETE_INDEPENDENT_HISTORY'
        save(out/'latest.json',result);return
    # Do not silently substitute adjusted history even if current closes match.
    # Signal differences can be diagnosed, not used for autonomous fills.
    native_hash=digest(encode({s:a['source_sha256'] for s,a in audit.items()}))
    result['native_input_sha256']=native_hash
    # Baseline state is immutable and never treated as a current account on a later day.
    base=read(root/'output/datahub_shadow/pairs/baselines.json')['pairs']
    same_base=str(session)==base['confidence70']['session']
    if not same_base:
        result['reason']='BASELINE_STATE_NOT_CURRENT_SIGNAL_ONLY'
        save(out/'latest.json',result);return
    def initial(name,rootdir):
        info=base[name];raw=(rootdir/info['state_path']).read_bytes()
        if git_blob(raw)!=info['git_blob_sha1']:raise ValueError('BASELINE_BLOB_MISMATCH')
        return json.loads(raw)
    cstate=initial('confidence70',root/'conf_code');tstate=initial('top5_mom10',root/'top5_code')
    cpos=rl.positions_asof(cstate['orders'],session);tpos=rl.positions_asof(tstate['orders'],session)
    original_start=lm.START_PAPER
    def calc_conf(data):
        lm.START_PAPER=original_start
        m,meta=lm.build_model(vintages,session,data,shared_cash_rate=cash)
        return confidence_signature(proposal(m,meta,session,cpos,cstate['last_nav_eur'])),rank_hash(m,day)
    try:
        legacy,legacy_rank=calc_conf(ref);native,native_rank=calc_conf(frames)
        published=confidence_signature(read(forward/'proposal_last_close.json'))
        same=confidence_match(legacy,native);pub=confidence_match(legacy,published)
        result['engines']['confidence70']={'status':'SIGNAL_PARITY_VERIFIED' if same and pub and legacy_rank['rank_sha256']==native_rank['rank_sha256'] else 'REVIEW_REQUIRED',
          'reference_replay_matches_published':pub,'targets_match':same,'ranking_match':legacy_rank['rank_sha256']==native_rank['rank_sha256'],
          'legacy':legacy,'native':native,'legacy_rank':legacy_rank,'native_rank':native_rank,
          'independent_ledger':'NOT_RUNNING','new_orders':0}
    except Exception as e:result['engines']['confidence70']={'status':'BLOCKED','error_type':type(e).__name__}
    def calc_top(data):
        lm.START_PAPER=top.START
        m,meta=lm.build_model(vintages,session,data,shared_cash_rate=cash)
        cfg=top.setup(m,vintages)
        return top.choose_targets(m,cfg,day,tpos),rank_hash(m,day),m,meta,cfg
    try:
        legacy,lr,_,_,_=calc_top(ref)
        native,nr,m,meta,cfg=calc_top(frames)
        published=read(root/'top5_code/challenger_top5/latest_status.json')['current_indicative_targets']
        same=top.same_targets(legacy,native);pub=top.same_targets(legacy,published)
        result['engines']['top5_mom10']={'status':'SIGNAL_PARITY_VERIFIED' if same and pub and lr['rank_sha256']==nr['rank_sha256'] else 'REVIEW_REQUIRED',
            'reference_replay_matches_published':pub,'targets_match':same,'ranking_match':lr['rank_sha256']==nr['rank_sha256'],
            'legacy':legacy,'native':native,'legacy_rank':lr,'native_rank':nr,'independent_ledger':'NOT_RUNNING','new_orders':0}
    except Exception as e:result['engines']['top5_mom10']={'status':'BLOCKED','error_type':type(e).__name__}
    # Export an ephemeral data-only bundle for the separate Alpha environment.
    # Never publish this to the public repository.
    work.mkdir(parents=True,exist_ok=True)
    supplemental={}
    for s in ('EFA','EEM'):
        if s not in frames:
            f,a=history(s,session,('USD',1.,'PCX'),sessions,gate,str(session))
            if f is not None:supplemental[s]=f
    if all(s in frames or s in supplemental for s in ('EFA','EEM')):
        for name,data in [('legacy',ref),('native',frames)]:
            panel={}
            for s in set(st['universe_transition_audit']['active_symbols'])|{'SPY','EFA','EEM'}:
                frame=data.get(s) if s in data else supplemental.get(s)
                c=str(frame['quote_currency'].iloc[-1])
                # Preserve the frozen Alpha shared_ranking.to_eur formula,
                # including its existing unit-scale treatment; audit separately.
                price=frame['adj_close']*frame['quote_unit_scale']
                if c!='EUR':price=price.div(data['EUR'+c+'=X']['adj_close'])
                panel[s]=price
            idx=data['SPY'].index
            pd.DataFrame(panel,index=idx).to_csv(work/(name+'.csv'))
        save(work/'alpha_manifest.json',{'session':str(session),'roster':sorted(st['universe_transition_audit']['active_symbols']),
          'supplemental_benchmarks_shared_control':sorted(supplemental),'native_input_sha256':native_hash})
        result['engines']['alpha_v2']={'status':'PENDING_SEPARATE_ALPHA_KERNEL','independent_ledger':'NOT_RUNNING'}
    else:result['engines']['alpha_v2']={'status':'BLOCKED_MISSING_BENCHMARK_HISTORY','independent_ledger':'NOT_RUNNING'}
    result['status']='SIGNALS_COMPUTED_NO_AUTONOMOUS_FILLS'
    result['finished_at_utc']=dt.datetime.now(UTC).isoformat()
    save(out/'latest.json',result)
    print(json.dumps({'coverage':result['coverage'],'engines':{k:v['status'] for k,v in result['engines'].items()}}))

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--work',type=Path,required=True);a=p.parse_args()
    try:run(a.root.resolve(),a.out.resolve(),a.work.resolve())
    except Exception as e:
        save(a.out/'latest.json',{'mode':'EQUITY_FULL_HISTORY_SIGNAL_PARITY','status':'BLOCKED','error_type':type(e).__name__,
             'reason':str(e) if isinstance(e,ValueError) and str(e).replace('_','').isalnum() and len(str(e))<100 else 'CHECK_CI_DIAGNOSTICS',
             'finished_at_utc':dt.datetime.now(UTC).isoformat(),'formal_30_session_window_started':False,'real_money_orders':0})
        raise
if __name__=='__main__':main()
