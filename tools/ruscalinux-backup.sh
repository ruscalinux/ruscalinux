#!/bin/bash
# ---------------------------------------------------------------------------
# ruscalinux-backup.sh — backup e ripristino del git locale di RuscaLinux
#
#   ruscalinux-backup.sh                    fa un backup adesso (se dall'ultimo
#                                           non e' cambiato niente, non lo rifa')
#   ruscalinux-backup.sh --forza            fa un backup anche se non e'
#                                           cambiato niente
#   ruscalinux-backup.sh --elenco           mostra i backup che ci sono
#   ruscalinux-backup.sh --verifica [NOME]  controlla un backup (l'ultimo)
#   ruscalinux-backup.sh --ripristina [NOME]
#                                           ricrea il repository da un backup
#                                           (l'ultimo) in cartelle NUOVE:
#                                           ~/ruscalinux-paperjet-ripristino e
#                                           ~/ruscalinux-paperplane-ripristino
#
# Cosa salva, in ~/ruscalinux-backup/<data e ora>/:
#
#   repo.bundle          tutta la storia: i rami main e paperplane, i tag, i
#                        rami di GitHub (origin/...). Un file solo, che git
#                        sa leggere come se fosse un repository.
#   config               la configurazione del repository (nome, email,
#                        indirizzo di GitHub, rami seguiti)
#   hooks.tar.gz         gli hook (applypatch-msg, commit-msg, pre-push)
#   cartelle.txt         le cartelle di lavoro e su che ramo sono
#   non-salvato-*.patch  le modifiche non ancora messe in un commit, una per
#                        cartella di lavoro (vuote se non ce ne sono)
#   nuovi-*.tar.gz       i file nuovi non ancora aggiunti a git
#   SHA256SUMS           per controllare che niente si sia rovinato
#
# Non salva quello che si rifa' da solo e che git ignora: .work/, .gen/,
# local/extra_debs/, i build-deb/ delle app, la cache in ~/.cache.
#
# Il ripristino non tocca mai le cartelle di adesso: crea cartelle nuove, e
# alla fine spiega come metterle al posto delle vecchie.
#
# Si puo' cambiare dove stanno le cose con due variabili:
#   RUSCALINUX_REPO    il repository     (normalmente ~/ruscalinux-paperjet,
#                                         o ~/ruscalinux se c'e' solo quella)
#   RUSCALINUX_BACKUP  dove vanno i backup (normalmente ~/ruscalinux-backup)
# ---------------------------------------------------------------------------

set -e

# Il repository: la cartella che contiene .git (le altre cartelle, come
# ~/ruscalinux-paperplane, sono aggiunte con git worktree e le trova git).
if [ -n "$RUSCALINUX_REPO" ]; then
    REPO=$RUSCALINUX_REPO
elif [ -d "$HOME/ruscalinux-paperjet/.git" ]; then
    REPO=$HOME/ruscalinux-paperjet
else
    REPO=$HOME/ruscalinux
fi
DEST=${RUSCALINUX_BACKUP:-$HOME/ruscalinux-backup}
TENERE=30          # quanti backup tenere: i piu' vecchi si cancellano

errore() {
    echo "ERRORE: $*" >&2
    exit 1
}

# Il backup da usare: quello indicato, o l'ultimo.
scegli_backup() {
    if [ -n "$1" ]; then
        if [ -d "$DEST/$1" ]; then
            B="$DEST/$1"
        elif [ -d "$1" ]; then
            B="$1"
        else
            errore "non trovo il backup \"$1\" (guarda: $0 --elenco)"
        fi
    else
        B=$(ls -1d "$DEST"/20*/ 2> /dev/null | tail -n 1)
        B=${B%/}
        [ -n "$B" ] || errore "non c'e' nessun backup in $DEST"
    fi
}

# Controlla un backup: somme SHA256 e bundle leggibile da git.
verifica() {
    ( cd "$B" && sha256sum --quiet -c SHA256SUMS ) \
        || errore "il backup $B e' rovinato: le somme SHA256 non tornano"
    # git vuole un repository per controllare un bundle: uno vuoto, a parte,
    # cosi' funziona da qualunque cartella e anche se ~/ruscalinux e' rotto.
    local prova
    prova=$(mktemp -d)
    git init -q "$prova"
    if ! git -C "$prova" bundle verify -q "$B/repo.bundle" > /dev/null 2>&1; then
        rm -rf "$prova"
        errore "git non riesce a leggere $B/repo.bundle"
    fi
    rm -rf "$prova"
}


# --- --elenco ----------------------------------------------------------------

if [ "$1" = "--elenco" ]; then
    if ! ls -1d "$DEST"/20*/ > /dev/null 2>&1; then
        echo "Nessun backup in $DEST"
        exit 0
    fi
    echo "Backup in $DEST (il piu' recente in fondo):"
    for d in "$DEST"/20*/; do
        d=${d%/}
        printf '  %s   %6s   %s\n' "$(basename "$d")" \
            "$(du -sh "$d" | cut -f 1)" "$(head -n 1 "$d/cartelle.txt" 2> /dev/null)"
    done
    exit 0
fi


# --- --verifica ----------------------------------------------------------------

if [ "$1" = "--verifica" ]; then
    scegli_backup "$2"
    verifica
    echo "Backup a posto: $B"
    exit 0
fi


# --- --ripristina ----------------------------------------------------------------

if [ "$1" = "--ripristina" ]; then
    scegli_backup "$2"
    verifica

    # La cartella principale (quella con .git) e' la prima di cartelle.txt:
    # cosi' funziona anche con un backup di quando si chiamava ~/ruscalinux.
    PRINCIPALE=$(sed -n '2s/ [^ ]*$//p' "$B/cartelle.txt")
    NUOVO="$PRINCIPALE-ripristino"
    [ -e "$NUOVO" ] && errore "$NUOVO esiste gia': spostalo o cancellalo, poi riprova"

    echo "Ripristino da $B"
    echo "in $NUOVO (le cartelle di adesso non vengono toccate)"
    echo

    # 1. Il repository, con tutti i rami e i tag del bundle.
    #    La cartella principale torna sul suo ramo (paperjet) piu' sotto.
    RAMO_PRINCIPALE=$(sed -n '2s/.* //p' "$B/cartelle.txt")
    git init -q -b "$RAMO_PRINCIPALE" "$NUOVO"
    cp "$B/config" "$NUOVO/.git/config"
    git -C "$NUOVO" fetch -q --update-head-ok "$B/repo.bundle" 'refs/*:refs/*'

    # 2. Gli hook.
    tar -xzf "$B/hooks.tar.gz" -C "$NUOVO/.git/hooks"

    # 3. Le cartelle di lavoro, e in ognuna il lavoro non salvato.
    #    cartelle.txt ha una riga per cartella: percorso, ramo.
    tail -n +2 "$B/cartelle.txt" | while read -r percorso ramo; do
        nome=$(basename "$percorso")
        if [ "$percorso" = "$PRINCIPALE" ]; then
            dove="$NUOVO"
            git -C "$NUOVO" checkout -q -f "$ramo"
        else
            dove="$percorso-ripristino"
            [ -e "$dove" ] && errore "$dove esiste gia': spostalo o cancellalo, poi riprova"
            git -C "$NUOVO" worktree add -q "$dove" "$ramo"
        fi
        if [ -s "$B/non-salvato-$nome.patch" ]; then
            git -C "$dove" apply "$B/non-salvato-$nome.patch"
            echo "  $nome: rimesse le modifiche non salvate"
        fi
        if [ -s "$B/nuovi-$nome.tar.gz" ]; then
            tar -xzf "$B/nuovi-$nome.tar.gz" -C "$dove"
            echo "  $nome: rimessi i file nuovi"
        fi
        echo "  $dove  ->  ramo $ramo"
    done

    echo
    echo "Fatto. Controlla con:"
    echo "  cd $NUOVO && git log --oneline -3 && git status"
    echo
    echo "Per usare il ripristino al posto delle cartelle di adesso:"
    echo "  mv $PRINCIPALE $PRINCIPALE-rotto"
    tail -n +2 "$B/cartelle.txt" | while read -r percorso ramo; do
        [ "$percorso" = "$PRINCIPALE" ] && continue
        echo "  mv $percorso $percorso-rotto"
    done
    echo "  mv $NUOVO $PRINCIPALE"
    tail -n +2 "$B/cartelle.txt" | while read -r percorso ramo; do
        [ "$percorso" = "$PRINCIPALE" ] && continue
        echo "  mv $percorso-ripristino $percorso"
    done
    echo "  cd $PRINCIPALE && git worktree repair$(tail -n +2 "$B/cartelle.txt" | while read -r p r; do [ "$p" = "$PRINCIPALE" ] || printf ' %s' "$p"; done)"
    echo "  git worktree prune"
    exit 0
fi


# --- Backup ----------------------------------------------------------------------

FORZA=no
case "$1" in
    "")       ;;
    --forza)  FORZA=si ;;
    *)        errore "opzione sconosciuta: $1 (uso: $0 [--forza | --elenco | --verifica | --ripristina])" ;;
esac
[ -d "$REPO/.git" ] || errore "$REPO non e' un repository git"

# L'impronta dello stato di adesso: dove sono rami e tag, hook, e il lavoro
# non salvato di ogni cartella. Se e' uguale a quella dell'ultimo backup,
# non serve rifarlo (un backup pesa quanto tutta la storia del progetto).
impronta() {
    {
        git -C "$REPO" for-each-ref --format='%(refname) %(objectname)'
        ( cd "$REPO/.git/hooks" && ls | grep -v '\.sample$' | xargs -r sha256sum )
        git -C "$REPO" worktree list --porcelain | awk '/^worktree /{print substr($0,10)}' \
            | while read -r cartella; do
                echo "== $cartella"
                git -C "$cartella" diff --binary HEAD
                git -C "$cartella" ls-files --others --exclude-standard -z \
                    | ( cd "$cartella" && xargs -0 -r sha256sum )
            done
    } | sha256sum | cut -d ' ' -f 1
}
ADESSO=$(impronta)
ULTIMO=$(ls -1d "$DEST"/20*/ 2> /dev/null | tail -n 1)
if [ "$FORZA" = "no" ] && [ -n "$ULTIMO" ] && [ "$(cat "$ULTIMO/impronta" 2> /dev/null)" = "$ADESSO" ]; then
    echo "Niente di nuovo dall'ultimo backup ($(basename "$ULTIMO")): non lo rifaccio."
    echo "(Per farlo lo stesso: $0 --forza)"
    exit 0
fi

DATA=$(date +%Y-%m-%d_%H%M%S)
B="$DEST/$DATA"
mkdir -p "$B"

# Se qualcosa va storto a meta', niente backup a meta'.
trap 'rm -rf "$B"; echo "Backup NON fatto." >&2' ERR

cd "$REPO"

# 1. Tutta la storia: rami, tag, rami di GitHub.
git bundle create -q "$B/repo.bundle" --all 2> /dev/null

# 2. Configurazione e hook.
cp .git/config "$B/config"
( cd .git/hooks && ls | grep -v '\.sample$' | tar -czf "$B/hooks.tar.gz" -T - )

# 3. Le cartelle di lavoro: ~/ruscalinux e quelle aggiunte con git worktree.
{
    echo "$(git worktree list | wc -l) cartelle, $(git for-each-ref refs/heads | wc -l) rami, $(git tag | wc -l) tag"
    git worktree list --porcelain | awk '
        /^worktree / { p = substr($0, 10) }
        /^branch /   { b = $2; sub("refs/heads/", "", b); print p, b }
        /^detached/  { print p, "(staccata)" }'
} > "$B/cartelle.txt"

# 4. In ogni cartella: modifiche non ancora in un commit e file nuovi.
tail -n +2 "$B/cartelle.txt" | while read -r percorso ramo; do
    nome=$(basename "$percorso")
    git -C "$percorso" diff --binary HEAD > "$B/non-salvato-$nome.patch"
    : > "$B/nuovi-$nome.tar.gz"          # vuoto se non ci sono file nuovi
    if [ -n "$(git -C "$percorso" ls-files --others --exclude-standard)" ]; then
        git -C "$percorso" ls-files --others --exclude-standard -z \
            | tar -czf "$B/nuovi-$nome.tar.gz" -C "$percorso" --null -T -
    fi
done

echo "$ADESSO" > "$B/impronta"

# 5. Somme di controllo, e una prova che il bundle si legga.
( cd "$B" && sha256sum repo.bundle config hooks.tar.gz cartelle.txt non-salvato-* nuovi-* > SHA256SUMS )
verifica

trap - ERR

# I backup piu' vecchi oltre i primi $TENERE si cancellano.
ls -1d "$DEST"/20*/ | head -n -"$TENERE" | while read -r vecchio; do
    rm -rf "$vecchio"
done

echo "Backup fatto: $B ($(du -sh "$B" | cut -f 1))"
echo "  $(head -n 1 "$B/cartelle.txt")"
tail -n +2 "$B/cartelle.txt" | while read -r percorso ramo; do
    nome=$(basename "$percorso")
    cambi=$(git -C "$percorso" status --porcelain | wc -l)
    echo "  $percorso ($ramo): $cambi file non salvati in un commit"
done
