import QtQuick
import Creative

// Abschnitt einer Einstellungsseite mit Überschrift.
Rectangle {
    id: card
    property string title
    property string subtitle
    default property alias content: inner.data

    width: parent ? parent.width : 600
    implicitHeight: inner.y + inner.implicitHeight + 18
    radius: 16
    color: Theme.tint(0.03)

    Column {
        id: kopf
        x: 18
        y: 16
        width: card.width - 36
        spacing: 2
        visible: card.title.length > 0
        Text { text: card.title; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
        Text {
            visible: card.subtitle.length > 0
            width: parent.width
            wrapMode: Text.WordWrap
            text: card.subtitle
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }
    }
    Column {
        id: inner
        x: 18
        // unter dem (ggf. umbrochenen) Untertitel
        y: card.title.length ? kopf.y + kopf.implicitHeight + (card.subtitle.length ? 8 : 10) : 18
        width: card.width - 36
        spacing: 0
    }
}
