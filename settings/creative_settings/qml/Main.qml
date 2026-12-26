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
    color: Theme.ground
    title: current.name + I18n.tr(" – Systemsteuerung")
    font.family: Theme.fontFamily

    // Seiten nach Bereichen (Überschriften in der Navigation)
    readonly property var pages: [
        { key: "network", group: I18n.tr("Verbindungen"), name: I18n.tr("Netzwerk"), icon: "wifi", file: "NetworkPage.qml", words: I18n.tr("wlan internet lan kabel verbindung passwort") },
        { key: "vpn", group: I18n.tr("Verbindungen"), name: "VPN", icon: "shield", file: "VpnPage.qml", words: I18n.tr("proton vpn wireguard privat anonym verschlüsselt tunnel land server") },
        { key: "gibeon-server", group: I18n.tr("Verbindungen"), name: I18n.tr("Gibeon Server"), icon: "server", file: "GibeonServerPage.qml", words: I18n.tr("server freigabe freigaben netzwerk nas imac mac heimnetz smb samba datenbank mysql mariadb") },
        { key: "server", group: I18n.tr("Verbindungen"), name: I18n.tr("Mein Server"), icon: "server", file: "ServerPage.qml", words: I18n.tr("webserver webseite homepage php caddy festplatte") },
        { key: "remote", group: I18n.tr("Verbindungen"), name: I18n.tr("Gibeon Remote"), icon: "phone", file: "RemotePage.qml", words: I18n.tr("handy smartphone android app fernbedienung einschalten ausschalten wake on lan wol aufwecken starten herunterfahren neustart koppeln qr") },
        { key: "google-drive", group: I18n.tr("Verbindungen"), name: I18n.tr("Google Drive"), icon: "drive", file: "GoogleDrivePage.qml", words: I18n.tr("cloud google konto online speicher") },
        { key: "displays", group: I18n.tr("Geräte"), name: I18n.tr("Bildschirme"), icon: "pc", file: "DisplaysPage.qml", words: I18n.tr("monitor auflösung skalierung hz anordnen hauptbildschirm") },
        { key: "sound", group: I18n.tr("Geräte"), name: "Ton", icon: "speaker", file: "SoundPage.qml", words: I18n.tr("lautstärke lautsprecher kopfhörer mikrofon audio sound") },
        { key: "gpu", group: I18n.tr("Geräte"), name: I18n.tr("Grafikkarte"), icon: "gpu", file: "GpuPage.qml", words: I18n.tr("grafik gpu nvidia rtx geforce amd radeon intel beleuchtung rgb licht treiber temperatur vram") },
        { key: "fans", group: I18n.tr("Geräte"), name: I18n.tr("Lüfter"), icon: "fan", file: "FansPage.qml", words: I18n.tr("lüfter luefter kühlung kuehlung fan fans lüfterkurve leise lautstärke temperatur gehäuse mainboard grafikkarte drehzahl") },
        { key: "drives", group: I18n.tr("Geräte"), name: I18n.tr("Laufwerke"), icon: "drive", file: "DrivesPage.qml", words: I18n.tr("festplatte ssd m2 nvme formatieren einrichten partition laufwerk zustand smart") },
        { key: "printers", group: I18n.tr("Geräte"), name: I18n.tr("Drucker"), icon: "printer", file: "PrintersPage.qml", words: I18n.tr("drucken testseite scanner") },
        { key: "look", group: I18n.tr("Personalisierung"), name: I18n.tr("Darstellung"), icon: "palette", file: "LookPage.qml", words: I18n.tr("hintergrund hintergrundbild wallpaper bild augen schonen nachtlicht nachtmodus blaulicht blaulichtfilter farbtemperatur abend") },
        { key: "apps", group: I18n.tr("Personalisierung"), name: I18n.tr("Apps"), icon: "grid", file: "AppsPage.qml", words: I18n.tr("programme anwendungen startmenü installiert aktivieren deaktivieren einschalten ausschalten ausblenden") },
        { key: "software-entfernen", group: I18n.tr("Wartung"), name: I18n.tr("Software entfernen"), icon: "trash", file: "RemovePage.qml", words: I18n.tr("deinstallieren entfernen löschen programme apps installiert flatpak paket software windows systemsteuerung") },
        { key: "updates", group: I18n.tr("Wartung"), name: I18n.tr("Software & Updates"), icon: "refresh", file: "UpdatesPage.qml", words: I18n.tr("update aktualisieren version neustart") },
        { key: "ki-updates", group: I18n.tr("Wartung"), name: I18n.tr("KI-Updates"), icon: "sparkle", file: "KiUpdatesPage.qml", words: I18n.tr("ki künstliche intelligenz update aktualisieren gibeon qwen trellis 3d studio bildgenerator flux musik stimmen stimmenklon modell modelle") },
        { key: "iso", group: I18n.tr("Wartung"), name: I18n.tr("Installations-ISO"), icon: "disc", file: "IsoPage.qml", words: I18n.tr("iso abbild installation installer usb stick bootfähig boot neu installieren sicherung") },
        { key: "cleanup", group: I18n.tr("Wartung"), name: I18n.tr("Bereinigung"), icon: "sparkle", file: "CleanupPage.qml", words: I18n.tr("bereinigen aufräumen ccleaner speicherplatz platz frei cache zwischenspeicher papierkorb müll temporär") },
        { key: "backup", group: I18n.tr("Wartung"), name: I18n.tr("Datensicherung"), icon: "save", file: "BackupPage.qml", words: I18n.tr("sicherung backup sichern externe platte wiederherstellen") },
        { key: "users", group: I18n.tr("Konto und System"), name: I18n.tr("Benutzerkonten"), icon: "users", file: "UsersPage.qml", words: I18n.tr("benutzer konto konten anlegen hinzufügen löschen passwort administrator familie kinder") },
        { key: "system", group: I18n.tr("Konto und System"), name: I18n.tr("System"), icon: "info", file: "SystemPage.qml", words: I18n.tr("info gerätename prozessor ram grafik speicher konto profilbild avatar benutzer bild kürzel") }
    ]
    property var current: pages.find(p => p.key === startPage) || pages[0]

    readonly property var shown: {
        const t = search.text.trim().toLowerCase()
        if (!t) return pages
        return pages.filter(p => (p.name + " " + p.group + " " + p.words).toLowerCase().indexOf(t) >= 0)
    }

    Shortcut { sequences: ["Ctrl+F"]; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+Q"]; onActivated: win.close() }

    // Hauch der Aurora-Farben hinter Seitenleiste und Blatt (oben pfirsich, unten himmelblau)
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(1, 0.86, 0.80, 0.55) }
            GradientStop { position: 0.45; color: "transparent" }
            GradientStop { position: 1.0; color: Qt.rgba(0.80, 0.88, 1, 0.6) }
        }
    }

    // ---- Navigation: Einträge als kleine Karten, der ausgewählte hebt sich weiß ab -----
    Item {
        id: nav
        width: 256
        height: parent.height

        Column {
            x: 14
            y: 14
            width: parent.width - 26
            spacing: 0

            Row {
                leftPadding: 6
                bottomPadding: 14
                spacing: 11
                GibeonLogo { size: 34; anchors.verticalCenter: parent.verticalCenter }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: I18n.tr("Systemsteuerung"); color: Theme.text; font.pixelSize: 15; font.bold: true }
                    Text { text: "Gibeon OS"; color: Theme.textMuted; font.pixelSize: 11 }
                }
            }

            // Suchfeld, eingelassen
            Rectangle {
                width: parent.width
                height: 36
                radius: 12
                color: Theme.tint(0.06)
                border.color: search.activeFocus ? Theme.accent : Theme.tint(0.03)
                Rectangle { x: 8; y: 1; width: parent.width - 16; height: 1; color: Theme.tint(0.07) }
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
            Item { width: 1; height: 8 }

            Flickable {
                id: navList
                width: parent.width
                height: nav.height - y - 14 - konto.height - 10
                contentHeight: navCol.implicitHeight + 8
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: navList.contentHeight > navList.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
                // Der ausgewählte Eintrag soll sichtbar sein (z. B. beim Start auf „Benutzerkonten“)
                function zeige(item) {
                    const p = item.mapToItem(navCol, 0, 0)
                    const maxY = Math.max(0, contentHeight - height)
                    if (p.y < contentY) contentY = Math.max(0, p.y - 30)
                    else if (p.y + item.height > contentY + height) contentY = Math.min(maxY, p.y + item.height - height + 40)
                }
                Column {
                    id: navCol
                    y: 2
                    width: navList.width - (navList.contentHeight > navList.height ? 10 : 0)
                    spacing: 5
                    Repeater {
                        model: win.shown
                        delegate: Column {
                            id: navItem
                            required property var modelData
                            required property int index
                            readonly property bool on: modelData.key === win.current.key
                            readonly property bool firstOfGroup: index === 0 || win.shown[index - 1].group !== modelData.group
                            width: navCol.width
                            Text {
                                visible: navItem.firstOfGroup
                                leftPadding: 8
                                topPadding: navItem.index === 0 ? 4 : 12
                                bottomPadding: 6
                                text: navItem.modelData.group.toUpperCase()
                                color: Theme.textMuted
                                font.pixelSize: 10
                                font.bold: true
                                font.letterSpacing: 1.2
                            }
                            NavKarte {
                                id: karte
                                width: parent.width
                                height: 38
                                current: navItem.on
                                onCurrentChanged: if (current) Qt.callLater(navList.zeige, karte)
                                Component.onCompleted: if (current) Qt.callLater(navList.zeige, karte)
                                hovered: nm.containsMouse
                                SvgIcon { x: 22; anchors.verticalCenter: parent.verticalCenter; name: navItem.modelData.icon; size: 17 }
                                Text {
                                    x: 50
                                    width: parent.width - 58
                                    elide: Text.ElideRight
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: navItem.modelData.name
                                    color: Theme.text
                                    font.pixelSize: 13
                                    font.bold: navItem.on
                                }
                                MouseArea { id: nm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.current = navItem.modelData }
                                Accessible.role: Accessible.PageTab
                                Accessible.name: navItem.modelData.name
                            }
                        }
                    }
                    Text {
                        visible: win.shown.length === 0
                        leftPadding: 8
                        topPadding: 8
                        text: I18n.tr("Nichts gefunden")
                        color: Theme.textMuted
                        font.pixelSize: 13
                    }
                }
            }
        }

        // Unten: das eigene Konto (öffnet „Benutzerkonten“)
        Rectangle {
            id: konto
            x: 14
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            width: parent.width - 26
            height: 50
            radius: 14
            color: km.containsMouse ? Qt.rgba(1, 1, 1, 0.6) : "transparent"
            Row {
                x: 8
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                Avatar { size: 30; source: session.avatar; initials: session.initials; anchors.verticalCenter: parent.verticalCenter }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: session.userName; color: Theme.text; font.pixelSize: 13; font.bold: true }
                    Text { text: I18n.tr("Dein Konto"); color: Theme.textMuted; font.pixelSize: 11 }
                }
            }
            MouseArea { id: km; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.current = win.pages.find(p => p.key === "users") }
            Accessible.role: Accessible.Button
            Accessible.name: I18n.tr("Dein Konto")
        }
    }

    // ---- Seite: helles Blatt mit runden Ecken, unten der Hinweis „gilt sofort“ ---------
    Item {
        id: blattSchatten
        anchors.fill: blatt
        Rectangle { x: 0; y: 3; width: parent.width; height: parent.height; radius: 20; color: Qt.rgba(40 / 255, 45 / 255, 90 / 255, 0.06) }
    }
    Rectangle {
        id: blatt
        anchors.left: nav.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: 12
        anchors.leftMargin: 2
        radius: 20
        color: Theme.surface
        border.color: Qt.rgba(1, 1, 1, 0.9)

        Loader {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: fuss.top
            anchors.topMargin: 4
            clip: true
            source: Qt.resolvedUrl("pages/" + win.current.file)
        }

        Item {
            id: fuss
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 46
            Rectangle { x: 28; width: parent.width - 56; height: 1; color: Theme.tint(0.06) }
            Row {
                x: 30
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                SvgIcon { name: "check"; size: 15; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: I18n.tr("Änderungen gelten sofort – ohne Übernehmen oder Neustart")
                    color: Theme.textMuted
                    font.pixelSize: 12
                }
            }
        }
    }
}
