import QtQuick
import Creative
import ".."

// Gibeon Remote – Handys koppeln, die den PC einschalten (Wake-on-LAN), ausschalten, neu starten,
// schlafen legen, sperren und die Lautstärke ändern dürfen.
SettingsPage {
    id: root
    Component.onCompleted: remote.refresh()

    PageHeader {
        title: I18n.tr("Gibeon Remote")
        subtitle: I18n.tr("Den PC mit dem Handy einschalten und steuern – im Heimnetz und mit dem Gibeon-OS-Server auch von unterwegs")
    }

    // ---- Koppeln ---------------------------------------------------------------------------------
    Card {
        title: I18n.tr("Handy koppeln")
        Item {
            width: parent.width
            height: remote.wartet ? Math.max(qrBild.height, schritte.implicitHeight) + 8 : 64
            Rectangle {
                id: qrRahmen
                visible: remote.wartet
                width: 232; height: 232; radius: 18
                color: "white"
                border.color: Theme.hairline
                Image {
                    id: qrBild
                    anchors.centerIn: parent
                    width: 216; height: 216
                    source: remote.qr
                    sourceSize: Qt.size(432, 432)
                    smooth: false
                    Accessible.role: Accessible.Graphic
                    Accessible.name: I18n.tr("QR-Code zum Koppeln")
                }
            }
            Column {
                id: schritte
                visible: remote.wartet
                x: 256
                width: parent.width - 256
                spacing: 10
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Öffne die App Gibeon OS auf dem Handy, tippe auf „PC koppeln“ und halte die Kamera auf diesen Code.")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Das Handy muss dafür im selben WLAN sein wie der PC. Der Code gilt nur für ein Handy und schließt sich, sobald es verbunden ist.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                CButton { text: I18n.tr("Abbrechen"); onClicked: remote.abbrechen() }
            }
            Text {
                visible: !remote.wartet
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - koppelKnopf.width - 20
                wrapMode: Text.WordWrap
                text: I18n.tr("Zeigt einen QR-Code für die App Gibeon Remote. Jedes Handy bekommt einen eigenen Schlüssel – du kannst es unten jederzeit wieder entfernen.")
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
            }
            CButton {
                id: koppelKnopf
                visible: !remote.wartet
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                primary: true
                text: I18n.tr("Handy koppeln")
                onClicked: remote.koppeln()
            }
        }
    }

    // ---- Gekoppelte Handys -----------------------------------------------------------------------
    Card {
        title: I18n.tr("Gekoppelte Handys")
        SettingRow {
            visible: remote.geraete.length === 0
            label: I18n.tr("Noch kein Handy gekoppelt")
            hint: I18n.tr("Nur gekoppelte Handys dürfen den PC steuern – alle anderen werden abgewiesen.")
            last: true
        }
        Repeater {
            id: liste
            model: remote.geraete
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.name
                hint: modelData.zuletzt
                last: index === liste.count - 1
                CButton { text: I18n.tr("Entfernen"); onClicked: remote.entfernen(modelData.id) }
            }
        }
    }

    // ---- Entsperren per Handy --------------------------------------------------------------------
    Card {
        title: I18n.tr("Mit dem Handy entsperren")
        subtitle: I18n.tr("Das Handy prüft dich mit seiner Gesichtserkennung oder dem Fingerabdruck – dein Gesicht verlässt das Handy nie")
        SettingRow {
            label: I18n.tr("Entsperren erlauben")
            hint: I18n.tr("Nur direkt im Heimnetz und nur von gekoppelten Handys. Über den Gibeon-OS-Server lässt sich der PC nie entsperren. Wer dein Handy entsperren kann, kann damit auch den PC entsperren.")
            last: true
            CSwitch {
                checked: remote.entsperren
                label: I18n.tr("Entsperren erlauben")
                onToggled: (v) => remote.setEntsperren(v)
            }
        }
    }

    // ---- Einschalten per Handy -------------------------------------------------------------------
    Card {
        title: I18n.tr("Einschalten per Handy")
        subtitle: I18n.tr("Wake-on-LAN: die Netzwerkkarte hört auch im ausgeschalteten PC mit und weckt ihn auf")
        Message { visible: remote.hinweis.length > 0; text: remote.hinweis; warning: true; width: parent.width }
        SettingRow {
            label: I18n.tr("Netzwerkkarte")
            hint: remote.kabel ? (remote.mac + (remote.adresse ? " · " + remote.adresse : "")) : I18n.tr("keine Kabelverbindung")
        }
        SettingRow {
            label: I18n.tr("Wake-on-LAN in Gibeon OS")
            hint: remote.wol === "an" ? I18n.tr("Eingeschaltet – Gibeon OS stellt das für Kabelverbindungen selbst ein")
                  : remote.wol === "aus" ? I18n.tr("Für diese Verbindung ausgeschaltet – in den Netzwerkeinstellungen der Kabelverbindung wieder auf „Magic Packet“ stellen")
                  : I18n.tr("Gibeon OS schaltet es für Kabelverbindungen automatisch ein")
        }
        SettingRow {
            label: I18n.tr("Einmal im BIOS einschalten")
            hint: I18n.tr("Beim Start Entf drücken, F7 für den erweiterten Modus, dann „Advanced › APM Configuration“: „Power On By PCI-E“ auf „Enabled“ und – falls vorhanden – „ErP Ready“ auf „Disabled“. Mit F10 speichern. Bei anderen Herstellern heißt es z. B. „Wake on LAN“ oder „Resume by LAN“.")
        }
        SettingRow {
            label: I18n.tr("Von unterwegs")
            hint: I18n.tr("Das Weck-Signal kommt nur im Heimnetz an. Von unterwegs weckt dein Gibeon-OS-Server den PC: im Server Center unter „Gibeon Remote“ einen zweiten QR-Code mit dem Handy scannen.")
            last: true
        }
    }

    // ---- App -------------------------------------------------------------------------------------
    Card {
        title: I18n.tr("App für Android")
        Item {
            width: parent.width
            height: 132
            Rectangle {
                width: 124; height: 124; radius: 14
                color: "white"; border.color: Theme.hairline
                Image {
                    anchors.centerIn: parent
                    width: 112; height: 112
                    source: remote.apkQr
                    sourceSize: Qt.size(224, 224)
                    smooth: false
                    Accessible.role: Accessible.Graphic
                    Accessible.name: I18n.tr("QR-Code zum Herunterladen der App")
                }
            }
            Column {
                x: 144
                width: parent.width - 144
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Mit der Handy-Kamera scannen und die App Gibeon OS installieren. Android fragt einmal, ob der Browser Apps installieren darf.")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
                }
                CButton { text: I18n.tr("Link öffnen"); onClicked: Qt.openUrlExternally(remote.apk) }
            }
        }
    }
}
