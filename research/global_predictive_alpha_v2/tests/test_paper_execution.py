import copy
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from research.global_predictive_alpha_v2 import live_observer, paper_runner
from research.global_predictive_alpha_v2.paper_execution import (
    QUOTE_DELAY, new_account, next_close, plan_orders, portfolio, settle, settlement_window,
)


def time(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


PUBLISHED = time("2026-12-03T14:04:48")
ACTIVATED = time("2026-12-03T09:00:00")
PLANNED = time("2026-12-03T14:05:00")
INIT = 10000
SYMBOLS = ["EQNR.OL", "SU.TO", "6098.T", "COP", "O39.SI", "CNQ.TO", "CVX", "TD.TO", "4502.T", "XOM"]
REFERENCE = {"session": "2026-12-02", "currency": "USD", "currency_per_eur": 1.25, "unit_scale": 1., "eur": 100.}
SIGNAL = {"session": "2026-12-02", "computed_at_utc": PUBLISHED.isoformat(),
          "archive_sha256": "a" * 64, "producer_commit": "b" * 40,
          "ranking": [{"symbol": symbol, "rank": rank} for rank, symbol in enumerate(SYMBOLS, 1)]}
REFERENCES = dict.fromkeys(SYMBOLS, REFERENCE)


def close_price(session, observed, native=125.):
    return {"local_session": session, "currency": "USD", "unit_scale": 1., "native_close": native,
            "observed_at_utc": observed.isoformat(), "sha256": "1" * 64}


class PaperExecutionTests(unittest.TestCase):
    def setUp(self):
        self.state = new_account(ACTIVATED, INIT)

    def test_plan_seals_budget_and_first_future_local_close(self):
        plan, alerts = plan_orders(self.state, SIGNAL, REFERENCES, PLANNED)
        self.assertEqual(alerts, [])
        self.assertEqual(len(plan["orders"]), 10)
        self.assertEqual(self.state["cash_eur"], INIT)
        self.assertEqual(sum(o["budget_eur"] for o in plan["orders"]), INIT)
        days = {o["symbol"]: o["local_session"] for o in plan["orders"]}
        self.assertEqual(days["6098.T"], "2026-12-04")
        self.assertEqual(days["O39.SI"], "2026-12-04")
        self.assertEqual(days["EQNR.OL"], "2026-12-03")
        self.assertEqual(days["SU.TO"], "2026-12-03")
        with self.assertRaises(ValueError):
            plan_orders(self.state, SIGNAL, REFERENCES, PLANNED)

    def test_open_after_half_day_and_holiday(self):
        local_day, close = next_close("XOM", time("2026-11-27T15:00:00"))
        self.assertEqual((local_day, close), ("2026-11-27", time("2026-11-27T18:00:00")))
        self.assertEqual(next_close("XOM", time("2026-11-26T14:00:00"))[0], "2026-11-27")
        self.assertEqual(next_close("EQNR.OL", time("2026-12-03T16:30:00"))[0], "2026-12-04")

    def test_duplicate_and_early_fills_are_rejected(self):
        plan, _ = plan_orders(self.state, SIGNAL, REFERENCES, PLANNED)
        order = self.state["pending"][plan["orders"][0]["id"]]
        day, close = settlement_window(order, plan, PLANNED + timedelta(minutes=1))
        with self.assertRaises(ValueError):
            settle(self.state, order, close_price(day, close), day, close, close)
        observed = close + QUOTE_DELAY
        with self.assertRaises(ValueError):
            settle(self.state, order, close_price("2026-12-02", observed), day, close, observed)
        settle(self.state, order, close_price(day, observed), day, close, observed)
        self.assertAlmostEqual(self.state["cash_eur"], 9000)
        self.assertAlmostEqual(self.state["positions"][order["symbol"]]["quantity"], 999 / 100.1)
        self.assertEqual(len(self.state["orders"]), 1)
        with self.assertRaises(ValueError):
            settle(self.state, order, close_price(day, observed), day, close, observed)

    def test_late_plan_proof_must_defer_and_tampering_is_rejected(self):
        plan, _ = plan_orders(self.state, SIGNAL, REFERENCES, PLANNED)
        order = self.state["pending"][plan["orders"][0]["id"]]
        day, close = settlement_window(order, plan, time("2026-12-03T16:00:00"))
        self.assertEqual(day, "2026-12-04")
        self.assertGreater(close, time("2026-12-03T16:00:00"))
        changed = copy.deepcopy(plan)
        changed["orders"][0]["budget_eur"] += 1
        with self.assertRaises(ValueError):
            settlement_window(order, changed, PLANNED + timedelta(minutes=1))

    def test_cash_reserved_and_taxed_sale_reconciles(self):
        buy, _ = plan_orders(self.state, SIGNAL, REFERENCES, PLANNED)
        order = self.state["pending"][buy["orders"][0]["id"]]
        day, close = settlement_window(order, buy, PLANNED)
        settle(self.state, order, close_price(day, close+QUOTE_DELAY), day, close, close+QUOTE_DELAY)
        self.assertEqual(portfolio(self.state, day)["cash_reserved_eur"], 9000)
        symbol = order["symbol"]
        next_signal = {**SIGNAL, "session": "2026-12-03", "computed_at_utc": "2026-12-03T22:40:00Z",
                       "ranking": [item for item in SIGNAL["ranking"] if item["symbol"] != symbol]}
        when = time("2026-12-03T22:42:00")
        sell, _ = plan_orders(self.state, next_signal, REFERENCES, when)
        sale = self.state["pending"][sell["orders"][0]["id"]]
        self.assertEqual(sale["side"], "SELL")
        day, close = settlement_window(sale, sell, when)
        proceeds = sale["quantity"] * 110 * .999 - 1
        tax = (proceeds - 1000) * .26
        settle(self.state, sale, close_price(day, close+QUOTE_DELAY, 137.5), day, close, close+QUOTE_DELAY)
        self.assertAlmostEqual(self.state["orders"][-1]["tax_eur"], tax)
        self.assertAlmostEqual(self.state["cash_eur"], 9000 + proceeds - tax)
        self.assertEqual(self.state["positions"], {})

    def test_github_replay_integrates_activation_plan_and_later_run(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / "alpha_v2_live"
            directory.mkdir()
            subprocess.run(["git", "init", "-q", root], check=True)

            def commit(files, when):
                env = {"GIT_AUTHOR_DATE": when.isoformat(), "GIT_COMMITTER_DATE": when.isoformat()}
                subprocess.run(["git", "add", *files], cwd=directory, check=True)
                subprocess.run(["git", "-c", "user.name=Atlas", "-c", "user.email=atlas@example.test",
                                "commit", "-qm", "PAPER test"], cwd=directory, env=env, check=True)

            report = {"schema": 1, "status": "OBSERVING_SIGNALS", "requested_session": SIGNAL["session"],
                      "signal": SIGNAL, "portfolio": {"cash_eur": INIT, "positions_count": 0, "orders_total": 0}}
            live_observer.save(directory / "latest.json", report)
            live_observer.save(directory / "execution.json", {"schema": 1, "mode": "PAPER_FORWARD",
                                                               "real_money_authorized": False})
            commit(["execution.json", "latest.json"], ACTIVATED)
            with patch.object(live_observer, "observe", return_value=copy.deepcopy(report)), \
                 patch.object(live_observer, "utc_now", return_value=PLANNED), \
                 patch.object(paper_runner, "pinned_references", return_value=REFERENCES):
                published = paper_runner.run_paper(directory, PLANNED)
            self.assertEqual(published["paper_status"], "ORDERS_PENDING")
            self.assertEqual(published["paper_orders"], [])
            commit(["plans", "state.json", "latest.json"], PLANNED + timedelta(minutes=1))
            settled_time = time("2026-12-03T16:00:00")
            actual = close_price("2026-12-03", settled_time)
            with patch.object(live_observer, "observe", side_effect=lambda *a, **k: copy.deepcopy(report)), \
                 patch.object(live_observer, "utc_now", return_value=settled_time), \
                 patch.object(paper_runner, "closing_quote", return_value=actual):
                first = paper_runner.run_paper(directory, settled_time)
                repeat = paper_runner.run_paper(directory, settled_time)
            self.assertEqual(first, repeat)
            self.assertEqual(first["portfolio"]["orders_total"], 1)
            self.assertEqual(len(first["pending_orders"]), 9)
            self.assertEqual(first["paper_orders"][0]["symbol"], "EQNR.OL")

    def test_stale_activation_rejects_existing_observation(self):
        state = new_account(PUBLISHED, INIT)
        with self.assertRaises(ValueError):
            plan_orders(state, SIGNAL, REFERENCES, PLANNED)

    def test_quote_checks_date_currency_and_split(self):
        bar_time = time("2026-12-03T08:00:00").timestamp()
        capture = time("2026-12-03T15:00:00")
        chart = {"chart": {"result": [{"meta": {"symbol": "TEST.L", "instrumentType": "EQUITY",
                                                "exchangeTimezoneName": "Europe/London", "currency": "GBp",
                                                "regularMarketTime": bar_time},
                                       "timestamp": [bar_time],
                                       "indicators": {"quote": [{"close": [1234], "volume": [500]}]}}]}}
        fetch = lambda *_: json.dumps(chart).encode()
        reference = {**REFERENCE, "currency": "GBP", "unit_scale": .01}
        quote = paper_runner.closing_quote("TEST.L", "2026-12-03", reference, fetch=fetch, clock=lambda: capture)
        self.assertAlmostEqual(quote["native_close"], 12.34)
        with self.assertRaises(ValueError):
            paper_runner.closing_quote("TEST.L", "2026-12-04", reference, fetch=fetch)
        chart["chart"]["result"][0]["events"] = {"splits": {"id": {"date": bar_time}}}
        with self.assertRaises(paper_runner.CorporateAction):
            paper_runner.closing_quote("TEST.L", "2026-12-03", reference, fetch=fetch)
