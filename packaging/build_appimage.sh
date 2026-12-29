#!/bin/sh
# AppImage készítése a PyInstaller bundle-ből.
#
# Előfeltétel:  .venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec
# Használat:    sh packaging/build_appimage.sh
# Az appimagetool-t letölti a ./build/ eszköz-mappába, ha nincs a PATH-ban.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/pyproject.toml" | head -1)
ARCH=$(uname -m)
APP_ID="io.github.Adamyno.PingusEye"
BUNDLE="$ROOT/dist/pinguseye"
APPDIR="$ROOT/build/PingusEye.AppDir"
OUT="$ROOT/dist/PingusEye-${VERSION}-${ARCH}.AppImage"

if [ ! -x "$BUNDLE/pinguseye" ]; then
  echo "Hiányzik a PyInstaller bundle: $BUNDLE" >&2
  echo "Futtasd előbb: .venv/bin/pyinstaller --noconfirm --clean packaging/pyinstaller/pinguseye.spec" >&2
  exit 1
fi

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/pinguseye" "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
         "$APPDIR/usr/share/metainfo"
cp -a "$BUNDLE/." "$APPDIR/usr/lib/pinguseye/"
install -m755 "$ROOT/packaging/linux/AppRun" "$APPDIR/AppRun"
install -m644 "$ROOT/packaging/linux/${APP_ID}.desktop" "$APPDIR/${APP_ID}.desktop"
install -m644 "$ROOT/packaging/linux/${APP_ID}.png" "$APPDIR/${APP_ID}.png"
install -m644 "$ROOT/packaging/linux/${APP_ID}.png" \
  "$APPDIR/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
install -m644 "$ROOT/packaging/linux/${APP_ID}.metainfo.xml" \
  "$APPDIR/usr/share/metainfo/${APP_ID}.metainfo.xml"

TOOL=$(command -v appimagetool || true)
if [ -z "$TOOL" ]; then
  TOOL="$ROOT/build/appimagetool-${ARCH}.AppImage"
  if [ ! -x "$TOOL" ]; then
    mkdir -p "$ROOT/build"
    echo "appimagetool letöltése…"
    curl -fsSL -o "$TOOL" \
      "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$TOOL"
  fi
fi

# Sandboxban/CI-ban a FUSE hiányozhat: ilyenkor kicsomagolva futtatjuk az eszközt
export ARCH
APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" --no-appstream "$APPDIR" "$OUT"
echo "Kész: $OUT"
