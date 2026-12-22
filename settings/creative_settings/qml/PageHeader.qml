import QtQuick
import Creative

Item {
    id: head
    property string title
    property string subtitle
    default property alias actions: actionRow.data

    width: parent ? parent.width : 800
    // Untertitel bricht um, statt unter die Knöpfe rechts zu laufen
    height: Math.max(60, kopf.implicitHeight + 8)

    Column {
        id: kopf
        anchors.verticalCenter: parent.verticalCenter
        width: head.width - (actionRow.width > 0 ? actionRow.width + 24 : 0)
        spacing: 3
        Text { text: head.title; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 28; font.bold: true }
        Text {
            visible: head.subtitle.length > 0
            width: parent.width
            wrapMode: Text.WordWrap
            text: head.subtitle
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 13
        }
    }
    Row {
        id: actionRow
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
    }
}
