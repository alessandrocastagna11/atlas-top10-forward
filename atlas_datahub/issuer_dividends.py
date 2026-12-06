"""Research-only issuer-authoritative dividend reconciliation.

Vendor event amounts for these USD-declared dividends exhibited a common
FX multiplier across unrelated payment dates. Preserve native provider
data; canonical copies are only for an isolated reconciliation audit.
No financial execution or automatic promotion is permitted here.
"""
from __future__ import annotations
import math
from datetime import date
import numpy as np
import pandas as pd

EVIDENCE_OBSERVED_DATE='2026-12-07'
SREN='https://www.swissre.com/investors/shares/dividends.html'
UBS='https://www.ubs.com/global/en/investor-relations/investors/shareholder-information/dividend/history.html'
# (ex date, USD declared gross, listing-currency gross amount per share,
# issuer source, amount publication date if separately established)
EVENTS={
 'EQNR.OL':('NOK',[
  ('2023-01-09',.90,9.0159,'https://www.equinor.com/news/20230116-announcement-dividend-per-share-3q-2022','2023-01-16'),
  ('2023-05-11',.90,9.5753,'https://www.equinor.com/news/20230522-announcement-dividend-share-fourth-quarter-2022','2023-05-22'),
  ('2023-08-14',.90,9.4091,'https://www.equinor.com/news/20230821-dividend-per-share-first-quarter-2023','2023-08-21'),
 ]),
 'SREN.SW':('CHF',[
  ('2023-04-14',6.40,5.688,SREN,None),
  ('2024-04-16',6.80,6.21554,SREN,None),
  ('2025-04-15',7.35,6.00752,SREN,None),
  ('2026-04-14',8.00,6.30080,SREN,None),
 ]),
 'UBSG.SW':('CHF',[
  ('2023-04-12',.55,.497118,UBS,None),
  ('2024-04-30',.70,.637490,UBS,None),
  ('2025-04-15',.90,.735614,UBS,None),
  ('2026-04-21',1.10,.856570,UBS,None),
 ]),
}

def classify(values,events):
    if any(not math.isfinite(v) or v<=0 for v in values):
        raise ValueError('MISSING_OR_INVALID_VENDOR_DIVIDEND')
    if all(math.isclose(v,e[2],rel_tol=0,abs_tol=1e-6) for v,e in zip(values,events)):
        return {'classification':'ISSUER_AMOUNT_ALREADY_MATCHES'}
    rates=[v/e[1] for v,e in zip(values,events)]
    # Only recognize a common USD conversion multiplier; never waive
    # a general dividend difference or change the financial tolerance.
    center=sum(rates)/len(rates)
    if max(abs(x/center-1) for x in rates)>1e-6:
        raise ValueError('VENDOR_EVENT_PATTERN_NOT_RECONCILED')
    return {'classification':'COMMON_USD_CONVERSION_MULTIPLIER','implied_listing_currency_per_usd':center}

def reconcile_for_research(symbol,reference,native,*,observed_date):
    if date.fromisoformat(observed_date)<date.fromisoformat(EVIDENCE_OBSERVED_DATE):
        raise ValueError('ISSUER_EVIDENCE_NOT_YET_OBSERVED')
    currency,events=EVENTS[symbol]
    dates=[pd.Timestamp(e[0]) for e in events]
    if not reference.index.equals(native.index):
        raise ValueError('SESSION_INDEX_DIFFERS')
    for frame in (reference,native):
        if not frame.index.is_unique or not all(d in frame.index for d in dates):
            raise ValueError('ISSUER_EVENT_SESSION_MISSING')
        if set(frame['quote_currency'].astype(str))!={currency}:
            raise ValueError('ISSUER_LISTING_CURRENCY_MISMATCH')
        if set(frame['quote_unit_scale'].astype(float))!={1.0}:
            raise ValueError('ISSUER_LISTING_UNIT_MISMATCH')
    rv=[float(reference.at[d,'dividend']) for d in dates]
    nv=[float(native.at[d,'dividend']) for d in dates]
    left=classify(rv,events);right=classify(nv,events)
    a=reference.copy(deep=True);b=native.copy(deep=True)
    evidence=[]
    for d,e,x,y in zip(dates,events,rv,nv):
        a.at[d,'dividend']=e[2];b.at[d,'dividend']=e[2]
        evidence.append({'ex_date':e[0],'declared_usd_gross':e[1],
                         'issuer_listing_currency_gross':e[2],
                         'reference_vendor_amount':x,'native_vendor_amount':y,
                         'issuer_source':e[3],'amount_publication_date':e[4]})
    return a,b,{'symbol':symbol,'currency':currency,'observed_date':observed_date,
                'mode':'ISSUER_CANONICAL_COPIES_RESEARCH_ONLY',
                'reference':left,'native':right,'events':evidence,
                'historical_pit_certified':False,'release_authorized':False,
                'real_money_orders':0,
                'note':'Gross cash amount only; UBS withholding classification, payment-date accounting, and adjusted-price reconciliation remain separate controls.'}
