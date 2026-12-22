import QtQuick
import Creative

// Abschnitt einer Einstellungsseite: eingelassene Gruppe mit Kapitälchen-Überschrift.
Rectangle {
    id: card
    property string title
    property string subtitle
    default property alias content: inner.data

    width: parent ? parent.width : 600
    implicitHeight: inner.y + inner.implicitHeight + 18
    radius: 16
    color: Theme.tint(0.045)
    border.color: Theme.tint(0.035)

    // Innenschatten an der Oberkante – die Gruppe wirkt in die Seite eingelassen
    Rectangle { x: 11; y: 1; width: card.width - 22; height: 1; color: Theme.tint(0.07) }
    Rectangle { x: 8; y: 2; width: card.width - 16; height: 2; color: Theme.tint(0.025) }

    Column {
        id: kopf
        x: 18
        y: 16
        width: card.width - 36
        spacing: 4
        visible: card.title.length > 0
        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            text: card.title.toUpperCase()
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 11
            font.bold: true
            font.letterSpacing: 1.1
        }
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
