# Atlas Global Predictive Alpha V2

## Stato

Implementati il controllo della baseline recuperata e l'adattatore di sola lettura per il ranking di ricerca. La classifica del 1° dicembre 2026 è stata calcolata sui 300 titoli dell'universo ampliato. L'attivazione PAPER richiede un replay indipendente, la validazione dei prezzi e del calendario, la riconciliazione contabile e una revisione esplicita. Il workflow di questo ramo esegue test con fixture sintetiche.

### Origine della strategia

Il commit `166747349ca356bd7e8957086f6c84f99e6f745d` fornisce i sorgenti recuperati, la configurazione `risk=free`, gli hash e il confronto storico. Il manifest riporta una parità ottenuta durante il recupero. Il dataset privato necessario per ripeterla in questo workspace è ancora indisponibile. [Materiale recuperato](recovered/README.md)

Il CSV recuperato riporta un CAGR del 14,958286%, un drawdown massimo del −30,313418% e 604 ordini nel periodo completo. In quella tabella il confronto SPY usa esposizione allineata e rendimento lordo. Per verificare anche il dato SPY buy and hold netto della specifica servono la sua serie e le sue ipotesi contabili.

```sh
python -m research.global_predictive_alpha_v2.recovered_audit baseline
```

Il comando verifica gli SHA-256 dei cinque file indicati dal manifest e del CSV pubblicato. L'opzione `--seed /percorso/Atlas_V2_Replay_Seed.npz` verifica anche dimensione e SHA-256 del file privato. Per ripetere il confronto esatto delle 3.478 righe NAV usare i comandi in `recovered/README.md` con Python 3.13.5 e le versioni dichiarate. Il seed verifica il replay numerico. La verifica indipendente dei prezzi raw e dei cambi richiede gli archivi originali.

## Verificare i file del backtest originale

Usare Python 3.11 o successivo. Tenere sorgente e dati con diritti di distribuzione non accertati in una cartella di lavoro privata. Il controllo calcola gli SHA-256 dei file senza eseguirli.

Preparare `evidence.json` nella stessa directory del materiale. I ruoli obbligatori sono `source`, `configuration` e `frozen_inputs`. Si possono usare archivi per blocchi di più file e aggiungere i CSV come ruoli separati. Ogni voce richiede il percorso relativo, l'hash SHA-256 atteso e la provenienza. Sostituire i segnaposto nell'esempio con le informazioni del run originale.

```json
{
  "schema": 1,
  "study": "ATLAS_GLOBAL_PREDICTIVE_ALPHA_V2",
  "files": {
    "source": {"path": "source.zip", "sha256": "<64 caratteri esadecimali>", "origin": "<commit, archivio o riferimento verificabile>"},
    "configuration": {"path": "configuration.json", "sha256": "<64 caratteri esadecimali>", "origin": "<configurazione del run di riferimento>"},
    "frozen_inputs": {"path": "inputs.zip", "sha256": "<64 caratteri esadecimali>", "origin": "<fonti, date e versione>"}
  }
}
```

```sh
python -m research.global_predictive_alpha_v2.preflight evidence /percorso/evidence.json
```

`ARTIFACT_INTEGRITY_VERIFIED` attesta la corrispondenza dei file con il manifesto fornito. La provenienza e la riproducibilità si verificano confrontando le fonti e rilanciando il backtest con i medesimi input. Un prerequisito mancante o incoerente restituisce `BLOCKED_PREFLIGHT` e codice di uscita 2.

## Verificare l'archivio condiviso

Estrarre `forward/latest_status.json` e `forward/shared_inputs/latest.zip` dallo **stesso commit fissato** del ramo Confidence70. Registrare quando il consumatore ha acquisito i due file. Il cutoff deve essere l'istante effettivo della decisione che si intende controllare. Scegliere seduta e hash del roster attesi a partire dal riferimento applicabile a quella decisione.

```sh
python -m research.global_predictive_alpha_v2.preflight shared-input \
  --status /percorso/latest_status.json \
  --bundle /percorso/shared_inputs/latest.zip \
  --session "$ALPHA_SESSION" \
  --observed-at "$ALPHA_INPUT_OBSERVED_AT_UTC" \
  --cutoff "$ALPHA_DECISION_CUTOFF_UTC" \
  --roster-sha "$ALPHA_EXPECTED_ROSTER_SHA256"
```

Il controllo verifica seduta, SHA-256, dimensione e integrità ZIP, accordo fra descrittore e manifesto, timestamp di osservazione, vintage del roster e frame per ciascuno dei 300 simboli attivi. I frame aggiuntivi, ad esempio benchmark o posizioni già detenute, restano distinti dal roster. I conteggi per paese sono quelli attestati dal produttore. La deduplicazione a livello di emittente e la freschezza dei singoli prezzi richiedono i rispettivi audit. Il timestamp del produttore e il timestamp di disponibilità osservata dal consumatore sono registrati distintamente.

## Ranking di ricerca sul pacchetto condiviso

Per verificare le dipendenze specifiche del V2 usare `python -m research.global_predictive_alpha_v2.recovered_audit shared-readiness` con gli stessi argomenti del comando precedente. Con `--rank`, un pacchetto che supera i controlli può generare una classifica JSON in sola lettura. Il calcolo richiede un runtime compatibile con le dipendenze recuperate.

- Il controllo confronta le partizioni del roster con lo stato pubblicato. Per il benchmark richiede SPY, EFA ed EEM. Verifica gli audit di calendario, la corrispondenza delle sedute previste e osservate e lo stato FX.
- Il calcolo usa il calendario SPY, gli orari di osservazione dei frame, le chiusure rettificate e il cambio della stessa data. Il cambio è espresso in unità di valuta locale per euro. Il moltiplicatore del feed normalizza le quotazioni in unità minori. Le lacune storiche possono produrre fattori indisponibili. Il valore riportato dopo il riempimento di massimo cinque sedute viene usato solo per le feature, come nella preparazione recuperata.
- La classifica riusa la regressione Huber recuperata e applica il peso 50/50 sul percentile Huber e sul percentile della media dei due momentum grezzi. L'ordine alfabetico del ticker risolve i pari merito nell'universo live sperimentale. La classifica riguarda soltanto la seduta e i dati verificati. L'adattatore produce osservazioni di ricerca, senza transazioni o scritture su registri.
- Sul pacchetto reale del 30 novembre ci sono 381 frame e tutti i 300 simboli attivi. Senza evidenze aggiuntive, l'assenza di EFA ed EEM e i calendari non verificati di 12 titoli NSE producono `BLOCKED_SHARED_INPUT`.

### Aggiungere prove per una seduta

Per una verifica offline si può passare `--research-inputs /percorso/evidence.json`. Tenere il manifesto e le risposte originali dei fornitori in una cartella privata. Per ogni file usare il percorso relativo, l'hash SHA-256, l'URL effettivo e il timestamp UTC di acquisizione. Il timestamp deve provenire dalla registrazione della raccolta. Un hash verifica i byte acquisiti, mentre la disponibilità a una certa ora si dimostra con i registri di acquisizione. Un dato raccolto in seguito è utilizzabile per un'analisi retrospettiva con cutoff successivo.

```json
{
  "schema": 1,
  "session": "2026-12-01",
  "files": {
    "EFA": {
      "path": "EFA.json",
      "sha256": "<hash dei byte scaricati>",
      "observed_at_utc": "<timestamp UTC effettivo di acquisizione>",
      "url": "https://query2.finance.yahoo.com/v8/finance/chart/EFA?interval=1d&period1=1727740800&period2=1796169600"
    }
  }
}
```

Le voci ammesse sono `EFA`, `EEM` e `NSE_CM`. EFA ed EEM integrano soltanto serie assenti dal pacchetto. Il bollettino `NSE_CM` attesta una singola seduta per i titoli già presenti nell'archivio, purché mercato, valuta e chiusura coincidano. Il ranking continua a usare le quotazioni del pacchetto per questi titoli. L'archivio e il suo report vengono solo letti.

### Verifiche svolte

- Suite locale di preflight, controllo del workflow con `actionlint` e verifiche numeriche sintetiche. I casi coprono integrità e data delle fonti, corrispondenza delle chiusure, regressione Huber con outlier, blend dei momentum, invarianza rispetto a righe future, uso del ranking precedente, EUR e quotazioni in unità minori, commissioni, slippage, compensazione delle minusvalenze, bollo e NAV liquidabile. Per ripeterli installare `recovered/requirements.txt` nell'ambiente Python 3.13.5 e usare `python -m unittest discover -s research/global_predictive_alpha_v2/tests -v`.
- Archivio reale del **30 novembre 2026**, verificato in lettura dal commit `66274e922e1f3c6a980cbcc9171cea8e7dfe3134`. Roster 100 USA e 200 non-USA, copertura di tutti i 300 simboli, 381 frame. L'osservazione usata per la prova è quella del controllo retrospettivo del 2 dicembre, senza anticipare la disponibilità storica. [Stato Confidence70 del 30 novembre](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/66274e922e1f3c6a980cbcc9171cea8e7dfe3134/strict_shadow/v4_exact_source/forward/latest_status.json)
- Sul commit `c3304b13542358c5037c0bb98400d0e797cfd7d4` il controllo ha bloccato l'uso del pacchetto precedente per il 1° dicembre. Il produttore aveva segnalato chiusure locali obsolete e il nuovo descrittore era assente. [Stato prima della pubblicazione](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/c3304b13542358c5037c0bb98400d0e797cfd7d4/strict_shadow/v4_exact_source/forward/latest_status.json)
- Sul successivo archivio ufficiale del **1° dicembre 2026** (383 frame, SHA-256 `a73c5ac0d37ff123c7f0fbb35eb921e564f98805bc9cadca35d3b192754a55ac`), la prova retrospettiva del 2 dicembre alle 19:02 UTC ha prodotto `RESEARCH_RANKING_COMPUTED` con 300 titoli classificati su 300. Le evidenze di ricerca hanno integrato EFA ed EEM da Yahoo Finance e confermato 11 chiusure con il bollettino ufficiale NSE. Il risultato copre una seduta e usa l'universo sperimentale 100 USA più 200 extra-USA. [Stato Confidence70 pubblicato](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/04756938059c8130cd8f6042b0b81dec81edcd4f/strict_shadow/v4_exact_source/forward/latest_status.json) · [Bollettino NSE](https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_20261201_F_0000.csv.zip)

## Criteri per proseguire

1. Riprodurre il run originale con l'universo storico USA100 più Global200, i relativi vintage e le ipotesi contabili recuperate. Confrontare segnali, ordini e serie NAV prima delle metriche aggregate.
2. Misurare separatamente il passaggio a USA100 più non-USA200. Verificare calendari, prezzi segnale/esecuzione/valorizzazione, FX, corporate actions e riconciliazione del registro. La disponibilità del pacchetto è uno dei controlli, insieme alla validità della singola osservazione.
3. Eseguire sensibilità e confronti a parità di ipotesi in ambiente di ricerca. Fissare serie, benchmark e perimetro di valutazione prima della revisione dei risultati.
4. Predisporre un ramo PAPER e l'aggancio al report giornaliero unico dopo la revisione economica e operativa. Configurazioni, portafogli e registri dei motori esistenti sono fuori dal perimetro di questo ramo.

## Osservazione con dati correnti

Il ramo dedicato `atlas-global-alpha-v2-live-paper` usa il ranking recuperato sull'ultima seduta XNYS conclusa. L'osservatore legge uno snapshot Confidence70 fissato a un commit e convalida i prezzi di chiusura, il cambio e il roster. Se necessarie acquisisce le serie EFA ed EEM e il bollettino NSE. Pubblica solo la classifica sintetica e le impronte delle fonti. Le risposte dei fornitori restano temporanee.

```sh
python -m pip install -r research/global_predictive_alpha_v2/live-requirements.txt
python -m research.global_predictive_alpha_v2.live_observer
```

`alpha_v2_live/latest.json` è il report usato da Atlas Android. Il conto virtuale è inizializzato con 10.000 euro. In questa fase si registrano i segnali e si attende la validazione delle esecuzioni e della contabilità prima di simulare ordini. Se manca la nuova seduta, lo stato è `WAITING_FOR_INPUT` e la data separata dell'ultima classifica disponibile rimane visibile. Il primo segnale verificato di ogni seduta è conservato sotto `alpha_v2_live/signals`. Il runner rifiuta di retrocedere rispetto all'ultima seduta richiesta.

`signal.ranking` contiene tutti i titoli del roster con posizione, score e percentili Momentum e Huber. Posizione e score sono nulli se i dati non bastano per classificare un titolo. Per un segnale già archiviato in formato top 10, il report aggiunge la classifica completa se coincidono seduta, impronte del roster e del pacchetto, copertura e primi dieci risultati. La data e le fonti della verifica aggiuntiva sono in `ranking_verified_at_utc` e `ranking_evidence`.

Quando disponibili, le righe della classifica includono un andamento percentuale sulle ultime 20 chiusure osservate, o meno quando la serie è più breve. La serie è ribasata a zero sulla prima chiusura rettificata in valuta locale e termina sulla chiusura locale verificata per il segnale. La fonte è lo stesso archivio già verificato per il ranking. Il report pubblica variazioni percentuali, con le date effettive, senza valorizzare i prezzi assoluti.

Il workflow `atlas-alpha-v2-observe.yml` gira sui push del solo ramo dedicato, inclusi gli aggiornamenti di `alpha_v2_live/trigger.json`. GitHub Actions esegue le pianificazioni cron dal ramo predefinito. Il runner su questo ramo può quindi essere risvegliato da uno scheduler esterno tramite quel file. Il risultato viene salvato con un unico commit del ramo di osservazione.

## Alpha V2 PAPER forward

The Alpha branch activates virtual execution with `alpha_v2_live/execution.json`.
The Git publication time of that file is the activation cutoff. The account
carries forward the observation balance and waits for a verified signal
computed after activation. Starting this workflow again preserves the ledger.

Each decision pins its Confidence70 producer commit and shared ZIP hash.
The ranking is unchanged. The plan reserves the cash amount of each buy and
fixes the quantity of each sell with the latest verified references. Sale
proceeds are available to later plans once the sale is recorded. Buy quantity
is calculated at execution, with the frozen budget including fees and slippage.
The original concentration trigger, Top 10 entry and rank persistence rules
apply. This forward sizing convention differs from historical sizing with the
future execution-day prices.

Plans are published on the Alpha branch before the eligible local close.
A five-minute publication margin and a 35-minute delay before acquisition
allow for data publication. The runner matches the exact local date, quote
denomination, positive price and volume. It records the target close time,
acquisition and processing times, quote hash, price, exchange rate, fees and
taxes. A late plan moves to a later close. A missing verified bar leaves the
order pending and ends the attempt after four days. Re-running a settled order
leaves cash and positions unchanged. An exchange without a verified execution
calendar or an unapplied corporate action raises a diagnostic. Corporate
actions currently require reconciliation, and missing prices never write off
a position. The stamp duty proxy is kept as a liability in the estimated net NAV.

From the Alpha branch root, the default command requires Git history and reads
the published Confidence70 inputs. For local testing, use the test suite or
a separate fixture-based repository.

```bash
python -m pip install -r research/global_predictive_alpha_v2/live-requirements.txt
python -m unittest discover -s research/global_predictive_alpha_v2/tests -v
```
