#!/bin/bash
# ---------------------------------------------------------------------------
# RuscaLinux — costruisce il pacchetto ruscallisse (RuscaLLisse).
#
#   ./make-deb.sh
#
# Regole delle specifiche: un solo .deb in build-deb/ con suffisso
# -ruscalinux e SHA256SUMS accanto, versione = VERSION di release.conf,
# Architecture: all. I motori sono i pacchetti ruscavosk-engine,
# ruscallama-engine e ruscapiper-engine, compilati dal sorgente.
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")"

VER="2.00.0"
PKG="ruscallisse"
NAME="RuscaLLisse"
APP_ID="org.ruscalinux.RuscaLLisse"
ARCH="all"
DEBVER="${VER}"
MAINT="Nunzio Curcuruto <info@ruscalinux.org>"
HOMEPAGE="https://www.ruscalinux.org/"
LANGS="en $(cd lang && ls -1 -- *.json | sed 's/\.json$//' | grep -vx en | sort | tr '\n' ' ')"
FILES="rusca_models.py ruscallisse.py conversation.py entity.py knowledge.py face.py speech_text.py rusca_vosk.py rusca_piper.py rusca_engine.py rusca_markdown.py markdown_it_mark.py"

die() { echo "ERRORE: $*" >&2; exit 1; }
for l in en it; do [ -f "lang/$l.json" ] || die "manca lang/$l.json"; done
for f in $FILES style.css "$PKG.svg" "$PKG-symbolic.svg" pronunce.tsv entities/ellittica.md \
         docs/MANUAL_it.md docs/MANUAL_en.md volto/base.png volto/volto3d.json; do
    [ -e "$f" ] || die "manca $f"
done
# Il volto 3D (sezione 1.7.8): ogni immagine nominata da volto3d.json deve
# esserci (le genera branding/generators/ruscallisse-volto-3d/).
python3 - <<'PYEOF' || die "mancano immagini del volto (genera_volto_3d.py)"
import json, os, sys
d = json.load(open("volto/volto3d.json"))
nomi = [d["base"], d["testa"]["file"]]
for o in d["occhi"].values():
    nomi += [o["bulbo"]] + o["chiuso"] + o.get("strana", []) + ([o["aperto"]] if "aperto" in o else [])
for o in d["sopracciglia"].values():
    nomi += o["file"]
for f in d["bocca"]["forme"]:
    nomi += f["file"]
manca = [n for n in nomi if not os.path.exists(os.path.join("volto", n))]
print("\n".join(manca), file=sys.stderr)
sys.exit(1 if manca else 0)
PYEOF
# L'identità completa di Ellittica (sezioni 1.7.5 e 1.7.11): i suoi ricordi
# e la sua biblioteca di schede.
ls memories/ellittica/*.md >/dev/null 2>&1 || die "mancano i ricordi di Ellittica"
ls libraries/ellittica/schede/*.md >/dev/null 2>&1 || die "manca la biblioteca di Ellittica"
# rusca_models.py (dove stanno i modelli) è identico in tutte le app: si
# cambia in RuscaModels e si copia.
[ ! -f ../ruscamodels/rusca_models.py ] || cmp -s rusca_models.py ../ruscamodels/rusca_models.py \
    || { echo "ERRORE: rusca_models.py non è identico a ../ruscamodels/rusca_models.py (copialo da lì)." >&2; exit 1; }
grep -q "^APP_VERSION = \"$VER\"" "$PKG.py" || die "APP_VERSION in $PKG.py diversa da $VER"
if [ -f ../../release.conf ]; then
    grep -q "^VERSION=\"\?$VER\"\?" ../../release.conf || die "VER diversa da VERSION di release.conf"
fi
for f in rusca_engine.py rusca_markdown.py markdown_it_mark.py style.css; do
    cmp -s "$f" "../ruscallama/$f" || die "$f non è identico a quello di RuscaLLama"
done
command -v dpkg-deb >/dev/null || die "serve dpkg-deb (pacchetto dpkg)"
python3 -m py_compile $FILES || die "errore di sintassi Python"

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
    data = load(code)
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
mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE/lang" "$SHARE/entities" "$DOC" \
         "$ROOT/usr/share/applications" "$ROOT/usr/share/metainfo" \
         "$ROOT/usr/share/icons/hicolor/scalable/apps" \
         "$ROOT/usr/share/icons/hicolor/symbolic/apps"
for f in $FILES; do install -m 644 "$f" "$SHARE/$f"; done
chmod 755 "$SHARE/$PKG.py"
install -m 644 style.css "$PKG.svg" pronunce.tsv "$SHARE/"
install -m 644 entities/*.md "$SHARE/entities/"
install -d "$SHARE/volto"
install -m 644 volto/*.png volto/volto3d.json "$SHARE/volto/"
install -d "$SHARE/memories/ellittica" "$SHARE/libraries/ellittica/schede"
install -m 644 memories/ellittica/*.md "$SHARE/memories/ellittica/"
install -m 644 libraries/ellittica/schede/*.md "$SHARE/libraries/ellittica/schede/"
for c in $LANGS; do install -m 644 "lang/$c.json" "$SHARE/lang/"; done
ln -s "../share/$PKG/$PKG.py" "$ROOT/usr/bin/$PKG"
install -m 644 "$PKG.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"
install -m 644 "$PKG-symbolic.svg" "$ROOT/usr/share/icons/hicolor/symbolic/apps/$APP_ID-symbolic.svg"
for f in docs/*.md; do gzip -9n -c "$f" > "$DOC/$(basename "$f").gz"; done

cat > "$ROOT/usr/share/applications/$APP_ID.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=$NAME
GenericName=Voice Conversation
Exec=$PKG
Icon=$APP_ID
Terminal=false
Categories=GNOME;GTK;Education;X-RuscaLabs;
StartupNotify=true
StartupWMClass=$APP_ID
$(cat "$TMP/desktop")
DESKTOP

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
  <content_rating type="oars-1.1"/>
  <releases>
    <release version="$DEBVER" date="$(date +%Y-%m-%d)"/>
  </releases>
</component>
METAINFO

cat > "$DOC/copyright" <<COPYRIGHT
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: RuscaLLisse
Source: https://github.com/ruscalinux/ruscalinux
Comment: Design, specifications and testing by the author; code written with
 the assistance of AI tools. See NOTA-IA.md in the RuscaLinux repository.
 The speech engines are separate packages (ruscavosk-engine,
 ruscapiper-engine, ruscallama-engine), with their own copyright files.

Files: *
Copyright: 2026 Nunzio Curcuruto <info@ruscalinux.org>
License: GPL-3.0-or-later
 On Debian systems the full text is in /usr/share/common-licenses/GPL-3.

Files: usr/share/ruscallisse/markdown_it_mark.py
Copyright: 2014-2015 Vitaly Puzrin, Alex Kocharin; ExecutableBookProject
License: Expat
COPYRIGHT

SIZE=$(du -sk "$ROOT" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: $PKG
Version: $DEBVER
Section: sound
Priority: optional
Architecture: $ARCH
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.18), gir1.2-adw-1 (>= 1.7), python3-markdown-it (>= 3.0), python3-mdit-py-plugins (>= 0.4), python3-linkify-it (>= 2.0), pipewire-bin, ruscallama-engine, ruscavosk-engine, ruscapiper-engine
Recommends: ruscamodels
Maintainer: $MAINT
Homepage: $HOMEPAGE
Description: Voice conversation with a digital entity
 Talk aloud with Ellittica, a 1920s silent-film actress returned as a
 digital entity made of words, who knows the history of artificial
 intelligence and the theories of consciousness and explains things
 simply. She has her own memories and a library of study notes, searched
 at every question. Only her face is on screen: nothing is
 written and the conversation is not saved. Listens with Vosk, thinks with
 ruscallama-engine on 127.0.0.1, speaks with Piper. Everything stays on the
 computer.
CONTROL

dpkg-deb --root-owner-group -Zxz --build "$ROOT" "$OUT/${PKG}-ruscalinux_${DEBVER}_${ARCH}.deb" >/dev/null
( cd "$OUT" && sha256sum -- *.deb > SHA256SUMS )
ls -la "$OUT"
