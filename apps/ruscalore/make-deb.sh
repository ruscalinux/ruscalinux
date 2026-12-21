#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
VER="2.00.0"
PKG="ruscalore"
mkdir -p build-deb
ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
install -d "$ROOT/DEBIAN" "$ROOT/usr/share/$PKG" "$ROOT/usr/share/doc/$PKG"
install -m 644 *.py style.css "$ROOT/usr/share/$PKG/"
cp -r lang library "$ROOT/usr/share/$PKG/"
chmod 755 "$ROOT/usr/share/$PKG/ruscalore.py"
install -d "$ROOT/usr/bin" "$ROOT/usr/share/applications" "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/icons/hicolor/symbolic/apps"
ln -s /usr/share/ruscalore/ruscalore.py "$ROOT/usr/bin/ruscalore"
install -m 644 ruscalore.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/org.ruscalinux.RuscaLore.svg"
install -m 644 ruscalore-symbolic.svg "$ROOT/usr/share/icons/hicolor/symbolic/apps/org.ruscalinux.RuscaLore-symbolic.svg"
cat > "$ROOT/usr/share/applications/org.ruscalinux.RuscaLore.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=RuscaLore
Comment=Local cultural knowledge laboratory
Comment[it]=Laboratorio locale di conoscenza culturale
Exec=ruscalore
Icon=org.ruscalinux.RuscaLore
Terminal=false
Categories=GNOME;GTK;Education;X-RuscaLinux-Labs;
StartupWMClass=org.ruscalinux.RuscaLore
EOF

install -Dm644 docs/org.ruscalinux.RuscaLore.metainfo.xml "$ROOT/usr/share/metainfo/org.ruscalinux.RuscaLore.metainfo.xml"
cat > "$ROOT/DEBIAN/control" <<EOF
Package: $PKG
Version: $VER
Architecture: all
Maintainer: Nunzio Curcuruto <info@ruscalinux.org>
Section: education
Priority: optional
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0 (>= 4.18), gir1.2-adw-1 (>= 1.7), gir1.2-gtksource-5, python3-markdown-it (>= 3.0), python3-mdit-py-plugins (>= 0.4), python3-linkify-it (>= 2.0), ruscalore-engine (= 2.00.0)
Installed-Size: $(du -sk "$ROOT/usr" | cut -f1)
Recommends: ruscamodels
Homepage: https://www.ruscalinux.org/
Description: RuscaLore local cultural laboratory interface
 Experimental Paperjet component for local cultural knowledge workflows.
EOF
DOC="$ROOT/usr/share/doc/$PKG"
install -m 644 docs/copyright "$DOC/copyright"
for lang in it en; do
    gzip -9n -c "docs/MANUAL_${lang}.md" > "$DOC/MANUAL_${lang}.md.gz"
done
printf '%s (2.00.0) unstable; urgency=medium\n\n  * Experimental Paperjet package; functional testing pending.\n\n -- Nunzio Curcuruto <info@ruscalinux.org>  %s\n' "$PKG" "$(LC_ALL=C date -Ru -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}")" | gzip -9n > "$DOC/changelog.gz"
dpkg-deb --root-owner-group --build "$ROOT" "build-deb/${PKG}-ruscalinux_${VER}_all.deb"
(cd build-deb && sha256sum "${PKG}-ruscalinux_${VER}_all.deb" > SHA256SUMS)
