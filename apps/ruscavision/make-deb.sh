#!/bin/bash
# ---------------------------------------------------------------------------
# RuscaLinux — costruisce il pacchetto ruscavision (RuscaVision).
#
#   ./make-deb.sh
#
# Regole delle specifiche delle RuscaLinux OS Apps: un solo .deb in
# build-deb/ con suffisso -ruscalinux e SHA256SUMS accanto; Python puro,
# quindi Architecture: all; versione = VERSION di release.conf.
# Il programma usa GTK con GStreamer per guardare i canali e il comando
# ffmpeg di Debian per registrarli. È l'unica RuscaLinux OS App che usa
# internet (specifiche, sezioni 1.11 e 11): la rete sta solo in tv_net.py,
# e questo script si rifiuta di costruire se un altro modulo la usa.
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

VER="2.00.0"
PKG="ruscavision"
NAME="RuscaVision"
APP_ID="org.ruscalinux.RuscaVision"
ARCH="all"
MAINT="Nunzio Curcuruto <info@ruscalinux.org>"
HOMEPAGE="https://www.ruscalinux.org/"
# Le lingue sono i file di lang/ (specifiche, sezione 9.1): per aggiungerne
# una basta aggiungere il suo file. en.json e it.json sono obbligatori; l'inglese va per primo (testi
# predefiniti di menu e metainfo).
LANGS="en $(cd lang && ls -1 -- *.json | sed 's/\.json$//' | grep -vx en | sort | tr '\n' ' ')"
SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(date +%s)}"
FILES="ruscavision.py tv_store.py tv_net.py rusca_record.py rusca_dvb.py rusca_player.py"

die() { echo "ERRORE: $*" >&2; exit 1; }
for l in en it; do [ -f "lang/$l.json" ] || die "manca lang/$l.json"; done
for f in $FILES style.css "$PKG.svg" "$PKG-symbolic.svg" docs/MANUAL_it.md docs/MANUAL_en.md; do
    [ -e "$f" ] || die "manca $f"
done
# style.css è identico in tutti i tool: si cambia una volta e si copia.
[ ! -f ../ruscavox/style.css ] || cmp -s style.css ../ruscavox/style.css \
    || die "style.css non è identico a quello degli altri tool (copialo da ../ruscavox/)"
# La rete solo in tv_net.py (specifiche, sezione 11).
for f in ruscavision.py tv_store.py rusca_record.py rusca_dvb.py rusca_player.py; do
    ! grep -qE '^\s*(import|from)\s+(urllib|http|socket|requests|ssl)\b' "$f" \
        || die "$f usa un modulo di rete: la rete sta solo in tv_net.py"
done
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
GenericName=Internet TV
Exec=$PKG
Icon=$APP_ID
Terminal=false
Categories=GNOME;GTK;AudioVideo;Video;TV;Player;X-RuscaLinux-Apps;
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
$PKG \\- watch and record free TV channels from all over the world
.SH SYNOPSIS
.B $PKG
.SH DESCRIPTION
RuscaVision is a GNOME application that plays the free-to-air TV channels that broadcasters stream on the internet (HLS, MPEG-TS over HTTP, RTSP, RTMP), records them with ffmpeg for personal use without re-encoding, and lets the user add other streams by hand or import M3U lists. The default list is Free-TV (https://github.com/Free-TV/IPTV), downloaded only after the user asks for it and kept in ~/.cache/ruscavision for use without network. With a DVB-T or DVB-T2 tuner it also searches digital terrestrial channels with dvbv5-scan and plays and records them with dvbv5-zap (dvb-tools); the channels are kept in ~/.local/share/ruscavision/dvb-channels.conf. Playback uses GTK and GStreamer. Recordings go to ~/Videos/RuscaVision unless another folder is chosen; own channels, favourites and scheduled recordings are in ~/.local/share/ruscavision.
.SH SEE ALSO
/usr/share/doc/$PKG/MANUAL_en.md.gz
.SH AUTHOR
Nunzio Curcuruto <info@ruscalinux.org>
MANPAGE

cat > "$DOC/copyright" <<'COPYRIGHT'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: RuscaVision
Upstream-Contact: Nunzio Curcuruto <info@ruscalinux.org>
Source: https://www.ruscalinux.org/

Files: *
Copyright: 2026 Nunzio Curcuruto
License: GPL-3+
Comment: Design, specifications and testing by the author; code written
 with the assistance of AI tools. See NOTA-IA.md in the RuscaLinux repository.
 No channel list is included: the Free-TV list
 (https://github.com/Free-TV/IPTV) is downloaded at run time, only when the
 user asks for it. Playback uses GStreamer, recording the ffmpeg command,
 both from Debian.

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

  * Primo rilascio: canali TV gratuiti di tutto il mondo dall'elenco
    di Free-TV, scaricato solo quando l'utente lo chiede.
  * Registrazione con ffmpeg, senza ricodifica (MKV o MPEG-TS), subito
    o programmata.
  * Digitale terrestre (DVB-T e DVB-T2) con un sintonizzatore: ricerca
    dei canali, visione e registrazione, anche insieme sullo stesso canale.
  * Loghi dei canali.
  * Canali aggiunti a mano, importati ed esportati in M3U; preferiti.
  * Interfaccia in 26 lingue; icona e icona simbolica.

 -- $MAINT  $(LC_ALL=C date -Ru -d "@$SOURCE_DATE_EPOCH")
CHANGELOG

cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: $PKG
Version: $VER
Section: video
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0 (>= 4.18), gir1.2-adw-1 (>= 1.7), gir1.2-gdkpixbuf-2.0, gir1.2-gstreamer-1.0, python3-gst-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-gtk4, ca-certificates, ffmpeg
Recommends: gstreamer1.0-plugins-bad, gstreamer1.0-libav, iso-codes, dvb-tools, dtv-scan-tables
Maintainer: $MAINT
Homepage: $HOMEPAGE
Installed-Size: $(du -sk "$ROOT/usr" | cut -f1)
Description: watch and record free TV channels from all over the world
 RuscaVision is a GNOME application that plays the free-to-air TV channels
 that broadcasters stream on the internet, records them on this computer
 for personal use (the stream is copied, not re-encoded) and lets the user
 add other streams by hand or from M3U lists. The default channel list is
 Free-TV, downloaded only when the user asks for it. With a DVB-T or
 DVB-T2 tuner it also searches, plays and records digital terrestrial
 channels (dvb-tools). No telemetry: the only connections are to the
 channel lists, the channel logos and the channels being watched or
 recorded.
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
