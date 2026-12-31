# RuscaWriter — Manuale utente

| Campo | Valore |
|---|---|
| Programma | RuscaWriter |
| Versione | 2.00.0 |
| Progetto | RuscaLinux OS Apps |
| Sito | https://www.ruscalinux.org |
| Sorgenti | https://github.com/ruscalinux/ruscalinux (cartella `apps/ruscawriter`) |
| Contatti | info@ruscalinux.org |
| Autore | Nunzio Curcuruto (ruscalinux-dev) |
| Licenza | GPL-3.0 o successiva |

---

## 1. Che cos'è

RuscaWriter è un ambiente di scrittura per libri, pensato per la saggistica. La finestra ha tre colonne: a sinistra l'elenco dei capitoli, al centro il testo, a destra le note del capitolo. Si scrive in Markdown, e lo stesso programma impagina il risultato e lo esporta in PDF, EPUB, AZW3, ODT, DOCX, HTML, Markdown o TXT.

Per i **saggi brevi** ci sono schemi, scheda con la tesi, scaletta, fonti e citazioni, e una revisione che fa domande sul testo; un **Editor** facoltativo usa un modello linguistico locale.

Il programma lavora interamente in locale: non si collega mai a internet.

---

## 2. Installazione

Requisiti: RuscaLinux o Debian Stable, GNOME, GTK 4.18 e libadwaita 1.7 o successivi, Python 3.10 o successivo. In RuscaLinux RuscaWriter è già installato.

Verifica l'integrità del pacchetto e installalo:

```bash
sha256sum -c SHA256SUMS
sudo apt install ./ruscawriter-ruscalinux_2.00.0_all.deb
```

In alternativa, `sudo dpkg -i` seguito da `sudo apt -f install` per le dipendenze mancanti.

Pacchetti facoltativi, consigliati dal deb:

| Pacchetto | A cosa serve |
|---|---|
| `gir1.2-gtksource-5` | Evidenziazione del Markdown nell'editor |
| `gir1.2-spelling-1` | Controllo ortografico |
| `hunspell-it`, `hunspell-en-gb`, … | Dizionari ortografici per lingua |
| `hyphen-it`, `hyphen-en-gb`, … | Sillabazione nel PDF |
| `python3-pyphen` | Motore di sillabazione del PDF |
| `python3-pil` | Generatore di copertine |
| `calibre` | Solo per l'esportazione AZW3 (Kindle) |

---

## 3. Avvio e finestra

Dal menu delle applicazioni di GNOME, cercando «RuscaWriter» in Attività, con un doppio clic su un file `.rwr`, oppure da terminale:

```bash
ruscawriter                 # avvia il programma
ruscawriter libro.rwr       # apre direttamente un progetto
```

All'avvio, se non apri un file, RuscaWriter chiede se creare un progetto nuovo o aprirne uno esistente.

La finestra:

- **Barra del titolo**: a sinistra mostra/nascondi i capitoli, **+** (nuovo capitolo) e **Formato** (grassetto, corsivo, sezioni, elenchi, note: vedi sotto); al centro il titolo del progetto; a destra mostra/nascondi le note, anteprima, Salva e il **menu principale**.
- **Menu principale**: in alto nuovo progetto, apri, importa ed esporta; poi i sottomenu **Capitolo** e **Formato**, sezioni editoriali, impostazione pagina e obiettivo di parole; poi ricerca, dizionari e ricucitura dei paragrafi; poi i sottomenu **Visualizza** e **Aspetto**; in fondo guida al Markdown, scorciatoie da tastiera e informazioni.
- **Tre colonne**: capitoli (con le frecce per spostarli), testo, note del capitolo.
- **Barra in basso**: parole del capitolo, caratteri e pagine stimate, totale del progetto, lingua del controllo ortografico e dimensione del testo.

La lingua dell'interfaccia è quella del sistema (Impostazioni → Sistema → Regione e lingua), fra le lingue in cui sono tradotte le RuscaLinux OS Apps. Chi usa lo slovacco vede il ceco; se manca una traduzione si usa l'inglese.

---

## 4. Il progetto

Un progetto è un file `.rwr`: un archivio `tar.gz` che contiene un file Markdown per capitolo, uno per le note di ogni capitolo, i metadati in JSON e le immagini allegate. Il testo resta recuperabile con strumenti comuni anche senza RuscaWriter.

| Azione | Menu | Scorciatoia |
|---|---|---|
| Nuovo progetto | Menu principale → Nuovo progetto | Ctrl+N |
| Apri | Menu principale → Apri | Ctrl+O |
| Salva | Pulsante Salva nella barra del titolo | Ctrl+S |
| Salva con nome… | Menu principale → Salva con nome… | Ctrl+Maiusc+S |
| Importa capitoli da file .md/.txt | Menu principale → Importa come capitoli | Ctrl+Maiusc+O |
| Sezioni editoriali (frontespizio, colophon, copertina) | Menu principale → Sezioni editoriali | — |
| Esci | — | Ctrl+Q |

**Salvataggio automatico.** Ogni 60 secondi, se ci sono modifiche, RuscaWriter scrive una copia `nomefile.rwr.autosave` accanto al progetto. Se il programma si chiude in modo anomalo, alla riapertura propone di recuperarla. Un salvataggio normale elimina la copia.

**Salvataggio sicuro.** Il progetto viene scritto prima in un file provvisorio nella stessa cartella e poi rinominato. Un'interruzione lascia quindi il progetto vecchio o quello nuovo, mai un file a metà.

---

## 5. Capitoli e scrittura

| Azione | Scorciatoia |
|---|---|
| Nuovo capitolo | Ctrl+Maiusc+N |
| Rinomina capitolo | F2 |
| Sposta su / giù | Ctrl+Maiusc+↑ / ↓ |
| Trova e sostituisci | Ctrl+F |
| Inserisci immagine (PNG, JPEG, WebP) | Ctrl+Maiusc+I |
| Anteprima del capitolo | Ctrl+E |
| Anteprima dell'intero libro | Ctrl+Maiusc+E |
| Mostra le interruzioni di riga | Ctrl+Maiusc+B |
| Guida al Markdown | Maiusc+F1 |
| Cerca la parola nel dizionario | Ctrl+D oppure Ctrl+clic |

### Formattare senza conoscere il Markdown

Il pulsante **Formato** nella barra del titolo (lo stesso menu è nel menu principale; grassetto e corsivo anche nel menu del tasto destro) scrive il Markdown al posto tuo:

| Comando | Scorciatoia | Cosa scrive |
|---|---|---|
| Grassetto | Ctrl+B | `**testo**` |
| Corsivo | Ctrl+I | `*testo*` |
| Testo normale | — | toglie titolo, citazione o elenco (anche Ctrl+2 o Ctrl+3 premuto di nuovo) |
| Sezione | Ctrl+2 | `## …` |
| Sottosezione | Ctrl+3 | `### …` |
| Citazione | — | `> …` |
| Elenco puntato / numerato | — | `- …` / `1. …` |
| Nota a piè di pagina | Ctrl+Alt+F | `[^1]` nel testo e `[^1]: ` in fondo al capitolo, con il cursore pronto |
| Separatore di scena | — | `* * *` su una riga sua |
| Immagine… | Ctrl+Maiusc+I | `![didascalia](immagine)` |
| Titolo del capitolo… | F2 | il nome del capitolo (vedi sotto) |

Ogni comando mette la formattazione o, se c'è già, la toglie. Senza selezione vale per la parola sotto il cursore (grassetto e corsivo) o per la riga del cursore (sezioni, citazioni, elenchi). Una selezione su più righe si formatta riga per riga, e i segni di titolo ed elenco restano al loro posto. Un solo Ctrl+Z annulla il comando. In anteprima i comandi sono spenti.

Barrato ed evidenziato non ci sono: i formati del libro (PDF, EPUB, ODT, DOCX) non li stampano.

### Titoli di capitolo, sezioni e sottosezioni

| Nel testo | Che cos'è | ODT / DOCX | EPUB / HTML | PDF tipografico |
|---|---|---|---|---|
| `# Titolo`, in cima al capitolo | titolo del capitolo | Titolo 1 | `h1` | `\chapter` |
| `## Titolo` | sezione | Titolo 2 | `h2` | `\section` |
| `### Titolo` | sottosezione | Titolo 3 | `h3` | `\subsection` |

- **Il titolo del capitolo è il suo nome nella colonna dei capitoli.** Non serve scriverlo nel testo: RuscaWriter lo mette in testa al capitolo in ogni export, una volta sola. Per cambiarlo: F2, oppure Formato → Titolo del capitolo.
- Se il testo comincia con `# Titolo`, quello è il titolo del capitolo: dà il nome al capitolo e nel libro non si ripete. Rinominando il capitolo, RuscaWriter cambia anche quella riga, così nome e pagina dicono sempre la stessa cosa. Vale anche una prima riga tutta in maiuscolo (`CAPITOLO PRIMO`), come nei testi importati.
- Ogni altro titolo del testo è una sezione o una sottosezione. Un capitolo non contiene capitoli: un `#` più avanti nel testo vale come `##`.
- Nei file con tutto il libro (export HTML a file unico e Markdown) il titolo del libro è il primo livello: i capitoli scendono a `h2`/`##` e le sezioni a `h3`/`###`. Reimportando il file Markdown si ottengono gli stessi capitoli.

### Saggi brevi

«Crea nuovo» chiede il **tipo**: Libro o **Saggio breve**. Per il saggio si sceglie uno **schema** (Spiegazione, Argomentativo, Espositivo, Comparativo, Recensione o analisi, Libero), che crea le **parti** nella colonna di sinistra, ognuna con il suo scopo.

- A destra, la **Scheda**: titolo, autore, data, la domanda a cui risponde il saggio, la **tesi** in una o due frasi, il lettore (pubblico generale, lettori informati, specialisti), il registro, la lunghezza obiettivo e i titoli delle parti sì o no. Più sotto, lo scopo e le parole obiettivo della parte aperta.
- Apri la riga Guida per consultare domanda, tesi, scopo e domande guida anche durante la stesura. La crocetta nasconde la riga. Puoi riattivarla nella Scheda.
- La barra in basso conta le parole della parte e del saggio rispetto agli obiettivi.
- Gli export stampano un testo solo: titolo, autore e data, le parti come sezioni, senza copertina, indice né pagine nuove.

### Scaletta

**Visualizza → Scaletta** (Ctrl+Maiusc+L) mostra ogni parte o capitolo con la **prima frase** di ogni paragrafo. Se, leggendo solo le prime frasi, il ragionamento si capisce, la struttura regge.

- Un paragrafo si sposta **trascinandolo** o con **Alt+↑/↓**, anche in un'altra parte; le sue note lo seguono. «Annulla» nella notifica rimette tutto com'era.
- In fondo a ogni parte si scrive una **frase-tema** nuova; Invio su un paragrafo lo apre nell'editor.
- Accanto ai paragrafi che cominciano con un connettivo compare la sua **funzione**, con un colore per famiglia: verde per il ragionamento (causa, conseguenza, conclusione), arancio per le svolte (contrasto, concessione), il colore d'accento per esempi e riformulazioni, grigio per aggiunte e ordine. Una parte tutta grigia è un elenco, non un ragionamento. Funziona per italiano e inglese.

### Fonti e citazioni

Nella pagina **Fonti** a destra, **+** aggiunge una fonte (autori come «Cognome, Nome; Cognome, Nome»). Ogni fonte ha una chiave leggibile, come `bohren1987`.

- **Formato → Cita una fonte…** (Ctrl+Maiusc+C) scrive `[@chiave, 12]` al cursore.
- Nell'anteprima e negli export la citazione diventa una **nota a piè di pagina** (completa la prima volta, breve poi) o un riferimento **autore-anno**, a scelta, con la **bibliografia** delle fonti citate in fondo. Il testo scritto non cambia.

### Revisione

**F7** (o il pulsante con la spunta nella barra del titolo) rilegge tutto il testo, senza nessun modello linguistico, e fa domande su flusso, struttura, coesione, leggibilità e rigore: un dato senza fonte, «è dimostrato che», un paragrafo senza legame con il precedente, una frase di 45 parole. Le segnalazioni sono nella pagina **Revisione** a destra e sottolineate nel testo; un clic porta al punto, **Ignora** nasconde una segnalazione e il progetto se lo ricorda. L'analisi della lingua c'è per italiano e inglese.

Nei saggi, in fondo alla pagina **Revisione** c'è la **Rilettura finale**: la domanda e la tesi sono chiare all'inizio, ogni argomento ha un sostegno, c'è un'obiezione (negli schemi argomentativo e comparativo), la conclusione risponde, ogni dato ha la sua fonte, la lunghezza è vicina all'obiettivo, hai riletto ad alta voce. Le voci si spuntano a mano e il progetto se lo ricorda; accanto a quelle che sa controllare, la Revisione mette un segno verde (nessun problema) o un avviso.

### Editor (modello locale, facoltativo)

Un modello linguistico che gira **su questo computer** può leggere il testo come l'editor di una casa editrice. Non scrive mai al posto tuo: indica i passi e fa domande.

1. Importa un modello GGUF con **RuscaModels** (serve anche il pacchetto `ruscallama-engine`).
2. Menu principale → **Preferenze** (Ctrl+,) → **Editor** → scegli il modello. Il valore predefinito è **Nessun modello**: finché resta così, RuscaWriter non avvia niente e non apre nessuna connessione.
3. A destra compare la pagina **Editor**:
   - **Note dell'editor** (una scheda per nota, con il tipo, il passo citato, il problema e, in evidenza, come intervenire; **Vai al passo** lo seleziona, **Fatto** attenua la nota): dove un lettore si fermerebbe nella parte aperta (chiarezza, logica, prove e fonti, termini da spiegare, livello del lettore, ordine). Ogni nota cita il passo, dice qual è il problema e **come intervenire** («dividi la frase in due», «sposta il dato dopo l'esempio», «aggiungi la fonte»); un clic seleziona il passo. Le note che propongono frasi riscritte, o che citano un passo che non c'è, vengono scartate;
   - **Giudizio sulla parte**: che cosa funziona e fino a tre interventi, in ordine di importanza, ognuno con il modo di farlo, più una frase d'insieme;
   - **Riassunto inverso**: che cosa dice davvero ogni paragrafo, da confrontare con ciò che volevi dire;
   - **Domande del lettore**: tre domande di un lettore scettico;
   - **Obiezione più forte** (solo saggi).
4. Il motore parte alla prima richiesta (la prima volta può volerci qualche minuto) e si ferma quando chiudi la finestra o cambi modello. **Ferma** interrompe la lettura in corso.

Per le Note dell’editor e il Giudizio sulla parte, l’Editor passa al modello ciò che la **Revisione** ha già trovato nella parte (dati senza fonte, frasi lunghe, paragrafi senza legame…), alcune **regole da editor** per la divulgazione e qualche nota d'esempio scelta in base a quei problemi. Il modello non deve scoprire tutto da solo: spiega perché quei punti pesano sul lettore, dice come intervenire e aggiunge ciò che solo un lettore vede (un passaggio logico che manca, un esempio che arriva tardi). Due note sullo stesso punto diventano una, e non ci sono più di due note dello stesso tipo.

**Ricuci i paragrafi** (menu principale) unisce le righe spezzate a mano, per esempio nei testi incollati da un PDF.

Il Markdown segue lo standard CommonMark, come in RuscaMark e RuscaLLama: anteprima, evidenziazione ed export lo leggono tutti allo stesso modo. Oltre a titoli, grassetto, corsivo, elenchi, citazioni, link, immagini e tabelle si possono usare blocchi di codice tra tre apici, liste di attività (`- [x]`), note a piè di pagina (`testo[^1]` e, più sotto, `[^1]: la nota`, che finiscono in fondo al capitolo) e formule (`$x^2$`, che diventano simboli). Una sola regola è diversa da CommonMark, perché in un libro è più naturale: **ogni a capo va a capo anche nel libro**, e le righe scritte una sotto l'altra non si fondono in un unico paragrafo. Una riga vuota separa i blocchi di testo. Esportando in Markdown, RuscaWriter aggiunge le righe vuote che servono perché il file si legga allo stesso modo con qualunque programma che segue CommonMark.

---

## 6. Vista e aspetto

Quando l'area di scrittura è più larga della colonna di lettura, il testo sta su un **foglio** appoggiato su una scrivania di un tono più scuro, con i colori del tema scelto (anche nel modo scuro). Nei saggi, sotto il nome di ogni parte una barra sottile mostra le parole scritte rispetto all'obiettivo della parte, e una barra in basso quelle di tutto il saggio; a obiettivo raggiunto la barra si fa più quieta. Le segnalazioni della Revisione sono una linea sottile sotto le parole, non l'onda rossa degli errori di ortografia.

| Azione | Scorciatoia |
|---|---|
| Mostra/nascondi la colonna dei capitoli | Ctrl+L |
| Mostra/nascondi la colonna delle note | Ctrl+R |
| Schermo intero | F11 |
| Ingrandisci / riduci il carattere / dimensione predefinita | Ctrl++ / Ctrl+− / Ctrl+0 |
| Passa da chiaro a scuro | Ctrl+Maiusc+D |
| Scorciatoie da tastiera | Ctrl+? |

In Visualizza → Larghezza della colonna scegli Normale (testo fino a 760 pixel logici) o Larga (fino a 920). Su finestre strette il foglio si adatta. Cambiare font o corpo non ne altera la larghezza.

**Aspetto.** Il sottomenu Aspetto offre tre scelte. *Automatico* segue la modalità chiara o scura di GNOME (Impostazioni → Aspetto) e cambia insieme al sistema, anche mentre scrivi. *Chiaro* e *Scuro* fissano la scelta. Ctrl+Maiusc+D passa dall'uno all'altro. Barre, menu e dialoghi seguono il tema comune delle RuscaLinux OS Apps.

**Temi della pagina.** Nello stesso sottomenu si sceglie il colore della pagina di scrittura, dell'anteprima e delle note. Sono cinque, ciascuno in versione chiara e scura:

| Tema | Carattere |
|---|---|
| Ametista | I colori ufficiali di RuscaLinux: pagina bianca con un soffio di rosa, titoli e codice prugna; nello scuro pagina prugna e titoli rosa. |
| Classico | Lo stile di uno studio di scrittura professionale: pagina bianca nitida, inchiostro quasi nero, grigi freddi e titoli, codice e selezione in blu; nello scuro pagina carbone con testo grigio chiaro e blu smorzato. |
| Avorio · Salvia · Mezzanotte | Ctrl+Shift+F9 |

In tutti i temi il testo da scrivere sta intorno a 11:1, titoli, codice e note ad almeno 7:1 e i segni del Markdown (`**`, `#`, `` ` ``) ad almeno 4,5:1: smorzati, ma sempre leggibili.

---

## 7. Controllo ortografico

Si attiva quando sono installati `gir1.2-spelling-1` e un dizionario Hunspell. La lingua si sceglie per documento e viene salvata nel progetto. Gli apostrofi delle elisioni (per esempio *dell'anima*) sono gestiti correttamente. Per l'inglese britannico installa `hunspell-en-gb` e `hyphen-en-gb`.

---

## 8. Dizionari MDict

RuscaWriter consulta dizionari nel formato MDict senza bisogno di programmi aggiuntivi.

**Aggiungere un dizionario.** Apri menu principale → Dizionari. Ci sono due modi.

- **Aggiungi cartella…** è il modo consigliato: scegli la cartella del dizionario così come l'hai scaricata. RuscaWriter la copia intera nella libreria e aggiunge ogni `.mdx` che contiene, con i suoi `.mdd`, l'icona e i fogli di stile.
- **Aggiungi** sceglie un singolo file. Puoi indicare il `.mdx`, il `.mdd` o il `.png`: il programma prende sempre il `.mdx` con lo stesso nome e porta con sé i file che gli appartengono.

Un dizionario MDict è spesso una famiglia di file con lo stesso nome:

| File | Contenuto | Uso in RuscaWriter |
|---|---|---|
| `nome.mdx` | Lemmi e definizioni | Il dizionario vero e proprio |
| `nome.mdd`, `nome.1.mdd`, … | Immagini, suoni, fogli di stile | Le immagini delle voci, in «Mostra tutto» |
| `nome.png` | Icona | Accanto al nome, nell'elenco e nel foglietto |
| `nome.css` | Stile | Copiato insieme al dizionario |

I suoni e i fogli di stile non vengono usati: il foglietto mostra il testo con grassetto e corsivo, non una pagina web. Le immagini vengono prese solo dagli archivi `.mdd`, mai da internet.

**Formati supportati:** motore MDict 1.x, 2.x e 3.0; compressione assente, zlib o LZO; codifiche UTF-8, UTF-16, GB18030 e Big5; indice delle chiavi protetto. Non sono supportati i dizionari registrati, cioè quelli che richiedono un codice d'acquisto: vengono rifiutati con un messaggio chiaro.

**Prima apertura.** La prima volta il dizionario viene indicizzato in background, con una barra di avanzamento. L'indice resta in `~/.cache/ruscawriter/mdict/`, quindi le volte successive il dizionario è subito pronto. Se cancelli quella cartella, l'indice viene ricostruito.

**Consultazione.** Ci sono tre modi:

| Come | Cosa fare |
|---|---|
| Tastiera | Cursore sulla parola (o parola selezionata) e **Ctrl+D** |
| Mouse | **Ctrl+clic** sulla parola |
| Menu | Clic destro sulla parola → **Cerca nel dizionario** |

Accanto alla parola compare un piccolo foglietto con la definizione. **Mostra tutto** apre la voce completa con le sue immagini; se è lunga, scorre dentro il foglietto.

Per chiudere il foglietto basta un clic sulla **✕**, un clic in un punto qualsiasi del testo, il tasto **Esc**, oppure ricominciare a scrivere.

Se la parola esatta non c'è, RuscaWriter prova le forme di dizionario: *case* → *casa*, *houses* → *house*. Altrimenti mostra il lemma più vicino, indicando chiaramente che non è la parola cercata.

**Cartella dei dizionari.** Per impostazione predefinita i file aggiunti vengono copiati in `~/.local/share/ruscawriter/dictionaries/`, e le cartelle vi diventano sottocartelle. Quando togli un dizionario puoi cancellarne anche i file: vengono eliminati il `.mdx` con i suoi file compagni oppure, per una cartella copiata, esattamente i file copiati. Niente fuori dalla libreria viene mai cancellato. Nella stessa finestra si può cambiare cartella o disattivare la copia. L'ordine dell'elenco è l'ordine di consultazione e si modifica con le frecce.

**Se un dizionario non funziona.** Nell'elenco compare «⚠» seguito dal motivo. Gli altri dizionari continuano a funzionare. Se non ne funziona nessuno, il messaggio appare in una finestra.

---

## 9. Esportazione

Menu principale → Esporta:

| Formato | Note |
|---|---|
| PDF | Formati di pagina da libro, margini di rilegatura, testo giustificato, font incorporati. Ogni a capo inizia un capoverso rientrato; la pagina che apre un capitolo non ha testatina. La sillabazione richiede `python3-pyphen` e `hyphen-<lingua>`. |
| PDF tipografico (LuaLaTeX) | Il libro composto da LuaLaTeX, per la stampa: vedi sotto. Richiede `texlive-luatex` e `texlive-latex-recommended`, già presenti in RuscaLinux. |
| EPUB | Con copertina, frontespizio, colophon e indice |
| AZW3 | Richiede Calibre (`ebook-convert`), avviato in locale |
| ODT, DOCX | Per LibreOffice o Word |
| HTML, Markdown, TXT | Formati aperti e semplici |

### PDF tipografico

Menu principale → Esporta → *Esporta in PDF tipografico (LuaLaTeX)…* compone il libro con LuaLaTeX, il motore di TeX, come si fa per i libri da mandare in tipografia. Rispetto al PDF normale:

- **a capo sull'intero paragrafo**: TeX sceglie i punti a capo guardando tutto il paragrafo, così nel testo giustificato non ci sono righe troppo larghe o troppo strette;
- **microtipografia**: la punteggiatura sporge appena oltre il margine e le lettere si allargano o si stringono in modo impercettibile, per colonne più regolari;
- crenatura e legature di EB Garamond. Verifica i glifi delle scritture non latine nella prova di stampa.
- **struttura da libro**: copertina a pagina piena, frontespizio, colophon sul retro, indice con i numeri di pagina, capitoli che iniziano su pagina dispari, testatine (titolo del libro sulle pagine pari, capitolo sulle dispari), nessuna riga vedova od orfana.

Formato e margini sono quelli dell'impostazione pagina, che si apre prima della scelta del file. Giustificazione e sillabazione partono attive e il PDF tipografico le ricorda a parte, senza cambiare quelle del PDF normale. La sillabazione c'è per le lingue che hanno un dizionario `hyphen-<lingua>`: in RuscaLinux tutte quelle che si dividono in sillabe, tranne finlandese e turco, che in Debian non ce l'hanno. Il carattere è quello del libro (EB Garamond, di solito); i simboli che non ha arrivano da GNU FreeFont. Come nel PDF normale, ogni a capo del testo inizia un capoverso con il rientro della prima riga, e una riga vuota lascia mezzo rigo di spazio.

La composizione dura da qualche secondo a un minuto, secondo la lunghezza del libro, e avviene in un'altra attività: si può continuare a scrivere. La sillabazione è quella di Pyphen, la stessa del PDF normale. Tutto avviene sul computer, in una cartella temporanea che poi si cancella; il testo del libro non può mai diventare un comando di TeX.

### Impostazione pagina

Menu principale → Impostazione pagina (Ctrl+Maiusc+P) decide formato e margini del libro. Lo stesso dialogo si apre prima di ogni esportazione PDF, insieme alle opzioni di giustificazione e sillabazione.

| Campo | Significato |
|---|---|
| Formato | A5, 17 × 24 cm, A4, 5 × 8 pollici… |
| Modello | *Margini del formato* (quelli studiati per ciascun formato), *Canone classico* (interno, superiore, esterno e inferiore in proporzione 2:3:4:6, come nei libri tradizionali), *Esterno ampio per le note*, *Manoscritto* (2,54 cm su ogni lato). Modificando un valore il modello diventa *Personalizzati*. |
| Pagine affiancate | Margini speculari: l'interno sta a sinistra sulle pagine dispari e a destra su quelle pari. Senza questa opzione i margini sono semplicemente sinistro e destro. |
| Superiore, inferiore, interno, esterno | I quattro margini, in millimetri, centimetri o pollici. |
| Rilegatura | Spazio aggiunto al lato interno per la piega o la colla della rilegatura. |

L'anteprima mostra la doppia pagina con la gabbia del testo. Sotto si leggono la misura della gabbia e le battute per riga: fra 45 e 75 la lettura è comoda, e fuori da questa fascia compare un consiglio. Un margine sotto i 5 mm, o una gabbia troppo stretta o troppo bassa, spegne il pulsante e spiega il motivo.

I margini si salvano **nel documento**, un insieme per ogni formato: un libro riaperto si stampa come prima. Valgono per il PDF e anche per ODT e DOCX, che si aprono in LibreOffice o in Word già impaginati. Testatine e numeri di pagina si centrano sulla gabbia del testo.

---

## 10. File usati dal programma

| Percorso | Contenuto |
|---|---|
| `~/.config/ruscawriter/settings.json` | Impostazioni |
| `~/.local/share/ruscawriter/dictionaries/` | Dizionari aggiunti |
| `~/.cache/ruscawriter/mdict/` | Indici dei dizionari, eliminabili |
| `~/.cache/ruscawriter/pdf-tipografico/` | Sorgente e registro dell'ultimo PDF tipografico non riuscito, da allegare a una segnalazione; eliminabile |
| `<progetto>.rwr.autosave` | Copia automatica, accanto al progetto |
| `/usr/share/ruscawriter/` | Programma installato |
| `/usr/share/doc/ruscawriter/` | Questo manuale e la versione inglese |

---

## 11. Risoluzione dei problemi

| Problema | Cosa fare |
|---|---|
| Il programma non parte | Verifica che siano presenti `python3`, `python3-gi` e `gir1.2-gtk-4.0`; avvia `ruscawriter` da terminale per leggere l'errore |
| Niente controllo ortografico | Installa `gir1.2-spelling-1` e il dizionario `hunspell-<lingua>` |
| PDF senza sillabazione | Installa `python3-pyphen` e `hyphen-<lingua>` |
| Manca il PDF tipografico | `sudo apt install texlive-luatex texlive-latex-recommended` |
| «Composizione non riuscita» | Il messaggio riporta l'errore di TeX e la cartella con sorgente e registro; esporta il PDF normale e segnala il problema allegando quei file |
| Esportazione AZW3 impossibile | Installa Calibre, oppure esporta in EPUB |
| Dizionario con «⚠» | Leggi il motivo nell'elenco; verifica di aver scelto il `.mdx` e non il `.mdd` |
| Impostazioni strane | Chiudi il programma e rinomina `~/.config/ruscawriter/settings.json` |
| L'Editor non parte | Installa `ruscallama-engine`, importa un modello con RuscaModels e sceglilo in Preferenze → Editor |
| L'Editor è lento | Un modello più piccolo, o Preferenze → Editor → Usa la scheda grafica |
| Pacchetto sospetto | `sha256sum -c SHA256SUMS`, poi reinstalla |

---

## 12. Privacy e sicurezza

### Principi

| Principio | Regola |
|---|---|
| Dati elaborati | Solo in locale |
| Invio a server remoti | No |
| Invio su internet | No |
| Telemetria | No |
| Comandi pericolosi o dannosi | No |
| Raccolta di dati personali | No |
| Operazioni sensibili | Chiare e sotto il controllo dell'utente |

Tutti i dati elaborati da RuscaWriter rimangono in locale. Nessun dato o file viene inviato a server remoti né su internet. Il programma non contiene comandi pericolosi o dannosi per il sistema operativo.

### Come è realizzato

- **Nessuna rete.** Il codice non apre connessioni verso internet. I due collegamenti nella finestra Informazioni (sito e sorgenti) si aprono nel browser solo se li clicchi. **Una sola eccezione, facoltativa:** se scegli un modello per l'Editor, RuscaWriter avvia `ruscallama-engine` e gli parla solo dentro il computer (`127.0.0.1`), su una porta libera e con una chiave casuale leggibile solo da te (`rusca_engine.py`, lo stesso modulo di RuscaLLama e RuscaTranslator). Con «Nessun modello», il valore predefinito, non si apre nessuna connessione.
- **Progetti `.rwr`.** L'archivio viene letto in memoria e non viene mai estratto su disco, così un percorso malevolo all'interno (per esempio `../../.bashrc`) non può scrivere da nessuna parte. Ci sono anche dei limiti (20.000 file e 1 GB decompresso) contro gli archivi costruiti per esaurire la memoria. Un testo con codifica errata viene aperto lo stesso, senza crash.
- **Dizionari `.mdx` e `.mdd`.** Sono trattati come file non fidati. Ogni dimensione letta viene confrontata con un tetto prima di allocare memoria, la decompressione ha un limite per blocco e ogni lettura e rimando del decompressore LZO è controllato. Il testo delle definizioni viene ripulito prima di essere mostrato: niente script, niente stili, niente collegamenti esterni. Le immagini arrivano solo dagli archivi `.mdd` del dizionario (mai da internet né da altri file del disco); se ne decodificano solo i formati PNG, JPEG, GIF e WebP, fino a 8 MB ciascuna. Copiando una cartella, i collegamenti simbolici non vengono seguiti. Il programma è stato provato su centinaia di file corrotti di proposito: rispondono sempre con un messaggio d'errore, mai con un crash.
- **Cifrari.** RIPEMD-128, Salsa20/8 e XXH64 sono presenti solo per *leggere* i dizionari che li usano, mai per proteggere dati dell'utente.
- **Salvataggi atomici.** Progetti e impostazioni vengono scritti in un file provvisorio e poi rinominati.
- **Programmi esterni.** L'unico è Calibre (`ebook-convert`), avviato solo quando esporti in AZW3, senza shell e con gli argomenti passati come elenco, con un limite di 5 minuti.
- **Permessi.** I file di progetto vengono creati leggibili solo dal proprietario (0600). Il programma non richiede né usa privilegi di amministratore. Solo l'installazione del pacchetto richiede `sudo`.
- **Dipendenze.** Solo la libreria standard di Python e GTK 4. I componenti facoltativi vengono dai repository Debian.
- **Integrità.** Ogni pacchetto è accompagnato da `SHA256SUMS`: verificalo sempre prima di installare.

### Segnalare un problema di sicurezza

Scrivi a **info@ruscalinux.org** indicando la versione (menu principale → Informazioni), i passi per riprodurre il problema e, se puoi, un file di esempio. Non pubblicare il dettaglio della vulnerabilità prima che sia corretta. È supportata solo l'ultima versione pubblicata.

---

## 13. Licenze

Il codice è distribuito con licenza GPL-3.0 o successiva: https://www.gnu.org/licenses/gpl-3.0.html

| Componente | Licenza | Percorso |
|---|---|---|
| Regola dell'evidenziato `==testo==` (porting di markdown-it-mark, struttura da markdown-it-py) | MIT | `src/ruscawriter/markdown_it_mark.py` |

Il lettore MDict, i decompressori e i cifrari sono scritti da zero per questo progetto e ricadono sotto la GPL-3.0.

---

## 14. Nota IA

La nota sull'uso di strumenti di intelligenza artificiale è nella finestra Informazioni del programma e nel file `NOTA-IA.md` del repository di RuscaLinux.

## 15. Dal testo al libro (F1)

Apri **Dal testo al libro** dal menu principale o premi F1. Ogni riga con una freccia
apre lo strumento indicato. Chiudi la guida per riprendere da dove eri rimasto.

1. **Scrivi**. Organizza il lavoro nella scaletta. Salva il progetto .rwr e
   conserva una copia prima delle revisioni importanti.
2. **Rivedi**. F7 apre i controlli a regole. Se scegli un modello locale nelle
   preferenze, puoi chiedere anche le note dell’Editor. Una lettura parziale non
   copre tutto il testo. Se il testo cambia durante la lettura, ripeti l’analisi.
3. **Impagina**. Compila il frontespizio e scegli il formato finito e i margini.
   L’anteprima del testo non simula i salti di pagina del PDF.
4. **Esporta**. Le segnalazioni della guida sono indicative e si aggiornano
   alla riapertura. Controlla l’EPUB su un lettore e prova a cambiare il corpo
   del testo. Per la stampa esamina il PDF a pagine affiancate e stampa una
   prova senza ridimensionamento. Il PDF tipografico richiede LuaLaTeX.
   Chiedi allo stampatore i requisiti per abbondanze, colore e formato PDF.

## 16. Il tavolo di scrittura

La colonna di sinistra mostra il numero e le parole di ogni capitolo. Il
conteggio è indicativo e include il testo Markdown. Per leggere un titolo
abbreviato, lascia il puntatore sulla riga. Accanto al titolo centrale trovi
concentrazione (F9), impostazione pagina e il menu di esportazione.
F9 nasconde temporaneamente entrambi i pannelli. Premilo ancora per tornare
alla disposizione iniziale. F11 controlla separatamente lo schermo intero.

## Carte e sezioni dell’edizione

Premi Ctrl+Maiusc+F9 per confrontare le cinque carte. Il modo chiaro o scuro si regola separatamente. La carta riguarda lo schermo e non cambia lo sfondo del libro esportato.

Apri Sezioni editoriali. In Opera compila titolo e autore. In Copertina scegli l'immagine e verifica la destinazione PDF. In Sezioni espandi una voce, inserisci il testo e scegli PDF, EPUB o entrambi. Le sezioni vuote vengono ignorate. L'ordine è prestabilito. In Edizione imposta lingua, dati dell'ebook e profilo tipografico. Il profilo regola famiglia e corpo per i PDF. Per formato e margini usa Impostazione pagina. Salva il progetto prima di chiudere.

Per i documenti installa fonts-freefont-ttf. FreeSerif, FreeSans e FreeMono sono disponibili come alternative. Ricontrolla le interruzioni di pagina nei progetti convertiti e i simboli poco comuni. Il lettore EPUB può usare caratteri propri.

## Seguire la revisione del manoscritto

Seleziona un capitolo. Sotto l’elenco, apri il pulsante che mostra il suo stato. Scegli Bozza, Da rivedere o Pronto. È una valutazione dell’autore. Modificare il testo non cambia automaticamente lo stato. I vecchi progetti partono da Bozza. Salva il file .rwr per mantenere le scelte. Usa una copia con le versioni precedenti, che potrebbero scartare gli stati.

La barra Pronti conta i capitoli completati. Il pulsante Da rivedere passa al prossimo capitolo segnalato e riparte dall’inizio dopo l’ultimo. È visibile se almeno un capitolo richiede attenzione. Il controllo è indipendente dai suggerimenti di revisione F7.

Sopra il foglio trovi le scorciatoie per carte e sezioni editoriali. La scrivania compare con spazio sufficiente. L’anteprima è una vista di lettura, la paginazione definitiva va verificata sul PDF. La durata di lettura è stimata a 200 parole al minuto sui capitoli, inclusi eventuali segni Markdown conteggiati come parole.

## Leggibilità

Apri Visualizza → Caratteri con Ctrl+Maiusc+K. La prima scelta regola il carattere a schermo e mostra un esempio alla dimensione corrente. La seconda riguarda il PDF. Il carattere di scrittura predefinito è Courier Prime. Le preferenze confermate in Caratteri hanno precedenza per tutti i progetti. Per ripristinare il monospaziato originale scegli Courier Prime. La dimensione salvata nel progetto viene rispettata. Barre e pannelli della finestra principale prendono la tinta della carta. Ametista, il tema predefinito nel chiaro e nello scuro, usa i colori comuni di RuscaLinux.

## Scrivania

L’area di scrittura parte in Courier Prime a 14 pt se non sono presenti preferenze o valori salvati. Il menu Libro raccoglie Sezioni editoriali, Impostazione pagina ed Esporta. Per regolare il corpo del PDF entra in Libro → Sezioni editoriali → Edizione e seleziona Personalizzato. Il valore iniziale è 14 pt. Nei progetti precedenti viene recuperato il corpo salvato. I profili come Romanzo continuano a usare la propria misura. Modificare la dimensione a schermo non cambia il corpo del PDF.

Il riepilogo di avanzamento appare da due capitoli in poi. Il pulsante di stato sotto l’elenco offre anche i comandi di spostamento. Puoi usare Ctrl+Maiusc+Freccia su o giù.

Le Note mostrano il titolo del capitolo corrente. La guida in grigio scompare quando inizi a lavorare e non viene salvata. Prossima nota passa al successivo capitolo annotato e torna al primo dopo l’ultimo. Il pulsante compare solo se esiste un altro capitolo con appunti. Salva il progetto per conservare le note.

## Tipografia originale

Premi Ctrl+Maiusc+K. Cerca Courier Prime nella prima tendina ed EB Garamond nella seconda. I caratteri inclusi sono nelle quattro varianti originali e i testi OFL sono nella cartella assets. A schermo il corpo iniziale è 14 pt. Le preferenze esplicite restano valide. Le impostazioni GNU implicite delle precedenti prove tornano a Courier Prime.

In Libro → Sezioni editoriali → Edizione, i profili Romanzo, Saggio, Tascabile e Poesia usano EB Garamond. Manuale usa FreeSans. Personalizzato usa la seconda tendina e il corpo PDF scelto in Edizione. Verifica le interruzioni di pagina dei vecchi libri. L’EPUB suggerisce EB Garamond e il lettore può sostituirlo.

Le tendine cercano le famiglie TrueType installate con stile normale. La scelta PDF richiede contorni statici e flag OS/2 fsType pari a zero per le varianti rilevate. Verifica la licenza e la disponibilità degli stili prima della pubblicazione. I font locali non sono aggiunti al progetto o al pacchetto del programma.

## Aggiornamento 0.9

### Progetti precedenti

Apri direttamente il file .rwr. Il programma legge i capitoli e le note numerati anche se usano estensioni diverse (.md e .txt). Al salvataggio li registra nel formato corrente. Se trova testi in conflitto per lo stesso capitolo o metadati illeggibili, interrompe l’apertura. Conserva l’originale per il recupero.

Alla prima sovrascrittura dopo l’apertura viene creata una copia accanto al progetto, per esempio Libro.rwr.bak. Se esiste già, vengono usati .bak.1, .bak.2 e così via: il numero più alto è la copia più recente. Si tengono le ultime 5 copie, le più vecchie si eliminano a salvataggio riuscito. Se la copia fallisce la sovrascrittura si interrompe. Per recuperare una versione, duplicala con un nome nuovo come Libro-recuperato.rwr e aprila. Le copie occupano spazio e contengono il manoscritto completo. Una vecchia versione del programma potrebbe perdere i campi più recenti se salva di nuovo il progetto.

### Finestra e lettura

Da 1200 pixel logici puoi tenere aperti Capitoli e Note insieme. Fra 800 e 1199 puoi alternarli. Sotto 800 si aprono sopra al testo. Sotto 960 trovi lingua e corpo nel menu della barra inferiore. Ridimensiona la finestra e verifica che le preferenze della vista ampia rimangano disponibili.

Le cinque carte sono Ametista, Classico, Avorio, Salvia e Mezzanotte. Ognuna ha una variante chiara e una scura. Le preferenze Pergamena e Grafite passano rispettivamente ad Avorio e Classico. In assenza di preferenze si parte da Avorio in chiaro e Mezzanotte in scuro. Il corpo iniziale di Courier Prime è 14 pt. Il corpo di lettura è indipendente dal PDF.

## Aggiornamento 0.10

### Versioni del capitolo

Apri La banchina nel libro Maree. In Libro → Versioni del capitolo seleziona la prima stesura e leggi l’anteprima. Ripristina solo dopo aver verificato testo e note. Prima del ripristino il programma conserva la versione corrente. Puoi così tornare sui tuoi passi. Per creare una versione a mano scegli un nome e premi Crea versione. Salva il progetto con Ctrl+S.

Le versioni riguardano il testo Markdown e le note del capitolo. Titoli personalizzati, stato, immagini e impaginazione restano quelli del progetto corrente. Usa una copia completa per conservare anche questi elementi. Le versioni occupano spazio fino a quando le elimini con il cestino. Eliminando il capitolo elimini anche le sue versioni e osservazioni.

### Osservazioni editoriali

Seleziona un brano, poi apri Libro → Osservazioni editoriali. Scrivi un promemoria e scegli Aggiungi. Puoi anche usare il segnalibro di una segnalazione riferita a un capitolo nel pannello Revisione. La citazione conserva i primi 500 caratteri del brano al momento della creazione. Rimane invariata se modifichi il testo. Segna l’osservazione come risolta oppure riaprila. Salva con Ctrl+S. Ogni correzione al manoscritto rimane a tua discrezione.

### Compatibilità e riservatezza

Il contenitore resta TAR.GZ. Le voci facoltative revisions.json ed editorial.json hanno un identificatore di formato interno e usano rw_chapter_id in meta.json → parts per seguire i capitoli spostati. Gli archivi senza queste funzioni continuano a usare la struttura precedente. Stili e pagina restano nei metadati esistenti.

Il file .rwr e i suoi backup possono contenere stesure scartate e osservazioni private. Prima di condividerli controlla il contenuto. Per la sola lettura invia il PDF o l’EPUB. Usa una copia per le versioni precedenti del programma. Paperjet originale può leggere il testo corrente ma può scartare versioni e osservazioni al salvataggio.

## Aggiornamento 0.11

### Revisione guidata con modello locale

Per provare il kit chiudi RuscaWriter e avvia `bash PROVA.sh --editor` nella cartella kit. Il programma apre un esempio con errori intenzionali. Servono ruscallama-engine e un modello GGUF già importato con RuscaModels. Il kit usa preferenze proprie e, in questa modalità, registra i percorsi locali dei modelli nella nuova cartella di prova. Il modello non è incluso.

1. Premi Ctrl+, e scegli il modello in Preferenze → Editor. Apri la scheda Editor nel pannello destro.
2. Scegli Correzione di bozze e premi Revisione guidata. Nell’esempio verifica se rileva il disaccordo in «Le finestre era aperte». Non tutti i modelli rilevano gli stessi problemi.
3. Usa Vai al passo per verificare la citazione. Il segnalibro conserva il rilievo in Libro → Osservazioni editoriali. Salva con Ctrl+S. Fatto attenua temporaneamente la scheda. Solo l’autore interviene sul testo.
4. Per esaminare un singolo passaggio selezionalo e attiva Solo selezione. Se manca la selezione, il comando si ferma. Il profilo e la casella valgono solo per Revisione guidata.

Narrativa cerca incoerenze di voce, tempo e punto di vista. Saggistica cerca passaggi logici e affermazioni da documentare. Il modello non consulta fonti. I brani vengono letti separatamente, quindi le contraddizioni tra blocchi possono sfuggire.

Il programma divide il Markdown in blocchi fino a 3600 caratteri, verifica le citazioni letterali univoche nel blocco e scarta le riscritture riconoscibili. Con Saggistica, il profilo iniziale, ogni blocco è letto come nelle Note dell’editor: la Revisione sceglie prima le regole e gli esempi da dare al modello, e non c’è un secondo giudizio. Con Correzione di bozze e Narrativa il programma chiede allo stesso modello un secondo giudizio sui candidati validi: è un filtro, non una conferma indipendente, e lascia fino a quattro note per blocco. Le note sono al massimo 60 in tutto. I blocchi con risposta non interpretabile sono indicati separatamente. Ferma annulla il lavoro in corso. Se modifichi il capitolo durante la lettura, ripeti l’analisi.

Il modello locale riceve il brano in esame, le istruzioni e, al secondo passaggio, le segnalazioni candidate. Con Saggistica riceve anche il titolo, la tesi, il lettore e lo scopo della parte. Il Markdown può contenere note a piè di pagina o commenti in linea. Le note del pannello laterale e le versioni precedenti non vengono inviate. Le osservazioni conservate sono incluse nel file .rwr e nei backup.

### Coerenza del saggio

Nei saggi, con un modello scelto in Preferenze → Editor, la pagina Editor ha anche **Coerenza del saggio**. Legge tutte le parti e controlla due cose: se uno stesso termine è definito in due modi in parti diverse, e se l’ultima parte risponde alla domanda e alla tesi della Scheda o sostiene il contrario. Non cerca le altre contraddizioni fra le parti (date, quantità, conclusioni troppo larghe): nelle prove il modello sbagliava troppo spesso. Rileggile tu. Per un passo solo resta la Revisione guidata.

1. Scrivi almeno due parti. Domanda e tesi nella Scheda non sono obbligatorie, ma senza non si possono confrontare.
2. Premi Coerenza del saggio. L’avanzamento conta prima le letture, poi i confronti. Un saggio lungo richiede diversi minuti. Ferma interrompe.
3. Ogni rilievo mostra i due passi. Vai al passo li seleziona nel testo, il segnalibro conserva il rilievo in Libro o Saggio → Osservazioni editoriali, Ignora lo toglie dalla pagina.
4. Se cambi il testo, la Scheda o l’ordine delle parti, i rilievi restano leggibili ma i collegamenti si spengono. Ripeti la verifica: finché il programma resta aperto rilegge solo le parti cambiate.

Il programma tiene solo i passi che ritrova nel testo e scarta i rilievi che non indicano due parti diverse. I rilievi restano domande: il modello può sbagliare, e «nessun contrasto trovato» non dimostra che il saggio sia coerente. Le parti che non è riuscito a leggere sono elencate. Le note private, le versioni e le osservazioni non vengono lette. Il modello non controlla le fonti.

## Aggiornamento 0.14

Dopo un punto e uno spazio, digitando «è» ottieni «È». Le frasi incollate restano invariate.

### Genera la prima di copertina

Scegli Libro → Sezioni editoriali → Copertina → Genera. Serve python3-pil. Per una copertina già completa usa invece Allega nella scheda Copertina.

Solo testo propone una cornice Essenziale. Scegli Doppia, Letteraria con fregi, oppure Nessuna. I quattro stili illustrati richiedono un’immagine PNG, JPEG o WebP. Classica la incornicia sopra il titolo. Editoriale la dispone nella metà inferiore. Contemporanea usa fasce per il testo su una foto a tutta pagina. Fotografica sovrappone i testi alla foto con una sfumatura per la leggibilità.

Con Scegli carica una tua immagine. Regola zoom, posizione orizzontale e verticale e luminosità guardando l’anteprima. Puoi muovere la fotografia lungo gli assi dove c’è spazio di ritaglio. Aumenta lo zoom per creare più spazio. Ripristina immagine riporta i cursori ai valori iniziali. Togli disabilita la conferma finché non scegli una nuova foto o torni a Solo testo.

Miniatura mostra la resa a dimensioni ridotte. Per la stampa controlla l’avviso sotto 300 ppi effettivi dopo il ritaglio. Per i fondi uniformi compare anche un avviso se il contrasto è inferiore a 4,5 a 1. Verifica visivamente il testo sulle fotografie. Usa come copertina trasferisce il risultato alle sezioni editoriali. Conferma le sezioni e salva con Ctrl+S.

Il progetto conserva il PNG finale RGB a 300 DPI. Conserva a parte la foto originale. Il generatore produce solo la prima di copertina, senza dorso, retro o abbondanze. Le immagini già salvate nei progetti precedenti restano invariate fino alla sostituzione.

## Aggiornamento 0.15

Menu principale → Salva con nome… (Ctrl+Maiusc+S) apre il selettore anche se il progetto è già su disco. Scegli un nome diverso o un’altra cartella. L’estensione .rwr è automatica. Da quel momento Ctrl+S e il salvataggio automatico seguono la nuova copia. L’originale resta invariato se la destinazione è diversa. Il titolo nella Scheda del saggio rimane indipendente dal nome del file. Passa il puntatore sul titolo della finestra per leggere il percorso.

Nel saggio breve fai clic su Guida per aprire o richiudere i suggerimenti. F9 richiude i dettagli. Nella Scheda imposta la lunghezza totale. Ripartisci propone di dividere le parole ancora da assegnare tra le parti con obiettivo zero. Le quantità già impostate restano invariate. Se la somma supera il totale compare un avviso. Il numero di parole ancora da scrivere si basa sul testo effettivo. Il menu Saggio contiene le azioni editoriali del menu Libro.
