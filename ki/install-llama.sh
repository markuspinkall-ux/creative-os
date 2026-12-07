#!/bin/sh
# Installiert den KI-Rechenteil (llama-server von llama.cpp, Vulkan-Fassung) nach
# /usr/lib/creative-ki/llama. Feste Version mit Prüfsumme.
# Vulkan läuft auf NVIDIA und AMD; ohne passende Grafikkarte rechnet der Prozessor.
set -eu
TAG=b13043      # ab b12969 kann llama.cpp Qwen 4 (Qwen4-35B-A3B)
SHA256=4345cc6eb7cfb0876c3270a38610a909e25d4ad70f1f1080a384516212a0d182
DEST="${1:-/usr/lib/creative-ki/llama}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL -o "$tmp/llama.tar.gz" \
    "https://github.com/ggml-org/llama.cpp/releases/download/$TAG/llama-$TAG-bin-ubuntu-vulkan-x64.tar.gz"
echo "$SHA256  $tmp/llama.tar.gz" | sha256sum -c -
mkdir -p "$tmp/x" "$DEST"
tar -xzf "$tmp/llama.tar.gz" -C "$tmp/x"
srv="$(find "$tmp/x" -type f -name llama-server | head -1)"
[ -n "$srv" ] || { echo "llama-server fehlt im Paket" >&2; exit 1; }
cp "$srv" "$DEST/"
# Bibliotheken (libllama, libggml-*) aus dem ganzen Paket
find "$tmp/x" -name '*.so*' \( -type f -o -type l \) -exec cp -a {} "$DEST/" \;
find "$tmp/x" -iname 'LICENSE*' -type f -exec cp {} "$DEST/" \; 2>/dev/null || true
chmod -R a+rX "$DEST"
LD_LIBRARY_PATH="$DEST" "$DEST/llama-server" --version
