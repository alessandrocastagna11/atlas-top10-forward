# Atlas Finanziario PAPER • 28 dicembre 2026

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
