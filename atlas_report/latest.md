# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-30T10:56:07.638964+00:00
Seduta target: 2026-12-29
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · Nessun ordine · posizioni invariate · prezzi locali 300/300, negoziabili 299 · 1 strumenti sospesi
- confidence70 · Nessun ordine · in liquidità · prossima valutazione settimanale 2026-12-31
- ensemble40 · Nessun ordine · in liquidità · prossima valutazione settimanale 2026-12-31
- etf_pac · 2026-12-30 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · Nessun ordine · in liquidità · prossima valutazione settimanale 2026-12-31
- robust · Nessun ordine · in liquidità · prossima valutazione settimanale 2026-12-31
- top5_mom10 · Nessun ordine · in liquidità · prossima valutazione settimanale 2026-12-31

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-30 | 10192.63 | 7.79 | 10 | 10 |
| confidence70 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| ensemble40 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| etf_pac | 2026-12-29 | 1274.24 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| robust | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| top5_mom10 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |

Alpha FLEX · decisione 2026-12-29 · quotazioni 2026-12-29 · registro 2026-12-30 · FRESH_ALPHA_FLEX_PAPER_ESTIMATE

## Supervisione GitHub

Stato DEGRADED · 7/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-29 | LIVE_PAPER · stima del 2026-12-29 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | — |
| confidence70 | 2026-12-29 | LIVE_PAPER | — | — |
| ensemble40 | 2026-12-29 | LIVE_PAPER | — | — |
| etf_pac | 2026-12-29 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-29 | LIVE_PAPER | — | — |
| robust | 2026-12-29 | LIVE_PAPER | — | — |
| top5_mom10 | 2026-12-29 | LIVE_PAPER | — | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721839776) | 0 | 2 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721834015) | 0 | 2 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721959045) | 0 | 0 |
| equity-synchronized-cycle | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52734609270) | 0 | 2 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52702046891) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52734891057) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721775241) | 0 | 0 |
| pac-native-exact | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721775177) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52720617281) | 0 | 2 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- QUARANTINED 1

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-30", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-29", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **quarantine**: {"checked_at_utc": "2026-12-30T09:33:37.373484+00:00", "coverage": 440, "reference_sha256": "969ad6e509a1fce95663646f5f1b33eafd2360c0d8f4f1645f45cfb83b066526", "required": 440, "session": "2026-12-29", "symbols": ["CPG.L"]}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"archived_orders": 2, "authoritative": false, "cash_eur": 625.0, "cash_interest_policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT", "full_independent_parity": false, "historical_cash_rate_policy_differs": true, "historical_parity_on_matched_inputs": true, "independent_source": false, "live_full_parity_certified": false, "macro_sources": {"aaa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "baa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "gs10": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "rf_annualized": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}, "six": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}}, "mode": "INDEPENDENT_EXACT_PAC_SHADOW", "nav_delta_eur": 0.0, "nav_eur": 1274.2439588593065, "new_orders": 0, "next_plan_blocker": null, "next_plan_status": "SEALED_AWAITING_GIT_PUBLICATION", "pac_reset": false, "policy": "PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING", "primary_nav_eur": 1274.2439588593065, "primary_session": "2026-12-29", "proof_published_at_utc": "2026-12-30T09:32:06+00:00", "proof_status": "PUBLISHED_VERIFIED", "raw_storage": "EPHEMERAL", "real_broker_orders": 0, "rf": {"annualized_rate": 0.0, "daily_rate": 0.0, "month": null, "policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT"}, "session": "2026-12-29", "shared_vendor": true, "source_history": {"bond": {"last_session": "2026-12-28", "missing_tail": "2026-12-29", "observed_at_utc": "2026-12-30T09:32:04.088759+00:00", "provider": "YAHOO_QUERY2", "rows": 4108, "source_sha256": "9f0c6dda2ef226c88aa23dd513d583ed3c3b2b5948394b2105da69d03d0df050"}, "equity": {"last_session": "2026-12-28", "missing_tail": "2026-12-29", "observed_at_utc": "2026-12-30T09:32:03.392479+00:00", "provider": "YAHOO_QUERY2", "rows": 4308, "source_sha256": "c0376a5c9d0f9babdf2c0e853253755f0e07d014e6998b9b777971e23cd5ac9a"}}, "state_sha256": "6101232c712c1a5019b64e5b736286d3b3336deed04f45e43bac7ebfb62fd084", "status": "EXACT_ACCOUNTING_PAPER_SHADOW_READY", "verified_nav_points": 15, "verified_restoration": {"pairs": [{"fields": ["equity", "bond"], "session": "2026-12-18", "sha256": "fa23663ee98d9f25942298acb7f90bc3aa3af019783c86c4ce829d9b3deb0a31"}, {"fields": ["equity", "bond"], "session": "2026-12-29", "sha256": "6857d3e6a9149ac0cd792f5915be60c7d74bf92246e052c2443c65a522a54362"}], "source": "SEALED_HISTORY"}}
- **monitor**: {"finished_at_utc": "2026-12-30T07:20:40.512335+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 62, "INDICATIVE_POST_CLOSE_PENDING_EOD": 103, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 605, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 2}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 13275.459765, "symbols_requested": 774}
- **datahub**: {"comparison_counts": {"MATCH": 440}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-30T09:32:54.452339+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 426, "requested": 428}, "reference_session": "2026-12-29", "same_vendor": true, "session": "2026-12-29", "state": "EXECUTION_BLOCKED"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-29", "frozen_symbols": {}, "last_verified_shared_input": {"bytes": 14515269, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T09:28:08.654294+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "969ad6e509a1fce95663646f5f1b33eafd2360c0d8f4f1645f45cfb83b066526"}, "requested_session": "2026-12-29", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14515269, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T09:28:08.654294+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "969ad6e509a1fce95663646f5f1b33eafd2360c0d8f4f1645f45cfb83b066526"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
