# Aggiornamento 29 dicembre • 10.15 italiane

[Produzione](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52487576608) e [ciclo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52488453645) riusciti. [Report](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/41b31ba293cc249eb535a15decd53db9f985fecb/atlas_report/latest.json). Commit ec92d033. Tutti i sei esiti OK. Cinque conti liquidi al 28 con 10008,77 EUR ciascuno, PAC 1272,61. Alpha FLEX 29 con stima 10036,21 EUR, cassa 7,87, dieci posizioni, CNQ.TO e SU.TO congelate al 24, CVE.TO differito, nessun nuovo ordine. 300 prezzi locali e 253 utilizzabili. Nessuna seduta mancante riclassificata live. Supervisore 6 CURRENT e Alpha AHEAD_OF_DUE_SESSION. Quarantena non allineata al momento del ciclo, ora allineata con 9618.HK e CPG.L. Nessuna operazione da correggere. Verificare al ciclo successivo il rientro delle posizioni canadesi e il veto aggiornato. I 44 ritardi sono rientrati prima del rilascio, quindi il caso di ritardo massivo resta verificato solo in parte. Codice d1bc8091 e fc68ea42.

# Atlas Finanziario PAPER • 29 dicembre 2026

## Ripresa • 01.05 italiane

**Seduta dovuta 28/12. Aggiornato 1/7, solo PAC. Nessun nuovo ordine PAPER certificato.** I saldi e le date della tabella sotto non sono cambiati. È avanzata la seduta dovuta negli USA. Il [report del 29](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/6002ac0889a4057e6c88bad6edd95622649b6d70/atlas_report/latest.md) legge 7/7 conti, 12 ordini storici. Il PAC ha un piano per il 29 senza azioni prefissate e con condizioni alla chiusura. I cinque azionari ordinari rimangono liquidi. Nessun ingresso fuori rotazione. Alpha conserva dieci posizioni all'11, le dieci sedute mancanti fino al 28 sono MISSING_UNVERIFIABLE.

Il [secondo ciclo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52410854088) non ha pubblicato i dati comuni. [Diagnostica più recente](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/75febad3f0047c898dfa378663d359adbe7129d4/strict_shadow/v4_exact_source/forward/latest_status.json). Il [controllo leggero](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/82a84ce6b6f31e96abadb4cfb5b9f3b1cdfc0005) è installato. [Esecuzione 52413571698](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52413571698) terminata in RETRY_LIMIT. Il campione 1120.SR, KNEBV.HE e UCG.MI restituisce MISSING_close_adj. Nessun terzo avvio. Il campione non dimostra lo stesso difetto su tutti i 44 ritardi. Nessun pagamento o ordine reale attivato. Capacità residua del runner e addebiti del conto non verificati.

Prossimo controllo alle esecuzioni EOD. Cercare ADJUSTED_FEED_PROBE e FEED_RETURN_RECOVERY_REQUESTED. Richiedere SIGNAL_READY e PUBLISHED_LOSSLESS del 28, archivio integro, audit DataHub e quarantena sulla medesima impronta, poi verificare lo stato di ciascun motore. Se rimane bloccato un solo strumento prima della certificazione, il produttore comune può ancora fermarsi. Il blocco selettivo è operativo nel codice FLEX su archivio valido, non esteso a dati comuni non certificati. Verificare in particolare la nuova ricevuta Alpha del 29, frozen_holdings, held_quote_sessions, la ripresa al nuovo segnale valido e il mantenimento del prefisso del ledger. Nessun segnale ricavabile dalle graduatorie precedenti. Il recupero positivo su GitHub e lo sblocco effettivo delle posizioni non sono ancora provati. Ultimi test locali 135 produttore, 26 Alpha e 19 operativi.

## Stato contabile precedente • 28 dicembre 19.51 italiane

**DEGRADED. 6/7 alla seduta dovuta, 7/7 registri riconciliati.** Nessun conto azzerato. Nessun ordine nuovo. I 12 record di ordine esistenti sono distinti, inclusi i 2 archiviati del PAC. Non è dimostrata l'assenza universale di errori silenziosi. Stato di riferimento nel [report verificato](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/dab60efbe8f812b3bfcd7180c9bc5147d82818d4/atlas_report/latest.json). Per riprendere, rileggere [il JSON più recente](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/atlas-operational-report/atlas_report/latest.json) e confrontare source_commits prima di scrivere.

| Conto | Seduta | NAV EUR | Cassa EUR | Posizioni | Ordini cumulativi | Evidenza |
|---|---|---:|---:|---:|---:|---|
| Confidence70 T9 | 24/12 | 10006,94 | 10006,94 | 0 | 0 | RECONSTRUCTED_PAPER |
| Top5 MOM10 | 24/12 | 10006,94 | 10006,94 | 0 | 0 | RECONSTRUCTED_PAPER |
| Alpha V2 FLEX | 11/12 | 9915,45 | 8,75 | 10 | 10 | LIVE_PAPER stimato con prezzi del 10 |
| Hybrid V6.6 | 24/12 | 10006,94 | 10006,94 | 0 | 0 | RECONSTRUCTED_PAPER |
| Ensemble40 | 24/12 | 10006,94 | 10006,94 | 0 | 0 | RECONSTRUCTED_PAPER |
| Robust Allocation | 24/12 | 10006,94 | 10006,94 | 0 | 0 | RECONSTRUCTED_PAPER |
| ETF PAC V2.3 Exact | 28/12 | 1272,61 | 625,00 | 1 | 2 | RECONSTRUCTED_PAPER |

Alla lettura la seduta USA del 28 non era ancora chiusa. Nessun rendimento di confronto è calcolato su sedute diverse. Le conferme operative di seguito riguardano il recupero e i controlli eseguiti. La prossima generazione di segnali in orario, i futuri ordini e la parità storica completa restano da verificare.

### Evidenze e vincoli

- Rilette le sette coppie ledger/report pubblicate. Impronte, cassa, NAV e conteggi concordano. Confrontati i prefissi di storico NAV e imposte dei cinque conti, lo storico e l'origine PAC e il blob Alpha immutato. Le 50 valorizzazioni liquide su GitHub coincidono con il replay locale. La liquidità segue il tasso già in vigore alla seduta precedente, applicando gli stessi costi e imposte del simulatore. [Variazione BCE](https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html) effettiva il 23 dicembre. Per i cinque conti le dieci sedute sono 11, 14–18 e 21–24 dicembre. Le decisioni perse sono MISSING_UNVERIFIABLE. Nessuna posizione può essere aperta retroattivamente.
- PAC, 4,895407657112228 quote sintetiche EUNL.DE. Versamenti cumulativi 1250 EUR, nessuna duplicazione. Le sedute 21, 22, 23 e 28 sono state valorizzate col motore V2.3 originale e macro sigillata del 18. NAV rispettivi 1264,22, 1262,60, 1267,31 e 1272,61 EUR. Il recupero automatico si ferma su cambio di mese, transizione, azione pendente, dati mancanti o revisione dell'impronta. [Piano 29/12](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/0c7a6eb7a6e27c11ba8849237ad45f0a449251d4/atlas_etf_pac/exact_forward/plans/2026-12-28.json) pubblicato in tempo.
- DataHub ha confrontato 436 serie dello stesso fornitore in due acquisizioni. Questo non certifica l'indipendenza dei prezzi. Lo stato EXECUTION_BLOCKED è imposto nel confronto SHADOW dei conti precedenti, che risultano PENDING. La parità finanziaria di quei conti non è stata verificata. La quarantena attiva è vuota. Il produttore segnala 12 calendari locali indiani non certificati.
- [Supervisore](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/077b3b8b79dea81294a9a0348beb07f9d17eef7d), [report riuscito](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52361975627), [registro](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/dab60efbe8f812b3bfcd7180c9bc5147d82818d4/atlas_report/monitoring/2026-12/52361975627-1.json), [controller riuscito](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52361975783). Il controller ha restituito VERIFIED, COHORT_RECORDED, parallel ALIGNED ed equity-pairs ALIGNED. Nessuna riesecuzione duplicata. La cancellazione riportata nel JSON riguarda il precedente run 52361900077. Il limite di tentativi è testato localmente, non è stata provocata una nuova avaria per esaurirlo. Test operativi finali 14. Nessun servizio a pagamento attivato. Disponibilità residua dei runner e addebiti del conto non misurati.

### Blocco Alpha e prossimo intervento

Per Alpha le nove sedute 14–18 e 21–24 sono MISSING_UNVERIFIABLE. La cronologia del file shared_inputs/latest.zip salta dall'input del 10 (0d50cba8) a quello del 24 acquisito il 28 (7015dc5c). Presenti osservazioni dell'8, 10 e 24. Ricevute FLEX del 9 e 11. Nessuna prova per le decisioni intermedie. Resta in vigore la regola di una sola omissione, con la sola eccezione autorizzata qui sotto. I 10 acquisti stimati riportano complessivamente 10 EUR di commissioni e 9,97104 EUR di slippage. Nessun nuovo movimento Alpha.

1. Deroga prospettica PAPER autorizzata solo per il ledger Alpha dell’11/12 con hash 426a074a835b01cd721c4319df3a08b0c32d8c347fcb89dfc3f4b038aa045ca2. [Adattatore e test](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/f451dc3bf10269628d774c32ef2c39a83597a38a). Nessun ordine o NAV per le sedute omesse. La ricevuta registra le date mancanti e il bollo stimato secondo la convenzione FLEX, valore corrente verificato per 0,002/252 per ciascuna seduta mancante. Per CNQ.TO il fattore 1 − 0,625/63,73 è circa 0,990193. La rettifica inversa delle sole unità sintetiche conserva capitale e costo totale, senza accredito separato. Non è applicata al registro prima di una transizione valida. Verificare la prima nuova ricevuta e il prefisso eventi. Finestra limitata alle decisioni dal 24 al 30/12 per evitare il passaggio fiscale d’anno senza verifica. Se non riparte entro il 31, verificare il riporto fiscale prima di estendere la finestra.
2. Verificare al prossimo EOD USA che il nuovo riferimento, la quarantena, la contabilizzazione dei cinque motori e gli eventuali piani pre-apertura abbiano la seduta corretta. Il PAC procede su XETR. Controllare i registri dei singoli conti anche se il ciclo aggregato resta rosso per Alpha.
3. Per un rollback usare un nuovo commit limitato al codice, mantenendo allineati i pin dei workflow e gli archivi pubblicati. Non ripristinare intere branch finanziarie. Le scritture passano per commit Git e push senza forzatura. Un errore isolato ripristina la copia del conto nella directory temporanea.

## Cronologia del lavoro

## Checkpoint prima degli interventi

GitHub segnala repository pubblico. Nessun cambio di visibilità o credenziali. Nessun AGENTS.md nei rami operativi esaminati. I commit immutabili permettono il confronto senza ripristinare o cancellare transazioni.

| Componente | Riferimento iniziale |
|---|---|
| Controllo main | d44771c1801813e9a55c9fd6128036c23702df4b |
| Produttore | 809d866ca4bac2934ce3529b8f3485eb077263fa |
| Coorte | ae1401ec580bd3aea805c29592f0d797c0b01e9c |
| PAC | aa0edbe47f8aa549210d1870c7d5637c1ae26ffc |
| DataHub SHADOW | eae60861668ae5bca24d079a60b58b4ccce23d87 |
| Report | 10507a785523f8b14978b193db9f5c50ca096de3 |

## Riscontro sui sette registri

Controllo locale delle impronte, conteggi, cassa e NAV con operational_report.summarize. Alla lettura delle 18.05 UTC la seduta USA dovuta era il 24/12. Importi in EUR storici, nessuna certificazione di parità completa.

| LIVE_PAPER al | Conto | NAV | Liquidità | Posizioni / ordini cumulativi |
|---|---|---:|---:|---:|
| 10/12 | Confidence70 T9 | 10001,22 | 10001,22 | 0 / 0 |
| 10/12 | Top5 MOM10 | 10001,22 | 10001,22 | 0 / 0 |
| 11/12 | Alpha V2 FLEX, stima su prezzi 10/12 | 9915,45 | 8,75 | 10 / 10 stimati |
| 10/12 | Hybrid V6.6 | 10001,22 | 10001,22 | 0 / 0 |
| 10/12 | Ensemble40 | 10001,22 | 10001,22 | 0 / 0 |
| 10/12 | Robust Allocation | 10001,22 | 10001,22 | 0 / 0 |
| 18/12 | PAC Exact, solo hash ledger, 1250 versati | 1262,03 | 625,00 | 1 / 2 archiviati |

## Diagnosi iniziale

- [Produttore](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52342257378) fallito nel controllo settore di BN.TO. Ultimo archivio condiviso del 10/12. [Ciclo dipendente](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52312600038) saltato. Il runner impone anche continuità fra sedute.
- [PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52342048448) confronta la seduta più recente con il piano del 18 per il 21. Mancano i piani successivi. Non consentire esecuzioni retrodatate.
- [PAC SHADOW](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/51955672038) non passa feeds a step. Il ramo shadow non è fonte di ordini.
- MISSING_UNVERIFIABLE dopo ciascuna ultima seduta fino a prova contraria. Nessun RECONSTRUCTED_PAPER contabilizzato.

Prossimo passo al checkpoint iniziale: delimitare e testare la correzione anagrafica, rilanciare il produttore, verificare gli input cronologici e la disponibilità delle prove di esecuzione prima di qualsiasi avanzamento.

## P0 in esecuzione

Checkpoint [fd73916](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/fd739163d255574f6ea343d5ae6616704c86c9cf). [Correzione BN.TO](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/96284eda59ea00683c240bb937948470485a7bb4) qualificata con 134 test. [Emittente](https://www.sec.gov/Archives/edgar/data/2161815/000110465926134084/tm2630629d2_ex99-1.htm), [cambio CUSIP](https://www.m-x.ca/f_circulaires_en/164-26_en.pdf) e [quotazioni TSX](https://www.morningstar.com/stocks/xtse/bn/historical-data). Class A quotata sempre come BN, nuovo CUSIP G16237102 il 3/12. Close 2 e 3 dicembre di 61,25 e 62,99 CAD. Il nome alternato e il settore Other dell'11 dicembre rompevano la continuità. Ripristinato solo il settore osservato il 9, vincolato a entrambe le impronte. Nessun altro conflitto valuta/settore nelle 47 rilevazioni fino al 24.

[Riesecuzione produttore, tentativo 2](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52342257378/attempts/2) riuscita. [Input 24/12](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/7015dc5ca26c4ca53dae495bba357729d9f9f5d4) creato il 28, 436 serie, 12 confronti indipendenti concordi, 12 calendari locali non verificati. Non costituisce prova prospettica del 24.

[PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/6eb0f67f613d8561b1e1e513126292fd220a6ede) e [SHADOW](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/7ea6496766d6735b9e124214089d0e062849a0ab). Il primo guasto il 21 è PLAN_RATE_OR_PAST_INPUT_REVISED. Due barre del 18 scomparse su query1 e query2. Verificato l'intero hash del piano 6669aa6 con il prezzo EUNL risultante dalla custodia e il close CSBGE3 di Milano. Riprodotti in locale i NAV 21, 22, 23 e 28 senza transizioni, piani retrodatati o versamenti. 57 test PAC, 10 DataHub, 11 coorte e 21 Alpha superati. Passo successivo: verificare i workflow e recuperare i soli intervalli documentabili sulla coorte.

## P0 verificato e recupero coorte avviato

- [Attivazione PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/c0b57155dc040282c3059b442a9c0b58b3a17530). [Primo ciclo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360325077) ha pubblicato quattro NAV RECONSTRUCTED_PAPER, poi il controllo importava il modulo storico di root. [Correzione e verifiche DataHub](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/b283b8bbd53f19b8e523c048c8eebf2721fb3805). [PAC confermato](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360985001), [SHADOW](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360329398). Entrambi 1272,614078 EUR il 28/12. Zero nuovi ordini. Il piano 29/12 è pubblicato. Fonte di prezzo condivisa.
- [Confronto](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360985113) 422 serie e 14 cambi presenti, 436 MATCH sul 24. [Quarantena](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360985048) vuota e allineata. La qualifica SHADOW finanziaria resta separata.
- [Prima ripresa coorte](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52360578118) ha esposto i salti di seduta. [Adattatore conti liquidi](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/1ae649259321220f894fdb040ce20582a47dbae3) testato con 14 test e un passaggio locale dei cinque modelli sull'archivio 7015dc5. I 50 punti contabili ricostruiti coincidono col calcolo BCE giornaliero. Nessuna prova ricreata. Alpha isolato nel test locale dopo riscontro del blocco reale. Attendere la convalida su GitHub prima di considerarli pubblicati.
- Alpha ha più di una seduta senza prova, oltre la tolleranza FLEX. La base rettificata di CNQ.TO al 10 dicembre varia di circa -0,981% rispetto alla ricevuta, oltre lo 0,1% consentito. [Dividendo dichiarato](https://www.cnrl.com/wp-content/uploads/2026/11/1105-Dividend.pdf) di 0,625 CAD. Non modificare la soglia e non retrodatare ordini.

## P1–P4 aggiornamento del 28/12, 18.49 UTC

[Commit attivazione](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/11986a1e0a1fa6f9767fbd5c55a8f842761615f6) e [ciclo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52361484461). [Stato pubblicato](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/60bb76fed4869f988fc5cc22dd738bbbfcd077c1) COHORT_PARTIAL_ACTIVE, quarantena allineata. Per i cinque conti liquidi i 10 NAV dall'11 al 24 dicembre sono RECONSTRUCTED_PAPER, ultimo 10006,941575 EUR per conto. I segnali non osservati restano MISSING_UNVERIFIABLE. Ledger Alpha stimato invariato. [PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/0c7a6eb7a6e27c11ba8849237ad45f0a449251d4) e shadow hanno uguale hash stato 912acc301fd56b88e9d035eb33e9ddfd41f56525dd7340cd14feeafea857f084.

Il controllo operativo distingue XNYS e XETR, verifica lo storico dei due ordini archiviati PAC e individua record duplicati. Registro per tentativo su atlas-operational-report in atlas_report/monitoring. Limite per seduta di due avvii di recupero per produttore e coorte, uno per ciascun audit DataHub, con controllo delle esecuzioni attive. I cron originali restano separati. Test locali operativi 14/14. Prossimo riscontro: leggere report, incidenti, azioni del controller e stato finale dei rami.

## Ripartenza prospettica e indicazioni operative • 28 dicembre

[Attivazione](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/c3dc642660ea118da5a2b6ae6722381b5c56d17e) con tentativo delle 07.10 UTC spostato dal martedì–sabato al lunedì–venerdì, a parità di numero di esecuzioni. Il produttore rimane un ulteriore innesco. [Report verificato](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52363927050) e [risultato](https://github.com/alessandrocastagna11/atlas-top10-forward/blob/882499cfc8ce96fdcb3816db1fd8fbc23818f001/atlas_report/latest.md). Il piano PAC 29/12 non ha ordini prefissati, le condizioni a chiusura restano attive. Il riepilogo delle 10 distingue eseguiti, azioni pendenti, assenza di ordini e dati insufficienti. Il report GitHub resta indipendente da ChatGPT.

Test locali Alpha 23/23, inclusa ripartenza su dati sintetici e rifiuto di prove intermedie. Test operativi 14/14. Prova di lettura sullo snapshot 7015dc5c del 24/12 con archivio verificato. Riconciliazione CNQ superata, copertura prezzi sotto 95%, ENI.MI ed EQNR.OL al 23. Nessun aggiornamento del ledger autorizzato con questi dati.

[Ciclo GitHub 52363926924](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52363926924) concluso con failure aggregata. [Stato pubblicato](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/bdee90ff4900298bab1957728f7f258c4a2a12d5). Cinque azionari OK, Alpha DEFERRED_ENGINE_ONLY con FLEX_PRICE_COVERAGE_BELOW_95_PERCENT. Solo tre file diagnostici modificati, nessun ledger. Deroga attiva e provata sul percorso di rifiuto reale. Ripresa positiva ancora da verificare su un nuovo input valido. Verificare anche la disponibilità delle sedute canadesi e il superamento del cutoff FLEX nella data di esecuzione.

## Diagnosi copertura Alpha • 28 dicembre, 19.09 UTC

Il 6/7 misura la freschezza dei conti, non la capacità di effettuare ordini il giorno successivo. La decisione del 24/12 nel ramo atlas-equity-dec08-paper (bdee90ff), elaborata con pinned_references e lo ZIP immutabile 7015dc5c, ha 300 titoli con rango. usable_mark confronta session con la data USA. Passano 259/300 (86,33%, minimo 285). Tutti i 41 esclusi hanno prezzi positivi del 23, ultima seduta locale per SW 16, DE 14, MI 5, HE 3, CO 2, OL 1. Inclusi ENI.MI ed EQNR.OL in portafoglio. Prova diagnostica con date_to_session(previous) per le borse mappate e controllo invariato sulla data USA per i 12 NSE, 300/300. Le 12 serie NSE non sono certificate da exchange_calendars. Nessuna modifica al ledger. Il 28/12 sono chiuse Toronto, Londra e Australia, 52 titoli sul ranking del 24, tra cui CNQ.TO e SU.TO detenuti. Il numero sul prossimo ranking è ancora ignoto.

Per i cinque conti liquidi la logica di pubblicazione richiede un passaggio di settimana W-FRI. Il 28 e 29 dicembre sono nella stessa settimana. Prima finestra ordinaria successiva per attestare le decisioni 31/12 verso 04/01, subordinata alle regole di ciascun motore e alla tempestività dei dati. Il PAC controlla le condizioni alla chiusura del 29.

## 29 dicembre • sospensione selettiva Alpha V2 FLEX

[Adattatore](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/548093a466f79d5a139c64214e7a28f65048b6db) con blocco BUY/SELL per titolo se il prezzo non è della seduta comune, la borsa di esecuzione è chiusa o il ticker è in quarantena. Le chiusure locali verificate concorrono alla copertura del 95%. Le valorizzazioni sospese conservano le date individuali. Il rientro richiede un prezzo aggiornato e le normali verifiche. Si valuta il nuovo segnale, senza accodare ordini passati. Nessun cambiamento alla rotazione degli altri cinque motori o al PAC. Le protezioni su archivio, operazioni societarie, cambi, integrità e copertura complessiva restano attive. Il filtro agisce su input già certificati per FLEX, non ricostruisce un input respinto dal produttore.

Test locali finali 26 Alpha e 15 operativi superati. Provati sospensione, vendita indipendente, ripresa con e senza segnale attuale, rispetto delle festività e blocco sotto soglia. Controllo locale sullo ZIP del 24/12 prima dell'interruzione, 300/300 date locali utilizzabili per la copertura, 259/300 alla data comune, quattro posizioni sospese (CNQ.TO, SU.TO, EQNR.OL, ENI.MI). Nessun ordine né NAV del test pubblicato.

[Controller](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/518c8ed93a3cb75d575fad808be05a6905ea1e84) con nuovo tentativo limitato per Alpha solo dopo la finestra temporale in caso di ciclo parziale. [Recupero richiesto](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52407960884) per il 28/12. [Produttore](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52408019391) in corso. Per evitare un doppio ciclo il solo aggiornamento YAML non attiva la coorte. Restano workflow_run a fine produzione, cron e dispatch. Verificare stato e ricevute dopo la finestra mattutina del 29.

### 29 dicembre • prima esecuzione sui dati del 28

[Attivazione del filtro](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/262389b87a676716d964b04c94cf4093d6972c6a) e [report](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52408259131) pubblicati. Il [produttore](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52408019391) è fallito a monte della coorte. [Diagnostica](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/7373845b27985620214f572cc0329de852cf97e6) per il 28/12 con 44 serie rettificate in ritardo, ANT con storico insufficiente e nessun cambio bloccato. Dei 45 simboli, 33 avevano dati grezzi al 28. Nessuna sostituzione di rettificati con grezzi. 21 risposte brevi potevano essere classificate come storico insufficiente anche in presenza di storico lungo obsoleto.

[Correzione produttore](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/b63ba326cd59eedf31374580540f69c8e654f3c1) con intervalli alternativi dello stesso fornitore entro i tentativi già previsti. Test locali 135/135. La data finale deve corrispondere al calendario, restano i controlli sulla base delle rettifiche. Tentativo di recupero controllato tramite EOD, controllare il relativo esito prima di ulteriori avvii. Report con dettagli delle operazioni già registrate, date sospese e distinzione tra attesa dati comuni e finestra FLEX. Test operativi locali 17/17.

### 29 dicembre • 01.03 italiane

[Report e diagnostica](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/603ff1f7adfb941f6f4a42ace6489663c003ef20) e [report verificato](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52410804651). [Controller](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52410804761), [secondo tentativo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52410854088) e [stato](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/75febad3f0047c898dfa378663d359adbe7129d4). Il fornitore ha restituito ancora 44 serie rettificate ferme alla seduta precedente (21 al 23, 21 al 24, 2 al 27). ANT è un caso separato di storico insufficiente. Nessun input certificato per il 28, nessun ordine aggiunto. Dopo due tentativi automatici ordinari, il controller può richiedere un solo ulteriore tentativo per seduta se il fornitore torna disponibile su tutte le serie ritardatarie. Controllo di sola disponibilità su tre simboli, poi sui rimanenti soltanto se i tre sono disponibili. Non sostituisce le verifiche di produzione. Test operativi 19/19.

## 29 dicembre • 10.04 italiane

Produttore 4d327b9816c7663ec6cd19346af90b0c9148e8f2 e consumatori 2c5fd635ebbafcf43f49b1bc5758e8e95c2e9ea9. Il produttore conserva lo storico rettificato con la sua data reale per i ritardi documentati, fino a sette giorni di calendario. Nessuna barra sintetica. Sospensione per simbolo propagata alla coorte e conservata nel diario della seduta. Restano obbligatori i benchmark, i cambi e i controlli di copertura Alpha. Test locali 136 produttore, 14 coorte, 26 Alpha. Verificare frozen_symbols e gli ordini nei ledger dopo l'esecuzione GitHub.

## 30 dicembre • diagnosi e recupero dei dati in ritardo
[Snapshot](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/025d53295a8b08f487af473296fbc4d1e786d2b9) preservato. [Ciclo](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52713366983) parziale, cinque azionari al 29 senza ordini, Alpha decisione 28 ed esecuzione stimata 29. Il controllo locale sul produttore e4342a89 ha isolato BHARTIARTL.NS fermo al 28 tra le serie NSE. Altri 62 congelati. I probe brevi hanno poi restituito 63/63 barre del 29, ancora da certificare. Ripristinato il tentativo limitato del produttore con verifica preliminare, senza abbassare il 95%. Test controller 9/9. [PAC SHADOW](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52667683608) senza storico EUNL.DE verificabile, PAC principale al 29. Verificare nuovo ZIP, segnale e ricevuta FLEX, poi riallineamento SHADOW.

## 30 dicembre • rilascio del nuovo archivio
- [Recupero automatico](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/5ae8e4f1998608a328a8b45c1cbcb5ed9e9ea351) confermato dal [controller](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52720548014). [Produttore](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52720617281) successo, fb4dd008, zero titoli sospesi, input 969ad6e509a1fce95663646f5f1b33eafd2360c0d8f4f1645f45cfb83b066526. Prova locale Alpha 300/300 prezzi, vecchia quarantena. Non usare il NAV locale per attestare l’esecuzione.
- [Controller e attivazione PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/a581037e4eabfc7f4cc7b95992841ca5348e5a1d). Test 11 controller, 58 PAC, 5 feed. [PAC](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721775241) 32a9baf6 e [SHADOW](https://github.com/alessandrocastagna11/atlas-top10-forward/actions/runs/52721775177) b6a3dbda entrambi riusciti. Chiusure mancanti EUNL.DE e CSBGE3.MI confermate dal digest del piano del 29. Nessuna indipendenza completa delle fonti.
- [Controllo SHADOW azioni](https://github.com/alessandrocastagna11/atlas-top10-forward/commit/16f2a78d142b1e90e893040e33c7e0dd7d100ab5) testato 13/13. Solo ricostruzione contabile verificabile con input nativo e tasso condiviso, senza posizioni od ordini, segnali mancanti MISSING_UNVERIFIABLE. Attendere la verifica remota delle cinque contabilità e la ricevuta di Alpha PRIMARY. Alpha STRICT resta separato.
