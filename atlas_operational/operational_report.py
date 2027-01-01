"""Read-only, commit-pinned Atlas status report. No financial or model writes."""
from __future__ import annotations
import base64, concurrent.futures, datetime as dt, hashlib, json, math, os, sys
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from eod_recovery import due_session
import supervision as monitor

UTC=dt.timezone.utc
ROUTES={'confidence70','top5_mom10','hybrid_v66','ensemble40','robust','alpha_v2','etf_pac'}

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def require(ok,why):
    if not ok: raise ValueError(why)

def finite(v):
    return isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v)

def summarize(name,ledger,report):
    ledger_only=False
    if name=='alpha_v2':
        s=ledger['state']; h=ledger['state_sha256']
        day=s['session']; nav=s['nav_net_eur']; cash=s['kernel']['cash']
        orders=s['kernel']['orders']; positions=sum(q>0 for q in s['kernel']['q'])
        approx=sum(e.get('execution_mode','').startswith('PAPER_FLEX') and e['action'] in ('BUY','SELL') for e in s['events'])
        require(s['real_money_orders']==0 and report['real_money_orders']==0,'NON_PAPER')
        require(report['state_sha256']==h and report['session']==day,'REPORT_LEDGER_MISMATCH')
        require(report['orders']==orders and report['positions']==positions,'REPORT_COUNTS_MISMATCH')
        require(sum(e['action'] in ('BUY','SELL') for e in s['events'])==orders,'ORDER_COUNT_MISMATCH')
        # A later BLOCKED diagnostic may omit FLEX fields. The committed
        # event log, not that diagnostic, determines the mark provenance.
        flex=[e for e in s['events'] if e.get('session')==day and
              e.get('execution_mode','').startswith('PAPER_FLEX')]
        evidence=flex[-1] if flex else {}
        quality='ESTIMATED_PREVIOUS_CLOSE' if flex else report.get('nav_quality','EXACT_OR_UNSPECIFIED')
        extra={'frozen_holdings':evidence.get('frozen_holdings',{}),
               'price_coverage':report.get('price_coverage',{}),
               'blocked_symbols':report.get('blocked_symbols',{}),'approximate_orders':approx,'nav_quality':quality,
               'decision_session':evidence.get('decision_session',report.get('decision_session')),
               'quote_session':evidence.get('quote_session',report.get('quote_session')),
               'executed_at_utc':evidence.get('executed_at_utc',report.get('executed_at_utc'))}
    elif name=='etf_pac':
        s=ledger['state']; h=ledger['state_sha256'];day=s['last_session']
        nav=s['last_nav']; cash=s['core']['cash']+s['sat']['cash']+s['def_cash']
        orders=ledger['origin']['archived_order_count']+len(s['orders'])
        positions=int(s['core']['units']>0 or s['sat']['units']>0)+int(s['def_units']>0)
        ledger_only=(report.get('status')=='BLOCKED' and 'state_sha256' not in report)
        if ledger_only:
            require(ledger['origin'].get('real_money_orders')==0 and
                    report.get('real_broker_orders',0)==0,'NON_PAPER')
            require(report.get('session') in (None,day),'BLOCKED_REPORT_SESSION_MISMATCH')
        else:
            require(report['state_sha256']==h and report['session']==day,'REPORT_LEDGER_MISMATCH')
            require(report['real_broker_orders']==0,'NON_PAPER')
        extra={'contributed_eur':s['contributions'],'twr_pct':100*(s['twr']-1),
               'next_plan_status':report.get('next_plan_status')}
    else:
        s=ledger['ledger'];h=ledger['ledger_sha256'];day=s['session']
        nav=s['nav_net_eur'];cash=s['cash_eur'];orders=len(s['orders']);positions=len(s['positions'])
        require(report['ledger_sha256']==h and report['session']==day,'REPORT_LEDGER_MISMATCH')
        require(report['real_money_orders']==0 and report['orders']==orders and report['positions']==positions,'REPORT_COUNTS_MISMATCH')
        extra={}
        sources=report.get('verified_decision_sources',{})
        if sources.get(day):
            extra['decision_evidence']=dict(session=day,producer_commit=sources[day],
                sealed_source_sha256=report['source_sha256'],latest_source_sha256=report['latest_producer_sha256'],
                revised_since_decision=report['source_sha256']!=report['latest_producer_sha256'])
    require(digest(s)==h,'LEDGER_HASH_MISMATCH')
    require(finite(nav) and nav>0 and finite(cash) and cash>=-1e-8,'INVALID_NAV_OR_CASH')
    if not ledger_only:
        require(math.isclose(nav,report.get('nav_net_eur',report.get('nav_eur')),abs_tol=1e-7,rel_tol=0),'NAV_MISMATCH')
        require(math.isclose(cash,report['cash_eur'],abs_tol=1e-7,rel_tol=0),'CASH_MISMATCH')
    rows=s.get('events',[]) if name=='alpha_v2' else s['orders']
    extra['session_trades']=[dict(side=e.get('action') or e.get('side'),
        symbol=e.get('symbol') or e.get('ticker') or e.get('asset'),
        details={k:e[k] for k in ('date','session','shares','synthetic_units','gross_eur',
                 'cash_change_eur','fee_eur','commission_eur','slippage_eur','tax_eur','execution_price_eur',
                 'adjusted_price_eur','raw_reference_eur','decision_session','executed_at_utc',
                 'quote_session','reason','kind','execution_mode','capital_gains_tax_eur','slippage_bps_per_side') if k in e})
        for e in rows if day and str(e.get('session') or e.get('date'))[:10]==day and
        (name!='alpha_v2' or e.get('action') in ('BUY','SELL'))]
    if name=='alpha_v2':
        extra['historical_gaps']=sorted({d for e in rows for d in e.get('missing_unverifiable',[])})
    return dict(session=day,nav_net_eur=nav,cash_eur=cash,orders=orders,positions=positions,
                ledger_sha256=h,engine_status=report.get('status'),blocker=report.get('reason'),
                verification='LEDGER_HASH_ONLY_BLOCKED_DIAGNOSTIC' if ledger_only else 'LEDGER_AND_REPORT_MATCH',**extra)

class GitHub:
    def __init__(self,repo,token):
        self.base='https://api.github.com/repos/'+repo
        self.headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
                      'User-Agent':'Atlas-operational-report','X-GitHub-Api-Version':'2022-11-28'}
    def get(self,path):
        with urlopen(Request(self.base+path,headers=self.headers),timeout=15) as f:
            return json.load(f)
    def ref(self,branch):
        obj=self.get('/git/ref/heads/'+quote(branch,safe='/'))['object']
        require(obj['type']=='commit','NON_COMMIT_REF')
        return obj['sha']
    def read(self,commit,path):
        j=self.get('/contents/'+quote(path,safe='/')+'?'+urlencode({'ref':commit}))
        require(j['type']=='file' and j['encoding']=='base64','UNSUPPORTED_FILE')
        return json.loads(base64.b64decode(j['content']))

def weekly_window(session):
    cal=monitor.xc.get_calendar('XNYS')
    day=cal.date_to_session(session)
    for _ in range(6):
        nxt=cal.next_session(day)
        if day.to_period('W-FRI')!=nxt.to_period('W-FRI'):
            return dict(decision_session=day.date().isoformat(),execution_session=nxt.date().isoformat())
        day=nxt
    raise ValueError('MISSING_WEEKLY_BOUNDARY')


def classify_freshness(name,row,target):
    day=row['session']
    ledger='BASELINE' if day is None else 'CURRENT' if day==target else 'LAGGING' if day<target else 'AHEAD_OF_DUE_SESSION'
    row['ledger_freshness']=ledger
    row['freshness']=ledger
    if name=='alpha_v2' and row.get('nav_quality')=='ESTIMATED_PREVIOUS_CLOSE':
        verified=(row.get('decision_session')==row.get('quote_session')==target
                  and day==monitor.xc.get_calendar('XNYS').next_session(target).date().isoformat()
                  and row.get('engine_status')=='FRESH_ALPHA_FLEX_PAPER_ESTIMATE'
                  and not row.get('blocker'))
        row['freshness']='CURRENT' if verified else 'LAGGING'
        if not verified and not row.get('blocker'):
            row['blocker']='FLEX_DECISION_OR_QUOTES_NOT_CURRENT'
    row['operational_current']=row['freshness']=='CURRENT' and not bool(row.get('blocker'))


def monitor_age(snapshot,now):
    try:
        stamp=dt.datetime.fromisoformat(snapshot['finished_at_utc'].replace('Z','+00:00'))
        age=int((now-stamp).total_seconds())
        if age<0:return None
        return age
    except (KeyError,AttributeError,TypeError,ValueError):
        return None


def collect(api,now):
    root=api.ref('main')
    registry=api.read(root,'atlas_operational/active_paper_routes.json')
    require(registry['mode']=='PAPER_ONLY' and registry['real_money_authorized'] is False
            and registry['automatic_legacy_fallback'] is False and set(registry['routes'])==ROUTES,'INVALID_REGISTRY')
    specs={'cohort':('atlas-equity-dec08-paper','equity_cohort/status.json'),
           'release':('atlas-equity-dec08-paper','equity_cohort/release.json'),
           'producer':('atlas-v4-confidence70-live-paper','strict_shadow/v4_exact_source/forward/latest_status.json'),
           'datahub':('atlas-datahub-shadow-live','datahub_shadow/latest.json'),
           'monitor':('atlas-market-data-live','atlas_market_data/latest_status.json'),
           'shadow_status':('atlas-equity-dec08-shadow','equity_cohort/status.json'),
           'shadow_comparison':('atlas-equity-dec08-shadow','equity_cohort/comparison.json'),
           'quarantine':('atlas-datahub-shadow-live','datahub_shadow/pairs/quarantine.json'),
           'pac_shadow':('atlas-datahub-shadow-live','datahub_shadow/pairs/etf_pac_exact/latest.json')}
    branches={r['branch'] for r in registry['routes'].values()}|{b for b,p in specs.values()}
    pins={};errors={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        jobs={pool.submit(api.ref,b):b for b in branches}
        for f in concurrent.futures.as_completed(jobs):
            b=jobs[f]
            try:pins[b]=f.result()
            except Exception as e:errors['branch:'+b]=str(e)[:250]
        def engine(name,r):
            c=pins[r['branch']]
            ledger,diag=api.read(c,r['ledger']),api.read(c,r['report'])
            v=summarize(name,ledger,diag)
            archived=[]
            if name=='etf_pac':
                # Original seed commit is immutable. No subsequent legacy orders.
                archived=api.read('547ceea66f719670e9b47f22ffc1897868f474ca','atlas_etf_pac/state.json')['orders']
                if v.get('next_plan_status')=='SEALED_PUBLISHED_AWAITING_CLOSE':
                    plan=api.read(c,str(Path(r['ledger']).parent/'plans'/(v['session']+'.json')))
                    require(plan['decision_session']==v['session'] and plan['state_sha256']==v['ledger_sha256']
                            and plan['real_broker_orders']==0,'PAC_PLAN_NOT_BOUND')
                    v['next_plan']=dict(session=plan['execution_session'],pending=plan['pending_original_actions'],
                                        conditions=plan['conditional_rules'])
            v.update(monitor.ledger_checks(name,ledger,diag,archived))
            return dict(v,commit=c,branch=r['branch'],ledger_path=r['ledger'],report_path=r['report'])
        jobs={pool.submit(engine,n,r):('engines',n) for n,r in registry['routes'].items()}
        jobs.update({pool.submit(lambda b,p:api.read(pins[b],p),b,p):('infra',n) for n,(b,p) in specs.items()})
        engines={};infra={}
        for f in concurrent.futures.as_completed(jobs):
            typ,n=jobs[f]
            try:(engines if typ=='engines' else infra)[n]=f.result()
            except Exception as e:errors[typ+':'+n]=str(e)[:250]
    # Do not publish hundreds of source hashes or vendor cells in the report.
    p=infra.get('producer',{});h=infra.get('datahub',{});m=infra.get('monitor',{})
    infra['producer']={k:p.get(k) for k in ('frozen_symbols','decision_session','requested_session','shared_input_status','signal_engine_status','signal_engine_error','shared_input','last_verified_shared_input','sector_metadata_carry_audit')}
    infra['datahub']={k:h.get(k) for k in ('session','reference_session','native_coverage','comparison_counts','finished_at_utc','fx_received','fx_expected','state')}
    infra['monitor']={k:m.get(k) for k in ('finished_at_utc','seconds_since_previous_snapshot','symbols_requested','quote_counts','schedule_target_seconds')}
    infra['monitor']['age_seconds_at_read']=monitor_age(m,now)
    q=infra.get('quarantine',{})
    infra['quarantine']={k:q.get(k) for k in ('session','reference_sha256','coverage','required','checked_at_utc')}
    infra['quarantine']['symbols']=sorted(q.get('instruments',{}))
    infra['datahub']['same_vendor']=h.get('independent_acquisition_same_vendor')
    infra['datahub']['financial_parity']=h.get('financial_parity')
    infra['datahub']['legacy_portfolios']={k:v.get('status') for k,v in h.get('portfolios',{}).items()}
    infra['producer']['calendar_unverified']=(p.get('local_eod_quote_audit') or {}).get('calendar_unverified',[])
    errors_by_symbol=(p.get('local_eod_quote_audit') or {}).get('provider_errors') or {}
    infra['producer']['stale_adjusted_symbols']=sorted(s for s,e in errors_by_symbol.items()
                                                        if 'STALE_REQUIRED_LOCAL_EOD' in e)
    usa=due_session(now)
    for name,row in engines.items():
        target=monitor.target(name,now,usa)
        row['target_session']=target
        row['missing_sessions']=monitor.missing(name,row['session'],target)
        row['missing_quality']='MISSING_UNVERIFIABLE' if row['missing_sessions'] else None
        key='hybrid' if name=='hybrid_v66' else name
        outcome=infra.get('cohort',{}).get('engine_outcomes',{}).get(key,{})
        if outcome.get('status')=='DEFERRED_ENGINE_ONLY':
            row['blocker']=outcome.get('reason') or 'DEFERRED_ENGINE_ONLY'
        if (name=='alpha_v2' and outcome.get('observed_session')==target
                and outcome.get('waiting_until_session')==monitor.xc.get_calendar('XNYS').next_session(target).date().isoformat()
                and row.get('blocker')=='ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION'):
            row['observed_signal_session']=target
            row['next_execution_session']=outcome['waiting_until_session']
        classify_freshness(name,row,target)
        if name!='etf_pac' and row['freshness']=='LAGGING' and p.get('requested_session')==target and p.get('shared_input_status')!='PUBLISHED_LOSSLESS':
            row['previous_blocker']=row.get('blocker')
            row['blocker']='WAITING_CURRENT_SHARED_INPUT '+target
        row['paper_action']=action(row)
        if name not in ('etf_pac','alpha_v2') and row['operational_current']:
            window=row['weekly_window']=weekly_window(target)
            if window['decision_session']!=target and not row['session_trades']:
                row['paper_action']+=' · prossima valutazione settimanale '+window['decision_session']
        if name!='etf_pac' and p.get('decision_session')==target and p.get('frozen_symbols'):
            row['producer_freeze']=sorted(p['frozen_symbols'])
            row['paper_action']+=' · sospesi dal produttore '+str(len(row['producer_freeze']))
        if name=='alpha_v2':
            row['coverage_note']=coverage_note(row)
            if row['coverage_note']:
                row['paper_action']+=' · '+row['coverage_note']
        row['valuation_session']=row.get('quote_session') if row.get('nav_quality')=='ESTIMATED_PREVIOUS_CLOSE' else row['session']
    return {'schema':1,'generated_at_utc':now.isoformat(),'target_session':usa,'registry_commit':root,'source_commits':pins,
            'mode':'PAPER_ONLY','engines':engines,'infrastructure':infra,'errors':errors,
            'read_complete':not errors and set(engines)==ROUTES,'real_money_orders':0,
            'formal_parity_certified':False}

def coverage_note(row):
    blocked=row.get('blocked_symbols') or {}
    held=row.get('frozen_holdings') or {}
    coverage=row.get('price_coverage') or {}
    notes=[]
    if coverage.get('eligible_rank_count'):
        notes.append(f"prezzi locali {coverage.get('observed_price_count')}/{coverage['eligible_rank_count']}, "
                     f"negoziabili {coverage.get('usable_price_count')}")
    if blocked:
        notes.append(f"{len(blocked)} strumenti sospesi")
    if held:
        notes.append('posizioni sospese con ultima quotazione EUR '+', '.join(
            f'{symbol} ({day})' for symbol,day in sorted(held.items())))
    return ' · '.join(notes)

def describe_trade(t):
    details=t.get('details',{})
    label={'BUY':'ACQUISTO','SELL':'VENDITA'}.get(t['side'],str(t['side']))+' '+str(t['symbol'])
    if finite(details.get('synthetic_units')):
        label+=f" · {details['synthetic_units']:.5f} unità sintetiche"
    elif finite(details.get('shares')):
        label+=f" · {details['shares']:.5f} quote"
    if finite(details.get('cash_change_eur')):
        label+=f" · variazione cassa {details['cash_change_eur']:+.2f} EUR"
    elif finite(details.get('gross_eur')):
        label+=f" · lordo {details['gross_eur']:.2f} EUR"
    return label

def action(row):
    if str(row.get('blocker')).startswith('WAITING_CURRENT_SHARED_INPUT'):
        return 'ATTENDI — dati comuni ancora da verificare per il '+str(row.get('target_session'))
    if row.get('blocker') in ('ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION',
                               'ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_STRICT_WINDOW_STILL_OPEN'):
        when=' del '+row['next_execution_session'] if row.get('next_execution_session') else ''
        return 'ATTENDI — prossima finestra FLEX'+when+', nessun ordine ancora verificato'
    if row.get('blocker') or row.get('freshness') not in ('CURRENT','AHEAD_OF_DUE_SESSION'):
        return 'ATTENDI — segnale non verificato'
    recorded=''
    if row.get('session_trades') and row.get('provenance')=='LIVE_PAPER':
        recorded='Già registrato PAPER il '+str(row['session'])+' · '+', '.join(map(describe_trade,row['session_trades']))
    plan=row.get('next_plan')
    if plan:
        return (recorded+' / ' if recorded else '')+plan['session']+' · '+('Azioni PAPER previste '+json.dumps(plan['pending'],ensure_ascii=False)
            if plan['pending'] else 'Nessun ordine prefissato')+' · verifica alla chiusura'
    if row.get('provenance')!='LIVE_PAPER':
        return 'ATTENDI — solo storico ricostruito'
    if recorded:
        return recorded
    return 'Nessun ordine · '+('posizioni invariate' if row['positions'] else 'in liquidità')

def markdown(report):
    lines=['# Atlas PAPER — ultimo stato verificato','',
           'Acquisizione UTC: '+report['generated_at_utc'],
           'Seduta target: '+report['target_session'],
           'Lettura completa: '+str(report['read_complete']),
           '', '## Operazioni PAPER', '', 'Gli eseguiti sono simulati. Non replicare gli ordini storici.', '',
           *['- '+n+' · '+report['engines'].get(n,{}).get('paper_action','ATTENDI — dati mancanti') for n in sorted(ROUTES)],
           '', '| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |',
           '|---|---|---:|---:|---:|---:|']
    for n in sorted(ROUTES):
        s=report['engines'].get(n)
        if not s:lines.append('| '+n+' | NON VERIFICATO | — | — | — | — |');continue
        lines.append(f"| {n} | {s['session'] or 'BASELINE'} | {s['nav_net_eur']:.2f} | {s['cash_eur']:.2f} | {s['orders']} | {s['positions']} |")
    revised=sorted(n for n,v in report['engines'].items()
                   if v.get('decision_evidence',{}).get('revised_since_decision'))
    if revised:
        lines+=['','Per '+', '.join(revised)+' i dati ripubblicati differiscono dalla versione usata per la decisione. Verifica riferita agli archivi originali indicati nel JSON.']
    sup=report.get('supervision',{})
    alpha=report['engines'].get('alpha_v2',{})
    if alpha.get('decision_session'):
        lines+=['',f"Alpha FLEX · decisione {alpha['decision_session']} · quotazioni {alpha.get('quote_session')} · registro {alpha['session']} · {alpha.get('blocker') or alpha.get('engine_status')}"]
    lines+=['','## Supervisione GitHub','',f"Stato {sup.get('health')} · {sup.get('current')}/7 aggiornati senza blocco del motore · {sup.get('checked_orders')} ordini controllati.",
            '','| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |',
            '|---|---|---|---|---|']
    for n,r in sorted(report['engines'].items()):
        missing=r.get('missing_sessions')
        gap='MISSING_UNVERIFIABLE '+', '.join(missing) if missing else ('—' if missing==[] else 'SCONOSCIUTO')
        if r.get('historical_gaps'):
            gap+=' · precedenti MISSING_UNVERIFIABLE '+', '.join(r['historical_gaps'])
        quality=r.get('provenance','SCONOSCIUTO')
        if r.get('nav_quality')=='ESTIMATED_PREVIOUS_CLOSE':
            quality+=' · stima del '+str(r.get('quote_session'))
        lines.append(f"| {n} | {r.get('target_session')} | {quality} | {gap} | {r.get('blocker') or '—'} |")
    lines+=['','### Esecuzioni','','Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.',
            '','| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |',
            '|---|---|---|---|']
    for n,r in sorted(sup.get('workflows',{}).items()):
        link='https://github.com/'+os.environ.get('GITHUB_REPOSITORY','alessandrocastagna11/atlas-top10-forward')+'/actions/runs/'
        label=r.get('conclusion') or r.get('error') or 'SCONOSCIUTO'
        if r.get('last_run'):label=f"[{label}]({link}{r['last_run']})"
        lines.append(f"| {n} | {label} | {len(r.get('active',[]))} | {len(r.get('dispatches_24h',[]))+len(r.get('reruns_24h',[]))} |")
    lines+=['','Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.',
            '','### Anomalie','']+['- '+m for m in sup.get('incidents',[])]
    lines+=['','## Infrastruttura','']
    for n,s in report['infrastructure'].items():
        if n=='shadow_comparison':
            s={'expected_flex_divergence':s.get('expected_flex_divergence'),'formal_parity_certified':s.get('formal_parity_certified')}
        if n=='release':s={k:s.get(k) for k in ('start_session','released_at_utc','meaning')}
        lines.append('- **'+n+'**: '+json.dumps(s,ensure_ascii=False,sort_keys=True))
    lines+=['','## Note','- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.',
            '- Alpha FLEX: ordini stimati cumulativi '+str(report['engines'].get('alpha_v2',{}).get('approximate_orders','NON VERIFICATO')),
            '- Parità integrale non certificata. Nessun ordine reale.','',
            '## Errori di acquisizione','']
    lines+=['- '+k+': '+v for k,v in report['errors'].items()] or ['- Nessuno']
    return '\n'.join(lines)+'\n'

def main():
    api=GitHub(os.environ['GITHUB_REPOSITORY'],os.environ['GH_TOKEN'])
    now=dt.datetime.now(UTC)
    report=collect(api,now)
    report['supervision']=monitor.assess(report,monitor.workflows(api,now))
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    monitor.record(report,out,os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'])
    (out/'latest.json').write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    (out/'latest.md').write_text(markdown(report))
    print('ATLAS_REPORT',len(report['engines']),'/7', 'errors=',report['errors'])
if __name__=='__main__':main()
