#!/usr/bin/env bash
# Baut die Linux-Pakete: AppImage und .deb. Namen und Version kommen aus src/advtts/__init__.py.
#
# Voraussetzungen: Python-Bauumgebung (siehe packaging/linux/requirements-build.txt), Werkzeug-Cache
# (packaging/linux/prepare_tools.sh), mksquashfs, dpkg-deb.
#
# Aufruf:    packaging/linux/build_release.sh <bauumgebung> <werkzeug-cache> <ausgabeordner>
# Ergebnis:  <ausgabe>/<Programm>-v<Version>-linux-x86_64.AppImage, …-linux-amd64.deb und SHA256SUMS.txt
set -euo pipefail

[ $# -eq 3 ] || { sed -n '2,9p' "$0"; exit 1; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PY=$(cd "$1" && pwd)/bin/python
CACHE=$(cd "$2" && pwd)
mkdir -p "$3"
OUT=$(cd "$3" && pwd)
info() { "$PY" -c "import sys; sys.path.insert(0, sys.argv[1]); import advtts; print(eval(sys.argv[2]))" "$ROOT/src" "$1"; }
VERSION=$(info advtts.APP_VERSION)
SLUG=$(info advtts.APP_SLUG)
UNIX=$(info advtts.APP_UNIX_NAME)
PUBLISHER=$(info advtts.APP_PUBLISHER)
URL=$(info 'advtts.EDITION["source_url"]')
METAINFO=$ROOT/packaging/linux/io.github.molni1993.AdvancedTTS.metainfo.xml
# feste Zeitstempel: gleicher Stand ergibt gleiche Pakete
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(date -u -d "$(sed -n 's/.*<release version="'"$VERSION"'" date="\([0-9-]*\)".*/\1/p' "$METAINFO")" +%s)}
umask 022

echo "== $SLUG $VERSION – Übersetzungen prüfen"
"$PY" "$ROOT/scripts/i18n_check.py" --strict | tail -1

echo "== PyInstaller"
rm -rf "$OUT/dist" "$OUT/work"
LD_LIBRARY_PATH=$CACHE/x11 "$PY" -m PyInstaller --noconfirm --clean --log-level ERROR --workpath "$OUT/work" --distpath "$OUT/dist" "$ROOT/packaging/app.spec"
APP=$OUT/dist/$UNIX
[ -x "$APP/$UNIX" ] || { echo "FEHLER: Programm wurde nicht erzeugt"; exit 1; }

echo "== Worker, Stimmen, Werkzeuge, Dokumentation kopieren"
cp -r "$ROOT/worker" "$APP/worker"
cp -r "$ROOT/assets/voices" "$APP/voices"
find "$APP/worker" -name __pycache__ -type d -prune -exec rm -rf {} +
mkdir -p "$APP/tools"
for t in ffmpeg tesseract sdocx uv; do
  [ -d "$CACHE/$t" ] || { echo "FEHLER: $t fehlt im Werkzeug-Cache"; exit 1; }
  cp -r "$CACHE/$t" "$APP/tools/$t"
done
cp "$ROOT"/README*.md "$ROOT/CHANGELOG.md" "$ROOT/THIRD_PARTY_LICENSES.md" "$ROOT/LICENSE" "$APP/"
mkdir -p "$APP/docs"
cp "$ROOT"/docs/*.md "$APP/docs/"

echo "== Pfade und Systemanforderungen prüfen"
"$PY" "$ROOT/packaging/ci/check_paths.py" "$APP" "$ROOT" "$CACHE"
if command -v objdump >/dev/null; then
  need=$(find "$APP" -type f \( -name '*.so*' -o -perm -u+x \) -exec objdump -T {} + 2>/dev/null | grep -oE 'GLIBC_[0-9.]+' | sort -uV | tail -1)
  echo "benötigt mindestens $need"
fi
find "$APP" -xtype l -print -quit | grep -q . && { echo "FEHLER: Verweis ins Leere im Programmordner"; exit 1; }

desktop_files() {  # <Wurzel> <Exec>: Menüeintrag, Symbole und Beschreibung für Softwareverwaltungen
  install -D -m 644 "$ROOT/packaging/linux/advanced-tts.desktop" "$1/usr/share/applications/$UNIX.desktop"
  install -D -m 644 "$METAINFO" "$1/usr/share/metainfo/$(basename "$METAINFO")"
  local s
  for s in 16 24 32 48 64 128 256 512; do
    install -D -m 644 "$ROOT/assets/icon/app_$s.png" "$1/usr/share/icons/hicolor/${s}x$s/apps/$UNIX.png"
  done
}

echo "== AppImage"
DIR=$OUT/work/AppDir
mkdir -p "$DIR/usr/lib"
cp -a "$APP" "$DIR/usr/lib/$UNIX"
desktop_files "$DIR"
cp "$DIR/usr/share/applications/$UNIX.desktop" "$DIR/$UNIX.desktop"
cp "$ROOT/assets/icon/app_256.png" "$DIR/$UNIX.png"
ln -s "$UNIX.png" "$DIR/.DirIcon"
cat > "$DIR/AppRun" <<RUN
#!/bin/sh
here=\$(dirname "\$(readlink -f "\$0")")
exec "\$here/usr/lib/$UNIX/$UNIX" "\$@"
RUN
chmod 755 "$DIR/AppRun"
IMAGE=$OUT/$SLUG-v$VERSION-linux-x86_64.AppImage
rm -f "$IMAGE" "$OUT/work/app.squashfs"
mksquashfs "$DIR" "$OUT/work/app.squashfs" -root-owned -noappend -no-xattrs -no-progress -quiet -comp zstd -Xcompression-level 22 -b 1M
cat "$CACHE/appimage-runtime-x86_64" "$OUT/work/app.squashfs" > "$IMAGE"
chmod 755 "$IMAGE"

echo "== Debian-Paket"
DEB=$OUT/work/deb
mkdir -p "$DEB/opt" "$DEB/usr/bin" "$DEB/DEBIAN" "$DEB/usr/share/doc/$UNIX"
cp -a "$APP" "$DEB/opt/$UNIX"
ln -s "/opt/$UNIX/$UNIX" "$DEB/usr/bin/$UNIX"
desktop_files "$DEB"
cat > "$DEB/usr/share/doc/$UNIX/copyright" <<COPY
$SLUG $VERSION
Source: $URL

Copyright 2026 $PUBLISHER
License: GNU Affero General Public License, version 3 (/opt/$UNIX/LICENSE)

Bundled third-party components and their licenses: /opt/$UNIX/THIRD_PARTY_LICENSES.md
COPY
cat > "$DEB/DEBIAN/control" <<CTRL
Package: $UNIX
Version: $VERSION
Architecture: amd64
Maintainer: $PUBLISHER <$PUBLISHER@users.noreply.github.com>
Installed-Size: $(du -sk "$DEB/opt" "$DEB/usr" | awk '{s += $1} END {print s}')
Depends: libc6 (>= 2.28), libstdc++6, libgcc-s1, libglib2.0-0t64 | libglib2.0-0, libfontconfig1, libfreetype6, libdbus-1-3, libgl1, libegl1, libx11-6, libx11-xcb1, libxcb1, libsm6, libice6, xkb-data
Recommends: xdg-utils, pipewire-bin | pulseaudio-utils | alsa-utils, pkexec | policykit-1, libnotify-bin
Suggests: libreoffice-writer, fonts-noto-core, fonts-noto-cjk
Section: sound
Priority: optional
Homepage: $URL
Description: turn text and documents into natural speech as MP3
 Advanced TTS reads texts and whole documents (TXT, PDF with OCR, DOC, DOCX,
 Samsung Notes) aloud with an AI speech model and saves the result as MP3.
 Everything runs locally, best on an NVIDIA graphics card. Speech and user
 interface cover eleven languages.
 .
 The speech models are downloaded on first start (about 2 to 10 GB).
CTRL
find "$DEB" -newermt "@$SOURCE_DATE_EPOCH" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
PACKAGE=$OUT/$SLUG-v$VERSION-linux-amd64.deb
dpkg-deb --root-owner-group -Zxz -z9 --build "$DEB" "$PACKAGE" >/dev/null

(cd "$OUT" && sha256sum "$(basename "$IMAGE")" "$(basename "$PACKAGE")" > SHA256SUMS.txt)
echo "== Fertig"
du -sm "$APP" | awk '{print "Programmordner: " $1 " MB"}'
ls -l --block-size=M "$IMAGE" "$PACKAGE" | awk '{print $NF ": " $5}'
