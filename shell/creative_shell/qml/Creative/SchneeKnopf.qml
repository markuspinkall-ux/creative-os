import QtQuick

// „Let it snow“ in der Taskleiste (nur Dezember und Januar): kleines Etikett mit Schneeflocke.
// Schneit es gerade, ist es hinterlegt und die Flocke dreht sich langsam.
Item {
    id: knopf
    property bool snowing: false
    property bool kompakt: false     // schmale Taskleiste: nur die Flocke
    signal clicked()

    width: kompakt ? 32 : row.implicitWidth + 22
    height: 30

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: knopf.snowing ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)
                             : (mouse.containsMouse ? Theme.hover : "transparent")
        border.color: knopf.snowing ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.45) : Theme.tint(0.14)
        border.width: 1
        Behavior on color { ColorAnimation { duration: 250 } }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Text {
            id: flake
            anchors.verticalCenter: parent.verticalCenter
            text: "❄"
            color: knopf.snowing ? Theme.accent : "#6d86c9"
            font.pixelSize: 14
            RotationAnimation on rotation {
                running: knopf.snowing
                from: 0; to: 360; duration: 6000; loops: Animation.Infinite
            }
        }
        Text {
            visible: !knopf.kompakt
            anchors.verticalCenter: parent.verticalCenter
            text: "Let it snow"
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 12
            font.bold: knopf.snowing
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: knopf.clicked()
    }
    Accessible.role: Accessible.Button
    Accessible.name: knopf.snowing ? I18n.tr("Schneefall beenden") : "Let it snow"
    Accessible.onPressAction: knopf.clicked()
}
