import QtQuick
import Creative

// Heller Knopf wie in der Kopfleiste der Entwürfe (weiß, feiner Rand, Indigo beim Hauptknopf)
Rectangle {
    id: k
    property string text: ""
    property bool symbol: false       // nur Zahnrad, Text als Bedienhilfe
    property bool haupt: false
    signal clicked()
    height: 40
    width: symbol ? 40 : label.implicitWidth + 28
    radius: 12
    opacity: enabled ? 1 : 0.45
    color: haupt ? (maus.pressed ? "#3f4bd0" : "#4f5be3") : (maus.containsMouse ? "#f4f5fd" : "#ffffff")
    border.color: haupt ? "transparent" : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.12)
    border.width: 1
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Keys.onReturnPressed: k.clicked()
    Keys.onSpacePressed: k.clicked()
    Text {
        id: label
        visible: !k.symbol
        anchors.centerIn: parent
        text: k.text
        color: k.haupt ? "#ffffff" : "#1b1f3a"
        font.family: Theme.fontFamily; font.pixelSize: 14; font.weight: Font.DemiBold
    }
    Image {
        visible: k.symbol
        anchors.centerIn: parent
        width: 18; height: 18; sourceSize: Qt.size(36, 36)
        source: "zahnrad.svg"
    }
    Rectangle {
        visible: k.activeFocus
        anchors.fill: parent; anchors.margins: -3; radius: 15
        color: "transparent"; border.color: "#4f5be3"; border.width: 2
    }
    MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; enabled: k.enabled; onClicked: k.clicked(); cursorShape: Qt.PointingHandCursor }
}
