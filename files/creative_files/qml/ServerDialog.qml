import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative

// „Server hinzufügen“: FTP, FTPS oder SFTP als Verknüpfung unter „Geräte“.
// Verbunden wird sofort – gespeichert nur, wenn die Anmeldung klappt.
Popup {
    id: dlg
    property string protokoll: "sftp"
    property bool busy: false
    readonly property var standardPorts: ({ sftp: 22, ftps: 21, ftp: 21 })

    function ask(felder) {
        const f = felder || {}
        protokoll = f.protokoll || "sftp"
        nameField.text = ""
        hostField.text = f.host || ""
        portField.text = String(f.port || standardPorts[protokoll])
        userField.text = f.benutzer || ""
        passField.text = f.passwort || ""
        folderField.text = f.ordner || ""
        error.text = ""
        busy = false
        open()
        ;(hostField.text ? (userField.text ? passField : userField) : hostField).forceActiveFocus()
    }

    function submit() {
        if (busy) return
        error.text = ""
        busy = true
        fm.addServer(nameField.text, protokoll, hostField.text, parseInt(portField.text) || 0,
                     userField.text, passField.text, folderField.text)
    }

    Connections {
        target: fm
        function onServerResult(ok, fehler) {
            if (!dlg.opened) return
            dlg.busy = false
            if (ok) dlg.close()
            else error.text = fehler
        }
    }

    anchors.centerIn: Overlay.overlay
    width: 480
    modal: true
    focus: true
    padding: 24
    closePolicy: busy ? Popup.NoAutoClose : Popup.CloseOnEscape
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
    background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }

    contentItem: Column {
        spacing: 14
        Row {
            spacing: 14
            Rectangle {
                width: 44; height: 44; radius: 12
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)
                SvgIcon { anchors.centerIn: parent; name: "server"; size: 22 }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Text {
                    text: I18n.tr("Server hinzufügen")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 17
                    font.bold: true
                }
                Text {
                    text: I18n.tr("Danach öffnest du ihn wie einen Ordner unter „Geräte“.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
            }
        }

        // Protokoll als Umschalter
        Rectangle {
            width: parent.width
            height: 40
            radius: 10
            color: Theme.tint(0.05)
            Row {
                anchors.fill: parent
                anchors.margins: 4
                Repeater {
                    model: [["sftp", "SFTP"], ["ftps", "FTPS"], ["ftp", "FTP"]]
                    delegate: Rectangle {
                        readonly property bool sel: dlg.protokoll === modelData[0]
                        width: (parent.width) / 3
                        height: parent.height
                        radius: 8
                        color: sel ? Theme.raised : "transparent"
                        border.color: sel ? Theme.hairline : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: modelData[1]
                            color: parent.sel ? Theme.accent : Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: parent.sel
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const alt = dlg.standardPorts[dlg.protokoll]
                                dlg.protokoll = modelData[0]
                                if (!portField.text || parseInt(portField.text) === alt)
                                    portField.text = String(dlg.standardPorts[dlg.protokoll])
                            }
                        }
                    }
                }
            }
        }
        Text {
            width: parent.width
            wrapMode: Text.Wrap
            text: dlg.protokoll === "sftp" ? I18n.tr("Verschlüsselt über SSH – die beste Wahl, wenn der Server es kann. Nur hier lassen sich auch Rechte setzen.")
                : dlg.protokoll === "ftps" ? I18n.tr("FTP mit Verschlüsselung (TLS).")
                : I18n.tr("Unverschlüsselt – Passwort und Dateien gehen im Klartext durchs Netz.")
            color: dlg.protokoll === "ftp" ? Theme.flame : Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }

        Row {
            width: parent.width
            spacing: 10
            Field { id: hostField; objectName: "hostField"; label: I18n.tr("Server"); placeholder: I18n.tr("z. B. meine-seite.de oder 192.168.1.20"); width: parent.width - 100 }
            Field { id: portField; objectName: "portField"; label: I18n.tr("Port"); width: 90; digits: true }
        }
        Row {
            width: parent.width
            spacing: 10
            Field { id: userField; objectName: "userField"; label: I18n.tr("Benutzername"); width: (parent.width - 10) / 2 }
            Field { id: passField; objectName: "passField"; label: I18n.tr("Passwort"); secret: true; width: (parent.width - 10) / 2 }
        }
        Row {
            width: parent.width
            spacing: 10
            Field { id: nameField; objectName: "nameField"; label: I18n.tr("Name unter „Geräte“ (optional)"); placeholder: hostField.text; width: (parent.width - 10) / 2 }
            Field { id: folderField; objectName: "folderField"; label: I18n.tr("Startordner (optional)"); placeholder: "/"; width: (parent.width - 10) / 2 }
        }

        Text {
            id: error
            visible: text.length > 0
            width: parent.width
            wrapMode: Text.Wrap
            color: Theme.flame
            font.family: Theme.fontFamily
            font.pixelSize: 13
        }
        Item {
            width: parent.width
            height: 40
            Text {
                visible: dlg.busy
                anchors.verticalCenter: parent.verticalCenter
                text: I18n.tr("Verbinde …")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                CButton { text: I18n.tr("Abbrechen"); enabled: !dlg.busy; onClicked: dlg.close() }
                CButton { text: I18n.tr("Verbinden"); primary: true; enabled: !dlg.busy; onClicked: dlg.submit() }
            }
        }
    }

    component Field: Column {
        id: fieldRoot
        property string label
        property string placeholder
        property bool secret: false
        property bool digits: false
        property alias text: input.text
        function forceActiveFocus() { input.forceActiveFocus() }
        spacing: 5
        Text {
            text: fieldRoot.label
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }
        TextField {
            GibeonT.ContextMenu.menu: CTextMenu {}
            id: input
            width: fieldRoot.width
            height: 38
            leftPadding: 12
            placeholderText: fieldRoot.placeholder
            placeholderTextColor: Theme.textMuted
            echoMode: fieldRoot.secret ? TextInput.Password : TextInput.Normal
            inputMethodHints: fieldRoot.digits ? Qt.ImhDigitsOnly : (fieldRoot.secret ? Qt.ImhSensitiveData | Qt.ImhNoPredictiveText : Qt.ImhNoAutoUppercase)
            validator: fieldRoot.digits ? portCheck : null
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: 14
            enabled: !dlg.busy
            background: Rectangle {
                radius: 10
                color: Theme.ground
                border.color: input.activeFocus ? Theme.accent : Theme.hairline
            }
            onAccepted: dlg.submit()
        }
    }
    IntValidator { id: portCheck; bottom: 1; top: 65535 }
}
