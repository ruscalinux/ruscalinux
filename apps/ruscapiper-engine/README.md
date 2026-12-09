# ruscapiper-engine

Motore di sintesi vocale di RuscaLLisse: **Piper** (piper1-gpl), software esterno con licenza GPL-3.0 (<https://github.com/OHF-Voice/piper1-gpl>), compilato dal sorgente, con **espeak-ng** (GPL-3.0) compilato dentro per i fonemi e l’**ONNX Runtime di Debian** (`libonnxruntime-dev`). Non c’è codice di rete e non c’è Python.

| File | Cosa contiene |
|---|---|
| `make-deb.sh` | Scarica, verifica, compila, prova e impacchetta l’ultima release stabile di Piper |
| `ultima-versione.sh` | Dice qual è l’ultima release stabile (o quella fissata a mano) |
| `CMakeLists.txt` | La build di RuscaLinux: `libpiper.so` dai file di Piper, senza modifiche, e `ruscapiper-stream` |
| `ruscapiper-stream.c` | Il programma che avvia RuscaLLisse (GPL-3.0, scritto da RuscaLinux) |
| `giapponese-assente.cpp` | Da Piper 1.9.0 prende il posto di `japanese_phonemizer.cpp`, che usa OpenJTalk: stessa classe, ma le voci giapponesi non si aprono (GPL-3.0, scritto da RuscaLinux) |
| `patches/fonemi.patch` | Solo per le release di Piper che non hanno la correzione (la 1.8.0; dalla 1.9.0 non serve). Corregge due difetti di libpiper 1.8.0: le chiavi di più caratteri della mappa dei fonemi (`aɪ`, `oʊ`…) finivano sul loro primo carattere, e con le voci recenti ogni «a» o «o» italiana riceveva anche il dittongo inglese (accento straniero); i fonemi di una frase si accumulavano a quelli delle precedenti |
| `patches/onnxruntime-1.21.patch` | Con l’ONNX Runtime 1.21 di Debian 13 sostituisce `Session::GetOutputNames()` (che c’è dalla 1.22) con `GetOutputCount()` e `GetOutputNameAllocated()`. Si applica solo se serve |
| `checksums/` | Impronta SHA-256 dei due archivi sorgente di ogni versione già costruita (la cartella nasce vuota e si riempie alla prima build) |
| `apparmor/usr.lib.ruscapiper-engine.ruscapiper-stream` | Profilo AppArmor, installato in modalità complain |

## Che cosa contiene il pacchetto

| File | A cosa serve |
|---|---|
| `/usr/lib/ruscapiper-engine/ruscapiper-stream` | Carica una voce una volta sola e la tiene aperta; riceve le frasi dallo standard input e scrive l’audio sullo standard output |
| `/usr/lib/ruscapiper-engine/libpiper.so` | La libreria C di Piper, con espeak-ng dentro |
| `/usr/lib/ruscapiper-engine/espeak-ng-data/` | I dati di espeak-ng (regole di pronuncia delle lingue) |
| `/usr/share/ruscapiper/voices/` | Cartella vuota delle versioni precedenti, ancora letta; le voci per tutti ora vanno in `/usr/share/ruscalinux/models/piper/` |

Le voci non fanno parte del pacchetto: ogni voce è la coppia `nome.onnx` e `nome.onnx.json`, che l’utente importa con RuscaModels (finisce in `~/.local/share/ruscalinux/models/piper/`). Ogni voce ha la propria licenza.

## Il protocollo di ruscapiper-stream

All’avvio, dopo aver caricato la voce, scrive `RPS1` e la versione del protocollo (u32, little endian, oggi 1). Poi legge **una riga per frase**:

```
ID<TAB>LENGTH_SCALE<TAB>TESTO\n
```

e per ogni frase scrive uno o più blocchi: l’intestazione `RPSC` seguita da sette u32 (identificativo, flag, frequenza, numero di campioni, numero di fonemi, numero di allineamenti), poi i campioni PCM a 16 bit, i fonemi (codici Unicode, gruppi separati da 0) e gli allineamenti (i32, campioni per fonema). Flag 1: ultimo blocco della frase. Flag 2: errore (la frase è persa, il programma resta aperto). Gli allineamenti sono ciò che fa muovere la bocca di Ellittica a tempo con la voce.

Prova a mano, con una voce scaricata:

```bash
printf '1\t1.0\tCiao, sono Ellittica.\n' | \
  /usr/lib/ruscapiper-engine/ruscapiper-stream --voice it_IT-paola-medium.onnx | wc -c
```

## Costruire il pacchetto

Dipendenze, una volta sola:

```bash
sudo apt install build-essential cmake pkg-config dpkg-dev wget git python3 \
                 libonnxruntime-dev libsonic-dev
```

Poi `./make-deb.sh`. La prima compilazione richiede qualche minuto; il risultato resta in `~/.cache/ruscalinux/ruscapiper-engine/` e le build successive rifanno solo il pacchetto.

## Quale versione di Piper ed espeak-ng

`make-deb.sh` costruisce sempre l’**ultima release stabile** di piper1-gpl (tag `vX.Y.Z` indicato da GitHub come “Latest”). Per una versione precisa:

```bash
RUSCAPIPER_PIPER_VERSION=1.8.0 ./make-deb.sh
```

espeak-ng **non** è quello di Debian: Piper usa `espeak_TextToPhonemesWithTerminator()`, che espeak-ng 1.52 (trixie) non ha. Si compila, come libreria statica, il commit che Piper fissa nel suo `libpiper/CMakeLists.txt` (`GIT_TAG`), con le stesse opzioni di Piper (niente audio, niente MBROLA, niente sonic).

### Piper 1.9.0 e le voci giapponesi

Da Piper 1.9.0 libpiper legge anche le voci giapponesi, con un fonetizzatore che usa **OpenJTalk**. La build di Piper scaricherebbe OpenJTalk da GitHub durante la compilazione, e una voce giapponese vuole anche un dizionario di circa 107 MB che Piper scaricherebbe quando serve: tutte e due le cose sono contro le regole di RuscaLinux (compilazione senza rete, motori senza rete). `CMakeLists.txt` compila quindi `giapponese-assente.cpp` al posto di `japanese_phonemizer.cpp`: le voci delle altre lingue funzionano come prima, e una voce giapponese non si apre (`ruscapiper-stream` lo dice: «le voci giapponesi non sono incluse»). Se un giorno serviranno, si aggiunge OpenJTalk come espeak-ng: sorgente a un commit fissato, verificato, compilato senza rete, e il dizionario importato con RuscaModels.

Piper 1.9.0 ha anche corretto da sé i due difetti di `patches/fonemi.patch`: le chiavi di più caratteri vanno in una mappa a parte (`multi_phoneme_id_map`) e i fonemi ripartono da capo a ogni frase. `make-deb.sh` guarda il sorgente: se quella mappa c'è, la patch non si applica.

## Controlli automatici

1. **Commit.** Il commit scritto in ciascun archivio deve essere quello del tag di Piper e quello fissato per espeak-ng.
2. **Impronta.** La prima volta che una versione viene costruita, le impronte SHA-256 dei due archivi vengono scritte in `checksums/`; le build successive devono trovare gli stessi archivi. I file nuovi vanno aggiunti al repository (`git add checksums/`).
3. **Età.** Una release uscita da meno di 14 giorni viene costruita lo stesso, con un avviso.
4. **ONNX Runtime.** Solo quello di Debian: la build non scarica niente. Se le sue intestazioni non hanno `GetOutputNames`, la build applica `patches/onnxruntime-1.21.patch`; se la patch non si applica a una release nuova di Piper, si ferma.
5. **Niente rete.** La compilazione gira senza rete (`unshare -rn`). Binari e libreria non devono essere collegati a OpenSSL, libcrypto o curl, né richiedere `socket`, `connect`, `bind`, `listen`, `accept`, `getaddrinfo`, `gethostbyname`, `sendto` o `recvfrom`.
6. **API.** `libpiper.so` deve esportare le funzioni usate da `ruscapiper-stream` (`SIMBOLI_PIPER`).
7. **Chiavi di più caratteri.** Alla voce di prova si aggiunge la chiave `aɪ`: i fonemi della frase di prova non devono cambiare (con `fonemi.patch` nella 1.8.0, con la mappa a parte di Piper dalla 1.9.0).
8. **Prova.** `ruscapiper-stream` legge una frase con la voce di prova del sorgente (`tests/test_voice.onnx`, senza pesi veri) e deve rispondere con intestazioni e campioni corretti. Controlla che il programma funzioni; non dice nulla sulla qualità della voce.

## Rete e privacy

`ruscapiper-stream` non apre porte e non ha codice di rete: legge e scrive solo i propri flussi standard. Il testo delle frasi arriva dallo standard input, mai dalla riga di comando, e l’audio non viene mai scritto su disco. Il profilo AppArmor nega la rete, `.ssh`, `.gnupg` e `.config`.
