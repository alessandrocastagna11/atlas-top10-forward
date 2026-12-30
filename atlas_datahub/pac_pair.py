"""Prospective independent PAC PAPER pilot using the frozen original decision/accounting functions.

Only the simulated ledger and summary are persisted. Full provider histories
are acquired in the isolated runner and never published. Seed from a pinned
immutable state exactly once; do not copy any subsequent legacy decisions.
"""
import argparse,csv,datetime as dt,hashlib,json,math,sys
from pathlib import Path
from urllib.parse import quote,urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from zoneinfo import ZoneInfo
from .store import encode,digest

UTC=dt.timezone.utc
LISTINGS={'EUNL.DE':('GER','Europe/Berlin'),'CSBGE3.MI':('MIL','Europe/Rome')}
FIELDS=('state_label','core_in','satellite_in','bull','pending_original_actions','target_equity_fraction')

def read(path):return json.loads(Path(path).read_text())
def save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_bytes(encode(obj));tmp.replace(path)
def git_blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def decision_signature(signal):
    return {**{k:signal[k] for k in FIELDS},'macro_score':signal['stress']['score'],
        'defensive_recommendation':signal['defensive']['recommendation']}

def parse_history(payload,ticker,start,cutoff,calendar):
    result=json.loads(payload)['chart']['result']
    if not isinstance(result,list) or len(result)!=1:raise ValueError('AMBIGUOUS_CHART')
    series=result[0];meta=series['meta'];exchange,zone=LISTINGS[ticker]
    if (meta.get('symbol')!=ticker or meta.get('currency')!='EUR'
            or meta.get('exchangeName')!=exchange or meta.get('exchangeTimezoneName')!=zone):
        raise ValueError('LISTING_IDENTITY_MISMATCH')
    timestamps=series['timestamp'];adj=series['indicators']['adjclose'][0]['adjclose']
    if len(adj)!=len(timestamps):raise ValueError('ADJUSTED_HISTORY_LENGTH_MISMATCH')
    out={}
    for ts,x in zip(timestamps,adj):
        day=dt.datetime.fromtimestamp(ts,UTC).astimezone(ZoneInfo(zone)).date().isoformat()
        if not start<=day<=cutoff or not calendar.is_session(day):continue
        if not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) or x<=0:
            continue
        if day in out and out[day]!=float(x):raise ValueError('CONFLICTING_ADJUSTED_DAILY_BARS')
        out[day]=float(x)
    if len(out)<160 or max(out,default='')!=cutoff:raise ValueError('INCOMPLETE_ADJUSTED_HISTORY')
    return [{'date':d,'close':v} for d,v in sorted(out.items())]

def fetch_history(pac,cfg,ticker,now,*,sealed_tail=None):
    cutoff=pac.completed_cutoff(now,ticker).isoformat();start=cfg['history_start']
    start_ts=int(dt.datetime.combine(dt.date.fromisoformat(start),dt.time.min,UTC).timestamp())
    end_ts=int((now+dt.timedelta(days=1)).timestamp())
    args=urlencode({'period1':start_ts,'period2':end_ts,'interval':'1d','events':'div,splits','includeAdjustedClose':'true'})
    candidate=None
    for host in ('query1','query2'):
        try:
            url='https://'+host+'.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+'?'+args
            req=Request(url,headers={'User-Agent':'Mozilla/5.0 Atlas DataHub SHADOW','Cache-Control':'no-cache'})
            with urlopen(req,timeout=25) as f:raw=f.read(8_000_001)
            if len(raw)>8_000_000:raise ValueError('OVERSIZED_HISTORY')
            cal=pac.listing_calendar(ticker)
            try:
                rows=parse_history(raw,ticker,start,cutoff,cal)
            except ValueError as exc:
                if str(exc)!='INCOMPLETE_ADJUSTED_HISTORY' or sealed_tail!=cutoff:
                    raise
                # Both exact listings must still pass the combined hash in pac_exact_pair.
                prior=str(cal.previous_session(cutoff).date())
                rows=parse_history(raw,ticker,start,prior,cal)
                candidate=rows,dict(provider='YAHOO_'+host.upper(),source_sha256=digest(raw),
                     rows=len(rows),last_session=prior,missing_tail=cutoff,
                     observed_at_utc=dt.datetime.now(UTC).isoformat())
                continue
            return rows,{'provider':'YAHOO_'+host.upper(),'source_sha256':digest(raw),
                         'rows':len(rows),'last_session':rows[-1]['date'],'observed_at_utc':dt.datetime.now(UTC).isoformat()}
        except HTTPError as e:
            if e.code==429:break
        except (OSError,ValueError,TypeError,KeyError,IndexError):pass
    if candidate is not None:return candidate
    raise ValueError('NO_VERIFIED_HISTORY_'+ticker)

def compare_seed_history(path,rows):
    with Path(path).open(newline='',encoding='utf-8') as f:
        original={x['date']:float(x['close']) for x in csv.DictReader(f)}
    incoming={x['date']:x['close'] for x in rows}
    missing=sorted(set(original)-set(incoming))
    if missing:raise ValueError('TRUNCATED_SEED_HISTORY')
    return {'seed_rows':len(original),'matching':sum(math.isclose(v,incoming[d],rel_tol=1e-8,abs_tol=1e-8) for d,v in original.items()),
        'revised':sum(not math.isclose(v,incoming[d],rel_tol=1e-8,abs_tol=1e-8) for d,v in original.items())}

def validate_append(old,new):
    for k in ('orders','contributions','nav'):
        if new[k][:len(old[k])]!=old[k]:raise ValueError('HISTORICAL_LEDGER_CHANGED_'+k)
    if len({x['date'] for x in new['nav']})!=len(new['nav']):raise ValueError('DUPLICATE_NAV')
    if any(x['execution_session']<=x['decision_session'] or x.get('mode')!='VIRTUAL_ONLY' for x in new['orders']):
        raise ValueError('NON_PROSPECTIVE_OR_NON_PAPER_ORDER')
    if new['last_processed_session']<old['last_processed_session']:raise ValueError('SESSION_REGRESSION')

def same_origin(ledger,origin,cfgsha,engine_sha):
    if (ledger['origin']!=origin or ledger['config_sha256']!=cfgsha or ledger['engine_sha256']!=engine_sha
            or digest(encode(ledger['state']))!=ledger['state_sha256']):
        raise ValueError('SHADOW_LEDGER_ORIGIN_OR_INTEGRITY_MISMATCH')
    return ledger['state']

# Explicit, one-time approved code-only migration. No financial reseed.
APPROVED_PAC_MIGRATION=json.loads('{"old_engine_sha256":"6ed27705ac2233ac80a88c75a3e2688b9104c6e8c30c44594686da9dc7cfa843","new_engine_git_blob":"16f996fc6eae8f441a6e02847eeae312d8bb8901","required_state_sha256":"76693910640c15422ad8f2d6a4eb0882ff4d131e87682a930b74b164be4da0ef","last_session":"2026-12-04","release_commit":"2c625a688f00ce267fc99a042a9fc7daf6879baa","qualification_run":47708438168}')

def restore_versioned(ledger,origin,cfgsha,engine_raw,approved=APPROVED_PAC_MIGRATION):
    engine_sha=digest(engine_raw)
    history=list(ledger.get('engine_migrations',[]))
    if ledger['engine_sha256']==engine_sha:
        return same_origin(ledger,origin,cfgsha,engine_sha),history
    state=same_origin(ledger,origin,cfgsha,approved['old_engine_sha256'])
    if (git_blob(engine_raw)!=approved['new_engine_git_blob']
            or ledger['state_sha256']!=approved['required_state_sha256']
            or state['last_processed_session']!=approved['last_session']
            or state.get('pending') is not None):
        raise ValueError('UNAPPROVED_PAC_ENGINE_MIGRATION')
    history.append({**approved,'new_engine_sha256':engine_sha,
        'recorded_at_utc':dt.datetime.now(UTC).isoformat(),
        'financial_state_changed':False})
    return state,history

def run(seed,legacy,out):
    now=dt.datetime.now(UTC)
    spec=read(out.parent/'baselines.json')['pairs']['etf_pac']
    root=seed/'atlas_etf_pac';sys.path.insert(0,str(root.resolve()))
    import engine as pac
    # Code and account are pinned by the checkout; verify the exact baseline blob.
    raw=(root/'state.json').read_bytes()
    if git_blob(raw)!=spec['git_blob_sha1']:raise ValueError('BASELINE_BLOB_MISMATCH')
    initial=json.loads(raw);cfg=read(root/'config.json')
    cfgsha=digest((root/'config.json').read_bytes());engine_raw=(root/'engine.py').read_bytes();engine_sha=digest(engine_raw)
    origin={'commit':spec['source_commit'],'state_blob':spec['git_blob_sha1'],'session':spec['session']}
    ledger_path=out/'ledger.json';existing=read(ledger_path) if ledger_path.exists() else None
    state,migrations=restore_versioned(existing,origin,cfgsha,engine_raw) if existing else (initial,[])
    pac.validate(cfg,state)
    target=pac.completed_cutoff(now,cfg['equity_ticker']).isoformat()
    if not existing and target!=spec['session']:raise ValueError('INITIAL_PARITY_SESSION_MISSED')
    if pac.elapsed_market_sessions(state['last_processed_session'],target,cfg['equity_ticker'])>1:
        raise ValueError('MISSED_SESSION_REVIEW_NO_BACKFILL')
    equity,eqmeta=fetch_history(pac,cfg,cfg['equity_ticker'],now)
    bond,bmeta=fetch_history(pac,cfg,cfg['defensive_ticker'],now)
    seedcmp={}
    for ticker,rows in ((cfg['equity_ticker'],equity),(cfg['defensive_ticker'],bond)):
        seedcmp[ticker]=compare_seed_history(root/'live_cache'/('yahoo_'+pac.v23.safe_ticker_name(ticker)+'.csv'),rows)
    bond=[r for r in bond if r['date']<=target]
    # Reuse official original macro adapters with isolated cache; never inject proxy data.
    macro,refresh=pac.refresh_macro_independently(now)
    if not all(x['online_checked'] for x in refresh.values()):
        raise ValueError('MACRO_SOURCE_REFRESH_FAILED_NO_UNVERIFIED_ADVANCE')
    if pac.completed_cutoff(dt.datetime.now(UTC),cfg['equity_ticker']).isoformat()!=target:
        raise ValueError('SESSION_CHANGED_DURING_ACQUISITION')
    feeds={'equity':equity,'bond':bond,'bond_usable':bool(bond),'macro':macro,'session':target}
    sig=pac.signal(feeds,cfg)
    if sig['decision_session']!=target:raise ValueError('SIGNAL_SESSION_MISMATCH')
    initial_parity=existing['initial_parity'] if existing else (
        decision_signature(sig)==decision_signature(initial['signal_history'][-1]) and
        abs(pac.value(initial,pac.prices_for_session(feeds,target,initial['balances']['BOND']['units']>0))['nav_eur']-initial['nav'][-1]['nav_eur'])<.01)
    if not initial_parity:raise ValueError('BASELINE_DECISION_OR_NAV_PARITY_FAILED')
    updated=state;executed=0
    if target>state['last_processed_session']:
        updated,executed=pac.ledger_process(cfg,state,target,feeds,sig,dt.datetime.now(UTC))
    validate_append(state,updated)
    envelope={'schema':1,'mode':'AUTONOMOUS_PAPER_SHADOW_PAC_PILOT','origin':origin,
        'config_sha256':cfgsha,'engine_sha256':engine_sha,'engine_migrations':migrations,'initial_parity':initial_parity,
        'state_sha256':digest(encode(updated)),'state':updated}
    # Ledger writes are independent of any rolling legacy account data.
    save(ledger_path,envelope)
    report=pac.build_report(cfg,updated,'SHADOW_PILOT_ACTIVE',now)
    current=read(legacy/'atlas_etf_pac/reports/latest_status.json')
    same=current['last_nav_session']==target
    result={'schema':1,'mode':envelope['mode'],'status':'BASELINE_VERIFIED' if target==spec['session'] else 'ACTIVE',
      'real_broker_orders':0,'session':target,'checked_at_utc':dt.datetime.now(UTC).isoformat(),
      'origin':origin,'state_sha256':envelope['state_sha256'],'initial_parity':initial_parity,'engine_sha256':engine_sha,'engine_migrations':migrations,
      'independent_source':True,'same_vendor_yahoo':True,'source_history':{'equity':eqmeta,'bond':bmeta},
      'seed_history_comparison':seedcmp,'macro_sources':{k:{'last_month':v['last_month'],'online_checked':v['online_checked'],'status':v['status']} for k,v in refresh.items()},
      'stress_score':sig['stress']['score'],'macro_source':sig['stress']['source'],
      'shadow_signal':decision_signature(sig),'shadow_nav_eur':report['nav_eur'],'shadow_cash_eur':report['cash_eur'],
      'shadow_twr_pct':report['cumulative_twr_pct'],'shadow_orders_total':report['orders_total'],
      'shadow_new_orders':executed,'legacy_session':current['last_nav_session'],
      'legacy_nav_eur':current['nav_eur'] if same else None,'legacy_twr_pct':current['cumulative_twr_pct'] if same else None,
      'legacy_orders_total':current['orders_total'] if same else None,
      'nav_delta_eur':report['nav_eur']-current['nav_eur'] if same else None,
      'decision_match':decision_signature(sig)==decision_signature(current['latest_signal']) if same and current['latest_signal'] else None,
      'raw_storage':'EPHEMERAL_FULL_HISTORY_NOT_PUBLISHED','formal_30_session_window_started':False}
    save(out/'latest.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('source_history','macro_sources')}))

def main():
    p=argparse.ArgumentParser();p.add_argument('--seed',type=Path,required=True);p.add_argument('--legacy',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:run(a.seed,a.legacy,a.out)
    except Exception as e:
        # Never destroy or reseed a prior ledger on error.
        save(a.out/'latest.json',{'mode':'AUTONOMOUS_PAPER_SHADOW_PAC_PILOT','status':'BLOCKED',
            'checked_at_utc':dt.datetime.now(UTC).isoformat(),'error_type':type(e).__name__,
            'reason':str(e) if isinstance(e,ValueError) and str(e).replace('_','').isalnum() and len(str(e))<120 else 'CHECK_PRIVATE_WORKFLOW_DIAGNOSTICS',
            'real_broker_orders':0,'formal_30_session_window_started':False})
        raise
if __name__=='__main__':main()
