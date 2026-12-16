# «Update RuscaLinux»: aggiornare dalla ISO nuova

Obiettivo: passare a una versione nuova di RuscaLinux **senza reinstallare** e
senza perdere niente (utenti, password, Firefox, Thunderbird, impostazioni), con
la sola ISO nuova: nessun repository, nessun server. Nel menu di avvio della ISO,
accanto a «Start installer», c'è la voce **«Update RuscaLinux»**.

Il progetto completo (che cosa si copia, che cosa si conserva, i passi finali,
NVIDIA e Secure Boot) è nella proposta `PROPOSTA-UPDATE-DAL-MENU-DI-AVVIO` del
progetto. Questa pagina dice com'è fatto adesso e come si prova.

> **Com'è adesso (dal 14 dicembre 2026).** Nel menu c'è una voce sola,
> «Update RuscaLinux». Dopo la prima conferma controlla l'alimentatore, poi
> **prepara** l'aggiornamento senza scrivere niente (rsync `--dry-run`, regola
> dei pacchetti, pacchetti dalla ISO, spazio), chiede la conferma finale con un
> riepilogo (file da copiare, MB, file da togliere, pacchetti nuovi;
> predefinita No) e aggiorna. Non ci sono più la voce «(test)», la schermata
> del risultato della prova e il salvataggio degli elenchi su una chiavetta:
> gli elenchi restano nel registro (`/var/log/ruscalinux-update.log`) e nella
> cartella delle copie (`/var/backups/ruscalinux-update-<data>/`). Le sezioni
> qui sotto raccontano le fasi com'erano mentre si provavano.

## Fase 0: la prova che non scrive niente

La prova (fino al 14 dicembre la voce «Update RuscaLinux (test)»; ora è la
preparazione dentro «Update RuscaLinux») **non aggiorna**:

1. cerca sui dischi le installazioni di RuscaLinux;
2. confronta versione e build con quelle della ISO e lo dice;
3. chiede conferma;
4. simula la copia: monta il sistema della ISO e lancia `rsync --dry-run` verso il
   disco, che conta i file da copiare e da togliere senza toccarli;
5. confronta che cosa toglierebbe `rsync --delete` con la regola dei pacchetti
   (vedi sotto);
6. mostra il risultato; se c'è una seconda chiavetta USB, chiede se salvarci gli
   elenchi; riavvia.

Il disco si monta **solo in sola lettura e senza rileggere il journal**
(`-o ro,noload`): niente si scrive. Lo controllano anche i test
(`tests/test_update.py`): niente `rm`, `mkfs`, `dpkg`, `grub-install`; rsync
solo con `--dry-run`; il riavvio alla fine in ogni caso.

Serve a rispondere alle domande da cui dipende il resto:

1. uno script lanciato dal preseed (`partman/early_command`) riesce a fare
   domande e a mostrare la barra con l'interfaccia grafica dell'installer?
2. l'installer ha quello che serve per aprire ext4 e il sistema della ISO
   (moduli `ext4`, `squashfs`, `loop`) prima del partizionamento?
3. rsync, preso dal sistema della ISO con `chroot`, funziona dentro l'installer?
4. quanti file cambierebbe davvero un aggiornamento, e lo spazio basta?

### Le prove fatte

| Data | Risultato |
|---|---|
| 11 dicembre 2026, Paperjet su un portatile | Interfaccia: **sì** (domande e finestre dell'installer da `partman/early_command`). Disco: **sì** (trovata la Paperjet su `/dev/sda2`, letta la versione, confronto giusto: il sistema senza `BUILD_ID` risulta più vecchio). Sistema della ISO: **no**, «cannot open /cdrom/live/filesystem.squashfs». |
| 11 dicembre 2026, stesso portatile, build 2125 su build 1911 | **Tutto sì.** Sistema della ISO aperto, rsync dalla ISO: OK. 5205 file da copiare, 845 da togliere con `rsync --delete`. Riconosciuti driver NVIDIA e avvio UEFI. Da correggere: «the new system needs 0 MB» (nella ISO non c'è `live/filesystem.size`). |
| 12 dicembre 2026, stesso portatile, build 2248 su build 1911, elenchi sulla chiavetta | Tutto sì; 1063 MB da copiare. **Trovato un problema serio:** i 500 file che la regola dei pacchetti toglieva erano tutti di GRUB, shim ed efibootmgr: il sistema della ISO non li ha, li mette l'installer alla fine. Corretto (vedi «I pacchetti che ha solo il disco»). I 285 file in più di `rsync --delete` sono tutti da tenere (cache, stato di systemd, configurazione di GRUB…). Dall'elenco di rsync, altri file da conservare: `adjtime`, `locale.gen`, `mailname`, `console-setup`, `network/interfaces`, `initramfs-tools/conf.d/`, `default/grub`, regole di `ufw`. |
| 12 dicembre 2026, stesso portatile, build 0652 su build 1911 | **Come atteso: fase 0 finita.** 0 file da togliere; 12 pacchetti da reinstallare dalla ISO (GRUB, shim, efibootmgr, libefiboot); 0 pacchetti che restano; 0 nuovi; 1075 MB da copiare. |

Dopo la prima prova lo script apre il sistema della ISO in più modi: carica i
moduli `loop` e `squashfs` (con `modprobe` e, se non basta, dal pacchetto
dell'installer sulla ISO, `udpkg`), prova `mount -o loop` e poi un dispositivo
loop con `losetup`. Se non riesce, il messaggio d'errore dice che cosa c'è e
che cosa manca (moduli, `/dev/loop-control`, `losetup`, l'ultimo errore di
`mount`).

## Che cosa si toglie: la regola dei pacchetti

`rsync --delete` toglierebbe **tutto** ciò che sul disco c'è e nella ISO no:
anche i file creati dall'installazione e dall'uso (cache, stato di systemd e di
GDM, file scritti dall'installer in `/etc`), diversi da un computer all'altro.
Nella seconda prova erano 845.

L'aggiornamento vero farà come Debian quando aggiorna un pacchetto: toglie solo
i file che **appartenevano a un pacchetto del sistema vecchio** e che nessun
pacchetto del sistema nuovo ha. Gli elenchi sono quelli di dpkg
(`/var/lib/dpkg/info/*.list`, sul disco e nella ISO). Mai:

- i file di configurazione dei pacchetti (`*.conffiles`);
- le cartelle;
- un file che non è di nessun pacchetto.

I percorsi di `/bin`, `/sbin`, `/lib`… si confrontano come `/usr/bin`,
`/usr/sbin`, `/usr/lib`… (`/usr` unito), così un file che passa da un pacchetto
all'altro non sembra da togliere.

Così il risultato è lo stesso su ogni computer: l'elenco di ciò che si conserva
(`ruscalinux-update.keep`) serve solo per i file dei pacchetti che l'utente o
l'installazione hanno cambiato (utenti, rete, accesso automatico, GRUB…).

La prova calcola tutte e due le cose e le mostra nel risultato: quanti file
toglierebbe la regola dei pacchetti, e quanti in più toglierebbe `rsync
--delete` (che restano), con le cartelle che ne hanno di più.

### I pacchetti che ha solo il disco

Il sistema della ISO è la sessione live: alcuni pacchetti non li ha, perché li
installa l'installer alla fine, prendendoli dalla ISO (`/cdrom/pool`): GRUB,
shim, efibootmgr. Sul disco quindi ci sono pacchetti che il sistema della ISO
non ha, e **non sono programmi tolti** (la terza prova lo ha mostrato: senza
questa distinzione la regola avrebbe tolto tutto GRUB e il computer non si
sarebbe più avviato).

- La regola dei pacchetti guarda solo i pacchetti che ci sono **prima e dopo**.
- Un pacchetto che ha solo il disco e il cui `.deb` è nella ISO si
  **reinstalla da lì**, nella versione nuova, come fa l'installer (fase 1).
- Un pacchetto che ha solo il disco e che la ISO non ha (per esempio un `.deb`
  installato a mano) **resta com'è**, e il risultato lo elenca.
- Dopo la copia di `/var/lib/dpkg` dalla ISO, i pacchetti che restano vanno
  rimessi nell'elenco di dpkg (le loro voci di `status`): fase 1.

Il risultato della prova dice quanti pacchetti si reinstallerebbero dalla ISO,
quanti resterebbero e quanti sono nuovi, con i nomi.

### Gli elenchi su una chiavetta (facoltativo)

Se c'è una **seconda chiavetta USB formattata FAT** (non quella da cui parte la
ISO), alla fine della prova lo script chiede se salvarci gli elenchi completi,
in una cartella `ruscalinux-update-test-AAAAMMGG-HHMM`. Si scrive solo lì: mai
sui dischi del computer. Serve una volta sola, allo sviluppatore, per
controllare che la regola dei pacchetti non lasci indietro niente di
importante. Senza chiavetta la prova va avanti uguale.

| File sulla chiavetta | Che cosa c'è |
|---|---|
| `rsync-elenco.txt` | ogni file che la copia cambierebbe (`rsync --itemize-changes`) |
| `togliere-regola-pacchetti.txt` | i file che la regola dei pacchetti toglierebbe |
| `tenuti-non-di-pacchetti.txt` | i file che `rsync --delete` toglierebbe in più, e che restano |
| `pacchetti-reinstallati-dalla-iso.txt` | solo sul disco, il `.deb` è nella ISO: si reinstallano |
| `pacchetti-che-restano.txt` | solo sul disco, non nella ISO: restano |
| `pacchetti-nuovi.txt` | nuovi nella versione della ISO |
| `registro.txt`, `os-release-disco.txt`, `build-iso.txt` | registro dello script e versioni |

### Lo spazio

Lo spazio necessario si calcola da rsync («Total transferred file size»: quanto
copierebbe), con 512 MB di margine: i file sostituiti si liberano man mano.

## I file

| File | Che cosa è |
|---|---|
| `local/update/ruscalinux-update.sh` | lo script (shell dell'installer, busybox) |
| `local/update/ruscalinux-update.templates` | domande e messaggi, in inglese come l'installer |
| `local/update/ruscalinux-update.keep` | ciò che l'aggiornamento non tocca (per rsync) |
| `steps/30-custom.sh` | copia i tre file nella ISO, scrive `update.cfg` e l'hook `9020-ruscalinux-update-menu.hook.binary` |
| `update.cfg` (nella ISO) | il preseed della voce: le risposte di `preseed.cfg` fino al partizionamento, poi `partman/early_command` |
| `tests/test_update.py` | i test |

## Le build: `BUILD_ID`

Fra una versione e l'altra le build di prova hanno lo stesso numero: le
distingue `BUILD_ID`, scritto da `build.sh` a ogni costruzione, per esempio
`20261211.1911-45735d9` (data, ora, commit; `-modificato` se c'erano modifiche
non ancora in un commit). **L'ora è UTC**, sempre: in Italia è un'ora avanti
d'inverno e due d'estate (20261211.1911 = 11 dicembre alle 20:11 italiane). Così
è uguale sul PC e dentro forky, e non salta con l'ora legale.

- Sul sistema: `grep BUILD_ID /etc/os-release`.
- Nella ISO: `.disk/ruscalinux-build`, che lo script legge senza avviare il sistema.
- Paperjet: dentro forky git non si usa, quindi commit e modifiche li legge
  `tools/ruscalinux-forky.sh` sul PC e li passa a `build.sh`.

Quando si aggiorna:

| Versione della ISO | Build | Cosa fa |
|---|---|---|
| più nuova | qualsiasi | aggiorna |
| uguale | più recente | aggiorna (per provare fra due build) |
| uguale | uguale | lo dice e non fa niente |
| più vecchia, o uguale con build più vecchia | — | rifiuta |
| Paperjet più nuova di una stabile | — | aggiorna dopo una conferma in più |

Un sistema di prima del `BUILD_ID` (senza la riga) si può aggiornare con una
build della stessa versione.

## Come si prova

**Meglio prima in una macchina virtuale**, poi su un computer di prova.

1. Costruisci la ISO: `~/ruscalinux-forky.sh costruisci` (Paperjet).
2. Su un computer (o una VM) con una RuscaLinux già installata, avvia dalla ISO
   nuova e scegli **Update RuscaLinux** (fino al 14 dicembre:
   «Update RuscaLinux (test)»).
3. L'installer può chiedere prima la lingua o la tastiera: rispondi come vuoi,
   prima del partizionamento non scrive niente sul disco.
4. Dovresti vedere, nell'ordine:
   - «Update RuscaLinux on /dev/…?» con la versione trovata e quella della ISO
     (o «No RuscaLinux installation found», o un rifiuto se la ISO è più
     vecchia o uguale);
   - dopo «Sì», una barra «Update RuscaLinux (test, nothing is written)» che
     dura qualche minuto;
   - «Test complete: nothing was changed», con quanti file sarebbero copiati e
     tolti e una riga di controlli (kernel, driver, spazio, BIOS o UEFI).
5. Il computer si riavvia. Togli la chiavetta: RuscaLinux parte com'era.

**Che cosa mandare:** una foto della schermata del risultato (o del messaggio di
errore). Con un errore, **prima di premere Continua** leggi il registro dello
script: Ctrl+Alt+F2, Invio, `cat /tmp/ruscalinux-update/registro`; fotografa le
ultime righe e torna all'installer con Ctrl+Alt+F5. Se dopo un minuto non compare nessuna finestra, l'interfaccia non ha
funzionato da `partman/early_command`: premi **Ctrl+Alt+F4** (il registro
dell'installer, righe «ruscalinux-update») e fotografa le ultime righe; senza
interfaccia lo script aspetta 15 minuti prima di riavviare. Il registro
completo dello script, finché il computer non riparte, si legge da
**Ctrl+Alt+F2** (Invio per la shell) con `cat /tmp/ruscalinux-update/registro`;
per tornare all'installer: Ctrl+Alt+F5.

**Per provare il confronto delle build**: installa una Paperjet in una VM,
costruisci di nuovo la ISO (avrà un `BUILD_ID` più recente) e aggiorna dalla
ISO nuova. Con la stessa ISO usata per installare deve dire che non c'è niente
da aggiornare.

## Fase 1: l'aggiornamento vero

La voce **«Update RuscaLinux»** (fino al 14 dicembre «Update RuscaLinux
(experimental)», con `rusca.update=experimental`) fa tutta la prova della fase
0 e mostra il risultato; poi, **solo se il portatile è collegato all'alimentatore e c'è
spazio**, chiede una seconda volta («Update RuscaLinux on /dev/… now?», con
la risposta predefinita **No**). Solo dopo il «Sì» scrive:

> **Come si capisce se c'è l'alimentatore.** In `/sys/class/power_supply`
> vale la voce dell'alimentatore (tipo `Mains` o `USB`, file `online`). Se
> nell'installer quella voce non c'è (può mancare il modulo `ac`), vale lo
> stato della batteria: `Charging`, `Full` o `Not charging` vogliono dire
> collegato. Quello che lo script ha letto finisce nel registro
> («alimentazione: …») e, se rifiuta, anche sulla schermata (`power: …`).
> 14 dicembre 2026: sull'Acer di prova il primo tentativo è stato rifiutato
> «a batteria»; nel sistema installato, con il cavo, si legge
> `ACAD=online:1 BAT1=Full`.

1. apre il disco in scrittura e salva in `/var/backups/ruscalinux-update-<data>/`
   una copia di `/etc`, dello status di dpkg e degli elenchi della prova;
2. copia il sistema della ISO con rsync **senza `--delete`**, rispettando
   `ruscalinux-update.keep`;
3. toglie i file dei programmi che non ci sono più (regola dei pacchetti);
4. rimette nello status di dpkg i pacchetti che ha solo il disco e la ISO no;
5. toglie i pacchetti «solo live» (`live/filesystem.packages-remove`), come
   l'installer;
6. reinstalla GRUB, shim, efibootmgr… da `/cdrom/pool`, come l'installer (con
   la partizione EFI montata e le risposte di debconf dell'installazione);
7. `locale-gen`, `ldconfig` e `ruscalinux-postinstall.sh --update`: tema e
   initramfs, `update-grub`, repository e timer di apt spenti, ordine UEFI,
   driver (NVIDIA se il sistema lo usava);
8. scrive il registro in `/var/log/ruscalinux-update.log`, mostra «RuscaLinux
   has been updated» con gli eventuali avvisi, e riavvia.

`ruscalinux-postinstall.sh` ora ha due modi: senza argomenti fa tutto, come
prima (installazione); con `--update` **non** tocca nome del computer, utenti,
lingua e accesso automatico (l'eliminazione dell'utente provvisorio
cancellerebbe l'utente vero).

Alla conferma finale si può ancora rispondere No: non si scrive niente.

### Come provarla sul portatile di prova

Prima di cominciare:

- sul portatile non deve esserci niente che non sia copiato altrove;
- tieni una chiavetta con una ISO che funziona (per esempio quella della build
  installata adesso): se il computer non riparte, si reinstalla da lì;
- alimentatore collegato.

Poi:

1. avvia dalla ISO nuova e scegli **Update RuscaLinux**;
2. «Sì» alla prima domanda, guarda il risultato della prova, Continua;
3. alla seconda domanda («now?») scegli **Sì**;
4. aspetta la fine (qualche minuto), fotografa la schermata finale, togli la
   chiavetta, riavvia.

Che cosa controllare dopo il riavvio:

- parte RuscaLinux, con il tema e senza errori; con NVIDIA, il driver NVIDIA
  (`nvidia-smi`) e, se Secure Boot è attivo, senza richieste della chiave;
- `grep BUILD_ID /etc/os-release` dice la build nuova;
- l'utente entra come prima (accesso automatico), lingua e tastiera giuste;
- Firefox e Thunderbird con account e password, lo sfondo, le impostazioni;
- reti Wi-Fi salvate, stampanti, Bluetooth;
- le app RuscaLinux partono;
- `sudo update-grub` e `efibootmgr` funzionano (GRUB reinstallato).

Da mandare: la foto della schermata finale e il file
`/var/log/ruscalinux-update.log`.

## Le fasi dopo

1. **Fase 1** (fatta, da provare: vedi sopra): la copia vera, con `ruscalinux-postinstall.sh` diviso
   in funzioni (l'aggiornamento non deve mai cancellare l'utente) e i passi
   finali: pacchetti «solo live» tolti; i pacchetti che ha solo il disco
   reinstallati da `/cdrom/pool` (GRUB, shim, efibootmgr) o rimessi
   nell'elenco di dpkg; `locale-gen` con il `locale.gen` conservato (la copia
   sostituisce `/usr/lib/locale/locale-archive`); `ldconfig`; repository e
   timer di apt di nuovo spenti (la copia li riaccende); niente di
   `/etc/live/`; driver NVIDIA; initramfs; GRUB.
2. **Fase 2**: prova completa sui computer di prova, con Firefox e Thunderbird
   configurati, con driver liberi e NVIDIA, UEFI e BIOS; poi sulla stabile
   (1.99.3 → 1.99.4).

### 14 dicembre 2026: prima scrittura vera, 1.99.3 → 2.00.0 (fermata)

Sull'Acer di prova, con RuscaLinux 1.99.3 (Debian 13, kernel 6.12) appena
installata, la voce «experimental» con la ISO 2.00.0 Paperjet (build
20261214.0909-e8f415f, Debian forky, kernel 7.3.8). La prova diceva: 219342
file da copiare, 13263 da togliere con la regola dei pacchetti, 12 pacchetti
di GRUB e shim dalla ISO, 318 pacchetti solo sul disco (asunder, brasero,
cpp-14…), 332 nuovi, 11347 MB. Dopo le due conferme, rsync si è fermato con
il **codice 23** (alcuni file non trasferiti). Problemi trovati:

- la schermata d'errore diceva «Test stopped: nothing was changed», ma il
  disco era già cambiato: ora c'è una schermata a parte, «Update stopped:
  the disk WAS changed», con le prime righe d'errore di rsync;
- il registro stava solo in `/tmp` e si è perso al riavvio: ora va anche
  sul disco (`/var/log/ruscalinux-update.log`), e gli errori di rsync in
  `/var/backups/ruscalinux-update-<data>/rsync-errori.txt`;
- il consiglio «rilancia Update RuscaLinux» era sbagliato: `os-release` è già
  quello nuovo, quindi un secondo giro risponderebbe «stessa versione».

Rifacendo la copia a mano da una sessione live si è visto il perché: 11
cartelle che nella versione nuova sono diventate **collegamenti**
(`usr/share/X11/xkb`, `usr/lib/frei0r-1`, `usr/lib/firmware/nvidia/ad103`…
`ad107`, `usr/share/bug/linux-image-amd64`, quattro cartelle di
`usr/share/doc`). Senza `--force` rsync non cancella una cartella piena per
metterci un collegamento («could not make way for new symlink»). Tutto il
resto era stato copiato. Correzioni:

- rsync con `--force` (anche nella prova), così la cartella vecchia lascia
  il posto al collegamento. I file esclusi dall'elenco di ciò che si
  conserva restano protetti: una cartella che ne contiene non si cancella;
- la regola dei pacchetti (`togli_file`) non cancella più un file se una
  cartella del suo percorso è un collegamento: il vecchio
  `/usr/share/X11/xkb/symbols/us`, passando dal collegamento
  `xkb -> ../xkeyboard-config-2`, sarebbe stato il file **nuovo** della
  tastiera.

### 14 dicembre 2026, pomeriggio: il primo aggiornamento vero riuscito

Sull'Acer (il sistema rimasto a metà dalla prova del mattino, build
20261214.0909-e8f415f) la voce «experimental» con la ISO 20261214.1109-c7ac31e:
5176 file copiati, 13 tolti con la regola dei pacchetti, «Warnings: none»,
riavvio nella versione nuova. Unico difetto: il menu di GRUB aveva ancora il
tema e il numero della 1.99.3, perché `/boot/grub/` era escluso per intero.
Ora l'elenco esclude `/boot/grub/*` tranne `/boot/grub/themes/`, che si copia.

### 14 dicembre 2026, sera: la prova pulita

Paperjet installata da zero (build 1247-0d6eab5), con Wi-Fi, Firefox e
Thunderbird configurati, aggiornata alla build 1418-7d2827f con la voce unica:
tutto conservato. Un avviso, «GRUB packages not reinstalled»: il postinst di
`grub-efi-amd64` usciva con il codice 10 e il pacchetto restava «iF»
(sistemato a mano con `sudo dpkg --configure -a`, che è riuscito). Causa
probabile: i comandi dentro il sistema ereditavano l'ambiente dell'installer
(`DEBIAN_HAS_FRONTEND`, `DEBCONF_*`) e i pacchetti parlavano con il suo debconf,
dove le domande di GRUB non esistono (10 = domanda che non esiste). Ora
`in_target` usa `env -i`.

### 15 dicembre 2026: pacchetti vecchi e kernel vecchi

Dopo il salto 1.99.4 → 2.00.0 sul PC fisso restavano 67 pacchetti di Debian 13
(per difetto) e i kernel `6.12.118` e `6.12.121`. Ora:

- ogni ISO lascia nel sistema installato `/usr/share/ruscalinux/pacchetti.txt`,
  l'elenco dei pacchetti del sistema della ISO (hook chroot
  `9999-zzz-ruscalinux-pacchetti`);
- nella preparazione, tra i pacchetti che il disco ha e la ISO no, si scelgono
  i **kernel vecchi** (`linux-image-`, `linux-headers-`, `linux-modules-`,
  `linux-kbuild-` di una versione diversa da quella della ISO) e, se il sistema
  da aggiornare ha l'elenco, i **pacchetti di RuscaLinux** che la ISO non ha più.
  I pacchetti installati dall'utente non sono nell'elenco e restano. Il numero
  compare nella conferma finale;
- dopo GRUB e shim dalla ISO si tolgono con `dpkg --purge`, a giri: se un altro
  pacchetto ne dipende, dpkg rifiuta e il pacchetto resta (nel registro). I
  kernel vecchi solo se il kernel della ISO è sul disco.

Le installazioni fino alla 1.99.3 non hanno l'elenco: per loro si tolgono solo i
kernel vecchi. Conviene che l'elenco ci sia già nella 1.99.4, da cui si passerà
alla 2.99.0.

La 1.99.3 è stata pubblicata senza l'elenco: la ISO porta
`ruscalinux-pacchetti-1.99.3.txt` (da `ruscalinux-1.99.3-amd64.packages`, 3156
pacchetti), che lo script usa quando sul disco l'elenco manca e la versione è la
1.99.3. Le build di prova fatte prima di questo commit (per esempio le 1.99.4 e
2.00.0 del 14 dicembre) non hanno né l'uno né l'altro: lì si tolgono solo i kernel
vecchi.

### 16 dicembre 2026: i file passati da un pacchetto all'altro

PC fisso, dalla 1.99.4 alla Paperjet (prima pulizia di molti pacchetti di
Debian 13, non solo kernel): l'update finiva bene, ma al riavvio GDM non partiva
e restava lo schermo nero.

La causa: dopo la copia, il database di dpkg ha sia il pacchetto vecchio del
disco sia quello nuovo della ISO. Se un file è passato dal primo al secondo
(pacchetto rinominato o diviso), tutti e due dicono che è loro, e
`dpkg --purge` del vecchio lo cancella anche se ora serve al nuovo. Lo stesso
per i conffile e per i file scritti con `/lib` invece di `/usr/lib`. Verificato
con dpkg vero.

Ora, prima di togliere i pacchetti vecchi, `proteggi_condivisi` toglie dai loro
elenchi (`info/NOME.list` e i `Conffiles` dello status) i file che ha anche un
pacchetto che resta, confrontandoli con `/usr` unito. Dopo la pulizia,
`rimetti_condivisi` controlla quei file e, se ne manca qualcuno, lo rimette
dalla ISO (con un avviso: non dovrebbe succedere). Il registro dice quanti file
sono stati protetti.

Il test `test_old_packages_keep_shared_files` usa dpkg vero. Senza la correzione
mancano il file, il conffile e il file con `/lib`. Con la correzione restano, e
`dpkg -V` del pacchetto nuovo non segnala niente.

Un sistema rotto in questo modo si ripara con un update da una build più nuova:
rsync rimette i file che mancano.

### 16 dicembre 2026: le cartelle tolte dagli script dei pacchetti vecchi

Acer con NVIDIA, dalla 1.99.4 alla Paperjet con la protezione dei file condivisi:
322 pacchetti vecchi tolti, 743 percorsi protetti, «Warnings: none», NVIDIA
attivo, un solo kernel. `dpkg -V` dava 460 file mancanti invece di 459: in più
`/etc/apparmor.d/disable`, cartella vuota di `apparmor`.

Non l'ha tolta dpkg ma lo script di purge di un pacchetto vecchio: il pezzo che
`dh_apparmor` mette nel `postrm` (per esempio in evince) fa
`rmdir /etc/apparmor.d/disable` se la cartella è vuota, anche se è di apparmor.
Succede anche su Debian. Sul PC fisso non si era visto perché l'update di
riparazione l'aveva rimessa con la copia.

Ora, dopo la pulizia, `rimetti_cartelle` cerca le cartelle dei pacchetti che
restano che la ISO ha e che mancano sul disco, e le rimette dalla ISO (vuote,
con i loro permessi; rsync con `--files-from` non entra nelle cartelle). Il
registro le elenca. Test: `test_old_packages_folders_put_back`.

Il valore normale di `dpkg -V | grep -c missing` sulla Paperjet resta 459 (458
file della grafica di `desktop-base` e la deviazione di `os-release`).

### 16 dicembre 2026, sera: solo le cartelle sparite durante la pulizia

PC fisso con BIOS, dalla 1.99.3 alla 1.99.4 (1831-8840706): 7 pacchetti vecchi
tolti (il kernel `6.12.118`, `aisleriot`, `guile-3.0-libs`, `libgc1`), 239
percorsi protetti, Blender 4.3.2 installato, solo il kernel `6.12.122`,
`dpkg -V`: 459. Ma `rimetti_cartelle` aveva creato `/var/log/nvidia-mps`: è di un
pacchetto NVIDIA della ISO, e mancava perché la copia non porta `/var/log` (resta
quello del disco), non perché l'avesse tolta uno script.

Ora `rimetti_cartelle` rimette solo le cartelle che mancano dopo la pulizia e
c'erano prima (`cartelle-mancanti-prima`, preso subito prima dei `dpkg --purge`).
Le cartelle che mancavano già sono nei posti che la copia conserva apposta e
non si toccano. Il test `test_old_packages_folders_put_back` ha anche questo
caso.
