#!/bin/sh
# Installiert das Gibeon-OS-Aussehen für alle Programme:
#  - Fensterrahmen „Graphit“ (KWin)
#  - Graphit-Farben + Arial für Qt/KDE-Programme (kdeglobals)
#  - Graphit für GTK-Programme (z. B. Software)
#  - aufgeräumtes Startmenü mit Gibeon-Symbolen
# Alles gilt nur in der Gibeon-OS-Sitzung; Plasma bleibt unverändert.
set -eu
cd "$(dirname "$0")"

if [ "$(id -u)" -ne 0 ]; then
    echo "Bitte mit sudo ausführen: sudo ./install.sh"
    exit 1
fi

# Die mitgelieferten Standard-Apps (alles andere wird im Startmenü ausgeblendet)
[ "${SKIP_DNF:-0}" = 1 ] || dnf install -y --skip-unavailable plasma-breeze konsole gwenview spectacle ark \
    plasma-systemmonitor plasma-integration breeze-gtk breeze-icon-theme liberation-sans-fonts

XDG=/usr/share/creative-os/xdg
mkdir -p "$XDG" /usr/share/creative-os/gtk /usr/share/color-schemes

# Fensterrahmen
rm -rf /usr/share/aurorae/themes/CreativeGraphit
mkdir -p /usr/share/aurorae/themes
cp -r aurorae/CreativeGraphit /usr/share/aurorae/themes/

# Fensterrahmen wählen: Breeze (von KWin gezeichnet), sonst unser SVG-Rahmen
KWINRC="$XDG/kwinrc"
if [ -f "$KWINRC" ]; then
    sed -i '/^library=/d;/^theme=/d' "$KWINRC"
    if ls /usr/lib64/qt6/plugins/org.kde.kdecoration3/*breeze* >/dev/null 2>&1 \
       || ls /usr/lib/qt6/plugins/org.kde.kdecoration3/*breeze* >/dev/null 2>&1; then
        sed -i 's/^\[org.kde.kdecoration2\]$/[org.kde.kdecoration2]\nlibrary=org.kde.breeze\ntheme=Breeze/' "$KWINRC"
        echo "Fensterrahmen: Breeze in Graphit-Farben"
    else
        aur="$(ls /usr/lib64/qt6/plugins/org.kde.kdecoration3/ /usr/lib/qt6/plugins/org.kde.kdecoration3/ 2>/dev/null | grep -o 'org.kde.kwin.aurorae[.a-z0-9]*' | sort | tail -n1)"
        sed -i "s/^\[org.kde.kdecoration2\]\$/[org.kde.kdecoration2]\nlibrary=${aur:-org.kde.kwin.aurorae}\ntheme=__aurorae__svg__CreativeGraphit/" "$KWINRC"
        echo "Fensterrahmen: Graphit (Breeze ist nicht installiert)"
    fi
fi

# Mauszeiger „Gibeon“: lila Pfeil, alle anderen Zeiger erbt das Thema von Breeze
rm -rf /usr/share/icons/Gibeon
mkdir -p /usr/share/icons
cp -a cursor/Gibeon /usr/share/icons/Gibeon
rm -f /usr/share/icons/Gibeon/vorschau.png
mkdir -p /usr/share/icons/default
printf '[Icon Theme]\nInherits=Gibeon\n' > /usr/share/icons/default/index.theme
printf '[Mouse]\ncursorTheme=Gibeon\ncursorSize=24\n' > "$XDG/kcminputrc"

# Breeze-Rahmen-Einstellungen (runde Ecken, großer weicher Schatten, keine Trennlinie)
install -Dm644 breezerc "$XDG/breezerc"

# Farben und Schrift
install -Dm644 kdeglobals "$XDG/kdeglobals"
install -Dm644 CreativeGraphit.colors /usr/share/color-schemes/CreativeGraphit.colors
install -Dm644 CreativeAurora.colors /usr/share/color-schemes/CreativeAurora.colors
install -Dm644 CreativePorzellan.colors /usr/share/color-schemes/CreativePorzellan.colors

# Terminal im Graphit-Look: Farben, Schrift, Ränder, Cursor, Reiter, Eingabezeile
install -Dm644 konsole/CreativeGraphit.colorscheme /usr/share/konsole/CreativeGraphit.colorscheme
install -Dm644 konsole/CreativeGraphit.profile /usr/share/konsole/CreativeGraphit.profile
install -Dm644 konsole/CreativePorzellan.colorscheme /usr/share/konsole/CreativePorzellan.colorscheme
install -Dm644 konsole/CreativePorzellan.profile /usr/share/konsole/CreativePorzellan.profile
install -Dm644 konsole/creative-tabs.css /usr/share/konsole/creative-tabs.css
install -Dm644 konsole/creative-prompt.sh /etc/profile.d/zz-creative-prompt.sh
cat > "$XDG/konsolerc" <<'KONSOLERC'
[Desktop Entry]
DefaultProfile=CreativeGraphit.profile

[KonsoleWindow]
ShowMenuBarByDefault=false
RememberWindowSize=true

[MainWindow]
MenuBar=Disabled
ToolBarsMovable=Disabled

[MainWindow][Toolbar mainToolBar]
ToolButtonStyle=IconOnly
IconSize=16

[MainWindow][Toolbar sessionToolbar]
ToolButtonStyle=IconOnly
IconSize=16

[TabBar]
TabBarUseUserStyleSheet=true
TabBarUserStyleSheetFile=file:///usr/share/konsole/creative-tabs.css
TabBarVisibility=ShowTabBarWhenNeeded
CloseTabOnMiddleMouseButton=true
NewTabButton=true
KONSOLERC

# GTK
install -Dm644 gtk/gtk-3.0/settings.ini "$XDG/gtk-3.0/settings.ini"
install -Dm644 gtk/gtk-4.0/settings.ini "$XDG/gtk-4.0/settings.ini"
install -Dm644 gtk/gtk.css /usr/share/creative-os/gtk/gtk.css
install -Dm644 gtk/gtk-light.css /usr/share/creative-os/gtk/gtk-light.css
# KDE soll die GTK-Einstellungen nicht mit eigenen Farben überschreiben
mkdir -p /etc/xdg
cat > /etc/xdg/kded6rc <<'KDED'
[Module-gtkconfig]
autoload=false
KDED
install -Dm755 apps/creative-theme-user /usr/libexec/creative-theme-user
install -Dm755 apps/creative-look-apply /usr/libexec/creative-look-apply

# Gibeon-Symbole für die mitgelieferten Apps
ICONS="${CREATIVE_ICONS:-../shell/creative_shell/qml/Creative/icons}"
for pair in settings:settings browser:browser games:games chat:chat discord:discord whatsapp:whatsapp store:store terminal:terminal \
            editor:editor image:image calculator:calculator screenshot:screenshot \
            taskmanager:taskmanager files:files player:media-app drive:drive notes:notes shots:shots pictures:pictures archive:archive broadcast:broadcast iso:disc capture:capture; do
    name="${pair%%:*}"; file="${pair#*:}"
    install -Dm644 "$ICONS/$file.svg" "/usr/share/icons/hicolor/scalable/apps/creative-$name.svg"
done
gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null || true

# Symbol-Design „Creative“: ersetzt die Original-Symbole der Standard-Apps
# auch in Titelleiste und Taskleiste (z. B. Rechner, Terminal, Steam)
sh icons/build-icon-theme.sh "$ICONS" /usr/share/icons/Creative
# Startmenü: alle Gibeon-App-Symbole als Graphit-Kachel (wie Art, Writer, Cut …).
# Die Strichsymbole der Shell selbst bleiben unverändert.
python3 icons/tile-icons.py /usr/share/icons/Creative/apps/scalable
python3 icons/tile-icons.py --inplace /usr/share/icons/hicolor/scalable/apps/creative-*.svg \
    /usr/share/icons/hicolor/scalable/apps/gibeon-*.svg /usr/share/icons/hicolor/scalable/apps/orbit-*.svg
# Dasselbe hell für Porzellan (helle Kachel, dunkle Striche) – Umschalten in Einstellungen → Darstellung
# Schlicht und rund: Kachel → runde Fläche ohne Rand, Symbol in Schriftfarbe (wie Android-Apps)
python3 icons/round-icons.py /usr/share/icons/Creative/apps/scalable/*.svg \
    /usr/share/icons/hicolor/scalable/apps/creative-*.svg /usr/share/icons/hicolor/scalable/apps/gibeon-*.svg \
    /usr/share/icons/hicolor/scalable/apps/orbit-*.svg
install -Dm755 icons/round-icons.py /usr/libexec/gibeon-round-icons
# Porzellan ohne Blau: Kachelrand hellgrau, Akzente schiefergrau (auch Android-Apps und Studio)
python3 icons/porzellan-icons.py /usr/share/icons/Creative /usr/share/icons/CreativePorzellan \
    /usr/share/icons/hicolor/scalable/apps/creative-*.svg /usr/share/icons/hicolor/scalable/apps/gibeon-*.svg \
    /usr/share/icons/hicolor/scalable/apps/orbit-*.svg
gtk-update-icon-cache -q -f /usr/share/icons/CreativePorzellan 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/Creative 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true

# Startmenü aufräumen
install -Dm755 apps/creative-apps-sync /usr/bin/creative-apps-sync
creative-apps-sync

echo
echo "Fertig. Bitte Gibeon OS einmal neu starten (abmelden und wieder anmelden)."

# GTK-Voreinstellungen auch für neue Benutzer (GSettings)
if command -v dconf >/dev/null 2>&1; then
    mkdir -p /etc/dconf/db/local.d /etc/dconf/profile
    [ -f /etc/dconf/profile/user ] || printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user
    cat > /etc/dconf/db/local.d/00-creative-os <<'DCONF'
[org/gnome/desktop/interface]
gtk-theme='Adwaita'
color-scheme='prefer-light'
icon-theme='Creative'
cursor-theme='Gibeon'
font-name='Arial 10'
accent-color='blue'
DCONF
    dconf update 2>/dev/null || true
fi
