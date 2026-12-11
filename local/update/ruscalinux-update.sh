#!/bin/sh
# ===========================================================================
# RuscaLinux — «Update RuscaLinux», FASE 0 (PROVA): NON SCRIVE NIENTE SUL DISCO.
#
# Parte dalla voce «Update RuscaLinux» del menu di avvio della ISO: il
# preseed update.cfg (steps/30-custom.sh) lo lancia con partman/early_command,
# cioe' dentro l'installer, prima del partizionamento. Finisce SEMPRE con il
# riavvio: il partizionamento non compare mai.
#
# Cosa fa:
#   1. cerca sui dischi le installazioni di RuscaLinux (ext4, montate in sola
#      lettura e senza rileggere il journal: niente si scrive);
#   2. confronta versione e build con quelle della ISO (.disk/ruscalinux-build)
#      e lo dice; ne chiede una se ne trova piu' d'una;
#   3. chiede conferma, poi monta il sistema della ISO e lancia da li' rsync
#      con --dry-run verso il disco montato in sola lettura: conta i file che
#      un aggiornamento vero copierebbe e toglierebbe, rispettando l'elenco
#      delle cose da conservare (ruscalinux-update.keep);
#   4. mostra il risultato e riavvia.
#
# Serve a rispondere alle domande della fase 0 (docs/UPDATE.md): l'installer
# lascia fare domande e mostrare la barra a uno script del preseed? rsync del
# sistema della ISO funziona dentro l'installer?
#
# Gira con la shell dell'installer (busybox ash). Senza interfaccia scrive
# solo nel registro (Ctrl+Alt+F4) e aspetta 15 minuti prima di riavviare.
#
# Le funzioni senza effetti (versioni, build, decisione) si provano da sole:
#   RUSCALINUX_UPDATE_LIB=1 . local/update/ruscalinux-update.sh
# (tests/test_update.py).
# ===========================================================================

# Le variabili RUSCALINUX_* servono solo ai test (tests/test_update.py), che
# provano lo script intero con comandi finti al posto di mount, chroot e reboot.
CDROM=${RUSCALINUX_CDROM:-/cdrom}
WORK=${RUSCALINUX_WORK:-/tmp/ruscalinux-update}
CONFMODULE=${RUSCALINUX_CONFMODULE:-/usr/share/debconf/confmodule}
PARTITIONS=${RUSCALINUX_PARTITIONS:-/proc/partitions}
DEV=${RUSCALINUX_DEV:-/dev}
ATTESA=${RUSCALINUX_ATTESA:-900}  # senza interfaccia: secondi prima del riavvio
LOG=$WORK/registro
KEEP=$CDROM/ruscalinux-update.keep
TEMPLATES=$CDROM/ruscalinux-update.templates
Q=ruscalinux-update
UI=0
MONTATI=""
LOOP=""
ERRORE_MOUNT=""

# --- Funzioni senza effetti -------------------------------------------------

# osr_get FILE CHIAVE: il valore di una riga CHIAVE=valore di os-release,
# senza virgolette ("" se manca).
osr_get() {
    [ -f "$1" ] || return 0
    sed -n "s/^$2=//p" "$1" | head -n 1 | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//"
}

# ver_cmp A B: -1, 0 o 1, confrontando i numeri separati da punti
# (1.99.3 < 2.00.0 < 2.00.10 < 2.99.0). Un numero mancante vale 0.
ver_cmp() {
    awk -v a="$1" -v b="$2" 'BEGIN {
        na = split(a, x, "."); nb = split(b, y, ".")
        n = (na > nb) ? na : nb
        for (i = 1; i <= n; i++) {
            p = (i <= na) ? x[i] + 0 : 0
            q = (i <= nb) ? y[i] + 0 : 0
            if (p < q) { print -1; exit }
            if (p > q) { print 1; exit }
        }
        print 0
    }'
}

# build_key BUILD_ID: la parte che dice quando e' stata costruita
# (20261211.1950), "" se il BUILD_ID manca o non ha quella forma.
build_key() {
    printf '%s\n' "$1" | sed -n 's/^\([0-9]\{8\}\.[0-9]\{4\}\).*/\1/p'
}

# verdetto VER_ISO VAR_ISO BUILD_ISO VER_DISCO VAR_DISCO BUILD_DISCO
# Stampa una parola:
#   update   la ISO e' piu' nuova: si aggiorna
#   testing  la ISO e' piu' nuova ma e' una versione di prova (Paperjet) e il
#            disco ha la stabile: si aggiorna solo dopo una conferma in piu'
#   same     stessa versione e stessa build: non serve
#   older    la ISO e' piu' vecchia: si rifiuta
verdetto() {
    c=$(ver_cmp "$1" "$4")
    if [ "$c" = "1" ]; then
        if [ -n "$2" ] && [ -z "$5" ]; then
            echo testing
        else
            echo update
        fi
        return
    fi
    if [ "$c" = "-1" ]; then
        echo older
        return
    fi
    nk=$(build_key "$3")
    ok=$(build_key "$6")
    if [ -z "$nk" ] && [ -z "$ok" ]; then
        echo same
    elif [ -z "$ok" ]; then
        echo update          # il disco e' di prima del BUILD_ID
    elif [ -z "$nk" ]; then
        echo same
    else
        # stessa forma (AAAAMMGG.HHMM): basta confrontarli come numeri
        awk -v n="$nk" -v o="$ok" 'BEGIN {
            if (n + 0 > o + 0) print "update"; else if (n + 0 == o + 0) print "same"; else print "older"
        }'
    fi
}

# Il testo, in inglese come il resto dell'installer, che spiega il verdetto.
verdetto_testo() {
    case "$1" in
        update)  echo "This disc is newer: the installation can be updated." ;;
        testing) echo "This disc is a TEST version (Paperjet) and the disk has the stable RuscaLinux. It would be updated only after a further confirmation." ;;
        same)    echo "This disc has the same version and build as the installation: there is nothing to update." ;;
        older)   echo "This disc is OLDER than the installation. Going back to an older version is not possible." ;;
    esac
}

# nome_sistema FILE_OS_RELEASE: «RuscaLinux 2.00.0 Paperjet (build ...)».
nome_sistema() {
    nome=$(osr_get "$1" PRETTY_NAME)
    build=$(osr_get "$1" BUILD_ID)
    printf '%s' "${nome:-RuscaLinux $(osr_get "$1" VERSION_ID)}"
    [ -n "$build" ] && printf ' (build %s)' "$build"
    printf '\n'
}

# conta_rsync FILE CAMPO: un numero delle statistiche di rsync («Number of
# regular files transferred: 1,234»), senza separatori; "?" se manca.
conta_rsync() {
    n=$(sed -n "s/^$2: *\([0-9,.]*\).*/\1/p" "$1" | head -n 1 | tr -d ',.')
    echo "${n:-?}"
}

if [ -n "${RUSCALINUX_UPDATE_LIB:-}" ]; then
    return 0 2> /dev/null || exit 0
fi


# --- Registro, interfaccia, pulizia ------------------------------------------

mkdir -p "$WORK"
: >> "$LOG"

log() {
    echo "$*" >> "$LOG"
    logger -t ruscalinux-update -- "$*" 2> /dev/null || true
}

ui_init() {
    if [ -z "${DEBIAN_HAS_FRONTEND:-}" ] || [ ! -f "$CONFMODULE" ]; then
        log "nessuna interfaccia: DEBIAN_HAS_FRONTEND='${DEBIAN_HAS_FRONTEND:-}'"
        return
    fi
    . "$CONFMODULE"
    if ! debconf-loadtemplate "$Q" "$TEMPLATES" 2>> "$LOG"; then
        log "debconf-loadtemplate non riuscito"
        return
    fi
    UI=1
    db_settitle "$Q/title" || true
    log "interfaccia: debconf (DEBIAN_FRONTEND=${DEBIAN_FRONTEND:-?})"
}

# chiedi DOMANDA: la mostra e mette la risposta in RET.
chiedi() {
    RET=""
    [ "$UI" = 1 ] || return 1
    db_settitle "$Q/title" || true
    db_fset "$Q/$1" seen false
    db_input critical "$Q/$1" || log "db_input $1: codice $?"
    db_go || return 1
    db_get "$Q/$1"
    return 0
}

subst() {
    [ "$UI" = 1 ] && db_subst "$Q/$1" "$2" "$3"
}

avanzamento_inizio() {
    [ "$UI" = 1 ] && db_progress START 0 100 "$Q/progress-title"
}

passo() {                         # passo PERCENTUALE TESTO
    log "passo $1%: $2"
    if [ "$UI" = 1 ]; then
        db_subst "$Q/progress-info" STEP "$2"
        db_progress INFO "$Q/progress-info"
        db_progress SET "$1"
    fi
}

avanzamento_fine() {
    [ "$UI" = 1 ] && db_progress STOP
}

monta() {                         # monta OPZIONI... ORIGINE PUNTO
    for ultimo; do :; done
    if mount "$@" 2> "$WORK/errore-mount"; then
        MONTATI="$ultimo $MONTATI"
        return 0
    fi
    ERRORE_MOUNT=$(tail -n 1 "$WORK/errore-mount" 2> /dev/null)
    log "mount $*: ${ERRORE_MOUNT:-errore}"
    return 1
}

smonta_tutto() {
    for m in $MONTATI; do
        umount "$m" 2>> "$LOG" || umount -l "$m" 2>> "$LOG" || true
    done
    MONTATI=""
    if [ -n "${LOOP:-}" ]; then
        losetup -d "$LOOP" 2>> "$LOG" || true
        LOOP=""
    fi
}


# --- Il sistema della ISO: squashfs su un dispositivo loop -------------------
#
# Prima prova (12 dicembre 2026): nel momento del partizionamento l'installer
# non riusciva ad aprire live/filesystem.squashfs con «mount -o loop». Qui si
# prova in piu' modi e, se non riesce, si dice che cosa manca.

# Il modulo c'e' gia' (caricato o dentro il kernel)?
modulo_presente() {
    [ -d "/sys/module/$1" ] && return 0
    [ "$1" = squashfs ] && grep -qw squashfs /proc/filesystems 2> /dev/null && return 0
    return 1
}

# I moduli che mancano: modprobe; se non basta, dal pacchetto dell'installer
# (udeb) che sta sul disco della ISO, come fa l'installer stesso.
carica_moduli() {
    kernel=$(uname -r)
    for m in loop squashfs; do
        modulo_presente "$m" && continue
        modprobe "$m" 2>> "$LOG" && modulo_presente "$m" && { log "modulo $m: caricato"; continue; }
        udeb=$(find "$CDROM"/pool* -name "$m-modules-$kernel-di_*.udeb" 2> /dev/null | head -n 1)
        if [ -n "$udeb" ] && command -v udpkg > /dev/null; then
            log "modulo $m: installo $udeb"
            udpkg --unpack "$udeb" >> "$LOG" 2>&1 || true
            depmod -a > /dev/null 2>&1 || true
            modprobe "$m" 2>> "$LOG" || true
        fi
        modulo_presente "$m" && log "modulo $m: caricato" || log "modulo $m: MANCA"
    done
}

# Per il messaggio d'errore: che cosa c'e' e che cosa manca.
diagnosi() {
    kernel=$(uname -r)
    si_no() { if "$@" > /dev/null 2>&1; then printf yes; else printf no; fi; }
    printf 'kernel %s; ' "$kernel"
    printf 'squashfs: %s; ' "$(si_no modulo_presente squashfs)"
    printf 'loop: %s; ' "$(si_no modulo_presente loop)"
    printf '/dev/loop-control: %s; ' "$(si_no test -e /dev/loop-control)"
    printf 'squashfs.ko: %s; ' "$(si_no test -n "$(find /lib/modules/"$kernel" -name 'squashfs.ko*' 2> /dev/null | head -n 1)")"
    printf 'loop.ko: %s; ' "$(si_no test -n "$(find /lib/modules/"$kernel" -name 'loop.ko*' 2> /dev/null | head -n 1)")"
    printf 'udeb on the disc: %s; ' "$(si_no test -n "$(find "$CDROM"/pool* -name "squashfs-modules-$kernel-di_*.udeb" 2> /dev/null | head -n 1)")"
    printf 'losetup: %s; ' "$(si_no command -v losetup)"
    printf 'mount said: %s' "${ERRORE_MOUNT:-nothing}"
}

# apri_sistema FILE PUNTO
apri_sistema() {
    if [ ! -f "$1" ]; then
        ERRORE_MOUNT="file not found"
        return 1
    fi
    carica_moduli
    monta -t squashfs -o loop,ro "$1" "$2" && return 0
    # Un dispositivo loop a mano, se c'e' losetup.
    if command -v losetup > /dev/null; then
        LOOP=$(losetup -f 2>> "$LOG")
        if [ -n "$LOOP" ] && losetup -r "$LOOP" "$1" 2>> "$LOG"; then
            monta -t squashfs -o ro "$LOOP" "$2" && { log "aperto con $LOOP"; return 0; }
            losetup -d "$LOOP" 2>> "$LOG" || true
        fi
        LOOP=""
    fi
    return 1
}

fallito() {
    log "ERRORE: $1"
    avanzamento_fine
    subst failed ERROR "$1"
    chiedi failed || true
}

fine() {
    smonta_tutto
    log "fine: riavvio"
    if [ "$UI" != 1 ]; then
        log "senza interfaccia: riavvio fra $ATTESA secondi (registro: Ctrl+Alt+F4)"
        sleep "$ATTESA"
    fi
    reboot
}
trap fine EXIT


# --- 1. Le installazioni di RuscaLinux ----------------------------------------

cerca() {
    modprobe ext4 2> /dev/null || true
    TROVATE=""
    DISCHI=""
    mkdir -p "$WORK/disco"
    for dev in $(awk 'NR > 2 { print $4 }' "$PARTITIONS"); do
        case "$dev" in loop*|ram*|sr*|fd*|zram*) continue ;; esac
        # (fuori da /dev, cioe' nei test, valgono anche file normali)
        [ -b "$DEV/$dev" ] || { [ "$DEV" != /dev ] && [ -e "$DEV/$dev" ]; } || continue
        DISCHI="$DISCHI $dev"
        if mount -t ext4 -o ro,noload "$DEV/$dev" "$WORK/disco" 2> /dev/null; then
            osr="$WORK/disco/usr/lib/os-release"
            [ -f "$osr" ] || osr="$WORK/disco/etc/os-release"
            if [ "$(osr_get "$osr" ID)" = "ruscalinux" ]; then
                log "trovata: /dev/$dev — $(nome_sistema "$osr")"
                cp "$osr" "$WORK/os-release-$dev"
                TROVATE="$TROVATE $dev"
            fi
            umount "$WORK/disco" 2>> "$LOG" || umount -l "$WORK/disco"
        fi
    done
    log "partizioni guardate:$DISCHI"
}

# --- 3. La prova della copia ----------------------------------------------------

prova_copia() {                   # prova_copia PARTIZIONE
    part=$1
    SQ=$WORK/sistema
    mkdir -p "$SQ"

    passo 5 "Opening the system on this disc"
    if ! apri_sistema "$CDROM/live/filesystem.squashfs" "$SQ"; then
        fallito "cannot open $CDROM/live/filesystem.squashfs ($(diagnosi))"
        return 1
    fi
    [ -x "$SQ/usr/bin/rsync" ] || { fallito "rsync is missing from the system on this disc"; return 1; }
    [ -d "$SQ/mnt" ] && [ -d "$SQ/proc" ] && [ -d "$SQ/dev" ] && [ -d "$SQ/tmp" ] \
        || { fallito "the system on this disc has no /mnt, /proc, /dev or /tmp"; return 1; }

    passo 10 "Opening /dev/$part read-only"
    monta -t ext4 -o ro,noload "$DEV/$part" "$SQ/mnt" \
        || { fallito "cannot open /dev/$part read-only"; return 1; }
    monta -t proc proc "$SQ/proc" || true
    monta -o bind /dev "$SQ/dev" || true
    monta -t tmpfs tmpfs "$SQ/tmp" || { fallito "cannot prepare /tmp"; return 1; }
    cp "$KEEP" "$SQ/tmp/keep" || { fallito "cannot read $KEEP"; return 1; }

    # Controlli che serviranno all'aggiornamento vero: solo letti e scritti
    # nel registro e nel risultato.
    nuovo_k=$(ls "$SQ"/boot/vmlinuz-* 2> /dev/null | sed 's|.*/vmlinuz-||' | tr '\n' ' ' | sed 's/ $//')
    vecchio_k=$(ls "$SQ"/mnt/boot/vmlinuz-* 2> /dev/null | sed 's|.*/vmlinuz-||' | tr '\n' ' ' | sed 's/ $//')
    if [ -f "$SQ/mnt/etc/default/grub.d/90-ruscalinux-nvidia.cfg" ]; then
        driver="NVIDIA driver"
    else
        driver="free drivers"
    fi
    serve=$(cat "$CDROM/live/filesystem.size" 2> /dev/null || echo 0)
    libero=$(df -k "$SQ/mnt" 2> /dev/null | awk 'NR == 2 { print $4 }')
    libero=${libero:-0}
    spazio="free $((libero / 1024)) MB, the new system needs $((serve / 1048576)) MB"
    if [ "$((libero * 1024))" -lt "$serve" ]; then
        spazio="$spazio (NOT ENOUGH)"
    fi
    efi="BIOS"
    [ -d /sys/firmware/efi ] && efi="UEFI"
    log "kernel nuovo: $nuovo_k; kernel sul disco: $vecchio_k; $driver; $spazio; avvio $efi"

    passo 15 "Comparing the two systems (nothing is written)"
    chroot "$SQ" /usr/bin/rsync --version 2>> "$LOG" | head -n 1 >> "$LOG"
    chroot "$SQ" /usr/bin/rsync -aHAX --delete --dry-run --stats \
        --exclude-from=/tmp/keep / /mnt/ > "$WORK/rsync.out" 2>> "$LOG" &
    pid=$!
    p=15
    while kill -0 "$pid" 2> /dev/null; do
        sleep 2
        [ "$p" -lt 95 ] && p=$((p + 1))
        [ "$UI" = 1 ] && db_progress SET "$p"
    done
    wait "$pid"
    codice=$?
    log "rsync --dry-run: codice $codice"
    tail -n 20 "$WORK/rsync.out" >> "$LOG"
    if [ "$codice" -ne 0 ] && [ "$codice" -ne 24 ]; then
        fallito "rsync (dry run) ended with code $codice"
        return 1
    fi

    passo 100 "Done"
    avanzamento_fine
    COPIATI=$(conta_rsync "$WORK/rsync.out" "Number of regular files transferred")
    TOLTI=$(conta_rsync "$WORK/rsync.out" "Number of deleted files")
    CONTROLLI="kernel on this disc: ${nuovo_k:-?}; kernel on the disk: ${vecchio_k:-?}; $driver; $spazio; boot: $efi; rsync from this disc: OK"
    return 0
}


# --- Il programma -------------------------------------------------------------

log "Update RuscaLinux, fase 0 (prova): $(date 2> /dev/null)"
ui_init

ISO_INFO=$CDROM/.disk/ruscalinux-build
VER_ISO=$(osr_get "$ISO_INFO" VERSION_ID)
VAR_ISO=$(osr_get "$ISO_INFO" VARIANT_ID)
BUILD_ISO=$(osr_get "$ISO_INFO" BUILD_ID)
NUOVO=$(nome_sistema "$ISO_INFO")
log "questa ISO: $NUOVO"
if [ -z "$VER_ISO" ]; then
    fallito "this disc has no $ISO_INFO"
    exit 0
fi

cerca
set -- $TROVATE
if [ $# -eq 0 ]; then
    subst none DISKS "${DISCHI:- none}"
    chiedi none || true
    exit 0
fi

PART=$1
if [ $# -gt 1 ]; then
    scelte=""
    for dev in "$@"; do
        voce="/dev/$dev: $(nome_sistema "$WORK/os-release-$dev" | tr ',' ' ')"
        scelte="${scelte:+$scelte, }$voce"
    done
    subst choose CHOICES "$scelte"
    chiedi choose || exit 0
    PART=$(printf '%s\n' "$RET" | sed -n 's|^/dev/\([^:]*\):.*|\1|p')
    [ -n "$PART" ] || exit 0
fi

OSR=$WORK/os-release-$PART
VECCHIO=$(nome_sistema "$OSR")
V=$(verdetto "$VER_ISO" "$VAR_ISO" "$BUILD_ISO" \
    "$(osr_get "$OSR" VERSION_ID)" "$(osr_get "$OSR" VARIANT_ID)" "$(osr_get "$OSR" BUILD_ID)")
log "scelta /dev/$PART: $VECCHIO -> $NUOVO: $V"

for d in confirm refused result; do
    subst "$d" PART "/dev/$PART"
    subst "$d" OLD "$VECCHIO"
    subst "$d" NEW "$NUOVO"
    subst "$d" VERDICT "$(verdetto_testo "$V")"
done

case "$V" in
    same|older)
        chiedi refused || true
        exit 0
        ;;
esac

chiedi confirm || exit 0
if [ "$RET" != "true" ]; then
    log "l'utente non ha confermato"
    exit 0
fi

avanzamento_inizio
if prova_copia "$PART"; then
    log "risultato: copiati $COPIATI, tolti $TOLTI"
    subst result COPIED "$COPIATI"
    subst result DELETED "$TOLTI"
    subst result CHECKS "$CONTROLLI"
    chiedi result || true
fi
exit 0
