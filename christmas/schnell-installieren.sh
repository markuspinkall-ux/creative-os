#!/bin/sh
# Christmas Songs schnell installieren oder aktualisieren – ohne Gibeon-OS-Update, nur für dieses Konto.
#
#   curl -fsSL https://raw.githubusercontent.com/markuspinkall-ux/creative-os/main/christmas/schnell-installieren.sh | sh
#
# Holt die neuesten Dateien von GitHub nach ~/.local/lib/gibeon-christmas, legt den Befehl
# ~/.local/bin/gibeon-christmas an und den Eintrag ins eigene Startmenü. Die geladenen Aufnahmen
# (~/.local/share/gibeon-christmas) bleiben erhalten.
set -eu

QUELLE="https://raw.githubusercontent.com/markuspinkall-ux/creative-os/main/christmas"
ZIEL="$HOME/.local/lib/gibeon-christmas"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

echo "Christmas Songs wird geladen …"
NEU="$ZIEL.neu"
rm -rf "$NEU"
mkdir -p "$NEU/gibeon_christmas/qml" "$BIN" "$APPS" "$ICONS"
for f in __init__.py __main__.py lieder.py qml/Bildschirm.qml qml/Schnee.qml weihnachtsdorf.jpg; do
    curl -fsSL "$QUELLE/gibeon_christmas/$f" -o "$NEU/gibeon_christmas/$f"
done
curl -fsSL "$QUELLE/gibeon-christmas.svg" -o "$ICONS/gibeon-christmas.svg"
rm -rf "$ZIEL"
mv "$NEU" "$ZIEL"

cat > "$BIN/gibeon-christmas" <<EOF
#!/bin/sh
# Christmas Songs (schnell installiert aus GitHub)
export PYTHONPATH="$ZIEL\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m gibeon_christmas "\$@"
EOF
chmod 755 "$BIN/gibeon-christmas"

cat > "$APPS/gibeon-christmas.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Christmas Songs
GenericName=Weihnachtslieder
Comment=Klassische Weihnachtslieder im Vollbild vor einem verschneiten Dorf
Exec=$BIN/gibeon-christmas
Icon=gibeon-christmas
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupWMClass=gibeon-christmas
EOF

if ! python3 -c "import sys; sys.path.insert(0, '$ZIEL'); import gibeon_christmas.lieder" 2>/dev/null; then
    echo "Achtung: Python findet das Programm nicht – bitte die Ausgabe oben an Claude schicken."
    exit 1
fi
echo "Fertig! Christmas Songs liegt im Startmenü. Aus dem Terminal starten: $BIN/gibeon-christmas"
echo "(Esc beendet das Programm.)"
