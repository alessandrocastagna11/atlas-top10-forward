# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2027-01-01T00:35:21.236688+00:00
Seduta target: 2026-12-31
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — segnale non verificato · sospesi dal produttore 2 · prezzi locali 300/300, negoziabili 187 · 113 strumenti sospesi · posizioni sospese con ultima quotazione EUR 4502.T (2026-12-30), 6098.T (2026-12-30), CNQ.TO (2026-12-29), ENI.MI (2026-12-30), EQNR.OL (2026-12-30), SU.TO (2026-12-29)
- confidence70 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- ensemble40 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- etf_pac · 2027-01-04 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato · sospesi dal produttore 2
- robust · ATTENDI — segnale non verificato · sospesi dal produttore 2
- top5_mom10 · ATTENDI — segnale non verificato · sospesi dal produttore 2

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-31 | 10209.43 | 7.71 | 10 | 10 |
| confidence70 | 2026-12-30 | 10009.68 | 10009.68 | 0 | 0 |
| ensemble40 | 2026-12-30 | 10009.68 | 10009.68 | 0 | 0 |
| etf_pac | 2026-12-30 | 1277.78 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-30 | 10009.68 | 10009.68 | 0 | 0 |
| robust | 2026-12-30 | 10009.68 | 10009.68 | 0 | 0 |
| top5_mom10 | 2026-12-30 | 10009.68 | 10009.68 | 0 | 0 |

Alpha FLEX · decisione 2026-12-30 · quotazioni 2026-12-30 · registro 2026-12-31 · FLEX_DECISION_OR_QUOTES_NOT_CURRENT

## Supervisione GitHub

Stato DEGRADED · 1/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-31 | LIVE_PAPER · stima del 2026-12-30 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | FLEX_DECISION_OR_QUOTES_NOT_CURRENT |
| confidence70 | 2026-12-31 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-31 | — |
| ensemble40 | 2026-12-31 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-31 | — |
| etf_pac | 2026-12-30 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-31 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-31 | — |
| robust | 2026-12-31 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-31 | — |
| top5_mom10 | 2026-12-31 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-31 | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52984928282) | 0 | 1 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52982303943) | 0 | 1 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53050877513) | 1 | 0 |
| equity-synchronized-cycle | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52988659423) | 0 | 1 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53050760495) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53050877525) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53062951117) | 0 | 0 |
| pac-native-exact | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52985283153) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/53050920624) | 0 | 1 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- robust LAGGING
- top5_mom10 LAGGING
- hybrid_v66 LAGGING
- ensemble40 LAGGING
- alpha_v2 FLEX_DECISION_OR_QUOTES_NOT_CURRENT
- confidence70 LAGGING
- pac-native-exact failure
- QUARANTINE_NOT_ALIGNED
- QUARANTINED 5
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-31", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-30", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-31", "frozen_symbols": {"1120.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}, "1180.SR": {"expected": "2026-12-31", "observed": "2026-12-30"}}, "last_verified_shared_input": {"bytes": 14554152, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-31T22:53:28.934970+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "0ff99b02fb0c86bad8011f5d2804094beb39384419a61ac886ccbc0e1bc5d0ff"}, "requested_session": "2026-12-31", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14554152, "decision_session": "2026-12-31", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-31T22:53:28.934970+00:00", "roster_recorded_date": "2026-12-31", "roster_sha256": "9d51aadd99c369c8c120b7b9ee71c5e7915a143fce846f7c2a258187942aa437", "schema": 1, "sha256": "0ff99b02fb0c86bad8011f5d2804094beb39384419a61ac886ccbc0e1bc5d0ff"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **datahub**: {"comparison_counts": {"MATCH": 440}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-31T14:32:56.800897+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 428, "requested": 428}, "reference_session": "2026-12-30", "same_vendor": true, "session": "2026-12-30", "state": "EXECUTION_BLOCKED"}
- **monitor**: {"finished_at_utc": "2026-12-31T22:48:07.295655+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 15, "INDICATIVE_POST_CLOSE_PENDING_EOD": 20, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 734, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 2}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 19325.817559, "symbols_requested": 773}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "FROZEN_PLAN_REVISED", "status": "BLOCKED"}
- **quarantine**: {"checked_at_utc": "2026-12-31T14:51:15.551511+00:00", "coverage": 440, "reference_sha256": "ee6f5014e642aa939329dfe08eb10fab6df1d8c6151fe0140c973b378184421b", "required": 440, "session": "2026-12-30", "symbols": ["9618.HK", "9988.HK", "9999.HK", "CPG.L", "VOD.L"]}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
