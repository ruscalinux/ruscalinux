#!/bin/bash
#
# Costruisce la ISO di RuscaLinux.
#
#   ./build.sh            costruisce tutto
#   ./build.sh --config   si ferma prima della build lunga (per controllare)
#   ./build.sh --clean    cancella il lavoro precedente e basta
#
# "set -e" ferma lo script appena un comando fallisce, invece di proseguire
# e produrre una ISO incompleta.
set -e

# Va sempre nella cartella dello script, anche se lo lanci da altrove.
cd "$(dirname "$0")"
RADICE=$PWD


# --- Opzioni ---------------------------------------------------------------

SOLO_CONFIG=no

if [ "$1" = "--clean" ]; then
    sudo rm -rf .work .gen
    echo "Cancellati .work e .gen"
    exit 0
fi

if [ "$1" = "--config" ]; then
    SOLO_CONFIG=si
fi

# Carica VERSION, CODENAME, SUITE, ARCH e le altre impostazioni.
. ./release.conf


# --- Nomi di questa build ----------------------------------------------------
#
#   NOME       come la vede chi la usa      RuscaLinux 2.00.0 Paperjet
#   BASE       nome dei file della build    ruscalinux-2.00.0-paperjet
#   ETICHETTA  etichetta del volume ISO     RuscaLinux 2.00.0 Paperjet amd64
#
# Senza CODENAME (la stabile) i nomi sono quelli di sempre: RuscaLinux
# 1.99.3, ruscalinux-1.99.3.
#
# Nel nome dei file la versione viene subito dopo "ruscalinux", come nella
# stabile, e il nome in codice dopo: le ISO si ordinano per versione e una
# Paperjet pubblicata un giorno avrebbe gia' il nome giusto. Il trattino, e
# non uno spazio, perche' uno spazio nel nome di un file complica comandi e
# indirizzi web.

CODENAME_ID=$(printf '%s' "$CODENAME" | tr 'A-Z' 'a-z')
NOME="RuscaLinux $VERSION${CODENAME:+ $CODENAME}"
BASE="ruscalinux-$VERSION${CODENAME_ID:+-$CODENAME_ID}"

# L'etichetta di un volume ISO 9660 ha al massimo 32 caratteri: se con
# l'architettura non ci sta, si toglie l'architettura.
ETICHETTA="$NOME $ARCH"
if [ ${#ETICHETTA} -gt 32 ]; then
    ETICHETTA="$NOME"
fi
if [ ${#ETICHETTA} -gt 32 ]; then
    echo "ERRORE: \"$ETICHETTA\" e' troppo lungo per l'etichetta della ISO (massimo 32 caratteri)."
    exit 1
fi

echo "$NOME — $SUITE/$ARCH"


# --- Identificativo della build ----------------------------------------------
#
# Fra una versione e l'altra le build di prova hanno lo stesso numero: le
# distingue BUILD_ID, in os-release e nella ISO (.disk/ruscalinux-build), per
# esempio 20261211.1950-3a72d8f. Data e ora dicono quale build e' piu'
# recente (le confronta l'aggiornamento dal menu di avvio, «Update
# RuscaLinux»), il commit con quale codice e' stata costruita; "-modificato"
# se c'erano modifiche non ancora in un commit.
#
# Dentro forky git non si usa: commit e modifiche li legge
# tools/ruscalinux-forky.sh sul PC e li passa in RUSCALINUX_COMMIT e
# RUSCALINUX_MODIFICATO. Sul PC (la stabile) li chiede build.sh a git.

if [ -z "${RUSCALINUX_COMMIT:-}" ] && command -v git > /dev/null \
        && git rev-parse --git-dir > /dev/null 2>&1; then
    RUSCALINUX_COMMIT=$(git rev-parse --short=7 HEAD 2> /dev/null || true)
    if [ -n "$(git status --porcelain --untracked-files=no 2> /dev/null)" ]; then
        RUSCALINUX_MODIFICATO=si
    fi
fi
# Data e ora in UTC, sempre: uguali sul PC e dentro forky (che non ha il
# fuso orario) e senza salti con l'ora legale. In Italia: +1 d'inverno, +2
# d'estate (20261211.1911 = 11 dicembre, 20:11).
BUILD_ID="$(date -u +%Y%m%d.%H%M)-${RUSCALINUX_COMMIT:-sconosciuto}"
if [ "${RUSCALINUX_MODIFICATO:-}" = "si" ]; then
    BUILD_ID="$BUILD_ID-modificato"
fi
echo "Build $BUILD_ID"



# --- 1. Controlli ----------------------------------------------------------

if ! command -v lb > /dev/null; then
    echo "ERRORE: manca live-build.  Installalo con:  sudo apt install live-build"
    exit 1
fi

# Servono a make-debs.sh per costruire i pacchetti di branding/ e apps/.
for comando in dpkg-deb python3; do
    if ! command -v "$comando" > /dev/null; then
        echo "ERRORE: manca $comando.  Installalo con:  sudo apt install $comando"
        exit 1
    fi
done

# Il banner dell'installer si ridisegna a ogni build con la versione di
# release.conf (branding/generators/ruscalinux-banner.py): serve Pillow.
if ! python3 -c "import PIL" 2> /dev/null; then
    echo "ERRORE: manca Pillow per Python.  Installalo con:  sudo apt install python3-pil"
    exit 1
fi

# Driver NVIDIA (steps/40-nvidia.sh, docs/NVIDIA.md): openssl crea la chiave
# di firma dei moduli, unsquashfs controlla che la chiave privata non sia
# finita nella ISO.
for coppia in openssl:openssl base64:coreutils unsquashfs:squashfs-tools; do
    comando=${coppia%%:*}
    pacchetto=${coppia#*:}
    if ! command -v "$comando" > /dev/null; then
        echo "ERRORE: manca $comando.  Installalo con:  sudo apt install $pacchetto"
        exit 1
    fi
done

# Chiave del repository NVIDIA, verificata con l'impronta registrata in git.
if [ ! -f local/nvidia/cuda-archive-keyring.gpg ] || [ ! -f local/nvidia/SHA256SUMS ]; then
    echo "ERRORE: manca la chiave del repository NVIDIA in local/nvidia/."
    echo "        Le istruzioni per scaricarla una volta sola sono in docs/NVIDIA.md."
    exit 1
fi
if ! ( cd local/nvidia && sha256sum --quiet -c SHA256SUMS ); then
    echo "ERRORE: la chiave in local/nvidia/ non corrisponde all'impronta registrata."
    exit 1
fi

# Chiave di firma dei moduli NVIDIA (Secure Boot). La chiave privata NON sta
# nel repository e NON finisce nella ISO: serve solo durante la build. Va
# conservata, con una copia di riserva: con una chiave nuova, chi ha gia'
# registrato la vecchia in Secure Boot dovrebbe registrarla di nuovo.
RUSCALINUX_MOK_DIR="${RUSCALINUX_MOK_DIR:-$HOME/.local/share/ruscalinux/mok}"
if [ ! -f "$RUSCALINUX_MOK_DIR/mok.key" ] || [ ! -f "$RUSCALINUX_MOK_DIR/mok.pub" ]; then
    echo "    Creo la chiave di firma dei moduli in $RUSCALINUX_MOK_DIR"
    mkdir -p "$RUSCALINUX_MOK_DIR"
    chmod 700 "$RUSCALINUX_MOK_DIR"
    openssl req -new -x509 -newkey rsa:2048 -nodes -days 36500 \
        -subj "/CN=RuscaLinux module signing key/" \
        -keyout "$RUSCALINUX_MOK_DIR/mok.key" \
        -outform DER -out "$RUSCALINUX_MOK_DIR/mok.pub" 2> /dev/null
    chmod 600 "$RUSCALINUX_MOK_DIR/mok.key"
    echo "    FAI UNA COPIA DI RISERVA di $RUSCALINUX_MOK_DIR: e' la chiave"
    echo "    che gli utenti registrano in Secure Boot."
fi
export RUSCALINUX_MOK_DIR

if [ "$(id -u)" = "0" ]; then
    echo "ERRORE: non lanciare questo script come root. Usa il tuo utente:"
    echo "        lo script chiama sudo da solo dove serve."
    exit 1
fi


# --- 2. Pacchetti .deb -----------------------------------------------------
#
# I .deb non stanno in git: sono prodotti da make-debs.sh a partire da
# branding/ e apps/. Li ricostruisce se la cartella non c'e', oppure se un
# file in branding/ o apps/, o release.conf, e' piu' recente dei pacchetti
# (le cartelle build-deb/ dei tool sono escluse: sono a loro volta
# risultati). release.conf conta perche' da li' viene la versione dei
# pacchetti di branding/ (BRANDING_VERSION): cambiata solo quella, nella
# ISO finirebbero i pacchetti con il numero vecchio.

echo
echo "==> Pacchetti"

# I motori sono compilati con le librerie di una Debian precisa:
# make-debs.sh scrive in local/extra_debs/.suite per quale. Se SUITE cambia
# (per esempio quando paperjet passa a una nuova Debian testing), i pacchetti
# si rifanno. Pacchetti di prima di questo controllo (senza .suite) valgono
# per la Debian di questo computer.
OSPITE=$( . /etc/os-release 2> /dev/null; echo "${VERSION_CODENAME:-}" )
PACCHETTI_PER=$(cat local/extra_debs/.suite 2> /dev/null || echo "$OSPITE")

if [ ! -d local/extra_debs ]; then
    ./make-debs.sh
elif [ "$PACCHETTI_PER" != "$SUITE" ]; then
    echo "    i pacchetti sono per Debian ${PACCHETTI_PER:-?}, RuscaLinux e' su $SUITE: li ricostruisco"
    ./make-debs.sh
elif [ -n "$(find branding apps release.conf -name build-deb -prune -o \
             -type f -newer local/extra_debs -print -quit)" ]; then
    echo "    branding/, apps/ o release.conf sono cambiati: ricostruisco i pacchetti"
    ./make-debs.sh
fi

# Motori: il make-deb.sh di ruscallama-engine, ruscawhisper-engine,
# ruscadiffusion-engine e ruscapiper-engine costruisce l'ultima release di
# llama.cpp, whisper.cpp, stable-diffusion.cpp e Piper (piper1-gpl).
# ruscavosk-engine no: Vosk, Kaldi e OpenFst sono a versioni fissate nel suo
# make-deb.sh. Se ne e' uscita una piu' nuova di quella gia'
# impacchettata, si ricostruisce anche se in apps/ non e' cambiato nulla
# (una volta sola: make-debs.sh rifa' tutti i motori). Senza rete il
# controllo si salta e restano i pacchetti che ci sono.
for coppia in ruscallama-engine:llama.cpp ruscawhisper-engine:whisper.cpp \
              ruscadiffusion-engine:stable-diffusion.cpp \
              ruscapiper-engine:piper1-gpl; do
    motore=${coppia%%:*}
    progetto=${coppia#*:}
    DEB=$(ls local/extra_debs/"$motore"-*.deb 2> /dev/null | head -n 1)
    ULTIMA=$(bash "apps/$motore/ultima-versione.sh" 2> /dev/null | cut -d ' ' -f 1 || true)
    if [ -n "$DEB" ] && [ -n "$ULTIMA" ] && \
       ! dpkg-deb -f "$DEB" Description | grep -qF "$progetto $ULTIMA,"; then
        echo "    $progetto $ULTIMA e' piu' recente del motore impacchettato: ricostruisco i pacchetti"
        ./make-debs.sh
        break
    fi
done

# Controlla che ci siano davvero. Una ISO senza una utility si costruisce
# lo stesso, e te ne accorgeresti solo dopo l'avvio.
#
# Si guarda il nome del pacchetto scritto DENTRO il .deb, non il nome del
# file: i tool producono <nome>-ruscalinux_<versione>_all.deb.
for cartella in apps/*/; do
    atteso=$(basename "$cartella")
    trovato=""
    for deb in local/extra_debs/*.deb; do
        [ -f "$deb" ] || continue
        if [ "$(dpkg-deb -f "$deb" Package)" = "$atteso" ]; then
            trovato="$deb"
            break
        fi
    done
    if [ -z "$trovato" ]; then
        echo "ERRORE: manca il pacchetto $atteso."
        echo "        Rilancia ./make-debs.sh e leggi cosa dice."
        exit 1
    fi
    echo "    $atteso $(dpkg-deb -f "$trovato" Version)"
done


# --- 3. Scrive la versione negli script ------------------------------------
#
# Gli script in steps/ contengono @VERSION@ al posto del numero. Qui vengono
# copiati in .gen/ con il numero vero. Cosi' la versione e' scritta in un
# posto solo: release.conf. Allo stesso modo @NOME@, @BASE@ ed @ETICHETTA@
# (i nomi qui sopra), @BUILD_ID@ (l'identificativo della build), @CODENAME@ e @CODENAME_ID@ (Paperjet, paperjet; vuoti nella stabile) e
# @SUITE@, la Debian di partenza, e @DI_SUITE@, da dove viene l'installer
# (DI_SUITE in release.conf; vuoto = SUITE).

echo
echo "==> Versione $VERSION${CODENAME:+ $CODENAME}"

DI_SUITE=${DI_SUITE:-$SUITE}

rm -rf .gen
mkdir .gen

for file in steps/*.sh; do
    sed -e "s|@VERSION@|$VERSION|g" \
        -e "s|@NOME@|$NOME|g" \
        -e "s|@BASE@|$BASE|g" \
        -e "s|@ETICHETTA@|$ETICHETTA|g" \
        -e "s|@CODENAME@|$CODENAME|g" \
        -e "s|@CODENAME_ID@|$CODENAME_ID|g" \
        -e "s|@NVIDIA_PIN@|$NVIDIA_PIN|g" \
        -e "s|@NVIDIA_CUDA@|${NVIDIA_CUDA:-si}|g" \
        -e "s|@NVIDIA_REPO@|$NVIDIA_REPO|g" \
        -e "s|@SUITE@|$SUITE|g" \
        -e "s|@DI_SUITE@|$DI_SUITE|g" \
        -e "s|@ARCH@|$ARCH|g" \
        -e "s|@MIRROR@|$MIRROR|g" \
        -e "s|@BUILD_ID@|$BUILD_ID|g" \
        "$file" > ".gen/$(basename "$file")"
done

# Banner dell'installer grafico, con la versione e il nome in codice:
# .gen/banner.png. Lo usa steps/30-custom.sh.
python3 branding/generators/ruscalinux-banner.py "$VERSION${CODENAME:+ $CODENAME}" .gen/banner.png


# --- 4. Prepara la configurazione di live-build ----------------------------

echo
echo "==> Configurazione"

sudo rm -rf .work

sh .gen/10-config.sh
sh .gen/20-packages.sh
sh .gen/30-custom.sh
sh .gen/40-nvidia.sh

# Elenco dei file che gli includes mettono nel sistema, per l'hook
# 9989-ruscalinux-diversions (steps/30-custom.sh): quelli che appartengono a
# un pacchetto Debian vengono registrati con dpkg-divert. Si scrive qui,
# dopo tutti i passi, perche' anche 40-nvidia.sh aggiunge includes.
INCLUDES=.work/config/includes.chroot_after_packages
mkdir -p "$INCLUDES/usr/share/ruscalinux"
( cd "$INCLUDES" && find . \( -type f -o -type l \) | sed 's|^\.||' | sort ) \
    > "$INCLUDES/usr/share/ruscalinux/includes.list"

if [ "$SOLO_CONFIG" = "si" ]; then
    echo
    echo "Fermato prima della build (--config)."
    echo "ATTENZIONE: .work/config/hooks/normal/0500-nvidia-driver.hook.chroot"
    echo "            contiene la chiave privata di firma: ./build.sh --clean"
    echo "            la cancella insieme al resto."
    exit 0
fi

# L'hook del driver contiene la chiave privata di firma dei moduli (in
# base64). Nella ISO non entra, ma resterebbe in .work/ dopo la build, o nel
# chroot se la build si ferma a meta'. Si cancella comunque finisca la build.
pulisci_chiave() {
    sudo find "$RADICE/.work" -name '0500-nvidia-driver.hook.chroot' -delete 2> /dev/null || true
    sudo rm -f "$RADICE/.work/chroot/var/lib/dkms/mok.key"
}
trap pulisci_chiave EXIT


# --- 5. Costruisce la ISO --------------------------------------------------

echo
echo "==> Costruzione della ISO (ci vuole parecchio)"

cd .work
sudo lb build
cd ..

# live-build aggiunge da solo "-amd64.hybrid" al nome che gli abbiamo dato.
# La ISO resta ibrida (si scrive tale e quale su una chiavetta), ma nel nome
# ".hybrid" non serve a chi scarica: si toglie.
ISO="$BASE-$ARCH.iso"
ISO_LB="$BASE-$ARCH.hybrid.iso"
ELENCO="$BASE-$ARCH.packages"       # lo scrive live-build accanto alla ISO
NOTE="RELEASE-NOTES-${BASE#ruscalinux-}.md"

if [ ! -f ".work/$ISO_LB" ]; then
    echo "ERRORE: la ISO non e' stata prodotta. Guarda i messaggi qui sopra."
    exit 1
fi
mv -f ".work/$ISO_LB" ".work/$ISO"

# La chiave privata di firma dei moduli NVIDIA non deve essere nella ISO.
# L'hook la cancella; qui si controlla.
if sudo unsquashfs -l .work/binary/live/filesystem.squashfs \
        | grep -E 'mok\.key|nvidia-driver\.hook' > /dev/null; then
    echo "ERRORE: nella ISO c'e' la chiave privata di firma. ISO eliminata."
    rm -f ".work/$ISO"
    exit 1
fi
echo "    Controllo chiave privata: assente dalla ISO"

# L'installer funziona solo se nella ISO ci sono i moduli (udeb) del suo
# kernel. Se Debian ha pubblicato un kernel nuovo e l'installer scelto in
# DI_SUITE e' rimasto a quello vecchio, l'installer si ferma con "Non e' stato
# trovato alcun modulo del kernel". Meglio scoprirlo qui che dalla chiavetta.
# La versione si legge dall'intestazione del kernel (bzImage: all'offset
# 0x20E c'e' dove trovare la stringa della versione, a partire da 0x200).
# 15 dicembre 2026: una ISO Paperjet con l'installer a 7.3.8 e i moduli a
# 7.3.9 e' uscita dalla build: il controllo, quando non riusciva a leggere il
# kernel (con «sudo cat», che a fine build puo' richiedere di nuovo la
# password), scriveva solo un avviso e andava avanti. Ora il file si legge
# senza sudo (e' leggibile da tutti), con «file» come seconda strada, e se il
# controllo non si puo' fare la build si ferma.
leggi_kernel_di() {
    cat "$1" 2> /dev/null | python3 -c '
import struct, sys
k = sys.stdin.buffer.read()
if len(k) > 0x210 and k[0x202:0x206] == b"HdrS":
    i = struct.unpack_from("<H", k, 0x20E)[0] + 0x200
    print(k[i:k.index(b"\0", i)].split(b" ")[0].decode())
' 2> /dev/null && return 0
    file -b "$1" 2> /dev/null | sed -n 's/.*, version \([^ ]*\) .*/\1/p'
}
KERNEL_DI=$(leggi_kernel_di .work/binary/install/vmlinuz)
[ -n "$KERNEL_DI" ] || KERNEL_DI=$(sudo cat .work/binary/install/vmlinuz > .work/vmlinuz-di 2> /dev/null \
    && leggi_kernel_di .work/vmlinuz-di; rm -f .work/vmlinuz-di)
MODULI_DI=$(find .work/binary/pool-udeb -name '*-di_*.udeb' ! -name 'kernel-image-*' 2> /dev/null \
    | sed 's|.*/||; s|-di_.*||' | grep -o '[0-9][0-9.]*+deb[0-9]*-[a-z0-9]*$' | sort -u | tr '\n' ' ' | sed 's/ $//')
if [ -z "$KERNEL_DI" ] || [ ! -d .work/binary/pool-udeb ]; then
    echo
    echo "ERRORE: non riesco a controllare l'installer (kernel: ${KERNEL_DI:-?};"
    echo "  moduli: ${MODULI_DI:-?}). Senza il controllo la ISO potrebbe fermarsi con"
    echo "  \"Non e' stato trovato alcun modulo del kernel\"."
    echo "  Per costruirla lo stesso: RUSCALINUX_SENZA_CONTROLLO_INSTALLER=1 ./build.sh"
    [ "${RUSCALINUX_SENZA_CONTROLLO_INSTALLER:-}" = 1 ] || exit 1
elif find .work/binary/pool-udeb -name "*-$KERNEL_DI-di_*.udeb" ! -name 'kernel-image-*' 2> /dev/null | grep -q .; then
    echo "    Controllo installer: kernel $KERNEL_DI, moduli presenti"
else
    echo
    echo "ERRORE: l'installer ha il kernel $KERNEL_DI, ma nella ISO i moduli sono"
    echo "  per: ${MODULI_DI:-nessun kernel}. La parte live funziona; l'installer e"
    echo "  Update RuscaLinux si fermerebbero con"
    echo "  \"Non e' stato trovato alcun modulo del kernel\"."
    echo "  Di solito e' un giorno di passaggio fra due kernel in Debian (l'installer"
    echo "  giornaliero arriva dopo l'archivio): riprova domani. Se continua, guarda"
    echo "  DI_SUITE in release.conf."
    rm -f ".work/$ISO"
    echo "  La ISO e' stata tolta, perche' non si installerebbe."
    exit 1
fi

# Testo dell'installer (local/installer/S61ruscalinux-dpi): lo script deve
# essere nell'initrd grafico, e S62Xorg di Debian deve ancora contenere la
# riga "Xorg $DPMS", in cui lo script aggiunge -dpi. Se Debian la cambia,
# l'installer funziona lo stesso ma con il testo piccolo: lo si dice, senza
# fermarsi.
INITRD_GTK=$(sudo find .work/binary/install -path '*gtk*' -name 'initrd.gz' 2> /dev/null | head -n 1)
if [ -z "$INITRD_GTK" ]; then
    echo "    ATTENZIONE: initrd dell'installer grafico non trovato: testo non verificato"
else
    ESITO=$(sudo cat "$INITRD_GTK" | python3 -c '
import gzip, re, sys
dati = gzip.decompress(sys.stdin.buffer.read())
file, tipo, i = {}, {}, 0
while True:
    i = dati.find(b"070701", i)          # inizio del prossimo elemento cpio
    if i < 0:
        break
    h = dati[i:i + 110]
    modo = int(h[14:22], 16)
    dim, nome_len = int(h[54:62], 16), int(h[94:102], 16)
    nome = dati[i + 110:i + 110 + nome_len - 1].decode(errors="replace")
    inizio = (i + 110 + nome_len + 3) & ~3
    file[nome] = dati[inizio:inizio + dim]  # gli archivi aggiunti dopo vincono
    tipo[nome] = modo & 0o170000
    i = (inizio + dim + 3) & ~3
def trova(nome):                        # usr/lib (merged-usr) o lib
    for p in ("usr/lib/", "lib/"):
        if p + nome in file:
            return file[p + nome]
    return None
s61 = trova("debian-installer.d/S61ruscalinux-dpi")
s62 = (trova("debian-installer.d/S62Xorg") or b"").decode(errors="replace")
# merged-usr (trixie): lib deve essere un collegamento. Se diventa una
# cartella mentre i file dell installer stanno in usr/lib, non parte nulla.
if tipo.get("lib") == 0o040000 and \
   any(n.startswith("usr/lib/debian-installer") for n in file):
    print("ERRORE: nell initrd c e una cartella lib/ accanto a usr/lib: l installer non parte")
elif not s61:
    print("manca S61ruscalinux-dpi nell initrd")
elif "Xorg $DPMS" not in s62:
    print("in S62Xorg di Debian manca la riga Xorg $DPMS dove aggiungere -dpi")
else:
    print("ok")
' 2>&1 || echo "initrd illeggibile")
    case "$ESITO" in ERRORE*)
        echo "    $ESITO"
        exit 1 ;;
    esac
    if [ "$ESITO" = ok ]; then
        echo "    Testo dell'installer: script presente, Xorg ricevera' -dpi"
    else
        echo "    ATTENZIONE: testo dell'installer non ingrandito ($ESITO)."
        echo "                Vedi local/installer/S61ruscalinux-dpi."
    fi
fi

cd .work
sha256sum "$ISO" > SHA256SUMS
cd ..

PESO=$(du -h ".work/$ISO" | cut -f 1)
SHA=$(cut -d ' ' -f 1 .work/SHA256SUMS)


# --- 6. Documenti del rilascio ---------------------------------------------
#
# RELEASE-NOTES.md e i due file in dist/ contengono @VERSION@, @SHA256@ e
# simili al posto dei valori veri. Qui vengono riempiti con quelli di questa
# ISO. Serve a non ricopiare a mano un checksum di 64 caratteri: se lo sbagli,
# la verifica fallisce a chiunque scarichi e non se ne accorge nessuno.
#
# Il numero di pacchetti lo conta live-build, nel file .packages che scrive
# accanto alla ISO: e' l'unico modo di averlo giusto.

PACCHETTI=$(wc -l < ".work/$ELENCO" 2> /dev/null || echo "?")

# Versione del driver NVIDIA davvero installato nella ISO (senza epoca e
# revisione Debian): finisce nelle note di rilascio, cosi' chi legge un
# bollettino di sicurezza NVIDIA sa se lo riguarda.
NVIDIA=$(awk '{ p = $1; sub(/:.*/, "", p) } p == "nvidia-driver" { print $2; exit }' \
             ".work/$ELENCO" 2> /dev/null \
         | sed -e 's/^[0-9]*://' -e 's/-[^-]*$//')
if [ -z "$NVIDIA" ]; then
    echo "ATTENZIONE: versione del driver NVIDIA non trovata nel file .packages"
    NVIDIA="?"
fi
OGGI=$(date +%Y-%m-%d)

# Kernel e GNOME. La stabile li scrive in release.conf; Paperjet, su Debian
# testing, li lascia vuoti perche' cambiano da una build all'altra: si
# leggono dal file .packages (linux-image-amd64 6.17.8-1 -> "6.17",
# gnome-shell 49.2-1 -> "GNOME 49").
versione_di() {                   # versione_di  PACCHETTO
    awk -v nome="$1" '{ p = $1; sub(/:.*/, "", p) } p == nome { print $2; exit }' \
        ".work/$ELENCO" 2> /dev/null | sed -e 's/^[0-9]*://'
}
if [ -z "$KERNEL" ]; then
    KERNEL=$(versione_di "linux-image-$ARCH" | cut -d . -f 1,2)
    KERNEL=${KERNEL:-?}
fi
if [ -z "$DESKTOP" ]; then
    GNOME=$(versione_di gnome-shell | cut -d . -f 1)
    DESKTOP="GNOME ${GNOME:-?}"
fi

riempi() {                        # riempi  MODELLO  DESTINAZIONE
    sed -e "s|@VERSION@|$VERSION|g" \
        -e "s|@NOME@|$NOME|g" \
        -e "s|@BASE@|$BASE|g" \
        -e "s|@CODENAME@|$CODENAME|g" \
        -e "s|@CODENAME_ID@|$CODENAME_ID|g" \
        -e "s|@SUITE@|$SUITE|g" \
        -e "s|@ARCH@|$ARCH|g" \
        -e "s|@KERNEL@|$KERNEL|g" \
        -e "s|@DESKTOP@|$DESKTOP|g" \
        -e "s|@ISO@|$ISO|g" \
        -e "s|@SHA256@|$SHA|g" \
        -e "s|@SIZE@|$PESO|g" \
        -e "s|@PACCHETTI@|$PACCHETTI|g" \
        -e "s|@NVIDIA@|$NVIDIA|g" \
        -e "s|@DATE@|$OGGI|g" \
        "$1" > "$2"
}

riempi RELEASE-NOTES.md "$NOTE"
riempi dist/README.md   .work/README.md
riempi dist/INSTALL.md  .work/INSTALL.md


echo
echo "Fatto: $NOME (build $BUILD_ID)"
echo "  file       .work/$ISO"
echo "  peso       $PESO"
echo "  sha256     $SHA"
echo "  pacchetti  $PACCHETTI"
echo "  nvidia     $NVIDIA  (ramo $NVIDIA_PIN: controlla che sia la versione provata)"
echo
echo "Da caricare su SourceForge, tutti in .work/ :"
echo "  $ISO"
echo "  SHA256SUMS"
echo "  $ELENCO"
echo "  README.md   INSTALL.md"
echo
echo "Per la release GitHub:  $NOTE"
echo
echo "Adesso:  ./test.sh    provala in QEMU"
echo "         poi pubblica a mano — la lista dei passi e' in COME-FUNZIONA.md"
