# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-31T00:37:02.387828+00:00
Seduta target: 2026-12-30
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — segnale non verificato · prezzi locali 300/300, negoziabili 299 · 1 strumenti sospesi
- confidence70 · ATTENDI — segnale non verificato
- ensemble40 · ATTENDI — segnale non verificato
- etf_pac · 2027-01-04 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato
- robust · ATTENDI — segnale non verificato
- top5_mom10 · ATTENDI — segnale non verificato

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-30 | 10192.63 | 7.79 | 10 | 10 |
| confidence70 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| ensemble40 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| etf_pac | 2026-12-30 | 1277.78 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| robust | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| top5_mom10 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |

Alpha FLEX · decisione 2026-12-29 · quotazioni 2026-12-29 · registro 2026-12-30 · FLEX_DECISION_OR_QUOTES_NOT_CURRENT

## Supervisione GitHub

Stato DEGRADED · 1/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-30 | LIVE_PAPER · stima del 2026-12-29 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | FLEX_DECISION_OR_QUOTES_NOT_CURRENT |
| confidence70 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| ensemble40 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| etf_pac | 2026-12-30 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| robust | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| top5_mom10 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52771865605) | 0 | 2 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52768479674) | 0 | 2 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52870676585) | 0 | 0 |
| equity-synchronized-cycle | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52776238441) | 0 | 2 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52844766049) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52870676589) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52870523822) | 0 | 0 |
| pac-native-exact | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52772310055) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52752811595) | 1 | 3 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- confidence70 LAGGING
- top5_mom10 LAGGING
- ensemble40 LAGGING
- hybrid_v66 LAGGING
- robust LAGGING
- alpha_v2 FLEX_DECISION_OR_QUOTES_NOT_CURRENT
- PRODUCER_NOT_READY
- QUARANTINE_NOT_ALIGNED
- QUARANTINED 3
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-30", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-29", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-29", "frozen_symbols": {}, "last_verified_shared_input": {"bytes": 14523300, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T12:50:19.847335+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "ac952514836d1c750947750477406f7c82e136fde931307e696eabbda65b6294"}, "requested_session": "2026-12-29", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14523300, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T12:50:19.847335+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "ac952514836d1c750947750477406f7c82e136fde931307e696eabbda65b6294"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **datahub**: {"comparison_counts": {"MATCH": 440}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-30T14:20:27.783534+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 428, "requested": 428}, "reference_session": "2026-12-29", "same_vendor": true, "session": "2026-12-29", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-30T21:36:08.506823+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 17, "INDICATIVE_POST_CLOSE_PENDING_EOD": 20, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 734, "PENDING_PROVIDER_ERROR": 2}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 22267.139739, "symbols_requested": 773}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"archived_orders": 2, "authoritative": false, "cash_eur": 625.0, "cash_interest_policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT", "full_independent_parity": false, "historical_cash_rate_policy_differs": true, "historical_parity_on_matched_inputs": true, "independent_source": false, "live_full_parity_certified": false, "macro_sources": {"aaa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "baa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "gs10": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "rf_annualized": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}, "six": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}}, "mode": "INDEPENDENT_EXACT_PAC_SHADOW", "nav_delta_eur": 0.0, "nav_eur": 1277.78294337696, "new_orders": 0, "next_plan_blocker": null, "next_plan_status": "SEALED_AWAITING_GIT_PUBLICATION", "pac_reset": false, "policy": "PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING", "primary_nav_eur": 1277.78294337696, "primary_session": "2026-12-30", "proof_published_at_utc": "2026-12-30T14:41:30+00:00", "proof_status": "PUBLISHED_VERIFIED", "raw_storage": "EPHEMERAL", "real_broker_orders": 0, "rf": {"annualized_rate": 0.0, "daily_rate": 0.0, "month": null, "policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT"}, "session": "2026-12-30", "shared_vendor": true, "source_history": {"bond": {"last_session": "2026-12-29", "observed_at_utc": "2026-12-30T14:41:28.649689+00:00", "provider": "YAHOO_QUERY1", "rows": 4109, "source_sha256": "31e645523c84ab805fafad7b259feafb2cb359dce26101a873977a99d38a0192"}, "equity": {"last_session": "2026-12-30", "observed_at_utc": "2026-12-30T14:41:28.131053+00:00", "provider": "YAHOO_QUERY1", "rows": 4310, "source_sha256": "86c88b1068f9a696bbd8d6deda92c05b7d54fa9ffbecba3119b7da30ba7e152b"}}, "state_sha256": "50808e96ed97f36e60562c8b3d2e71b25346c4291bb2a85aee0e5d46e802974a", "status": "EXACT_ACCOUNTING_PAPER_SHADOW_READY", "verified_nav_points": 16, "verified_restoration": {"pairs": [{"fields": ["equity", "bond"], "session": "2026-12-18", "sha256": "fa23663ee98d9f25942298acb7f90bc3aa3af019783c86c4ce829d9b3deb0a31"}, {"fields": [], "session": "2026-12-30", "sha256": "2b0ef433d71cc8daef6e72f3f079c8e6a1323aca33907c2a6dd144f3a8c7e635"}], "source": "SEALED_HISTORY"}}
- **quarantine**: {"checked_at_utc": "2026-12-30T14:39:59.575383+00:00", "coverage": 440, "reference_sha256": "ac952514836d1c750947750477406f7c82e136fde931307e696eabbda65b6294", "required": 440, "session": "2026-12-29", "symbols": ["9618.HK", "CPG.L", "VOD.L"]}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
