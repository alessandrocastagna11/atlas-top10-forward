# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-30T00:56:34.173854+00:00
Seduta target: 2026-12-29
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · Nessun ordine · posizioni invariate · sospesi dal produttore 67 · prezzi locali 300/300, negoziabili 253 · 47 strumenti sospesi · posizioni sospese con ultima quotazione EUR CNQ.TO (2026-12-24), SU.TO (2026-12-24)
- confidence70 · ATTENDI — segnale non verificato · sospesi dal produttore 67
- ensemble40 · ATTENDI — segnale non verificato · sospesi dal produttore 67
- etf_pac · 2026-12-30 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato · sospesi dal produttore 67
- robust · ATTENDI — segnale non verificato · sospesi dal produttore 67
- top5_mom10 · ATTENDI — segnale non verificato · sospesi dal produttore 67

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-29 | 10036.21 | 7.87 | 10 | 10 |
| confidence70 | 2026-12-28 | 10008.77 | 10008.77 | 0 | 0 |
| ensemble40 | 2026-12-28 | 10008.77 | 10008.77 | 0 | 0 |
| etf_pac | 2026-12-29 | 1274.24 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-28 | 10008.77 | 10008.77 | 0 | 0 |
| robust | 2026-12-28 | 10008.77 | 10008.77 | 0 | 0 |
| top5_mom10 | 2026-12-28 | 10008.77 | 10008.77 | 0 | 0 |

## Supervisione GitHub

Stato DEGRADED · 2/7 alla seduta dovuta · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-29 | LIVE_PAPER · stima del 2026-12-28 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | — |
| confidence70 | 2026-12-29 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-29 | — |
| ensemble40 | 2026-12-29 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-29 | — |
| etf_pac | 2026-12-29 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-29 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-29 | — |
| robust | 2026-12-29 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-29 | — |
| top5_mom10 | 2026-12-29 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-29 | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52551128656) | 0 | 0 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52547153953) | 0 | 0 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52647652653) | 0 | 0 |
| equity-synchronized-cycle | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52555633760) | 0 | 0 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52647518036) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52647652735) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52647323810) | 0 | 0 |
| pac-native-exact | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52551713286) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52647528941) | 0 | 1 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- top5_mom10 LAGGING
- robust LAGGING
- ensemble40 LAGGING
- confidence70 LAGGING
- hybrid_v66 LAGGING
- QUARANTINE_NOT_ALIGNED
- QUARANTINED 4
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-29", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-28", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **monitor**: {"finished_at_utc": "2026-12-30T00:39:19.340162+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 114, "INDICATIVE_POST_CLOSE_PENDING_EOD": 129, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 526, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 3}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 19805.161963, "symbols_requested": 774}
- **datahub**: {"comparison_counts": {"MATCH": 440}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-29T15:01:02.069207+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 428, "requested": 428}, "reference_session": "2026-12-28", "same_vendor": true, "session": "2026-12-28", "state": "EXECUTION_BLOCKED"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-29", "frozen_symbols": {"1120.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "1180.SR": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ABBN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ALC.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ASML.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAS.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BAYN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BBVA.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BMW.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "BNP.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CABK.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CFR.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "CS.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DANSKE.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DBK.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DG.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DHL.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DSV.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "DTE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EL.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENEL.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENGI.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENI.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ENR.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EOAN.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "EQNR.OL": {"expected": "2026-12-29", "observed": "2026-12-28"}, "FER.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GIVN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "GLE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HEIA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "HOLN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "IBE.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "INGA.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ISP.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LONN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "LR.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MBG.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "MC.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NDA-FI.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NESN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOKIA.HE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOVN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "NOVO-B.CO": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ORA.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRX.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "PRY.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RACE.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RHM.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ROP.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "RWE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAF.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.MC": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAN.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SAP.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SDZ.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SGO.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIE.DE": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SIKA.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SREN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "SU.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "TTE.PA": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UBSG.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UCG.MI": {"expected": "2026-12-29", "observed": "2026-12-28"}, "UMG.AS": {"expected": "2026-12-29", "observed": "2026-12-28"}, "ZURN.SW": {"expected": "2026-12-29", "observed": "2026-12-28"}}, "last_verified_shared_input": {"bytes": 14517327, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T00:51:36.366846+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "44a711d947d596ec832c1aec77c539cce654e95f2f5187489014337dbfb8eec9"}, "requested_session": "2026-12-29", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14517327, "decision_session": "2026-12-29", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-30T00:51:36.366846+00:00", "roster_recorded_date": "2026-12-29", "roster_sha256": "374b1f2d13897758409b710ed880afad11543c42a80dffb2f545b5e03f2b4164", "schema": 1, "sha256": "44a711d947d596ec832c1aec77c539cce654e95f2f5187489014337dbfb8eec9"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **quarantine**: {"checked_at_utc": "2026-12-29T15:22:34.561692+00:00", "coverage": 440, "reference_sha256": "765490ff3096112db23c478b55ecc1b7fc10bb51de15f4a956beae041308e57f", "required": 440, "session": "2026-12-28", "symbols": ["9618.HK", "9988.HK", "9999.HK", "CPG.L"]}
- **pac_shadow**: {"archived_orders": 2, "authoritative": false, "cash_eur": 625.0, "cash_interest_policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT", "full_independent_parity": false, "historical_cash_rate_policy_differs": true, "historical_parity_on_matched_inputs": true, "independent_source": false, "live_full_parity_certified": false, "macro_sources": {"aaa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "baa": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "gs10": {"acquisition": "FRED_AUTHENTICATED_API", "api_error": null, "attempts": 1, "error": null, "last_month": "2026-11", "online_checked": true, "status": "ONLINE_LATEST_MONTH_AVAILABLE"}, "rf_annualized": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}, "six": {"acquisition": null, "api_error": null, "attempts": 1, "error": null, "last_month": "2026-10", "online_checked": true, "status": "ONLINE_UPSTREAM_BEHIND_REQUESTED_MONTH"}}, "mode": "INDEPENDENT_EXACT_PAC_SHADOW", "nav_delta_eur": 0.0, "nav_eur": 1272.6140775546125, "new_orders": 0, "next_plan_blocker": null, "next_plan_status": "EXISTING_SEALED_PLAN", "pac_reset": false, "policy": "PRECOMMITTED_CONDITIONAL_CLOSE_PAPER_V23_ACCOUNTING", "primary_nav_eur": 1272.6140775546125, "primary_session": "2026-12-28", "proof_published_at_utc": "2026-12-28T18:41:27+00:00", "proof_status": "PUBLISHED_VERIFIED", "provenance": "RECONSTRUCTED_PAPER", "raw_storage": "EPHEMERAL", "real_broker_orders": 0, "rf": {"annualized_rate": 0.0, "daily_rate": 0.0, "month": null, "policy": "ZERO_CASH_INTEREST_BROKER_INDEPENDENT"}, "session": "2026-12-28", "shared_vendor": true, "source_history": {"bond": {"last_session": "2026-12-28", "observed_at_utc": "2026-12-29T15:24:38.025117+00:00", "provider": "YAHOO_QUERY1", "rows": 4108, "source_sha256": "f42333741c64db9f76753af033514a73136c71d034be135f56369a1dfe063ae0"}, "equity": {"last_session": "2026-12-28", "observed_at_utc": "2026-12-29T15:24:37.619698+00:00", "provider": "YAHOO_QUERY1", "rows": 4308, "source_sha256": "90018b33ae9e4bd288952b3468fea78d301c5bb78bf62fc152deca308f93a3aa"}}, "state_sha256": "912acc301fd56b88e9d035eb33e9ddfd41f56525dd7340cd14feeafea857f084", "status": "EXACT_ACCOUNTING_PAPER_SHADOW_READY", "verified_nav_points": 14, "verified_restoration": {"fields": ["equity", "bond"], "session": "2026-12-18", "sha256": "fa23663ee98d9f25942298acb7f90bc3aa3af019783c86c4ce829d9b3deb0a31"}}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
