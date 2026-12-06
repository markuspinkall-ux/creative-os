import QtQuick
import Creative
import ".."

SettingsPage {
    id: root

    PageHeader {
        title: I18n.tr("Mein Server")
        subtitle: I18n.tr("Deine eigene Webseite auf einer eigenen Festplatte – ein Schalter, fertig.")
    }

    Message { text: server.installed ? server.message : "„Mein Server“ ist auf diesem System nicht installiert."; warning: !server.installed || server.message.indexOf("nicht") >= 0 }

    // ---- Schalter -------------------------------------------------------------------
    Rectangle {
        width: parent.width
        height: 96
        radius: 16
        color: server.active ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.1) : Theme.tint(0.03)
        border.color: server.active ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.35) : "transparent"

        Rectangle {
            x: 20
            anchors.verticalCenter: parent.verticalCenter
            width: 56; height: 56; radius: 16
            color: server.active ? Theme.accent : Theme.tint(0.08)
            SvgIcon { anchors.centerIn: parent; name: server.active ? "server-dark" : "server"; size: 26 }
        }
        Column {
            x: 94
            width: parent.width - 94 - right.width - 30
            anchors.verticalCenter: parent.verticalCenter
            spacing: 5
            Row {
                spacing: 8
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 9; height: 9; radius: 5
                    color: server.active ? Theme.ok : Theme.textMuted
                }
                Text {
                    text: server.busy ? I18n.tr("Einen Moment …") : (server.active ? I18n.tr("Server läuft") : I18n.tr("Server ist aus"))
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 17
                    font.bold: true
                }
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: server.active ? I18n.tr("Im Heimnetz erreichbar unter ") + server.urls.join("  ·  ")
                                    : I18n.tr("Wähle unten eine Festplatte und schalte den Server ein.")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
        }
        Row {
            id: right
            anchors.right: parent.right
            anchors.rightMargin: 20
            anchors.verticalCenter: parent.verticalCenter
            spacing: 16
            CButton { visible: server.active; text: I18n.tr("Webseite öffnen"); anchors.verticalCenter: parent.verticalCenter; onClicked: server.openWebsite() }
            CSwitch {
                anchors.verticalCenter: parent.verticalCenter
                checked: server.active
                enabled: !server.busy
                opacity: server.busy ? 0.5 : 1
                label: I18n.tr("Server eingeschaltet")
                onToggled: (v) => server.setEnabled(v)
            }
        }
    }

    Card {
        title: I18n.tr("Datenbanken")
        SettingRow {
            label: I18n.tr("MariaDB")
            hint: I18n.tr("Lokalen Datenbankserver starten und grafisch verwalten")
            last: true
            Row {
                spacing: 8
                CButton { text: I18n.tr("MariaDB starten"); enabled: !server.busy; onClicked: server.startDatabase() }
                CButton { text: I18n.tr("MariaDB öffnen"); onClicked: server.openDatabase() }
            }
        }
    }

    // ---- Speicherort ------------------------------------------------------------------
    Card {
        title: I18n.tr("Speicherort")
        subtitle: server.active ? I18n.tr("Zum Wechseln den Server zuerst ausschalten.") : I18n.tr("Hier liegt deine Webseite. Es wird nichts formatiert oder gelöscht.")
        Grid {
            id: grid
            width: parent.width
            columns: width > 760 ? 3 : (width > 480 ? 2 : 1)
            spacing: 12
            bottomPadding: 6
            Repeater {
                model: server.disks
                delegate: Rectangle {
                    width: (grid.width - (grid.columns - 1) * 12) / grid.columns
                    height: 108
                    radius: 14
                    color: modelData.selected ? Theme.tint(0.05) : (dm.containsMouse ? Theme.tint(0.04) : Theme.tint(0.02))
                    border.color: modelData.selected ? Theme.accent : Theme.tint(0.08)
                    border.width: modelData.selected ? 2 : 1
                    Column {
                        x: 16; y: 14
                        width: parent.width - 32
                        spacing: 9
                        Item {
                            width: parent.width
                            height: 22
                            Text {
                                width: parent.width - tag.width - 8
                                anchors.verticalCenter: parent.verticalCenter
                                elide: Text.ElideRight
                                text: modelData.name
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.bold: true
                            }
                            Rectangle {
                                id: tag
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                width: tagText.implicitWidth + 14
                                height: 20
                                radius: 6
                                color: modelData.selected ? Theme.accent : Theme.tint(0.08)
                                Text {
                                    id: tagText
                                    anchors.centerIn: parent
                                    text: modelData.selected ? I18n.tr("Server") : (modelData.system ? I18n.tr("System") : I18n.tr("Verfügbar"))
                                    color: modelData.selected ? Theme.accentText : Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    font.bold: true
                                }
                            }
                        }
                        Rectangle {
                            width: parent.width; height: 6; radius: 3
                            color: Theme.tint(0.1)
                            Rectangle { width: parent.width * modelData.used; height: 6; radius: 3; color: modelData.selected ? Theme.accent : "#5a6478" }
                        }
                        Text {
                            width: parent.width
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                            text: modelData.info
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    MouseArea { id: dm; anchors.fill: parent; hoverEnabled: true; cursorShape: server.active ? Qt.ArrowCursor : Qt.PointingHandCursor; onClicked: server.choose(modelData.device) }
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData.name
                    Accessible.checked: modelData.selected
                }
            }
        }
        Text {
            visible: server.disks.length <= 1
            width: parent.width
            wrapMode: Text.WordWrap
            bottomPadding: 8
            text: I18n.tr("Tipp: Mit einer zweiten Festplatte bleibt die Webseite getrennt vom System. Ohne Zusatzplatte nutzt der Server einen geschützten Ordner auf dem System-Laufwerk.")
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }
    }

    // ---- Webseite ---------------------------------------------------------------------
    Card {
        title: I18n.tr("Webseite")
        SettingRow {
            label: I18n.tr("Ordner „Webseite“")
            hint: server.site.length ? server.site : I18n.tr("Wird beim Einschalten angelegt")
            CButton { text: I18n.tr("Ordner öffnen"); enabled: server.site.length > 0; onClicked: server.openFolder() }
        }
        SettingRow {
            label: I18n.tr("PHP")
            hint: server.php ? I18n.tr("Eingeschaltet – index.php funktioniert") : I18n.tr("Nur normale Webseiten (HTML)")
            Text { text: server.php ? I18n.tr("Aktiv") : "–"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
        }
        SettingRow {
            label: I18n.tr("Erreichbar")
            hint: server.domain ? I18n.tr("Im Heimnetz und im Internet: ") + "https://" + server.domain
                                : I18n.tr("Nur im eigenen Heimnetz – von außen ist der Server nicht sichtbar.")
            last: true
            SvgIcon { name: "secure"; size: 18 }
        }
    }

    // ---- Internet ---------------------------------------------------------------------
    Card {
        title: I18n.tr("Im Internet erreichbar")
        subtitle: I18n.tr("Mit kostenloser Adresse von DuckDNS und automatischem HTTPS-Zertifikat")
        visible: server.installed

        SettingRow {
            visible: server.domain !== ""
            label: "https://" + server.domain
            hint: I18n.tr("Deine Webseite ist aus dem Internet erreichbar.")
            CButton { text: I18n.tr("Nur noch Heimnetz"); enabled: !server.busy; onClicked: server.disableInternet() }
        }

        Column {
            visible: server.domain === ""
            width: parent.width
            spacing: 12
            bottomPadding: 6

            Repeater {
                model: [
                    I18n.tr("Auf duckdns.org kostenlos anmelden und einen Namen anlegen, z. B. „markus“ → markus.duckdns.org."),
                    I18n.tr("Im Router die Ports 80 und 443 an diesen PC weiterleiten") + (server.localIp ? I18n.tr(" (IP-Adresse: ") + server.localIp + ")." : "."),
                    I18n.tr("Hier Namen und Token von duckdns.org eintragen und einschalten.")
                ]
                delegate: Row {
                    spacing: 12
                    Rectangle {
                        width: 24; height: 24; radius: 12
                        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
                        Text { anchors.centerIn: parent; text: index + 1; color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                    }
                    Text {
                        width: col.width - 40
                        anchors.verticalCenter: parent.verticalCenter
                        wrapMode: Text.WordWrap
                        text: modelData
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                }
            }
            Item { id: col; width: parent.width; height: 1 }

            Row {
                spacing: 8
                Rectangle {
                    width: 280; height: 36; radius: 10
                    color: Theme.ground
                    border.color: duckName.activeFocus ? Theme.accent : Theme.hairline
                    TextInput {
                        id: duckName
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 118
                        verticalAlignment: TextInput.AlignVCenter
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        clip: true
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.rightMargin: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: ".duckdns.org"
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                    Text {
                        visible: duckName.text.length === 0
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Dein Name")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                }
                Rectangle {
                    width: 300; height: 36; radius: 10
                    color: Theme.ground
                    border.color: duckToken.activeFocus ? Theme.accent : Theme.hairline
                    TextInput {
                        id: duckToken
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        verticalAlignment: TextInput.AlignVCenter
                        echoMode: TextInput.Password
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        clip: true
                    }
                    Text {
                        visible: duckToken.text.length === 0
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Token (von duckdns.org)")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                }
            }
            Row {
                spacing: 8
                CButton { text: I18n.tr("duckdns.org öffnen"); onClicked: server.openDuckDns() }
                CButton {
                    text: I18n.tr("Im Internet freigeben")
                    primary: true
                    enabled: server.active && !server.busy && duckName.text.length > 0 && duckToken.text.length > 0
                    onClicked: server.enableInternet(duckName.text, duckToken.text)
                }
            }
            Rectangle {
                width: parent.width
                height: warn.implicitHeight + 20
                radius: 10
                color: Qt.rgba(1, 0.69, 0.48, 0.1)
                Text {
                    id: warn
                    x: 12
                    width: parent.width - 24
                    anchors.verticalCenter: parent.verticalCenter
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Dann kann jeder deine Webseite sehen. Lege nur hinein, was öffentlich sein darf. Mit „Nur noch Heimnetz“ ist der Server sofort wieder privat.")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
            }
        }
    }

    // ---- Verbindung prüfen --------------------------------------------------------------
    Card {
        title: I18n.tr("Verbindung prüfen")
        subtitle: I18n.tr("Zeigt deine aktuelle Heimadresse und findet Fehler auf dem Weg aus dem Internet")
        visible: server.installed

        Repeater {
            model: [
                { label: I18n.tr("Adresse im Heimnetz"), hint: I18n.tr("Diese IP muss im Router als Ziel der Portfreigabe stehen"), value: server.net.local },
                { label: I18n.tr("Heimadresse im Internet (IPv4)"), hint: I18n.tr("Vergibt dein Anbieter – kann sich ändern, z. B. nach Router-Neustart"), value: server.net.ipv4 },
                { label: I18n.tr("Heimadresse im Internet (IPv6)"), hint: "", value: server.net.ipv6 },
                { label: server.domain ? server.domain + I18n.tr(" zeigt auf") : I18n.tr("DuckDNS"), hint: I18n.tr("Muss mit der Heimadresse übereinstimmen"), value: server.domain ? server.net.dns : I18n.tr("nicht eingerichtet") },
                { label: I18n.tr("Letzte DuckDNS-Aktualisierung"), hint: I18n.tr("Läuft automatisch alle 5 Minuten"), value: server.net.last }
            ]
            delegate: SettingRow {
                visible: index !== 4 || server.domain !== ""
                label: modelData.label
                hint: modelData.hint
                Text {
                    text: server.netBusy ? "…" : (modelData.value || "–")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    font.bold: true
                }
            }
        }

        Column {
            width: parent.width
            spacing: 8
            topPadding: 6
            bottomPadding: 6
            Repeater {
                model: server.netBusy ? [] : (server.net.issues || [])
                delegate: Rectangle {
                    width: parent.width
                    height: issueText.implicitHeight + 18
                    radius: 10
                    color: modelData.level === "ok" ? Qt.rgba(Theme.ok.r, Theme.ok.g, Theme.ok.b, 0.1)
                         : modelData.level === "error" ? Qt.rgba(1, 0.42, 0.42, 0.12)
                         : modelData.level === "warn" ? Qt.rgba(1, 0.69, 0.48, 0.12)
                         : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.1)
                    Rectangle {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        width: 9; height: 9; radius: 5
                        color: modelData.level === "ok" ? Theme.ok : modelData.level === "error" ? "#ff6b6b"
                             : modelData.level === "warn" ? Theme.flame : Theme.accent
                    }
                    Text {
                        id: issueText
                        x: 30
                        width: parent.width - 42
                        anchors.verticalCenter: parent.verticalCenter
                        wrapMode: Text.WordWrap
                        text: modelData.text
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
            }
            Row {
                spacing: 8
                CButton { text: server.netBusy ? I18n.tr("Prüfe …") : I18n.tr("Erneut prüfen"); enabled: !server.netBusy; onClicked: server.checkNetwork() }
                CButton {
                    visible: server.domain !== ""
                    text: I18n.tr("Jetzt aktualisieren")
                    primary: true
                    enabled: !server.busy && !server.netBusy
                    onClicked: server.updateDuckDns()
                }
            }
        }
        Component.onCompleted: server.checkNetwork()
    }
}
