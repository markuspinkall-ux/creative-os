import QtQuick

// Eingelassene Gruppe: etwas dunkler als die Fläche drumherum, mit feinem Schatten
// an der Oberkante – wirkt wie in die Seite eingedrückt. Optional mit Kapitälchen-Überschrift.
Rectangle {
    id: e
    property string label
    property int pad: 16
    default property alias content: innen.data
    readonly property alias innen: innen

    radius: 16
    color: Theme.tint(0.045)
    border.color: Theme.tint(0.035)
    implicitHeight: innen.y + innen.childrenRect.height + pad

    // Innenschatten oben (zwei Linien, die nach unten ausblenden)
    Rectangle { x: e.radius * 0.7; y: 1; width: e.width - e.radius * 1.4; height: 1; color: Theme.tint(0.07) }
    Rectangle { x: e.radius * 0.5; y: 2; width: e.width - e.radius; height: 2; color: Theme.tint(0.025) }

    Text {
        id: kopf
        visible: e.label.length > 0
        x: e.pad + 2
        y: e.pad - 2
        text: e.label.toUpperCase()
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 11
        font.bold: true
        font.letterSpacing: 1.1
    }
    Item {
        id: innen
        x: e.pad + 2
        y: e.label.length ? kopf.y + kopf.implicitHeight + 10 : e.pad
        width: e.width - 2 * (e.pad + 2)
        height: e.height - y - e.pad
    }
}
