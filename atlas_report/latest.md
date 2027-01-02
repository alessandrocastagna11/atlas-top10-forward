# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2027-01-02T08:28:11.534243+00:00
Seduta target: 2026-12-31
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — prossima finestra FLEX del 2027-01-04, nessun ordine ancora verificato · posizioni sospese con ultima quotazione EUR 4502.T (2026-12-30), 6098.T (2026-12-30), CNQ.TO (2026-12-29), ENI.MI (2026-12-30), EQNR.OL (2026-12-30), SU.TO (2026-12-29)
- confidence70 · ATTENDI — segnale non verificato
- ensemble40 · ATTENDI — segnale non verificato
- etf_pac · 2027-01-04 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato
- robust · ATTENDI — segnale non verificato
- top5_mom10 · Nessun ordine · in liquidità

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-31 | 10209.43 | 7.71 | 10 | 10 |
| confidence70 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| ensemble40 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| etf_pac | 2026-12-30 | 1277.78 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| robust | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| top5_mom10 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |

Per confidence70, ensemble40, hybrid_v66, robust, top5_mom10 i dati ripubblicati differiscono dalla versione usata per la decisione. Verifica riferita agli archivi originali indicati nel JSON.

Alpha FLEX · decisione 2026-12-30 · quotazioni 2026-12-30 · registro 2026-12-31 · ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION

## Supervisione GitHub

Stato DEGRADED · 2/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-31 | LIVE_PAPER · stima del 2026-12-30 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION |
| confidence70 | 2026-12-31 | LIVE_PAPER | — | CANDIDATE_PAST_INPUT_OR_STATE_REVISED |
| ensemble40 | 2026-12-31 | LIVE_PAPER | — | CANDIDATE_PAST_INPUT_OR_STATE_REVISED |
| etf_pac | 2026-12-30 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-31 | LIVE_PAPER | — | CANDIDATE_PAST_INPUT_OR_STATE_REVISED |
| robust | 2026-12-31 | LIVE_PAPER | — | CANDIDATE_PAST_INPUT_OR_STATE_REVISED |
| top5_mom10 | 2026-12-31 | LIVE_PAPER | — | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53261720811) | 0 | 0 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53241671751) | 0 | 0 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53261885426) | 0 | 0 |
| equity-synchronized-cycle | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53260045434) | 0 | 0 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53259252341) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53261885454) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53238679918) | 0 | 0 |
| pac-native-exact | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53238773228) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53241135396) | 0 | 0 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- hybrid_v66 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- confidence70 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- robust CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- ensemble40 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- alpha_v2 ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION
- equity-synchronized-cycle failure
- QUARANTINED 2
- DATAHUB_NOT_READY
- SHADOW confidence70 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- SHADOW ensemble40 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- SHADOW hybrid CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- SHADOW robust CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- MONITOR_SNAPSHOT_AGE_SECONDS 7689

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "observed_session": "2026-12-31", "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: PAPER_FLEX_REJECTED: FLEX_NOT_CURRENT_EXECUTION_SESSION", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "waiting_until_session": "2027-01-04"}, "confidence70": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "ensemble40": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "hybrid": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "robust": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-31", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"DATA_QUARANTINED": 2, "MATCH": 438}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2027-01-02T03:25:17.275380+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 424, "requested": 426}, "reference_session": "2026-12-31", "same_vendor": true, "session": "2026-12-31", "state": "EXECUTION_BLOCKED"}
- **pac_shadow**: {"archived_orders": 2, "authoritative": false, "cash_eur": 625.0, "data_status": "NOT_REACQUIRED_NO_NEW_COMPLETED_SESSION", "full_independent_parity": false, "independent_source": false, "live_full_parity_certified": false, "mode": "INDEPENDENT_EXACT_PAC_SHADOW", "nav_delta_eur": 0.0, "nav_eur": 1277.78294337696, "new_orders": 0, "next_plan_status": "SEALED_PUBLISHED_AWAITING_CLOSE", "next_session": "2027-01-04", "pac_reset": false, "policy": "PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING", "primary_nav_eur": 1277.78294337696, "primary_session": "2026-12-30", "proof_published_at_utc": "2026-12-30T14:41:30+00:00", "proof_status": "PUBLISHED_VERIFIED", "real_broker_orders": 0, "rf": {"annualized_rate": 0.0, "daily_rate": 0.0, "month": null, "policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT"}, "session": "2026-12-30", "shared_vendor": true, "state_sha256": "50808e96ed97f36e60562c8b3d2e71b25346c4291bb2a85aee0e5d46e802974a", "status": "WAITING_NEXT_COMPLETED_SESSION", "verified_nav_points": 16}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-31", "frozen_symbols": {}, "last_verified_shared_input": {"bytes": 14562217, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2027-01-02T03:23:43.962374+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "71df183dde13c12203c74fc293d0bd05ddccaf599f258d8e978149e0a7cce370"}, "requested_session": "2026-12-31", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14562217, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2027-01-02T03:23:43.962374+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "71df183dde13c12203c74fc293d0bd05ddccaf599f258d8e978149e0a7cce370"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **quarantine**: {"checked_at_utc": "2027-01-02T06:44:37.354783+00:00", "coverage": 438, "reference_sha256": "71df183dde13c12203c74fc293d0bd05ddccaf599f258d8e978149e0a7cce370", "required": 440, "session": "2026-12-31", "symbols": ["CSL.AX", "WOW.AX"]}
- **shadow_status**: {"engine_outcomes": {"alpha_v2": {"status": "OK"}, "confidence70": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY"}, "ensemble40": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY"}, "hybrid": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY"}, "robust": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY"}, "top5_mom10": {"status": "OK"}}, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:58+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-31", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "total_initial_eur": 60000}
- **monitor**: {"age_seconds_at_read": 7689, "finished_at_utc": "2027-01-02T06:20:02.231384+00:00", "quote_counts": {"INDICATIVE_POST_CLOSE_PENDING_EOD": 21, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 750, "PENDING_PROVIDER_ERROR": 2}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 10519.871221, "symbols_requested": 773}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
