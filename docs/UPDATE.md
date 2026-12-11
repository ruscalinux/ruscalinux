# «Update RuscaLinux»: aggiornare dalla ISO nuova

Obiettivo: passare a una versione nuova di RuscaLinux **senza reinstallare** e
senza perdere niente (utenti, password, Firefox, Thunderbird, impostazioni), con
la sola ISO nuova: nessun repository, nessun server. Nel menu di avvio della ISO,
accanto a «Start installer», c'è la voce **«Update RuscaLinux»**.

Il progetto completo (che cosa si copia, che cosa si conserva, i passi finali,
NVIDIA e Secure Boot) è nella proposta `PROPOSTA-UPDATE-DAL-MENU-DI-AVVIO` del
progetto. Questa pagina dice com'è fatto adesso e come si prova.

## Stato: fase 0, una prova che non scrive niente

La voce si chiama **«Update RuscaLinux (test)»** e per ora **non aggiorna**:

1. cerca sui dischi le installazioni di RuscaLinux;
2. confronta versione e build con quelle della ISO e lo dice;
3. chiede conferma;
4. simula la copia: monta il sistema della ISO e lancia `rsync --dry-run` verso il
   disco, che conta i file da copiare e da togliere senza toccarli;
5. mostra il risultato e riavvia.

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

Dopo la prima prova lo script apre il sistema della ISO in più modi: carica i
moduli `loop` e `squashfs` (con `modprobe` e, se non basta, dal pacchetto
dell'installer sulla ISO, `udpkg`), prova `mount -o loop` e poi un dispositivo
loop con `losetup`. Se non riesce, il messaggio d'errore dice che cosa c'è e
che cosa manca (moduli, `/dev/loop-control`, `losetup`, l'ultimo errore di
`mount`).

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
   nuova e scegli **Update RuscaLinux (test)**.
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

## Le fasi dopo

1. **Fase 1**: la copia vera, in una VM, con `ruscalinux-postinstall.sh` diviso
   in funzioni (l'aggiornamento non deve mai cancellare l'utente) e i passi
   finali (pacchetti «solo live», repository spenti, driver NVIDIA,
   initramfs, GRUB).
2. **Fase 2**: prova completa sui computer di prova, con Firefox e Thunderbird
   configurati, con driver liberi e NVIDIA, UEFI e BIOS; poi sulla stabile
   (1.99.3 → 1.99.4).
