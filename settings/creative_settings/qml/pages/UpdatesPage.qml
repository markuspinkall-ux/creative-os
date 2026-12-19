import QtQuick
import Creative
import ".."

SettingsPage {
    readonly property var u: system.updates

    PageHeader {
        title: I18n.tr("Software & Updates")
        subtitle: u.version ? I18n.tr("Gibeon OS ") + u.version : ""
    }

    Card {
        Item {
            width: parent.width
            height: 76
            Rectangle {
                width: 52; height: 52; radius: 14
                anchors.verticalCenter: parent.verticalCenter
                color: u.state === "reboot" || u.state === "available" ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
                       : (u.state === "error" ? Qt.rgba(1, 0.69, 0.48, 0.15) : Qt.rgba(0.43, 0.86, 0.75, 0.15))
                SvgIcon { anchors.centerIn: parent; name: u.state === "available" ? "download" : (u.state === "reboot" ? "power" : "refresh"); size: 24 }
            }
            Column {
                x: 70
                width: parent.width - 70 - buttons.width - 16
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: u.state === "reboot" ? I18n.tr("Neustart erforderlich") : (u.state === "available" ? I18n.tr("Update verfügbar")
                          : (u.state === "current" ? I18n.tr("Alles aktuell") : (u.state === "classic" ? I18n.tr("Updates") : I18n.tr("Updates"))))
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 16
                    font.bold: true
                }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: u.text
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
            Row {
                id: buttons
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                CButton { visible: u.state === "reboot"; text: I18n.tr("Jetzt neu starten"); primary: true; onClicked: system.reboot() }
                CButton { visible: u.state === "available"; text: I18n.tr("Herunterladen"); primary: true; enabled: !u.busy; onClicked: system.downloadUpdate() }
                CButton {
                    visible: u.state !== "reboot" && u.state !== "available"
                    text: u.state === "classic" ? I18n.tr("Software öffnen") : (u.busy ? ((u.progressText || "").length ? I18n.tr("Bitte warten …") : I18n.tr("Suche …")) : I18n.tr("Nach Updates suchen"))
                    enabled: !u.busy
                    primary: u.state === "classic"
                    onClicked: system.checkUpdates()
                }
            }
        }
        // Fortschritt beim Herunterladen oder Kanalwechsel
        Column {
            visible: u.busy && (u.progressText || "").length > 0
            width: parent.width
            spacing: 6
            topPadding: 6
            bottomPadding: 12
            Rectangle {
                id: track
                width: parent.width
                height: 8
                radius: 4
                color: Theme.tint(0.08)
                clip: true
                // bekannter Fortschritt
                Rectangle {
                    visible: u.progress >= 0
                    width: track.width * Math.max(0.03, u.progress / 100)
                    height: parent.height
                    radius: 4
                    color: Theme.accent
                    Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
                }
                // noch unbekannt: laufender Streifen
                Rectangle {
                    id: runner
                    visible: u.progress < 0
                    width: track.width * 0.25
                    height: parent.height
                    radius: 4
                    color: Theme.accent
                    SequentialAnimation on x {
                        running: runner.visible
                        loops: Animation.Infinite
                        NumberAnimation { from: -track.width * 0.25; to: track.width; duration: 1400; easing.type: Easing.InOutQuad }
                    }
                }
            }
            Text {
                width: parent.width
                text: u.progressText + (u.progress >= 0 && u.progress < 100 ? "  ·  " + u.progress + " %" : "")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Du kannst dieses Fenster schließen – das Update lädt weiter. Im Terminal mitlesen:  creative-update --verfolgen")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
            }
        }
    }

    // Secure Boot: Treiber (Grafik, virtuelle Kamera) freischalten
    Card {
        visible: system.secureBoot.secureboot === true && system.secureBoot.enrolled !== true
        title: I18n.tr("Treiber für Secure Boot freischalten")
        subtitle: I18n.tr("Ohne Freischaltung laden NVIDIA-Treiber und die virtuelle Kamera nicht")
        SettingRow {
            label: system.secureBoot.pending ? I18n.tr("Vorgemerkt – jetzt neu starten") : I18n.tr("Einmalig bestätigen")
            hint: system.secureBootMessage || (system.secureBoot.pending
                  ? I18n.tr("Beim Neustart: „Enroll MOK“ › „Continue“ › „Yes“, Passwort creative, dann „Reboot“.")
                  : I18n.tr("Nach einem Klick fragt der PC beim nächsten Start einmal auf einem blauen Bildschirm nach (Passwort: creative)."))
            last: true
            Row {
                spacing: 8
                CButton { visible: !system.secureBoot.pending; text: I18n.tr("Freischalten"); primary: true; onClicked: system.enrollSecureBoot() }
                CButton { visible: system.secureBoot.pending === true; text: I18n.tr("Jetzt neu starten"); primary: true; onClicked: system.reboot() }
            }
        }
    }

    // Automatisch zurückgerollt?
    Card {
        visible: (u.rolledBack || "").length > 0
        SettingRow {
            label: I18n.tr("Ein Update wurde automatisch zurückgenommen")
            hint: I18n.tr("Am ") + u.rolledBack + I18n.tr(" ist eine neue Version nicht richtig gestartet. Gibeon OS ist von selbst zur letzten funktionierenden Version zurückgekehrt – deine Daten sind unberührt.")
            last: true
            Item { width: 1; height: 1 }
        }
    }

    // Von Hand auf den vorigen Stand zurück (rpm-ostree rollback)
    Card {
        id: zurueck
        visible: u.state !== "classic" && u.state !== "unknown"
        property bool fragen: false
        readonly property var vorher: u.previous || ({})
        readonly property bool da: (vorher.version || "").length > 0
        title: I18n.tr("Auf einen früheren Stand zurückstellen")
        subtitle: I18n.tr("Wenn nach einem Update etwas nicht mehr geht")
        SettingRow {
            label: u.rollbackPending ? I18n.tr("Früherer Stand ist vorgemerkt")
                   : (zurueck.da ? I18n.tr("Version ") + zurueck.vorher.version + (zurueck.vorher.datum ? I18n.tr(" vom ") + zurueck.vorher.datum : "")
                                 : I18n.tr("Noch kein früherer Stand"))
            hint: u.rollbackError ? u.rollbackError
                  : (u.rollbackPending ? I18n.tr("Nach dem nächsten Neustart läuft wieder dieser Stand. „Rückgängig“ behält die jetzige Version.")
                  : (!zurueck.da ? I18n.tr("Nach dem ersten Update steht hier die vorige Version zum Zurückstellen bereit.")
                  : (zurueck.fragen ? I18n.tr("Wirklich zurückstellen? Der PC startet beim nächsten Neustart mit diesem Stand. Deine Dateien, Einstellungen und Programme aus dem Store bleiben, wie sie sind. Ein neueres Update wird später wieder angeboten.")
                  : I18n.tr("Das ist die Version vor der jetzigen. Gibeon OS hebt sie auf, damit du jederzeit zurückkannst."))))
            last: true
            Row {
                spacing: 8
                CButton {
                    visible: u.rollbackPending
                    text: I18n.tr("Jetzt neu starten"); primary: true
                    onClicked: system.reboot()
                }
                CButton {
                    visible: u.rollbackPending
                    text: I18n.tr("Rückgängig"); enabled: !u.rollbackBusy
                    onClicked: system.rollback()
                }
                CButton {
                    visible: !u.rollbackPending && zurueck.da && !zurueck.fragen
                    text: I18n.tr("Zurückstellen …"); enabled: !u.rollbackBusy && !u.busy
                    onClicked: zurueck.fragen = true
                }
                CButton {
                    visible: !u.rollbackPending && zurueck.fragen
                    text: u.rollbackBusy ? I18n.tr("Bitte warten …") : I18n.tr("Ja, zurückstellen"); primary: true
                    enabled: !u.rollbackBusy
                    onClicked: system.rollback()
                }
                CButton {
                    visible: !u.rollbackPending && zurueck.fragen && !u.rollbackBusy
                    text: I18n.tr("Abbrechen")
                    onClicked: zurueck.fragen = false
                }
            }
        }
        Connections {
            target: system
            function onUpdatesChanged() { if (u.rollbackPending) zurueck.fragen = false }
        }
    }

    Card {
        visible: u.channel === "stabil" || u.channel === "test"
        title: I18n.tr("Update-Kanal")
        subtitle: I18n.tr("Welche Versionen dieser PC bekommt")
        SettingRow {
            readonly property string shown: u.wantChannel || u.pendingChannel || u.channel
            label: (shown === "test" ? I18n.tr("Test – neue Versionen sofort") : I18n.tr("Stabil – nur geprüfte Versionen"))
            hint: u.wantChannel ? I18n.tr("Wechsel läuft – die passende Version wird geladen (Fortschritt oben).")
                  : (u.pendingChannel ? I18n.tr("Gewechselt – aktiv nach dem nächsten Neustart. Ein Klick auf den anderen Kanal macht es rückgängig.")
                  : (shown === "test" ? I18n.tr("Du bekommst jede neue Version gleich nach dem Bauen und hilfst beim Testen.")
                                      : I18n.tr("Empfohlen. Neue Versionen kommen erst, wenn sie getestet und freigegeben sind.")))
            last: true
            Row {
                spacing: 6
                Repeater {
                    model: [{ k: "stabil", t: I18n.tr("Stabil") }, { k: "test", t: "Test" }]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool cur: (u.wantChannel || u.pendingChannel || u.channel) === modelData.k
                        width: chText.implicitWidth + 28
                        height: 34
                        radius: 17
                        opacity: u.busy && !cur ? 0.5 : 1
                        color: cur ? Theme.accent : (chMouse.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                        Text {
                            id: chText
                            anchors.centerIn: parent
                            text: modelData.t
                            color: parent.cur ? Theme.accentText : Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: true
                        }
                        MouseArea {
                            id: chMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: !u.busy
                            cursorShape: Qt.PointingHandCursor
                            onClicked: system.setChannel(modelData.k)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Update-Kanal ") + modelData.t
                    }
                }
            }
        }
    }

    Card {
        title: I18n.tr("So funktionieren Updates")
        SettingRow { label: I18n.tr("Automatisch im Hintergrund"); hint: I18n.tr("Gibeon OS lädt Updates selbst herunter, während du arbeitest."); Item { width: 1; height: 1 } }
        SettingRow { label: I18n.tr("Aktiv nach dem nächsten Neustart"); hint: I18n.tr("Nichts ändert sich mitten in der Arbeit."); Item { width: 1; height: 1 } }
        SettingRow { label: I18n.tr("Immer ein Weg zurück"); hint: I18n.tr("Startet eine neue Version nicht richtig, kehrt Gibeon OS von selbst zur letzten funktionierenden zurück."); Item { width: 1; height: 1 } }
        // Der Kernel gehört zum System-Abbild: kommt mit jedem Update, passend zu Grafiktreiber und Secure Boot
        SettingRow {
            label: I18n.tr("Linux-Kernel")
            hint: I18n.tr("Wird mit jedem Gibeon-OS-Update erneuert – immer passend zu Grafiktreiber und Secure Boot.")
            Text {
                text: system.info.kernel || "–"
                color: Theme.text
                font.family: "monospace"
                font.pixelSize: 13
            }
        }
        SettingRow {
            label: I18n.tr("Was ist neu?")
            hint: I18n.tr("Alle Neuerungen jeder freigegebenen Version")
            CButton { text: I18n.tr("Neuerungen ansehen"); onClicked: news.open() }
        }
        SettingRow {
            label: I18n.tr("Apps aktualisieren")
            hint: I18n.tr("Apps aus „Software“ (Flathub) werden dort aktualisiert.")
            last: true
            CButton { text: I18n.tr("Software öffnen"); onClicked: system.openSoftware() }
        }
    }

    NeuerungenDialog {
        id: news
        entries: system.changelog
        version: (system.info.release ? system.info.release.replace(I18n.tr("Gibeon OS "), "") + (u.version ? I18n.tr(" (Stand ") + u.version + ")" : "") : (u.version || ""))
        Component.onCompleted: if (showNews) Qt.callLater(open)
    }
}
