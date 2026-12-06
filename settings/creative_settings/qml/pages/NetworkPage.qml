import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root
    property string asking: ""   // WLAN, für das gerade das Passwort abgefragt wird

    PageHeader {
        title: I18n.tr("Netzwerk")
        subtitle: network.wired ? I18n.tr("Mit Kabel verbunden") : (network.connected ? I18n.tr("Verbunden mit „%1“").arg(network.ssid) : I18n.tr("Nicht verbunden"))
        CButton { text: I18n.tr("Netzwerke suchen"); enabled: network.wifiEnabled; onClicked: network.rescan() }
    }

    Message { text: network.available ? network.message : I18n.tr("Die Netzwerkverwaltung (NetworkManager) läuft nicht."); warning: !network.available || network.message.indexOf("nicht") >= 0 }

    Card {
        title: I18n.tr("WLAN")
        SettingRow {
            label: I18n.tr("WLAN verwenden")
            hint: network.wifiEnabled ? I18n.tr("Eingeschaltet") : I18n.tr("Ausgeschaltet – z. B. im Flugzeug")
            last: !network.wifiEnabled || network.networks.length === 0
            CSwitch { checked: network.wifiEnabled; label: I18n.tr("WLAN"); onToggled: (v) => network.setWifiEnabled(v) }
        }
        Repeater {
            model: network.wifiEnabled ? network.networks : []
            delegate: Column {
                width: parent.width
                Item {
                    width: parent.width
                    height: 52
                    Rectangle {
                        anchors.fill: parent
                        anchors.topMargin: 4
                        anchors.bottomMargin: 4
                        radius: 10
                        color: wm.containsMouse ? Theme.subtle : "transparent"
                    }
                    SvgIcon {
                        x: 10
                        anchors.verticalCenter: parent.verticalCenter
                        name: "wifi"
                        size: 18
                        opacity: 0.35 + 0.65 * modelData.strength / 100
                    }
                    Column {
                        x: 42
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2
                        Text { text: modelData.ssid; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: modelData.inUse }
                        Text {
                            text: modelData.inUse ? I18n.tr("Verbunden") : (modelData.known ? I18n.tr("Gespeichert") : (modelData.secured ? I18n.tr("Geschützt") : I18n.tr("Offen")))
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    SvgIcon {
                        visible: modelData.secured
                        anchors.right: connectBtn.left
                        anchors.rightMargin: 12
                        anchors.verticalCenter: parent.verticalCenter
                        name: "lock"
                        size: 14
                        opacity: 0.6
                    }
                    CButton {
                        id: connectBtn
                        anchors.right: parent.right
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        visible: !modelData.inUse
                        text: I18n.tr("Verbinden")
                        enabled: !network.busy
                        onClicked: {
                            if (modelData.secured && !modelData.known) {
                                root.asking = modelData.ssid
                                pw.text = ""
                                pw.forceActiveFocus()
                            } else {
                                network.connectTo(modelData.ssid, "")
                            }
                        }
                    }
                    MouseArea { id: wm; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                }
                // Passwort direkt unter dem gewählten Netz
                Row {
                    visible: root.asking === modelData.ssid
                    spacing: 8
                    leftPadding: 42
                    bottomPadding: 10
                    TextField {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: pw
                        width: 260
                        height: 36
                        echoMode: TextInput.Password
                        placeholderText: I18n.tr("WLAN-Passwort")
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        leftPadding: 12
                        background: Rectangle { radius: 10; color: Theme.ground; border.color: pw.activeFocus ? Theme.accent : Theme.hairline }
                        onAccepted: { network.connectTo(modelData.ssid, text); root.asking = "" }
                    }
                    CButton { text: I18n.tr("Verbinden"); primary: true; onClicked: { network.connectTo(modelData.ssid, pw.text); root.asking = "" } }
                    CButton { text: I18n.tr("Abbrechen"); onClicked: root.asking = "" }
                }
            }
        }
    }

    Card {
        title: I18n.tr("Kabel (LAN)")
        SettingRow {
            label: network.wired ? I18n.tr("Verbunden") : I18n.tr("Kein Kabel eingesteckt")
            hint: I18n.tr("Mit Kabel verbindet sich der PC automatisch – hier ist nichts einzustellen.")
            last: true
            SvgIcon { name: "wired"; size: 20; opacity: network.wired ? 1 : 0.35 }
        }
    }

    Component.onCompleted: network.rescan()
}
