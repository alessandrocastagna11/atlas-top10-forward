# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-10T23:08:11.860118+00:00
Seduta target: 2026-12-10
Lettura completa: False

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-09 | 9959.98 | 8.91 | 10 | 10 |
| confidence70 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| ensemble40 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| etf_pac | NON VERIFICATO | — | — | — | — |
| hybrid_v66 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| robust | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| top5_mom10 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: ALPHA_PROOF_AFTER_CLOSE_CUTOFF", "requested_session": "2026-12-09", "status": "DEFERRED_ENGINE_ONLY"}, "confidence70": {"status": "OK"}, "ensemble40": {"status": "OK"}, "hybrid": {"status": "OK"}, "robust": {"status": "OK"}, "top5_mom10": {"status": "OK"}}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-09", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **monitor**: {"finished_at_utc": "2026-12-10T21:14:32.307601+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 16, "INDICATIVE_POST_CLOSE_PENDING_EOD": 143, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 610, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 1}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 1213.909462, "symbols_requested": 772}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **datahub**: {"comparison_counts": {"DATA_QUARANTINED": 11, "LEGACY_NOT_SAME_SESSION": 395, "WAITING_FOR_PROVIDER_PUBLICATION": 19}, "finished_at_utc": "2026-12-10T22:44:01.903638+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 383, "requested": 413}, "reference_session": "2026-12-09", "session": "2026-12-10", "state": "EXECUTION_BLOCKED"}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "step() missing 1 required positional argument: 'now'", "status": "BLOCKED"}
- **producer**: {"decision_session": "2026-12-09", "shared_input": {"bytes": 13736596, "decision_session": "2026-12-09", "frame_count": 425, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-10T20:53:03.671362+00:00", "roster_recorded_date": "2026-12-09", "roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "schema": 1, "sha256": "745671e9b02e52594abe9e4fe0b4c27f533c8d39630edcdde6053c7ae756b34c"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- engines:etf_pac: 'state_sha256'
