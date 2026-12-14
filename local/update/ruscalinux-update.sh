#!/bin/sh
# ===========================================================================
# RuscaLinux — «Update RuscaLinux»: aggiornare dalla ISO nuova senza perdere
# niente.
#
# Due voci nel menu di avvio della ISO (hook 9020, steps/30-custom.sh):
#   «Update RuscaLinux (test)»          fase 0: NON SCRIVE NIENTE SUL DISCO
#   «Update RuscaLinux (experimental)»  fase 1: dopo la stessa prova e una
#                                       seconda conferma, aggiorna davvero
#                                       (rusca.update=experimental)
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
#   4. confronta che cosa toglierebbe «rsync --delete» con la regola dei
#      pacchetti (si tolgono solo i file dei programmi che non ci sono piu');
#   5. mostra il risultato; se c'e' una chiavetta USB (FAT), chiede se
#      salvarci gli elenchi (si scrive solo li');
#   6. solo con la voce «experimental», e dopo una seconda conferma:
#      aggiorna davvero (aggiorna_davvero, piu' sotto); riavvia.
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
CMDLINE=${RUSCALINUX_CMDLINE:-/proc/cmdline}
# La scrittura vera solo con la voce «experimental» del menu di avvio.
VERO=0
SCRITTO=0
grep -qw "rusca.update=experimental" "$CMDLINE" 2> /dev/null && VERO=1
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


# --- La chiavetta per gli elenchi ------------------------------------------------
#
# Facoltativa: se c'e' una chiavetta USB (FAT) diversa da quella di avvio,
# lo script chiede se salvarci gli elenchi della prova. Si scrive solo una
# cartella sulla chiavetta: mai sui dischi del computer.

# disco_di DISPOSITIVO: sda1 -> sda, nvme0n1p2 -> nvme0n1, mmcblk0p1 -> mmcblk0.
disco_di() {
    case "$1" in
        nvme*|mmcblk*) printf '%s\n' "$1" | sed 's/p[0-9]*$//' ;;
        *) printf '%s\n' "$1" | sed 's/[0-9]*$//' ;;
    esac
}

# chiavette [PARTIZIONE]: le partizioni (o i dischi senza partizioni) dei
# dischi USB o rimovibili, tranne il disco da cui e' partita la ISO (/cdrom)
# e quello della PARTIZIONE da aggiornare (RuscaLinux puo' stare su un
# disco USB: la sua partizione EFI non e' una chiavetta).
chiavette() {
    escluso=$(disco_di "${1:-nessuno}")
    sys=${RUSCALINUX_SYS:-/sys}
    avvio=$(awk '$2 == "/cdrom" { print $1 }' "${RUSCALINUX_MOUNTS:-/proc/mounts}" 2> /dev/null \
        | head -n 1 | sed 's|.*/||')
    avvio=$(disco_di "${avvio:-nessuno}")
    for d in "$sys"/block/*; do
        disco=${d##*/}
        case "$disco" in loop*|ram*|sr*|zram*|fd*) continue ;; esac
        [ "$disco" = "$avvio" ] && continue
        [ "$disco" = "$escluso" ] && continue
        # le fessure vuote di un lettore di schede: dimensione 0
        [ "$(cat "$d/size" 2> /dev/null)" = "0" ] && continue
        rimovibile=$(cat "$d/removable" 2> /dev/null)
        percorso=$(readlink -f "$d" 2> /dev/null)
        case "$rimovibile:$percorso" in
            1:*|*/usb*) ;;
            *) continue ;;
        esac
        parti=""
        for p in "$d/$disco"*; do
            [ -d "$p" ] && parti="$parti ${p##*/}"
        done
        if [ -n "$parti" ]; then
            for p in $parti; do echo "$p"; done
        else
            echo "$disco"
        fi
    done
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
    libero=$(df -k "$SQ/mnt" 2> /dev/null | awk 'NR == 2 { print $4 }')
    libero=${libero:-0}
    efi="BIOS"
    [ -d /sys/firmware/efi ] && efi="UEFI"
    log "kernel nuovo: $nuovo_k; kernel sul disco: $vecchio_k; $driver; libero $((libero / 1024)) MB; avvio $efi"

    passo 15 "Comparing the two systems (nothing is written)"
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
    spazio="free $((libero / 1024)) MB, the update copies $serve MB"
    if [ "$((libero / 1024))" -lt "$((serve + 512))" ]; then
        spazio="$spazio (NOT ENOUGH)"
    fi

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
    log "pacchetti: $(righe "$WORK/pk-disco") sul disco, $(righe "$WORK/pk-iso") nella ISO, $(righe "$WORK/pk-comuni") in comune"
    log "solo sul disco, dalla ISO (pool): $(elenco_breve "$WORK/pk-dalla-iso" 40)"
    log "solo sul disco, restano: $(elenco_breve "$WORK/pk-restano" 40)"
    log "nuovi nella ISO: $(elenco_breve "$WORK/pk-nuovi" 40)"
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
    CONTROLLI="kernel on this disc: ${nuovo_k:-?}; kernel on the disk: ${vecchio_k:-?}; $driver; $spazio; boot: $efi; rsync from this disc: OK"
    return 0
}


# --- 4. Gli elenchi sulla chiavetta (facoltativo) --------------------------------

salva_chiavetta() {
    carica_modulo vfat fat-modules || return 0
    CHIAVE=$WORK/chiavetta
    mkdir -p "$CHIAVE"
    usb=""
    for c in $(chiavette "$PART"); do
        if monta -t vfat -o rw "$DEV/$c" "$CHIAVE"; then
            usb=$c
            break
        fi
    done
    if [ -z "$usb" ]; then
        log "chiavetta: nessuna (FAT, USB, diversa da quella di avvio)"
        return 0
    fi
    log "chiavetta: /dev/$usb"
    cartella=ruscalinux-update-test-$(date -u +%Y%m%d-%H%M 2> /dev/null || echo elenchi)
    subst save-usb KEY "/dev/$usb"
    subst save-usb FOLDER "$cartella"
    if chiedi save-usb && [ "$RET" = "true" ]; then
        dest=$CHIAVE/$cartella
        if mkdir -p "$dest" \
            && cp "$WORK/rsync.out" "$dest/rsync-elenco.txt" \
            && cp "$WORK/da-togliere-pacchetti" "$dest/togliere-regola-pacchetti.txt" \
            && cp "$WORK/tenuti-non-pacchetti" "$dest/tenuti-non-di-pacchetti.txt" \
            && cp "$WORK/pk-dalla-iso" "$dest/pacchetti-reinstallati-dalla-iso.txt" \
            && cp "$WORK/pk-restano" "$dest/pacchetti-che-restano.txt" \
            && cp "$WORK/pk-nuovi" "$dest/pacchetti-nuovi.txt" \
            && cp "$WORK/os-release-$PART" "$dest/os-release-disco.txt" \
            && cp "$CDROM/.disk/ruscalinux-build" "$dest/build-iso.txt" \
            && cp "$LOG" "$dest/registro.txt"; then
            cat > "$dest/LEGGIMI.txt" <<EOT
Update RuscaLinux, fase 0 (prova): elenchi di /dev/$PART.
$VECCHIO -> $NUOVO

rsync-elenco.txt                ogni file che la copia cambierebbe
                                (rsync --itemize-changes --dry-run)
togliere-regola-pacchetti.txt   i file che la regola dei pacchetti toglierebbe
tenuti-non-di-pacchetti.txt     i file che rsync --delete toglierebbe in piu':
                                non sono di nessun pacchetto, restano
pacchetti-reinstallati-dalla-iso.txt
                                solo sul disco, il .deb e' nella ISO
                                (GRUB, shim...): si reinstallano da li'
pacchetti-che-restano.txt       solo sul disco, non nella ISO: restano
pacchetti-nuovi.txt             nuovi nella versione della ISO
registro.txt                    il registro dello script
EOT
            sync
            log "chiavetta: salvato in $cartella"
            subst saved KEY "/dev/$usb"
            subst saved FOLDER "$cartella"
            chiedi saved || true
        else
            fallito "cannot write the lists on the USB key /dev/$usb"
        fi
    fi
    umount "$CHIAVE" 2>> "$LOG" || true
}


# --- 5. L'aggiornamento vero (fase 1, voce «experimental») ------------------------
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
in_target() {
    chroot "$R" /usr/bin/env DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 \
        PATH=/usr/sbin:/usr/bin:/sbin:/bin "$@" >> "$LOG" 2>&1
}

avviso() {
    log "AVVISO: $1"
    AVVISI="${AVVISI:+$AVVISI; }$1"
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
    for f in pk-disco pk-iso pk-dalla-iso pk-restano pk-nuovi da-togliere-pacchetti; do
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

    # 7. I passi finali.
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

    # 8. Fine: pulizia e registro.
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

if [ "$VERO" = 1 ]; then
    MODO_TESTO="EXPERIMENTAL VERSION: first the update is simulated and the result is shown, then you will be asked again before anything is written to the disk."
else
    MODO_TESTO="TEST VERSION: nothing will be written to the disk. The update is only simulated, to check that it can work. Your files and settings are not touched."
fi
subst confirm MODETEXT "$MODO_TESTO"
log "modo: $([ "$VERO" = 1 ] && echo sperimentale, scrive || echo prova, non scrive)"

for d in confirm refused result confirm-real done; do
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
    log "risultato: copiati $COPIATI, regola dei pacchetti $TOLTI_PACCHETTI, rsync --delete $TOLTI"
    subst result COPIED "$COPIATI"
    subst result DELETED "$TOLTI"
    subst result PKGREMOVED "$TOLTI_PACCHETTI"
    subst result PKGGROUPS "${GRUPPI_PACCHETTI:-none}"
    subst result KEPT "$TENUTI"
    subst result KEPTGROUPS "${GRUPPI_TENUTI:-none}"
    subst result REINSTALLED "$N_DALLA_ISO"
    subst result REINSTALLEDNAMES "${DALLA_ISO:-none}"
    subst result OTHERS "$N_RESTANO"
    subst result OTHERNAMES "${RESTANO:-none}"
    subst result NEWPKGS "$N_NUOVI"
    subst result CHECKS "$CONTROLLI"
    chiedi result || true
    salva_chiavetta
    if [ "$VERO" = 1 ]; then
        if [ "$V" = "testing" ]; then
            log "dalla stabile a una Paperjet: la conferma lo dice"
        fi
        modprobe ac > /dev/null 2>&1 || true
        if alimentatore_ok; then
            log "alimentazione: $ALIMENTAZIONE (va bene)"
        else
            log "alimentazione: $ALIMENTAZIONE (a batteria)"
            subst refused VERDICT "The laptop is running on battery. Connect it to power and start Update RuscaLinux again. (power: $ALIMENTAZIONE)"
            chiedi refused || true
            exit 0
        fi
        case "$CONTROLLI" in
            *"NOT ENOUGH"*)
                subst refused VERDICT "There is not enough free space on /dev/$PART."
                chiedi refused || true
                exit 0
                ;;
        esac
        subst confirm-real VERDICT "$(verdetto_testo "$V")"
        chiedi confirm-real || exit 0
        if [ "$RET" != "true" ]; then
            log "aggiornamento vero: l'utente non ha confermato"
            exit 0
        fi
        log "aggiornamento vero: confermato"
        if aggiorna_davvero "$PART"; then
            subst done WARNINGS "${AVVISI:-none}"
            subst done BACKUP "$B"
            chiedi done || true
        fi
    fi
fi
exit 0
