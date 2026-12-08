# Atlas DataHub V3 — selective multisource recovery (SHADOW)

Base: ad6cd6a79f31632bdc8cb9576fe75dfbe198ab85 (active independent quarantine implementation). No production route, portfolio, engine, source strategy or account is changed.

## Implemented
- Selective full-history recovery interface; valid primary inputs are preserved without querying other providers. A missing input may use only complete and qualified candidate histories with an accepted canonical prefix.
- Required exact listing, calendar, completed session, causal observation cutoff, all five canonical numeric fields, source and corporate action evidence, no history gaps, strict prefix comparison and independent cross-provider agreement. A historical revision (including legitimate corporate actions) is a separate review, not silently patched. Two independent price AND corporate action source families required; the two Yahoo hosts are one family. A disagreement quarantines the instrument.
- Per-instrument attempt cap; existing router Budget already contains rate/circuit controls for raw diagnostics. A global distributed rate budget, durable private canonical database deployment and scheduled V3 ingestion remain future integration, not completed by this branch.
- Append-only SQLite receipts with content hashes. Storing price histories is disabled unless private storage rights are explicitly qualified. CI does not retain vendor prices or credentials. No provider qualification is granted by a successful diagnostic; no commercial license assumed.
- Tests of missing source, wrong listing, source independence, stale/future data, incomplete history, revision, disagreement, budget, no calls on healthy primary, batch isolation, and storage rights.
- Actual read-only drill using current verified snapshot: Massive vs Alpaca raw EOD for a small US sample, Alpaca full split and split+dividend adjusted history for IBM/SPY, Massive dividend cross-check, limited InsightSentry international sample. Only counts, statuses, hashes, error categories. US sample is not universe-wide; international crosswalks are not certified. Full-history candidate interface is not yet wired to actual alternative-provider adapters; probes do not create production-ready candidate certificates.

## Acceptance before any promotion
1. Establish license/retention rights for each provider, plan and exchange.
2. Certify per-listing identity and calendar, exact historical price/volume/dividend semantics and full independent corporate-action provenance. Obtain >=300 sessions; qualify all required calibration windows and special events, including delistings and spin-offs. Do not equate return concordance or raw close agreement with exact model parity.
3. Build real full-history provider adapters and persist only licensed data in a controlled private store. Add distributed request quotas and circuit breaker across runs, FX/macro-specific equivalence rules, revision quarantine/requalification.
4. Replay all seven unchanged engines against the canonical benchmark, compare ranking, orders, tax/NAV, test outage, holiday and late publication; prove no retroactive fill. Observe at least 30 prospectively valid sessions before considering promotion. Maintain existing PAPER and SHADOW routes.
5. Formal approval, pinned version and reversible cutover only after evidence; no real broker actions.

Provider references: https://docs.alpaca.markets/us/reference/stockbars ; https://docs.alpaca.markets/us/reference/corporateactions-1 ; https://massive.com/knowledge-base/article/is-massives-stock-data-adjusted-for-splits-or-dividends ; https://eodhd.com/financial-apis/api-for-historical-data-and-volumes .
