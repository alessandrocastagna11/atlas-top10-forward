# Atlas Global Predictive Alpha V2

## Stato

Implementato il controllo preliminare di ricerca. L'attivazione PAPER richiede una replica documentata, la validazione dei prezzi e del calendario, la riconciliazione contabile e una revisione esplicita. Il workflow di questo ramo esegue test con fixture sintetiche.

### Origine della strategia

La ricerca nel workspace e negli alberi dei rami GitHub `research/*` non ha individuato il sorgente, la configurazione senza protezioni, i dataset congelati o i sei CSV indicati nella specifica. Sono stati controllati anche i nomi dei file e i messaggi nei commit disponibili dei rami di ricerca. Il nome *Daily V2* individua uno studio su S&P 500 con selezione per liquidità e contabilità in USD proxy. I rami Huber esaminati usano regole e insiemi di dati propri. [Daily V2](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/93231c6f959e0ddd6a9352760d1f936b7d6173f6/research_long/results_daily_v2/manifest.json) · [Huber Low Turnover](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/93231c6f959e0ddd6a9352760d1f936b7d6173f6/research_long/results_huber_low_turnover/manifest.json)

Per sbloccare la replica servono il sorgente effettivo, i parametri e le versioni delle dipendenze usate, i dati congelati e il comando del run. I CSV dei risultati aiutano a riconciliare il replay. I rendimenti riportati dal committente restano riferimenti da riprodurre.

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

### Verifiche svolte

- Suite locale di preflight con fixture sintetiche e controllo del workflow con `actionlint`. Per ripetere la suite usare `python -m unittest discover -s research/global_predictive_alpha_v2/tests -v`.
- Archivio reale del **30 novembre 2026**, verificato in lettura dal commit `66274e922e1f3c6a980cbcc9171cea8e7dfe3134`. Roster 100 USA e 200 non-USA, copertura di tutti i 300 simboli, 381 frame. L'osservazione usata per la prova è quella del controllo retrospettivo del 2 dicembre, senza anticipare la disponibilità storica. [Stato Confidence70 del 30 novembre](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/66274e922e1f3c6a980cbcc9171cea8e7dfe3134/strict_shadow/v4_exact_source/forward/latest_status.json)
- Lo stato del commit successivo `c3304b13542358c5037c0bb98400d0e797cfd7d4` segnala chiusure locali obsolete per la seduta del **1° dicembre 2026** e non contiene il descrittore di un nuovo archivio. Il controllo blocca l'uso del pacchetto precedente per la nuova seduta. [Stato Confidence70 del 1° dicembre](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/c3304b13542358c5037c0bb98400d0e797cfd7d4/strict_shadow/v4_exact_source/forward/latest_status.json)

## Criteri per proseguire

1. Riprodurre il run originale con l'universo storico USA100 più Global200, i relativi vintage e le ipotesi contabili recuperate. Confrontare segnali, ordini e serie NAV prima delle metriche aggregate.
2. Misurare separatamente il passaggio a USA100 più non-USA200. Verificare calendari, prezzi segnale/esecuzione/valorizzazione, FX, corporate actions e riconciliazione del registro. La disponibilità del pacchetto è uno dei controlli, insieme alla validità della singola osservazione.
3. Eseguire sensibilità e confronti a parità di ipotesi in ambiente di ricerca. Fissare serie, benchmark e perimetro di valutazione prima della revisione dei risultati.
4. Predisporre un ramo PAPER e l'aggancio al report giornaliero unico dopo la revisione economica e operativa. Configurazioni, portafogli e registri dei motori esistenti sono fuori dal perimetro di questo ramo.
