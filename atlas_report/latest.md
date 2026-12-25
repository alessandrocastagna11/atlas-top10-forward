# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-25T03:02:31.799080+00:00
Seduta target: 2026-12-24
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

- **cohort**: {"checked_at_utc": "2026-12-24T14:48:45.318620+00:00", "real_money_orders": 0, "reason": "ValueError: WAITING_CURRENT_SHARED_INPUT", "released": true, "start_session": "2026-12-08", "status": "BLOCKED_OR_WAITING_CURRENT_DATA"}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"LEGACY_NOT_SAME_SESSION": 363, "WAITING_FOR_PROVIDER_PUBLICATION": 66}, "finished_at_utc": "2026-12-25T02:48:40.844315+00:00", "fx_expected": 14, "fx_received": 14, "native_coverage": {"received": 349, "requested": 415}, "reference_session": "2026-12-10", "session": "2026-12-24", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-25T03:02:15.859223+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 12, "INDICATIVE_POST_CLOSE_PENDING_EOD": 85, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 594, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 77}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 8053.770063, "symbols_requested": 770}
- **producer**: {"decision_session": null, "last_verified_shared_input": {"bytes": 13869455, "decision_session": "2026-12-10", "frame_count": 429, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-11T21:58:20.520525+00:00", "roster_recorded_date": "2026-12-10", "roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "schema": 1, "sha256": "2d974939894da50dd9a245f2d1111d16c8d85572f3dcbbabffc03bd8c40b8555"}, "requested_session": "2026-12-24", "sector_metadata_carry_audit": null, "shared_input": null, "shared_input_status": "WAITING_FOR_VERIFIED_INPUT", "signal_engine_error": "Required market/FX data unavailable; no fake substitute: [('1120.SR', 'Yahoo adjusted chart unavailable: 1120.SR: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('1180.SR', 'Yahoo adjusted chart unavailable: 1180.SR: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('AAL.L', 'Yahoo adjusted chart unavailable: AAL.L: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('ASML.AS', 'Yahoo adjusted chart unavailable: ASML.AS: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('AZN.L', 'Yahoo adjusted chart unavailable: AZN.L: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BA.L', 'Yahoo adjusted chart unavailable: BA.L: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BARC.L', 'Yahoo adjusted chart unavailable: BARC.L: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BATS.L', 'Yahoo adjusted chart unavailable: BATS.L: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NEW_CORPORATE_ACTION dividends'), ('BBVA.MC', 'Yahoo adjusted chart unavailable: BBVA.MC: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT'), ('BN.PA', 'Yahoo adjusted chart unavailable: BN.PA: STALE_REQUIRED_LOCAL_EOD; recovery rejected: ValueError: RECOVERY_NOT_CURRENT')]", "signal_engine_status": "FAILED"}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "step() missing 1 required positional argument: 'now'", "status": "BLOCKED"}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
