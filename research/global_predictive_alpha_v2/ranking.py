"""Signal-only replay of the recovered free strategy on EUR closing prices."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .preflight import require
from .recovered.prepare import robust_panel
from .recovered.replay_v2 import pct


BENCHMARK = {"SPY": 0.6, "EFA": 0.3, "EEM": 0.1}


def rank_as_of(prices: pd.DataFrame, benchmarks: pd.DataFrame, session: pd.Timestamp) -> pd.DataFrame:
    """Rank the supplied active symbols. Both panels contain adjusted EUR closes.

    The caller supplies the US decision calendar and the active universe for
    the requested session. The function only uses rows up to that session.
    """
    for label, frame in (("Stock", prices), ("Benchmark", benchmarks)):
        require(isinstance(frame.index, pd.DatetimeIndex) and frame.index.tz is None and
                frame.index.is_unique and frame.index.is_monotonic_increasing,
                f"{label} panel must use sorted, unique session dates")
        require(frame.columns.is_unique, f"{label} panel contains duplicate symbols")
    require(session in prices.index and session in benchmarks.index, "The decision session is missing")
    require(set(BENCHMARK).issubset(benchmarks.columns), "SPY, EFA and EEM benchmark closes are required")

    prices = prices.loc[:session].astype(float)
    benchmarks = benchmarks.loc[:session, list(BENCHMARK)].reindex(prices.index).astype(float)
    require(len(prices) >= 253, "At least 253 US sessions are required")
    require(np.isfinite(benchmarks.iloc[-1]).all() and (benchmarks.iloc[-1] > 0).all(),
            "A benchmark close is missing at the decision session")
    benchmarks = benchmarks.where(np.isfinite(benchmarks) & benchmarks.gt(0))
    returns = benchmarks.pct_change(fill_method=None)
    world = (1 + returns.mul(pd.Series(BENCHMARK)).sum(axis=1, min_count=3).fillna(0)).cumprod()
    world[benchmarks.isna().any(axis=1)] = np.nan

    prices = prices.where(np.isfinite(prices) & prices.gt(0)).ffill(limit=5)
    momentum12 = prices.shift(21).iloc[-1] / prices.shift(252).iloc[-1] - 1
    momentum6 = prices.shift(21).iloc[-1] / prices.shift(126).iloc[-1] - 1
    blended = (momentum12 + momentum6) / 2
    # The recovered Huber kernel estimates only the end row when the mask is off
    # on preceding rows. All 252 returns for this regression are still present.
    active = np.zeros(prices.shape, dtype=bool)
    active[-1] = True
    stock_returns = np.diff(np.log(prices.to_numpy()), axis=0, prepend=np.nan)
    market_returns = np.diff(np.log(world.to_numpy()), prepend=np.nan)
    huber, _ = robust_panel(stock_returns, market_returns, active)
    huber_t = huber[-1]
    row_mask = active[-1:]
    huber_percentile = pct(huber_t[np.newaxis, :], row_mask)[0]
    momentum_percentile = pct(blended.to_numpy()[np.newaxis, :], row_mask)[0]
    score = 0.5 * huber_percentile + 0.5 * momentum_percentile
    result = pd.DataFrame({
        "momentum_12_1": momentum12, "momentum_6_1": momentum6, "momentum_blend": blended,
        "huber_t": huber_t, "momentum_percentile": momentum_percentile,
        "huber_percentile": huber_percentile, "score": score,
    })
    result["rank"] = result["score"].rank(ascending=False, method="first").astype("Int64")
    return result.sort_values("rank", kind="stable")
