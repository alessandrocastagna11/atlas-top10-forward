# PAC macro input archive (read-only)

The durable source lives on branch `atlas-etf-pac-paper` in
`atlas_etf_pac/live_cache/macro_pit/`. The existing PAC workflow persists
content-addressed series objects and timestamped manifests in Git. Original
monthly rules, portfolio and order execution are unchanged.

Each manifest distinguishes online checked merged history from cache-only
data, identifies each series' latest month, records the actual capture
timestamp and SHA-256 reference. Historical publication dates are unknown;
a snapshot captured today must never be treated as available in the past.
The archive is prospective input provenance, not retroactively certified PIT.

Import into the existing SQLite DataHub:

    python -m atlas_datahub --db atlas.db import-pac-macro-archive --archive /path/to/atlas_etf_pac/live_cache/macro_pit --as-of 2026-12-07T00:00:00+00:00

Cached observations are retained but are not returned by Store.lookup as
HEALTHY. Imports are content-addressed and idempotent. Snapshot availability
is the actual capture time (not market close). No execution is enabled.

## Diagnostic proxy qualification, 6 December 2026

Original monthly six-portfolio breadth vs six ETF month-end adjusted closes
over 3 months: 195/201 concordant flags, 2 false negatives and 4 false positives
(2010-01 to 2026-09). Treasury 1-month daily yields averaged by month against
original RF, using common 120-month rate history: 144/177 concordant flags,
8 false negatives and 25 false positives (2012-01 to 2026-09). These are
current-vintage comparisons, not PIT certification or full strategy backtests.
Neither proxy is authorized to replace original inputs.
