# RuscaFlash — Manuale d'uso

**Versione** 2.00.0 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

---

## 1. Che cos'è

RuscaFlash scrive un'**immagine di avvio** su una **chiavetta USB** o una **scheda SD**: la ISO di RuscaLinux, oppure qualunque file `.iso` o `.img`, anche compresso (`.img.xz`, `.img.gz`). Poi **controlla la copia** e, quando la chiavetta serve di nuovo per i file, la **riporta a disco normale** (FAT32 o exFAT).

- Lavora **solo da un file** che hai già: non scarica niente e non usa la rete.
- Mostra **solo chiavette USB e schede SD**, mai il disco del sistema in uso, né la chiavetta da cui è partita una sessione live di RuscaLinux.
- **Non gira come root**: il dispositivo lo apre UDisks2, e la password la chiede la finestra di sistema di GNOME (polkit).

---

## 2. Installazione

Requisiti: RuscaLinux o Debian, GNOME, Python 3.10+, GTK 4.18+, libadwaita 1.7+, UDisks2 (c'è in ogni desktop GNOME).

```bash
sha256sum -c SHA256SUMS                                  # prima verifica l'integrità
sudo apt install ./ruscaflash-ruscalinux_2.00.0_all.deb  # installa anche le dipendenze
```

Per costruire il pacchetto dai sorgenti: `./make-deb.sh`. Pacchetto e `SHA256SUMS` vengono creati in `build-deb/`.

RuscaFlash sta nella cartella **RuscaTools** del menu delle applicazioni. Si può anche aprire un'immagine direttamente: clic destro sul file `.iso` → **Apri con** → RuscaFlash, oppure `ruscaflash file.iso` dal terminale.

---

## 3. Scrivere un'immagine

1. **Immagine** → **Scegli…** e apri il file. Sotto il nome compaiono la grandezza e, per le ISO di RuscaLinux, la versione.
2. **SHA256 atteso** (facoltativo). Se accanto all'immagine c'è un file con le impronte (`<nome>.sha256`, `SHA256SUMS`, `sha256sum.txt`), RuscaFlash lo legge da solo. Altrimenti puoi incollare l'impronta pubblicata con l'immagine.
3. **Dispositivo**: inserisci la chiavetta o la scheda, compare da sola nell'elenco. Se ce n'è una sola, è già scelta. Quelle troppo piccole per l'immagine sono grigie.
4. **Controlla la copia**: acceso, è consigliato (vedi il capitolo 4).
5. **Scrivi**. Una finestra chiede conferma e ripete nome, percorso (`/dev/sdb`) e grandezza del dispositivo: tutto quello che c'è sopra verrà cancellato. Se il disco è molto grande (oltre 256 GB) ti ricorda di controllare che non sia il disco dei backup.
6. GNOME chiede la password. Poi si vedono l'avanzamento, la velocità e il tempo che manca. Durante la scrittura il computer non va in sospensione.
7. **Fatto**: **Espelli**, e la chiavetta si può togliere.

Le cartelle aperte della chiavetta (per esempio una chiavetta di foto montata) vengono chiuse prima di scrivere: lo dice la finestra di conferma.

**Ferma** interrompe la scrittura: il dispositivo resta scritto a metà e non si avvia. Si può scrivere di nuovo, o riportare a disco normale.

---

## 4. Il controllo: perché l'impronta della chiavetta «cambia»

Capita di calcolare lo SHA256 della chiavetta dopo averla scritta e di trovarlo diverso da quello della ISO, anche se la copia era perfetta. I motivi sono due:

- **la chiavetta è più grande dell'immagine**: un'impronta del dispositivo intero comprende anche tutto lo spazio dopo l'immagine, con quello che c'era prima;
- **al primo avvio molti sistemi live modificano la chiavetta**: aggiungono una partizione, allargano la tabella delle partizioni, scrivono dati di persistenza. Da quel momento i byte non sono più quelli della ISO.

Per questo RuscaFlash controlla in due modi che non risentono di nessuno dei due problemi:

1. **Il file**: mentre lo legge per scriverlo, ne calcola lo SHA256 e lo confronta con quello atteso, se c'è. Vale sia l'impronta del file compresso sia quella dell'immagine decompressa. Se non coincide, il file è danneggiato o incompleto: la scrittura si chiude con un errore e la chiavetta non va usata.
2. **La copia**: **subito dopo** la scrittura, prima di qualunque avvio, rilegge dal dispositivo **solo la lunghezza dell'immagine** e ne confronta l'impronta con quella di ciò che ha scritto. La rilettura viene dal dispositivo, non dalla memoria del computer, e si fa con lo stesso accesso esclusivo usato per scrivere: nel frattempo nessun altro programma (per esempio il montaggio automatico di GNOME) tocca la chiavetta.

Se il controllo della copia fallisce, la chiavetta è difettosa, oppure è una chiavetta contraffatta che dichiara più spazio di quanto ne ha davvero.

Per rifare a mano lo stesso controllo (sostituisci la lunghezza in byte e il dispositivo):

```bash
sudo head -c <lunghezza> /dev/sdX | sha256sum
```

---

## 5. Riportare la chiavetta a disco normale

Una chiavetta scritta con una ISO ha una struttura particolare: il gestore dei file la vede piccola, in sola lettura, o non la vede. Per usarla di nuovo per i file:

1. scegli il dispositivo nell'elenco;
2. menu ☰ → **Riporta a disco normale…**;
3. scegli il formato e il nome:
   - **FAT32**: si legge ovunque (Windows, macOS, televisori, autoradio), ma un singolo file non può superare 4 GB;
   - **exFAT**: file più grandi, letto dai sistemi recenti;
4. **Cancella e ripristina**, poi la password.

RuscaFlash crea una tabella delle partizioni nuova (MBR) e una sola partizione grande quanto il disco.

---

## 6. Scorciatoie da tastiera

| Tasti | Azione |
|---|---|
| Ctrl+O | Scegli un'immagine |
| F5 | Aggiorna i dispositivi |
| Ctrl+Invio | Scrivi |
| Ctrl+? | Scorciatoie da tastiera |
| F10 | Menu principale |
| Ctrl+W / Ctrl+Q | Chiudi la finestra / Esci |

---

## 7. Problemi

| Messaggio | Cosa fare |
|---|---|
| Nessuna chiavetta USB o scheda SD | Inseriscila; se non compare, prova un'altra porta. I dischi interni non compaiono mai. |
| Impossibile elencare i dispositivi | Il servizio UDisks2 non è attivo: `systemctl status udisks2`. |
| La password non è stata data | Hai chiuso la richiesta della password: non è stato scritto nulla. |
| Impossibile aprire il dispositivo | Un altro programma lo sta usando (un'altra scrittura, Dischi, una copia di file): chiudilo e riprova. |
| L'immagine non coincide con lo SHA256 atteso | Il file è danneggiato o incompleto, o l'impronta è di un altro file: scarica di nuovo l'immagine. |
| La copia non coincide con l'immagine | Chiavetta difettosa o contraffatta: provane un'altra. |

---

## 8. Privacy e sicurezza

- Nessun accesso alla rete, nessun dato inviato.
- RuscaFlash ricorda solo la cartella dell'ultima immagine, la scelta del controllo e la dimensione della finestra (`~/.config/ruscaflash/settings.json`).
- Il dispositivo si apre con UDisks2 e polkit: il programma non ha mai i permessi di root.
- Esclusi sempre: dischi non USB e non SD, dischi in sola lettura, lettori ottici, dischi con montata la radice, `/boot`, `/home` o gli altri punti del sistema, e la chiavetta della sessione live.
