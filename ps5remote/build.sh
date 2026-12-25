#!/bin/sh
# PS5 Remote – Gibeon-Fork von chiaki-ng (AGPL-3.0). Baut die gepinnte chiaki-ng-Version mit
# unseren Patches und Bildern. Läuft in einem Fedora-Container (Bau-Stufe im Containerfile, CI).
#   PREFIX  Installationsziel (Vorgabe /usr/lib/ps5-remote)
#   WORK    Arbeitsordner
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
read TAG COMMIT < "$HERE/UPSTREAM"
PREFIX=${PREFIX:-/usr/lib/ps5-remote}
WORK=${WORK:-/tmp/ps5remote-build}
FEDORA=$(rpm -E %fedora)

if [ "${SKIP_DEPS:-0}" != 1 ]; then
  # gleiche FFmpeg-Version wie im fertigen System (RPM Fusion)
  dnf install -y "https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-${FEDORA}.noarch.rpm"
  dnf install -y --setopt=install_weak_deps=False --allowerasing --skip-unavailable \
    git cmake ninja-build gcc gcc-c++ make pkgconf-pkg-config python3 python3-protobuf protobuf-compiler \
    python3-setuptools qt6-qtbase-devel qt6-qtbase-private-devel qt6-qtdeclarative-devel qt6-qtsvg-devel \
    qt6-qtwebengine-devel qt6-qttools-devel qt6-linguist ffmpeg-devel SDL2-devel opus-devel openssl-devel \
    json-c-devel miniupnpc-devel speexdsp-devel libplacebo-devel vulkan-loader-devel vulkan-headers \
    hidapi-devel libevdev-devel systemd-devel fftw-devel libevent-devel lcms2-devel libdovi-devel \
    libshaderc-devel glslang-devel librsvg2-tools libnghttp2-devel zlib-devel
fi

rm -rf "$WORK"
git clone -q --depth 1 --branch "$TAG" --recurse-submodules --shallow-submodules \
  https://github.com/streetpea/chiaki-ng.git "$WORK/src"
cd "$WORK/src"
[ "$(git rev-parse HEAD)" = "$COMMIT" ] || { echo "chiaki-ng $TAG zeigt auf einen anderen Stand"; exit 1; }
for p in "$HERE"/patches/*.patch; do git apply --whitespace=nowarn "$p"; done
# Bilder: eigenes Symbol und Schriftzug statt der chiaki-ng-Logos
cp "$HERE/assets/logo.svg" gui/res/chiaking-logo.svg
cp "$HERE/assets/logo.svg" gui/res/chiaking-logo-white.svg
cp "$HERE/assets/gibeon-ps5-remote.svg" gui/res/chiaking.svg

cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
  -DCHIAKI_ENABLE_TESTS=OFF -DCHIAKI_ENABLE_CLI=OFF -DCHIAKI_ENABLE_STEAMDECK_NATIVE=OFF \
  -DCHIAKI_ENABLE_STEAM_SHORTCUT=OFF -DCHIAKI_ENABLE_BOREALIS=OFF
cmake --build build -j"$(nproc)"
cmake --install build

# Gibeon-Namen: Programm, Symbol, Startmenü-Eintrag
mv "$PREFIX/bin/chiaki" "$PREFIX/bin/ps5-remote"
rm -f "$PREFIX/share/applications/chiaking.desktop" "$PREFIX/share/icons/hicolor/512x512/apps/chiaking.png" \
      "$PREFIX/share/metainfo/io.github.streetpea.Chiaki4deck.appdata.xml"
mkdir -p "$PREFIX/share/ps5-remote/translations" "$PREFIX/share/licenses/ps5-remote"
# Deutsche Oberfläche: aus translations/de.json die Qt-Übersetzung erzeugen
python3 "$HERE/translations/make_ts.py" . /tmp/ps5remote_de.ts
LRELEASE=$(command -v lrelease-qt6 || command -v lrelease || echo /usr/lib64/qt6/bin/lrelease)
"$LRELEASE" -silent /tmp/ps5remote_de.ts -qm "$PREFIX/share/ps5-remote/translations/ps5remote_de.qm"
cp COPYING "$PREFIX/share/licenses/ps5-remote/COPYING"
cp -r LICENSES "$PREFIX/share/licenses/ps5-remote/" 2>/dev/null || true
echo "PS5 Remote gebaut: $PREFIX/bin/ps5-remote"
