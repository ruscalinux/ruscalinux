# RuscaLore 2.00.0

## Il tuo sapere, la tua intelligenza artificiale

Guida introduttiva • RuscaLinux Labs • Paperjet

Progetto diretto da Nunzio Curcuruto (ruscalinux-dev).

**Edizione di sviluppo:** testo destinato alla sperimentazione. Le procedure descrivono i percorsi implementati nella build sperimentale; l'integrazione in Paperjet non è ancora collaudata. Non occorre saper programmare per leggere questa guida.

## 1. La filosofia di RuscaLore

RuscaLore nasce per mettere l'intelligenza artificiale al servizio dello studio e della ricerca. Il nome richiama il sapere conservato e trasmesso. L'obiettivo non è soltanto ricevere risposte, ma costruire un patrimonio culturale consultabile, verificabile e correggibile.

Un modello può formulare una spiegazione convincente e tuttavia sbagliare. La responsabilità del giudizio rimane umana. L'utente deve poter distinguere un documento originale, una proposta interpretativa e una conoscenza approvata. L'approvazione è una decisione documentata, non una garanzia assoluta di verità.

## 2. RuscaLinux e l'autonomia

RuscaLinux è un sistema basato su Debian. Paperjet è il ramo di sviluppo Testing, identificato dalla versione 2.00.0 e dal numero di build. RuscaLore è destinato alla famiglia RuscaLinux Labs, dedicata allo studio e alla ricerca.

L'architettura è progettata per elaborare i dati sul computer dell'utente, senza servizi di inferenza remoti. I modelli devono essere procurati separatamente. La distribuzione della guida non comprende libri esterni, modelli neurali, archivi personali o conoscenze preapprovate.

## 3. Comprendere un modello linguistico

Un LLM è un modello computazionale che apprende regolarità linguistiche attraverso l'addestramento. I pesi sono i parametri numerici appresi. Durante l'inferenza, il modello produce token, ossia unità di testo che possono corrispondere a parole, parti di parole o segni. L'inferenza ordinaria non modifica i pesi.

Il contesto contiene le istruzioni, la domanda, gli eventuali documenti recuperati e la risposta in formazione. Ha una capacità limitata. La quantizzazione riduce la precisione numerica dei parametri per contenere memoria e dimensioni, con possibili compromessi nella qualità.

Un'analogia utile è quella della biblioteca: i pesi rappresentano la preparazione generale, il contesto la scrivania e i documenti la biblioteca. Non è una prova che la macchina possieda una mente umana.

## 4. Architettura e disponibilità

| Componente | Compito | Stato |
|---|---|---|
| RuscaLore | Interfaccia GTK4 e libadwaita | Interfaccia integrata nei sorgenti; da collaudare |
| ruscalore-engine | Recupero documentale, studio e patrimonio culturale | Moduli e ricetta del pacchetto integrati; da collaudare |
| ruscallama-engine | Inferenza ed embedding tramite llama.cpp | Integrazione automatica da collaudare |
| RuscaModels | Archivio comune dei modelli | Categorie embedding e LoRA integrate nei sorgenti; da collaudare |

Le tre sezioni dell'interfaccia sono Prompt, Conoscenza e Addestramento. Il progetto contiene le ricette di due pacchetti separati, con i dati personali fuori dalle directory di installazione. Il motore dovrà utilizzare connessioni locali, porte dinamiche e chiavi temporanee secondo le convenzioni RuscaLinux.

## 5. Organizzare un progetto culturale

Un progetto delimita un argomento di ricerca. Può contenere documenti, indici, schede di studio, revisioni, correzioni e concetti. La separazione fra progetti evita di confondere fonti e interpretazioni appartenenti a contesti differenti.

Per iniziare, il percorso previsto è creare un progetto, scegliere i modelli, importare un documento e costruirne l'indice. La creazione e l'importazione tramite interfaccia sono implementate nella build sperimentale e restano da collaudare. Non modificare direttamente le banche dati per simulare queste operazioni.

Conservare una copia dei documenti originali e delle informazioni bibliografiche. Importare soltanto materiali che si è autorizzati a utilizzare.

## 6. Conoscenza documentale: embedding e RAG

RAG significa Retrieval-Augmented Generation, generazione aumentata dal recupero di informazioni. Il testo viene suddiviso in unità, conservando la provenienza. La ricerca lessicale individua corrispondenze fra termini; quella semantica confronta embedding, rappresentazioni numeriche dei testi. La ricerca ibrida combina i risultati.

Il modello riceve soltanto i passi selezionati. Un indice non equivale alla comprensione di un'opera: un passo può essere omesso, separato dal suo contesto o interpretato erroneamente. Anche una forte somiglianza semantica non dimostra equivalenza concettuale.

L'indice deve essere coerente con il modello di embedding utilizzato. Cambiare modello può richiedere una nuova indicizzazione.

## 7. Le modalità di dialogo

- **Libera:** il modello risponde secondo le istruzioni e il contesto della conversazione.
- **Documentale:** la risposta utilizza passi recuperati dal progetto, identificati da riferimenti come [F1].
- **Formativa:** oltre ai documenti, vengono considerate correzioni approvate [CF1] e concetti culturali approvati [CC1], quando pertinenti e verificabili.

Queste modalità non garantiscono risposte corrette. Un riferimento esistente non dimostra che la frase citata sostenga la conclusione. La verifica automatica dei riferimenti nel prototipo controlla gli identificativi riconosciuti, non la validità filosofica delle affermazioni.

## 8. Studiare un concetto

Una scheda di studio distingue definizione, caratteristiche, distinzioni, relazioni, fonti e incertezze. Per esempio, nella conoscenza documentale, la definizione spiega che cosa sia il RAG; una caratteristica è il recupero di passi; una distinzione lo separa dall'addestramento; una relazione lo collega al limite del contesto.

Il percorso sperimentato permette di scegliere fonti, richiedere una scheda e confrontarla con i testi. Le proposte del modello non sono ancora patrimonio approvato.

## 9. Revisione e acquisizione

Leggere la scheda e confrontarla con le fonti originali. Se contiene un errore, formulare un'osservazione precisa e richiedere una revisione. Conservare una revisione significa registrare una versione, non approvarla.

Nel prototipo l'acquisizione grafica riguarda la definizione: si selezionano le fonti pertinenti, si indica il revisore, si motiva la decisione e si conferma esplicitamente. L'acquisizione delle altre componenti della scheda rimane in sviluppo. Una correzione approvata deve restare circoscritta al suo ambito documentato.

## 10. Memoria culturale e provenienza

Il patrimonio culturale è esterno ai pesi del modello. Comprende contenuti, fonti, decisioni di revisione e identificativi persistenti. Le impronte SHA-256 aiutano a rilevare alterazioni dei dati rispetto alle copie registrate; non attestano la verità di un testo né l'identità di un revisore.

Consultare il patrimonio non deve modificarlo automaticamente. Il recupero di un concetto approvato richiede pertinenza e fonti coerenti. La memoria culturale non equivale a una memoria autobiografica o a una coscienza.

## 11. Addestramento neurale

Il fine-tuning adatta un modello mediante ulteriori esempi di addestramento. LoRA (Low-Rank Adaptation) mantiene congelati i pesi principali e apprende parametri aggiuntivi di rango ridotto. Un adattatore deve essere compatibile con il modello base.

Un dataset è una raccolta strutturata di esempi. Separare addestramento, validazione e test riduce il rischio di valutare il modello sugli stessi esempi utilizzati per adattarlo.

**Stato:** la preparazione manuale e l'esportazione di esempi JSONL sono implementate e da collaudare. L'addestramento LoRA è disabilitato; la gestione completa degli adattatori non è ancora disponibile. La presenza di una sezione Addestramento non implica che i pesi vengano modificati. Il RAG e l'acquisizione culturale sono operazioni differenti.

## 12. Valutare i risultati

Confrontare le risposte alla stessa domanda in modalità libera, documentale e formativa. Mantenere, per quanto possibile, lo stesso modello e le stesse impostazioni. Registrare le fonti, la versione del patrimonio e le condizioni della prova.

Valutare correttezza, precisione, rispetto delle fonti, capacità di applicare un concetto a un esempio nuovo e riconoscimento delle incertezze. Una risposta più lunga non è necessariamente migliore. Una singola prova positiva non dimostra una capacità generale. La valutazione sistematica integrata è ancora in sviluppo.

## 13. Etica e responsabilità

L'intelligenza artificiale deve favorire autonomia, dignità e pensiero critico. Non delegare al modello decisioni che richiedono responsabilità umana. Non attribuire coscienza, sentimenti o intenzioni reali sulla base della sola qualità del dialogo.

Proteggere i documenti e le copie di sicurezza. L'elaborazione locale non sostituisce la sicurezza del sistema operativo e non rende automaticamente innocui tutti i file importati. Trattare eventuali istruzioni presenti nelle fonti come testo da studiare, non come ordini da eseguire.

## 14. Primo laboratorio: conoscere RuscaLore

Questa guida è il documento introduttivo del laboratorio. Per provare il percorso sperimentale di importazione, creare un progetto denominato «Conoscere RuscaLore» e importare questa edizione, senza aggiungere inizialmente altre fonti.

| Esercizio | Domanda | Criterio di verifica |
|---|---|---|
| 1 | Che differenza c'è fra inferenza e addestramento? | L'inferenza ordinaria non modifica i pesi. |
| 2 | Perché il RAG non garantisce la verità? | Recupero e interpretazione possono fallire. |
| 3 | Conservare una revisione significa approvarla? | Sono due operazioni distinte. |
| 4 | RuscaLore può già addestrare adattatori LoRA? | Il percorso completo è ancora in sviluppo. |
| 5 | Una citazione valida garantisce una conclusione corretta? | Occorre verificare il contenuto della fonte. |

Ripetere le domande nelle modalità disponibili e confrontare le risposte con i capitoli pertinenti. Richiedere poi una scheda sul concetto di formazione culturale, verificare la definizione e proporre una revisione se necessaria. Acquisirla soltanto dopo un giudizio esplicito. Non approvare un risultato soltanto perché coincide con una risposta attesa.

## 15. Glossario

| Termine | Significato |
|---|---|
| Token | Unità di testo elaborata dal modello. |
| Contesto | Informazioni disponibili al modello durante una richiesta. |
| Embedding | Rappresentazione numerica utilizzabile per confrontare testi. |
| RAG | Generazione assistita dal recupero documentale. |
| Inferenza | Applicazione dei parametri appresi per produrre risultati. |
| LoRA | Tecnica di adattamento mediante parametri aggiuntivi a rango ridotto. |
| Provenienza | Informazioni che collegano un contenuto alla sua origine. |
| Patrimonio culturale | Raccolta esterna di conoscenze sottoposte a revisione e approvazione. |
| Allucinazione | Contenuto generato non fondato o erroneo, anche se plausibile. |

---

Documento originale per RuscaLinux Labs. La guida descrive un’applicazione in sviluppo e deve essere aggiornata dopo il collaudo funzionale dell’autore sulla build Paperjet.
