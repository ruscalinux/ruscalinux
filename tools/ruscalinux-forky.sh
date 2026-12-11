#!/bin/bash
#
# ruscalinux-forky.sh — costruisce RuscaLinux Paperjet dentro un Debian
# testing (forky) che sta in una cartella del PC con Debian 13.
# Niente macchina virtuale: va alla stessa velocita' del PC.
#
#   ~/ruscalinux-forky.sh crea                  prepara forky (una volta sola)
#   ~/ruscalinux-forky.sh costruisci            aggiorna forky e costruisce la ISO
#   ~/ruscalinux-forky.sh costruisci --config   le opzioni passano a build.sh
#   RUSCAPIPER_PIPER_VERSION=1.8.0 ~/ruscalinux-forky.sh costruisci
#                                               anche le variabili RUSCA..._
#   ~/ruscalinux-forky.sh stato                 com'e' messo tutto
#   ~/ruscalinux-forky.sh aggiorna              aggiorna solo i pacchetti di forky
#   ~/ruscalinux-forky.sh pacchetti             controlla che i pacchetti della ISO
#                                               e le dipendenze di quelli di
#                                               RuscaLinux esistano in testing
#   ~/ruscalinux-forky.sh installa PACCHETTO    installa un pacchetto in forky
#   ~/ruscalinux-forky.sh entra                 apre un terminale dentro forky
#   ~/ruscalinux-forky.sh elimina               cancella forky (il repository no)
#
# Come protegge il PC:
#   - Le cartelle del PC si vedono dentro forky solo mentre lo script gira,
#     e solo da li' dentro. Quando lo script finisce (anche per un errore o
#     per Ctrl+C) spariscono da sole: fuori, /srv/ruscalinux-forky resta
#     sempre una cartella normale, senza niente montato dentro.
#   - Entra scrivibile solo ~/ruscalinux-paperjet. ~/ruscalinux-paperplane e
#     la chiave di firma dei moduli NVIDIA entrano in sola lettura.
#   - Nel terminale di forky git e' bloccato: git si usa fuori, sul PC.
#   - Non parte se ~/ruscalinux-paperjet non e' sul ramo paperjet, o se manca
#     la chiave di firma (non ne crea una nuova).
#
# Non si lancia con sudo: la password la chiede lui quando serve.

set -euo pipefail

SUITE=forky
FORKY=/srv/ruscalinux-forky
MIRROR=http://deb.debian.org/debian
PRONTO=$FORKY/etc/ruscalinux-forky-pronto
BLOCCO=/run/lock/ruscalinux-forky.lock

UTENTE=$(id -un)
UID_UTENTE=$(id -u)
GID_UTENTE=$(id -g)
PAPERJET=$HOME/ruscalinux-paperjet
PAPERPLANE=$HOME/ruscalinux-paperplane
MOK=${RUSCALINUX_MOK_DIR:-$HOME/.local/share/ruscalinux/mok}

# Quello che serve a build.sh, make-debs.sh e ai make-deb.sh dei motori.
PACCHETTI="sudo git wget ca-certificates live-build python3 python3-pil
  python3-fonttools openssl squashfs-tools dpkg-dev build-essential cmake
  pkg-config libvulkan-dev glslc spirv-headers autoconf automake libtool
  zlib1g-dev libopenblas-serial-dev liblapacke-dev libonnxruntime-dev
  libsonic-dev unzip xz-utils bzip2 desktop-file-utils appstream lintian"
PACCHETTI=$(echo $PACCHETTI)


errore() {
    echo >&2
    echo "ERRORE: $*" >&2
    exit 1
}

titolo() {
    echo
    echo "==> $*"
}

if [ "$(id -u)" = "0" ]; then
    errore "non usare sudo: lancia lo script con il tuo utente
        (~/ruscalinux-forky.sh ...). La password la chiede lui quando serve."
fi

[ "$FORKY" = /srv/ruscalinux-forky ] || errore "FORKY e' stato cambiato: non proseguo."

# Un solo uso alla volta (per esempio: non due build insieme).
blocca() {
    exec 9>> "$BLOCCO" || errore "non riesco a creare $BLOCCO"
    flock -n 9 || errore "forky e' gia' in uso, forse in un altro terminale.
        Aspetta che finisca, poi riprova."
}

# Quello che succede dentro lo spazio di montaggi privato. Gira come root.
# Monta le cartelle, entra in forky con pivot_root (non con chroot, che
# impedirebbe a "unshare -rn" dei motori di togliere la rete alla
# compilazione), e lancia il comando. Quando il comando finisce, lo spazio
# privato sparisce e con lui tutti questi montaggi.
INTERNO='
set -e
chi=$1
comando=$2

for d in "$PAPERJET" "$PAPERPLANE" "$MOK"; do
    chroot --userspec="$UID_UTENTE:$GID_UTENTE" "$FORKY" /bin/mkdir -p "$d"
done
mkdir -p "$FORKY/.pc"

mount --bind "$FORKY" "$FORKY"
mount -t proc proc "$FORKY/proc"
mount --rbind /sys "$FORKY/sys"
mount --rbind /dev "$FORKY/dev"
if [ -d "$PAPERJET" ]; then
    mount --bind "$PAPERJET" "$FORKY$PAPERJET"
fi
if [ -d "$PAPERPLANE" ]; then
    mount --bind "$PAPERPLANE" "$FORKY$PAPERPLANE"
    mount -o remount,bind,ro "$FORKY$PAPERPLANE"
fi
if [ -d "$MOK" ]; then
    mount --bind "$MOK" "$FORKY$MOK"
    mount -o remount,bind,ro "$FORKY$MOK"
fi

cd "$FORKY"
pivot_root . .pc
cd /
umount -l /.pc

if [ "$chi" = root ]; then
    exec env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8 \
        TERM="${TERM:-linux}" DEBIAN_FRONTEND=noninteractive \
        /bin/bash -c "$comando"
else
    exec runuser -l "$UTENTE" -c "export LANG=C.UTF-8; $comando"
fi
'

# dentro  root|utente  COMANDO
dentro() {
    local chi=$1 comando=$2
    [ -f "$FORKY/etc/os-release" ] || \
        errore "forky non c'e'. Crealo con:  ~/ruscalinux-forky.sh crea"
    sudo cp /etc/resolv.conf "$FORKY/etc/resolv.conf"
    sudo cp /etc/hosts "$FORKY/etc/hosts"
    sudo env FORKY="$FORKY" UTENTE="$UTENTE" UID_UTENTE="$UID_UTENTE" \
             GID_UTENTE="$GID_UTENTE" PAPERJET="$PAPERJET" \
             PAPERPLANE="$PAPERPLANE" MOK="$MOK" TERM="${TERM:-linux}" \
        unshare --mount --propagation private -- \
        /bin/bash -c "$INTERNO" interno "$chi" "$comando" 9>&-
}

# Correzione a live-build 1:20250814 (quello di forky a dicembre 2026). Per
# l'installer, su amd64, live-build aggiunge sempre FUSE 2: libfuse2t64 se
# c'e', altrimenti libfuse2. In forky non c'e' nessuno dei due (fuse e' stato
# tolto da testing il 30 dicembre 2025) e la build si ferma con "Package
# 'libfuse2' has no installation candidate". Gli sviluppatori di live-build
# l'hanno gia' corretto ("Installer: stop requiring fuse2", commit fb53166),
# ma non in un rilascio. Qui si toglie lo stesso blocco, dopo ogni
# aggiornamento di forky; quando Debian pubblichera' il live-build corretto il
# blocco non ci sara' piu' e questo non fara' niente.
CORREZIONE_LB='
F=/usr/lib/live/build/installer_debian-installer
if [ -f "$F" ] && grep -q "Check_package_available \"libfuse2t64\"" "$F"; then
    sed -i "/Check_package_available \"libfuse2t64\"/,/^[[:space:]]*fi\$/d" "$F"
    if grep -q libfuse2 "$F"; then
        echo "ATTENZIONE: non sono riuscito a togliere FUSE 2 da $F" >&2
        exit 1
    fi
    echo "    live-build: tolta la richiesta di FUSE 2 per l installer (gia corretto da Debian, non ancora pubblicato)"
fi
'

aggiorna_pacchetti() {
    titolo "Aggiorno i pacchetti di forky (Debian testing cambia spesso)"
    dentro root "apt-get update && apt-get -y full-upgrade && apt-get -y autoremove --purge && apt-get clean"
    dentro root "$CORREZIONE_LB"
}


crea() {
    command -v mmdebstrap > /dev/null || \
        errore "manca mmdebstrap. Installalo con:  sudo apt install mmdebstrap"

    if [ -f "$PRONTO" ]; then
        echo "forky c'e' gia' ed e' pronto: non c'e' niente da fare."
        echo "Per costruire:  ~/ruscalinux-forky.sh costruisci"
        exit 0
    fi
    blocca

    if [ ! -f "$FORKY/etc/os-release" ]; then
        if [ -e "$FORKY" ]; then
            errore "$FORKY esiste ma non e' un forky: non lo tocco.
        Guarda cosa c'e' dentro e, se non serve, toglilo tu."
        fi
        local libero
        libero=$(df --output=avail -BG /srv | tail -n 1 | tr -dc '0-9')
        if [ "${libero:-0}" -lt 15 ]; then
            errore "su /srv ci sono ${libero:-0} GB liberi: ne servono almeno 15."
        fi
        titolo "Scarico Debian $SUITE in $FORKY (circa 10 minuti)"
        sudo mmdebstrap --variant=apt --include=sudo,ca-certificates,passwd,mount \
            "$SUITE" "$FORKY" "$MIRROR"
    else
        titolo "forky c'e' ma non e' finito: riprendo da dove si era fermato"
    fi

    # passwd (useradd) e mount (umount) servono subito: se mancano, perche'
    # forky e' stato creato da una versione vecchia di questo script, li installa.
    if ! sudo chroot "$FORKY" /usr/bin/env PATH=/usr/sbin:/usr/bin:/sbin:/bin \
            sh -c 'command -v useradd && command -v umount' > /dev/null; then
        titolo "Completo i programmi di base di forky"
        sudo cp /etc/resolv.conf "$FORKY/etc/resolv.conf"
        sudo chroot "$FORKY" /usr/bin/env PATH=/usr/sbin:/usr/bin:/sbin:/bin \
            DEBIAN_FRONTEND=noninteractive \
            sh -c 'apt-get update && apt-get -y install passwd mount && apt-get clean'
    fi

    titolo "Creo il tuo utente dentro forky ($UTENTE)"
    if ! sudo chroot "$FORKY" getent passwd "$UTENTE" > /dev/null; then
        sudo chroot "$FORKY" groupadd -g "$GID_UTENTE" "$UTENTE" 2> /dev/null || true
        sudo chroot "$FORKY" useradd -m -d "$HOME" -u "$UID_UTENTE" \
            -g "$GID_UTENTE" -s /bin/bash "$UTENTE"
    fi
    echo "$UTENTE ALL=(ALL) NOPASSWD: ALL" | \
        sudo tee "$FORKY/etc/sudoers.d/ruscalinux-forky" > /dev/null
    sudo chmod 440 "$FORKY/etc/sudoers.d/ruscalinux-forky"

    # Il terminale di forky si riconosce dalla scritta viola (forky) e non
    # accetta git. Vale solo per il terminale: build.sh non ne e' toccato.
    if ! sudo grep -q 'ruscalinux-forky' "$FORKY$HOME/.bashrc" 2> /dev/null; then
        sudo tee -a "$FORKY$HOME/.bashrc" > /dev/null << 'FINE'

# --- ruscalinux-forky ---
PS1='\[\e[1;35m\](forky)\[\e[0m\] \u:\w\$ '
git() {
    echo "Sei DENTRO forky: qui git non si usa." >&2
    echo "Esci con  exit  e usa git sul PC, come sempre." >&2
    return 1
}
echo
echo "  Sei DENTRO forky (Debian testing). Per uscire: exit"
echo
FINE
        sudo chown "$UID_UTENTE:$GID_UTENTE" "$FORKY$HOME/.bashrc"
    fi

    titolo "Installo gli strumenti per costruire (10-20 minuti)"
    dentro root "apt-get update && apt-get -y install $PACCHETTI && apt-get clean"

    sudo touch "$PRONTO"
    titolo "forky e' pronto"
    echo "    Per costruire Paperjet:  ~/ruscalinux-forky.sh costruisci"
}


costruisci() {
    [ -f "$PRONTO" ] || \
        errore "forky non e' pronto. Prima:  ~/ruscalinux-forky.sh crea"
    [ -d "$PAPERJET/.git" ] || errore "non trovo il repository in $PAPERJET"

    local ramo suite_rl
    ramo=$(git -C "$PAPERJET" branch --show-current)
    [ "$ramo" = paperjet ] || \
        errore "$PAPERJET e' sul ramo '$ramo', non su paperjet. Non costruisco."

    suite_rl=$( . "$PAPERJET/release.conf"; echo "$SUITE" )
    [ "$suite_rl" = "$SUITE" ] || \
        errore "release.conf vuole Debian $suite_rl, ma questo e' un Debian $SUITE.
        Serve un chroot nuovo: chiedimi come fare."

    if [ ! -f "$MOK/mok.key" ] || [ ! -f "$MOK/mok.pub" ]; then
        errore "non trovo la chiave di firma dei moduli NVIDIA in $MOK.
        Non costruisco, per non crearne una nuova e diversa.
        Se l'hai spostata, rimettila li'; se non l'hai mai creata, la crea la
        prima build della stabile (cd ~/ruscalinux-paperplane && ./build.sh)."
    fi

    blocca

    titolo "Costruisco Paperjet"
    echo "    commit: $(git -C "$PAPERJET" log -1 --format='%h %s')"
    if [ -n "$(git -C "$PAPERJET" status --porcelain)" ]; then
        echo "    (ci sono anche modifiche non ancora messe in un commit)"
    fi
    # Per il BUILD_ID (build.sh): dentro forky git non si usa, quindi commit
    # e modifiche si leggono qui e passano con le altre variabili RUSCA...
    RUSCALINUX_COMMIT=$(git -C "$PAPERJET" rev-parse --short=7 HEAD)
    RUSCALINUX_MODIFICATO=no
    if [ -n "$(git -C "$PAPERJET" status --porcelain --untracked-files=no)" ]; then
        RUSCALINUX_MODIFICATO=si
    fi
    export RUSCALINUX_COMMIT RUSCALINUX_MODIFICATO

    aggiorna_pacchetti

    local opzioni=""
    if [ $# -gt 0 ]; then
        opzioni=$(printf '%q ' "$@")
    fi
    # Le variabili RUSCA..._ (per esempio RUSCAPIPER_PIPER_VERSION=1.8.0)
    # passano dentro forky: il terminale di forky parte con un ambiente pulito.
    local ambiente="" v
    for v in $(compgen -e | grep -E '^RUSCA[A-Z]+_[A-Z_]+$' | grep -v '^RUSCALINUX_MOK_DIR$' || true); do
        ambiente="$ambiente $v=$(printf '%q' "${!v}")"
    done

    titolo "Lancio build.sh dentro forky"
    if [ -n "$ambiente" ]; then
        echo "    con:$ambiente"
    fi
    dentro utente "cd $(printf '%q' "$PAPERJET") && env$ambiente ./build.sh $opzioni"

    titolo "Fatto"
    ls -1 "$PAPERJET"/.work/*.iso 2> /dev/null | sed 's/^/    ISO: /' || true
    local impronte
    impronte=$(git -C "$PAPERJET" status --porcelain -uall -- apps | grep '/checksums/' || true)
    if [ -n "$impronte" ]; then
        echo
        echo "    La build ha creato impronte nuove dei motori:"
        echo "$impronte" | sed 's/^/      /'
        echo "    Mettile in un commit sul PC (capitolo 6 della guida)."
    fi
}


entra() {
    [ -f "$PRONTO" ] || \
        errore "forky non e' pronto. Prima:  ~/ruscalinux-forky.sh crea"
    blocca
    dentro utente "cd $(printf '%q' "$PAPERJET") 2> /dev/null || cd; exec bash -i"
    echo
    echo "Sei di nuovo sul PC (Debian 13)."
}


aggiorna() {
    [ -f "$PRONTO" ] || \
        errore "forky non e' pronto. Prima:  ~/ruscalinux-forky.sh crea"
    blocca
    aggiorna_pacchetti
}


installa() {
    [ $# -gt 0 ] || errore "quale pacchetto? Per esempio:  ~/ruscalinux-forky.sh installa xorriso"
    [ -f "$PRONTO" ] || \
        errore "forky non e' pronto. Prima:  ~/ruscalinux-forky.sh crea"
    blocca
    titolo "Installo in forky: $*"
    dentro root "apt-get update && apt-get -y install $(printf '%q ' "$@")"
}


# Gira dentro forky, come utente: legge la lista dei pacchetti della ISO e
# chiede ad apt di forky se ognuno esiste; poi controlla Depends e Recommends
# dei pacchetti di RuscaLinux gia' costruiti. Non installa niente.
CONTROLLO='
cd "$1"
LISTA=steps/20-packages.sh
ELENCO=$(sed -n "/<<EOF/,/^EOF/{/<<EOF/d;/^EOF/d;p}" "$LISTA" \
         | sed "s/#.*//" | tr -s " \t" "\n" | grep -v "^\$" | sort -u)
totale=0; buoni=0; problemi=0
for p in $ELENCO; do
    totale=$((totale + 1))
    candidato=$(apt-cache policy "$p" 2> /dev/null | awk "/Candidate:/ {print \$2}")
    if [ -n "$candidato" ] && [ "$candidato" != "(none)" ]; then
        buoni=$((buoni + 1))
        continue
    fi
    problemi=$((problemi + 1))
    fornitori=$(apt-cache showpkg "$p" 2> /dev/null \
                | sed -n "/^Reverse Provides:/,\$p" | tail -n +2 \
                | cut -d " " -f 1 | sort -u | tr "\n" " ")
    if [ -n "$fornitori" ]; then
        echo "  VIRTUALE   $p  (lo forniscono: $fornitori)"
    else
        simili=$(apt-cache pkgnames "$p" 2> /dev/null | sort | head -n 3 | tr "\n" " ")
        echo "  NON C'\''E'\''  $p${simili:+  (forse: $simili)}"
    fi
done
echo
echo "  $totale pacchetti in $LISTA: $buoni ci sono, $problemi da guardare."

# Le dipendenze dei pacchetti di RuscaLinux (quelli che la build ha gia
# costruito in local/extra_debs/): Depends e Recommends, perche live-build
# installa anche i Recommends. Un gruppo "a | b" va bene se ne basta uno.
ls local/extra_debs/*.deb > /dev/null 2>&1 || {
    echo
    echo "  (local/extra_debs/ e vuota: le dipendenze dei pacchetti di RuscaLinux"
    echo "   si controllano dopo una build che sia arrivata a costruirli)"
    exit 0
}
NOSTRI=" $(for d in local/extra_debs/*.deb; do dpkg-deb -f "$d" Package; done | tr "\n" " ") "
esiste() {
    case "$NOSTRI" in *" $1 "*) return 0 ;; esac
    c=$(apt-cache policy "$1" 2> /dev/null | awk "/Candidate:/ {print \$2}")
    [ -n "$c" ] && [ "$c" != "(none)" ] && return 0
    apt-cache showpkg "$1" 2> /dev/null | sed -n "/^Reverse Provides:/,\$p" | tail -n +2 | grep -q .
}
echo
echo "  Dipendenze dei pacchetti di RuscaLinux (local/extra_debs/):"
gruppi=0; mancano=0
for d in local/extra_debs/*.deb; do
    nome=$(dpkg-deb -f "$d" Package)
    for campo in Depends Recommends; do
        valore=$(dpkg-deb -f "$d" "$campo")
        [ -n "$valore" ] || continue
        while IFS= read -r gruppo; do
            gruppo=$(echo "$gruppo" | sed "s/([^)]*)//g; s/:any//g; s/  */ /g; s/^ //; s/ \$//")
            [ -n "$gruppo" ] || continue
            gruppi=$((gruppi + 1))
            ok=no
            for alt in $(echo "$gruppo" | tr "|" " "); do
                if esiste "$alt"; then ok=si; break; fi
            done
            if [ "$ok" = no ]; then
                mancano=$((mancano + 1))
                echo "  NON C'\''E'\''  $nome ($campo): $gruppo"
            fi
        done <<< "$(echo "$valore" | tr "," "\n")"
    done
done
echo
echo "  $gruppi dipendenze dei pacchetti di RuscaLinux: $mancano da guardare."

# La prova piu fedele: apt di forky simula l installazione di tutta la lista
# e dei pacchetti di RuscaLinux, con i Recommends, come fa live-build. Trova
# anche i limiti di versione (per esempio gnome-shell troppo nuovo).
echo
echo "  Installazione simulata (lista + pacchetti di RuscaLinux, con i Recommends):"
if esito=$(apt-get -s -q -o APT::Install-Recommends=true install $ELENCO ./local/extra_debs/*.deb 2>&1); then
    echo "  va bene: apt trova una soluzione per tutto"
else
    echo "$esito" | grep -E "^E:|^ +[0-9]+\\.|Depends|Recommends|Conflicts|Breaks|candidate|Unable" \
        | head -n 30 | sed "s/^/    /"
fi
'

pacchetti() {
    [ -f "$PRONTO" ] || \
        errore "forky non e' pronto. Prima:  ~/ruscalinux-forky.sh crea"
    [ -f "$PAPERJET/steps/20-packages.sh" ] || \
        errore "non trovo $PAPERJET/steps/20-packages.sh"
    blocca
    titolo "Aggiorno l'elenco dei pacchetti di forky"
    dentro root "apt-get update -qq"
    titolo "Cerco in Debian $SUITE i pacchetti di steps/20-packages.sh"
    dentro utente "bash -c $(printf '%q' "$CONTROLLO") controllo $(printf '%q' "$PAPERJET")"
    echo
    echo "    VIRTUALE: e' un nome che altri pacchetti \"forniscono\". Se il fornitore"
    echo "              e' uno solo va bene; se sono piu' d'uno, scegline uno."
    echo "    NON C'E':  in forky non esiste. Va tolto, o cambiato con il nome nuovo."
    echo "    La lista e i pacchetti si cambiano sul PC, in ~/ruscalinux-paperjet,"
    echo "    con una patch."
}


stato() {
    echo "forky ($FORKY)"
    if [ -f "$PRONTO" ]; then
        echo "    pronto: $(. "$FORKY/etc/os-release"; echo "$PRETTY_NAME")," \
             "debian_version $(cat "$FORKY/etc/debian_version")"
    elif [ -e "$FORKY" ]; then
        echo "    c'e' ma non e' finito: rilancia  ~/ruscalinux-forky.sh crea"
    else
        echo "    non c'e'. Per crearlo:  ~/ruscalinux-forky.sh crea"
    fi
    if [ -e "$BLOCCO" ] && ! flock -n "$BLOCCO" true 2> /dev/null; then
        echo "    in uso adesso (una build o un terminale aperto)"
    fi

    echo
    echo "Repository ($PAPERJET)"
    if [ -d "$PAPERJET/.git" ]; then
        echo "    ramo:   $(git -C "$PAPERJET" branch --show-current)"
        echo "    commit: $(git -C "$PAPERJET" log -1 --format='%h %s')"
        ls -1 "$PAPERJET"/.work/*.iso 2> /dev/null | sed 's/^/    ISO:    /' || true
    else
        echo "    non trovato"
    fi

    echo
    echo "Chiave di firma NVIDIA ($MOK)"
    if [ -f "$MOK/mok.key" ] && [ -f "$MOK/mok.pub" ]; then
        echo "    c'e'"
    else
        echo "    MANCA: la build di Paperjet non parte"
    fi
}


elimina() {
    if [ ! -e "$FORKY" ]; then
        echo "forky non c'e': niente da cancellare."
        exit 0
    fi
    blocca
    if findmnt -rn -o TARGET | grep -q "^$FORKY\(/\|\$\)"; then
        errore "c'e' qualcosa montato dentro $FORKY: non cancello niente.
        Riavvia il PC e riprova."
    fi
    echo "Cancello $FORKY: il Debian testing e la cache dei motori compilati."
    echo "NON si toccano: ~/ruscalinux-paperjet, le ISO, ~/ruscalinux-paperplane, la chiave."
    local risposta
    read -r -p "Scrivi  elimina  per confermare: " risposta
    if [ "$risposta" != elimina ]; then
        echo "Annullato: non ho cancellato niente."
        exit 0
    fi
    sudo rm -rf --one-file-system "$FORKY"
    echo "Cancellato. Per rifarlo:  ~/ruscalinux-forky.sh crea"
}


aiuto() {
    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
}


case "${1:-}" in
    crea)        crea ;;
    costruisci)  shift; costruisci "$@" ;;
    stato)       stato ;;
    aggiorna)    aggiorna ;;
    pacchetti)   pacchetti ;;
    installa)    shift; installa "$@" ;;
    entra)       entra ;;
    elimina)     elimina ;;
    *)           aiuto ;;
esac
