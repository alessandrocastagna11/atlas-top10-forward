import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.global_predictive_alpha_v2 import preflight
from research.global_predictive_alpha_v2.ranking import rank_as_of
from research.global_predictive_alpha_v2.recovered.prepare import robust_panel
from research.global_predictive_alpha_v2.recovered.replay_v2 import kernel, sell_num
from research.global_predictive_alpha_v2.recovered_audit import audit_recovered
from research.global_predictive_alpha_v2.shared_ranking import rank_shared, read_price_frame, recent_close_trend, to_eur


class RecoveredTests(unittest.TestCase):
    def test_recent_trend_uses_observed_local_closes_and_the_expected_session(self):
        sessions = pd.date_range("2026-11-27", periods=5, freq="D")
        prices = pd.DataFrame({"adj_close": [50.0, 100.0, 55.0, 60.0, 999.0],
                               "raw_close": [100.0, None, 110.0, 120.0, 999.0],
                               "quote_unit_scale": [0.01] * 5}, index=sessions)
        self.assertEqual(recent_close_trend(prices, sessions[3]),
                         {"first_session": "2026-11-27", "last_session": "2026-11-30",
                          "changes_pct": [0.0, 10.0, 20.0]})
        self.assertIsNone(recent_close_trend(prices, sessions[1]))
        self.assertIsNone(recent_close_trend(prices, sessions[4] + pd.Timedelta(days=1)))

    def test_recent_trend_is_rebased_on_the_last_twenty_closes(self):
        sessions = pd.date_range("2026-11-01", periods=24, freq="D")
        closes = list(range(97, 121))
        prices = pd.DataFrame({"adj_close": closes, "raw_close": closes, "quote_unit_scale": 1.0}, index=sessions)
        result = recent_close_trend(prices, sessions[-1])
        self.assertEqual(len(result["changes_pct"]), 20)
        self.assertEqual(result["first_session"], "2026-11-05")
        self.assertEqual(result["changes_pct"][0], 0.0)

    def test_published_hashes_are_verified_without_claiming_replay(self):
        report = audit_recovered()
        self.assertEqual(len(report["source_files_verified"]), 5)
        self.assertEqual(report["reduced_seed"], "NOT_SUPPLIED")
        self.assertEqual(report["historical_replay"], "NOT_EXECUTED")

    def test_huber_estimate_matches_weighted_least_squares_reference(self):
        rng = np.random.default_rng(42)
        market = rng.normal(0, .009, 253)
        assets = .0008 + 1.15 * market + rng.normal(0, .004, 253)
        assets[50] += .35
        mask = np.ones((253, 1), dtype=bool)
        score, annual_alpha = robust_panel(assets[:, None], market, mask)
        x, y = market[-252:], assets[-252:]
        design = np.column_stack((np.ones(len(x)), x))
        x_deviation = np.abs(x - np.median(x))
        leverage = np.minimum(1, 4 * max(1.4826 * np.median(x_deviation), .002) / np.maximum(x_deviation, 1e-12))
        weights = np.ones(len(x))
        for iteration in range(5):
            root = np.sqrt(weights)
            coefficients, *_ = np.linalg.lstsq(design * root[:, None], y * root, rcond=None)
            residual = y - design @ coefficients
            if iteration < 4:
                scale = max(1.4826 * np.median(np.abs(residual - np.median(residual))), .0005)
                weights = leverage * np.minimum(1, 1.345 * scale / np.maximum(np.abs(residual), 1e-12))
        covariance = np.linalg.inv(design.T @ (design * weights[:, None]))
        influence = (covariance @ design.T)[0] * weights
        expected_t = coefficients[0] / np.linalg.norm(influence * residual)
        self.assertAlmostEqual(float(score[-1, 0]), expected_t, places=6)
        self.assertAlmostEqual(float(annual_alpha[-1, 0]), 252 * coefficients[0], places=7)

    def test_sell_applies_fee_slippage_and_only_unexpired_losses(self):
        quantity = np.array([10.0])
        basis = np.array([100.0])
        losses = np.zeros(40)
        losses[20], losses[21], losses[25] = 90, 20, 5
        cash, orders, missing = sell_num(0, 5.0, 0, 2025, np.array([[20.0]]), np.array([True]), quantity, basis,
                                         np.zeros(1, dtype=np.int64), losses, 40.0)
        proceeds = 5 * 20 * .999 - 1
        self.assertAlmostEqual(cash, 40 + proceeds - .26 * (proceeds - 50 - 25))
        self.assertEqual((orders, missing), (1, 0))
        self.assertEqual((quantity[0], basis[0], losses[20], losses[21], losses[25]), (5, 50, 90, 0, 0))

    def test_kernel_executes_using_previous_rank_and_charges_net_liquidation(self):
        prices = np.full((3, 6), np.nan)
        prices[:, 0] = [100.0, 100.0, 110.0]
        prices[:2, 1] = 100.0
        rank = np.array([[1., 6., 2., 3., 4., 5.], [6., 1., 2., 3., 4., 5.], [6., 1., 2., 3., 4., 5.]])
        eligibility = np.ones_like(prices, dtype=bool)
        nav, exposure, orders, *_ = kernel(prices, prices, rank, rank.argsort(axis=1), eligibility, np.ones(3),
                                           np.full(3, 2025), 1, 2, 5, True)
        quantity = (2000 - 1) / 1.001 / 100
        marked = quantity * np.array([100, 110])
        cash = 8000 - np.cumsum(marked * .002 / 252)
        expected_proceeds = marked * .999 - 1
        expected = cash + expected_proceeds - .26 * np.maximum(0, expected_proceeds - 2000)
        np.testing.assert_allclose(nav, expected, rtol=0, atol=1e-8)
        np.testing.assert_allclose(exposure, marked / (cash + marked))
        self.assertEqual(orders, 1)

    def test_ranking_blends_raw_momentum_and_is_invariant_to_future_rows(self):
        rng = np.random.default_rng(77)
        dates = pd.bdate_range("2025-01-02", periods=275)
        market = rng.normal(.0005, .012, (len(dates), 1))
        prices = pd.DataFrame(100 * np.exp(np.cumsum(market + rng.normal(0, .007, (len(dates), 5)), axis=0)),
                              index=dates, columns=list("ABCDE"))
        benchmarks = pd.DataFrame(100 * np.exp(np.cumsum(market + rng.normal(0, .001, (len(dates), 3)), axis=0)),
                                  index=dates, columns=["SPY", "EFA", "EEM"])
        session = dates[-2]
        observed = rank_as_of(prices, benchmarks, session)
        changed = prices.copy()
        changed.iloc[-1] *= 100
        pd.testing.assert_frame_equal(observed, rank_as_of(changed, benchmarks, session))
        history = prices.loc[:session]
        raw_blend = ((history.shift(21).iloc[-1] / history.shift(252).iloc[-1] - 1) +
                     (history.shift(21).iloc[-1] / history.shift(126).iloc[-1] - 1)) / 2
        expected_momentum = raw_blend.rank(pct=True).reindex(observed.index)
        np.testing.assert_allclose(observed["momentum_percentile"], expected_momentum)
        np.testing.assert_allclose(observed["score"], (expected_momentum + observed["huber_t"].rank(pct=True)) / 2)
        self.assertEqual(observed["rank"].tolist(), list(range(1, 6)))

    def test_fx_division_and_minor_units_use_same_session_rate(self):
        dates = pd.DatetimeIndex(["2026-11-27", "2026-11-30"])
         # The shared producer already converts GBp to GBP; scale is provenance.
        frame = pd.DataFrame({"adj_close": [80.0, 90.0], "raw_close": [81.0, 91.5],
                              "quote_unit_scale": [.01, .01]}, index=dates)
        eur = to_eur(frame, pd.Series([.8, .9], index=dates), dates[-1], "TEST.L")
        np.testing.assert_allclose(eur, [100, 100])
        with self.assertRaisesRegex(preflight.PreflightError, "missing verified close or FX"):
            to_eur(frame, pd.Series([.8], index=dates[:1]), dates[-1], "TEST.L")

    def test_frame_observed_after_acquisition_is_rejected(self):
        buffer = io.BytesIO()
        frame = {"index": ["2026-11-30T00:00:00"], "columns": ["adj_close", "raw_close", "observed_at_utc",
                 "quote_currency", "quote_unit_scale"], "rows": [[101, 100, "2026-12-01T11:46:20Z", "USD", 1]]}
        with ZipFile(buffer, "w") as archive:
            archive.writestr("frames/0.json", json.dumps(frame))
        with ZipFile(buffer) as archive:
            cutoff = datetime(2026, 12, 1, 11, 46, 12, tzinfo=timezone.utc)
            with self.assertRaisesRegex(preflight.PreflightError, "observed after input acquisition"):
                read_price_frame(archive, 0, "SPY", pd.Timestamp("2026-11-30"), cutoff)

    def test_shared_adapter_reproduces_eur_ranking_on_synthetic_prices(self):
        rng = np.random.default_rng(99)
        dates = pd.bdate_range("2025-01-02", periods=275)
        last_day = dates[-1].date().isoformat()
        observed_at = datetime.fromisoformat(dates[-1].isoformat() + "+00:00")
        series = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(.0002, .01, (len(dates), 5)), axis=0)),
                              index=dates, columns=["AAA", "BBB", "SPY", "EFA", "EEM"])
        rates = {"USD":1.1, "GBP":.8}
        inputs = {symbol:(series[symbol], "USD", 1.0) for symbol in ("SPY", "EFA", "EEM")}
        inputs.update({"AAA":(series["AAA"], "EUR", 1.0), "BBB":(series["BBB"], "GBP", .01)})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status_path, bundle = root / "status.json", root / "latest.zip"
            status_path.write_text(json.dumps({
                "universe_transition_audit":{"active_symbols":["BBB", "AAA"]},
                "local_eod_quote_audit":{"expected_session_by_symbol":dict.fromkeys(inputs, last_day)},
                "fx_audit":{"fx_quote_sessions":dict.fromkeys(rates, last_day), "fx_rates":rates},
            }))
            frame_symbols = [*inputs, "EURUSD=X", "EURGBP=X"]
            with ZipFile(bundle, "w") as archive:
                archive.writestr("manifest.json", json.dumps({"frame_symbols":frame_symbols}))
                for i, symbol in enumerate(frame_symbols):
                    if symbol in inputs:
                        closes, currency, scale = inputs[symbol]
                        native = closes.to_numpy() * rates.get(currency, 1.0) / scale
                    else:
                        currency, scale = symbol[3:6], 1.0
                        native = np.full(len(dates), rates[currency])
                    archive.writestr(f"frames/{i}.json", json.dumps({
                        "index":dates.strftime("%Y-%m-%d").tolist(),
                        "columns":["adj_close", "raw_close", "observed_at_utc", "quote_currency", "quote_unit_scale"],
                        "rows":[[price, price, observed_at.isoformat(), currency, scale] for price in native],
                    }))
            actual = rank_shared(status_path, bundle, dates[-1].date(), observed_at)
        expected = rank_as_of(series[["AAA", "BBB"]], series[["SPY", "EFA", "EEM"]], dates[-1])
        pd.testing.assert_frame_equal(actual, expected)


if __name__ == "__main__":
    unittest.main()
