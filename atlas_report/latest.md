# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-10T09:23:52.461168+00:00
Seduta target: 2026-12-09
Lettura completa: True

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-09 | 9959.98 | 8.91 | 10 | 10 |
| confidence70 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| ensemble40 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| etf_pac | 2026-12-09 | 1253.14 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| robust | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| top5_mom10 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF", "requested_session": "2026-12-09", "status": "DEFERRED_ENGINE_ONLY"}, "confidence70": {"status": "OK"}, "ensemble40": {"status": "OK"}, "hybrid": {"status": "OK"}, "robust": {"status": "OK"}, "top5_mom10": {"status": "OK"}}, "paper_flex_enabled": true, "quarantine_current": false, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-09", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "NO_VERIFIED_HISTORY_EUNL.DE", "status": "BLOCKED"}
- **shadow_comparison**: {"expected_flex_divergence": true, "formal_parity_certified": false}
- **datahub**: {"comparison_counts": {"MATCH": 422}, "finished_at_utc": "2026-12-09T20:59:29.225094+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 410, "requested": 410}, "reference_session": "2026-12-08", "session": "2026-12-08", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-10T05:26:04.388585+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 154, "INDICATIVE_POST_CLOSE_PENDING_EOD": 130, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 484, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 1}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 37666.588027, "symbols_requested": 771}
- **producer**: {"decision_session": "2026-12-09", "shared_input": {"bytes": 13734973, "decision_session": "2026-12-09", "frame_count": 425, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-10T09:12:30.308305+00:00", "roster_recorded_date": "2026-12-09", "roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "schema": 1, "sha256": "0246530fc1fe7c6f8568d6afd39476bfb384fadcb693ac6988c4864c80fa297f"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
