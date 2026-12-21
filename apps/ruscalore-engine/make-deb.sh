#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
VER="2.00.0"
PKG="ruscalore-engine"
mkdir -p build-deb
ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
install -d "$ROOT/DEBIAN" "$ROOT/usr/share/$PKG" "$ROOT/usr/share/doc/$PKG"
install -d "$ROOT/usr/share/$PKG/src"
install -m 644 src/*.py "$ROOT/usr/share/$PKG/src/"

cat > "$ROOT/DEBIAN/control" <<EOF
Package: $PKG
Version: $VER
Architecture: all
Maintainer: Nunzio Curcuruto <info@ruscalinux.org>
Section: education
Priority: optional
Depends: python3 (>= 3.10), python3-gi, python3-ebooklib, python3-markdown-it, ruscallama-engine (>= 2.00.0)
Installed-Size: $(du -sk "$ROOT/usr" | cut -f1)
Homepage: https://www.ruscalinux.org/
Description: RuscaLore local cultural laboratory engine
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
