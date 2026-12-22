import QtQuick
import QtQuick.Controls.Basic
import Creative

Popup {
    id: dlg
    property var info: ({})
    // Rechte als Bitmaske (rwx für Besitzer, Gruppe, Alle); -1 = nicht verfügbar
    property int mode: -1
    property int originalMode: -1
    onInfoChanged: {
        const m = info.mode === undefined ? -1 : info.mode
        if (m !== originalMode || info.path !== shownPath) { mode = m; originalMode = m; shownPath = info.path || "" }
    }
    property string shownPath: ""

    anchors.centerIn: Overlay.overlay
    width: 460
    modal: true
    focus: true
    padding: 22
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.45) }
    background: Rectangle { radius: 16; color: Theme.raised; border.color: Theme.hairline }

    contentItem: Column {
        spacing: 18
        Row {
            spacing: 14
            FileGlyph {
                size: 44
                isDir: !!dlg.info.isDir
                tint: dlg.info.tint || Theme.accent
                ext: dlg.info.ext || ""
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                width: 300
                anchors.verticalCenter: parent.verticalCenter
                text: dlg.info.name || ""
                elide: Text.ElideMiddle
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 17
                font.bold: true
            }
        }
        Column {
            spacing: 10
            width: parent.width
            Repeater {
                model: [
                    [I18n.tr("Art"), dlg.info.type], [I18n.tr("Ort"), dlg.info.location],
                    [I18n.tr("Größe"), dlg.info.size], [I18n.tr("Geändert"), dlg.info.changed],
                    [I18n.tr("Besitzer"), dlg.info.owner]
                ].filter(r => r[1])
                delegate: Row {
                    spacing: 14
                    Text { width: 80; text: modelData[0]; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13 }
                    Text {
                        width: 290
                        text: modelData[1]
                        wrapMode: Text.WrapAnywhere
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                }
            }
        }
        // Rechte ließen sich nicht abfragen (z. B. Gibeon Server noch ohne diese Funktion)
        Text {
            visible: dlg.mode < 0 && !!dlg.info.modeHint
            width: parent.width
            wrapMode: Text.WordWrap
            text: I18n.tr("Rechte: ") + (dlg.info.modeHint || "")
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }
        // Rechte wie bei „chmod“ – mit Häkchen statt Zahlen
        Column {
            visible: dlg.mode >= 0
            width: parent.width
            spacing: 8
            Row {
                width: parent.width
                Text {
                    width: parent.width - octal.width
                    text: I18n.tr("Rechte")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    font.bold: true
                }
                Text {
                    id: octal
                    text: dlg.mode >= 0 ? ("00" + dlg.mode.toString(8)).slice(-3) : ""
                    color: Theme.textMuted
                    font.family: "monospace"
                    font.pixelSize: 12
                }
            }
            Row {
                spacing: 0
                Item { width: 94; height: 18 }
                Repeater {
                    model: [I18n.tr("Lesen"), I18n.tr("Schreiben"), dlg.info.isDir ? I18n.tr("Öffnen") : I18n.tr("Ausführen")]
                    delegate: Text {
                        width: 112
                        text: modelData
                        horizontalAlignment: Text.AlignHCenter
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
            }
            Repeater {
                model: [[I18n.tr("Besitzer"), 6], [I18n.tr("Gruppe"), 3], [I18n.tr("Alle"), 0]]
                delegate: Row {
                    readonly property int shift: modelData[1]
                    spacing: 0
                    Text {
                        width: 94
                        height: 30
                        verticalAlignment: Text.AlignVCenter
                        text: modelData[0]
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                    Repeater {
                        model: [4, 2, 1]
                        delegate: Item {
                            id: cell
                            readonly property int bit: modelData << parent.shift
                            readonly property bool on: dlg.mode >= 0 && (dlg.mode & bit) !== 0
                            width: 112
                            height: 30
                            Rectangle {
                                anchors.centerIn: parent
                                width: 22; height: 22; radius: 6
                                color: cell.on ? Theme.accent : (cm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.05))
                                border.color: cell.on ? Theme.accent : Theme.hairline
                                Text { anchors.centerIn: parent; visible: cell.on; text: "✓"; color: Theme.accentText; font.pixelSize: 14; font.bold: true }
                            }
                            MouseArea {
                                id: cm
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: dlg.mode = dlg.mode ^ cell.bit
                            }
                            Accessible.role: Accessible.CheckBox
                            Accessible.checked: cell.on
                        }
                    }
                }
            }
        }
        Row {
            anchors.right: parent.right
            spacing: 10
            CButton {
                visible: dlg.mode >= 0 && dlg.mode !== dlg.originalMode
                text: I18n.tr("Rechte übernehmen")
                onClicked: if (fm.setPermissions(dlg.info.path, dlg.mode)) dlg.originalMode = dlg.mode
            }
            CButton { text: I18n.tr("Schließen"); primary: true; onClicked: dlg.close() }
        }
    }
}
