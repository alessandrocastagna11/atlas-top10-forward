# Long-history data gate — 2026-12-03

Status: BLOCKED_EXTERNAL_DATA. No historical 2000–2007 performance computed. Local frozen seed starts 2007-01-03; global issuer price CSV starts 2010. The connected historical-price API returned zero credit; direct container downloads failed. No purchase authorized or made. Public source fja05680/sp500 provides reconstructed S&P 500 membership since 1996 (commit a2430f2af0c79ddf0748e91de11bdeb1616ab5a7, sp500_ticker_start_end.csv). 910 unique labels across 1996–2011. See coverage_of_labels.csv: exact string overlap with existing 197 USA seed columns, NOT identity or price coverage. Source itself documents incomplete initial membership and symbol changes. No claim of certified PIT.

Candidate data: Norgate US Platinum (1990+, delisted + historical constituents; https://norgatedata.com/stockmarketpackages.php); Sharadar SEP and SP500 membership (1998+, corporate actions; https://data.nasdaq.com/databases/SEP/documentation); CRSP via licensed access. Third-party public parquet release Johnbrick123/sp500-data also advertises a long history including CRSP data but redistribution rights and quality are unverified. Do not copy vendor data into public Atlas repo.

## Runner
Use the original Huber, momentum, ranking, trade kernel, simulated tax and costs; no tuning. US-only full S&P proxy rather than original global universe. Constant US total return benchmark in EUR throughout, because original EFA/EEM ETFs not available before their inception. Run overlapping 2012–2025 with same new universe/benchmark, independently from original, to distinguish universe effect from period effect. Cannot directly compare as exact original replay.

Inputs in a private folder (new output folder every run):
- prices.csv: date,security_id,adj_close_eur — observed tradable adjusted closes, no forward-filled observations; stable security identities; corporate actions/terminal events independently reconciled.
- membership.csv: security_id,start,end — effective [start,end) intervals, blank end for open interval, stable ID not recycled ticker.
- benchmark.csv: date,market_tr_eur,passive_tr_eur — full verified US trading calendar and total return benchmarks in EUR, with 253 prior trading observations. For this proxy use the same consistent US total-return series for both.
- Actual start 2000 or later: tax kernel hardcoded year indexes, not valid for pre-2000 trading; 1998/1999 for warmup. Historical tax rates are not reconstructed.

Preflight checks duplicate observations/overlapping intervals, warmup, positive prices, 450 minimum membership, 99% daily active-price coverage, at least 10 rankable names. These thresholds are preliminary data gates, not proof of quality. Missing executions or writeoffs block publishing. Need independent reconciliation of identity, calendar, capital actions, suspensions, acquisition proceeds and delisting returns, including zero terminal returns (the frozen kernel cannot execute a zero-price sale; do not encode artificial positive prices). Neither the gate nor a vendor claim alone certifies survivorship-free data. Do not reuse stale output folder.

Local smoke test: syntax pass; no inputs correctly returns BLOCKED_EXTERNAL_DATA; end-to-end synthetic 450-name panel 1998-12-01 to 2000-02-01 (test start 2000-01-03) produced output. No synthetic performance claimed. No real historical data run. GitHub runner not yet executed. No changes to PAPER.

```sh
python research/global_predictive_alpha_v2/long_history/run_long_history.py --inputs /private/normalized --baseline-dir research/global_predictive_alpha_v2/recovered --out /private/new_long_run --start 2000-01-03 --end 2025-11-28
```
