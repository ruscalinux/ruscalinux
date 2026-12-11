# RuscaVision 2.00.0 — Manuale

**Versione** 2.00.0 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

RuscaVision mostra i **canali televisivi gratuiti di tutto il mondo** che le emittenti trasmettono su internet, li **registra** sul computer per uso personale e permette di **aggiungere altri flussi a mano**. L'elenco predefinito è quello di **Free-TV** ([github.com/Free-TV/IPTV](https://github.com/Free-TV/IPTV)), che raccoglie solo canali offerti gratuitamente dalle emittenti (gli stessi del digitale terrestre o del satellite in chiaro). Con un sintonizzatore DVB-T o DVB-T2 riceve anche il **digitale terrestre** dall'antenna (capitolo 6).

---

## 1. Requisiti

- RuscaLinux o Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7;
- GStreamer per guardare i canali: `gstreamer1.0-gtk4`, `python3-gst-1.0`, `gstreamer1.0-plugins-good`, e — per quasi tutti i canali (HLS in MPEG-TS, video H.264, audio AAC) — `gstreamer1.0-plugins-bad` e `gstreamer1.0-libav`. In RuscaLinux ci sono già;
- `ffmpeg` per registrare;
- per il digitale terrestre: un sintonizzatore DVB-T o DVB-T2, l'antenna e i pacchetti `dvb-tools` e `dtv-scan-tables`;
- una connessione a internet.

## 2. Il primo avvio

La prima volta la colonna dei canali è vuota e spiega che cosa succede: con **Scarica l'elenco dei canali** RuscaVision scarica l'elenco di Free-TV (circa 2.000 canali, poco più di 1 MB) e lo conserva sul computer, così funziona anche quando la rete manca. Senza scaricare nulla puoi comunque **aggiungere un canale a mano** (capitolo 5).

Dopo il primo scaricamento l'elenco si aggiorna **una volta al giorno**, all'avvio; si può spegnere nelle **Preferenze**, e aggiornare quando vuoi con **Aggiorna gli elenchi dei canali** (F5) dal menu principale.

## 3. Guardare un canale

1. A sinistra scegli un **gruppo**: tutti i canali, i **preferiti**, **i miei canali**, oppure un paese o un tema (notizie, musica…). I paesi sono scritti nella tua lingua, con la bandiera; quello della tua lingua di sistema è proposto per primo.
2. Cerca per nome (Ctrl+F): la ricerca non bada a maiuscole e accenti.
3. Fai clic sul canale: il video parte a destra. I controlli (pausa, volume) compaiono passando sul video.

Accanto a ogni canale c'è il suo **logo**, quando l'elenco lo indica (altrimenti l'icona di un televisore), e i paesi hanno la loro **bandiera**. Sotto il nome di alcuni canali c'è un'indicazione:

| Indicazione | Significato |
|---|---|
| **Solo nel suo paese** | L'emittente lo mostra solo nel suo paese: da qui potrebbe rifiutarlo. |
| **SD** | Definizione normale, non HD. |
| **Pagina web** | È un canale su YouTube, Twitch o simili: si apre nel browser e non si registra. |
| **Aggiunto da te** | Un canale tuo. |

Comandi utili: **F11** o doppio clic sul video per lo schermo intero (Esc per uscire), **Ctrl+Pag↓ / Ctrl+Pag↑** per il canale successivo e precedente del gruppo, **F9** per mostrare o nascondere la colonna dei canali. La **stella** mette un canale fra i preferiti.

Se un canale non parte, la finestra lo dice: spesso l'emittente ha cambiato indirizzo o lo trasmette solo nel suo paese. **Riprova** lo richiama. Se il messaggio parla di un formato non supportato, installa `gstreamer1.0-plugins-bad` e `gstreamer1.0-libav`.

## 4. Registrare

- **Registra** (il cerchio nella barra del titolo, Ctrl+R) registra il canale che stai guardando; lo stesso pulsante la ferma. Dal menu di ogni canale (⋮) puoi registrare anche un canale che non stai guardando, e più canali insieme.
- Mentre si registra, in basso c'è una barra con il tempo e la dimensione del file; **Registrazioni** (Ctrl+Maiusc+R) mostra quelle in corso, quelle programmate e quelle finite, che si aprono con un clic.
- Il flusso viene **copiato com'è**, senza ricodifica: la qualità è quella trasmessa e il processore quasi non lavora.
- I file vanno nella cartella **Video/RuscaVision** (si cambia nelle Preferenze), con il nome del canale e l'ora: `Rai 1 — 2026-12-01 21.30.mkv`. Niente viene sovrascritto.
- Formato: **MKV** (predefinito) o **MPEG-TS**. Tutti e due si leggono anche se la registrazione si interrompe a metà.
- Guardare e registrare lo stesso canale scarica il flusso due volte.
- Mentre registra, RuscaVision impedisce al computer di andare in sospensione.

### Registrazioni programmate

Dal menu di un canale, o dal menu principale per il canale che stai guardando: **Programma una registrazione…**. Scegli giorno, ora di inizio e durata in minuti. La registrazione parte da sola **se RuscaVision è aperto**, anche in background: chiudendo la finestra con registrazioni in corso o in attesa, RuscaVision chiede se **continuare in background** (la finestra si nasconde e il lavoro continua; riaprendo RuscaVision dalle applicazioni la finestra torna). Una registrazione programmata mentre RuscaVision era chiuso risulta **persa**.

### Uso personale

Le registrazioni sono per **uso personale**: i programmi appartengono alle emittenti. Non pubblicarle e non distribuirle; le regole sulla copia privata cambiano da paese a paese.

## 5. Aggiungere altri canali

- **Aggiungi un canale…** (Ctrl+N, anche dal **+** in alto a sinistra): nome, indirizzo e, se vuoi, un gruppo e l'indirizzo di un logo (immagine PNG, JPEG, GIF o WebP). Gli indirizzi accettati cominciano con `http://`, `https://`, `rtsp://` o `rtmp://` (flussi HLS `.m3u8`, MPEG-TS via HTTP, RTSP, RTMP). In **Avanzate** si possono indicare user agent e referrer, che alcuni flussi chiedono: valgono per la registrazione.
- **Importa un elenco M3U…**: aggiunge ai tuoi canali quelli di un file `.m3u` o `.m3u8`.
- **Esporta i miei canali…**: salva i tuoi canali in un file M3U, leggibile da qualunque lettore IPTV.
- I tuoi canali compaiono nel gruppo **I miei canali**; dal loro menu (⋮) si modificano o si eliminano (con **Annulla**).
- Nelle **Preferenze → Elenchi di canali** puoi aggiungere altri elenchi interi, da un indirizzo internet o da un file, spegnerli o toglierli. Se togli Free-TV, lo puoi rimettere da lì.

Usa solo flussi che hai il diritto di guardare.

## 6. Il digitale terrestre

Con un **sintonizzatore DVB-T o DVB-T2** (una chiavetta USB o una scheda) e l'antenna, RuscaVision riceve anche i canali del digitale terrestre, senza internet. Servono i pacchetti `dvb-tools` e `dtv-scan-tables`, che in RuscaLinux ci sono già. Molte chiavette chiedono un firmware: se il sintonizzatore non compare, guarda i messaggi di `sudo dmesg` dopo averla collegata.

1. Collega sintonizzatore e antenna, poi menu principale → **Cerca i canali del digitale terrestre…** (la stessa voce è nelle Preferenze e, al primo avvio, nella colonna dei canali).
2. Scegli il sintonizzatore e la **zona**: quella del tuo paese è già proposta (per l'Italia «Italia», cioè tutte le frequenze italiane). Se il tuo paese non c'è, scegli **Tutte le frequenze (Europa)**.
3. Premi **Cerca**: la ricerca prova tutte le frequenze, in DVB-T e, se il sintonizzatore lo riceve, in DVB-T2, e dura alcuni minuti.
4. I canali compaiono nel gruppo **📡 Digitale terrestre**, con il loro numero (1 Rai 1, 2 Rai 2…). Le radio hanno l'indicazione «Radio».

Si guardano, si mettono fra i preferiti e si registrano come gli altri canali. Le registrazioni del digitale sono sempre in **MPEG-TS** (`.ts`): il flusso dell'antenna si salva com'è.

**Un sintonizzatore, un multiplex.** Un sintonizzatore riceve un canale alla volta: puoi **guardare il canale che stai registrando**, ma non un altro canale del digitale mentre registri (la finestra dice quale canale occupa il sintonizzatore). Con due sintonizzatori puoi guardarne uno e registrarne un altro. Una registrazione programmata che trova il sintonizzatore occupato dalla sola visione ferma la visione.

Se un canale dice **Nessun segnale**, controlla l'antenna; se le frequenze sono cambiate (succede quando un'emittente si sposta), rifai la ricerca. La ricerca sostituisce i canali del digitale di prima, non tocca i canali internet né i tuoi.

## 7. Preferenze

| Gruppo | Impostazione |
|---|---|
| Aspetto | Tema: segue il sistema, chiaro o scuro |
| Digitale terrestre | Sintonizzatori trovati; ricerca dei canali |
| Elenchi di canali | Elenchi usati, aggiunta e rimozione; aggiornamento una volta al giorno |
| Registrazione | Cartella delle registrazioni; formato MKV o MPEG-TS |
| Riproduzione | Riprendi l'ultimo canale all'avvio (spento: all'avvio non si collega a nessun canale); loghi dei canali (accesi) |

Le impostazioni sono in `~/.config/ruscavision/settings.json`.

## 8. Privacy e rete

RuscaVision è **l'unica app di RuscaLinux che si collega a internet**, perché la televisione arriva da lì. Si collega solo:

- agli **indirizzi degli elenchi** scelti (Free-TV è su `raw.githubusercontent.com`), quando lo chiedi o una volta al giorno se l'hai permesso;
- all'**emittente del canale** che guardi o registri;
- ai siti dei **loghi dei canali** indicati dall'elenco (per Free-TV soprattutto `i.imgur.com` e `upload.wikimedia.org`), **una volta sola** per logo: poi restano sul computer. Si spengono in **Preferenze → Riproduzione → Loghi dei canali**.

Non manda statistiche, non ha account e non si collega a nessun servizio di guida TV. Il digitale terrestre non usa internet: tutto passa dall'antenna. Come ogni lettore, l'emittente vede l'indirizzo IP del computer. FFmpeg legge solo indirizzi di rete (`-protocol_whitelist`), mai file del computer, anche se un elenco lo chiedesse.

| Cosa | Dove |
|---|---|
| Impostazioni | `~/.config/ruscavision/settings.json` |
| Canali tuoi, preferiti, registrazioni programmate | `~/.local/share/ruscavision/` (file leggibili solo da te) |
| Ultimo elenco scaricato | `~/.cache/ruscavision/playlists/` |
| Loghi dei canali | `~/.cache/ruscavision/logos/` |
| Canali del digitale terrestre | `~/.local/share/ruscavision/dvb-channels.conf` |
| Registrazioni | `~/Video/RuscaVision/` o la cartella scelta |

## 9. Scorciatoie da tastiera

| Tasti | Azione |
|---|---|
| Ctrl+F | Cerca i canali |
| Ctrl+Pag↓ / Ctrl+Pag↑ | Canale successivo / precedente |
| Ctrl+R | Registra / ferma la registrazione |
| Ctrl+Maiusc+R | Registrazioni |
| F11 / Esc | Schermo intero / esci |
| F9 | Mostra o nascondi i canali |
| Ctrl+N | Aggiungi un canale |
| F5 | Aggiorna gli elenchi dei canali |
| Ctrl+, | Preferenze |
| Ctrl+? | Scorciatoie da tastiera |
| Ctrl+W / Ctrl+Q | Chiudi la finestra / esci |

## 10. Problemi frequenti

- **Il canale non parte.** Prova un altro canale: se nessuno parte, controlla la connessione. Se solo quello non va, l'emittente può averlo spostato o limitato al suo paese; l'elenco di Free-TV viene corretto spesso, quindi aggiorna gli elenchi (F5).
- **Si vede ma non si sente, o il contrario.** Mancano i plugin di GStreamer: `sudo apt install gstreamer1.0-plugins-bad gstreamer1.0-libav`.
- **«Nulla è stato registrato».** Il canale non ha mandato dati a FFmpeg: spesso è un canale «solo nel suo paese», o chiede un user agent particolare (Avanzate, nei tuoi canali).
- **La registrazione si è fermata da sola.** Il flusso si è interrotto: il file con la parte registrata resta.

Supporto: info@ruscalinux.org

## 11. Licenza

RuscaVision è software libero, rilasciato sotto la GNU General Public License versione 3 o successiva. L'elenco dei canali non fa parte del programma: è il progetto Free-TV/IPTV, scaricato quando lo chiedi; ogni canale appartiene alla sua emittente.

La nota sullo sviluppo è nella finestra **Informazioni** (menu principale → Informazioni su RuscaVision → Nota di sviluppo).
