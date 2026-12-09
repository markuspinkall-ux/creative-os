import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Systemsteuerung von Gibeon OS
ApplicationWindow {
    id: win
    width: 1240
    height: 800
    minimumWidth: 900
    minimumHeight: 560
    visible: true
    color: Theme.surface
    title: current.name + I18n.tr(" – Systemsteuerung")
    font.family: Theme.fontFamily

    readonly property var pages: [
        { key: "network", name: I18n.tr("Netzwerk"), icon: "wifi", file: "NetworkPage.qml", words: I18n.tr("wlan internet lan kabel verbindung passwort") },
        { key: "vpn", name: "VPN", icon: "shield", file: "VpnPage.qml", words: I18n.tr("proton vpn wireguard privat anonym verschlüsselt tunnel land server") },
        { key: "displays", name: I18n.tr("Bildschirme"), icon: "pc", file: "DisplaysPage.qml", words: I18n.tr("monitor auflösung skalierung hz anordnen hauptbildschirm") },
        { key: "sound", name: "Ton", icon: "speaker", file: "SoundPage.qml", words: I18n.tr("lautstärke lautsprecher kopfhörer mikrofon audio sound") },
        { key: "gpu", name: I18n.tr("Grafikkarte"), icon: "gpu", file: "GpuPage.qml", words: I18n.tr("grafik gpu nvidia rtx geforce amd radeon intel beleuchtung rgb licht treiber temperatur vram") },
        { key: "fans", name: I18n.tr("Lüfter"), icon: "fan", file: "FansPage.qml", words: I18n.tr("lüfter luefter kühlung kuehlung fan fans lüfterkurve leise lautstärke temperatur gehäuse mainboard grafikkarte drehzahl") },
        { key: "drives", name: I18n.tr("Laufwerke"), icon: "drive", file: "DrivesPage.qml", words: I18n.tr("festplatte ssd m2 nvme formatieren einrichten partition laufwerk zustand smart") },
        { key: "gibeon-server", name: I18n.tr("Gibeon Server"), icon: "server", file: "GibeonServerPage.qml", words: I18n.tr("server freigabe freigaben netzwerk nas imac mac heimnetz smb samba datenbank mysql mariadb") },
        { key: "google-drive", name: I18n.tr("Google Drive"), icon: "drive", file: "GoogleDrivePage.qml", words: I18n.tr("cloud google konto online speicher") },
        { key: "cleanup", name: I18n.tr("Bereinigung"), icon: "sparkle", file: "CleanupPage.qml", words: I18n.tr("bereinigen aufräumen ccleaner speicherplatz platz frei cache zwischenspeicher papierkorb müll temporär") },
        { key: "backup", name: I18n.tr("Datensicherung"), icon: "save", file: "BackupPage.qml", words: I18n.tr("sicherung backup sichern externe platte wiederherstellen") },
        { key: "printers", name: I18n.tr("Drucker"), icon: "printer", file: "PrintersPage.qml", words: I18n.tr("drucken testseite scanner") },
        { key: "server", name: I18n.tr("Mein Server"), icon: "server", file: "ServerPage.qml", words: I18n.tr("webserver webseite homepage php caddy festplatte") },
        { key: "apps", name: I18n.tr("Apps"), icon: "grid", file: "AppsPage.qml", words: I18n.tr("programme anwendungen startmenü installiert aktivieren deaktivieren einschalten ausschalten ausblenden") },
        { key: "look", name: I18n.tr("Darstellung"), icon: "palette", file: "LookPage.qml", words: I18n.tr("hintergrund hintergrundbild wallpaper bild") },
        { key: "updates", name: I18n.tr("Software & Updates"), icon: "refresh", file: "UpdatesPage.qml", words: I18n.tr("update aktualisieren version neustart") },
        { key: "users", name: I18n.tr("Benutzerkonten"), icon: "users", file: "UsersPage.qml", words: I18n.tr("benutzer konto konten anlegen hinzufügen löschen passwort administrator familie kinder") },
        { key: "system", name: I18n.tr("System"), icon: "info", file: "SystemPage.qml", words: I18n.tr("info gerätename prozessor ram grafik speicher konto profilbild avatar benutzer bild kürzel") }
    ]
    property var current: pages.find(p => p.key === startPage) || pages[0]

    readonly property var shown: {
        const t = search.text.trim().toLowerCase()
        if (!t) return pages
        return pages.filter(p => (p.name + " " + p.words).toLowerCase().indexOf(t) >= 0)
    }

    Shortcut { sequences: ["Ctrl+F"]; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: win.close() }

    // ---- Navigation -------------------------------------------------------------------
    Rectangle {
        id: nav
        width: 250
        height: parent.height
        color: Theme.footer
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.tint(0.05) }

        Column {
            x: 12
            y: 16
            width: parent.width - 24
            spacing: 2

            Row {
                leftPadding: 8
                bottomPadding: 14
                spacing: 10
                Avatar { size: 34; source: session.avatar; initials: session.initials }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: session.userName; color: Theme.text; font.pixelSize: 14; font.bold: true }
                    Text { text: I18n.tr("Dein Konto"); color: Theme.textMuted; font.pixelSize: 11 }
                }
            }

            Rectangle {
                width: parent.width
                height: 36
                radius: 10
                color: Theme.ground
                border.color: search.activeFocus ? Theme.accent : "transparent"
                SvgIcon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 14 }
                TextField {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: search
                    anchors.fill: parent
                    leftPadding: 34
                    color: Theme.text
                    placeholderText: I18n.tr("Einstellung suchen")
                    placeholderTextColor: Theme.textMuted
                    font.pixelSize: 13
                    background: null
                    onAccepted: if (win.shown.length) win.current = win.shown[0]
                }
            }
            Item { width: 1; height: 10 }

            Repeater {
                model: win.shown
                delegate: Rectangle {
                    readonly property bool on: modelData.key === win.current.key
                    width: parent.width
                    height: 38
                    radius: 10
                    color: on ? Theme.tint(0.07) : (nm.containsMouse ? Theme.subtle : "transparent")
                    Rectangle { x: 0; anchors.verticalCenter: parent.verticalCenter; width: 3; height: 14; radius: 2; color: Theme.accent; visible: parent.on }
                    SvgIcon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 17 }
                    Text {
                        x: 44
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.name
                        color: Theme.text
                        font.pixelSize: 13
                        font.bold: parent.on
                    }
                    MouseArea { id: nm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.current = modelData }
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.name
                }
            }
            Text {
                visible: win.shown.length === 0
                leftPadding: 12
                topPadding: 8
                text: I18n.tr("Nichts gefunden")
                color: Theme.textMuted
                font.pixelSize: 13
            }
        }
    }

    // ---- Seite ---------------------------------------------------------------------------
    Loader {
        anchors.left: nav.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        source: Qt.resolvedUrl("pages/" + win.current.file)
    }
}
