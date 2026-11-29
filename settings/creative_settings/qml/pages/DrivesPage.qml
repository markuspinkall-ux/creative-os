import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root
    property var setupDisk: null       // Platte, die gerade eingerichtet werden soll
    property string setupFs: "ext4"
    property var renamePart: null

    PageHeader {
        title: I18n.tr("Laufwerke")
        subtitle: I18n.tr("Festplatten, SSDs, M2 und USB – Zustand, einrichten, umbenennen, auswerfen")
        CButton { text: I18n.tr("Aktualisieren"); onClicked: drives.refresh() }
    }

    Message { text: drives.message; warning: drives.message.indexOf("nicht") >= 0 || drives.message.indexOf("benutzt") >= 0 }

    Repeater {
        model: drives.disks
        delegate: Card {
            id: dcard
            readonly property var d: modelData
            title: d.kind + " · " + d.size
            subtitle: (d.model ? d.model + " · " : "") + (d.system ? I18n.tr("Hier läuft Gibeon OS – geschützt") : (d.removable ? I18n.tr("Wechseldatenträger") : d.device))

            // Zustand
            SettingRow {
                visible: !d.removable
                label: I18n.tr("Zustand")
                hint: d.health === "unknown" ? I18n.tr("Diese Platte meldet keinen Zustand (z. B. in einer VM).") : ""
                last: d.system || (d.empty && false)
                Row {
                    spacing: 8
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 10; height: 10; radius: 5
                        color: d.health === "ok" ? Theme.ok : (d.health === "warn" ? Theme.flame : (d.health === "bad" ? "#e5484d" : Theme.textMuted))
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: d.healthText || I18n.tr("Keine Angabe")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.bold: d.health === "bad" || d.health === "warn"
                    }
                }
            }

            // Leere Platte → einrichten
            SettingRow {
                visible: d.empty && !d.system
                label: I18n.tr("Noch nicht eingerichtet")
                hint: I18n.tr("Neue Platte? Mit einem Klick einrichten – danach erscheint sie in „Dateien › Dieser PC“.")
                last: true
                CButton { text: I18n.tr("Einrichten …"); primary: true; enabled: !drives.busy; onClicked: { root.setupDisk = d; nameField.text = d.kind === "M2" ? "M2" : (d.kind === "SSD" ? "SSD" : (d.removable ? "USB" : I18n.tr("Daten"))); confirm.checked = false; root.setupFs = d.removable ? "exfat" : "ext4"; setupDialog.open() } }
            }

            // Partitionen
            Repeater {
                model: d.parts
                delegate: Column {
                    width: parent.width
                    SettingRow {
                        label: (modelData.label || I18n.tr("Ohne Namen")) + "  ·  " + modelData.fstype
                        hint: modelData.mount ? modelData.usage + "  ·  " + modelData.mount : I18n.tr("Nicht verbunden")
                        Row {
                            spacing: 8
                            CButton { visible: modelData.mount !== ""; text: I18n.tr("Öffnen"); onClicked: drives.openFolder(modelData.mount) }
                            CButton {
                                visible: !modelData.automount
                                text: modelData.mount !== "" ? I18n.tr("Trennen") : I18n.tr("Verbinden")
                                enabled: !drives.busy
                                onClicked: modelData.mount !== "" ? drives.unmount(modelData.device) : drives.mount(modelData.device)
                            }
                            CButton {
                                text: I18n.tr("Umbenennen …")
                                enabled: !drives.busy
                                onClicked: { root.renamePart = modelData; renameField.text = modelData.label || ""; renameDialog.open() }
                            }
                        }
                    }
                    SettingRow {
                        visible: !dcard.d.removable
                        label: I18n.tr("Beim Start verbinden")
                        hint: I18n.tr("Fester Ort schon vor der Anmeldung – gut für Spiele-Bibliotheken")
                        CSwitch {
                            checked: modelData.automount
                            enabled: !drives.busy
                            label: I18n.tr("Beim Start verbinden")
                            onToggled: (v) => drives.setAutomount(modelData.device, v)
                        }
                    }
                }
            }

            // Bereits eingerichtete Platte trotzdem neu einrichten (formatieren)
            SettingRow {
                visible: !d.system && !d.empty
                label: d.removable ? I18n.tr("Formatieren") : I18n.tr("Neu einrichten")
                hint: I18n.tr("Löscht alles auf ") + (d.removable ? I18n.tr("diesem Laufwerk") : I18n.tr("dieser Platte")) + I18n.tr(" und richtet es neu ein.")
                last: !d.removable
                CButton { text: d.removable ? I18n.tr("Formatieren …") : I18n.tr("Neu einrichten …"); enabled: !drives.busy; onClicked: { root.setupDisk = d; nameField.text = (d.parts[0] && d.parts[0].label) || (d.removable ? "USB" : I18n.tr("Daten")); confirm.checked = false; root.setupFs = d.removable ? "exfat" : "ext4"; setupDialog.open() } }
            }

            // USB-Sticks und externe Platten sicher entfernen
            SettingRow {
                visible: d.removable && !d.system
                label: I18n.tr("Sicher entfernen")
                hint: I18n.tr("Trennt das Laufwerk und schaltet es ab – danach kann es abgezogen werden.")
                last: true
                CButton { text: I18n.tr("Auswerfen"); primary: true; enabled: !drives.busy; onClicked: drives.eject(d.device) }
            }
        }
    }

    // ---- Rückfrage beim Einrichten -------------------------------------------------------
    Popup {
        id: setupDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 460
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }

        contentItem: Column {
            spacing: 14
            Text {
                text: root.setupDisk ? root.setupDisk.kind + " · " + root.setupDisk.size + I18n.tr(" einrichten") : ""
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true
            }
            Rectangle {
                width: parent.width
                height: warnText.implicitHeight + 20
                radius: 10
                color: Qt.rgba(0.9, 0.28, 0.3, 0.14)
                Text {
                    id: warnText
                    x: 12; width: parent.width - 24
                    anchors.verticalCenter: parent.verticalCenter
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Achtung: Alles, was auf dieser Platte") + (root.setupDisk && root.setupDisk.model ? " (" + root.setupDisk.model + ")" : "") + I18n.tr(" liegt, wird gelöscht.")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
                }
            }
            Text { text: I18n.tr("Name"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
            TextField {
                GibeonT.ContextMenu.menu: CTextMenu {}
                id: nameField
                width: parent.width
                height: 38
                maximumLength: 16
                leftPadding: 12
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                background: Rectangle { radius: 10; color: Theme.ground; border.color: nameField.activeFocus ? Theme.accent : Theme.hairline }
            }
            Text { text: I18n.tr("Format"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
            Column {
                width: parent.width
                spacing: 6
                Repeater {
                    model: [
                        { k: "ext4", t: I18n.tr("Nur Gibeon OS (ext4)"), h: I18n.tr("Am schnellsten – ideal für Spiele und interne Platten") },
                        { k: "exfat", t: I18n.tr("Überall lesbar (exFAT)"), h: I18n.tr("Windows, Mac, Fernseher – ideal für USB-Sticks") },
                        { k: "ntfs", t: I18n.tr("Windows (NTFS)"), h: I18n.tr("Für Platten, die oft an Windows-PCs hängen") }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool cur: root.setupFs === modelData.k
                        width: parent.width
                        height: 48
                        radius: 10
                        color: cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18) : (fsMouse.containsMouse ? Theme.tint(0.07) : Theme.tint(0.04))
                        border.color: cur ? Theme.accent : "transparent"
                        Column {
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            Text { text: modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: parent.parent.cur }
                            Text { text: modelData.h; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                        }
                        MouseArea { id: fsMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.setupFs = modelData.k }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.t
                    }
                }
            }
            Row {
                spacing: 10
                CSwitch { id: confirm; checked: false; label: I18n.tr("Löschen bestätigen"); onToggled: (v) => checked = v }
                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Ja, alle Daten darauf dürfen gelöscht werden"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
            }
            Row {
                anchors.right: parent.right
                spacing: 8
                CButton { text: I18n.tr("Abbrechen"); onClicked: setupDialog.close() }
                CButton {
                    text: I18n.tr("Einrichten")
                    primary: true
                    enabled: confirm.checked && nameField.text.trim().length > 0
                    onClicked: { setupDialog.close(); drives.setup(root.setupDisk.device, nameField.text, root.setupFs) }
                }
            }
        }
    }

    // ---- Umbenennen -------------------------------------------------------------------------
    Popup {
        id: renameDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 400
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        contentItem: Column {
            spacing: 14
            Text { text: I18n.tr("Laufwerk umbenennen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Die Daten darauf bleiben erhalten.")
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
            }
            TextField {
                GibeonT.ContextMenu.menu: CTextMenu {}
                id: renameField
                width: parent.width
                height: 38
                maximumLength: 16
                leftPadding: 12
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                background: Rectangle { radius: 10; color: Theme.ground; border.color: renameField.activeFocus ? Theme.accent : Theme.hairline }
                onAccepted: if (text.trim().length) { renameDialog.close(); drives.rename(root.renamePart.device, text) }
            }
            Row {
                anchors.right: parent.right
                spacing: 8
                CButton { text: I18n.tr("Abbrechen"); onClicked: renameDialog.close() }
                CButton {
                    text: I18n.tr("Umbenennen")
                    primary: true
                    enabled: renameField.text.trim().length > 0
                    onClicked: { renameDialog.close(); drives.rename(root.renamePart.device, renameField.text) }
                }
            }
        }
    }

    Component.onCompleted: drives.refresh()
}
