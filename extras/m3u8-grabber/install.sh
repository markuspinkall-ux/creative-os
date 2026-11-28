#!/bin/sh
# M3U8 Grabber nur für den eigenen Benutzer installieren (nicht Teil von Gibeon OS):
#   curl -fsSL https://raw.githubusercontent.com/markuspinkall-ux/creative-os/main/extras/m3u8-grabber/install.sh | sh
# Entfernen:  sh install.sh --entfernen
set -e
BASE="https://raw.githubusercontent.com/markuspinkall-ux/creative-os/main/extras/m3u8-grabber"
BIN="$HOME/.local/bin"; APPS="$HOME/.local/share/applications"; ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"
if [ "$1" = "--entfernen" ]; then
    rm -f "$BIN/m3u8-grabber" "$APPS/m3u8-grabber.desktop" "$ICONS/m3u8-grabber.svg"
    echo "M3U8 Grabber entfernt."; exit 0
fi
mkdir -p "$BIN" "$APPS" "$ICONS"
HERE="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
get() {   # aus dem Ordner neben install.sh, sonst von GitHub
    if [ -f "$HERE/$1" ]; then cp "$HERE/$1" "$2"; else curl -fsSL "$BASE/$1" -o "$2"; fi
}
get m3u8-grabber "$BIN/m3u8-grabber"
get m3u8-grabber.desktop "$APPS/m3u8-grabber.desktop"
get m3u8-grabber.svg "$ICONS/m3u8-grabber.svg"
chmod 755 "$BIN/m3u8-grabber"
sed -i "s|^Exec=.*|Exec=$BIN/m3u8-grabber|" "$APPS/m3u8-grabber.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
echo "M3U8 Grabber installiert – im Startmenü unter „M3U8 Grabber“."
