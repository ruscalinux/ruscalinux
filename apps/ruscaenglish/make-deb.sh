#!/bin/bash
# ---------------------------------------------------------------------------
# RuscaLinux — costruisce il pacchetto ruscaenglish (RuscaEnglish).
#
#   ./make-deb.sh
#
# Regole delle specifiche delle RuscaLinux OS Apps: un solo .deb in
# build-deb/ con suffisso -ruscalinux e SHA256SUMS accanto; Python puro,
# quindi Architecture: all; versione = VERSION di release.conf.
# Il programma usa whisper-cli di ruscawhisper-engine (whisper.cpp),
# componente esterno MIT, il comando ffmpeg di Debian e GStreamer (Debian)
# per ascoltare le frasi. rusca_whisper.py e style.css sono copie identiche
# di quelli di RuscaVox, rusca_models.py di quello di RuscaModels.
# Facoltativi: Vosk (ruscavosk-engine) e pw-record (pipewire-bin) per
# ripetere a voce, llama-server (ruscallama-engine) per tradurre la frase;
# rusca_vosk.py è la copia di quello di RuscaMark, rusca_engine.py di
# quello di RuscaTranslator. «La stanza» usa anche ruscapiper-engine (le
# voci dei personaggi) e i dati di stanza/ (personaggi, notti, espressioni).
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

VER="2.00.0"
PKG="ruscaenglish"
NAME="RuscaEnglish"
APP_ID="org.ruscalinux.RuscaEnglish"
ARCH="all"
MAINT="Nunzio Curcuruto <info@ruscalinux.org>"
HOMEPAGE="https://www.ruscalinux.org/"
# Le lingue sono i file di lang/ (specifiche, sezione 9.1): per aggiungerne
# una basta aggiungere il suo file. en.json e it.json sono obbligatori; l'inglese va per primo (testi
# predefiniti di menu e metainfo).
LANGS="en $(cd lang && ls -1 -- *.json | sed 's/\.json$//' | grep -vx en | sort | tr '\n' ' ')"
SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(date +%s)}"
FILES="rusca_models.py ruscaenglish.py rusca_listen.py listen_player.py rusca_whisper.py
       english_media.py english_voice.py english_translate.py rusca_vosk.py rusca_engine.py
       stanza_world.py stanza_script.py stanza_voice.py stanza_ui.py"

die() { echo "ERRORE: $*" >&2; exit 1; }
for l in en it; do [ -f "lang/$l.json" ] || die "manca lang/$l.json"; done
for f in $FILES style.css "$PKG.svg" "$PKG-symbolic.svg" docs/MANUAL_it.md docs/MANUAL_en.md; do
    [ -e "$f" ] || die "manca $f"
done
# rusca_models.py (dove stanno i modelli) è identico in tutte le app: si
# cambia in RuscaModels e si copia.
[ ! -f ../ruscamodels/rusca_models.py ] || cmp -s rusca_models.py ../ruscamodels/rusca_models.py \
    || { echo "ERRORE: rusca_models.py non è identico a ../ruscamodels/rusca_models.py (copialo da lì)." >&2; exit 1; }
# rusca_whisper.py e style.css sono quelli di RuscaVox: si cambiano lì e si copiano.
for f in rusca_whisper.py style.css; do
    [ ! -f "../ruscavox/$f" ] || cmp -s "$f" "../ruscavox/$f" \
        || die "$f non è identico a ../ruscavox/$f (copialo da lì)."
done
# rusca_vosk.py è quello di RuscaMark, rusca_engine.py quello di RuscaTranslator.
[ ! -f ../ruscamark/rusca_vosk.py ] || cmp -s rusca_vosk.py ../ruscamark/rusca_vosk.py \
    || die "rusca_vosk.py non è identico a ../ruscamark/rusca_vosk.py (copialo da lì)."
[ ! -f ../ruscatranslator/rusca_engine.py ] || cmp -s rusca_engine.py ../ruscatranslator/rusca_engine.py \
    || die "rusca_engine.py non è identico a ../ruscatranslator/rusca_engine.py (copialo da lì)."
grep -q "^APP_VERSION = \"$VER\"" "$PKG.py" || die "APP_VERSION in $PKG.py diversa da $VER"
command -v dpkg-deb >/dev/null || die "serve dpkg-deb (pacchetto dpkg)"
python3 -m py_compile $(for f in $FILES; do case $f in *.py) echo "$f";; esac; done) \
    || die "errore di sintassi Python"

OUT="build-deb"
rm -rf "$OUT"
mkdir -p "$OUT"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"; find . -name __pycache__ -type d -prune -exec rm -rf {} +' EXIT
ROOT="$TMP/root"
SHARE="$ROOT/usr/share/$PKG"
DOC="$ROOT/usr/share/doc/$PKG"

# ── Traduzioni: stesse chiavi e segnaposto di en.json; testi per .desktop
#    e metainfo presi da lang/ (una sola fonte) ──────────────────────────────
python3 - "$TMP" $LANGS <<'PYCHECK' || die "traduzioni incomplete (vedi sopra)"
import json, re, sys
from xml.sax.saxutils import escape
out, codes = sys.argv[1], sys.argv[2:]
load = lambda c: json.load(open(f"lang/{c}.json", encoding="utf-8"))
ref, problems = load("en"), []
rows = {"desktop": [], "summary": [], "description": []}
fields = lambda v: sorted(re.findall(r"{(\w+)}", v))
for code in codes:
    try:
        data = load(code)
    except (OSError, ValueError) as err:
        problems.append(f"{code}: {err}")
        continue
    problems += [f"{code}: manca {k}" for k in ref if k not in data]
    problems += [f"{code}: chiave sconosciuta {k}" for k in data if k not in ref]
    problems += [f"{code}: segnaposto diversi in {k}" for k in ref
                 if k in data and fields(data[k]) != fields(ref[k])]
    t = lambda k: data.get(k, ref[k])
    sfx = "" if code == "en" else f"[{code}]"
    lang = "" if code == "en" else f' xml:lang="{code}"'
    rows["desktop"] += [f"Comment{sfx}={t('app_summary')}", f"Keywords{sfx}={t('desktop_keywords')}"]
    rows["summary"].append(f"  <summary{lang}>{escape(t('app_summary'))}</summary>")
    rows["description"].append(f"    <p{lang}>{escape(t('app_description'))}</p>")
if problems:
    sys.exit("\n".join(problems))
for name, lines in rows.items():
    open(f"{out}/{name}", "w", encoding="utf-8").write("\n".join(lines) + "\n")
PYCHECK

# ── File ─────────────────────────────────────────────────────────────────────
mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE/lang" "$DOC" \
         "$ROOT/usr/share/applications" "$ROOT/usr/share/metainfo" \
         "$ROOT/usr/share/man/man1" \
         "$ROOT/usr/share/icons/hicolor/scalable/apps" \
         "$ROOT/usr/share/icons/hicolor/symbolic/apps"
for f in $FILES; do
    if [ -d "$f" ]; then
        mkdir -p "$SHARE/$f"
        install -m 644 "$f"/*.json "$SHARE/$f/"
    else
        install -m 644 "$f" "$SHARE/$f"
    fi
done
# «La stanza»: personaggi, trama delle notti, espressioni.
mkdir -p "$SHARE/stanza/personaggi"
install -m 644 stanza/*.json "$SHARE/stanza/"
install -m 644 stanza/personaggi/*.md "$SHARE/stanza/personaggi/"
chmod 755 "$SHARE/$PKG.py"
install -m 644 style.css "$PKG.svg" "$SHARE/"
for c in $LANGS; do install -m 644 "lang/$c.json" "$SHARE/lang/"; done
# Il comando e' un collegamento: il programma trova lang/, style.css e i
# moduli accanto a se' con os.path.realpath(__file__).
ln -s "../share/$PKG/$PKG.py" "$ROOT/usr/bin/$PKG"
install -m 644 "$PKG.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"
install -m 644 "$PKG-symbolic.svg" "$ROOT/usr/share/icons/hicolor/symbolic/apps/$APP_ID-symbolic.svg"
for f in docs/*.md; do gzip -9n -c "$f" > "$DOC/$(basename "$f").gz"; done

{
cat <<DESKTOP
[Desktop Entry]
Type=Application
Name=$NAME
GenericName=Listening Practice
Exec=$PKG %f
Icon=$APP_ID
Terminal=false
Categories=GNOME;GTK;Education;Languages;X-RuscaLabs;
MimeType=video/mp4;video/x-matroska;video/webm;video/quicktime;video/x-msvideo;video/mpeg;video/ogg;audio/mpeg;audio/mp4;audio/ogg;audio/x-vorbis+ogg;audio/x-opus+ogg;audio/flac;audio/x-wav;
StartupNotify=true
StartupWMClass=$APP_ID
DESKTOP
cat "$TMP/desktop"
} > "$ROOT/usr/share/applications/$APP_ID.desktop"
sed -i '/^$/d' "$ROOT/usr/share/applications/$APP_ID.desktop"

cat > "$ROOT/usr/share/metainfo/$APP_ID.metainfo.xml" <<METAINFO
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>$APP_ID</id>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>GPL-3.0-or-later</project_license>
  <name>$NAME</name>
$(cat "$TMP/summary")
  <developer id="org.ruscalinux">
    <name>Nunzio Curcuruto</name>
  </developer>
  <description>
$(cat "$TMP/description")
  </description>
  <launchable type="desktop-id">$APP_ID.desktop</launchable>
  <url type="homepage">$HOMEPAGE</url>
  <url type="bugtracker">https://github.com/ruscalinux/ruscalinux/issues</url>
  <provides>
    <binary>$PKG</binary>
  </provides>
  <branding>
    <color type="primary" scheme_preference="light">#f8d7e6</color>
    <color type="primary" scheme_preference="dark">#2d0a1d</color>
  </branding>
  <requires>
    <display_length compare="ge">360</display_length>
  </requires>
  <content_rating type="oars-1.1"/>
  <releases>
    <release version="$VER" date="$(date -u -d "@$SOURCE_DATE_EPOCH" +%Y-%m-%d)"/>
  </releases>
</component>
METAINFO

cat <<MANPAGE | gzip -9n > "$ROOT/usr/share/man/man1/$PKG.1.gz"
.TH $(echo "$PKG" | tr a-z A-Z) 1 "$(LC_ALL=C date -u -d "@$SOURCE_DATE_EPOCH" '+%B %Y')" "$NAME $VER" "RuscaLinux OS Apps"
.SH NAME
$PKG \\- listen to English one sentence at a time
.SH SYNOPSIS
.B $PKG
[\\fIFILE\\fR]
.SH DESCRIPTION
RuscaEnglish is a GNOME application for learning English without the network. Its first part is intensive listening: it transcribes a video or an audio in English with whisper-cli from ruscawhisper-engine (whisper.cpp), splits the speech into sentences and plays them one at a time with GStreamer, also slowed down without changing the pitch of the voice. The user writes what they heard and compares it with the real sentence, word by word. The transcription and the results are saved for each file in ~/.local/share/ruscaenglish/. If FILE is given, it is opened at start. It uses the Whisper models imported with RuscaModels (~/.local/share/ruscalinux/models/whisper). It opens no network connection.
.SH SEE ALSO
/usr/share/doc/$PKG/MANUAL_en.md.gz
.SH AUTHOR
Nunzio Curcuruto <info@ruscalinux.org>
MANPAGE

cat > "$DOC/copyright" <<'COPYRIGHT'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: RuscaEnglish
Upstream-Contact: Nunzio Curcuruto <info@ruscalinux.org>
Source: https://www.ruscalinux.org/

Files: *
Copyright: 2026 Nunzio Curcuruto
License: GPL-3+
Comment: Design, specifications and testing by the author; code written
 with the assistance of AI tools. See NOTA-IA.md in the RuscaLinux repository.
 The speech recognition engine is whisper.cpp (MIT), packaged separately as
 ruscawhisper-engine; ffmpeg and GStreamer are the Debian packages.

License: GPL-3+
 This program is free software: you can redistribute it and/or modify it
 under the terms of the GNU General Public License as published by the Free
 Software Foundation, either version 3 of the License, or (at your option)
 any later version.
 .
 This program is distributed in the hope that it will be useful, but WITHOUT
 ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 more details.
 .
 On Debian systems, the complete text of the GNU General Public License
 version 3 can be found in "/usr/share/common-licenses/GPL-3".

COPYRIGHT
cat <<CHANGELOG | gzip -9n > "$DOC/changelog.gz"
$PKG ($VER) unstable; urgency=medium

  * Primo rilascio: l'ascolto intensivo. Un video o un audio in inglese
    trascritto con ruscawhisper-engine e diviso in frasi; ogni frase si
    ascolta da sola, anche rallentata (0,75× e 0,9×) senza cambiare
    l'altezza della voce (GStreamer, scaletempo).
  * Dettato: si scrive quello che si è sentito e si confronta con la frase
    vera, parola per parola; contrazioni e forme ridotte (gonna, wanna,
    I'm) contano come la forma piena, i numeri anche in lettere; parole
    che suonano uguali ed errori di battitura sono «quasi».
  * Lavoro salvato per ogni file: trascrizione, frase a cui si era
    arrivati, risultati. Nessuna rete.
  * Interfaccia nelle 26 lingue; icona e icona simbolica.
  * Dettato in tre modalità: parole libere (predefinita: una parola o un
    gruppo in qualunque punto della frase), parole in sequenza, dettato
    completo. Aiuti «Prima lettera» e «Scopri parola», «Ricomincia»; le
    parole trovate restano salvate per frase e modalità. Nel dettato
    completo le parole in più abbassano il punteggio.
  * Cambiando trascrizione i risultati di quella vecchia si mettono da
    parte e tornano se la si riprende.
  * La stanza si usa anche senza modelli: scene incluse da leggere, quiz,
    risposta scritta salvata senza correzione; la tappa a voce serve solo
    con Vosk e il modello linguistico. Se la sintesi delle voci fallisce,
    la scena si legge. Un'espressione si conta come imparata solo se la
    risposta del quiz è giusta.
  * Il video del file sopra la frase, fermo sulla prima immagine e in
    movimento mentre la frase suona (anche rallentata); si spegne nelle
    Preferenze, per esempio se ha i sottotitoli nell'immagine.

 -- $MAINT  $(LC_ALL=C date -Ru -d "@$SOURCE_DATE_EPOCH")
CHANGELOG

cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: $PKG
Version: $VER
Section: education
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.18), gir1.2-adw-1 (>= 1.7), gir1.2-gstreamer-1.0, python3-gst-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, ruscawhisper-engine (>= $VER), ffmpeg
Recommends: gstreamer1.0-libav, gstreamer1.0-pipewire, gstreamer1.0-gtk4, ruscamodels, ruscavosk-engine, pipewire-bin
Suggests: ruscallama-engine, ruscapiper-engine
Maintainer: $MAINT
Homepage: $HOMEPAGE
Installed-Size: $(du -sk "$ROOT/usr" | cut -f1)
Description: listen to English one sentence at a time
 RuscaEnglish is a GNOME application for learning English without the
 network. Open a video or an audio in English: whisper.cpp splits the
 speech into sentences, you listen to them one at a time, also slowed down
 without changing the voice, write what you heard and compare it with the
 real sentence, word by word. The work on each file is saved. Nothing
 leaves the machine.
CONTROL
find "$ROOT" -type d -exec chmod 755 {} +

DEB="${PKG}-ruscalinux_${VER}_${ARCH}.deb"
dpkg-deb --root-owner-group --build "$ROOT" "$OUT/$DEB" >/dev/null
( cd "$OUT" && sha256sum "$DEB" > SHA256SUMS )
echo "Pronto: $OUT/$DEB"
if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "$ROOT/usr/share/applications/$APP_ID.desktop" || true
fi
if command -v appstreamcli >/dev/null 2>&1; then
    appstreamcli validate --no-net "$ROOT/usr/share/metainfo/$APP_ID.metainfo.xml" >/dev/null \
        || appstreamcli validate --no-net "$ROOT/usr/share/metainfo/$APP_ID.metainfo.xml" || true
fi
