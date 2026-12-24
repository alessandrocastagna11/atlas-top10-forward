# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-24T01:05:09.075241+00:00
Seduta target: 2026-12-23
Lettura completa: True

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-11 | 9915.45 | 8.75 | 10 | 10 |
| confidence70 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| ensemble40 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| etf_pac | 2026-12-18 | 1262.03 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| robust | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |
| top5_mom10 | 2026-12-10 | 10001.22 | 10001.22 | 0 | 0 |

## Infrastruttura

- **cohort**: {"checked_at_utc": "2026-12-23T14:51:17.174241+00:00", "real_money_orders": 0, "reason": "ValueError: WAITING_CURRENT_SHARED_INPUT", "released": true, "start_session": "2026-12-08", "status": "BLOCKED_OR_WAITING_CURRENT_DATA"}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "NO_VERIFIED_HISTORY_EUNL.DE", "status": "BLOCKED"}
- **datahub**: {"comparison_counts": {"LEGACY_NOT_SAME_SESSION": 251, "WAITING_FOR_PROVIDER_PUBLICATION": 178}, "finished_at_utc": "2026-12-23T13:49:20.121833+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 239, "requested": 417}, "reference_session": "2026-12-10", "session": "2026-12-22", "state": "EXECUTION_BLOCKED"}
- **producer**: {"decision_session": null, "last_verified_shared_input": {"bytes": 13869455, "decision_session": "2026-12-10", "frame_count": 429, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-11T21:58:20.520525+00:00", "roster_recorded_date": "2026-12-10", "roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "schema": 1, "sha256": "2d974939894da50dd9a245f2d1111d16c8d85572f3dcbbabffc03bd8c40b8555"}, "requested_session": "2026-12-23", "sector_metadata_carry_audit": null, "shared_input": null, "shared_input_status": "WAITING_FOR_VERIFIED_INPUT", "signal_engine_error": "Required market/FX data unavailable; no fake substitute: [('1120.SR', 'Yahoo adjusted chart unavailable: 1120.SR: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('1180.SR', 'Yahoo adjusted chart unavailable: 1180.SR: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('ABBN.SW', 'Yahoo adjusted chart unavailable: ABBN.SW: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('ALV.DE', 'Yahoo adjusted chart unavailable: ALV.DE: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('ASML.AS', 'Yahoo adjusted chart unavailable: ASML.AS: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BAS.DE', 'Yahoo adjusted chart unavailable: BAS.DE: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BAYN.DE', 'Yahoo adjusted chart unavailable: BAYN.DE: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BBVA.MC', 'Yahoo adjusted chart unavailable: BBVA.MC: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BN.PA', 'Yahoo adjusted chart unavailable: BN.PA: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BNP.PA', 'Yahoo adjusted chart unavailable: BNP.PA: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT')]", "signal_engine_status": "FAILED"}
- **monitor**: {"finished_at_utc": "2026-12-24T01:04:37.313319+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 114, "INDICATIVE_POST_CLOSE_PENDING_EOD": 571, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 59, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 24}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 15219.258681, "symbols_requested": 770}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
