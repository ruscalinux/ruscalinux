# RuscaEnglish 2.00.0 — Manuale

**Versione** 2.00.0 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

RuscaEnglish serve a imparare l'inglese **su questo computer**, senza rete e senza account. Questa prima versione lavora su quello che rende di più per chi capisce l'inglese scritto ma fatica con quello parlato: l'**ascolto intensivo**.

Apri un video o un audio in inglese. Le frasi con i loro tempi vengono dai **sottotitoli già pronti**, se il file li ha in inglese, altrimenti da **Whisper** (ruscawhisper-engine, cioè whisper.cpp, componente esterno con licenza MIT). Ascolti **una frase alla volta**, quante volte vuoi, anche **rallentata** senza che la voce diventi più grave; **scrivi quello che hai sentito** e lo confronti con la frase vera, parola per parola. Poi puoi **ripeterla a voce** (Vosk ti ascolta), farla **tradurre** da un modello locale e mettere le parole perse nel **ripasso**, con l'audio vero.

---

## 1. Perché funziona

Molte parole che conosci per iscritto, nel parlato di tutti i giorni cambiano forma: *going to* diventa «gonna», *do you want to* diventa «d'ya wanna», le parole piccole (*to*, *for*, *can*, *and*) diventano un suono debole, e le parole si attaccano fra loro (*pick it up*). Ascoltare tanto senza capire serve poco; serve di più lavorare a fondo su pochi minuti:

1. ascolti una frase senza testo, anche più volte e rallentata;
2. scrivi quello che hai sentito;
3. confronti: le parole perse che **conoscevi** mostrano proprio le forme del parlato da imparare;
4. riascolti a velocità normale finché la capisci.

Dieci minuti così valgono più di un'ora di film con i sottotitoli. Parti da **argomenti che conosci** (un talk di informatica, di open source, di IA): se sai di che cosa si parla, l'attenzione va ai suoni. Poi passa all'inglese di tutti i giorni (podcast, notizie, serie).

## 2. Requisiti

- RuscaLinux o Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7, GStreamer con `gstreamer1.0-plugins-base` e `gstreamer1.0-plugins-good`; per i video MP4 serve anche `gstreamer1.0-libav` (consigliato dal pacchetto);
- i pacchetti `ruscawhisper-engine` e `ffmpeg`;
- un **modello Whisper** (vedi il punto 3), se il file non ha sottotitoli inglesi;
- facoltativi: `ruscavosk-engine`, `pipewire-bin` e un modello Vosk inglese per **ripetere a voce** (punto 6); `ruscallama-engine` e un modello linguistico GGUF per **tradurre** (punto 7); per **la stanza** (punto 9) anche `ruscapiper-engine` e voci Piper inglesi.

## 3. Il modello Whisper

I modelli si importano una volta sola con **RuscaModels**, il pannello unico dei modelli di RuscaLinux: menu principale → **Preferenze** → **Gestisci i modelli…**, oppure il pulsante del banner che compare quando il modello manca. Il modello finisce in `~/.local/share/ruscalinux/models/whisper/` e RuscaEnglish lo trova da solo. Se in RuscaVox hai già scelto un modello, RuscaEnglish usa quello.

Per l'inglese i modelli con **`.en`** nel nome (`ggml-base.en.bin`, `ggml-small.en.bin`, `ggml-medium.en.bin`) sono più precisi dei modelli multilingue della stessa dimensione. Va bene anche `ggml-large-v3-turbo.bin`. La trascrizione si fa **una volta sola per file**: anche un modello grande sul processore va bene, basta aspettare.

## 4. Ascoltare

1. **Apri** (Ctrl+O) un video o un audio, o trascinalo sulla finestra. La prima volta RuscaEnglish cerca i sottotitoli inglesi (punto 5); se non ci sono, Whisper trascrive il file: la barra mostra l'avanzamento, **Ferma** (Esc) interrompe.
2. Compare la **frase 1**, nascosta: un trattino per ogni lettera, così vedi quante parole ha e quanto sono lunghe.
3. **Ascolta** (Ctrl+R) la suona; premuto di nuovo mentre suona, la ferma. Con «Ascolta subito ogni frase nuova» (Preferenze, acceso se non cambiato) la frase parte da sola quando ci arrivi.
   Se il file è un video, il video si vede sopra la frase: fermo sulla prima immagine della frase, in movimento mentre suona (anche rallentato). Vedere chi parla aiuta a capire. Se i sottotitoli sono dentro l'immagine, e quindi rivelerebbero la frase, spegnilo in Preferenze → **Mostra il video**.
4. **Velocità**: 0,75×, 0,9× o 1× (Ctrl+1, Ctrl+2, Ctrl+3). Più lenta, la voce resta alla sua altezza. La scelta si ricorda.
5. Seleziona una modalità e premi **Invio** dopo ogni tentativo. La scelta viene ricordata.
   - **Parole libere** (predefinita). Scrivi una parola o un gruppo consecutivo in qualunque punto della frase. In *I like hot coffee* puoi iniziare con *coffee*. Se sbagli, le altre parole restano coperte.
   - **Parole in sequenza**. Parti dalla prima casella ancora vuota. Una parola ripetuta si inserisce una volta per ogni occorrenza.
   - **Prima lettera** e **Scopri parola** aiutano sulla prima casella vuota. Le parole aiutate sono arancioni. I progressi si salvano separatamente per modalità. **Ricomincia** azzera il tentativo sulla frase attuale e conserva i risultati storici.
   - **Dettato completo**. Scrivi la frase intera e premi Invio. Le parole in più riducono il punteggio. I colori della verifica sono i seguenti.
   - **verde**: parola sentita;
   - **arancio**: quasi (un errore di battitura, una parola che suona uguale come *there/their* o *its/it's*, o solo una parte);
   - **rossa e sottolineata**: persa.

   Le forme ridotte e le contrazioni valgono come la forma piena: *gonna* = *going to*, *I'm* = *I am*, *don't* = *do not*, anche scritte senza apostrofo (*dont*, *im*); i numeri valgono anche in lettere (*3* = *three*). Maiuscole e punteggiatura non contano.
6. **Mostra la frase** (Ctrl+H) la scopre senza dettato, e la nasconde di nuovo.
7. **Frase precedente** e **Frase successiva** (Alt+← e Alt+→, o Ctrl+Pag↑ e Ctrl+Pag↓).

Whisper a volte unisce o divide le frasi in modo diverso da come le diresti tu: una frase molto breve («I dunno.») si unisce alla successiva, una frase troppo lunga si divide alla virgola più vicina al centro.

## 5. Sottotitoli già pronti

Se il file ha già i sottotitoli in inglese, RuscaEnglish usa quelli e Whisper non serve: è subito pronto, e i sottotitoli fatti da persone di solito sono più precisi. Cerca, in quest'ordine:

1. un file **accanto al video** con lo stesso nome e la lingua inglese nel nome: `talk.en.srt`, `talk.eng.vtt`, `talk.english.srt`;
2. un file accanto con lo stesso nome e senza lingua: `talk.srt`, `talk.vtt`. I file con un'altra lingua nel nome (`talk.it.srt`) si saltano;
3. i sottotitoli **dentro il video** (MKV, MP4, WebM): prima quelli segnati come inglesi, poi quelli senza lingua. Servono sottotitoli di testo (SRT, ASS, WebVTT, mov_text); quelli fatti di immagini (Blu-ray, DVD) non si possono leggere.

In ogni caso RuscaEnglish controlla che il testo sia davvero inglese, e toglie quello che non è parlato: `[Music]`, `(laughs)`, `♪`, il nome di chi parla (`JOHN:`), il trattino dei dialoghi, le etichette di formato. Le righe ripetute dei sottotitoli «a rullo» (YouTube) si uniscono. Un avviso in basso dice da dove vengono le frasi.

- **Trascrivi di nuovo** usa sempre Whisper, anche se c'erano i sottotitoli: utile quando i sottotitoli sono riassunti e non dicono esattamente le parole dell'audio.
- Per non usarli mai: Preferenze → **Usa i sottotitoli già pronti**.

## 6. Ripeti a voce

Dopo aver capito una frase, dilla tu. **Ripeti a voce** (Ctrl+M) accende il microfono; parla, e quando fai una pausa Vosk chiude la frase da solo (premi di nuovo il pulsante per finire prima). Vosk scrive quello che ha sentito e RuscaEnglish lo confronta con la frase vera, con gli stessi colori del dettato: le parole **rosse** sono quelle che Vosk non ha riconosciuto, di solito perché la pronuncia era lontana.

Serve:

- il pacchetto `ruscavosk-engine` (Vosk, componente esterno con licenza Apache 2.0) e `pipewire-bin` (il comando `pw-record`);
- un **modello Vosk inglese**, importato con RuscaModels: va bene `vosk-model-small-en-us-0.15` (40 MB), meglio `vosk-model-en-us-0.22` se il computer ha memoria. Se ne hai più di uno lo scegli nelle Preferenze.

Vosk riconosce bene chi parla chiaro, ma non è un insegnante di pronuncia: un risultato perfetto vuol dire che la frase si capisce, non che l'accento è americano. L'audio del microfono va da `pw-record` a Vosk e **non si salva**.

## 7. Traduci la frase

**Traduci** (Ctrl+T) chiede a un **modello linguistico locale** (ruscallama-engine, cioè llama.cpp, componente esterno con licenza MIT) di tradurre la frase nella lingua dell'interfaccia. Se nella frase ci sono modi di dire, parole del parlato o forme ridotte (*gonna*, *y'know*, *kinda*), sotto la traduzione compare una riga che le spiega. Al modello arrivano anche la frase prima e quella dopo, solo per capire il contesto.

- Il modello si sceglie in Preferenze → **Traduzione**. Il predefinito è **Nessun modello**: finché non ne scegli uno, il motore non parte e il pulsante resta spento. I modelli GGUF si importano con RuscaModels; per tradurre bastano modelli piccoli (3–8 miliardi di parametri).
- La prima traduzione avvia il motore e richiede qualche secondo (di più su un processore lento); poi resta acceso finché la finestra è aperta.
- Ogni traduzione si salva con il lavoro del file: tornando sulla frase compare subito.
- Con l'interfaccia in inglese, il modello riscrive la frase in un inglese più semplice.

Un modello piccolo può sbagliare: la traduzione è un aiuto per capire, non la verità.

## 8. Parole da ripassare

Quando la frase è scoperta (dopo il dettato, dopo **Mostra la frase** o dopo averla ripetuta a voce) ogni parola è un pulsante: **toccala** e va nel ripasso, insieme alla sua frase e allo **spezzone audio vero** della frase, tagliato da FFmpeg. Con **Salva la frase per il ripasso** (Ctrl+D, l'icona del segnalibro) ci va la frase intera.

Il pulsante con il numero, in alto, apre le **Parole da ripassare** (Ctrl+J): per ogni parola vedi la frase, con la parola in grassetto, e la puoi riascoltare o togliere. Lo spezzone resta anche se sposti o cancelli il video. Le schede stanno in `~/.local/share/ruscaenglish/ripasso.json` e gli spezzoni in `~/.local/share/ruscaenglish/ripasso/` (solo tu puoi leggerli).

## 9. La stanza

**La stanza** (Ctrl+N, l'icona della luna in alto, o **Entra nella stanza** nella pagina iniziale) è la serie a puntate di RuscaEnglish. È il cuore divertente del programma, costruito sugli strumenti delle sezioni precedenti; questa è la prima struttura completa, che crescerà notte dopo notte.

Una casa di campagna isolata: è il tuo computer, che non è collegato a niente. In una stanza dove è vissuto qualcuno che non si conosce c'è un **universo neuronale**: sono i modelli che hai sul disco. Ogni notte vi si manifestano tre personaggi che un tempo furono persone in carne e ossa e ora vivono nel mondo linguistico. Parlano solo inglese:

- **Abe**, programmatore della prima generazione del software libero: inglese americano, veloce, pieno di forme ridotte;
- **il professor Hale**, heideggeriano, esperto di linguaggio e filosofia della mente: inglese britannico, lento e preciso;
- **Isla**, che organizzava convegni internazionali: inglese scozzese, diretta, piena di espressioni di tutti i giorni.

Il **padrone di casa sei tu**. I nomi sono provvisori; i personaggi sono originali e non ritraggono persone reali.

**La stanza è sempre accessibile.** Inserisci il nome. Anche senza modelli puoi leggere le scene incluse, fare il quiz e salvare una risposta scritta senza correzione. Con Piper puoi ascoltare i dialoghi. Conferma la fine della scena dal testo o dall’ultima frase audio. La risposta a voce è richiesta solo se sono disponibili Vosk e il modello linguistico. Le funzioni aggiuntive usano questi componenti:

- un modello linguistico GGUF, scelto in Preferenze → Traduzione (scrive le notti);
- voci Piper inglesi (`ruscapiper-engine`; per esempio `en_US-ryan`, `en_GB-alan`, `en_GB-alba`);
- un modello Vosk inglese (ti sente).

Poi ti chiedono come ti chiami.

**Che cosa scaricare.** Voci e modelli non sono nella ISO: si scaricano a mano e si importano con RuscaModels (per le voci, i due file `.onnx` e `.onnx.json` nella stessa cartella). La stanza mostra gli stessi consigli.

| Che cosa | Consigliato | Dove | Licenza |
|---|---|---|---|
| Voce di Abe | `en_US-ryan-high` | [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices) su Hugging Face, cartella `en/en_US/ryan/high` | CC BY-NC-SA 4.0: solo uso non commerciale |
| Voce del professor Hale | `en_GB-alan-medium` | stessa raccolta, `en/en_GB/alan/medium` | quella della fonte indicata nel suo `MODEL_CARD` |
| Voce di Isla | `en_GB-alba-medium` (scozzese) | stessa raccolta, `en/en_GB/alba/medium` | CC BY 4.0 |
| Vosk inglese | `vosk-model-small-en-us-0.15` (40 MB), oppure `vosk-model-en-us-0.22-lgraph` (più preciso) | [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) | Apache 2.0 |
| Modello linguistico | un modello GGUF «instruct» da 4–12 miliardi di parametri, quantizzato Q4 | quelli che usi già con RuscaLLama vanno bene | quella del modello |

Se una voce consigliata manca, il personaggio usa un'altra voce inglese che hai; con una voce sola, parlano tutti con quella.

Con tutti i modelli, **una notte** comprende quattro tappe.

1. **Ascolta la scena.** Il modello scrive una scena fra i tre, con tre espressioni di tutti i giorni prese da un elenco curato; Piper la legge con una voce per personaggio. La scena si apre nella pagina dell'ascolto: frase per frase, rallentata, con il dettato, Ripeti a voce, Traduci e il ripasso, come un video.
2. **Che cosa vuol dire davvero?** Per ogni espressione della notte scegli fra il significato vero e la trappola letterale (*I'm good* = no grazie, non «sono buono»). Ogni espressione capita accende un neurone; se sbagli, va anche nel ripasso.
3. **Il biglietto sulla scrivania.** Un personaggio ti lascia un biglietto: rispondi per iscritto. Ti restituisce le correzioni, con la spiegazione nella tua lingua, e ti risponde. Le forme corrette vanno nel ripasso.
4. **Rispondi a voce.** Il personaggio ti fa la domanda con cui finiva la scena (**Ascolta la domanda**); rispondi a voce. Ti risponde riformulando le parti sbagliate, come fa un insegnante, e lo dice con la sua voce.

Completate le tappe disponibili, **la notte finisce** e si passa alla successiva. Le prime sette notti hanno una trama scritta, con un indizio nella stanza ogni notte; poi le notti diventano libere. Chi viveva nella stanza la storia non lo dice mai del tutto. I personaggi ricordano qualche fatto che hai detto o scritto (per esempio il tuo lavoro) e lo riprendono nelle notti dopo.

Il disegno della stanza mostra l'universo che cresce: un neurone acceso per ogni espressione capita e per ogni parola del ripasso.

Tutto resta sul computer. Lo stato della serie (nome, notte, espressioni capite, biglietti, ricordi) è in `~/.local/share/ruscaenglish/stanza/stato.json`, e le scene in `~/.local/share/ruscaenglish/stanza/notti/`; solo tu puoi leggerli. Un modello piccolo può scrivere scene deboli o sbagliare una correzione: se una scena non va, RuscaEnglish ne chiede subito una nuova versione, e se neanche quella va te lo dice.

## 10. Il lavoro si salva

Per ogni file RuscaEnglish ricorda le frasi (dai sottotitoli o da Whisper), la frase a cui eri arrivato, i risultati dei dettati e delle ripetizioni a voce e le traduzioni, in `~/.local/share/ruscaenglish/ascolto/` (solo tu puoi leggerli). Riaprendo il file non si trascrive di nuovo e si riparte da dove eri. Nella pagina iniziale ci sono i **Recenti**.

- **Trascrivi di nuovo** (menu principale): rifà la trascrizione con Whisper, per esempio dopo aver scelto un modello più preciso.
- **Dimentica questo file…**: cancella frasi, risultati e traduzioni; il file non viene toccato, e le parole da ripassare restano. Riaprendolo si cercano di nuovo i sottotitoli.
- Se il file cambia (dimensione o data), il lavoro ricomincia.

## 11. Dove trovare l'inglese da ascoltare

Qualsiasi video o audio che hai sul computer: talk e lezioni scaricati (spesso con i sottotitoli inglesi accanto), podcast, registrazioni dei canali in inglese di **RuscaVision**. Per un passaggio che proprio non capisci, **RuscaDubbing** fa i sottotitoli nelle due lingue.

## 12. Privacy

RuscaEnglish non va su Internet. L'unica connessione è quella con il motore del modello linguistico (traduzione e stanza), se scegli un modello: `llama-server` ascolta **solo su 127.0.0.1**, su una porta scelta ogni volta, con una chiave casuale che solo tu puoi leggere, e non scarica nulla. Con «Nessun modello» (il predefinito) non c'è nessuna connessione.

Whisper e FFmpeg partono, lavorano su un file locale ed escono; i file di lavoro (l'audio estratto) stanno in `~/.cache/ruscaenglish/trascrizione/` e si cancellano alla fine di ogni trascrizione, all'avvio e alla chiusura. L'audio del microfono va a Vosk e non si salva. Le voci dei personaggi sono scritte da Piper in file locali. Il lettore usa solo file locali.

## 13. Scorciatoie

| Azione | Tasti |
|---|---|
| Apri un file | Ctrl+O |
| Ascolta / ferma | Ctrl+R |
| Frase precedente / successiva | Alt+← / Alt+→ |
| Controlla il dettato | Invio |
| Mostra o nascondi la frase | Ctrl+H |
| Velocità 0,75× / 0,9× / 1× | Ctrl+1 / Ctrl+2 / Ctrl+3 |
| Ripeti a voce | Ctrl+M |
| Traduci la frase | Ctrl+T |
| Salva la frase per il ripasso | Ctrl+D |
| Parole da ripassare | Ctrl+J |
| La stanza | Ctrl+N |
| Ferma (suono, trascrizione, microfono) | Esc |
| Preferenze | Ctrl+, |
| Scorciatoie | Ctrl+? |
| Chiudi la finestra / esci | Ctrl+W / Ctrl+Q |

## 14. Problemi

- **«Manca un modello Whisper»**: importalo con RuscaModels (punto 3).
- **«Manca GStreamer»**: installa `gstreamer1.0-plugins-base` e `gstreamer1.0-plugins-good`.
- **Un MP4 non suona**: installa `gstreamer1.0-libav`.
- **«Nessun parlato trovato»**: il file non ha parlato in inglese, o il modello è troppo piccolo; prova un modello più grande e **Trascrivi di nuovo**.
- **La trascrizione si ferma con un errore**: menu principale → **Registro dei motori** mostra che cosa hanno scritto ffmpeg e Whisper.
- **Una frase è sbagliata**: Whisper sbaglia, soprattutto con musica o più voci. Se una parola «persa» non c'è proprio nell'audio, non è colpa tua.
- **Le frasi non corrispondono all'audio**: i sottotitoli sono riassunti o fuori tempo. Usa **Trascrivi di nuovo** (Whisper), e se serve spegni «Usa i sottotitoli già pronti».
- **«Ripeti a voce» è spento**: tieni il puntatore sul pulsante, dice che cosa manca (`ruscavosk-engine`, `pipewire-bin` o un modello Vosk inglese, punto 6).
- **«Il microfono non registra»**: controlla in Impostazioni → Suono che il microfono giusto sia scelto e non sia muto.
- **«Traduci» è spento**: scegli un modello in Preferenze → Traduzione e controlla che `ruscallama-engine` sia installato.
- **«Il modello linguistico non è partito»**: il modello è troppo grande per la memoria, o la scheda grafica non basta; prova senza scheda grafica o con un modello più piccolo. Il **Registro dei motori** mostra che cosa ha scritto llama-server.
