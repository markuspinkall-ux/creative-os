import QtQuick
import QtQuick.Shapes
import Creative

// Startknopf mit dem Gibeon-„G“ – wie im Entwurf: dunkles Indigo-Quadrat, das farbige G direkt darauf.
// Beim Klick dreht sich das G einmal (wie beim Startbildschirm der Ladering).
Item {
    id: root

    property bool open: false
    // Gibeon (Sprachassistent): Rechtsklick schaltet ihn ein/aus, der Ring zeigt, was er tut
    property string kiZustand: "aus"            // aus · einrichten · laedt · zuhoeren · denkt · spricht
    property real kiPegel: 0                   // Lautstärke am Mikrofon (0…1) – der Ring atmet mit
    signal clicked()
    signal rightClicked()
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


    // ---- Aurora-Ring (Gibeon) --------------------------------------------------------------------
    readonly property bool gibeonAn: kiZustand !== "aus"
    readonly property bool reduziert: false

    // Hört zu: violetter Ring, atmet langsam und folgt der Stimme
    Rectangle {
        id: hoerRing
        anchors.centerIn: parent
        visible: root.kiZustand === "zuhoeren" || root.kiZustand === "laedt"
        width: root.disc + 8 + root.kiPegel * 6
        height: width
        radius: 13 + root.kiPegel * 2
        color: "transparent"
        border.width: 2.5
        border.color: "#a78bfa"
        Behavior on width { NumberAnimation { duration: 90 } }
        SequentialAnimation on opacity {
            running: hoerRing.visible && !root.reduziert
            loops: Animation.Infinite
            NumberAnimation { to: 0.45; duration: 1200; easing.type: Easing.InOutSine }
            NumberAnimation { to: 1.0; duration: 1200; easing.type: Easing.InOutSine }
        }
    }

    // Denkt nach / richtet sich ein: Aurora-Farben laufen im Kreis
    Shape {
        id: denkRing
        anchors.centerIn: parent
        visible: root.kiZustand === "denkt" || root.kiZustand === "einrichten"
        width: root.disc + 12
        height: width
        layer.enabled: true
        layer.samples: 4
        ShapePath {
            strokeWidth: 0
            strokeColor: "transparent"
            fillRule: ShapePath.OddEvenFill
            fillGradient: ConicalGradient {
                centerX: denkRing.width / 2; centerY: denkRing.height / 2
                angle: 0
                GradientStop { position: 0.0; color: "#5b67f0" }
                GradientStop { position: 0.35; color: "#8b5cf6" }
                GradientStop { position: 0.6; color: "#ffb199" }
                GradientStop { position: 0.85; color: Qt.rgba(1, 0.69, 0.6, 0) }
                GradientStop { position: 1.0; color: "#5b67f0" }
            }
            PathAngleArc { centerX: denkRing.width / 2; centerY: denkRing.height / 2; radiusX: denkRing.width / 2; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
            PathMove { x: denkRing.width / 2 + denkRing.width / 2 - 3.5; y: denkRing.height / 2 }
            PathAngleArc { centerX: denkRing.width / 2; centerY: denkRing.height / 2; radiusX: denkRing.width / 2 - 3.5; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
        }
        NumberAnimation on rotation {
            running: denkRing.visible && !root.reduziert
            from: 0; to: 360; duration: 1400
            loops: Animation.Infinite
        }
    }

    // Spricht: fester Ring + Wellen, die nach außen wandern
    Rectangle {
        anchors.centerIn: parent
        visible: root.kiZustand === "spricht"
        width: root.disc + 8; height: width; radius: 13
        color: "transparent"
        border.width: 3
        border.color: "#8b5cf6"
    }
    Repeater {
        model: root.kiZustand === "spricht" && !root.reduziert ? 3 : 0
        delegate: Rectangle {
            id: welle
            required property int index
            anchors.centerIn: parent
            width: root.disc + 8; height: width; radius: 13
            color: "transparent"
            border.width: 2
            border.color: "#8b5cf6"
            opacity: 0
            SequentialAnimation {
                running: true
                loops: Animation.Infinite
                PauseAnimation { duration: welle.index * 600 }
                ParallelAnimation {
                    NumberAnimation { target: welle; property: "scale"; from: 1; to: 1.7; duration: 1800; easing.type: Easing.OutCubic }
                    NumberAnimation { target: welle; property: "opacity"; from: 0.75; to: 0; duration: 1800 }
                }
            }
        }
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
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: function(m) {
            if (m.button === Qt.RightButton) root.rightClicked()
            else { root.fly(); root.clicked() }
        }
    }

    Accessible.role: Accessible.Button
    Accessible.name: I18n.tr("Startmenü") + (root.kiZustandAn ? " – " + I18n.tr("Gibeon ist an") : "")
    Accessible.description: I18n.tr("Rechtsklick: Sprachassistent Gibeon an oder aus")
    Accessible.onPressAction: root.clicked()
}
