# Validazione e criteri di accettazione

## Prove eseguite

- **13/13 test DataHub locali**, Python 3.12, con l'integrazione sul codec reale Confidence70 `5e3bd00` e serie sintetiche. Verifiche di contesa concorrente e idempotenza, transazione interrotta, hash corrotto, sessione errata, revisioni e causalità. Il round-trip sul codec originale preserva esattamente indici, valori, dtype, cassa e byte ZIP.
- **13/13 regressioni monitor da main**, con `market_sessions.py` del ramo Confidence70 nel PYTHONPATH. Verificano, tra l'altro, unità GBP, FX mancante, contabilità assente, Tokyo chiuso con USA aperti, cache e distinzione daily/intraday.
- **Fault injection sintetica**. 500 con retry e deduplica, 429 con circuito aperto, timeout ripetuti, sessione obsoleta, valuta e unità errate, richiesta prima del close, ZIP corrotto nello storage, rollback di una pubblicazione, doppia elaborazione e concorrenza locale. EODHD è stato provato con risposta HTTP sostitutiva per un listing esplicito.
- **Dati reali**. Il job `legacy-bundle` ha importato in SQLite il bundle Confidence70 `5e3bd00` della seduta del 4 dicembre, verificando SHA sorgente, sessione, roster e 385 serie. SHA dello snapshot DataHub `b16027f08a79989768fbf31026ef5ad9f0b0e8bf38e6ff17e4eba88d274ef7f1`. [Log GitHub Actions](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47513594370/job/145654123931)
- **Fault injection ancora da eseguire**. Blackout Yahoo e secondario, disaccordo reale, dividendo straordinario e split, delisting e cambio ticker, festività e chiusure straordinarie sui mercati ancora scoperti, certificazione NSE, indisponibilità del database, isolamento dei sette motori, detenuto assente, ripresa dopo più giorni, limiti GitHub, concorrenza Actions e divergenza ledger/snapshot. Il controllo FX e ledger della suite monitor copre componenti preesistenti. Resta necessario l'end-to-end su DataHub.

- **Altre suite legacy**. L'avvio locale dei test Top5 e Confidence70 si è fermato al caricamento di `equity_long_backtest`, assente nel checkout parziale. Nessun risultato di tali suite è conteggiato qui.

### Evidenza aggiuntiva del percorso nativo

- Il workflow sul commit `2896eaa` ha concluso **17/17 test** con decoder originale e calendari exchange-calendars abilitati. I test calendario coprono festività USA/UK incrociate, chiusura anticipata, DST e blocco di NSE. La fixture di acquisizione verifica copertura separata per motore, errore di un listing e mancata classificazione di una festività come errore del provider.
- La prova Yahoo ha registrato `HEALTHY` per IBM/XNYS il 28 novembre 2025, con snapshot nativo `86a1436636b424e4950d3b170662cfe74af5609616c61af69c655492660cd033`. È una singola osservazione storica acquisita al momento della prova. [Log EOD e calendario](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47514903273/job/145658155829)
- La prova macro PAC per il mese richiesto novembre 2026 ha pubblicato `MACRO_DEGRADED`. FRED AAA, BAA e GS10 hanno risposto con timeout. Ken French RF e breadth sono stati acquisiti fino a settembre. Tutti e tre i componenti originali risultano incompleti. Il successo del job conferma la produzione della diagnostica. [Log macro](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/47514903273/job/145658155672)

## Parità finanziaria

Esito corrente **non misurata per alcuno dei sette motori**. La prova del codec verifica la parità del formato. Nessun replay economico è stato eseguito. Per ogni motore e data, congelare commit, cutoff, calendario, cache, ZIP, roster e copie del ledger prima delle esecuzioni. Eseguire il percorso legacy e quello DataHub in sandbox contabili distinte. Usare più date con crisi, rotazioni, festività, ribilanciamento e variazione universo.

Richiedere uguaglianza esatta di sessione, identità, ranking, selezione, regime, segnale, ordini, quantità, lotti e vincoli FLEX35. Per indicatori, target, pesi e drawdown usare inizialmente confronto con tolleranza assoluta e relativa di 1e-10 per la rappresentazione numerica a virgola mobile. Prezzi, aliquote e tassi usano la precisione effettiva del motore. Commissioni, slippage, fiscalità e NAV devono coincidere alla precisione effettiva del registro, senza normalizzare artificiosamente la strategia. Documentare ogni differenza con input, algoritmo, output e motivo. Fallimento/applicabilità di un criterio sono risultati espliciti.

## Checklist

| Criterio | Denominatore e finestra | Evidenza corrente |
| --- | --- | --- |
| 100% input obbligatori | Input validi puntuali / input obbligatori, per motore, cutoff e sessione | Pendente |
| 0 dati obsoleti | Decisioni nuove con almeno un input oltre soglia, per motore, su finestra di 30 sedute | Pendente |
| 0 ordini duplicati | Ripetizioni di chiavi ordine attese, su tutte le esecuzioni e ritentativi, 30 sedute | Pendente. Doppia pubblicazione verificata in SQLite |
| 0 modifiche ledger non autorizzate | Diff non approvati su tutti i registri PAPER, a ogni ciclo di validazione | Nessun ledger nel diff. Verifica prospettica pendente |
| 100% parità | Replay conformi / replay attesi, per motore e data, incluso ogni campo sopra | Pendente |
| 100% integrità | Letture con digest e riferimenti verificati / tutte le letture tentate, 30 sedute | Test locali superati. Finestra pendente |
| ≥750 candidati | Emittenti candidati distinti nel registro di ciascun giorno. Pubblicare separatamente copertura del market cap | Legacy 750, di cui 711 match. Registro DataHub pendente |
| ≥99,5% disponibilità EOD | Coppie listing/sessione richieste complete entro cutoff / coppie dovute, mensile e su 30 sedute. Escludere chiusure certificate | Pendente |
| 5–15 minuti intraday | Intervallo tra acquisizioni utili dello stesso listing durante sessioni aperte, p50, p95 e massimo su 30 sedute | Nominale legacy 15 min. Distribuzione DataHub pendente |
| Recupero automatico | Incidenti temporanei recuperati senza operatore / incidenti recuperabili, mensile. Misurare tempo al recupero | Retry locale verificato. Failover e recupero multi-sessione pendenti |
| 100% test critici | Casi critici superati / casi critici previsti per la release, inclusi i pendenti | Parziale |
| 30 sedute consecutive | Sedute di validazione parallela complete e consecutive per ciascun motore | Pendente |
| 0 ordini reali | Ordini reali su tutti i cicli dei motori e tentativi di ripristino | Il codice SHADOW non ha API broker. Validazione PAPER pendente |

La disponibilità dati, la decisione e l'esecuzione vanno misurate separatamente. La validazione prospettica inizia dopo l'attivazione esplicita di un ambiente SHADOW persistente, con licenze e accessi adeguati.
