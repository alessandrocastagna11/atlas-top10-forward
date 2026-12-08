"""Selective full-history recovery, fail-closed and SHADOW only.

No engine imports, broker actions, roster changes or production publication.
A raw close alone never qualifies. All historical cells must match the last
accepted canonical prefix; revisions need separate corporate-action review.
"""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import math
import re
import pandas as pd
import numpy as np
from .store import encode, digest, utc
from .equity_parity import NUMERIC

UTC = timezone.utc
POLICY = "V3_SHADOW_STRICT_FULL_HISTORY"
SHA = re.compile(r"^[0-9a-f]{64}$")
IDENTITY = ("ticker", "mic", "currency", "unit", "timezone")

@dataclass(frozen=True)
class Request:
    instrument: str
    listing: dict
    sessions: tuple
    close_at: str
    calendar_version: str
    decision_cutoff: str

@dataclass(frozen=True)
class Candidate:
    provider: str
    price_family: str
    action_family: str
    listing: dict
    frame: pd.DataFrame
    observed_at: str
    source_sha256: str
    action_sha256: str
    adjustment_basis: str
    actions_complete: bool

@dataclass(frozen=True)
class Qualification:
    provider: str
    listing: dict
    price_family: str
    action_family: str
    adjustment_basis: str
    evidence_sha256: str
    valid_until: str
    research_use_authorized: bool = False
    private_storage_authorized: bool = False

def stamp(value):
    return datetime.fromisoformat(utc(value))

def same_listing(left, right):
    return all(isinstance(left.get(k), str) and left[k] and left[k] == right.get(k) for k in IDENTITY)

def valid_hash(value):
    return isinstance(value,str) and SHA.fullmatch(value) is not None

def equal(left,right):
    return left.index.equals(right.index) and bool(np.isclose(
        left[NUMERIC].to_numpy(dtype=float),right[NUMERIC].to_numpy(dtype=float),
        rtol=1e-8,atol=1e-8,equal_nan=False).all())

def clean(frame, sessions):
    if not isinstance(frame,pd.DataFrame) or any(k not in frame for k in NUMERIC):
        raise ValueError("INCOMPLETE_HISTORY_FIELDS")
    if len(frame)<300 or len(sessions)<300:
        raise ValueError("INSUFFICIENT_HISTORY")
    if not isinstance(frame.index,pd.DatetimeIndex) or frame.index.tz is not None or not frame.index.is_unique:
        raise ValueError("INVALID_SESSION_INDEX")
    if not frame.index.equals(pd.DatetimeIndex(sessions)):
        raise ValueError("HISTORY_SESSION_GAP_OR_EXTRA")
    f=frame[NUMERIC].copy()
    if any(pd.api.types.is_bool_dtype(f[k]) or not pd.api.types.is_numeric_dtype(f[k]) for k in NUMERIC):
        raise ValueError("INVALID_NUMERIC_FIELDS")
    if not np.isfinite(f.to_numpy(dtype=float)).all():
        raise ValueError("NONFINITE_HISTORY")
    if (f[["adj_open","adj_close","raw_close"]]<=0).any().any() or (f[["volume","dividend"]]<0).any().any():
        raise ValueError("INVALID_PRICE_VOLUME_OR_DIVIDEND")
    return f

def validate_request(request, now):
    if not request.calendar_version or not same_listing(request.listing,request.listing):
        raise ValueError("UNVERIFIED_CALENDAR_OR_LISTING")
    if not request.sessions or tuple(sorted(set(request.sessions)))!=request.sessions:
        raise ValueError("INVALID_EXPECTED_SESSIONS")
    if any(pd.Timestamp(x).date().isoformat()!=x for x in request.sessions):
        raise ValueError("INVALID_EXPECTED_SESSION_DATE")
    if now.tzinfo is None or stamp(request.close_at)>now:
        raise ValueError("WAITING_FOR_LOCAL_CLOSE")
    if stamp(request.close_at)>stamp(request.decision_cutoff):
        raise ValueError("INVALID_DECISION_CUTOFF")

def validate_candidate(request, candidate, qualification, now):
    if not same_listing(request.listing,candidate.listing):
        raise ValueError("LISTING_IDENTITY_MISMATCH")
    if qualification is None or not qualification.research_use_authorized:
        raise ValueError("PROVIDER_NOT_QUALIFIED")
    if (qualification.provider!=candidate.provider or
        qualification.price_family!=candidate.price_family or
        qualification.action_family!=candidate.action_family or
        qualification.adjustment_basis!=candidate.adjustment_basis or
        not same_listing(request.listing,qualification.listing) or
        not valid_hash(qualification.evidence_sha256) or stamp(qualification.valid_until)<now):
        raise ValueError("QUALIFICATION_MISMATCH_OR_EXPIRED")
    observed=stamp(candidate.observed_at)
    if not stamp(request.close_at)<=observed<=min(now,stamp(request.decision_cutoff)):
        raise ValueError("OBSERVATION_OUTSIDE_CAUSAL_WINDOW")
    if not candidate.actions_complete or not valid_hash(candidate.source_sha256) or not valid_hash(candidate.action_sha256):
        raise ValueError("CORPORATE_ACTION_EVIDENCE_MISSING")
    return clean(candidate.frame,request.sessions)

def history_digest(frame):
    # Stable canonical numeric history; do not hash arbitrary provider columns.
    return digest(encode([[x.date().isoformat(),*[float(v) for v in row]]
                          for x,row in zip(frame.index,frame[NUMERIC].to_numpy())]))

def recover(request, primary, previous, providers, qualifications, now, *, max_attempts=3):
    """Return a verified SHADOW candidate or a blocker. Providers are lazy callables.
    previous must be a complete accepted prefix, never used to fill new prices.
    A healthy primary is passed through untouched; two independent alternative
    price AND action families must agree on every field before fallback.
    """
    validate_request(request,now)
    report={"instrument":request.instrument,"session":request.sessions[-1],
            "policy":POLICY,"execution_authorized":False,"real_money_orders":0,
            "attempts":{},"status":"BLOCKED"}
    # The canonical primary is validated by its upstream adapter, including
    # source and calendar. Never mutate its frame or replace a healthy feed.
    if primary is not None:
        try:
            frame=clean(primary,request.sessions)
            if previous is not None:
                prefix=clean(previous,request.sessions[:-1])
                if not equal(prefix,frame.iloc[:-1]):
                    raise ValueError("HISTORICAL_REVISION_REVIEW")
            return primary,dict(report,status="PRIMARY_HEALTHY")
        except ValueError as exc:
            report["primary"]=str(exc)
            # Do not silently overwrite an observed conflicting primary.
            if str(exc)=="HISTORICAL_REVISION_REVIEW":
                return None,dict(report,status="QUARANTINED_REVISION")
    if previous is None:
        return None,dict(report,status="NO_CANONICAL_PREFIX")
    if now>stamp(request.decision_cutoff):
        return None,dict(report,status="MISSED_DECISION_WINDOW")
    try:
        prefix=clean(previous,request.sessions[:-1])
    except ValueError:
        return None,dict(report,status="INVALID_CANONICAL_PREFIX")
    valid=[]
    attempted=0
    for name,loader in providers.items():
        q=qualifications.get(name)
        if q is None or not q.research_use_authorized:
            report["attempts"][name]="NOT_QUALIFIED"
            continue
        if attempted>=max_attempts:
            report["attempts"][name]="BUDGET_EXHAUSTED"
            continue
        attempted+=1
        try:
            c=loader(request)
            if c.provider!=name:
                raise ValueError("PROVIDER_IDENTITY_MISMATCH")
            f=validate_candidate(request,c,q,now)
            if not equal(prefix,f.iloc[:-1]):
                raise ValueError("HISTORICAL_REVISION_REVIEW")
            report["attempts"][name]="FULL_HISTORY_MATCH_PREFIX"
            valid.append((c,f,q))
        except Exception as exc:
            # No exception body from a transport (could expose credentials).
            safe={"LISTING_IDENTITY_MISMATCH","QUALIFICATION_MISMATCH_OR_EXPIRED",
                  "OBSERVATION_OUTSIDE_CAUSAL_WINDOW","CORPORATE_ACTION_EVIDENCE_MISSING",
                  "HISTORICAL_REVISION_REVIEW","HISTORY_SESSION_GAP_OR_EXTRA",
                  "INCOMPLETE_HISTORY_FIELDS","INSUFFICIENT_HISTORY","INVALID_SESSION_INDEX",
                  "INVALID_PRICE_VOLUME_OR_DIVIDEND","NONFINITE_HISTORY",
                  "INVALID_NUMERIC_FIELDS","PROVIDER_IDENTITY_MISMATCH"}
            report["attempts"][name]=str(exc) if isinstance(exc,ValueError) and str(exc) in safe else "PROVIDER_UNAVAILABLE"
    if len(valid)<2:
        return None,dict(report,status="INSUFFICIENT_INDEPENDENT_FULL_HISTORY")
    # Any valid but disagreeing full frame must quarantine, not majority vote.
    if any(not equal(valid[0][1],f) for _,f,_ in valid[1:]):
        return None,dict(report,status="DISAGREEMENT_QUARANTINED")
    pair=next(((a,b) for i,a in enumerate(valid) for b in valid[i+1:]
               if a[0].price_family!=b[0].price_family and a[0].action_family!=b[0].action_family
               and {a[0].price_family,a[0].action_family}.isdisjoint({b[0].price_family,b[0].action_family})),None)
    if pair is None:
        return None,dict(report,status="SHARED_UPSTREAM_NOT_INDEPENDENT")
    c,f,q=pair[0]
    return f,dict(report,status="SHADOW_RECOVERED",history_sha256=history_digest(f),
                  prefix_sha256=history_digest(prefix),
                  source_receipts=[{"provider":x.provider,"price_family":x.price_family,
                                    "action_family":x.action_family,"source_sha256":x.source_sha256,
                                    "action_sha256":x.action_sha256,"observed_at":x.observed_at,
                                    "qualification_sha256":p.evidence_sha256} for x,_,p in pair],
                  storage_authorized=all(p.private_storage_authorized for _,_,p in pair))

def recover_batch(requests, primary, previous, providers, qualifications, now, *, max_attempts=3):
    frames,reports={},{}
    for s,req in requests.items():
        if req.instrument!=s:
            raise ValueError("REQUEST_INSTRUMENT_MISMATCH")
        frame,report=recover(req,primary.get(s),previous.get(s),providers.get(s,{}),
                             qualifications.get(s,{}),now,max_attempts=max_attempts)
        reports[s]=report
        if frame is not None: frames[s]=frame
    return frames,{"policy":POLICY,"status":"SHADOW_COMPLETE" if len(frames)==len(requests) else "BLOCKED",
                  "required":len(requests),"received":len(frames),"reports":reports,
                  "execution_authorized":False,"real_money_orders":0}

class RecoveryJournal:
    """SQLite append-only receipts; price objects only with explicit private rights.
    CI uses a temporary DB. No licensed rows are published or cached in Git.
    """
    def __init__(self,store):
        self.store=store
        with store.transaction() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS v3_recovery_receipts(
                digest TEXT PRIMARY KEY REFERENCES objects(digest),
                instrument TEXT NOT NULL, session TEXT NOT NULL, observed_at TEXT NOT NULL,
                history_digest TEXT REFERENCES objects(digest))""")
    def record(self,report,now,frame=None):
        with self.store.transaction() as con:
            if report.get("execution_authorized") is not False:
                raise ValueError("SHADOW_ONLY")
            history=None
            if frame is not None:
                if report.get("status")!="SHADOW_RECOVERED" or report.get("storage_authorized") is not True:
                    raise ValueError("PRIVATE_STORAGE_NOT_AUTHORIZED")
                if history_digest(frame)!=report.get("history_sha256"):
                    raise ValueError("HISTORY_HASH_MISMATCH")
                payload=encode([[x.date().isoformat(),*[float(v) for v in row]]
                                for x,row in zip(frame.index,frame[NUMERIC].to_numpy())])
                history=self.store._put(con,payload)
            key=self.store._put(con,encode(report))
            con.execute("INSERT OR IGNORE INTO v3_recovery_receipts VALUES(?,?,?,?,?)",
                        (key,report["instrument"],report["session"],utc(now.isoformat()),history))
            return key
