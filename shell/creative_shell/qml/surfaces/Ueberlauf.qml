import QtQuick
import Creative

// Schmale Taskleiste (z. B. Monitor hochkant): „⋯“ öffnet dieses Raster mit den Programmen,
// die nicht mehr in die Leiste passen, und dem Papierkorb. Die Fläche ist so breit wie der
// Bildschirm; die Karte sitzt über dem „⋯“-Knopf.
Item {
    id: root
    property string screenName
    readonly property var daten: shell.ueberlauf
    readonly property var items: daten.items || []

    function opened() { root.forceActiveFocus() }
    focus: true
    Keys.onEscapePressed: shell.closePopups()

    MouseArea { anchors.fill: parent; onClicked: shell.closePopups() }

    Rectangle {
        id: card
        width: Math.min(root.width - 16, raster.columns * 84 + 28)
        height: inhalt.implicitHeight + 28
        x: Math.max(8, Math.min(root.width - width - 8, (root.daten.x || root.width / 2) - width / 2))
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 10
        radius: 16
        color: Theme.raised
        border.color: Theme.hairline
        MouseArea { anchors.fill: parent }

        Column {
            id: inhalt
            x: 14; y: 14
            width: parent.width - 28
            spacing: 10
            Text {
                text: I18n.tr("Weitere Programme")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                font.bold: true
            }
            Grid {
                id: raster
                columns: Math.max(1, Math.min(4, root.items.length + 1))
                spacing: 4
                Repeater {
                    model: root.items
                    delegate: Item {
                        required property var modelData
                        width: 80; height: 76
                        Rectangle {
                            anchors.fill: parent
                            radius: 12
                            color: zelle.hovered ? Theme.hover : "transparent"
                        }
                        TaskButton {
                            id: zelle
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 4
                            icon: modelData.icon || ""
                            themeIcon: modelData.themeIcon || ""
                            label: modelData.title || ""
                            running: !!modelData.running
                            active: !!modelData.active
                            count: modelData.count || 0
                            badge: modelData.badge || 0
                            progress: modelData.hasProgress && tasks.progressMap[modelData.key] ? tasks.progressMap[modelData.key].value : -1
                            onClicked: {
                                shell.closePopups()
                                tasks.activate(root.screenName, modelData.key, modelData.desktopId)
                            }
                            onMiddleClicked: { shell.closePopups(); tasks.launchNew(modelData.desktopId) }
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 6
                            width: parent.width - 6
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.name || modelData.title || ""
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                }
                // Papierkorb: in der schmalen Leiste ist kein Platz für die eigene Kapsel
                Item {
                    width: 80; height: 76
                    Rectangle {
                        anchors.fill: parent
                        radius: 12
                        color: korbMaus.containsMouse ? Theme.hover : "transparent"
                    }
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 4
                        width: 40; height: 40; radius: 20
                        color: Theme.tint(0.08)
                        SvgIcon { anchors.centerIn: parent; name: trash.full ? "trash-full" : "trash"; size: 18 }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 6
                        text: trash.full ? I18n.tr("Papierkorb") + " (" + (trash.count > 999 ? "999+" : trash.count) + ")" : I18n.tr("Papierkorb")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                    }
                    MouseArea {
                        id: korbMaus
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { shell.closePopups(); shell.toggleTrashMenu(root.screenName) }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: I18n.tr("Papierkorb")
                    Accessible.onPressAction: { shell.closePopups(); shell.toggleTrashMenu(root.screenName) }
                }
            }
        }
    }
}
