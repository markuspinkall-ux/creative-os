import QtQuick
import QtQuick.Window
import Creative

// Vorschau für „Let it snow“ und den lebendigen Hintergrund (tools/schnee-vorschau.py)
Window {
    id: win
    width: 1920; height: 1080
    visible: true
    color: "#f3eefc"
    property bool snowing: false
    property real level: 0
    property var mood: ({ oben: "#ffffff", unten: "#ffffff", staerke: 0, wetter: "#ffffff", wetterStaerke: 0 })

    Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("../shell/creative_shell/qml/Creative/wallpapers-light/szenen/aurora/bild.svg")
        sourceSize: Qt.size(width, height)
    }
    // Lebendiger Hintergrund: Farbschicht nach Tageszeit und Wetter
    Rectangle {
        anchors.fill: parent
        opacity: win.mood.staerke
        gradient: Gradient {
            GradientStop { position: 0; color: win.mood.oben }
            GradientStop { position: 1; color: win.mood.unten }
        }
    }
    Rectangle { anchors.fill: parent; color: win.mood.wetter; opacity: win.mood.wetterStaerke }

    Schneefall {
        id: snow
        anchors.fill: parent
        snowing: win.snowing
        level: win.level
        groundY: win.height - 52
    }

    // nachgebaute Taskleiste (wie im Aurora-Design)
    Rectangle {
        id: bar
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 52
        color: Qt.rgba(1, 1, 1, 0.78)
        Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top } height: 1; color: Qt.rgba(1, 1, 1, 0.9) }
        // Frost an der Oberkante
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: 6 * win.level
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.95) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
        Image {
            x: 18; anchors.verticalCenter: parent.verticalCenter
            width: 30; height: 30
            source: Qt.resolvedUrl("../shell/creative_shell/qml/Creative/gibeon-g.svg")
            sourceSize: Qt.size(60, 60)
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
            spacing: 18
            SchneeKnopf { anchors.verticalCenter: parent.verticalCenter; snowing: win.snowing }
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Mo, 21. Dez  •  21:04"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; radius: 15; color: "#6d5df0"
                Text { anchors.centerIn: parent; text: "M"; color: "white"; font.bold: true } }
        }
    }
}
