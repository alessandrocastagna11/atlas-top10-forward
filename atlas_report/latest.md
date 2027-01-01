# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2027-01-01T03:21:24.635518+00:00
Seduta target: 2026-12-31
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — segnale non verificato · sospesi dal produttore 2 · posizioni sospese con ultima quotazione EUR 4502.T (2026-12-30), 6098.T (2026-12-30), CNQ.TO (2026-12-29), ENI.MI (2026-12-30), EQNR.OL (2026-12-30), SU.TO (2026-12-29)
- confidence70 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- ensemble40 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- etf_pac · 2027-01-04 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- robust · ATTENDI — segnale non verificato · sospesi dal produttore 2
- top5_mom10 · Nessun ordine · in liquidità · sospesi dal produttore 2

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-31 | 10209.43 | 7.71 | 10 | 10 |
| confidence70 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| ensemble40 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| etf_pac | 2026-12-30 | 1277.78 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| robust | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |
| top5_mom10 | 2026-12-31 | 10010.14 | 10010.14 | 0 | 0 |

Alpha FLEX · decisione 2026-12-30 · quotazioni 2026-12-30 · registro 2026-12-31 · ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL EEM closing evidence unavailable from configured providers

## Supervisione GitHub

Stato DEGRADED · 2/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-31 | LIVE_PAPER · stima del 2026-12-30 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL EEM closing evidence unavailable from configured providers |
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
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081249728) | 0 | 1 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081249721) | 0 | 1 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081462189) | 0 | 0 |
| equity-synchronized-cycle | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081249724) | 0 | 1 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081249751) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081484693) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53080841315) | 0 | 0 |
| pac-native-exact | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53081163566) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53080258333) | 0 | 1 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- ensemble40 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- alpha_v2 ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL EEM closing evidence unavailable from configured providers
- confidence70 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- hybrid_v66 CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- robust CANDIDATE_PAST_INPUT_OR_STATE_REVISED
- equity-synchronized-cycle failure
- pac-native-exact failure
- QUARANTINED 71
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL EEM closing evidence unavailable from configured providers", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY"}, "confidence70": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "ensemble40": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "hybrid": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "robust": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "CANDIDATE_PAST_INPUT_OR_STATE_REVISED", "requested_session": "2026-12-31", "status": "DEFERRED_ENGINE_ONLY", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {"1120.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}, "1180.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}}, "paper_flex_enabled": true, "quarantine_current": false, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-31", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **datahub**: {"comparison_counts": {"DATA_QUARANTINED": 2, "MATCH": 369, "WAITING_FOR_PROVIDER_PUBLICATION": 69}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2027-01-01T03:20:58.923753+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 355, "requested": 426}, "reference_session": "2026-12-31", "same_vendor": true, "session": "2026-12-31", "state": "EXECUTION_BLOCKED"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-31", "frozen_symbols": {"1120.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}, "1180.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}}, "last_verified_shared_input": {"bytes": 14251257, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2027-01-01T03:18:06.900379+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "3fafa9e76815a85a116089f9ddd9ac590f0b2b5abc6c3e41880c58e251698d71"}, "requested_session": "2026-12-31", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14251257, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2027-01-01T03:18:06.900379+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "3fafa9e76815a85a116089f9ddd9ac590f0b2b5abc6c3e41880c58e251698d71"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **monitor**: {"finished_at_utc": "2027-01-01T03:19:10.921636+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 12, "INDICATIVE_POST_CLOSE_PENDING_EOD": 88, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 666, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 5}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 16263.625981, "symbols_requested": 773}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "FROZEN_PLAN_REVISED", "status": "BLOCKED"}
- **quarantine**: {"checked_at_utc": "2027-01-01T03:20:20.044524+00:00", "coverage": 390, "reference_sha256": "3fafa9e76815a85a116089f9ddd9ac590f0b2b5abc6c3e41880c58e251698d71", "required": 440, "session": "2026-12-31", "symbols": ["AAL.L", "ABX.TO", "AEM.TO", "ASM.AS", "AZN.L", "BA.L", "BARC.L", "BATS.L", "BBVA.MC", "BMO.TO", "BN.PA", "BN.TO", "BNP.PA", "BP.L", "CM.TO", "CNQ.TO", "CNR.TO", "CP.TO", "CPG.L", "CS.PA", "CSL.AX", "CSU.TO", "DG.PA", "DGE.L", "DOL.TO", "EL.PA", "ENB.TO", "ENGI.PA", "FER.MC", "FFH.TO", "FNV.TO", "GLE.PA", "HEIA.AS", "HLN.L", "HO.PA", "HSBA.L", "IBE.MC", "IFC.TO", "IMB.L", "INGA.AS", "LLOY.L", "LR.PA", "LSEG.L", "MC.PA", "MFC.TO", "NG.L", "NTR.TO", "NWG.L", "ORA.PA", "POW.TO", "PRX.AS", "REL.L", "RIO.L", "RKT.L", "RR.L", "RY.TO", "SAF.PA", "SAN.MC", "SAN.PA", "SGO.PA", "SHEL.L", "SLF.TO", "STAN.L", "SU.PA", "SU.TO", "TRP.TO", "TSCO.L", "ULVR.L", "UMG.AS", "VOD.L", "WOW.AX"]}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
