"""Publish the Alpha V2 PAPER ledger using pinned inputs and local exchanges."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo
from zipfile import ZipFile

import pandas as pd

from . import live_observer as observer
from .paper_execution import QUOTE_DELAY, STAMP, new_account, plan_orders, portfolio, settle, settlement_window
from .preflight import file_sha256, read_document, require, timestamp
from .shared_ranking import local_sessions, read_price_frame
from .cutover_gate import validate_request, prepare_seed, MODE
from .migration_bridge import fingerprint

ACTIVATION = "execution.json"


def published_at(path: Path) -> datetime:
    result = subprocess.run(
        ["git", "log", "-1", "--first-parent", "--format=%cI", "--", path.name], cwd=path.parent,
        check=True, text=True, capture_output=True,
    )
    return timestamp(result.stdout.strip(), f"{path.name} Git publication")


def pinned_references(signal: dict, positions: dict, *, include_adjusted=False) -> dict:
    commit = signal["producer_commit"]
    require(len(commit) == 40 and all(c in "0123456789abcdef" for c in commit), "Invalid producer commit")
    path = f"https://raw.githubusercontent.com/{observer.REPOSITORY}/{commit}/{observer.SOURCE_DIR}/"
    status = json.loads(observer.fetch(path + "latest_status.json", 2_000_000))
    session = date.fromisoformat(signal["session"])
    require(status["decision_session"] == signal["session"], "Pinned reference session has changed")
    as_of = pd.Timestamp(session)
    active = {row["symbol"]: row for row in signal["ranking"]}
    with tempfile.TemporaryDirectory(prefix="atlas-alpha-paper-") as directory:
        bundle = Path(directory) / "latest.zip"
        bundle.write_bytes(observer.fetch(path + "shared_inputs/latest.zip", 32_000_000))
        require(file_sha256(bundle) == signal["archive_sha256"], "Pinned PAPER archive hash differs")
        captured = timestamp(signal["cutoff_utc"], "Frozen input cutoff")
        with ZipFile(bundle) as archive:
            symbols = {symbol: i for i, symbol in enumerate(json.loads(archive.read("manifest.json"))["frame_symbols"])}
            nse = [s for s in active if s.endswith(".NS")]
            expected = local_sessions(status, session, nse)
            fx = status["fx_audit"]
            references = {}
            for symbol in sorted(active.keys() | positions.keys()):
                if symbol not in symbols or symbol not in expected:
                    held = positions.get(symbol)
                    if held and symbol not in active:
                        currency = held["currency"]
                        rate = 1.0 if currency == "EUR" else fx["fx_rates"].get(currency)
                        if rate and math.isfinite(rate) and rate > 0 and (
                            currency == "EUR" or fx["fx_quote_sessions"].get(currency) == session.isoformat()
                        ):
                            references[symbol] = {"session": held["mark_session"], "currency": currency,
                                                  "currency_per_eur": rate, "unit_scale": held["unit_scale"],
                                                  "eur": held["mark_eur"], "carried_forward": True}
                    continue
                frame = read_price_frame(archive, symbols[symbol], symbol, as_of, captured)
                local_session = expected[symbol]
                bar = frame.loc[pd.Timestamp(local_session)]
                currency = bar["quote_currency"]
                rate = 1.0 if currency == "EUR" else float(fx["fx_rates"][currency])
                raw = float(bar["raw_close"])
                normalized_unit = float(bar["quote_unit_scale"])
                require(all(math.isfinite(x) and x > 0 for x in (rate, raw, normalized_unit)) and
                        (currency == "EUR" or fx["fx_quote_sessions"][currency] == session.isoformat()),
                        f"{symbol}: invalid pinned close or FX")
                references[symbol] = {"session": local_session, "currency": currency,
                                      "currency_per_eur": rate, "unit_scale": normalized_unit, "eur": raw / rate}
                if include_adjusted:
                    adjusted=float(bar["adj_close"])
                    require(math.isfinite(adjusted) and adjusted>0,f"{symbol}: invalid adjusted close")
                    references[symbol]["adjusted_eur"]=adjusted/rate
            return references


def closing_quote(symbol: str, session: str, reference: dict, *, fetch=observer.fetch,
                  clock=observer.utc_now) -> dict:
    """Keep raw close, denomination and provenance separate from the rank series."""
    target = date.fromisoformat(session)
    last = date.fromisoformat(reference["session"])
    start = datetime.combine(last - timedelta(days=2), datetime.min.time(), timezone.utc)
    end = datetime.combine(target + timedelta(days=2), datetime.min.time(), timezone.utc)
    query = (f"/v8/finance/chart/{quote(symbol, safe='')}?interval=1d"
             f"&period1={int(start.timestamp())}&period2={int(end.timestamp())}&events=div%2Csplits%2CcapitalGains")
    for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
        url = f"https://{host}{query}"
        try:
            body = fetch(url, 4_000_000)
            observed = clock()
            chart = json.loads(body)["chart"]
            require(chart.get("error") is None and len(chart["result"]) == 1, "Invalid quote response")
            result = chart["result"][0]
            meta = result["meta"]
            require(meta["symbol"].upper() == symbol.upper() and meta["instrumentType"] in {"EQUITY", "ETF"},
                    "Unexpected symbol or security type")
            listing_zone = ZoneInfo(meta["exchangeTimezoneName"])
            def day(epoch):
                return datetime.fromtimestamp(epoch, listing_zone).date()
            currency = meta["currency"]
            unit = .01 if currency in {"GBp", "GBX"} else 1.0
            require((currency if unit == 1 else "GBP") == reference["currency"] and unit == reference["unit_scale"],
                    "Quote currency or unit differs from frozen reference")
            bars = result["indicators"]["quote"][0]
            matches = [i for i, epoch in enumerate(result["timestamp"]) if day(epoch) == target]
            require(len(matches) == 1 and day(meta["regularMarketTime"]) >= target, "Exact local daily close unavailable")
            close = float(bars["close"][matches[0]]) * unit
            require(math.isfinite(close) and close > 0 and bars["volume"][matches[0]] > 0,
                    "Unusable local daily bar")
            actions = result.get("events") or {}
            if any(last < day(event["date"]) <= target for group in actions.values() for event in group.values()):
                raise CorporateAction(f"{symbol}: evento societario da verificare")
            return {"local_session": session, "currency": reference["currency"], "unit_scale": unit,
                    "native_close": close, "observed_at_utc": observed.isoformat(), "url": url,
                    "sha256": hashlib.sha256(body).hexdigest()}
        except CorporateAction:
            raise
        except observer.INPUT_ERRORS:
            continue
    raise ValueError(f"{symbol}: chiusura del {session} in attesa di verifica")


class CorporateAction(ValueError):
    """Changes to custody require additional evidence before a fill or a mark."""


def settle_pending(directory: Path, state: dict, now: datetime) -> list[str]:
    due, alerts = [], []
    for order in list(state["pending"].values()):
        file = directory / "plans" / f'{order["plan_session"]}.json'
        plan, _ = read_document(file)
        local_day, close = settlement_window(order, plan, published_at(file))
        order.update(eligible_session=local_day, eligible_close_at_utc=close.isoformat())
        if now >= close + QUOTE_DELAY:
            due.append((close, order, local_day))

    def capture(item):
        _, order, local_day = item
        reference = dict(order["reference"])
        held = state["positions"].get(order["symbol"])
        if held:
            reference["session"] = min(reference["session"], held["mark_session"])
        return closing_quote(order["symbol"], local_day, reference)

    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [(entry, pool.submit(capture, entry)) for entry in due]
        for (close, order, local_day), future in sorted(futures, key=lambda x: (x[0][0], x[0][1]["id"])):
            try:
                price = future.result()
                settle(state, order, price, local_day, close, observer.utc_now())
            except CorporateAction as error:
                alerts.append(str(error))
            except observer.INPUT_ERRORS as error:
                alerts.append(str(error))
                if now >= close + timedelta(days=4):
                    del state["pending"][order["id"]]
                    state["cancellations"].append({"id": order["id"], "symbol": order["symbol"],
                                                  "local_session": local_day, "reason": str(error),
                                                  "recorded_at_utc": now.isoformat()})
    return alerts


def mark_holdings(state: dict, references: dict) -> dict[str, str]:
    def verify(symbol, position, ref):
        quote_reference = {**ref, "session": position["mark_session"]}
        return closing_quote(symbol, ref["session"], quote_reference)

    alerts = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        marks = []
        for symbol, position in state["positions"].items():
            ref = references.get(symbol)
            if ref is None:
                alerts[symbol] = f"{symbol}: valorizzazione precedente conservata"
            elif ref["session"] > position["mark_session"]:
                marks.append((symbol, position, ref, pool.submit(verify, symbol, position, ref)))
        for symbol, position, ref, mark in marks:
            try:
                close = mark.result()
                require(math.isclose(close["native_close"] / ref["currency_per_eur"], ref["eur"], rel_tol=.001),
                        f"{symbol}: chiusure discordanti")
                position.update(mark_eur=ref["eur"], mark_session=ref["session"])
            except observer.INPUT_ERRORS as error:
                alerts[symbol] = str(error)
    return alerts


def run_paper(directory: Path, now: datetime) -> dict:
    activation = directory / ACTIVATION
    if not activation.exists():
        return observer.observe(directory, now)
    config, _ = read_document(activation)
    require(config == {"schema": 1, "mode": "PAPER_FORWARD", "real_money_authorized": False},
            "Unexpected Alpha PAPER activation")
    activated = published_at(activation)
    previous, _ = read_document(directory / "latest.json")
    ledger = directory / "state.json"
    if ledger.exists():
        state, _ = read_document(ledger)
        require(state["schema"] == 1 and state["activated_at_utc"] == activated.isoformat(),
                "Refusing to overwrite an existing Alpha PAPER account")
    else:
        account = previous["portfolio"]
        require(account["positions_count"] == account["orders_total"] == 0, "Alpha already has an execution ledger")
        state = new_account(activated, account["cash_eur"])

    request_path=directory/"migration_request.json"
    migration=read_document(request_path)[0] if request_path.exists() else None
    if migration is not None:validate_request(migration,state)
    report = observer.observe(directory, now, publish=False)
    alerts = settle_pending(directory, state, observer.utc_now())
    if migration is not None:validate_request(migration,state)
    signal = report.get("signal")
    session = report["requested_session"]
    fresh = (report["status"] == "OBSERVING_SIGNALS" and signal and "ranking" in signal and
             timestamp(signal["computed_at_utc"], "Alpha signal timestamp") > activated and
             session > (state["last_signal_session"] or ""))
    migration_status=None
    if migration is not None:
        # Keep settling the already-published plans; never create another
        # legacy plan during this requested cutover. The original account
        # stays authoritative until an independently qualified seed exists.
        migration_status={"status":"WAITING_VERIFIED_CURRENT_MARKS","release_authorized":False}
        if state["pending"]:
            migration_status={"status":"WAITING_PREEXISTING_PENDING_ORDERS","pending_ids":sorted(state["pending"]),"release_authorized":False}
        seed_path=directory/'migration_seed.json'
        if seed_path.exists():
            # Once sealed, the previous account is an immutable archival
            # checkpoint. Continue publishing fresh signal observations only.
            sealed,_=read_document(seed_path)
            require(not state['pending'] and sealed['source_ledger_sha256']==fingerprint(state),
                    'Sealed legacy Alpha state changed')
            migration_status=sealed
        elif signal and report["status"]=="OBSERVING_SIGNALS" and signal.get("session")==session:
            try:
                references=pinned_references(signal,state["positions"],include_adjusted=True)
                if fresh:
                    # Reconcile a working copy; a partial set of verified marks
                    # must not silently advance the authoritative migration account.
                    marked=copy.deepcopy(state)
                    mark_alerts=mark_holdings(marked,references)
                    alerts.extend(mark_alerts.values())
                    # Same-session newly settled holdings are marked with the
                    # current pinned FX only after independent raw close proof.
                    for symbol,position in marked["positions"].items():
                        ref=references.get(symbol)
                        if ref and position["mark_session"]==session and ref["session"]==session and not ref.get("carried_forward"):
                            quote=closing_quote(symbol,session,dict(ref))
                            require(math.isclose(quote["native_close"]/ref["currency_per_eur"],ref["eur"],rel_tol=.001),
                                    f"{symbol}: raw close reconciliation failed")
                            position["mark_eur"]=ref["eur"]
                    if not mark_alerts:
                        marked["last_signal_session"]=session
                        marked["stamp_eur"]+=STAMP*portfolio(marked,session)["invested_eur"]
                        marked["equity"].setdefault(session,portfolio(marked,session)["nav_net_liquidation_eur"])
                        state=marked
                migration_status=prepare_seed(state,signal,references)
                if migration_status["status"] in ("SEED_RECONCILED_NOT_PROMOTED","SEED_RECONCILED_WITH_LIABILITY_NOT_PROMOTED"):
                    target=directory/"migration_seed.json"
                    if target.exists():
                        old_seed,_=read_document(target)
                        require(old_seed==migration_status,"Refusing to overwrite verified migration seed")
                    else:observer.save(target,migration_status)
            except observer.INPUT_ERRORS as error:
                alerts.append(str(error))
                migration_status={"status":"BLOCKED_SEED_INPUTS","reason":str(error),"release_authorized":False}
    elif fresh:
        try:
            references = pinned_references(signal, state["positions"])
            mark_alerts = mark_holdings(state, references)
            alerts.extend(mark_alerts.values())
            planned = copy.deepcopy(state)
            plan, plan_alerts = plan_orders(planned, signal, references, observer.utc_now(), blocked=set(mark_alerts))
            alerts.extend(plan_alerts)
            path = directory / "plans" / f"{session}.json"
            require(not path.exists(), "Refusing to rewrite a published Alpha PAPER plan")
            observer.save(path, plan)
            state = planned
            state["planning_alerts"] = sorted(set(plan_alerts + list(mark_alerts.values())))
            state["stamp_eur"] += STAMP * portfolio(state, session)["invested_eur"]
            if not mark_alerts:
                state["equity"].setdefault(session, portfolio(state, session)["nav_net_liquidation_eur"])
        except observer.INPUT_ERRORS as error:
            alerts.append(str(error))
    alerts = sorted(set(alerts + state.get("planning_alerts", [])))
    value = portfolio(state, state["last_signal_session"] or activated.date().isoformat())
    report.update(execution_mode=config["mode"], activated_at_utc=state["activated_at_utc"], portfolio=value,
                  paper_status="ORDERS_PENDING" if state["pending"] else
                  "ACTIVE" if state["last_signal_session"] else "WAITING_FRESH_SIGNAL",
                  pending_orders=list(state["pending"].values()), paper_orders=state["orders"][-40:],
                  cancelled_orders=state["cancellations"][-40:], equity=state["equity"], execution_alerts=alerts)
    if migration is not None:
        validate_request(migration,state)
        report.update(migration_mode=MODE,migration_status=migration_status,
                      legacy_new_plans_enabled=False,
                      paper_status="MIGRATION_DRAIN_ONLY")
    if not ledger.exists() or state != read_document(ledger)[0]:
        observer.save(ledger, state)
    if report != previous:
        observer.save(directory / "latest.json", report)
    return report
