#!/usr/bin/env python3
"""Rebuild the December comparison from public, dated Atlas PAPER inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

START = date(2026, 12, 1)
SEED = 10000.0
UTC = timezone.utc
REPO = "alessandrocastagna11/atlas-top10-forward"
ORIGIN = f"https://github.com/{REPO}.git"
RAW = f"https://raw.githubusercontent.com/{REPO}"
EPOCH = "b2a456e6-b9ba-4dd5-a538-9d8585ae77ec"
MIRRORS = {
    "confidence": ("atlas-v4-confidence70-live-paper", "strict_shadow/v4_exact_source/forward", "portfolio.json"),
    "hybrid": ("atlas-v66-hybrid-live-paper", "hybrid_v66/ledger", "latest.json"),
    "ensemble": ("atlas-structural-live-paper", "structural_live/ledger/ensemble40", "latest.json"),
    "robust": ("atlas-structural-live-paper", "structural_live/ledger/robust", "latest.json"),
}
KEYS = ("alpha", "top5", *MIRRORS)


def load(path):
    return json.loads(path.read_text())


def stamp(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("Missing timezone")
    return instant.astimezone(UTC)


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, timeout=40).strip()


def read_at(revision, path):
    with urlopen(Request(f"{RAW}/{revision}/{path}", headers={"User-Agent": "Atlas-December-Replay"}),
                 timeout=25) as response:
        return json.load(response)


def ref(branch):
    target = "refs/heads/" + branch
    revision, actual = git("ls-remote", "--exit-code", "--refs", ORIGIN, target).split()
    if len(revision) != 40 or actual != target:
        raise ValueError("Unexpected branch reference")
    return revision


def point(day, nav, cash, positions):
    invested = sum(value for _, value in positions)
    if any(not math.isfinite(x) or x < 0 for x in (nav, cash, invested)):
        raise ValueError("Invalid portfolio value")
    return {"day":str(day), "nav":round(nav, 4), "cash":round(cash, 4),
            "invested":round(invested, 4), "positions":[{"symbol":symbol, "value":round(value, 4)}
                for symbol, value in sorted(positions)]}


def order(day, decision, symbol, side, amount):
    if day < decision or side not in {"BUY", "SELL"} or not math.isfinite(amount) or amount < 0:
        raise ValueError("Invalid order evidence")
    return {"day":day, "decision":decision, "symbol":symbol.removeprefix("G::"),
            "side":side, "amount":round(amount, 4)}


def original_order(row):
    price = row.get("execution_price_eur", row.get("price_eur"))
    return order(row["date"][:10], row["decision_date"][:10], row["ticker"], row["action"],
                 float(row["shares"]) * float(price))


def positions_at(orders, day):
    positions = {}
    for row in orders:
        if row["date"][:10] > day:
            continue
        ticker = row["ticker"]
        direction = 1 if row["action"] == "BUY" else -1
        positions[ticker] = positions.get(ticker, 0.) + direction * float(row["shares"])
        if positions[ticker] < -1e-7:
            raise ValueError("Historical sale exceeds position")
    return {ticker:quantity for ticker, quantity in positions.items() if quantity > 1e-7}


def mirror(branch, root, filename):
    commit = ref(branch)
    state = read_at(commit, root + "/state.json")
    document = read_at(commit, root + "/" + filename)
    portfolio = document.get("portfolio", document)
    if (state["simulation"]["request_id"] != EPOCH or float(state["initial_cash_eur"]) != SEED or
            state["real_money_authorized"] is not False):
        raise ValueError("The fixed original comparison account changed")
    fills = state["orders"]
    if any(row["date"][:10] < "2026-12-02" for row in fills):
        raise ValueError("Orders before the reset cannot be attached to a cash start")
    last = portfolio["valuation_session"]
    if last != state["last_valuation_session"] or len(fills) != portfolio["orders_total"]:
        raise ValueError("Portfolio and ledger disagree")
    note = "Regole originali. Dal 2 dicembre la serie usa i registri PAPER del ciclo verificato con lo stesso capitale."
    points = [point(START, SEED, SEED, [])]
    for item in state["equity_points"]:
        day = item["source_close_session"]
        if not str(START) < day <= last:
            continue
        held = positions_at(fills, day)
        quotes = item["held_quotes"]
        if not set(held).issubset(quotes):
            raise ValueError("Historical positions have no archived marks")
        holdings = [(ticker.removeprefix("G::"), quantity * float(quotes[ticker]["price_eur"]))
                    for ticker, quantity in held.items()]
        cash = float(item["mark_to_market_nav_eur"]) - sum(v for _, v in holdings)
        points.append(point(day, float(item["net_liquidation_nav_eur"]), max(cash, 0.), holdings))
    return {"method":"VERIFIED_FORWARD_WITH_CASH_START", "note":note, "source_commit":commit,
            "points":points, "orders":[original_order(row) for row in fills if row["date"][:10] <= last]}


def read_top5(sources):
    core = sources / "confidence_source/strict_shadow/v4_exact_source"
    sys.path.insert(0, str(core))
    script = sources / "top5/challenger_top5/run.py"
    spec = importlib.util.spec_from_file_location("atlas_top5", script)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.SOURCE = core
    return engine


def top5_series(sources):
    t = read_top5(sources)
    m, meta, cfg, asof, status = t.load_model()
    pd = t.pd
    signals = {}
    for path in sorted(t.SIGNALS.glob("*.json")):
        proof = load(path)
        when = proof.get("execution_session")
        if (proof.get("preopen_eligible") and proof.get("shared_input_sha256") and when and
                str(START) <= when <= str(asof.date()) and stamp(proof["first_recorded_at_utc"]) <= datetime.now(UTC)):
            signals[path.stem] = proof
    original = t.lm.v1._weekly_execution_map
    wanted = original(m.features.close_eur.index, t.START)
    first = next((p for p in signals.values() if p["execution_session"] == str(START)), None)
    if not first:
        raise ValueError("The historical opening signal is missing")
    wanted[pd.Timestamp(START)] = pd.Timestamp(first["decision_session"])
    allowed = {execution:decision for execution, decision in wanted.items()
               if str(decision.date()) in signals and
               str(execution.date()) == signals[str(decision.date())]["execution_session"]}

    def select(session, score, rank, eligible, held, config):
        proof = signals[str(session.date())]
        tickers = [row["ticker"] for row in proof["targets"]]
        used = set(held) | set(tickers)
        execution, _, timely = t.exchange_plan(session.date(), used, meta["ticker_to_market_symbol"],
                                               stamp(proof["first_recorded_at_utc"]))
        if not timely or str(execution) != proof["execution_session"]:
            raise ValueError("Top5 archived signal has no eligible opening for the comparison holdings")
        for ticker in used:
            value = m.raw.open_eur.at[pd.Timestamp(execution), ticker]
            if not math.isfinite(value) or value <= 0:
                raise ValueError("A Top5 execution bar is missing")
        return tickers

    def allocate(relative, exposure, config, decision_date=None):
        targets = signals[str(decision_date.date())]["targets"]
        return pd.Series({row["ticker"]:row["target_weight"] for row in targets}, dtype=float)

    try:
        t.lm.v1._weekly_execution_map = lambda index, start: allowed.copy()
        result = t.lm.live_sim.simulate_tax_aware(
            m.features, m.path_score, m.eligible, m.membership,
            pd.Series(1., index=m.features.close_eur.index), m.cash_rate, None, cfg, m.raw,
            str(START), SEED, t.ENGINE, m.tax,
            execution_policy=t.lm.t9.ExecutionPolicy(name="coreband" + str(t.lm.inc.CORE_BAND),
                                                     core_risk_band_weight=t.lm.inc.CORE_BAND),
            cash_reserve_fraction=.01, name_selector=select, target_weight_builder=allocate,
            liquidate_on_final_session=False)
    finally:
        t.lm.v1._weekly_execution_map = original
    fills = t.rl.serialize(result)
    points = []
    for index, nav in result.equity.items():
        day = str(index.date())
        if day < str(START):
            continue
        owned = positions_at(fills, day)
        holdings = [(symbol.removeprefix("G::"), quantity * float(m.raw.close_eur.at[index, symbol]))
                    for symbol, quantity in owned.items()]
        exposure = result.exposure.at[index]
        cash = float(nav) if not exposure else sum(v for _, v in holdings) * (1 / exposure - 1)
        points.append(point(day, nav, max(0., cash), holdings))
    return {"method":"ARCHIVED_TOP5_TARGETS", "points":points, "orders":[original_order(row) for row in fills],
            "source_commit":git("rev-parse","HEAD",cwd=sources / "top5"),
            "note":"Ingresso il 1° dicembre sui pesi già pubblicati. In seguito il simulatore usa i target archiviati alle revisioni ammissibili."}


def alpha_series(sources):
    sys.path.insert(0, str(sources / "alpha"))
    from research.global_predictive_alpha_v2 import live_observer as live, paper_execution as pe, paper_runner as pr
    import exchange_calendars as calendars

    signals = sources / "alpha/alpha_v2_live/signals"
    source = load(sources / "confidence_source/strict_shadow/v4_exact_source/forward/latest_status.json")
    asof = date.fromisoformat((source.get("shared_input") or source["last_verified_shared_input"])["decision_session"])
    run_at = live.utc_now()
    account = pe.new_account(datetime.combine(START,time(),UTC), SEED)
    by_day, events, plans = {}, [], {}
    for file in sorted(signals.glob("*.json")):
        session = date.fromisoformat(file.stem)
        if not START <= session <= asof:
            continue
        signal = load(file)
        # A Git first-publication time is independent of when this comparison runs.
        publication = git("log","--first-parent","--diff-filter=A","--format=%cI","--",
                          file.name,cwd=file.parent).splitlines()
        if not publication or signal["session"] != str(session):
            raise ValueError("Missing Alpha historical proof")
        published = max(stamp(publication[-1]), stamp(signal["computed_at_utc"]))
        if published <= run_at:
            by_day[str(session)] = signal
            events.append((published, signal))
    events.sort(key=lambda item:item[0])

    def eligible_ranking(signal):
        if "ranking" in signal:
            return signal
        if not account["positions"] and not account["pending"] and signal["session"] == str(START):
            # The frozen exact Top 10 is sufficient for a fresh account.
            return {**signal,"ranking":signal["top"]}
        raise ValueError("The Alpha rank needed for an open position was not archived")

    def settle_until(cutoff):
        due = []
        for item in account["pending"].values():
            plan, published = plans[item["plan_session"]]
            local, closes = pe.settlement_window(item, plan, published)
            if closes + pe.QUOTE_DELAY <= cutoff:
                due.append((closes, item, local))
        due.sort(key=lambda entry:(entry[0],entry[1]["id"]))
        def capture(row):
            _, item, local = row
            reference = dict(item["reference"])
            holding = account["positions"].get(item["symbol"])
            if holding:
                reference["session"] = min(reference["session"],holding["mark_session"])
            return pr.closing_quote(item["symbol"],local,reference)
        with ThreadPoolExecutor(max_workers=5) as pool:
            quotes = list(pool.map(capture,due))
        for (closes,item,local), quote in zip(due,quotes):
            pe.settle(account,item,quote,local,closes,live.utc_now())

    points = []
    index = 0
    trade_days = {value.date() for value in calendars.get_calendar("XNYS").sessions_in_range(START,asof)}
    for offset in range((asof - START).days + 1):
        day = START + timedelta(days=offset)
        day_end = min(run_at,datetime.combine(day+timedelta(days=1),time(),UTC))
        while index < len(events) and events[index][0] < day_end:
            published, signal = events[index]
            settle_until(published)
            signal = eligible_ranking(signal)
            references = pr.pinned_references(signal,account["positions"])
            alerts = pr.mark_holdings(account,references)
            plan, issues = pe.plan_orders(account,signal,references,published,blocked=set(alerts))
            if alerts or issues:
                raise ValueError("Incomplete Alpha data for a historical decision")
            plans[signal["session"]] = (plan,published)
            account["stamp_eur"] += pe.STAMP * pe.portfolio(account,str(day))["invested_eur"]
            index += 1
        settle_until(day_end)
        if day not in trade_days:
            continue
        if account["positions"]:
            signal = by_day.get(str(day))
            if not signal:
                continue
            references = pr.pinned_references(signal,account["positions"])
            if pr.mark_holdings(account,references):
                continue
        value = pe.portfolio(account,str(day))
        points.append(point(day,value["nav_net_liquidation_eur"],value["cash_eur"],
                            [(x["ticker"],x["value_eur"]) for x in value["holdings"]]))
    return {"method":"ARCHIVED_ALPHA_SIGNALS", "points":points,
            "orders":[order(x["local_session"],x["decision_session"],x["symbol"],x["side"],
                            x["quantity"] * x["execution_price_eur"]) for x in account["orders"]],
            "source_commit":git("rev-parse","HEAD",cwd=sources / "alpha"),
            "note":"Segnali dalla prima pubblicazione archiviata. I prezzi di esecuzione sono chiusure locali verificate nella ricostruzione."}


def parts(output, engine, result):
    file = output / f"{engine}.json"
    file.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def publish(output):
    path = output / "latest.json"
    previous = load(path) if path.exists() else {}
    engines = {}
    for key in KEYS:
        file = output / f"{key}.json"
        row = load(file) if file.exists() else previous.get("engines",{}).get(key)
        if not row:
            raise ValueError(f"{key}: no verified comparison to publish")
        days = [point["day"] for point in row["points"]]
        if not days or days[0] != str(START) or days != sorted(set(days)):
            raise ValueError(f"{key}: invalid valuation series")
        if key in previous.get("engines",{}):
            old = previous["engines"][key]
            if row["orders"][:len(old["orders"])] != old["orders"]:
                raise ValueError(f"{key}: previous comparison orders were changed")
            points = {point["day"]: point for point in row["points"]}
            points.update({point["day"]: point for point in old["points"]})
            row["points"] = [points[day] for day in sorted(points)]
            if row["points"] == old["points"] and row["orders"] == old["orders"]:
                row = old
        engines[key] = row
    if previous.get("engines") != engines:
        payload = {"schema":1,"kind":"HISTORICAL_PAPER_REPLAY","initial_eur":SEED,"start":str(START),
                   "generated_at":datetime.now(UTC).isoformat(),"engines":engines}
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2, allow_nan=False, ensure_ascii=False) + "\n")
        temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("alpha","top5","mirrors","publish"))
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.step == "publish":
        publish(args.output)
    elif args.step == "mirrors":
        for name, metadata in MIRRORS.items():
            parts(args.output,name,mirror(*metadata))
    else:
        generator = alpha_series if args.step == "alpha" else top5_series
        parts(args.output,args.step,generator(args.sources))


if __name__ == "__main__":
    main()
