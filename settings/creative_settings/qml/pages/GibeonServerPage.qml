import QtQuick
import QtQuick.Controls.Basic
import Creative
import ".."

// Systemsteuerung › Gibeon Server: den eigenen Server im Heimnetz verbinden. Seine Freigaben
// erscheinen danach im Dateibrowser links unter den Laufwerken.
SettingsPage {
    id: root

    component Field: Rectangle {
        id: field
        property alias text: input.text
        property alias input: input
        property string placeholder
        property bool password: false
        signal accepted()
        width: 320; height: 38; radius: 10
        color: Theme.ground
        border.color: input.activeFocus ? Theme.accent : Theme.hairline
        TextInput {
            id: input
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            verticalAlignment: TextInput.AlignVCenter
            echoMode: field.password ? TextInput.Password : TextInput.Normal
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: 14
            clip: true
            onAccepted: field.accepted()
        }
        Text {
            visible: input.text.length === 0
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            text: field.placeholder
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 14
        }
    }

    function verbinden() {
        gibeonServer.connectServer(hostField.text, userField.text, passField.text)
        passField.text = ""
    }

    component Hint: Text {
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 12
    }

    PageHeader {
        title: I18n.tr("Gibeon Server")
        subtitle: I18n.tr("Deinen Gibeon OS Server im Heimnetz verbinden – seine Freigaben erscheinen im Dateibrowser links unter den Laufwerken.")
        CButton { text: I18n.tr("Server Center öffnen"); onClicked: gibeonServer.openCenter() }
    }

    Text {
        visible: gibeonServer.message.length > 0
        width: parent.width
        wrapMode: Text.WordWrap
        text: gibeonServer.message
        color: gibeonServer.error ? Theme.flame : Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 13
    }

    // ---- verbunden ----------------------------------------------------------------------------
    Card {
        visible: gibeonServer.connected
        title: I18n.tr("Verbunden mit %1").arg(gibeonServer.host)
        subtitle: I18n.tr("Angemeldet als %1 · Passwort im Schlüsselbund").arg(gibeonServer.user)
        Column {
            width: parent.width
            spacing: 8
            Repeater {
                model: gibeonServer.shares
                delegate: Row {
                    required property string modelData
                    spacing: 10
                    SvgIcon { name: "server"; size: 18; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: modelData; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                }
            }
            // Im Dateibrowser: an/aus; die Systemfreigabe „gibeonosserver“ erscheint dort nie
            SettingRow {
                width: parent.width
                label: I18n.tr("Im Dateibrowser anzeigen")
                hint: I18n.tr("Links unter den Laufwerken – ohne die Systemfreigabe „gibeonosserver“. Per Rechtsklick kannst du eine Verknüpfung für dich umbenennen.")
                last: true
                CSwitch {
                    label: I18n.tr("Im Dateibrowser anzeigen")
                    checked: gibeonServer.showInFiles
                    onToggled: (v) => gibeonServer.setShowInFiles(v)
                }
            }
            Hint {
                visible: gibeonServer.shares.length === 0
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Für diesen Benutzer gibt es noch keine Freigaben. Leg sie im Server Center unter „Freigaben“ an und tippe dann auf „Aktualisieren“.")
            }
            Row {
                spacing: 8
                CButton { text: I18n.tr("Aktualisieren"); enabled: !gibeonServer.busy; onClicked: gibeonServer.refresh() }
                CButton { text: I18n.tr("Trennen"); danger: true; enabled: !gibeonServer.busy; onClicked: gibeonServer.disconnectServer() }
            }
        }
    }

    // ---- verbinden ----------------------------------------------------------------------------
    Card {
        visible: !gibeonServer.connected
        title: I18n.tr("Mit dem Server verbinden")
        subtitle: I18n.tr("Benutzer für Freigaben legst du im Server Center unter „Freigaben“ an.")
        Column {
            width: parent.width
            spacing: 10
            Row {
                spacing: 8
                Repeater {
                    model: gibeonServer.found
                    delegate: CButton {
                        required property var modelData
                        text: modelData.name + " (" + modelData.host + ")"
                        onClicked: hostField.text = modelData.host
                    }
                }
                CButton { text: I18n.tr("Im Heimnetz suchen"); enabled: !gibeonServer.busy; onClicked: gibeonServer.search() }
            }
            Hint { text: I18n.tr("Adresse des Servers") }
            Field {
                id: hostField
                placeholder: "gibeon-server.local"
                text: gibeonServer.found.length > 0 ? gibeonServer.found[0].host : "gibeon-server.local"
            }
            Hint { text: I18n.tr("Benutzername") }
            Field { id: userField; placeholder: I18n.tr("wie im Server Center angelegt") }
            Hint { text: I18n.tr("Passwort") }
            Field { id: passField; password: true; onAccepted: if (connectButton.enabled) root.verbinden() }
            CButton {
                id: connectButton
                text: gibeonServer.busy ? I18n.tr("Verbinde …") : I18n.tr("Verbinden")
                primary: true
                enabled: !gibeonServer.busy && hostField.text.length > 0 && userField.text.length > 0 && passField.text.length > 0
                onClicked: root.verbinden()
            }
        }
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 12
        text: I18n.tr("Datenbanken, Webseiten, Skripte, Benutzer und Rechte richtest du im Server Center ein. Die Freigaben sind nur im Heimnetz erreichbar.")
    }
}
