#!/bin/sh
# ===========================================================================
# RuscaLinux — «Update RuscaLinux»: aggiornare dalla ISO nuova senza perdere
# niente.
#
# Una voce nel menu di avvio della ISO (hook 9020, steps/30-custom.sh),
# «Update RuscaLinux». Il preseed update.cfg (steps/30-custom.sh) lancia questo
# script con partman/early_command, cioe' dentro l'installer, prima del
# partizionamento. Finisce SEMPRE con il riavvio: il partizionamento non
# compare mai.
#
# Cosa fa:
#   1. cerca sui dischi le installazioni di RuscaLinux (ext4, montate in sola
#      lettura e senza rileggere il journal);
#   2. confronta versione e build con quelle della ISO (.disk/ruscalinux-build)
#      e lo dice; ne chiede una se ne trova piu' d'una; chiede conferma;
#   3. controlla l'alimentatore;
#   4. prepara, senza scrivere niente: monta il sistema della ISO e lancia da
#      li' rsync con --dry-run verso il disco in sola lettura (file da copiare,
#      spazio), calcola la regola dei pacchetti (si tolgono solo i file dei
#      programmi che non ci sono piu') e i pacchetti da prendere dalla ISO;
#   5. chiede la conferma finale, con un riepilogo;
#   6. aggiorna (aggiorna_davvero, piu' sotto) e riavvia.
#
# Fino al 14 dicembre 2026 c'erano una voce «(test)», che si fermava al
# punto 4 e mostrava il risultato, e il salvataggio degli elenchi su una
# chiavetta: dopo due aggiornamenti riusciti non servono piu'. Gli elenchi
# restano nel registro (/var/log/ruscalinux-update.log sul disco).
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

# --- La regola dei pacchetti ---------------------------------------------------
#
# Che cosa togliere del sistema vecchio. «rsync --delete» toglierebbe TUTTO
# cio' che sul disco c'e' e nella ISO no, anche i file creati
# dall'installazione e dall'uso (prima prova, 11 dicembre 2026: 845 file),
# diversi da un computer all'altro. La regola dei pacchetti fa come Debian
# quando aggiorna: si tolgono solo i file che appartenevano a un pacchetto
# del sistema vecchio e che nessun pacchetto del sistema nuovo ha; mai i
# file di configurazione (conffiles), mai le cartelle, mai un file che non
# e' di nessun pacchetto. Gli elenchi sono quelli di dpkg
# (/var/lib/dpkg/info/*.list e *.conffiles).

# I percorsi di /bin, /sbin, /lib... sono gli stessi di /usr/bin, /usr/sbin,
# /usr/lib... (/usr unito): si scrivono tutti nello stesso modo, altrimenti
# un file spostato fra un pacchetto e l'altro sembrerebbe da togliere.
normalizza_percorsi() {
    sed -e 's|^/bin/|/usr/bin/|' -e 's|^/sbin/|/usr/sbin/|' -e 's|^/lib/|/usr/lib/|' \
        -e 's|^/lib32/|/usr/lib32/|' -e 's|^/lib64/|/usr/lib64/|' -e 's|^/libx32/|/usr/libx32/|'
}

# file_pacchetti RADICE [NOMI]: i file dei pacchetti installati in RADICE;
# con NOMI (un file, un nome per riga) solo quelli dei pacchetti elencati.
file_pacchetti() {
    if [ -z "${2:-}" ]; then
        cat "$1"/var/lib/dpkg/info/*.list 2> /dev/null | normalizza_percorsi | sort -u
        return
    fi
    for f in "$1"/var/lib/dpkg/info/*.list; do
        [ -f "$f" ] || continue
        nome=${f##*/}
        nome=${nome%.list}
        nome=${nome%%:*}
        grep -qxF "$nome" "$2" && cat "$f"
    done | normalizza_percorsi | sort -u
}

# pacchetti_installati RADICE: i nomi (senza architettura) dei pacchetti
# installati, da var/lib/dpkg/status.
pacchetti_installati() {
    awk '
        /^Package: / { p = $2 }
        /^Status: / { s = $0 }
        /^$/ { if (p != "" && s ~ / installed$/) print p; p = ""; s = "" }
        END { if (p != "" && s ~ / installed$/) print p }
    ' "$1/var/lib/dpkg/status" 2> /dev/null | sort -u
}

# nomi_pool CDROM: i nomi dei pacchetti .deb che la ISO ha in pool/ (quelli
# che l'installer installa alla fine, come GRUB e shim).
nomi_pool() {
    find "$1"/pool -name '*.deb' 2> /dev/null | sed -e 's|.*/||' -e 's|_.*||' | sort -u
}

# in_tutti_e_due A B: le righe di A che ci sono anche in B.
in_tutti_e_due() {
    awk -v b="$2" 'BEGIN { while ((getline r < b) > 0) s[r] = 1 } ($0 in s)' "$1"
}

# elenco_breve FILE [N]: «grub-common, shim-signed, ... (+12)».
elenco_breve() {
    n=$(righe "$1")
    head -n "${2:-8}" "$1" | awk '{ printf "%s%s", (NR > 1 ? ", " : ""), $0 }'
    [ "$n" -gt "${2:-8}" ] && printf ' (+%s)' "$((n - ${2:-8}))"
    printf '\n'
}

# conffiles RADICE: i file di configurazione dei pacchetti.
conffiles() {
    cat "$1"/var/lib/dpkg/info/*.conffiles 2> /dev/null | normalizza_percorsi | sort -u
}

# da_togliere VECCHI NUOVI CONFFILES DISCO: i file (o collegamenti) dei
# pacchetti vecchi che nessun pacchetto nuovo ha, che non sono conffiles e
# che sul DISCO ci sono davvero (non cartelle).
da_togliere() {
    awk -v nuovi="$2" -v conf="$3" '
        BEGIN {
            while ((getline r < nuovi) > 0) n[r] = 1
            while ((getline r < conf) > 0) c[r] = 1
        }
        !($0 in n) && !($0 in c)
    ' "$1" | while IFS= read -r p; do
        if [ -L "$4$p" ] || { [ -f "$4$p" ] && [ ! -d "$4$p" ]; }; then
            printf '%s\n' "$p"
        fi
    done
}

# cancellati_rsync FILE: i file che «rsync --itemize-changes --delete»
# toglierebbe (righe «*deleting»), con «/» davanti; non le cartelle.
cancellati_rsync() {
    sed -n 's/^\*deleting  *//p' "$1" | grep -v '/$' | sed 's|^|/|' | sort -u
}

# solo_in A B: le righe di A che B non ha.
solo_in() {
    awk -v b="$2" 'BEGIN { while ((getline r < b) > 0) s[r] = 1 } !($0 in s)' "$1"
}

# raggruppa FILE [N]: le cartelle con piu' righe, «/var/cache/ 300; /etc/ 12».
raggruppa() {
    awk -F/ '{ k = (NF > 3) ? "/" $2 "/" $3 "/" : "/" $2 "/"; c[k]++ }
             END { for (k in c) print c[k], k }' "$1" \
        | sort -rn | head -n "${2:-8}" | awk '{ printf "%s%s %s", (NR > 1 ? "; " : ""), $2, $1 }'
}

# righe FILE: quante righe (0 se il file non c'e').
righe() {
    if [ -f "$1" ]; then wc -l < "$1" | tr -d ' '; else echo 0; fi
}


# stanze_pacchetti STATUS NOMI: le voci (stanze) di dpkg/status dei pacchetti
# elencati in NOMI. Servono per rimettere nell'elenco di dpkg i pacchetti che
# ha solo il disco e che restano, dopo che la copia ha sostituito lo status.
stanze_pacchetti() {
    awk -v nomi="$2" '
        BEGIN { while ((getline r < nomi) > 0) n[r] = 1 }
        /^Package: / { tieni = ($2 in n) }
        /^$/ { if (tieni) print ""; tieni = 0; next }
        tieni { print }
        END { }
    ' "$1"
}

# vecchi_da_togliere RESTANO ELENCO_VECCHIO KERNEL_NUOVI: tra i pacchetti
# che il disco ha e la ISO no (RESTANO), quelli da togliere:
#   * i kernel vecchi (linux-image-, linux-headers-, linux-modules-,
#     linux-kbuild- con un numero di versione), tranne quelli dei kernel della
#     ISO (KERNEL_NUOVI, separati da spazi);
#   * i pacchetti che erano di RuscaLinux (ELENCO_VECCHIO, il pacchetti.txt
#     del sistema da aggiornare; manca fino alla 1.99.3).
# Quelli installati dall'utente non sono nell'elenco: restano.
vecchi_da_togliere() {
    {
        grep -E '^linux-(image|headers|modules|kbuild)-[0-9]' "$1" 2> /dev/null \
            | while IFS= read -r p; do
                tieni=0
                for k in $3; do
                    # 7.3.8+deb14-amd64 -> 7.3.8+deb14: anche -common e kbuild
                    case "$p" in *"${k%-*}"*) tieni=1 ;; esac
                done
                [ "$tieni" = 0 ] && printf '%s\n' "$p"
            done
        [ -s "$2" ] && in_tutti_e_due "$1" "$2" \
            | grep -v -E '^linux-(image|headers|modules|kbuild)-[0-9]'
    } | sort -u
}

# deb_dalla_pool CDROM NOME: il .deb di NOME in pool/ (il piu' recente, se ce
# n'e' piu' d'uno), con il percorso dentro la ISO.
deb_dalla_pool() {
    find "$1"/pool -name "$2_*.deb" 2> /dev/null | sort | tail -n 1
}

# alimentatore_ok: falso solo se c'e' una batteria e il computer va a
# batteria. Se c'e' una voce dell'alimentatore (Mains, USB) si guarda quella;
# se non c'e' (nell'installer puo' mancare il modulo «ac») si guarda lo stato
# della batteria: «Charging», «Full» o «Not charging» vogliono dire
# alimentatore collegato. I computer fissi non hanno batteria.
# Scrive in $ALIMENTAZIONE quello che ha letto, per il registro e la schermata.
alimentatore_ok() {
    ps=${RUSCALINUX_SYS:-/sys}/class/power_supply
    batteria=0
    rete=""
    carica=0
    ALIMENTAZIONE=""
    for d in "$ps"/*; do
        [ -d "$d" ] || continue
        tipo=$(cat "$d/type" 2> /dev/null)
        case "$tipo" in
            Battery)
                batteria=1
                stato=$(cat "$d/status" 2> /dev/null)
                ALIMENTAZIONE="$ALIMENTAZIONE ${d##*/}=$stato"
                case "$stato" in Charging|Full|"Not charging") carica=1 ;; esac
                ;;
            Mains|USB|USB_C|USB_PD)
                acceso=$(cat "$d/online" 2> /dev/null)
                ALIMENTAZIONE="$ALIMENTAZIONE ${d##*/}=online:${acceso:-?}"
                case "$acceso" in
                    1) rete=1 ;;
                    0) [ "$rete" = 1 ] || rete=0 ;;
                esac
                ;;
        esac
    done
    ALIMENTAZIONE=${ALIMENTAZIONE# }
    [ -n "$ALIMENTAZIONE" ] || ALIMENTAZIONE="no battery"
    [ "$batteria" = 0 ] && return 0
    [ "$rete" = 1 ] && return 0
    [ "$rete" = 0 ] && return 1
    [ "$carica" = 1 ]
}


# togli_file RADICE ELENCO: cancella i file dell'ELENCO sotto RADICE, ma
# solo se nessuna cartella del percorso e' un collegamento. 14 dicembre
# 2026, 1.99.3 -> 2.00.0: cartelle come /usr/share/X11/xkb sono diventate
# collegamenti (a ../xkeyboard-config-2); il vecchio file
# /usr/share/X11/xkb/symbols/us, passando dal collegamento, sarebbe stato
# quello NUOVO di xkeyboard-config-2.
togli_file() {
    base=$(readlink -f "$1")
    TOLTI=0
    SALTATI=0
    while IFS= read -r f; do
        case "$f" in /*) ;; *) continue ;; esac
        cartella=${f%/*}
        if [ "$(readlink -f "$1$cartella" 2> /dev/null)" != "$base$cartella" ]; then
            SALTATI=$((SALTATI + 1))
            continue
        fi
        if [ -L "$1$f" ] || [ -f "$1$f" ]; then
            rm -f "$1$f" && TOLTI=$((TOLTI + 1))
        fi
    done < "$2"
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
    case "$1" in
        squashfs|vfat) grep -qw "$1" "${RUSCALINUX_FILESYSTEMS:-/proc/filesystems}" 2> /dev/null && return 0 ;;
    esac
    return 1
}

# carica_modulo MODULO PACCHETTO: modprobe; se non basta, dal pacchetto
# dell'installer (udeb, per esempio squashfs-modules) che sta sul disco
# della ISO, come fa l'installer stesso. Si scrive solo nella memoria.
carica_modulo() {
    kernel=$(uname -r)
    modulo_presente "$1" && return 0
    modprobe "$1" 2>> "$LOG" && modulo_presente "$1" && { log "modulo $1: caricato"; return 0; }
    udeb=$(find "$CDROM"/pool* -name "$2-$kernel-di_*.udeb" 2> /dev/null | head -n 1)
    if [ -n "$udeb" ] && command -v udpkg > /dev/null; then
        log "modulo $1: installo $udeb"
        udpkg --unpack "$udeb" >> "$LOG" 2>&1 || true
        depmod -a > /dev/null 2>&1 || true
        modprobe "$1" 2>> "$LOG" || true
    fi
    if modulo_presente "$1"; then
        log "modulo $1: caricato"
        return 0
    fi
    log "modulo $1: MANCA"
    return 1
}

carica_moduli() {
    carica_modulo loop loop-modules
    carica_modulo squashfs squashfs-modules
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

# registro_sul_disco: il registro va anche sul disco aggiornato (o
# aggiornato a meta'): quello in /tmp si perde al riavvio.
registro_sul_disco() {
    [ -n "${R:-}" ] && [ -d "$R/var" ] || return 0
    mkdir -p "$R/var/log"
    { echo "=== $(date -u 2> /dev/null): $VECCHIO -> $NUOVO"; cat "$LOG"; } >> "$R/var/log/ruscalinux-update.log"
    if [ -n "${B:-}" ] && [ -d "$R$B" ]; then
        cp "$WORK/rsync-vero.out" "$R$B/rsync.txt" 2> /dev/null
        cp "$WORK/rsync-vero.err" "$R$B/rsync-errori.txt" 2> /dev/null
    fi
    sync
}

# errori_rsync: le prime righe d'errore di rsync, su una riga, per la schermata.
errori_rsync() {
    e=$(grep -v '^rsync error: some files' "$WORK/rsync-vero.err" 2> /dev/null \
        | head -n 4 | tr '\n' ' ' | cut -c1-600)
    printf '%s\n' "${e:-none}"
}

fallito() {
    log "ERRORE: $1"
    avanzamento_fine
    if [ "${SCRITTO:-0}" = 1 ]; then
        # La copia era cominciata: il disco e' cambiato, e la schermata lo dice.
        registro_sul_disco
        subst failed-real ERROR "$1"
        subst failed-real DETAILS "$(errori_rsync)"
        chiedi failed-real || true
        return 0
    fi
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

# --- 3. La preparazione: confronto senza scrivere niente ------------------------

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
    libero=$(df -k "$SQ/mnt" 2> /dev/null | awk 'NR == 2 { print $4 }')
    libero=${libero:-0}
    efi="BIOS"
    [ -d /sys/firmware/efi ] && efi="UEFI"
    log "kernel nuovo: $nuovo_k; kernel sul disco: $vecchio_k; $driver; libero $((libero / 1024)) MB; avvio $efi"

    passo 15 "Comparing the two systems (nothing is written yet)"
    chroot "$SQ" /usr/bin/rsync --version 2>> "$LOG" | head -n 1 >> "$LOG"
    chroot "$SQ" /usr/bin/rsync -aHAX --force --delete --dry-run --stats --itemize-changes \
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

    # Lo spazio: quanto copierebbe rsync (i file sostituiti si liberano man
    # mano), con 512 MB di margine. live/filesystem.size nella ISO non c'e'.
    byte=$(conta_rsync "$WORK/rsync.out" "Total transferred file size")
    case "$byte" in ''|*[!0-9]*) byte=0 ;; esac
    serve=$((byte / 1048576))
    SERVE=$serve
    spazio="free $((libero / 1024)) MB, the update copies $serve MB"
    if [ "$((libero / 1024))" -lt "$((serve + 512))" ]; then
        spazio="$spazio (NOT ENOUGH)"
    fi
    SPAZIO=$spazio

    passo 97 "Checking which files belong to programs"
    # I pacchetti. Quelli che il disco ha e il sistema della ISO no non sono
    # «programmi tolti»: GRUB, shim ed efibootmgr li mette l'installer alla
    # fine dell'installazione, prendendoli da /cdrom/pool (terza prova, 12
    # dicembre 2026: senza questa distinzione la regola avrebbe tolto tutto
    # GRUB). Se il .deb e' nella ISO si reinstallano da li', nella versione
    # nuova; se no (un .deb messo a mano) restano come sono.
    pacchetti_installati "$SQ/mnt" > "$WORK/pk-disco"
    pacchetti_installati "$SQ" > "$WORK/pk-iso"
    nomi_pool "$CDROM" > "$WORK/pk-pool"
    in_tutti_e_due "$WORK/pk-disco" "$WORK/pk-iso" > "$WORK/pk-comuni"
    solo_in "$WORK/pk-disco" "$WORK/pk-iso" > "$WORK/pk-solo-disco"
    in_tutti_e_due "$WORK/pk-solo-disco" "$WORK/pk-pool" > "$WORK/pk-dalla-iso"
    solo_in "$WORK/pk-solo-disco" "$WORK/pk-pool" > "$WORK/pk-restano"
    solo_in "$WORK/pk-iso" "$WORK/pk-disco" > "$WORK/pk-nuovi"
    # I pacchetti vecchi da togliere dopo la copia: i kernel vecchi e, con
    # l'elenco del sistema da aggiornare (dalla 1.99.4), i pacchetti di
    # RuscaLinux che la ISO non ha piu'. 15 dicembre 2026, 1.99.4 -> 2.00.0:
    # restavano due kernel 6.12 e i pacchetti di Debian 13.
    # Le versioni pubblicate prima dell'elenco (1.99.3) lo hanno nella ISO:
    # $CDROM/ruscalinux-pacchetti-<versione>.txt.
    ver_disco=$(osr_get "$SQ/mnt/usr/lib/os-release" VERSION_ID)
    [ -n "$ver_disco" ] || ver_disco=$(osr_get "$SQ/mnt/etc/os-release" VERSION_ID)
    if [ -s "$SQ/mnt/usr/share/ruscalinux/pacchetti.txt" ]; then
        sort -u "$SQ/mnt/usr/share/ruscalinux/pacchetti.txt" > "$WORK/pk-elenco-vecchio"
        log "elenco dei pacchetti: dal disco"
    elif [ -n "$ver_disco" ] && [ -s "$CDROM/ruscalinux-pacchetti-$ver_disco.txt" ]; then
        sed '/^$/d' "$CDROM/ruscalinux-pacchetti-$ver_disco.txt" | sort -u > "$WORK/pk-elenco-vecchio"
        log "elenco dei pacchetti: dalla ISO, della $ver_disco"
    else
        : > "$WORK/pk-elenco-vecchio"
        log "nessun elenco dei pacchetti per la ${ver_disco:-?}: si tolgono solo i kernel vecchi"
    fi
    vecchi_da_togliere "$WORK/pk-restano" "$WORK/pk-elenco-vecchio" "$nuovo_k" > "$WORK/pk-vecchi"
    log "pacchetti: $(righe "$WORK/pk-disco") sul disco, $(righe "$WORK/pk-iso") nella ISO, $(righe "$WORK/pk-comuni") in comune"
    log "solo sul disco, dalla ISO (pool): $(elenco_breve "$WORK/pk-dalla-iso" 40)"
    log "solo sul disco, restano: $(elenco_breve "$WORK/pk-restano" 40)"
    log "nuovi nella ISO: $(elenco_breve "$WORK/pk-nuovi" 40)"
    log "vecchi da togliere: $(elenco_breve "$WORK/pk-vecchi" 40)"
    # La regola: solo i file dei pacchetti che ci sono prima e dopo.
    file_pacchetti "$SQ/mnt" "$WORK/pk-comuni" > "$WORK/pacchetti-vecchi"
    file_pacchetti "$SQ" > "$WORK/pacchetti-nuovi"
    conffiles "$SQ/mnt" > "$WORK/conffiles-vecchi"
    da_togliere "$WORK/pacchetti-vecchi" "$WORK/pacchetti-nuovi" "$WORK/conffiles-vecchi" \
        "$SQ/mnt" > "$WORK/da-togliere-pacchetti"
    cancellati_rsync "$WORK/rsync.out" > "$WORK/da-togliere-rsync"
    solo_in "$WORK/da-togliere-rsync" "$WORK/da-togliere-pacchetti" > "$WORK/tenuti-non-pacchetti"
    log "pacchetti: $(righe "$WORK/pacchetti-vecchi") file prima, $(righe "$WORK/pacchetti-nuovi") dopo"
    log "regola dei pacchetti: $(righe "$WORK/da-togliere-pacchetti") da togliere ($(raggruppa "$WORK/da-togliere-pacchetti"))"
    log "rsync --delete in piu': $(righe "$WORK/tenuti-non-pacchetti") ($(raggruppa "$WORK/tenuti-non-pacchetti" 20))"

    passo 100 "Done"
    avanzamento_fine
    COPIATI=$(conta_rsync "$WORK/rsync.out" "Number of regular files transferred")
    TOLTI=$(conta_rsync "$WORK/rsync.out" "Number of deleted files")
    TOLTI_PACCHETTI=$(righe "$WORK/da-togliere-pacchetti")
    TENUTI=$(righe "$WORK/tenuti-non-pacchetti")
    GRUPPI_TENUTI=$(raggruppa "$WORK/tenuti-non-pacchetti")
    GRUPPI_PACCHETTI=$(raggruppa "$WORK/da-togliere-pacchetti" 5)
    N_DALLA_ISO=$(righe "$WORK/pk-dalla-iso")
    DALLA_ISO=$(elenco_breve "$WORK/pk-dalla-iso")
    N_RESTANO=$(righe "$WORK/pk-restano")
    RESTANO=$(elenco_breve "$WORK/pk-restano")
    N_NUOVI=$(righe "$WORK/pk-nuovi")
    N_VECCHI=$(righe "$WORK/pk-vecchi")
    N_KERNEL_VECCHI=$(grep -c '^linux-image-[0-9]' "$WORK/pk-vecchi" 2> /dev/null)
    N_KERNEL_VECCHI=${N_KERNEL_VECCHI:-0}
    NUOVO_K=$nuovo_k
    CONTROLLI="kernel on this disc: ${nuovo_k:-?}; kernel on the disk: ${vecchio_k:-?}; $driver; $spazio; boot: $efi; rsync from this disc: OK"
    return 0
}


# --- 4. L'aggiornamento ---------------------------------------------------------
#
# Solo dopo la prova (prova_copia: tutti gli elenchi sono gia' pronti in
# $WORK) e una seconda conferma. Ordine:
#   1. il disco in scrittura; una copia di /etc, dello status di dpkg e degli
#      elenchi in /var/backups/ruscalinux-update-<data>/;
#   2. la copia: rsync SENZA --delete, con l'elenco di cio' che si conserva;
#   3. la regola dei pacchetti: via i file dei programmi che non ci sono piu';
#   4. i pacchetti che ha solo il disco e la ISO no: le loro voci tornano
#      nello status di dpkg (la copia lo ha sostituito);
#   5. via i pacchetti «solo live» (live/filesystem.packages-remove), come fa
#      l'installer;
#   6. GRUB, shim, efibootmgr... dalla ISO (/cdrom/pool), come l'installer;
#   7. locale-gen, ldconfig, ruscalinux-postinstall.sh --update (initramfs,
#      update-grub, apt spento, UEFI, driver);
#   8. il registro in /var/log/ruscalinux-update.log.

# in_target COMANDO...: dentro il sistema aggiornato.
# in_target: un comando dentro il sistema aggiornato, con un ambiente PULITO
# (env -i). Lo script gira sotto il debconf dell'installer: con le sue
# variabili (DEBIAN_HAS_FRONTEND, DEBCONF_*) gli script dei pacchetti
# parlerebbero con il debconf dell'installer, che non ha le loro domande.
# 14 dicembre 2026: il postinst di grub-efi-amd64 usciva con il codice 10
# (debconf: domanda che non esiste) e il pacchetto restava «iF».
in_target() {
    chroot "$R" /usr/bin/env -i DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 \
        HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@" >> "$LOG" 2>&1
}

avviso() {
    log "AVVISO: $1"
    AVVISI="${AVVISI:+$AVVISI; }$1"
}

# proteggi_condivisi: prima di togliere i pacchetti vecchi (pk-vecchi-ora),
# toglie dai loro elenchi di dpkg (info/NOME.list e i Conffiles dello status)
# i file che ha anche un pacchetto che resta. Dopo la copia, il database ha
# il pacchetto vecchio del disco e quello nuovo della ISO, e tutti e due
# dicono che il file e' loro: «dpkg --purge» del vecchio lo cancellerebbe.
# 16 dicembre 2026, PC fisso dalla 1.99.4 alla Paperjet: dopo la pulizia di
# molti pacchetti di Debian 13 mancavano dei file del sistema nuovo e GDM
# non partiva (schermo nero).
# I percorsi si confrontano con /usr unito (/lib/x e /usr/lib/x sono lo
# stesso file). In $WORK/file-condivisi i percorsi tolti dagli elenchi.
proteggi_condivisi() {
    : > "$WORK/file-condivisi"
    # Tutti i pacchetti dello status, anche quelli non configurati del tutto.
    awk '/^Package: / { print $2 }' "$R/var/lib/dpkg/status" | sort -u > "$WORK/pk-ora"
    solo_in "$WORK/pk-ora" "$WORK/pk-vecchi-ora" > "$WORK/pk-che-restano"
    file_pacchetti "$R" "$WORK/pk-che-restano" > "$WORK/file-che-restano"
    while IFS= read -r nome; do
        for f in "$R/var/lib/dpkg/info/$nome.list" "$R/var/lib/dpkg/info/$nome":*.list; do
            [ -f "$f" ] && printf '%s\n' "$f"
        done
    done < "$WORK/pk-vecchi-ora" > "$WORK/elenchi-vecchi"
    if [ -s "$WORK/elenchi-vecchi" ]; then
        # Un solo awk per tutti gli elenchi: scrive NOME.list.ruscalinux.
        # shellcheck disable=SC2046
        awk -v tieni="$WORK/file-che-restano" -v condivisi="$WORK/file-condivisi" '
            function usr(p) {
                if (p ~ /^\/(bin|sbin|lib|lib32|lib64|libx32)\//) p = "/usr" p
                return p
            }
            BEGIN { while ((getline r < tieni) > 0) t[r] = 1 }
            FNR == 1 { if (out != "") close(out); out = FILENAME ".ruscalinux"; printf "" > out }
            (usr($0) in t) { print usr($0) >> condivisi; next }
            { print > out }
        ' $(cat "$WORK/elenchi-vecchi")
        while IFS= read -r f; do
            [ -f "$f.ruscalinux" ] && mv "$f.ruscalinux" "$f"
        done < "$WORK/elenchi-vecchi"
    fi
    # I Conffiles dello status: --purge cancella anche quelli.
    awk -v vecchi="$WORK/pk-vecchi-ora" -v tieni="$WORK/file-che-restano" '
        function usr(p) {
            if (p ~ /^\/(bin|sbin|lib|lib32|lib64|libx32)\//) p = "/usr" p
            return p
        }
        BEGIN {
            while ((getline r < vecchi) > 0) v[r] = 1
            while ((getline r < tieni) > 0) t[r] = 1
        }
        /^Package: / { suo = ($2 in v) }
        /^$/ { suo = 0; conf = 0 }
        suo && /^Conffiles:/ { conf = 1; print; next }
        conf && /^ / { if (usr($1) in t) next; print; next }
        { conf = 0; print }
    ' "$R/var/lib/dpkg/status" > "$R/var/lib/dpkg/status.ruscalinux" \
        && mv "$R/var/lib/dpkg/status.ruscalinux" "$R/var/lib/dpkg/status"
    sort -u "$WORK/file-condivisi" -o "$WORK/file-condivisi"
    log "file dei pacchetti vecchi che sono anche di quelli che restano (protetti): $(righe "$WORK/file-condivisi")"
}

# rimetti_condivisi: se dopo la pulizia manca uno dei file protetti, lo
# rimette dalla ISO (una rete di sicurezza: non dovrebbe servire).
rimetti_condivisi() {
    [ -s "$WORK/file-condivisi" ] || return 0
    while IFS= read -r p; do
        { [ -e "$R$p" ] || [ -L "$R$p" ]; } && continue
        { [ -e "$SQ$p" ] || [ -L "$SQ$p" ]; } || continue
        [ -d "$SQ$p" ] && continue
        printf '%s\n' "${p#/}"
    done < "$WORK/file-condivisi" > "$WORK/file-da-rimettere"
    n=$(righe "$WORK/file-da-rimettere")
    [ "$n" -gt 0 ] || return 0
    cp "$WORK/file-da-rimettere" "$SQ/tmp/rimettere"
    if chroot "$SQ" /usr/bin/rsync -aHAX --files-from=/tmp/rimettere / /mnt/ >> "$LOG" 2>&1; then
        avviso "$n files of the new system removed with the old packages: put back from this disc"
    else
        avviso "$n files of the new system removed with the old packages: NOT put back"
    fi
    elenco_breve "$WORK/file-da-rimettere" 40 >> "$LOG"
}

# cartelle_mancanti FILE: in FILE le cartelle dei pacchetti che restano che
# la ISO ha e che mancano sul disco (senza la / iniziale, in ordine).
cartelle_mancanti() {
    : > "$1"
    [ -s "$WORK/file-che-restano" ] || return 0
    [ -s "$WORK/cartelle-pacchetti" ] || {
        find "$SQ" -xdev -type d 2> /dev/null \
            | awk -v l="${#SQ}" 'length($0) > l { print substr($0, l + 1) }' \
            | sort -u > "$WORK/cartelle-iso"
        in_tutti_e_due "$WORK/cartelle-iso" "$WORK/file-che-restano" > "$WORK/cartelle-pacchetti"
    }
    while IFS= read -r d; do
        { [ -d "$R$d" ] || [ -L "$R$d" ]; } && continue
        printf '%s\n' "${d#/}"
    done < "$WORK/cartelle-pacchetti" > "$1"
}

# rimetti_cartelle: le cartelle dei pacchetti che restano che sono sparite
# durante la pulizia (mancano adesso, c'erano prima: cartelle-mancanti-prima)
# rimesse dalla ISO, vuote e con i loro permessi. Le toglie lo script di
# purge di un pacchetto vecchio, non dpkg: per esempio il pezzo che
# dh_apparmor mette nel postrm (evince, ...) fa «rmdir /etc/apparmor.d/disable»
# se la cartella e' vuota, anche se e' di apparmor. 16 dicembre 2026, Acer
# dalla 1.99.4 alla Paperjet: mancava /etc/apparmor.d/disable. Succede anche
# su Debian; qui si rimette.
# Le cartelle che mancavano gia' prima non si toccano: sono nei posti che la
# copia conserva apposta (16 dicembre 2026, PC fisso dalla 1.99.3 alla 1.99.4:
# veniva creata /var/log/nvidia-mps, che la copia non porta perche' /var/log
# resta quello del disco).
rimetti_cartelle() {
    [ -s "$WORK/file-che-restano" ] || return 0
    cartelle_mancanti "$WORK/cartelle-mancanti-dopo"
    solo_in "$WORK/cartelle-mancanti-dopo" "$WORK/cartelle-mancanti-prima" > "$WORK/cartelle-da-rimettere"
    n=$(righe "$WORK/cartelle-da-rimettere")
    [ "$n" -gt 0 ] || return 0
    # Con --files-from rsync non entra nelle cartelle (niente -r): crea solo
    # quelle elencate.
    cp "$WORK/cartelle-da-rimettere" "$SQ/tmp/cartelle"
    if chroot "$SQ" /usr/bin/rsync -aHAX --files-from=/tmp/cartelle / /mnt/ >> "$LOG" 2>&1; then
        log "cartelle tolte dagli script dei pacchetti vecchi, rimesse dalla ISO: $n ($(elenco_breve "$WORK/cartelle-da-rimettere" 20))"
    else
        avviso "$n folders of the new system removed with the old packages: NOT put back"
    fi
}

togli_vecchi() {
    VECCHI_TOLTI=0
    VECCHI_RESTANO=""
    [ -s "$WORK/pk-vecchi" ] || return 0
    cp "$WORK/pk-vecchi" "$WORK/pk-vecchi-ora"
    nuovo_ok=0
    for k in $NUOVO_K; do
        [ -e "$R/boot/vmlinuz-$k" ] && nuovo_ok=1
    done
    if [ "$nuovo_ok" != 1 ]; then
        grep -v -E '^linux-(image|headers|modules|kbuild)-[0-9]' "$WORK/pk-vecchi" > "$WORK/pk-vecchi-ora"
        log "il kernel della ISO non e' sul disco: i kernel vecchi restano"
    fi
    [ -s "$WORK/pk-vecchi-ora" ] && proteggi_condivisi
    : > "$WORK/cartelle-mancanti-prima"
    [ -s "$WORK/pk-vecchi-ora" ] && cartelle_mancanti "$WORK/cartelle-mancanti-prima"
    giro=1
    while [ "$giro" -le 5 ] && [ -s "$WORK/pk-vecchi-ora" ]; do
        prima=$(righe "$WORK/pk-vecchi-ora")
        # shellcheck disable=SC2046
        in_target dpkg --purge $(cat "$WORK/pk-vecchi-ora") || true
        pacchetti_installati "$R" > "$WORK/pk-dopo-pulizia"
        in_tutti_e_due "$WORK/pk-vecchi-ora" "$WORK/pk-dopo-pulizia" > "$WORK/pk-vecchi-ancora"
        mv "$WORK/pk-vecchi-ancora" "$WORK/pk-vecchi-ora"
        dopo=$(righe "$WORK/pk-vecchi-ora")
        VECCHI_TOLTI=$((VECCHI_TOLTI + prima - dopo))
        [ "$dopo" -lt "$prima" ] || break
        giro=$((giro + 1))
    done
    rimetti_condivisi
    rimetti_cartelle
    VECCHI_RESTANO=$(elenco_breve "$WORK/pk-vecchi-ora" 40)
}

aggiorna_davvero() {
    part=$1
    R=$SQ/mnt                 # il sistema da aggiornare
    AVVISI=""
    [ "$UI" = 1 ] && db_progress START 0 100 "$Q/progress-title-real"

    passo 2 "Opening /dev/$part for writing"
    umount "$R" 2>> "$LOG" || { fallito "cannot close /dev/$part"; return 1; }
    monta -t ext4 -o rw "$DEV/$part" "$R" || { fallito "cannot open /dev/$part for writing"; return 1; }

    # 1. Copie di sicurezza (piccole: /etc e gli elenchi, non i programmi).
    passo 4 "Saving a copy of the settings"
    B=/var/backups/ruscalinux-update-$(date -u +%Y%m%d-%H%M 2> /dev/null || echo copia)
    copiato=1
    { mkdir -p "$R$B" && cp -a "$R/etc" "$R$B/etc" && cp "$R/var/lib/dpkg/status" "$R$B/dpkg-status"; } \
        || copiato=0
    cp "$R/usr/lib/os-release" "$R$B/os-release" 2> /dev/null || true
    for f in pk-disco pk-iso pk-dalla-iso pk-restano pk-nuovi pk-vecchi da-togliere-pacchetti; do
        cp "$WORK/$f" "$R$B/$f.txt" 2>> "$LOG" || copiato=0
    done
    if [ "$copiato" != 1 ]; then
        fallito "cannot save the copy of the settings in $B: nothing else was changed"
        return 1
    fi
    stanze_pacchetti "$R/var/lib/dpkg/status" "$WORK/pk-restano" > "$R$B/status-pacchetti-che-restano"
    log "copie di sicurezza: $B"

    # 2. La copia. Da qui in poi il disco cambia davvero.
    passo 8 "Copying the new system"
    SCRITTO=1
    chroot "$SQ" /usr/bin/rsync -aHAX --force --stats --exclude-from=/tmp/keep / /mnt/ \
        > "$WORK/rsync-vero.out" 2> "$WORK/rsync-vero.err" &
    pid=$!
    p=8
    while kill -0 "$pid" 2> /dev/null; do
        sleep 2
        [ "$p" -lt 68 ] && p=$((p + 1))
        [ "$UI" = 1 ] && db_progress SET "$p"
    done
    wait "$pid"
    codice=$?
    log "rsync: codice $codice"
    cat "$WORK/rsync-vero.err" >> "$LOG" 2> /dev/null
    tail -n 16 "$WORK/rsync-vero.out" >> "$LOG"
    if [ "$codice" -ne 0 ] && [ "$codice" -ne 24 ]; then
        fallito "the copy stopped (rsync code $codice). The system on /dev/$part is only partly updated and may not start properly: do not use it for important work. The copy of the settings is in $B."
        return 1
    fi

    # 3. La regola dei pacchetti.
    passo 70 "Removing the files of programs that are no longer there"
    togli_file "$R" "$WORK/da-togliere-pacchetti"
    log "regola dei pacchetti: tolti $TOLTI file, saltati $SALTATI (dentro cartelle diventate collegamenti)"

    # 4. I pacchetti che restano tornano nello status di dpkg.
    if [ -s "$R$B/status-pacchetti-che-restano" ]; then
        { echo; cat "$R$B/status-pacchetti-che-restano"; } >> "$R/var/lib/dpkg/status"
        log "rimessi nello status: $(elenco_breve "$WORK/pk-restano" 40)"
    fi

    # Il sistema aggiornato, pronto per i comandi dentro di esso.
    monta -t proc proc "$R/proc" || true
    monta -o bind /dev "$R/dev" || true
    monta -o bind /sys "$R/sys" || true
    monta -t tmpfs tmpfs "$R/run" || true
    mkdir -p "$R/media/ruscalinux-cdrom"
    monta -o bind "$CDROM" "$R/media/ruscalinux-cdrom" || { fallito "cannot reach this disc from the updated system"; return 1; }
    if [ -d /sys/firmware/efi ]; then
        in_target mount /boot/efi || avviso "EFI partition not mounted"
        in_target mount -t efivarfs efivarfs /sys/firmware/efi/efivars || true
    fi
    # Niente servizi avviati dentro il sistema aggiornato durante i passi.
    printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"
    chmod 755 "$R/usr/sbin/policy-rc.d"

    # 5. Via i pacchetti «solo live».
    passo 74 "Removing the packages of the live session"
    if [ -f "$CDROM/live/filesystem.packages-remove" ]; then
        pacchetti_installati "$R" > "$WORK/pk-dopo-copia"
        tr ' ' '\n' < "$CDROM/live/filesystem.packages-remove" | sed '/^$/d' | sort -u > "$WORK/pk-solo-live"
        solo_live=$(in_tutti_e_due "$WORK/pk-solo-live" "$WORK/pk-dopo-copia" | tr '\n' ' ')
        if [ -n "$solo_live" ]; then
            # shellcheck disable=SC2086
            in_target apt-get -y --purge remove $solo_live || avviso "live packages not removed"
        fi
        log "pacchetti solo live tolti: $solo_live"
    else
        avviso "this disc has no live/filesystem.packages-remove"
    fi

    # 6. GRUB, shim... dalla ISO, come l'installer.
    passo 80 "Reinstalling GRUB and shim from this disc"
    debs=""
    while IFS= read -r nome; do
        [ -n "$nome" ] || continue
        deb=$(deb_dalla_pool "$CDROM" "$nome")
        if [ -n "$deb" ]; then
            debs="$debs /media/ruscalinux-cdrom${deb#"$CDROM"}"
        else
            avviso "$nome not found on this disc"
        fi
    done < "$WORK/pk-dalla-iso"
    if [ -n "$debs" ]; then
        # shellcheck disable=SC2086
        in_target dpkg -i --force-confold $debs || avviso "GRUB packages not reinstalled"
    fi

    # 7. Via i pacchetti vecchi e i kernel vecchi, con dpkg e non con apt:
    # se un altro pacchetto ne dipende, dpkg rifiuta invece di togliere anche
    # quello. Piu' giri, perche' togliere un pacchetto puo' liberarne un
    # altro. I kernel solo se c'e' quello nuovo.
    passo 84 "Removing old packages and kernels"
    togli_vecchi
    log "pacchetti vecchi tolti: $VECCHI_TOLTI; restano (servono ad altri pacchetti): ${VECCHI_RESTANO:-nessuno}"

    # 8. I passi finali.
    passo 88 "Final steps: languages, initramfs, GRUB, drivers"
    in_target locale-gen || avviso "locale-gen failed"
    in_target ldconfig || true
    mkdir -p "$R/tmp"
    cp "$CDROM/ruscalinux-postinstall.sh" "$R/tmp/ruscalinux-postinstall.sh" \
        && chmod 755 "$R/tmp/ruscalinux-postinstall.sh" \
        || { fallito "cannot copy ruscalinux-postinstall.sh"; return 1; }
    if [ -f "$R/etc/default/grub.d/90-ruscalinux-nvidia.cfg" ]; then
        : > "$R/tmp/ruscalinux-driver-nvidia"
    fi
    in_target /tmp/ruscalinux-postinstall.sh --update || avviso "post-update steps reported an error"

    # 9. Fine: pulizia e registro.
    passo 98 "Finishing"
    rm -f "$R/usr/sbin/policy-rc.d" "$R/tmp/ruscalinux-postinstall.sh" "$R/tmp/ruscalinux-driver-nvidia"
    if [ -d /sys/firmware/efi ]; then
        in_target umount /sys/firmware/efi/efivars || true
        in_target umount /boot/efi || true
    fi
    registro_sul_disco
    passo 100 "Done"
    avanzamento_fine
    log "aggiornamento finito${AVVISI:+, con avvisi: $AVVISI}"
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

log "aggiornamento, dopo la conferma"

for d in confirm refused confirm-real done; do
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
if [ "$V" = "testing" ]; then
    log "dalla stabile a una Paperjet: la conferma lo dice"
fi

# L'alimentatore prima della preparazione: chi e' a batteria lo sa subito.
modprobe ac > /dev/null 2>&1 || true
if alimentatore_ok; then
    log "alimentazione: $ALIMENTAZIONE (va bene)"
else
    log "alimentazione: $ALIMENTAZIONE (a batteria)"
    subst refused VERDICT "The laptop is running on battery. Connect it to power and start Update RuscaLinux again. (power: $ALIMENTAZIONE)"
    chiedi refused || true
    exit 0
fi

# La preparazione non scrive niente: conta che cosa copiare e togliere, e lo
# spazio. Gli elenchi servono all'aggiornamento (regola dei pacchetti,
# pacchetti dalla ISO) e restano nel registro.
avanzamento_inizio
prova_copia "$PART" || exit 0
log "preparazione: copiare $COPIATI file, regola dei pacchetti $TOLTI_PACCHETTI, rsync --delete $TOLTI ($TENUTI non di pacchetti, restano), dalla ISO $N_DALLA_ISO, restano $N_RESTANO, nuovi $N_NUOVI"
log "controlli: $CONTROLLI"
case "$CONTROLLI" in
    *"NOT ENOUGH"*)
        subst refused VERDICT "There is not enough free space on /dev/$PART: $SPAZIO."
        chiedi refused || true
        exit 0
        ;;
esac

subst confirm-real SUMMARY "$COPIATI files of the system to copy or replace ($SERVE MB), $TOLTI_PACCHETTI files of programs that are no longer there to remove, $N_NUOVI new packages, $N_VECCHI old packages to remove (old kernels: $N_KERNEL_VECCHI)."
chiedi confirm-real || exit 0
if [ "$RET" != "true" ]; then
    log "aggiornamento: l'utente non ha confermato"
    exit 0
fi
log "aggiornamento: confermato"
if aggiorna_davvero "$PART"; then
    subst done WARNINGS "${AVVISI:-none}"
    subst done BACKUP "$B"
    chiedi done || true
fi
exit 0
