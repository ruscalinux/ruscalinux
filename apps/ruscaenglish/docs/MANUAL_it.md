# RuscaEnglish 2.00.0 — Manuale

**Versione** 2.00.0 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

RuscaEnglish serve a imparare l'inglese **su questo computer**, senza rete e senza account. Questa prima versione fa una cosa sola, quella che rende di più per chi capisce l'inglese scritto ma fatica con quello parlato: l'**ascolto intensivo**.

Apri un video o un audio in inglese. **Whisper** (ruscawhisper-engine, cioè whisper.cpp, componente esterno con licenza MIT) lo divide in frasi con i loro tempi. Ascolti **una frase alla volta**, quante volte vuoi, anche **rallentata** senza che la voce diventi più grave; **scrivi quello che hai sentito** e lo confronti con la frase vera, parola per parola.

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
- un **modello Whisper** (vedi il punto 3).

## 3. Il modello Whisper

I modelli si importano una volta sola con **RuscaModels**, il pannello unico dei modelli di RuscaLinux: menu principale → **Preferenze** → **Gestisci i modelli…**, oppure il pulsante del banner che compare quando il modello manca. Il modello finisce in `~/.local/share/ruscalinux/models/whisper/` e RuscaEnglish lo trova da solo. Se in RuscaVox hai già scelto un modello, RuscaEnglish usa quello.

Per l'inglese i modelli con **`.en`** nel nome (`ggml-base.en.bin`, `ggml-small.en.bin`, `ggml-medium.en.bin`) sono più precisi dei modelli multilingue della stessa dimensione. Va bene anche `ggml-large-v3-turbo.bin`. La trascrizione si fa **una volta sola per file**: anche un modello grande sul processore va bene, basta aspettare.

## 4. Ascoltare

1. **Apri** (Ctrl+O) un video o un audio, o trascinalo sulla finestra. La prima volta Whisper lo trascrive: la barra mostra l'avanzamento, **Ferma** (Esc) interrompe.
2. Compare la **frase 1**, nascosta: un trattino per ogni lettera, così vedi quante parole ha e quanto sono lunghe.
3. **Ascolta** (Ctrl+R) la suona; premuto di nuovo mentre suona, la ferma. Con «Ascolta subito ogni frase nuova» (Preferenze, acceso se non cambiato) la frase parte da sola quando ci arrivi.
4. **Velocità**: 0,75×, 0,9× o 1× (Ctrl+1, Ctrl+2, Ctrl+3). Più lenta, la voce resta alla sua altezza. La scelta si ricorda.
5. Scrivi quello che hai sentito e premi **Invio** o **Controlla**. La frase si scopre con i colori:
   - **verde**: parola sentita;
   - **arancio**: quasi (un errore di battitura, una parola che suona uguale come *there/their* o *its/it's*, o solo una parte);
   - **rossa e sottolineata**: persa.

   Le forme ridotte e le contrazioni valgono come la forma piena: *gonna* = *going to*, *I'm* = *I am*, *don't* = *do not*, anche scritte senza apostrofo (*dont*, *im*); i numeri valgono anche in lettere (*3* = *three*). Maiuscole e punteggiatura non contano.
6. **Mostra la frase** (Ctrl+H) la scopre senza dettato, e la nasconde di nuovo.
7. **Frase precedente** e **Frase successiva** (Alt+← e Alt+→, o Ctrl+Pag↑ e Ctrl+Pag↓).

Whisper a volte unisce o divide le frasi in modo diverso da come le diresti tu: una frase molto breve («I dunno.») si unisce alla successiva, una frase troppo lunga si divide alla virgola più vicina al centro.

## 5. Il lavoro si salva

Per ogni file RuscaEnglish ricorda la trascrizione, la frase a cui eri arrivato e i risultati dei dettati, in `~/.local/share/ruscaenglish/ascolto/` (solo tu puoi leggerli). Riaprendo il file non si trascrive di nuovo e si riparte da dove eri. Nella pagina iniziale ci sono i **Recenti**.

- **Trascrivi di nuovo** (menu principale): rifà la trascrizione, per esempio dopo aver scelto un modello più preciso.
- **Dimentica questo file…**: cancella trascrizione e risultati; il file non viene toccato.
- Se il file cambia (dimensione o data), il lavoro ricomincia.

## 6. Dove trovare l'inglese da ascoltare

Qualsiasi video o audio che hai sul computer: talk e lezioni scaricati, podcast, registrazioni dei canali in inglese di **RuscaVision**. Per un passaggio che proprio non capisci, **RuscaDubbing** fa i sottotitoli nelle due lingue.

## 7. Privacy

RuscaEnglish non usa la rete: nessun modulo di rete, nessuna connessione, nemmeno su 127.0.0.1. Whisper e ffmpeg partono, lavorano su un file ed escono; i file di lavoro (l'audio estratto) stanno in `~/.cache/ruscaenglish/trascrizione/` e si cancellano alla fine di ogni trascrizione, all'avvio e alla chiusura. Il lettore usa solo file locali.

## 8. Scorciatoie

| Azione | Tasti |
|---|---|
| Apri un file | Ctrl+O |
| Ascolta / ferma | Ctrl+R |
| Frase precedente / successiva | Alt+← / Alt+→ |
| Controlla il dettato | Invio |
| Mostra o nascondi la frase | Ctrl+H |
| Velocità 0,75× / 0,9× / 1× | Ctrl+1 / Ctrl+2 / Ctrl+3 |
| Ferma (suono o trascrizione) | Esc |
| Preferenze | Ctrl+, |
| Scorciatoie | Ctrl+? |
| Chiudi la finestra / esci | Ctrl+W / Ctrl+Q |

## 9. Problemi

- **«Manca un modello Whisper»**: importalo con RuscaModels (punto 3).
- **«Manca GStreamer»**: installa `gstreamer1.0-plugins-base` e `gstreamer1.0-plugins-good`.
- **Un MP4 non suona**: installa `gstreamer1.0-libav`.
- **«Nessun parlato trovato»**: il file non ha parlato in inglese, o il modello è troppo piccolo; prova un modello più grande e **Trascrivi di nuovo**.
- **La trascrizione si ferma con un errore**: menu principale → **Registro dei motori** mostra che cosa hanno scritto ffmpeg e Whisper.
- **Una frase è sbagliata**: Whisper sbaglia, soprattutto con musica o più voci. Se una parola «persa» non c'è proprio nell'audio, non è colpa tua.
