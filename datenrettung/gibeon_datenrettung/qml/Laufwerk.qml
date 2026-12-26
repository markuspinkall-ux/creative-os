import QtQuick
import Creative

// Eine Karte in der Laufwerksliste (Speicherkarte, USB-Stick oder gespeicherte Kopie)
Rectangle {
    id: l
    property string titel: ""
    property string info: ""
    property string zustand: ""
    property bool gut: false
    property bool an: false
    property bool datei: false
    signal gewaehlt()

    height: 84; radius: 20
    color: "white"
    border.color: an ? "#4f5be3" : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
    border.width: an ? 2 : 1
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: titel
    Accessible.checked: an
    Keys.onSpacePressed: l.gewaehlt()
    Keys.onReturnPressed: l.gewaehlt()

    Rectangle {
        id: symbol
        x: 18; anchors.verticalCenter: parent.verticalCenter
        width: 52; height: 52; radius: 15
        color: l.an ? "#232836" : "#eceef8"
        Canvas {
            anchors.centerIn: parent; width: 26; height: 26
            property bool an: l.an
            onAnChanged: requestPaint()
            onPaint: {
                var c = getContext("2d"); c.reset()
                c.strokeStyle = l.an ? "#dce6ff" : "#5a5f78"; c.lineWidth = 2; c.lineJoin = "round"; c.lineCap = "round"
                c.beginPath()
                if (l.datei) { c.moveTo(7, 3); c.lineTo(16, 3); c.lineTo(21, 8); c.lineTo(21, 23); c.lineTo(7, 23); c.closePath(); c.moveTo(16, 3); c.lineTo(16, 8); c.lineTo(21, 8) }
                else { c.moveTo(8, 3); c.lineTo(17, 3); c.lineTo(21, 7); c.lineTo(21, 23); c.lineTo(8, 23); c.closePath(); c.moveTo(11, 3); c.lineTo(11, 7); c.moveTo(14, 3); c.lineTo(14, 7) }
                c.stroke()
            }
        }
    }
    Column {
        anchors.left: symbol.right; anchors.leftMargin: 16; anchors.right: marke.left; anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter; spacing: 4
        Text { width: parent.width; elide: Text.ElideRight; text: l.titel; color: "#1b1f3a"; font.family: Theme.fontFamily; font.pixelSize: 17; font.bold: true }
        Text { width: parent.width; elide: Text.ElideRight; text: l.info; color: "#5a5f78"; font.family: Theme.fontFamily; font.pixelSize: 13 }
    }
    Rectangle {
        id: marke
        anchors.right: parent.right; anchors.rightMargin: 20; anchors.verticalCenter: parent.verticalCenter
        height: 26; radius: 13; width: mt.implicitWidth + 24
        color: l.datei ? "#eceef8" : l.gut ? "#e3f5ee" : "#fdecec"
        Text { id: mt; anchors.centerIn: parent; text: l.zustand; color: l.datei ? "#4f5be3" : l.gut ? "#1f6f56" : "#a32d2d"; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: l.gewaehlt() }
    Rectangle { visible: l.activeFocus; anchors.fill: parent; anchors.margins: -4; radius: 24; color: "transparent"; border.color: "#4f5be3"; border.width: 2 }
}
