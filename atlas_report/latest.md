# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-30T07:21:06.373850+00:00
Seduta target: 2026-12-29
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — segnale non verificato · sospesi dal produttore 62 · posizioni sospese con ultima quotazione EUR CNQ.TO (2026-12-24), SU.TO (2026-12-24)
- confidence70 · Nessun ordine · in liquidità · sospesi dal produttore 62
- ensemble40 · Nessun ordine · in liquidità · sospesi dal produttore 62
- etf_pac · 2026-12-30 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · Nessun ordine · in liquidità · sospesi dal produttore 62
- robust · Nessun ordine · in liquidità · sospesi dal produttore 62
- top5_mom10 · Nessun ordine · in liquidità · sospesi dal produttore 62

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-29 | 10036.21 | 7.87 | 10 | 10 |
| confidence70 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| ensemble40 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| etf_pac | 2026-12-29 | 1274.24 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| robust | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| top5_mom10 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |

## Supervisione GitHub

Stato DEGRADED · 7/7 alla seduta dovuta · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-29 | LIVE_PAPER · stima del 2026-12-28 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL |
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
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52697386282) | 0 | 1 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52672625300) | 0 | 1 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52702154708) | 0 | 0 |
| equity-synchronized-cycle | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52695792985) | 0 | 1 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52702046891) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52696162174) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52667271452) | 0 | 0 |
| pac-native-exact | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52667683608) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52670980443) | 0 | 1 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- alpha_v2 ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL
- equity-synchronized-cycle failure
- pac-native-exact failure
- QUARANTINED 33
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"last_verified_ledger_unchanged": true, "real_money_orders": 0, "reason": "ALPHA_FORWARD_NOT_READY: FLEX_WAITING_CURRENT_SIGNAL", "requested_session": "2026-12-29", "status": "DEFERRED_ENGINE_ONLY"}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {"1120.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "1180.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ALC.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ASML.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAS.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAYN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BBVA.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BMW.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BNP.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CABK.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CFR.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CS.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DANSKE.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DBK.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DG.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DHL.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DSV.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DTE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EL.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENEL.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENGI.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENI.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENR.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EOAN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EQNR.OL": {"expected": "2026-12-29", "observed": "2026-12-28"}, "FER.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GIVN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GLE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HEIA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HOLN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "IBE.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "INGA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ISP.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LONN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LR.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MBG.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MC.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NDA-FI.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOKIA.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOVO-B.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ORA.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRX.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRY.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RACE.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RHM.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RWE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAF.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAP.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SDZ.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SGO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIKA.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SREN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SU.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "TTE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UBSG.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UCG.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UMG.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-29", "start_session": "2026-12-08", "status": "COHORT_PARTIAL_ACTIVE", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-29", "frozen_symbols": {"1120.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "1180.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ALC.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ASML.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAS.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAYN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BBVA.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BMW.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BNP.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CABK.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CFR.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CS.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DANSKE.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DBK.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DG.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DHL.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DSV.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DTE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EL.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENEL.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENGI.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENI.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENR.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EOAN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EQNR.OL": {"expected": "2026-12-29", "observed": "2026-12-28"}, "FER.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GIVN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GLE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HEIA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HOLN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "IBE.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "INGA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ISP.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LONN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LR.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MBG.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MC.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NDA-FI.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOKIA.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOVO-B.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ORA.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRX.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRY.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RACE.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RHM.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RWE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAF.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAP.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SDZ.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SGO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIKA.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SREN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SU.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "TTE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UBSG.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UCG.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UMG.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}}, "last_verified_shared_input": {"bytes": 14517187, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T03:38:28.347741+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "b8ba0a6205efb40230bf233edcd17a1fc936bb11862d031cb020fff0d0c2913b"}, "requested_session": "2026-12-29", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14517187, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T03:38:28.347741+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "b8ba0a6205efb40230bf233edcd17a1fc936bb11862d031cb020fff0d0c2913b"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **datahub**: {"comparison_counts": {"MATCH": 354, "WAITING_FOR_PROVIDER_PUBLICATION": 86}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-30T03:40:14.047790+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 340, "requested": 428}, "reference_session": "2026-12-29", "same_vendor": true, "session": "2026-12-29", "state": "EXECUTION_BLOCKED"}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **quarantine**: {"checked_at_utc": "2026-12-30T06:48:21.324372+00:00", "coverage": 440, "reference_sha256": "b8ba0a6205efb40230bf233edcd17a1fc936bb11862d031cb020fff0d0c2913b", "required": 440, "session": "2026-12-29", "symbols": ["9618.HK", "9988.HK", "9999.HK", "ABX.TO", "AEM.TO", "ATD.TO", "BMO.TO", "BN.TO", "BNS.TO", "CM.TO", "CNQ.TO", "CNR.TO", "CP.TO", "CPG.L", "CSU.TO", "CVE.TO", "DOL.TO", "ENB.TO", "FFH.TO", "FNV.TO", "IFC.TO", "L.TO", "MFC.TO", "NA.TO", "NTR.TO", "POW.TO", "RY.TO", "SHOP.TO", "SLF.TO", "SU.TO", "TD.TO", "TRP.TO", "TSCO.L"]}
- **monitor**: {"finished_at_utc": "2026-12-30T07:20:40.512335+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 62, "INDICATIVE_POST_CLOSE_PENDING_EOD": 103, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 605, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 2}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 13275.459765, "symbols_requested": 774}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "NO_VERIFIED_HISTORY_EUNL.DE", "status": "BLOCKED"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
