# Confronto Atlas dal 1° dicembre 2026

Il report `latest.json` è il confronto storico con 10.000 € virtuali iniziali per ciascuna strategia. La seduta iniziale è il 1° dicembre 2026. L'app mostra NAV netto di liquidazione, liquidità, posizioni alle date valorizzate e movimenti simulati.

| Strategia | Metodo |
|---|---|
| Alpha V2 | Segnali archiviati con prova di prima pubblicazione. Ordini del motore PAPER con la prima chiusura locale ammissibile verificata, usando il cambio della configurazione originale. La valorizzazione giornaliera richiede le chiusure previste dal motore. |
| Top5 MOM10 | Pesi pubblicati per la prima apertura ammissibile e per le revisioni successive. Il simulatore originale applica sizing, costi e fiscalità. I target pubblicati possono dipendere dalle posizioni originarie. |
| Confidence70, Hybrid V6.6, Ensemble40, Robust Allocation | Liquidità il 1° dicembre. Dal 2 dicembre sono riportate le valorizzazioni e le operazioni del ciclo PAPER verificato, con la stessa base di 10.000 €. |

Confrontare le strategie sulle sole date con una valorizzazione per entrambe. I movimenti possono essere disponibili prima di una valorizzazione completa. Le serie mantengono le ipotesi contabili di ciascun motore.

Eseguire `bash atlas_december_replay/refresh.sh` da un checkout del ramo di ricerca con Git, Python 3 e uv. Lo script legge archivi pubblici e quotazioni, con checkout temporanei per i sorgenti. Gli ordini pubblicati devono coincidere in ogni refresh e le valorizzazioni archiviate vengono conservate. Il report cambia quando si aggiunge una valorizzazione o un movimento. Per usare checkout locali già fissati, impostare `ATLAS_REPLAY_SOURCES` con le directory `confidence_source`, `top5` e `alpha`.
