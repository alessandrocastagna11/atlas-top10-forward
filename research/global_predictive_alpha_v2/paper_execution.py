"""Forward PAPER accounting for the frozen Alpha V2 ranking."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta

import exchange_calendars as calendars

from .preflight import require, timestamp

CALENDARS = {
    "": "XNYS", "T": "XTKS", "HK": "XHKG", "KS": "XKRX", "KQ": "XKRX",
    "TW": "XTAI", "L": "XLON", "SW": "XSWX", "TO": "XTSE", "V": "XTSX",
    "AS": "XAMS", "PA": "XPAR", "BR": "XBRU", "DE": "XETR", "F": "XFRA",
    "AX": "XASX", "BO": "XBOM", "ST": "XSTO", "CO": "XCSE", "OL": "XOSL",
    "HE": "XHEL", "MI": "XMIL", "MC": "XMAD", "SI": "XSES", "SR": "XSAU",
    "SA": "BVMF", "MX": "XMEX", "NZ": "XNZE", "WA": "XWAR", "IS": "XIST",
    "TA": "XTAE", "SS": "XSHG", "SZ": "XSHE", "KL": "XKLS", "JK": "XIDX",
    "BK": "XBKK", "JO": "XJSE",
}
FEE = 1.0
SLIPPAGE = .001
MINIMUM = 100.0
TARGET = 10
RANK_LIMIT = 25
CONFIRM = 10
TAX = .26
STAMP = .002 / 252
PUBLICATION_LEAD = timedelta(minutes=5)
QUOTE_DELAY = timedelta(minutes=35)


def digest(document: dict) -> str:
    raw = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def new_account(activated_at: datetime, cash: float) -> dict:
    require(math.isfinite(cash) and cash > 0, "Invalid opening PAPER balance")
    return {"schema": 1, "activated_at_utc": activated_at.isoformat(),
            "initial_eur": cash, "cash_eur": cash, "positions": {}, "pending": {},
            "orders": [], "cancellations": [], "loss_eur_by_year": {},
            "stamp_eur": 0.0, "last_signal_session": None, "equity": {activated_at.date().isoformat(): cash}}


def next_close(symbol: str, after: datetime) -> tuple[str, datetime]:
    suffix = symbol.rpartition(".")[2] if "." in symbol else ""
    if suffix not in CALENDARS:
        raise ValueError(f"{symbol}: calendario di esecuzione non verificato")
    calendar = calendars.get_calendar(CALENDARS[suffix])
    local_day = after.astimezone(calendar.tz).date()
    session = calendar.date_to_session(local_day, direction="next")
    if calendar.session_close(session) <= after:
        session = calendar.next_session(session)
    return session.date().isoformat(), calendar.session_close(session).to_pydatetime()


def position_value(position: dict) -> float:
    return position["quantity"] * position["mark_eur"]


def pending_budget(state: dict) -> float:
    return sum(order.get("budget_eur", 0.0) for order in state["pending"].values())


def plan_orders(state: dict, signal: dict, quotes: dict, now: datetime, *,
                blocked: set[str] | None = None) -> tuple[dict, list[str]]:
    session = signal["session"]
    signal_at = timestamp(signal["computed_at_utc"], "Alpha signal")
    activated = timestamp(state["activated_at_utc"], "PAPER activation")
    require(activated < signal_at <= now and session > (state["last_signal_session"] or ""),
            "Refusing an old or repeated PAPER decision")
    ranked = {row["symbol"]: row["rank"] for row in signal["ranking"]}
    occupied = {order["symbol"] for order in state["pending"].values()} | (blocked or set())
    positions = state["positions"]
    orders, alerts = [], []
    gross = state["cash_eur"] + sum(map(position_value, positions.values()))
    cash = max(0.0, state["cash_eur"] - pending_budget(state) - state["stamp_eur"])

    def append(symbol: str, side: str, reason: str, **amount) -> bool:
        quote = quotes.get(symbol)
        if quote is None:
            alerts.append(f"{symbol}: chiusura o cambio di riferimento in attesa")
            return False
        if not (math.isfinite(quote["eur"]) and quote["eur"] > 0):
            raise ValueError(f"{symbol}: invalid PAPER reference")
        try:
            local_session, close_at = next_close(symbol, now + PUBLICATION_LEAD)
        except ValueError as error:
            alerts.append(str(error))
            return False
        order_id = f"{session}:{symbol}:{side}"
        orders.append({"id": order_id, "symbol": symbol, "side": side, "reason": reason,
                       "local_session": local_session, "close_at_utc": close_at.isoformat(),
                       "reference": quote, **amount})
        occupied.add(symbol)
        return True

    for symbol, position in sorted(positions.items()):
        rank = ranked.get(symbol)
        position["rank_misses"] = position["rank_misses"] + 1 if rank is not None and rank > RANK_LIMIT else 0
        if symbol in occupied:
            continue
        if symbol not in ranked or position["rank_misses"] >= CONFIRM:
            reason = "Uscita dall’universo" if symbol not in ranked else "Fuori dalle prime 25 per 10 segnali"
            append(symbol, "SELL", reason, quantity=position["quantity"])
            continue
        trim_eur = position_value(position) - .20 * gross
        if position_value(position) > .25 * gross and trim_eur >= MINIMUM:
            append(symbol, "SELL", "Riduzione della concentrazione", quantity=trim_eur / position["mark_eur"])

    held = set(positions) | {o["symbol"] for o in state["pending"].values() if o["side"] == "BUY"}
    slot = gross / TARGET
    for row in signal["ranking"]:
        if blocked or row["rank"] is None or row["rank"] > RANK_LIMIT or cash < MINIMUM:
            break
        symbol = row["symbol"]
        if symbol in occupied:
            continue
        position = positions.get(symbol)
        if position:
            if cash <= .10 * gross or position_value(position) >= .70 * slot:
                continue
            budget, reason = min(cash, slot - position_value(position)), "Integrazione della posizione"
        elif row["rank"] <= TARGET and len(held) < TARGET:
            budget, reason = min(cash, slot), "Ingresso nella Top 10"
        else:
            continue
        if budget >= MINIMUM and append(symbol, "BUY", reason, budget_eur=budget):
            cash -= budget
            held.add(symbol)

    plan = {"schema": 1, "session": session, "producer_commit": signal["producer_commit"],
            "archive_sha256": signal["archive_sha256"], "signal_at_utc": signal_at.isoformat(),
            "created_at_utc": now.isoformat(), "orders": orders, "alerts": alerts}
    for order in orders:
        state["pending"][order["id"]] = {**order, "plan_session": session, "plan_sha256": digest(plan)}
    state["last_signal_session"] = session
    return plan, alerts


def settlement_window(order: dict, plan: dict, published: datetime) -> tuple[str, datetime]:
    created = timestamp(plan["created_at_utc"], "PAPER plan time")
    require(digest(plan) == order["plan_sha256"] and published >= created and
            any(all(order.get(key) == value for key, value in item.items()) for item in plan["orders"]),
            "PAPER order is not sealed in its published plan")
    eligible = timestamp(order["close_at_utc"], "PAPER candidate close")
    if published + PUBLICATION_LEAD < eligible:
        return order["local_session"], eligible
    return next_close(order["symbol"], published + PUBLICATION_LEAD)


def available_losses(state: dict, year: int):
    for vintage in sorted(state["loss_eur_by_year"]):
        if year - 4 <= int(vintage) <= year:
            yield vintage, state["loss_eur_by_year"][vintage]


def settle(state: dict, order: dict, quote: dict, local_session: str,
           exchange_close: datetime, processed: datetime) -> None:
    order_id = order["id"]
    require(state["pending"].get(order_id) == order and all(o["id"] != order_id for o in state["orders"]),
            "Unknown or already executed PAPER order")
    observed = timestamp(quote["observed_at_utc"], "PAPER close observation")
    require(quote["local_session"] == local_session and
            exchange_close + QUOTE_DELAY <= observed <= processed, "Unverified PAPER close")
    symbol, side = order["symbol"], order["side"]
    reference = order["reference"]
    require(quote["currency"] == reference["currency"] and quote["unit_scale"] == reference["unit_scale"],
            "PAPER denomination changed")
    price_eur = quote["native_close"] / reference["currency_per_eur"]
    require(math.isfinite(price_eur) and price_eur > 0, "Invalid PAPER close price")
    executed = price_eur * (1 + SLIPPAGE if side == "BUY" else 1 - SLIPPAGE)
    positions = state["positions"]
    position = positions.get(symbol) or {"quantity": 0.0, "cost_eur": 0.0, "rank_misses": 0}
    tax = 0.0
    if side == "BUY":
        budget = order["budget_eur"]
        require(budget >= MINIMUM and pending_budget(state) <= state["cash_eur"] + 1e-8,
                "PAPER buy exceeds reserved cash")
        quantity = (budget - FEE) / executed
        position["quantity"] += quantity
        position["cost_eur"] += budget
        state["cash_eur"] = max(0.0, state["cash_eur"] - budget)
        cash_change = -budget
    else:
        quantity = order["quantity"]
        require(0 < quantity <= position["quantity"], "PAPER sale exceeds owned units")
        proceeds = quantity * executed - FEE
        require(proceeds > 0, "PAPER sale proceeds do not cover the commission")
        basis = position["cost_eur"] * quantity / position["quantity"]
        gain, year = proceeds - basis, int(local_session[:4])
        losses = state["loss_eur_by_year"]
        if gain < 0:
            vintage = str(year)
            losses[vintage] = losses.get(vintage, 0.0) - gain
        else:
            for vintage, balance in available_losses(state, year):
                used = min(gain, balance)
                losses[vintage] -= used
                gain -= used
            tax = gain * TAX
        cash_change = proceeds - tax
        state["cash_eur"] += cash_change
        position["quantity"] -= quantity
        position["cost_eur"] -= basis
    if position["quantity"] > 1e-10:
        if position.get("mark_session", "") <= local_session:
            position.update(mark_eur=price_eur, mark_session=local_session, currency=quote["currency"],
                            unit_scale=quote["unit_scale"])
        positions[symbol] = position
    else:
        del positions[symbol]
    del state["pending"][order_id]
    state["orders"].append({"id": order_id, "symbol": symbol, "side": side, "reason": order["reason"],
                            "decision_session": order["plan_session"], "local_session": local_session,
                            "close_at_utc": exchange_close.isoformat(), "processed_at_utc": processed.isoformat(),
                            "plan_sha256": order["plan_sha256"], "quote": quote,
                            "currency_per_eur": reference["currency_per_eur"], "quantity": quantity,
                            "price_eur": price_eur, "execution_price_eur": executed,
                            "commission_eur": FEE, "slippage_eur": abs(executed - price_eur) * quantity,
                            "tax_eur": tax, "cash_change_eur": cash_change})


def portfolio(state: dict, session: str) -> dict:
    holdings = [{"ticker": symbol, **position, "value_eur": position_value(position)}
                for symbol, position in sorted(state["positions"].items())]
    invested = sum(row["value_eur"] for row in holdings)
    potential_sales = [max(0.0, row["value_eur"] * (1 - SLIPPAGE) - FEE) for row in holdings]
    gains = sum(proceeds - row["cost_eur"] for proceeds, row in zip(potential_sales, holdings))
    losses = sum(amount for _, amount in available_losses(state, int(session[:4])))
    tax = TAX * max(0.0, gains - losses)
    cash = state["cash_eur"]
    return {"cash_eur": cash, "cash_reserved_eur": pending_budget(state), "invested_eur": invested,
            "nav_mark_to_market_eur": cash + invested,
            "nav_net_liquidation_eur": cash + sum(potential_sales) - tax - state["stamp_eur"],
            "stamp_eur": state["stamp_eur"], "holdings": holdings, "positions_count": len(holdings),
            "orders_total": len(state["orders"]),
            "valuation_session": min((row["mark_session"] for row in holdings), default=session)}
