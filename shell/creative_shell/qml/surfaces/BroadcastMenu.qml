import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Broadcast direkt am Tray (wie Lautstärke und Bluetooth): Mikrofon rauschfrei und Kamera-Effekt
// schalten. Alles Weitere (Vorschau, eigenes Bild, Mikrofonwahl) gibt es in der App –
// „Als Fenster öffnen“.
Item {
    id: root
    readonly property string place: Window.window ? Window.window.placement : ""
    readonly property bool atTop: place === "topleft" || place === "topright"
    property string screenName
    focus: true
    Keys.onEscapePressed: shell.closePopups()
    function opened() { root.forceActiveFocus() }
    MouseArea { anchors.fill: parent; onClicked: shell.closePopups() }

    Rectangle {
        anchors.left: root.place === "topleft" ? parent.left : undefined
        anchors.leftMargin: 10
        anchors.right: root.place === "topleft" ? undefined : parent.right
        anchors.rightMargin: root.place === "topright" ? 10 : 24
        anchors.top: root.atTop ? parent.top : undefined
        anchors.topMargin: 6
        anchors.bottom: root.atTop ? undefined : parent.bottom
        anchors.bottomMargin: 10
        width: 360; height: Math.min(parent.height - 10, content.implicitHeight + 36)
        radius: Theme.radiusMenu; color: Theme.surface; border.color: Theme.hairline
        MouseArea { anchors.fill: parent }

        Flickable {
            id: flick
            anchors.fill: parent; anchors.margins: 18
            contentHeight: content.implicitHeight; clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: content
                width: flick.width; spacing: 12

                Row {
                    spacing: 10
                    SvgIcon { name: "broadcast"; size: 20; anchors.verticalCenter: parent.verticalCenter }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "Broadcast"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Rauschfreies Mikrofon und virtueller Hintergrund für Discord, Zoom und Co.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }

                // ---- Mikrofon ----
                Rectangle {
                    width: parent.width; height: micCol.implicitHeight + 24; radius: 12; color: Theme.subtle
                    Column {
                        id: micCol
                        x: 12; y: 12; width: parent.width - 24; spacing: 8
                        Item {
                            width: parent.width; height: 28
                            Row {
                                spacing: 8; anchors.verticalCenter: parent.verticalCenter
                                SvgIcon { name: "mic"; size: 16; anchors.verticalCenter: parent.verticalCenter }
                                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Mikrofon rauschfrei"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                            }
                            CSwitch {
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                label: I18n.tr("Mikrofon rauschfrei"); checked: broadcast.voice
                                onToggled: (v) => broadcast.setVoice(v)
                            }
                        }
                        Row {
                            width: parent.width; spacing: 10
                            visible: broadcast.voice
                            CSlider {
                                id: strength
                                width: parent.width - 50
                                anchors.verticalCenter: parent.verticalCenter
                                from: 0; to: 100; stepSize: 5
                                value: broadcast.strength
                                onPressedChanged: if (!pressed) broadcast.setStrength(Math.round(value))
                                Accessible.name: I18n.tr("Stärke der Rauschentfernung")
                            }
                            Text { anchors.verticalCenter: parent.verticalCenter; text: Math.round(strength.value) + " %"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
                        }
                        Text {
                            width: parent.width; wrapMode: Text.WordWrap
                            text: broadcast.voice ? I18n.tr("In Discord, Zoom & Co. „Gibeon Mikrofon (rauschfrei)“ wählen.")
                                                  : I18n.tr("Filtert Tastatur, Lüfter und Hall aus deiner Stimme.")
                            color: broadcast.voice ? Theme.accent : Theme.textMuted
                            font.family: Theme.fontFamily; font.pixelSize: 11
                        }
                    }
                }

                // ---- Kamera ----
                Rectangle {
                    width: parent.width; height: camCol.implicitHeight + 24; radius: 12; color: Theme.subtle
                    Column {
                        id: camCol
                        x: 12; y: 12; width: parent.width - 24; spacing: 8
                        Item {
                            width: parent.width; height: 28
                            Row {
                                spacing: 8; anchors.verticalCenter: parent.verticalCenter
                                SvgIcon { name: "video"; size: 16; anchors.verticalCenter: parent.verticalCenter }
                                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Kamera-Effekt"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                            }
                            CSwitch {
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                label: I18n.tr("Kamera-Effekt"); checked: broadcast.camera
                                onToggled: (v) => broadcast.setCamera(v)
                            }
                        }
                        Flow {
                            width: parent.width; spacing: 6
                            visible: broadcast.camera
                            Repeater {
                                model: [
                                    { k: "blur", t: I18n.tr("Unscharf") },
                                    { k: "replace", t: I18n.tr("Eigenes Bild") },
                                    { k: "green", t: I18n.tr("Greenscreen") },
                                    { k: "none", t: I18n.tr("Aus") }
                                ]
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool cur: broadcast.effect === modelData.k
                                    width: chip.implicitWidth + 24; height: 30; radius: 15
                                    color: cur ? Theme.accent : (cm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                                    Text { id: chip; anchors.centerIn: parent; text: modelData.t; color: parent.cur ? Theme.accentText : Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                                    MouseArea {
                                        id: cm
                                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        // Ohne gewähltes Bild: in der App eins aussuchen
                                        onClicked: {
                                            if (modelData.k === "replace" && !broadcast.hasBackground) { shell.closePopups(); broadcast.open() }
                                            else broadcast.setEffect(modelData.k)
                                        }
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: I18n.tr("Hintergrund: ") + modelData.t
                                }
                            }
                        }
                        Text {
                            width: parent.width; wrapMode: Text.WordWrap
                            text: !broadcast.camera ? I18n.tr("Virtueller Hintergrund für deine Webcam.")
                                  : broadcast.cameraInUse ? I18n.tr("Ein Programm benutzt gerade die Gibeon Kamera.")
                                  : I18n.tr("In Discord, Zoom & Co. die Kamera „Gibeon Kamera“ wählen.")
                            color: broadcast.camera ? (broadcast.cameraInUse ? Theme.ok : Theme.accent) : Theme.textMuted
                            font.family: Theme.fontFamily; font.pixelSize: 11
                        }
                    }
                }

                CButton {
                    text: I18n.tr("Als Fenster öffnen")
                    onClicked: {
                        shell.closePopups()
                        if (!tasks.focusApp("creative-broadcast.desktop")) broadcast.open()
                    }
                }
            }
        }
    }
}
