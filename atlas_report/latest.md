# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-11T09:58:36.583635+00:00
Seduta target: 2026-12-10
Lettura completa: True

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-09 | 9959.98 | 8.91 | 10 | 10 |
| confidence70 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| ensemble40 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| etf_pac | 2026-12-10 | 1246.38 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| robust | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |
| top5_mom10 | 2026-12-09 | 10000.81 | 10000.81 | 0 | 0 |

## Infrastruttura

- **cohort**: {"checked_at_utc": "2026-12-11T00:01:21.381152+00:00", "real_money_orders": 0, "reason": "ValueError: WAITING_CURRENT_SHARED_INPUT", "released": true, "start_session": "2026-12-08", "status": "BLOCKED_OR_WAITING_CURRENT_DATA"}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"DATA_QUARANTINED": 11, "LEGACY_NOT_SAME_SESSION": 395, "WAITING_FOR_PROVIDER_PUBLICATION": 19}, "finished_at_utc": "2026-12-10T22:44:01.903638+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 383, "requested": 413}, "reference_session": "2026-12-09", "session": "2026-12-10", "state": "EXECUTION_BLOCKED"}
- **producer**: {"decision_session": null, "last_verified_shared_input": {"bytes": 13736596, "decision_session": "2026-12-09", "frame_count": 425, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-10T20:53:03.671362+00:00", "roster_recorded_date": "2026-12-09", "roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "schema": 1, "sha256": "745671e9b02e52594abe9e4fe0b4c27f533c8d39630edcdde6053c7ae756b34c"}, "requested_session": "2026-12-10", "sector_metadata_carry_audit": null, "shared_input": null, "shared_input_status": "WAITING_FOR_VERIFIED_INPUT", "signal_engine_error": "Issuer symbol mapping changed; manual corporate-action review: BN.TO", "signal_engine_status": "FAILED"}
- **monitor**: {"finished_at_utc": "2026-12-10T21:14:32.307601+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 16, "INDICATIVE_POST_CLOSE_PENDING_EOD": 143, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 610, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 1}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 1213.909462, "symbols_requested": 772}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "step() missing 1 required positional argument: 'now'", "status": "BLOCKED"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
