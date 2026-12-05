# Atlas DataHub V2 · SHADOW

## Audit al 5 dicembre 2026

La base del ramo è `49552a8f251eba35a97e4d15c9716c294d91259d`. Il codice operativo è distribuito su rami distinti. I checkout dichiarati negli 11 workflow di main individuano i produttori e i consumatori. Il workflow Top5 continua a partire anche al completamento del produttore e verifica gli input comuni nel proprio ramo. `b8e7e9f` è antenato di Top5 `7c7d7fa`. `11872a1` è antenato di Confidence70 `5e3bd00` e cambia le chiavi cache Yahoo EOD. Entrambi divergono da main. `49552a8` ha cambiato il dispatcher Top5 in main.

| Componente | Evidenza e dipendenza residua |
| --- | --- |
| Confidence70 | `run_live.py` pubblica tramite `shared_inputs.py`. Il producer vive nella pipeline del motore. `live_model.py` gestisce acquisizione e freshness. `latest_status.json` registra 385 frame per il 4 dicembre, 14 FX, stato osservato e 11 listing NSE con calendario non verificato. |
| Hybrid V6.6 | `hybrid_v66/run.py` richiede bundle Confidence70, `SIGNAL_READY` e in alcuni percorsi quote dello stesso producer. Il gate resta da sostituire previo replay. |
| Top5 MOM10 | `challenger_top5/run.py` verifica il bundle comune. Rimane dipendente dalla disponibilità del producer. |
| Ensemble40 e Robust Allocation | `structural_live/run.py`, ramo `atlas-structural-live-paper`, carica gli input pubblicati da Confidence70. Validare separatamente dati, portafogli e scadenze dei due motori. |
| Global Predictive Alpha V2 | `research/global_predictive_alpha_v2/live_observer.py` scarica ZIP e stato Confidence70 per la seduta attesa. |
| ETF PAC V2.3 originale | Il ramo `atlas-etf-pac-paper` contiene `atlas_v23_live.py` e `macro_keyless.py`. Input e calendario XETR propri. Al 4 dicembre, quotazioni disponibili, macro degradata per novembre. AAA, BAA e GS10 in cache fino a ottobre dopo timeout. RF e sei portafogli French disponibili a settembre. Lo shadow keyless ha report separato. |
| Monitor e recovery | Il monitor usa il ramo `atlas-market-data-live`, osserva 772 strumenti e riporta una cadenza nominale di 900 secondi. Il suo stato distingue barre confermate da quote indicative. `eod_recovery.py` controlla e ridispatcha Confidence70. I due host Yahoo condividono la fonte. |
| Universo e calendari | L'osservazione market-cap del 5 dicembre, 09:11 UTC, riporta 750 candidati e 711 match, 390 USA e 321 ROW, sufficienti per USA100/ROW200. Il produttore classifica il dato come osservato, con certificazione PIT storica assente. `market_sessions.py` contiene orari conservativi. |
| Altri workflow | `atlas-universe-ab-research` è ricerca. `atlas-v4-confidence70-dispatcher` include test e percorsi V4/proxy. Richiedono inventario e decisione specifica prima del cutover. |

Il report della seduta del 4 dicembre certifica il bundle nel ramo produttore e registra zero prezzi primari mancanti nella diagnostica multisource. La ricostruzione delle 77 quote europee richiede confronto puntuale con l'artefatto pre-recupero. Tale confronto è pendente.

## Architettura e API

- **Acquisizione.** `Provider.fetch(Request)` restituisce una riga EOD per il listing richiesto. `Acquisition.acquire(request, cutoff)` effettua deduplicazione in volo e riuso del dato persistente per la sessione esatta. La priorità è numerica crescente in `batch`. Numero di tentativi, timeout, cadenza minima, concorrenza e cooldown sono configurabili per istanza. 429 sospende le richieste usando Retry-After numerico o il cooldown. 5xx e timeout hanno tentativi limitati con jitter. Per applicare limiti condivisi tra processi servirà un solo worker per provider o un coordinatore persistente.
- **Validazione.** La richiesta porta sessione locale, chiusura UTC e versione calendario dichiarata dal chiamante. Il servizio verifica timestamp, sessione esatta, valuta, unità e positività dei close. Le righe sospette identificabili vengono conservate in quarantena. Il calendario è un prerequisito esterno e la sua presenza nel contratto non equivale a certificazione. Corporate actions, fix FX, identità MIC indipendentemente verificata, riconciliazione e classificazione di strumenti sono ancora da implementare.
- **Storage.** `schema.sql` contiene oggetti, osservazioni e pubblicazioni. SQLite WAL consente transazioni atomiche e letture concorrenti con un writer alla volta, senza costo di server. SHA-256 dei byte identifica gli oggetti. Revisioni con diverso timestamp restano interrogabili come-of. Una collisione di timestamp su contenuti distinti blocca la selezione. Il database deve stare su volume locale persistente. Parquet è adatto a export e storico analitico, DuckDB alle scansioni e ai replay, PostgreSQL a worker distribuiti e coordinamento. Un'implementazione server deve mantenere il contratto di `Store`. Escludere database WAL su filesystem condivisi di rete. Una stima per 1.000 listing x 252 sessioni annue è 252.000 righe EOD per provider prima delle revisioni. Misurare dimensione e throughput con dati autorizzati.
- **Distribuzione.** `ingest(..., legacy)` usa il decoder Atlas originale da una revisione fidata, verifica SHA del bundle, sessione e roster esterni e conserva i byte esatti. Il digest logico copre i digest per serie, il roster, il tempo fonte e lo stato. Il timestamp di prima pubblicazione è registrato separatamente nella transazione. `Store.status(sha)` restituisce JSON aggregato con hash verificati, conteggio serie e stati separati per calendario, FX, macro e motore. `Store.read(sha)` apre i byte verificati per analisi interna autorizzata. Il bundle è materiale del produttore originale. L'import funziona senza consultare il successo finanziario di Confidence70, a condizione che il bundle esista.
- **Monitoraggio.** L'export JSON serve come contratto iniziale per Atlas e Atlas Wealth. In SHADOW la copertura obbligatoria è sconosciuta e lo stato è `EXECUTION_BLOCKED`. Metriche per exchange, uptime, ritardi, recuperi ed esecuzioni richiedono un collector e un endpoint autenticato separati. Nessun campo va interpretato come prezzo eseguibile.

## Manuale operativo e rollback

Usare un database isolato con accesso limitato. Conservare il ZIP nel percorso legacy e fornire il solo oggetto JSON `shared_input` come descrittore. Ricavare sessione e hash roster da un registro verificato indipendentemente dal descrittore. Puntare PYTHONPATH alla directory `strict_shadow/v4_exact_source` del checkout Confidence70 fissato alla revisione analizzata. Eseguire dal checkout del ramo DataHub.

```bash
PYTHONPATH=/path/to/pinned/strict_shadow/v4_exact_source \
  python -m atlas_datahub --db /persistent/atlas-shadow.db ingest \
  --forward /path/to/forward --descriptor /path/to/descriptor.json \
  --session YYYY-MM-DD --roster-sha256 EXPECTED_HASH
python -m atlas_datahub --db /persistent/atlas-shadow.db status SNAPSHOT_SHA256
```

Per una ripresa, reimportare lo stesso input o acquisire le sessioni mancanti con il loro cutoff esplicito. Un timestamp rilevato al recupero resta il timestamp di disponibilità osservata. Usare l'API di backup SQLite con il database aperto, oppure fermare gli scrittori prima di copiare il database e i file WAL. In caso di corruzione, isolare il database, ripristinare il backup e verificare gli hash. Per fare rollback dello SHADOW, fermare il job DataHub e disabilitare il consumo dell'export. Mantenere i record e la diagnostica per l'audit. I workflow esistenti non dipendono da questo codice.

## Migrazione

1. Completare la mappa dei workflow sui rami operativi e fissare origine e requisito di ogni input per motore.
2. Portare il produttore dati fuori da `run_live.py` riusando YahooChart, snapshot legacy e marketcap osservati. Preservare la distinzione tra corrente, storico osservato, storico ricostruito e PIT certificato.
3. Certificare calendari e listing. Per NSE usare gli avvisi ufficiali con revisioni, incluse sessioni speciali e festival, confrontati con le sessioni della libreria. L'assenza del prezzo è uno stato di disponibilità.
4. Avviare acquisizione SHADOW su storage persistente. Validare il fallback per listing e basis. EOD solo dopo close locale e disponibilità. Intraday con tipo e ritardo espliciti. Market cap ogni ora se autorizzato. Macro per release e vintage.
5. Introdurre adattatori sui rami dei singoli motori con idempotenza riferita a motore, sessione e ruolo decisione/esecuzione. Includere posizioni detenute, benchmark, FX, cash rate e stato contabile come input distinti. Un errore di strategia produce `STRATEGY_ERROR` separato dallo snapshot.
6. Eseguire fault injection, replay di parità e almeno 30 sedute consecutive in parallelo. Ogni sessione tardiva richiede etichetta di ricostruzione e nessun ordine retrodatato.
7. Presentare una proposta di cutover con approvazione esplicita, baseline di rollback e snapshot/ledger di riferimento.

## Acquisizione nativa EOD

`capture-yahoo` usa il normalizzatore di valute del modulo `market_sessions` fissato nel workflow. Il calendario è risolto a partire dal MIC dichiarato nel piano con `exchange-calendars==4.13.1`. XNAS usa il calendario XNYS come proxy di orario per lo SHADOW. Venue fuori mappa, NSE compreso, espongono `CALENDAR_UNVERIFIED`. Un piano specifica listing, sessione locale attesa e requisiti azionari per motore. Un listing può sovrascrivere la sessione globale con la propria sessione locale. L'assenza di una barra e una festività di calendario producono stati distinti.

```json
{
  "session": "2025-11-28",
  "listings": {
    "IBM: XNYS": {
      "ticker": "IBM", "mic": "XNYS", "exchange": "NYQ",
      "timezone": "America/New_York", "currency": "USD", "unit": "USD"
    }
  },
  "requirements": {"probe": ["IBM: XNYS"]}
}
```

```bash
PYTHONPATH=/path/to/pinned/strict_shadow/live_v4 \
  python -m atlas_datahub --db /persistent/atlas-shadow.db capture-yahoo --plan plan.json
```

Ogni snapshot nativo contiene hash del piano listing e dei requisiti, cutoff osservato, stati del calendario, conteggi per motore e hash delle osservazioni. Leggere le righe con `Store.read` in ambienti autorizzati. Le righe mantengono OHLCV riportati, unità di quotazione originale e corporate actions dichiarate. In GBp i valori sono in pence, con valuta GBP. La barra giornaliera Yahoo ha finalità non certificata. Una barra storica acquisita oggi assume disponibilità osservata oggi. Lo snapshot resta `EXECUTION_BLOCKED`. Il percorso funziona senza leggere status, output o ZIP dei motori finanziari. Mancano ancora piani completi per i sette motori, FX, macro, failover qualificato e una fonte che certifichi finalità e basis.

## Diagnostica macro PAC originale

`capture-pac-macro` carica dal checkout isolato del PAC `7150c02` i parser già usati per FRED AAA, BAA e GS10, Ken French RF e sei portafogli. Ogni acquisizione ha un esito indipendente. SQLite conserva le curve osservate e gli hash. L'export contiene stato, ultimo mese eleggibile e copertura degli input per credit, term e breadth. Il mese richiesto e i parametri minimi derivano dal codice e dalla configurazione PAC fissati. La diagnostica conserva la data di acquisizione e lascia esplicita l'assenza di vintage PIT. Il comando evita il percorso legacy che ripiega sull'intera cache quando una singola sorgente fallisce. Utilizzare un checkout isolato perché l'import del modulo legacy inizializza directory locali.

```bash
PYTHONPATH=/path/to/isolated/atlas_etf_pac/v23_original \
  python -m atlas_datahub --db /persistent/atlas-shadow.db capture-pac-macro \
  --session 2026-12-04 --config /path/to/isolated/atlas_etf_pac/v23_original/live_config.json
```

`INPUTS_OBSERVED` indica la presenza delle serie minime, senza convalida della pubblicazione storica o equivalenza dei regimi. `MACRO_DEGRADED` segnala input assenti o mancanti nella finestra. Macro Keyless Shadow resta un percorso separato.
