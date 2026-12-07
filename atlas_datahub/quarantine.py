"""Shared per-symbol data-quality quarantine. No price substitution or ranking changes.

An unresolved cash event permits price-based ranking only when the independent
raw/adjusted histories pass the existing bounds. Financial replay may continue
only if no quarantined instrument is in its financial dependency set. Engines
with coupled allocations must defer the affected decision, not delete trades
after computing the portfolio. No exception to risk or fiscal validation.
"""
from __future__ import annotations
import datetime as dt
from .store import digest,encode
from .pac_pair import read,save
VERSION='SELECTIVE_QUARANTINE_V1'
DIVIDEND_REASONS={'DIVIDEND_RECONCILIATION_REQUIRED','ISSUER_RECONCILIATION_BLOCKED'}
def symbol(x):
    return str(x).removeprefix('G::').upper()
def registry(violations,*,session,reference_sha256,received,required,previous=None,checked_at=None,missing_symbols=()):
    missing=set(map(symbol,missing_symbols))
    if received>required or required-received!=len(missing):raise ValueError('INCOMPLETE_UNIVERSE_CANNOT_QUALIFY_QUARANTINE')
    violations=list(violations)+[{'symbol':s,'reason':'NATIVE_SOURCE_UNAVAILABLE'} for s in sorted(missing)]
    grouped={}
    for v in violations:grouped.setdefault(symbol(v['symbol']),[]).append(v)
    checked_at=checked_at or dt.datetime.now(dt.timezone.utc).isoformat()
    old=(previous or {}).get('instruments',{})
    if previous and str(previous.get('session',''))>session:raise ValueError('QUARANTINE_SESSION_REGRESSION')
    rows={}
    for s,vs in sorted(grouped.items()):
        reasons=sorted({v['reason'] for v in vs})
        only_dividends=set(reasons)<=DIVIDEND_REASONS
        rows[s]={'status':'DIVIDEND_QUARANTINE' if only_dividends else 'PRICE_OR_HISTORY_QUARANTINE',
                 'reasons':reasons,'rank_allowed_if_price_features_verified':only_dividends,
                 'buy_allowed':False,'increase_allowed':False,'ordinary_sale_allowed':False,
                 'raw_valuation_allowed_if_verified':only_dividends,
                 'defensive_sale_requires_verified_raw_custody_and_accounting':True,
                 'first_seen_utc':old.get(s,{}).get('first_seen_utc',checked_at),
                 'last_checked_utc':checked_at,'evidence':vs}
    return {'schema':1,'policy':VERSION,'session':session,'reference_sha256':reference_sha256,
            'checked_at_utc':checked_at,'coverage':received,'required':required,'instruments':rows,
            'released_symbols':sorted(set(old)-set(rows)),
            'full_data_parity':not rows and received==required,'missing_symbols':sorted(missing),'real_money_orders':0,
            'formal_30_session_window_started':False,
            'policy_sha256':digest(encode({'policy':VERSION,'session':session,'reference_sha256':reference_sha256,'instruments':rows}))}
def dependency_gate(q,*,historical_holdings=(),held=(),pending=(),targets=(),global_inputs=()):
    """Strict financial dependency gate for whole coupled-engine replay.
    Never silently replace a quarantined target with another ranked symbol.
    """
    bad=q['instruments'];dependencies={symbol(s) for s in (*historical_holdings,*held,*pending,*targets,*global_inputs)}
    rank_bad=sorted(s for s,v in bad.items() if not v['rank_allowed_if_price_features_verified'])
    affected=sorted(set(bad)&dependencies)
    return {'allowed':not rank_bad and not affected,'affected_symbols':affected,
            'ranking_blockers':rank_bad,'quarantined_symbols':sorted(bad),
            'mode':'UNAFFECTED_REPLAY_ONLY_NO_TARGET_SUBSTITUTION',
            'full_data_parity':q['full_data_parity']}
def require_unaffected(q,**deps):
    result=dependency_gate(q,**deps)
    if not result['allowed']:
        raise ValueError('QUARANTINE_AFFECTS_ENGINE:'+','.join(result['ranking_blockers']+result['affected_symbols']))
    return result
