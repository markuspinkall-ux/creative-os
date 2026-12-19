import QtQuick
import Creative

// Startknopf mit dem Gibeon-„G“ – wie im Entwurf: dunkles Indigo-Quadrat, das farbige G direkt darauf.
// Beim Klick dreht sich das G einmal (wie beim Startbildschirm der Ladering).
Item {
    id: root

    property bool open: false
    signal clicked()
    function fly() { spin.restart() }
    readonly property int disc: 34

    implicitWidth: 40
    implicitHeight: 40

    // weiches Leuchten, stärker solange das Startmenü offen ist
    Rectangle {
        anchors.centerIn: parent
        width: root.disc + 8
        height: width
        radius: 13
        color: Qt.rgba(0.48, 0.38, 0.96, root.open ? 0.28 : (mouse.containsMouse ? 0.18 : 0))
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    Rectangle {
        id: tile
        anchors.centerIn: parent
        width: root.disc
        height: root.disc
        radius: 10
        scale: mouse.pressed ? 0.94 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        gradient: Gradient {
            GradientStop { position: 0; color: mouse.containsMouse ? "#2a3290" : "#1d2266" }
            GradientStop { position: 1; color: mouse.containsMouse ? "#3a2fa8" : "#2b2388" }
        }
        border.color: Qt.rgba(1, 1, 1, 0.22)
        border.width: 1

        // weicher Lichtschein hinter dem G
        Rectangle {
            anchors.centerIn: parent
            width: 26; height: 26; radius: 13
            color: "#8f9bff"
            opacity: 0.22
        }
        Image {
            id: g
            anchors.centerIn: parent
            width: 26; height: 26
            sourceSize: Qt.size(64, 64)
            source: "gibeon-g.svg"
            smooth: true
        }
    }

    RotationAnimation {
        id: spin
        target: g
        from: 0; to: 360
        duration: 520
        easing.type: Easing.OutCubic
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: { root.fly(); root.clicked() }
    }

    Accessible.role: Accessible.Button
    Accessible.name: I18n.tr("Startmenü")
    Accessible.onPressAction: root.clicked()
}
