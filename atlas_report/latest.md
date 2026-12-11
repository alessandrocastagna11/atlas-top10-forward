# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-11T10:12:07.721257+00:00
Seduta target: 2026-12-10
Lettura completa: True

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-11 | 9915.45 | 8.75 | 10 | 10 |
| confidence70 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| ensemble40 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| etf_pac | 2026-12-10 | 1246.38 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| robust | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| top5_mom10 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-11", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK"}, "ensemble40": {"status": "OK"}, "hybrid": {"status": "OK"}, "robust": {"status": "OK"}, "top5_mom10": {"status": "OK"}}, "paper_flex_enabled": true, "quarantine_current": false, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-10", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"DATA_QUARANTINED": 11, "LEGACY_NOT_SAME_SESSION": 395, "WAITING_FOR_PROVIDER_PUBLICATION": 19}, "finished_at_utc": "2026-12-10T22:44:01.903638+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 383, "requested": 413}, "reference_session": "2026-12-09", "session": "2026-12-10", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-10T21:14:32.307601+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 16, "INDICATIVE_POST_CLOSE_PENDING_EOD": 143, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 610, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 1}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 1213.909462, "symbols_requested": 772}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "step() missing 1 required positional argument: 'now'", "status": "BLOCKED"}
- **producer**: {"decision_session": "2026-12-10", "last_verified_shared_input": {"bytes": 13871261, "decision_session": "2026-12-10", "frame_count": 429, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-11T10:00:19.927673+00:00", "roster_recorded_date": "2026-12-10", "roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "schema": 1, "sha256": "a656db9791e7a2b8a14c51a39cb864fa34dda86beb93d9e315fd3c2ac4aa1d52"}, "requested_session": "2026-12-10", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 13871261, "decision_session": "2026-12-10", "frame_count": 429, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-11T10:00:19.927673+00:00", "roster_recorded_date": "2026-12-10", "roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "schema": 1, "sha256": "a656db9791e7a2b8a14c51a39cb864fa34dda86beb93d9e315fd3c2ac4aa1d52"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
