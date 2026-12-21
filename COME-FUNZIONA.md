# Come funziona questo repository

Manuale per chi mantiene RuscaLinux. Il [README](README.md) è la vetrina per
chi arriva da fuori; qui c'è tutto il resto.

Tre script, in ordine di utilizzo. Nessuno di essi decide *cosa* c'è dentro la
ISO: quello lo decidono i tre file in `steps/`.

| | |
|---|---|
| `release.conf` | Le impostazioni. **L'unico file dove è scritta la versione.** |
| `make-debs.sh` | Costruisce i pacchetti `.deb` da `branding/` e `apps/`. |
| `build.sh` | Costruisce la ISO. |
| `test.sh` | La avvia in QEMU per provarla. |

## Fare una nuova versione

```sh
vi release.conf     # VERSION="2.0"
./build.sh
./test.sh
```

Il driver NVIDIA segue il ramo scritto in `NVIDIA_PIN` (`"620"`): ogni
build prende l'ultima versione del ramo. Alla fine `build.sh` stampa la
versione installata (riga `nvidia`): prima di pubblicare controlla che sia
quella provata su hardware vero. La stessa versione finisce da sola nelle
note di rilascio e nei documenti per chi scarica (`@NVIDIA@`).

Poi si pubblica a mano: vedi più sotto.

Il numero di versione si scrive una volta sola. Da `release.conf`, con il
nome in codice, finisce nel nome della ISO, nell'etichetta del volume, in
`/etc/os-release`, in `/etc/issue`, nel titolo dell'installer e nella sua
immagine: sono i diciassette punti dove prima andava scritto a mano.

## La stabile e Paperjet

RuscaLinux ha due linee, ognuna nel suo ramo git:

| | Ramo | Debian | Versioni | Nome |
|---|---|---|---|---|
| **la stabile**, quella che si pubblica | `paperplane` | stable | X.99.y (1.99.3) | nessuno: «RuscaLinux 1.99.3» |
| **Paperjet**, l'aeroplanino supersonico: la testing, un progetto di lavoro | `paperjet` | testing | (X+1).00.y (2.00.0, 2.00.1 …) | «RuscaLinux 2.00.0 Paperjet» |

- Il numero in mezzo dice la linea: **00** è la testing, **99** la stabile.
  Paperjet cambia solo l'ultimo numero (2.00.0, 2.00.1, 2.00.2 …).
- Paperjet **non si pubblica**: serve a preparare la prossima stabile.
- Ogni ramo ha il suo `release.conf`: `VERSION`, `CODENAME` e `SUITE`
  sono diversi, e le applicazioni di `apps/` hanno la versione del loro ramo.
- Il lavoro nuovo va su `paperjet`. Su `paperplane` vanno solo correzioni; una
  correzione che serve a tutte e due si applica su un ramo e si porta
  sull'altro con `git cherry-pick`.
- Le due linee si tengono in due cartelle dello stesso repository, con i
  nomi dei rami: `~/ruscalinux-paperjet` (dove sta `.git`) e
  `~/ruscalinux-paperplane`:

  ```sh
  cd ~/ruscalinux-paperjet                          # ramo paperjet
  git worktree add ~/ruscalinux-paperplane paperplane
  ```

- Solo Paperjet ha un nome in codice. Compare accanto alla versione
  («RuscaLinux 2.00.0 Paperjet») in `/etc/os-release` (con `VARIANT` e
  `VARIANT_ID`), in `/etc/issue`, nell'installer, nel banner e in GRUB, e nel
  nome della ISO: `ruscalinux-2.00.0-paperjet-amd64.iso`. La stabile ha
  `CODENAME` vuoto: nomi e file sono quelli di sempre
  (`ruscalinux-1.99.3-amd64.iso`).
- **Ogni linea si costruisce sulla sua Debian.** I motori (i pacchetti
  `_amd64`) si compilano con le librerie del computer: `make-debs.sh` si
  ferma se il computer non è la Debian di `SUITE`. Paperjet si costruisce
  quindi su un Debian testing (una macchina virtuale va benissimo).
  `local/extra_debs/.suite` dice per quale Debian sono i pacchetti pronti.
- Su Debian testing kernel e GNOME cambiano spesso: con `KERNEL` e
  `DESKTOP` vuoti, `build.sh` li legge dalla ISO costruita.
- Quando Paperjet arriva alla (X+1).99.0 diventa la nuova stabile, con
  `CODENAME` vuoto: il ramo `paperplane` riparte da `paperjet`, e `paperjet` passa
  alla (X+2).00.0 sulla Debian testing successiva.

## Il driver NVIDIA

La ISO contiene anche il driver dal repository ufficiale NVIDIA, ma si avvia
e si installa con i driver liberi. Il driver NVIDIA si sceglie nel menu di
avvio, con le voci “… with NVIDIA driver”. Se ne occupa
`steps/40-nvidia.sh`, che gira dopo gli altri tre passi.

Prima della prima build serve la chiave del repository NVIDIA in
`local/nvidia/`, e c'è una chiave di firma da conservare con cura: tutto è
spiegato in [`docs/NVIDIA.md`](docs/NVIDIA.md).

## Cosa serve sulla macchina

```sh
sudo apt install live-build python3 python3-pil openssl squashfs-tools qemu-system-x86 qemu-utils ovmf
```

`openssl` e `squashfs-tools` servono al driver NVIDIA: il primo crea la
chiave di firma dei moduli, il secondo controlla che non finisca nella ISO.

`python3` serve agli script dei tool per controllare traduzioni e sorgenti.
`python3-pil` (Pillow) serve a ridisegnare il banner dell'installer con la
versione di `release.conf`, a ogni build
(`branding/generators/ruscalinux-banner.py`). Il disegno senza versione,
`local/banner-base.png`, si rifà solo quando cambia, con
`ruscalinux-banner.py --base` (serve anche `librsvg2-bin`).
La rete non serve più per preparare i pacchetti: si costruisce tutto qui.

## Cosa fa build.sh, in ordine

1. Controlla che ci siano `live-build`, `dpkg-deb` e `python3`, e che tu non
   sia root.
2. Lancia `make-debs.sh` se manca `local/extra_debs/` o se qualcosa in
   `branding/` o `apps/` è più recente dei pacchetti.
3. Verifica che ci sia un pacchetto per ogni utility di `apps/`.
4. Copia `steps/*.sh` in `.gen/` sostituendo `@VERSION@` col numero vero, e
   disegna in `.gen/banner.png` il banner dell'installer con la versione.
5. Esegue i tre step, che preparano `.work/`.
6. Lancia `lb build` e calcola lo sha256 della ISO.

7. Riempie i documenti del rilascio col nome del file, il peso, lo sha256 e il
   numero di pacchetti veri: `RELEASE-NOTES-<versione>.md` (Paperjet: `RELEASE-NOTES-<versione>-paperjet.md`) dal modello
   `RELEASE-NOTES.md`, e `README.md` e `INSTALL.md` dai modelli in `dist/`.

`./build.sh --config` si ferma dopo il punto 5: utile per controllare la
configurazione senza aspettare la build lunga.
`./build.sh --clean` cancella `.work` e `.gen` e basta.

## Le cartelle

| | |
|---|---|
| `steps/` | **I tre script che determinano la ISO.** Sono i tuoi. |
| `branding/` | Sorgenti: logo, icone, sfondi, caratteri, generatori HTML. |
| `apps/` | Le applicazioni di RuscaLinux, una cartella ciascuna. |
| `local/` | File che live-build usa direttamente (splash, logo). |
| `.work/` | Dove lavora live-build. Si rigenera, non sta in git. |
| `.gen/` | Gli script di `steps/` col numero di versione dentro. |

## Gli sfondi

Gli sfondi stanno già pronti in `branding/backgrounds/ruscalinux-backgrounds.tar.xz`:
la build non li ridisegna. In Paperjet (2.xx.y) il modello di tutti gli sfondi
nuovi è l'atelier, `branding/generators/ruscalinux-wallpaper-atelier.html`: si
apre nel browser per comporre e provare. Ogni sfondo è una coppia chiaro/scuro
con la stessa composizione; i due di oggi sono **Incanto di Ametista** (tema
«magico», il predefinito) e **Binari Neurali** (`DISTRO` nella pagina; il tema
«aeroplanini», Volo Neurale, resta nell'atelier ma non è più nella
distribuzione). Per rifarli, senza browser e senza rete:

```bash
cd ~/ruscalinux-paperjet/branding/generators
npm install canvas                       # una volta; node_modules non va nel commit
node ruscalinux-wallpaper-atelier-export.js /tmp/ruscalinux-backgrounds
cd /tmp && tar --owner=root --group=root -cJf \
    ~/ruscalinux-paperjet/branding/backgrounds/ruscalinux-backgrounds.tar.xz ruscalinux-backgrounds
```

Sono i soli sfondi di Paperjet. `make-backgrounds-deb.sh` mette ogni
coppia in Impostazioni → Aspetto come una voce sola, che cambia con lo stile
chiaro o scuro; lo sfondo predefinito è la coppia «magico» (collegamenti
`ruscalinux-wallpaper-light.png` e `-dark.png`, fatti da `steps/30-custom.sh`).

## Aggiungere un'applicazione

Crea `apps/<nome>/` con dentro uno script `make-deb.sh` che:

- si lancia dalla sua cartella, senza argomenti;
- ha la versione scritta dentro di sé, uguale a `VERSION` di `release.conf`;
- scrive un solo `.deb` in `build-deb/` (per esempio
  `<nome>-ruscalinux_1.99.3_all.deb`);
- produce un pacchetto Debian che si chiama `<nome>`, come la cartella.

Nient'altro. `make-debs.sh` scorre `apps/*/` e costruisce quello che trova;
`build.sh` pretende poi un pacchetto con quel nome e si ferma se manca.
Nessuno script nomina le applicazioni, quindi aggiungerne una non richiede
di modificare niente.

Se la versione di un tool non coincide con quella di RuscaLinux,
`make-debs.sh` costruisce lo stesso ma lo segnala alla fine. Quando qualcosa
fallisce mostra le ultime righe; il resto è in `local/make-debs.log`.

## Pubblicare

Tutto a mano. Sono quattro passi, un paio di volte l'anno.

**1. SourceForge** — <https://sourceforge.net/projects/ruscalinux/files/>
Crea la cartella con il numero di versione e caricaci dentro i cinque file che
`build.sh` ha lasciato in `.work/`:

- la ISO
- `SHA256SUMS`
- `ruscalinux-<versione>-amd64.packages` (l'elenco dei pacchetti installati)
- `README.md` e `INSTALL.md` (le istruzioni per chi scarica)

Poi imposta la ISO come download predefinito per Linux.

**2. Git** — il tag va sul ramo della stabile, `paperplane`:

```sh
cd ~/ruscalinux-paperplane
git tag -a v1.99.3 -m "RuscaLinux 1.99.3"
git push origin paperplane v1.99.3
```

**3. GitHub** — <https://github.com/ruscalinux/ruscalinux/releases/new>
Tag `v1.99.3`, titolo `RuscaLinux 1.99.3`, e nel testo incolla il contenuto di
`RELEASE-NOTES-1.99.3.md`. Allega `SHA256SUMS`, non la ISO: quella sta su
SourceForge.

**4. Sito** — aggiorna versione, nome del file e sha256 nella pagina download.

Il checksum **copialo**, non riscriverlo: sta in `RELEASE-NOTES-1.99.3.md` ed è
lungo 64 caratteri. Se lo sbagli, la verifica fallisce a chiunque scarichi e
non ricevi alcun segnale — te lo dice solo qualcuno che scrive per lamentarsi.

### Se pubblichi Paperjet

Paperjet è un progetto di lavoro e normalmente non si pubblica. Se un giorno
lo fai, i quattro passi sono gli stessi, con queste differenze, perché chi
scarica RuscaLinux deve continuare a trovare la stabile:

- **SourceForge**: la cartella si chiama come la versione (`2.00.1`), ma la
  ISO **non** va impostata come download predefinito.
- **Git**: il tag va sul ramo `paperjet`, non su `paperplane`. Basta il
  numero: le versioni con `00` sono solo di Paperjet, quelle con `99` solo
  della stabile, e non si scontrano mai.

  ```sh
  cd ~/ruscalinux-paperjet
  git tag -a v2.00.1 -m "RuscaLinux 2.00.1 Paperjet"
  git push origin paperjet v2.00.1
  ```

- **GitHub**: titolo `RuscaLinux 2.00.1 Paperjet`, testo da
  `RELEASE-NOTES-2.00.1-paperjet.md`, e spunta **Set as a pre-release**.
  Senza la spunta GitHub mostrerebbe la 2.00.1 come ultima versione, perché
  ha un numero più alto della stabile 1.99.y.
- **Sito**: una sezione a parte, che dica chiaramente che è la testing. La
  pagina download della stabile non cambia.

Prima della prima pubblicazione va decisa una cosa: gli aggiornamenti. Una
Paperjet installata resta su Debian testing, che senza aggiornamenti invecchia
in fretta e perde le correzioni di sicurezza. O la si presenta solo come
versione di prova, o le si lasciano gli aggiornamenti accesi.

Quando la stabile passerà a 2.99.0 avrà di nuovo il numero più alto, e il
problema della spunta su GitHub sparirà da solo.

## I documenti per chi scarica

`dist/README.md` e `dist/INSTALL.md` sono i due file pubblicati su SourceForge
accanto alla ISO. Sono **modelli**: al posto della versione, del nome del file,
del checksum e del numero di pacchetti contengono `@VERSION@`, `@ISO@`,
`@SHA256@`, `@PACCHETTI@` e `@NVIDIA@`, che `build.sh` sostituisce con i valori veri.

Erano ventitré punti da correggere a mano a ogni rilascio, in due lingue. Ora
si modificano solo quando cambia il *contenuto* — un'applicazione aggiunta,
una sezione riscritta — mai per un cambio di versione.

Il numero di pacchetti non è scritto da nessuna parte: lo conta `build.sh` dal
file `.packages` che live-build produce insieme alla ISO.

## Le novità di ogni versione

Prima di lanciare `build.sh`, apri `RELEASE-NOTES.md` e riscrivi la sezione
**Highlights**. È l'unica parte scritta a mano: versione, nome del file, peso,
checksum e data li mette `build.sh`, quindi le note non possono mai
contraddire la ISO che hai davvero costruito.
