import QtQuick

// Eintrag einer Seitenleiste als kleine Karte (Systemsteuerung, Dateien):
// ruhend halbtransparent, unter der Maus heller, ausgewählt weiß und leicht angehoben.
// Nur das Aussehen – Inhalt und Maus legt der Nutzer selbst hinein.
Item {
    id: k
    property bool current: false
    property bool hovered: false
    property bool dropActive: false
    default property alias content: flaeche.data

    implicitHeight: 38

    // Schatten der ausgewählten Karte (zwei weiche Lagen, ohne Effekt-Shader)
    Rectangle {
        visible: k.current
        x: 1; y: 3
        width: parent.width - 2; height: parent.height
        radius: 13
        color: Qt.rgba(40 / 255, 45 / 255, 90 / 255, 0.07)
    }
    Rectangle {
        visible: k.current
        x: 0; y: 1.5
        width: parent.width; height: parent.height
        radius: 13
        color: Qt.rgba(40 / 255, 45 / 255, 90 / 255, 0.06)
    }
    Rectangle {
        id: flaeche
        anchors.fill: parent
        radius: 13
        color: k.dropActive ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.2)
             : k.current ? Theme.surface
             : k.hovered ? Qt.rgba(1, 1, 1, 0.82) : Qt.rgba(1, 1, 1, 0.5)
        border.color: k.dropActive ? Theme.accent : (k.current ? Theme.surface : Qt.rgba(1, 1, 1, 0.9))
        Behavior on color { ColorAnimation { duration: 120 } }

        // Punkt in Akzentfarbe vor dem ausgewählten Eintrag
        Rectangle {
            visible: k.current
            x: 9
            anchors.verticalCenter: parent.verticalCenter
            width: 6; height: 6; radius: 3
            color: Theme.accent
        }
    }
}
