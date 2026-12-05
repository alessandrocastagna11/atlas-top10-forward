# Inventario fonti, licenze e costi

Stato verificato dal repository e dai report al 5 dicembre 2026. Prezzi commerciali, diritti di memorizzazione, derived data e redistribuzione richiedono conferma scritta per piano, exchange e territorio. Nessun acquisto e nessuna quota commerciale verificata. Il campo costo è un vincolo di onboarding.

| Fonte | Copertura e funzione | Vincoli e verifica |
| --- | --- | --- |
| Yahoo Finance | Azioni, ETF, indici, FX, storico daily e quote indicative globali. Raw, adjusted e azioni societarie presenti nel percorso Chart. | Operativo nel legacy. Host alternativi appartengono alla stessa fonte. Quota, SLA e autorizzazione alla redistribuzione commerciale non dimostrati. https://legal.yahoo.com/us/en/yahoo/terms/otos/ |
| EODHD | Candidato multi-exchange EOD. Endpoint EOD con close e adjusted close, endpoint separati per split e dividendi. | Adattatore per listing esplicito verificato con trasporto simulato. Copertura dei 750, quota, costi e licenza da qualificare con piano e credenziali autorizzati. https://eodhd.com/financial-apis/ |
| Twelve Data | Candidato multi-asset e multi-exchange, con time series e accesso dipendente dal piano. | Diagnostico legacy. Validare serie raw/adjusted e corporate actions per sessione e diritto di visualizzazione. https://twelvedata.com/pricing |
| FMP | Candidato per equity EOD, soprattutto la diagnostica USA esistente. | Verificare identità listing, adjusted, split/dividendi, limite e licenza. https://site.financialmodelingprep.com/developer/docs |
| Massive | Candidato per azioni USA e altre classi con sottoscrizioni distinte. | Diagnostico legacy. Qualificare adjusted per split e verificare esplicitamente dividendi. https://massive.com/pricing |
| Stooq | Candidato per storico di mercati selezionati. | Identità, adjustment basis, condizioni commerciali e diritti da verificare prima di ogni uso. https://stooq.com/ |
| Exchange ufficiali | Fonti di riferimento per calendari, listing, sospensioni e corporate actions. | Licenze e costi market data dipendono da venue e uso. NSE da certificare sugli avvisi e sul calendario ufficiale. https://www.nseindia.com/resources/exchange-communication-holidays |
| BCE | Reference rates EUR e tassi BCE. | FX fixing diagnostico legacy. Il fixing BCE e il close Yahoo usano orari diversi. https://data.ecb.europa.eu/ |
| FRED e ALFRED | AAA, BAA, GS10 e vintage ove disponibili. | Ottenere gli stessi identificativi. Verificare le condizioni di Moody's per AAA/BAA. https://fred.stlouisfed.org/legal/ |
| U.S. Treasury | Curve e tassi ufficiali, fonte candidata per verifica GS10. | Provare equivalenza tra costruzione mensile, vintage, calendario e rounding. https://home.treasury.gov/resource-center/data-chart-center/interest-rates |
| Ken French | RF e sei portafogli size/value originali PAC. | Pubblicazione ritardata. Misurare disponibilità per vintage, qualificare licenza. https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html |
| CompaniesMarketCap | Capitalizzazioni osservate in USD, crosswalk del legacy, storico locale di osservazioni. | Copertura parziale. Valutare stabilità, autorizzazione, frequenza consentita e diritti prima di distribuire. https://companiesmarketcap.com/ |

Per EODHD, la mappa deve essere approvata con ticker, MIC, valuta e unità dello stesso listing. Serve verifica indipendente di tali metadati, raw contro raw, trattamento split, dividendi ordinari e straordinari, confronti di livelli adjusted e rendimenti sullo stesso calendario. La diagnostica esistente richiede 60 sedute e differenze assolute di rendimento massima ≤0,005 e mediana ≤0,0005. È un primo filtro. Completare confronto delle azioni societarie, autorizzazioni e continuità del fattore prima di abilitare decisioni. Il token è fornito al costruttore da un secret store quando disponibile. Non inserirlo in URL pubblici, report o log. Il ramo non configura fallback attivo.

Per PAC, il credit spread originario è BAA meno AAA. Il term spread usa GS10 meno il RF French annualizzato. La breadth usa i sei portafogli originali. Fonti Treasury o proxy ETF richiedono un test separato di equivalenza. Mantenere separati dati originali, presenza/ritardo delle singole serie e Macro Keyless Shadow. L'indisponibilità di una serie richiesta lascia la macro in stato degradato.
