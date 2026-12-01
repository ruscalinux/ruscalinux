# RuscaVox 1.99.3 — Manuale

**Versione** 1.99.3 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

RuscaVox va dalla voce al testo e dal testo alla voce, **su questo computer**. Ha due modalità:

- **Trascrivi**: il parlato di un **video** o di un **file audio** diventa testo, con un modello di riconoscimento vocale **Whisper** e **ruscawhisper-engine** (whisper.cpp, componente esterno con licenza MIT). Il risultato si salva come documento **Markdown** e come **sottotitoli SRT**.
- **Leggi ad alta voce**: un **documento Markdown**, oppure dei **sottotitoli SRT** rispettandone i tempi, diventa audio, con un modello di **sintesi vocale** e `llama-tts` di **ruscallama-engine** (llama.cpp, componente esterno con licenza MIT). L'audio si salva in **WAV**, **FLAC**, **Opus** o **MP3**.

Un testo appena trascritto si legge ad alta voce con un clic.

---

## 1. Requisiti

- RuscaLinux o Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7;
- i pacchetti `ruscawhisper-engine`, `ruscallama-engine` (con `llama-tts`) e `ffmpeg`;
- per trascrivere, un **modello Whisper** in formato ggml (un file `.bin`); per leggere ad alta voce, un **modello di sintesi vocale** in GGUF con il suo file **mmproj**. Vedi il punto 3.

## 2. Le due modalità

Il selettore in alto passa da **Trascrivi** (Alt+1) a **Leggi ad alta voce** (Alt+2); se la finestra è stretta, il selettore scende in basso. Ogni modalità tiene il suo file, il suo lavoro e il suo registro del motore: passare dall'una all'altra non perde niente.

- **Apri** (Ctrl+O) sceglie da solo la modalità dal file: video e audio si trascrivono, documenti (`.md`, `.markdown`, `.txt`) e sottotitoli (`.srt`) si leggono ad alta voce. Vale anche per un file trascinato sulla finestra e per **Apri con → RuscaVox** nel gestore dei file.
- Nel menu delle applicazioni (clic destro sull'icona) ci sono **Trascrivi un video o un audio** e **Leggi ad alta voce un documento**, che aprono la finestra sulla modalità giusta.
- **Un modello per volta.** I due modelli non stanno insieme nella memoria della scheda grafica: mentre una modalità lavora, l'altra aspetta. Il selettore segna con un punto la modalità che sta lavorando mentre guardi l'altra.

## 3. I modelli

I modelli non fanno parte del programma: sono file che si importano una volta sola, con **RuscaModels**, il pannello unico dei modelli di RuscaLinux. Dal menu principale, **Gestisci i modelli…** apre RuscaModels sulla pagina della modalità in cui sei (la stessa voce è nelle **Preferenze**). Un modello importato compare in RuscaVox da solo, senza riavviare. RuscaVox non scarica nulla, e ogni modello ha la propria licenza, che va rispettata.

**Per trascrivere** (pagina *Trascrizione (Whisper)*): un file come `ggml-large-v3-turbo.bin`, che finisce in `~/.local/share/ruscalinux/models/whisper/`. I modelli Whisper per whisper.cpp hanno nomi come `ggml-tiny.bin`, `ggml-base.bin`, `ggml-small.bin`, `ggml-medium.bin`, `ggml-large-v3.bin` e `ggml-large-v3-turbo.bin`. I più grandi sono più precisi, più lenti e chiedono più memoria; quelli con `.en` nel nome capiscono solo l'inglese. Con più modelli RuscaVox propone il più grande.

**Per leggere ad alta voce** (pagina *Sintesi vocale*): il modello **e** il suo mmproj, che finiscono in `~/.local/share/ruscalinux/models/tts/`. Per esempio, da [ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF](https://huggingface.co/ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF):

- `Qwen3-TTS-12Hz-1.7B-Base-Q8_0.gguf` (1,85 GB), oppure la versione `bf16` per la qualità massima, o `Q4_K_M` se la memoria è poca;
- `mmproj-Qwen3-TTS-12Hz-1.7B-Base-bf16.gguf` (669 MB) o `…-Q8_0.gguf` (446 MB).

RuscaVox abbina ogni modello al mmproj con lo stesso nome (a parte la parola «mmproj» e la precisione, come `Q8_0` o `bf16`); se nella cartella c'è un solo mmproj usa quello. Fra più mmproj adatti sceglie il più preciso. Le **Preferenze** mostrano quale mmproj sta usando. Con più modelli propone il file più grande, cioè il più preciso.

I modelli si cambiano nelle **Preferenze** (Ctrl+,). L'amministratore può mettere modelli per tutti gli utenti in `/usr/share/ruscalinux/models/whisper/` e `/usr/share/ruscalinux/models/tts/`.

## 4. Trascrivere

1. **Apri** il video o l'audio (Ctrl+O), oppure trascinalo sulla finestra.
2. Scegli la **lingua parlata**. **Rileva la lingua** lascia decidere al modello, che ascolta i primi secondi: comodo, ma su un inizio con musica o silenzio può sbagliare.
3. Premi **Trascrivi** (Ctrl+Invio). Il testo compare mentre viene riconosciuto; la barra in basso mostra a che punto si è, con **Ferma** (Esc).
4. Salva dal pulsante **Salva** nella barra del titolo: **Salva in Markdown…** (Ctrl+S) o **Salva i sottotitoli (SRT)…** (Ctrl+E). Puoi salvare entrambi.

Il nome proposto è quello del file di partenza, nella stessa cartella: `lezione.mp4` → `lezione.md` e `lezione.srt`. Un file `.srt` con lo stesso nome del video, accanto al video, viene caricato da solo dalla maggior parte dei lettori.

La durata dipende dal modello e dal computer: con un modello grande e senza scheda grafica, un'ora di parlato può richiedere più di un'ora.

### Che cosa si ottiene

| Formato | Contenuto |
|---|---|
| Markdown (`.md`) | Un titolo con il nome del file e il testo a paragrafi. Un paragrafo nuovo comincia dopo una pausa di almeno due secondi, o alla fine di una frase quando il paragrafo è già lungo. Si apre con RuscaMark o RuscaWriter |
| SRT (`.srt`) | Un sottotitolo numerato per ogni segmento riconosciuto, con l'orario di inizio e di fine. UTF-8 |

Nel Markdown il parlato resta testo: asterischi, cancelletti, indirizzi e altri caratteri che Markdown leggerebbe come formattazione sono protetti con la barra rovesciata.

**Lingua del parlato.** Lasciala su **Automatica**, oppure scegli quella che si parla davvero nel video. Una lingua sbagliata (per esempio «Italiano» per un video russo) non traduce: Whisper inventa un testo nella lingua indicata, spesso con frasi ripetute all'infinito. Per tradurre, trascrivi nella lingua originale e usa RuscaTranslator o RuscaDubbing.

**Ripetizioni e silenzi.** Quando Whisper «si incanta» e ripete la stessa frase, RuscaVox toglie le ripetizioni. Se scarichi il modello Silero VAD di whisper.cpp (`ggml-silero-v6.2.0.bin`, da huggingface.co/ggml-org/whisper-vad) e lo metti fra i modelli, la trascrizione salta silenzi e musica, dove Whisper tende a inventare frasi; RuscaVox lo usa da solo, e non lo propone fra i modelli di trascrizione.

**La trascrizione automatica va riletta.** Un modello può sbagliare nomi, numeri e parole rare, e nei tratti di silenzio o di musica può scrivere frasi che nessuno ha detto. Per correggere il testo apri il file salvato con RuscaMark; per i sottotitoli, con un editor di testo o di sottotitoli.

**Formati di ingresso.** Video e audio che **FFmpeg** sa leggere: MP4, MKV, WebM, MOV, AVI, MPEG, MP3, WAV, FLAC, Ogg, Opus, M4A e altri. Di un video si usa la prima traccia audio. Il file di partenza non viene mai modificato.

## 5. Dalla trascrizione alla voce

Quando la trascrizione è finita, accanto a **Trascrivi** compare **Leggi il testo ad alta voce** (la stessa voce è nel menu principale). Il testo passa alla modalità **Leggi ad alta voce**, già pronto: la lingua della voce diventa quella riconosciuta da Whisper, se il modello della voce la conosce. Premi **Genera l'audio** per sentirlo.

Il testo si legge come documento, a paragrafi. Per una voce che parli **ai tempi del video**, salva i sottotitoli (Ctrl+E) e aprili: ogni frase partirà all'ora del suo sottotitolo (punto 7). Per un doppiaggio in un'altra lingua usa RuscaDubbing, che trascrive, traduce e dà voce in un passo solo.

La trascrizione resta nella sua modalità finché non la salvi o la scarti.

## 6. Leggere un documento

1. **Apri** il documento (Ctrl+O), oppure trascinalo sulla finestra. Si aprono file `.md`, `.markdown` e `.txt`.
2. La finestra mostra **il testo come verrà letto**: senza asterischi, cancelletti, indirizzi dei link e rimandi alle note; le formule in simboli.
3. Scegli la **lingua della voce** e premi **Genera l'audio** (Ctrl+Invio). La frase in lettura è in grassetto e sottolineata; la barra in basso dice a che punto si è e quanto manca, con **Ferma** (Esc).
4. Quando l'audio è pronto lo ascolti nella barra in basso e lo salvi dal pulsante **Salva**: **WAV** (Ctrl+S), **FLAC**, **Opus** o **MP3**.

Come si legge un documento:

| Elemento | Lettura |
|---|---|
| Titoli | Letti, seguiti da una pausa lunga |
| Paragrafi | Letti; i più lunghi si dividono alle fine delle frasi |
| Elenchi | Una voce per volta; negli elenchi numerati si legge il numero |
| Tabelle | Una riga per volta, celle separate da una breve pausa |
| Formule | Lette nei simboli Unicode (x², α, ≈) |
| Linea orizzontale | Una pausa più lunga |
| Blocchi di codice, note a piè di pagina | Saltati, salvo che tu li attivi nelle **Preferenze** |

## 7. Leggere dei sottotitoli

Apri un file `.srt`: la finestra mostra ogni sottotitolo con la sua ora. Con **Genera l'audio** ogni frase parte **all'ora del suo sottotitolo**, e l'audio dura fino alla fine dell'ultimo sottotitolo. Puoi usarlo come traccia di doppiaggio, per esempio con i sottotitoli di una trascrizione.

- Tag come `<i>` e `{\an8}`, descrizioni di suoni fra parentesi quadre (`[musica]`) e note musicali (♪) non si leggono; i trattini dei dialoghi si tolgono.
- Ogni frase ha a disposizione il tempo fino al sottotitolo dopo. Se la voce è più lunga, si **accelera** senza cambiare il tono, fino alla **velocità massima** scelta nelle Preferenze (1,3 volte se non la cambi).
- Se non basta, la frase **slitta in avanti** quanto serve: due voci non si sovrappongono mai. Alla fine RuscaVox dice quanti sottotitoli ha accelerato e spostato, e di quanto al massimo.

Per stare meglio nei tempi: una lingua più sintetica, una velocità massima un po' più alta, oppure sottotitoli meno fitti.

## 8. Qualità della voce

- **Una voce uguale per tutte le frasi.** I modelli «Base» come Qwen3-TTS, senza una **voce di riferimento**, inventano una voce a ogni frase: il seme non basta, perché cambiando il testo cambia anche la voce. Con una voce di riferimento ogni frase parte dalla stessa voce, dall'inizio alla fine. Ci sono due modi per averne una:
  - **Crea una voce** (menu principale, o Preferenze → Leggi ad alta voce). RuscaVox legge una frase di prova con una voce del modello. **Un'altra voce** ne prova un'altra; quando ne trovi una che ti piace, dalle un nome e premi **Tieni questa voce**: viene salvata in `~/.local/share/ruscalinux/voices/` e diventa la voce di riferimento. La frase di prova è nella lingua della voce scelta nella finestra.
  - **Una registrazione**: nelle **Preferenze**, il pulsante accanto a **Voce di riferimento** sceglie un file audio (WAV o MP3) con circa 10 secondi di parlato chiaro, senza musica né rumori. Usa la tua voce, o una voce che hai il permesso di usare.

  La riga **Voce di riferimento** elenca le voci salvate: puoi cambiarle quando vuoi, o scegliere **Nessuna**. Per rinominare o eliminare una voce, apri la cartella delle voci. Le stesse voci si usano in RuscaDubbing.
- **Voce del modello.** Alcuni modelli, come Pocket TTS, hanno voci già pronte: scrivi il nome nella riga **Voce del modello**.
- **Seme.** Lo stesso seme dà sempre la stessa lettura, ed è quello che rende uniforme la voce fra una frase e l'altra. Se una lettura non ti piace, cambialo.
- **Precisione.** `bf16` suona meglio di `Q8_0`, che suona meglio di `Q4_K_M`; i file più precisi sono più grandi e più lenti.
- **Volume.** **Regola il volume** porta tutto l'audio a un livello uniforme (EBU R128, −16 LUFS, come nei podcast).
- **Formati.** WAV e FLAC non perdono nulla; Opus (160 kbit/s) e MP3 (qualità massima) sono più piccoli e vanno bene per l'ascolto.

**Velocità.** `llama-tts` legge una frase per volta: a ogni frase carica il modello, genera la voce ed esce. È più lento di un motore sempre acceso, ma non apre nessuna porta, nemmeno dentro il computer. Con la **scheda grafica** la lettura è molto più veloce; un documento lungo o un film richiedono comunque tempo. La barra in basso stima quanto manca.

## 9. Preferenze

Le Preferenze (Ctrl+,) hanno tre pagine; si aprono su quella della modalità in cui sei.

**Trascrivi**

| Opzione | Effetto |
|---|---|
| Modello | Scelta tra i modelli Whisper trovati |
| Gestisci i modelli… | Apre RuscaModels sulla pagina dei modelli Whisper |
| Scheda grafica (Vulkan) | Molto più veloce; spenta per impostazione predefinita perché alcuni driver si bloccano |
| Scheda da usare | Con più schede grafiche (per esempio quella integrata e una NVIDIA o AMD): **Automatica** lascia scegliere al motore, altrimenti si usa la scheda indicata. Se la scheda scelta non c’è più, si torna alla scelta automatica |
| Thread della CPU | Consigliati tanti quanti i core fisici |

**Leggi ad alta voce**

| Opzione | Effetto |
|---|---|
| Modello | Scelta fra i modelli trovati; sotto il nome, il mmproj abbinato |
| Gestisci i modelli… | Apre RuscaModels sulla pagina della sintesi vocale |
| Voce di riferimento | Nessuna, una delle voci salvate, o un file audio scelto con il pulsante accanto |
| Crea una voce | Prova le voci del modello e salva quella che ti piace (punto 8) |
| Apri la cartella delle voci | Apre `~/.local/share/ruscalinux/voices/` |
| Voce del modello | Nome di una voce già pronta del modello (facoltativo) |
| Leggi i blocchi di codice / Leggi le note a piè di pagina | Spenti per impostazione predefinita |
| Velocità massima nei sottotitoli | Da 1 (mai accelerare) a 2 |
| Regola il volume | Acceso per impostazione predefinita |
| Seme | 42 se non lo cambi |
| Scheda grafica (Vulkan) | Accesa per impostazione predefinita; spegnila se il driver dà problemi |
| Scheda da usare | Con più schede grafiche: **Automatica** lascia scegliere al motore |
| Thread della CPU | Consigliati tanti quanti i core fisici |

**Aspetto**

| Opzione | Effetto |
|---|---|
| Tema | Segue il sistema, chiaro o scuro |
| Dimensione del testo | Della trascrizione e del testo da leggere; anche con Ctrl++ e Ctrl+−, Ctrl+0 torna a quella di sistema |

Le impostazioni sono in `~/.config/ruscavox/settings.json`. Alla prima apertura RuscaDubbing usa i modelli, la scheda grafica e la voce di riferimento scelti qui.

## 10. Scorciatoie

| Scorciatoia | Azione |
|---|---|
| Ctrl+O | Apri |
| Alt+1 / Alt+2 | Trascrivi / Leggi ad alta voce |
| Ctrl+Invio | Trascrivi, o Genera l'audio |
| Esc | Ferma |
| Ctrl+S | Salva in Markdown (Trascrivi) o in WAV (Leggi ad alta voce) |
| Ctrl+E | Salva i sottotitoli (SRT) |
| Ctrl+, | Preferenze |
| Ctrl++ / Ctrl+− / Ctrl+0 | Testo più grande / più piccolo / dimensione di sistema |
| Ctrl+? | Scorciatoie da tastiera |
| F10 | Menu principale |
| Ctrl+W / Ctrl+Q | Chiudi finestra / Esci |

## 11. Privacy e sicurezza

- Tutto avviene su questo computer. RuscaVox non usa la rete in nessun modo: nemmeno le connessioni locali che altri strumenti usano per parlare con il proprio motore.
- I motori non contengono codice di rete e non aprono porte: `whisper-cli` legge un file audio e scrive la trascrizione, `llama-tts` legge un testo e scrive un file audio. Partono, lavorano ed escono.
- FFmpeg è avviato in modo da leggere solo file locali.
- Durante il lavoro l'audio sta in `~/.cache/ruscavox/` (`trascrizione/` e `voce/`), leggibile solo dall'utente; viene cancellato alla fine di ogni trascrizione, quando scarti il risultato, all'avvio e alla chiusura. I file di partenza non vengono mai modificati.
- Le voci create restano in `~/.local/share/ruscalinux/voices/` finché non le elimini.
- Niente telemetria.

## 12. Se qualcosa non va

| Problema | Che cosa fare |
|---|---|
| «Il motore della trascrizione non è installato» | `sudo apt install ruscawhisper-engine` (in RuscaLinux c'è già) |
| «Il motore della voce non è installato» | Installa o aggiorna `ruscallama-engine`: serve la versione con `llama-tts` |
| «Nessun modello: importane uno con RuscaModels» | Importa un modello con **Gestisci i modelli…** (punto 3). Per la voce servono il modello **e** il suo mmproj |
| Il pulsante **Trascrivi** o **Genera l'audio** è spento | Manca il file o il modello, oppure l'altra modalità sta lavorando: un modello per volta (punto 2) |
| «Impossibile leggere l'audio del file» | Il file non ha una traccia audio, è danneggiato o non è un video o un audio. Il messaggio riporta l'errore di FFmpeg |
| «Il riconoscimento vocale si è fermato con un errore» | Di solito il modello è incompleto (copia interrotta) o la memoria non basta: prova un modello più piccolo. I dettagli sono nel menu principale → **Registro del motore** |
| «Nessun parlato riconosciuto» | Nel file non c'è voce, o la lingua scelta non è quella parlata |
| Testo in una lingua sbagliata | Scegli la lingua a mano invece di **Rileva la lingua** |
| «La sintesi vocale si è fermata con un errore» | Di solito un file incompleto, un mmproj che non è di quel modello, o poca memoria. I dettagli sono nel **Registro del motore** |
| «Voce di riferimento non trovata» | Il file è stato spostato: sceglilo di nuovo nelle Preferenze |
| La voce cambia da una frase all'altra | Manca la voce di riferimento: creane una con **Crea una voce**, o scegli una registrazione (punto 8) |
| Lingua sbagliata o pronuncia straniera nella voce | Controlla la **lingua della voce**. Qwen3-TTS conosce italiano, inglese, tedesco, francese, spagnolo, portoghese, russo, cinese, giapponese e coreano |
| Molto lento | Accendi la scheda grafica e scegli quella dedicata in **Scheda da usare**; un modello più piccolo (o `Q4_K_M` per la voce) è più veloce |
| Si blocca con la scheda grafica | Prova un’altra scheda in **Scheda da usare**, oppure spegni **Scheda grafica (Vulkan)** |
| L'audio non si sente nella finestra | Manca il supporto audio e video di GTK: `sudo apt install libgtk-4-media-gstreamer`. Il file salvato si ascolta con qualunque lettore |

Il **Registro del motore** mostra quello che hanno scritto i motori nella modalità in cui sei, compresa la scheda grafica usata. Per provare i motori dal terminale: `/usr/lib/ruscawhisper-engine/whisper-cli --version` e `/usr/lib/ruscallama-engine/llama-tts --version`.

## 13. Componenti esterni

| Componente | Licenza | Dove |
|---|---|---|
| whisper.cpp (© The ggml authors) | MIT | Pacchetto `ruscawhisper-engine`, in `/usr/lib/ruscawhisper-engine/` |
| llama.cpp (`llama-tts`, © The ggml authors) | MIT | Pacchetto `ruscallama-engine`, in `/usr/lib/ruscallama-engine/` |
| Regola dell'evidenziato del motore Markdown, porting di markdown-it-mark (© Vitaly Puzrin, Alex Kocharin; ExecutableBookProject) | MIT (Expat) | `/usr/share/ruscavox/markdown_it_mark.py` |

FFmpeg non è incluso: è il pacchetto `ffmpeg` di Debian, usato come programma esterno.

Nota di sviluppo: vedi la finestra **Informazioni** o `NOTA-IA.md` nel repository di RuscaLinux.

Supporto: info@ruscalinux.org
