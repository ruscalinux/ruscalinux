#!/bin/bash
# Prova completa dell'Editor di RuscaWriter sulla macchina RuscaLinux
# RuscaLinux OS Apps 2.00.0 — Copyright (C) 2026 Nunzio Curcuruto — GPL-3.0-or-later
#
# Si lancia dalla cartella del banco, anche da una chiavetta:
#   bash prova-editor.sh              tutti i passi, due giri per lettura
#   bash prova-editor.sh --gpu        con la scheda grafica
#   bash prova-editor.sh --veloce     solo i 6 passi inglesi, un giro (pochi minuti)
#   bash prova-editor.sh --giri 1     un giro solo per lettura
#
# Alla fine tutto quello che serve sta in una cartella e in un archivio
# nella cartella personale: ~/prova-editor-<data>.tar.gz

set -u -o pipefail
QUI="$(cd "$(dirname "$0")" && pwd)"
BANCO="$QUI/bench.py"
GPU=""
FILTRO=""
GIRI=2
while [ $# -gt 0 ]; do
    case "$1" in
        --gpu) GPU="--gpu" ;;
        --veloce) FILTRO="--filtro en-"; GIRI=1 ;;
        --giri) shift; GIRI="${1:-2}" ;;
        -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
        *) echo "Opzione sconosciuta: $1"; exit 1 ;;
    esac
    shift
done

DATA="$(date +%Y%m%d-%H%M)"
OUT="$HOME/prova-editor-$DATA"
mkdir -p "$OUT"
LOG="$OUT/registro.txt"
say() { echo "$@" | tee -a "$LOG"; }

say "== Prova dell'Editor di RuscaWriter — $(date '+%d/%m/%Y %H:%M')"
say "Pacchetto: $(dpkg-query -W -f='${Package} ${Version}' ruscawriter-ruscalinux 2>/dev/null || echo 'non trovato')"
say "Processore: $(nproc) core; memoria: $(free -g | awk '/^Mem/{print $2}') GB; opzioni: ${GPU:-cpu} ${FILTRO:-tutti i passi}, giri: $GIRI"

# 1. controlli senza modello
if [ ! -d /usr/share/ruscawriter/lang/editor ] && [ ! -d "$QUI/../../apps/ruscawriter/lang/editor" ]; then
    say "ERRORE: il RuscaWriter installato non ha l'Editor guidato."
    say "Installa il pacchetto della consegna 0008 e riprova."
    exit 1
fi
APPDIR=/usr/share/ruscawriter
[ -d "$QUI/../../apps/ruscawriter/src" ] && APPDIR="$QUI/../../apps/ruscawriter"
TROVATI="$(python3 -c "import sys; sys.path.insert(0, '$APPDIR/src/ruscawriter')
import rusca_engine as e
print(e.find_binary() or '')
ms = e.find_models()
print(next((m for m in ms if 'gemma-4' in m.lower() or 'gemma4' in m.lower()), ms[0] if ms else ''))" 2>/dev/null)"
MOTORE="$(echo "$TROVATI" | sed -n 1p)"
MODELLO="$(echo "$TROVATI" | sed -n 2p)"
if [ -z "${BANCO_FINTO:-}" ]; then
    [ -n "$MOTORE" ] || { say "ERRORE: manca il motore (pacchetto ruscallama-engine)."; exit 1; }
    [ -n "$MODELLO" ] || { say "ERRORE: nessun modello: importane uno con RuscaModels."; exit 1; }
fi
say "Motore: $MOTORE"
say "Modello: $MODELLO"
say ""
say "== 1. Controllo di passi e guida (senza modello)"
if ! python3 "$BANCO" controlla 2>&1 | tee -a "$LOG"; then
    say "ERRORE: il controllo non è passato; mandami $LOG"
    exit 1
fi

# 2. le letture con il modello vero
CARTELLE_BASE=()
CARTELLE_GUIDATA=()
for giro in $(seq 1 "$GIRI"); do
    for pl in base guidata; do
        dir="$OUT/$pl-giro$giro"
        say ""
        say "== 2. Lettura $pl, giro $giro di $GIRI ($(date +%H:%M))"
        if ! python3 "$BANCO" esegui --pipeline "$pl" $GPU $FILTRO \
                --uscita "$dir" ${BANCO_FINTO:+--finto $BANCO_FINTO} 2>&1 | tee -a "$LOG"; then
            say "ERRORE nella lettura $pl; mandami $LOG"
            exit 1
        fi
        if [ "$pl" = base ]; then CARTELLE_BASE+=("$dir"); else CARTELLE_GUIDATA+=("$dir"); fi
    done
done

# 3. il confronto, giro per giro
say ""
say "== 3. Confronto"
for i in "${!CARTELLE_BASE[@]}"; do
    say ""
    say "-- giro $((i + 1)): base contro guidata"
    python3 "$BANCO" confronta "${CARTELLE_BASE[$i]}" "${CARTELLE_GUIDATA[$i]}" 2>&1 | tee -a "$OUT/confronto.txt" "$LOG"
done

# 4. l'archivio da portare via
ARCH="$HOME/prova-editor-$DATA.tar.gz"
tar -czf "$ARCH" -C "$HOME" "prova-editor-$DATA"
say ""
say "== Fatto ($(date +%H:%M))."
say "Il confronto è in $OUT/confronto.txt"
say "Mandami questo file (contiene tutto): $ARCH"
