# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-29T03:25:24.389226+00:00
Seduta target: 2026-12-28
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — dati comuni ancora da verificare per il 2026-12-28
- confidence70 · ATTENDI — dati comuni ancora da verificare per il 2026-12-28
- ensemble40 · ATTENDI — dati comuni ancora da verificare per il 2026-12-28
- etf_pac · 2026-12-29 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — dati comuni ancora da verificare per il 2026-12-28
- robust · ATTENDI — dati comuni ancora da verificare per il 2026-12-28
- top5_mom10 · ATTENDI — dati comuni ancora da verificare per il 2026-12-28

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-11 | 9915.45 | 8.75 | 10 | 10 |
| confidence70 | 2026-12-24 | 10006.94 | 10006.94 | 0 | 0 |
| ensemble40 | 2026-12-24 | 10006.94 | 10006.94 | 0 | 0 |
| etf_pac | 2026-12-28 | 1272.61 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-24 | 10006.94 | 10006.94 | 0 | 0 |
| robust | 2026-12-24 | 10006.94 | 10006.94 | 0 | 0 |
| top5_mom10 | 2026-12-24 | 10006.94 | 10006.94 | 0 | 0 |

## Supervisione GitHub

Stato DEGRADED · 1/7 alla seduta dovuta · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-28 | LIVE_PAPER · stima del 2026-12-10 | MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |
| confidence70 | 2026-12-28 | RECONSTRUCTED_PAPER | MISSING_UNVERIFIABLE 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |
| ensemble40 | 2026-12-28 | RECONSTRUCTED_PAPER | MISSING_UNVERIFIABLE 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |
| etf_pac | 2026-12-28 | RECONSTRUCTED_PAPER | — | — |
| hybrid_v66 | 2026-12-28 | RECONSTRUCTED_PAPER | MISSING_UNVERIFIABLE 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |
| robust | 2026-12-28 | RECONSTRUCTED_PAPER | MISSING_UNVERIFIABLE 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |
| top5_mom10 | 2026-12-28 | RECONSTRUCTED_PAPER | MISSING_UNVERIFIABLE 2026-12-28 | WAITING_CURRENT_SHARED_INPUT 2026-12-28 |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360985048) | 0 | 0 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360985113) | 0 | 0 |
| eod-recovery | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52440723558) | 0 | 0 |
| equity-synchronized-cycle | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52363926924) | 0 | 2 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52440591276) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52434172710) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52432745691) | 0 | 0 |
| pac-native-exact | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52434324019) | 0 | 0 |
| v4-exact-forward | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52410854088) | 0 | 7 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- confidence70 WAITING_CURRENT_SHARED_INPUT 2026-12-28
- hybrid_v66 WAITING_CURRENT_SHARED_INPUT 2026-12-28
- ensemble40 WAITING_CURRENT_SHARED_INPUT 2026-12-28
- robust WAITING_CURRENT_SHARED_INPUT 2026-12-28
- alpha_v2 WAITING_CURRENT_SHARED_INPUT 2026-12-28
- top5_mom10 WAITING_CURRENT_SHARED_INPUT 2026-12-28
- v4-exact-forward failure
- equity-synchronized-cycle failure
- eod-recovery failure
- PRODUCER_NOT_READY
- QUARANTINE_NOT_ALIGNED
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_PRICE_COVERAGE_BELOW_95_PERCENT", "requested_session": "2026-12-24", "status": "DEFERRED_ENGINE_ONLY"}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "released": true, "session": "2026-12-24", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"MATCH": 436}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-28T18:45:33.153771+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 422, "requested": 422}, "reference_session": "2026-12-24", "same_vendor": true, "session": "2026-12-24", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-29T03:24:39.511849+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 86, "INDICATIVE_POST_CLOSE_PENDING_EOD": 68, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 539, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 75}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 23746.441174, "symbols_requested": 770}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **quarantine**: {"checked_at_utc": "2026-12-28T18:45:41.689343+00:00", "coverage": 436, "reference_sha256": "d275bcb5d28d4505f11c25310970bce2497f45fe85023de537be4ceed1a70aa1", "required": 436, "session": "2026-12-24", "symbols": []}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": null, "last_verified_shared_input": {"bytes": 14327199, "decision_session": "2026-12-24", "frame_count": 436, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-28T18:38:30.594804+00:00", "roster_recorded_date": "2026-12-24", "roster_sha256": "57d32676d125206c4bcab6c51f30c478d3bfc6693a7e5a3621da965c43d730f3", "schema": 1, "sha256": "d275bcb5d28d4505f11c25310970bce2497f45fe85023de537be4ceed1a70aa1"}, "requested_session": "2026-12-28", "sector_metadata_carry_audit": null, "shared_input": null, "shared_input_status": "WAITING_FOR_VERIFIED_INPUT", "signal_engine_error": "Required market/FX data unavailable; no fake substitute: [('1120.SR', 'Yahoo adjusted chart unavailable: 1120.SR: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-27; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('1180.SR', 'Yahoo adjusted chart unavailable: 1180.SR: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-27; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BBVA.MC', 'Yahoo adjusted chart unavailable: BBVA.MC: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BN.PA', 'Yahoo adjusted chart unavailable: BN.PA: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BNP.PA', 'Yahoo adjusted chart unavailable: BNP.PA: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('CABK.MC', 'Yahoo adjusted chart unavailable: CABK.MC: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('CS.PA', 'Yahoo adjusted chart unavailable: CS.PA: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('DANSKE.CO', 'Yahoo adjusted chart unavailable: DANSKE.CO: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-23; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('DG.PA', 'Yahoo adjusted chart unavailable: DG.PA: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-24; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('DSV.CO', 'Yahoo adjusted chart unavailable: DSV.CO: STALE_REQUIRED_LOCAL_EOD expected=2026-12-28 observed=2026-12-23; recovery rejected: ValueError: RECOVERY_NOT_CURRENT')]", "signal_engine_status": "FAILED", "stale_adjusted_symbols": ["1120.SR", "1180.SR", "BBVA.MC", "BN.PA", "BNP.PA", "CABK.MC", "CS.PA", "DANSKE.CO", "DG.PA", "DSV.CO", "EL.PA", "ENEL.MI", "ENGI.PA", "ENI.MI", "EQNR.OL", "FER.MC", "GALD.SW", "GLE.PA", "GMAB.CO", "HO.PA", "IBE.MC", "ISP.MI", "KNEBV.HE", "LONN.SW", "LR.PA", "NDA-FI.HE", "NESN.SW", "NOKIA.HE", "NOVN.SW", "NOVO-B.CO", "ORA.PA", "PRY.MI", "RACE.MI", "REP.MC", "ROP.SW", "SAF.PA", "SAN.MC", "SAN.PA", "SCMN.SW", "SGO.PA", "SLHN.SW", "SU.PA", "TTE.PA", "UCG.MI"]}
- **pac_shadow**: {"archived_orders": 2, "authoritative": false, "cash_eur": 625.0, "cash_interest_policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT", "full_independent_parity": false, "historical_cash_rate_policy_differs": true, "historical_parity_on_matched_inputs": true, "independent_source": false, "live_full_parity_certified": false, "macro_sources": {"aaa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "baa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "gs10": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "rf_annualized": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}, "six": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}}, "mode": "INDEPENDENT_EXACT_PAC_SHADOW", "nav_delta_eur": 0.0, "nav_eur": 1272.6140775546125, "new_orders": 0, "next_plan_blocker": null, "next_plan_status": "EXISTING_SEALED_PLAN", "pac_reset": false, "policy": "PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING", "primary_nav_eur": 1272.6140775546125, "primary_session": "2026-12-28", "proof_published_at_utc": "2026-12-28T18:41:27+00:00", "proof_status": "PUBLISHED_VERIFIED", "provenance": "RECONSTRUCTED_PAPER", "raw_storage": "EPHEMERAL", "real_broker_orders": 0, "rf": {"annualized_rate": 0.0, "daily_rate": 0.0, "month": null, "policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT"}, "session": "2026-12-28", "shared_vendor": true, "source_history": {"bond": {"last_session": "2026-12-28", "observed_at_utc": "2026-12-29T02:37:03.543856+00:00", "provider": "YAHOO_QUERY1", "rows": 4108, "source_sha256": "7859955179057b1d21c0a370ecd267ab9f537d1fbba5b83c81e3e2b0bd581d83"}, "equity": {"last_session": "2026-12-28", "observed_at_utc": "2026-12-29T02:37:03.005796+00:00", "provider": "YAHOO_QUERY1", "rows": 4308, "source_sha256": "714e6b4afd3986ef0d7de75b2bb7783d96f32ec329200dbb7c957519f60e9add"}}, "state_sha256": "912acc301fd56b88e9d035eb33e9ddfd41f56525dd7340cd14feeafea857f084", "status": "EXACT_ACCOUNTING_PAPER_SHADOW_READY", "verified_nav_points": 14, "verified_restoration": {"fields": ["equity", "bond"], "session": "2026-12-18", "sha256": "fa23663ee98d9f25942298acb7f90bc3aa3af019783c86c4ce829d9b3deb0a31"}}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
