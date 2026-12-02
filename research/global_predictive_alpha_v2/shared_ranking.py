"""Translate an approved, read-only Atlas bundle into EUR signal panels."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .preflight import read_document, require, timestamp
from .ranking import rank_as_of
from .research_inputs import BENCHMARK, ResearchInputs


def read_price_frame(archive: ZipFile, frame_number: int, symbol: str, as_of: pd.Timestamp, observed_at: datetime):
    payload = json.loads(archive.read(f"frames/{frame_number}.json"))
    return parse_price_frame(payload, symbol, as_of, observed_at)


def parse_price_frame(payload: dict, symbol: str, as_of: pd.Timestamp, observed_at: datetime) -> pd.DataFrame:
    dates = pd.DatetimeIndex(payload["index"])
    require(len(dates) > 0 and not dates.hasnans and dates.tz is None and dates.is_unique and
            dates.is_monotonic_increasing and dates.equals(dates.normalize()) and dates[-1] <= as_of,
            f"{symbol}: invalid or future session dates")
    frame = pd.DataFrame(payload["rows"], index=dates, columns=payload["columns"])
    fields = {"adj_close", "raw_close", "observed_at_utc", "quote_currency", "quote_unit_scale"}
    require(frame.columns.is_unique and set(frame.columns) >= fields, f"{symbol}: incomplete price provenance")
    for value in frame["observed_at_utc"].unique():
        require(timestamp(value, f"{symbol} observation") <= observed_at, f"{symbol}: price observed after input acquisition")
    return frame


def to_eur(frame: pd.DataFrame, per_euro: pd.Series | None, expected_day: pd.Timestamp, symbol: str) -> pd.Series:
    scale = frame["quote_unit_scale"].astype(float)
    require(np.isfinite(scale).all() and scale.gt(0).all(), f"{symbol}: invalid currency unit scale")
    adjusted = frame["adj_close"].astype(float)
    native = (adjusted * scale).where(np.isfinite(adjusted) & adjusted.gt(0))
    eur = native if per_euro is None else native.div(per_euro)
    raw = frame["raw_close"].get(expected_day)
    value = eur.get(expected_day)
    require(raw is not None and np.isfinite(raw) and raw > 0 and value is not None and np.isfinite(value) and value > 0,
            f"{symbol}: missing verified close or FX on {expected_day.date()}")
    return eur


def rank_shared(status_path: Path, bundle: Path, session: date, observed_at: datetime,
                evidence: ResearchInputs | None = None, nse_confirmed: list[str] | None = None) -> pd.DataFrame:
    """Rank the expanded roster after the archive, calendar and benchmark checks."""
    status, _ = read_document(status_path)
    roster = sorted(status["universe_transition_audit"]["active_symbols"])
    expected = {**status["local_eod_quote_audit"]["expected_session_by_symbol"],
                **dict.fromkeys(nse_confirmed or [], session.isoformat())}
    fx_audit = status["fx_audit"]
    as_of = pd.Timestamp(session)
    with ZipFile(bundle) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        numbers = {symbol: i for i, symbol in enumerate(manifest["frame_symbols"])}
        fx_cache: dict[str, pd.Series] = {}

        def eur_close(symbol: str) -> pd.Series:
            if symbol in numbers:
                frame = read_price_frame(archive, numbers[symbol], symbol, as_of, observed_at)
                expected_day = pd.Timestamp(expected[symbol])
            else:
                require(evidence is not None and symbol in evidence.benchmarks, f"{symbol}: missing closing prices")
                captured = timestamp(evidence.sources[symbol]["observed_at_utc"], f"{symbol} observation")
                frame = parse_price_frame(evidence.benchmarks[symbol], symbol, as_of, captured)
                expected_day = as_of
            currencies = frame["quote_currency"].unique().tolist()
            require(len(currencies) == 1 and isinstance(currencies[0], str) and len(currencies[0]) == 3 and
                    currencies[0].isalpha() and currencies[0].isupper(), f"{symbol}: missing or variable quote currency")
            currency = currencies[0]
            if currency != "EUR" and currency not in fx_cache:
                pair = f"EUR{currency}=X"
                require(pair in numbers, f"{symbol}: missing shared FX pair {pair}")
                fx = read_price_frame(archive, numbers[pair], pair, as_of, observed_at)
                require(fx["quote_currency"].eq(currency).all() and fx["quote_unit_scale"].eq(1).all(),
                        f"{pair}: invalid denomination")
                rates = fx["adj_close"].astype(float)
                rates = rates.where(np.isfinite(rates) & rates.gt(0))
                day = pd.Timestamp(fx_audit["fx_quote_sessions"][currency])
                observed_rate = rates.get(day)
                require(day == as_of and observed_rate is not None and
                        np.isclose(observed_rate, fx_audit["fx_rates"][currency], rtol=1e-8, atol=1e-10),
                        f"{pair}: rate differs from the FX audit or session")
                fx_cache[currency] = rates
            return to_eur(frame, fx_cache.get(currency), expected_day, symbol)

        benchmarks = pd.DataFrame({symbol: eur_close(symbol) for symbol in BENCHMARK})
        calendar = benchmarks["SPY"].dropna().index
        prices = pd.DataFrame({symbol: eur_close(symbol).reindex(calendar) for symbol in roster})
    return rank_as_of(prices, benchmarks.reindex(calendar), as_of)
