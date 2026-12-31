# Atlas PAPER — ultimo stato verificato

Acquisizione UTC: 2026-12-31T01:58:08.501692+00:00
Seduta target: 2026-12-30
Lettura completa: True

## Operazioni PAPER

Gli eseguiti sono simulati. Non replicare gli ordini storici.

- alpha_v2 · ATTENDI — segnale non verificato · sospesi dal produttore 94 · prezzi locali 300/300, negoziabili 299 · 1 strumenti sospesi
- confidence70 · ATTENDI — segnale non verificato · sospesi dal produttore 94
- ensemble40 · ATTENDI — segnale non verificato · sospesi dal produttore 94
- etf_pac · 2027-01-04 · Nessun ordine prefissato · verifica alla chiusura
- hybrid_v66 · ATTENDI — segnale non verificato · sospesi dal produttore 94
- robust · ATTENDI — segnale non verificato · sospesi dal produttore 94
- top5_mom10 · ATTENDI — segnale non verificato · sospesi dal produttore 94

| Motore | Sessione ledger | NAV netto EUR | Liquidità EUR | Ordini cumulativi | Posizioni |
|---|---|---:|---:|---:|---:|
| alpha_v2 | 2026-12-30 | 10192.63 | 7.79 | 10 | 10 |
| confidence70 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| ensemble40 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| etf_pac | 2026-12-30 | 1277.78 | 625.00 | 2 | 1 |
| hybrid_v66 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| robust | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |
| top5_mom10 | 2026-12-29 | 10009.22 | 10009.22 | 0 | 0 |

Alpha FLEX · decisione 2026-12-29 · quotazioni 2026-12-29 · registro 2026-12-30 · FLEX_DECISION_OR_QUOTES_NOT_CURRENT

## Supervisione GitHub

Stato DEGRADED · 1/7 aggiornati senza blocco del motore · 12 ordini controllati.

| Motore | Seduta dovuta | Provenienza ultimo NAV | Sedute mancanti | Blocco |
|---|---|---|---|---|
| alpha_v2 | 2026-12-30 | LIVE_PAPER · stima del 2026-12-29 | — · precedenti MISSING_UNVERIFIABLE 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-28 | FLEX_DECISION_OR_QUOTES_NOT_CURRENT |
| confidence70 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| ensemble40 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| etf_pac | 2026-12-30 | LIVE_PAPER | — | — |
| hybrid_v66 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| robust | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |
| top5_mom10 | 2026-12-30 | LIVE_PAPER | MISSING_UNVERIFIABLE 2026-12-30 | — |

### Esecuzioni

Il runner del report è attivo. La capacità residua del pool GitHub non è esposta.

| Workflow | Ultimo esito | In corso | Nuovi tentativi e avvii manuali nelle ultime 24 ore |
|---|---|---|---|
| datahub-equity-pairs | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52771865605) | 1 | 3 |
| datahub-parallel | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52768479674) | 1 | 3 |
| eod-recovery | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52882497179) | 1 | 0 |
| equity-synchronized-cycle | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52776238441) | 1 | 3 |
| market-data-monitor | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52882445446) | 0 | 0 |
| operational-report | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52871816185) | 1 | 0 |
| pac-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52870523822) | 0 | 0 |
| pac-native-exact | [failure](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52872277544) | 0 | 0 |
| v4-exact-forward | [success](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52870733946) | 0 | 2 |

Campione di 12 esecuzioni per workflow. Gli avvii includono le richieste automatiche.

### Anomalie

- robust LAGGING
- ensemble40 LAGGING
- top5_mom10 LAGGING
- confidence70 LAGGING
- hybrid_v66 LAGGING
- alpha_v2 FLEX_DECISION_OR_QUOTES_NOT_CURRENT
- pac-native-exact failure
- QUARANTINE_NOT_ALIGNED
- QUARANTINED 3
- DATAHUB_NOT_READY

## Infrastruttura

- **cohort**: {"engine_outcomes": {"alpha_v2": {"approximate_orders": 10, "execution_mode": "PAPER_FLEX_PREVIOUS_VERIFIED_CLOSE", "financial_session": "2026-12-30", "status": "OK", "strict_execution_parity": false}, "confidence70": {"status": "OK", "strict_execution_parity": false}, "ensemble40": {"status": "OK", "strict_execution_parity": false}, "hybrid": {"status": "OK", "strict_execution_parity": false}, "robust": {"status": "OK", "strict_execution_parity": false}, "top5_mom10": {"status": "OK", "strict_execution_parity": false}}, "frozen_symbols": {}, "paper_flex_enabled": true, "quarantine_current": true, "real_money_orders": 0, "release_blocker": null, "release_commit_time_utc": "2026-12-07T11:11:57+00:00", "release_publication_verified": true, "released": true, "session": "2026-12-29", "start_session": "2026-12-08", "status": "COMMON_RELEASE_SEALED", "strict_execution_parity": false, "total_initial_eur": 60000}
- **release**: {"meaning": "CASH_EPOCH_RELEASE_NOT_TRADE_AUTHORIZATION", "released_at_utc": "2026-12-07T11:11:54.093624+00:00", "start_session": "2026-12-08"}
- **monitor**: {"finished_at_utc": "2026-12-31T01:57:40.982253+00:00", "quote_counts": {"INDICATIVE_INTRADAY": 76, "INDICATIVE_POST_CLOSE_PENDING_EOD": 571, "LAST_REPORTED_QUOTE_OUTSIDE_VENDOR_SESSION": 121, "PENDING_PROVIDER_ERROR": 2, "STALE_DURING_REPORTED_SESSION": 3}, "schedule_target_seconds": 900, "seconds_since_previous_snapshot": 15692.47543, "symbols_requested": 773}
- **datahub**: {"comparison_counts": {"MATCH": 440}, "financial_parity": "NOT_TESTED", "finished_at_utc": "2026-12-30T14:20:27.783534+00:00", "fx_expected": 14, "fx_received": 14, "legacy_portfolios": {"alpha_v2": "PENDING", "confidence70": "PENDING", "ensemble40": "PENDING", "etf_pac": "PENDING", "hybrid_v66": "PENDING", "robust_allocation": "PENDING", "top5_mom10": "PENDING"}, "native_coverage": {"received": 428, "requested": 428}, "reference_session": "2026-12-29", "same_vendor": true, "session": "2026-12-29", "state": "EXECUTION_BLOCKED"}
- **producer**: {"calendar_unverified": ["AXISBANK.NS", "BAJFINANCE.NS", "BHARTIARTL.NS", "ETERNAL.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "KOTAKBANK.NS", "LT.NS", "RELIANCE.NS", "SBIN.NS", "TCS.NS"], "decision_session": "2026-12-30", "frozen_symbols": {"1120.SR": {"expected": "2026-12-30", "observed": "2026-12-29"}, "1180.SR": {"expected": "2026-12-30", "observed": "2026-12-29"}, "AAL.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ABBN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ALC.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ALV.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "AZN.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BA.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BARC.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BAS.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BATS.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BAYN.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BBVA.MC": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BMW.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BN.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BNP.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "BP.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "CABK.MC": {"expected": "2026-12-30", "observed": "2026-12-29"}, "CFR.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "CPG.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "CS.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DANSKE.CO": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DBK.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DG.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DGE.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DHL.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DSV.CO": {"expected": "2026-12-30", "observed": "2026-12-29"}, "DTE.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "EL.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ENEL.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ENGI.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ENI.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ENR.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "EOAN.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "EQNR.OL": {"expected": "2026-12-30", "observed": "2026-12-29"}, "FER.MC": {"expected": "2026-12-30", "observed": "2026-12-29"}, "GALD.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "GIVN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "GLE.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "GMAB.CO": {"expected": "2026-12-30", "observed": "2026-12-29"}, "HEIA.AS": {"expected": "2026-12-30", "observed": "2026-12-29"}, "HLN.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "HO.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "HOLN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "HSBA.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "IBE.MC": {"expected": "2026-12-30", "observed": "2026-12-29"}, "IMB.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "INGA.AS": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ISP.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "KNEBV.HE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "LLOY.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "LONN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "LR.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "LSEG.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "MBG.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "MC.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NDA-FI.HE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NESN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NG.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NOKIA.HE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NOVO-B.CO": {"expected": "2026-12-30", "observed": "2026-12-29"}, "NWG.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ORA.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "PRX.AS": {"expected": "2026-12-30", "observed": "2026-12-29"}, "PRY.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RACE.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "REL.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RHM.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RIO.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RKT.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ROP.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RR.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "RWE.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SAF.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SAN.MC": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SAN.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SAP.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SCMN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SDZ.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SGO.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SHEL.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SIE.DE": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SIKA.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SREN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SSE.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "STAN.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "SU.PA": {"expected": "2026-12-30", "observed": "2026-12-29"}, "TSCO.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "UBSG.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}, "UCG.MI": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ULVR.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "UMG.AS": {"expected": "2026-12-30", "observed": "2026-12-29"}, "VOD.L": {"expected": "2026-12-30", "observed": "2026-12-29"}, "ZURN.SW": {"expected": "2026-12-30", "observed": "2026-12-29"}}, "last_verified_shared_input": {"bytes": 14533720, "decision_session": "2026-12-30", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-31T00:45:38.439468+00:00", "roster_recorded_date": "2026-12-30", "roster_sha256": "b638332e25c60909be7aae05f1d0d850cadf783c6a6149b94d35c2bbc029f77e", "schema": 1, "sha256": "24986c044733c61682077d23e38b7db8a13b04e33cc13263c4e361ea1d64e66d"}, "requested_session": "2026-12-30", "sector_metadata_carry_audit": [{"country": "canada", "currency": "CAD", "effective_date": "2026-12-10", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CORP LTD", "policy": "CARRY_KNOWN_SECTOR_ONLY_FOR_IDENTICAL_LISTING_METADATA", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "27759dadf5e103473a213340767bd7a516fc7ded6ed1f5bab22ae6dc8e14662e", "raw_sector": "Other", "symbol": "BN.TO"}, {"country": "canada", "currency": "CAD", "effective_date": "2026-12-11", "effective_sector": "Financials", "issuer_name": "BROOKFIELD CLASS A", "policy": "REVIEWED_TSX_BN_G16237102_20261211", "prior_effective_date": "2026-12-09", "prior_roster_sha256": "d8f88310591d6a9d8d1e9225a88872c52b45987a36532c38dd03f7ecdb6b0041", "raw_roster_sha256": "285e71d7d36e414f21627d5c56671bd5056f9932736af4637088a8f41d4c5843", "raw_sector": "Other", "symbol": "BN.TO"}], "shared_input": {"bytes": 14533720, "decision_session": "2026-12-30", "frame_count": 440, "lossless_roundtrip_verified": true, "path": "shared_inputs/latest.zip", "recorded_at_utc": "2026-12-31T00:45:38.439468+00:00", "roster_recorded_date": "2026-12-30", "roster_sha256": "b638332e25c60909be7aae05f1d0d850cadf783c6a6149b94d35c2bbc029f77e", "schema": 1, "sha256": "24986c044733c61682077d23e38b7db8a13b04e33cc13263c4e361ea1d64e66d"}, "shared_input_status": "PUBLISHED_LOSSLESS", "signal_engine_error": null, "signal_engine_status": "SIGNAL_READY", "stale_adjusted_symbols": []}
- **shadow_comparison**: {"expected_flex_divergence": false, "formal_parity_certified": false}
- **quarantine**: {"checked_at_utc": "2026-12-30T14:39:59.575383+00:00", "coverage": 440, "reference_sha256": "ac952514836d1c750947750477406f7c82e136fde931307e696eabbda65b6294", "required": 440, "session": "2026-12-29", "symbols": ["9618.HK", "CPG.L", "VOD.L"]}
- **pac_shadow**: {"authoritative": false, "real_broker_orders": 0, "reason": "UNVERIFIED_TAIL_bond", "status": "BLOCKED"}

## Note
- Le sessioni non allineate non sono confrontabili. Nessun NAV storico è dichiarato corrente.
- Alpha FLEX: ordini stimati cumulativi 10
- Parità integrale non certificata. Nessun ordine reale.

## Errori di acquisizione

- Nessuno
