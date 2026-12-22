import QtQuick
import Creative

// Rechte Spalte im Dateibrowser: zeigt die ausgewählte Datei groß mit ihren Angaben –
// ohne Auswahl den aktuellen Ordner, bei mehreren die Anzahl.
Einlass {
    id: v
    signal openWith()
    label: I18n.tr("Vorschau")
    implicitHeight: 420  // Höhe kommt von außen (Anker) – kein Rückgriff auf den Inhalt

    readonly property var info: fm.selectedInfo
    readonly property bool eine: info.name !== undefined
    readonly property bool bild: eine && !info.isDir
        && ["JPG", "JPEG", "PNG", "GIF", "WEBP", "BMP", "SVG", "TIF", "TIFF", "AVIF", "ICO", "JXL"].indexOf((info.ext || "").toUpperCase()) >= 0

    Column {
        width: parent.width
        spacing: 12

        // Bildfläche
        Rectangle {
            width: parent.width
            height: 150
            radius: 12
            color: Theme.surface
            border.color: Theme.hairline

            Image {
                id: gross
                anchors.fill: parent
                anchors.margins: 6
                visible: v.bild && status === Image.Ready
                source: v.bild ? "file://" + v.info.path.split("/").map(encodeURIComponent).join("/") : ""
                sourceSize.width: 520
                sourceSize.height: 300
                fillMode: Image.PreserveAspectFit
                asynchronous: true
                smooth: true
            }
            FileGlyph {
                anchors.centerIn: parent
                visible: !gross.visible
                size: 76
                isDir: v.eine ? v.info.isDir : true
                tint: v.eine ? v.info.tint : "#5a6b8c"
                ext: v.eine ? v.info.ext : ""
            }
        }

        Text {
            width: parent.width
            wrapMode: Text.WrapAnywhere
            maximumLineCount: 3
            elide: Text.ElideRight
            text: v.eine ? v.info.name
                 : fm.selectedCount > 1 ? I18n.tr("%1 Elemente ausgewählt").arg(fm.selectedCount)
                 : (fm.crumbs.length ? fm.crumbs[fm.crumbs.length - 1].name : "")
            color: Theme.text
            font.pixelSize: 15
            font.bold: true
        }

        // Angaben als Zeilen
        Column {
            width: parent.width
            visible: v.eine
            Repeater {
                model: v.eine ? [
                    { k: I18n.tr("Typ"), w: v.info.typeName },
                    { k: I18n.tr("Größe"), w: v.info.sizeText },
                    { k: I18n.tr("Geändert"), w: v.info.dateText }
                ].filter(z => z.w) : []
                delegate: Item {
                    width: parent.width
                    height: 30
                    Text { anchors.verticalCenter: parent.verticalCenter; text: modelData.k; color: Theme.textMuted; font.pixelSize: 12 }
                    Text {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width * 0.62
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideRight
                        text: modelData.w
                        color: Theme.text
                        font.pixelSize: 12
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.tint(0.06) }
                }
            }
        }

        Text {
            visible: !v.eine
            width: parent.width
            wrapMode: Text.WordWrap
            text: fm.selectedCount > 1 ? fm.status : I18n.tr("Wähle eine Datei aus – hier siehst du sie dann groß mit Typ, Größe und Datum.")
            color: Theme.textMuted
            font.pixelSize: 12
        }
    }

    Row {
        anchors.bottom: parent.bottom
        width: parent.width
        spacing: 8
        visible: v.eine
        CButton {
            width: v.info.isDir ? parent.width : (parent.width - 8) / 2
            text: inTrash ? I18n.tr("Wiederherstellen") : I18n.tr("Öffnen")
            primary: true
            onClicked: inTrash ? fm.restoreSelection() : fm.openSelection()
        }
        CButton {
            visible: !v.info.isDir && !inTrash
            width: (parent.width - 8) / 2
            text: I18n.tr("Öffnen mit …")
            onClicked: v.openWith()
        }
    }
}
