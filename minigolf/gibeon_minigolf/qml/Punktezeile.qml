import QtQuick
import Creative

// Eine Zeile der Punktekarte: Bahn · Par · Spieler 1 · Spieler 2
Rectangle {
    id: z
    property string bahn: ""
    property string par: ""
    property string a: ""
    property string b: ""
    property bool kopf: false
    property bool summe: false
    property bool aktiv: false
    property bool gutA: false
    property bool gutB: false
    property bool zwei: true
    width: parent ? parent.width : 260
    height: summe ? 36 : 30
    radius: 8
    color: aktiv ? "#eceef8" : "transparent"
    Rectangle { visible: !z.kopf; width: parent.width; height: z.summe ? 2 : 1; color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, z.summe ? 0.12 : 0.07) }
    Row {
        anchors.fill: parent; anchors.leftMargin: 6; anchors.rightMargin: 2
        Text {
            width: parent.width * (z.zwei ? 0.4 : 0.5); anchors.verticalCenter: parent.verticalCenter
            text: z.bahn; color: z.aktiv ? "#4f5be3" : (z.kopf ? "#5a5f78" : "#1b1f3a")
            font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: z.summe || z.aktiv; font.weight: z.kopf ? Font.DemiBold : Font.Normal
        }
        Repeater {
            model: z.zwei ? [[z.par, false], [z.a, z.gutA], [z.b, z.gutB]] : [[z.par, false], [z.a, z.gutA]]
            Text {
                width: parent.width * (z.zwei ? 0.2 : 0.25); anchors.verticalCenter: parent.verticalCenter; horizontalAlignment: Text.AlignHCenter
                text: modelData[0]; elide: Text.ElideRight
                color: modelData && modelData[1] ? "#1c7a52" : (z.kopf ? "#5a5f78" : "#1b1f3a")
                font.family: Theme.fontFamily; font.pixelSize: z.summe ? 15 : 13
                font.bold: !!(z.summe || (modelData && modelData[1])); font.weight: z.kopf ? Font.DemiBold : Font.Normal
            }
        }
    }
}
