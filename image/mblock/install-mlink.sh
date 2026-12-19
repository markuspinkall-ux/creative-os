#!/bin/sh
# mLink – der Treiber der mBlock-Webversion (Makeblock, https://mblock.cc) für Linux.
# mLink ist ein kleiner Node-Dienst, über den ide.mblock.cc mit mBot, CyberPi, Arduino & Co. am
# USB-Kabel spricht. Makeblock liefert ihn nur als .deb/.rpm für /usr/local – das ist bei
# Gibeon OS (Fedora Atomic) kein Teil des Abbilds. Darum wird er hier nach /usr/lib/gibeon-mlink
# entpackt; gestartet wird er pro Benutzer von /usr/libexec/gibeon-mlink.
#
# Fehlt der Download, wird das Abbild trotzdem gebaut – mBlock läuft dann nur mit
# „Direktverbindung“ (Web Serial) im Browser.
set -u
VER=1.2.0
SHA=28bc63f356636c4be185acf4b1e341e165d7e726de67bfd6713d5d19f75695ed
DEST=/usr/lib/gibeon-mlink
T=$(mktemp -d)
cd "$T" || exit 0

ok=""
for url in "https://dl.makeblock.com/mblock5/linux/mLink-$VER-amd64.deb" \
           "https://archive.org/download/mLink-$VER-amd64/mLink-$VER-amd64.deb"; do
    rm -f mlink.deb
    if curl -fsSL --retry 3 -o mlink.deb "$url" && echo "$SHA  mlink.deb" | sha256sum -c --status; then
        ok=1; break
    fi
    echo "mLink: $url nicht nutzbar (Download oder Prüfsumme)"
done
if [ -z "$ok" ]; then
    echo "MLINK FEHLT – mBlock im Kinder-Launcher nur mit Direktverbindung"
    cd /; rm -rf "$T"; exit 0
fi

# .deb = ar-Archiv: data.tar.* auspacken (ohne dpkg)
command -v ar >/dev/null || dnf install -y binutils >/dev/null
ar x mlink.deb && mkdir root && tar -xf data.tar.* -C root
src=$(dirname "$(find root -type f -name app.js -path '*mLink*' | head -1)")
if [ ! -x "$src/mnode" ] && [ -f "$src/mnode" ]; then chmod 755 "$src/mnode"; fi
if [ -f "$src/app.js" ] && [ -f "$src/mnode" ]; then
    rm -rf "$DEST"; mkdir -p "$DEST"
    cp -a "$src" "$DEST/mLink"
    echo "$VER" > "$DEST/VERSION"
    echo "mLink $VER ok"
else
    echo "MLINK FEHLT – Paketaufbau unbekannt"
fi
cd /; rm -rf "$T"
exit 0
