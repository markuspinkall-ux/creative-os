import QtQuick
import Creative

// Einheitliches Symbol für Ordner und Dateien (Farbe je Dateiart) – für Schreibtisch und Apps.
Item {
    id: g
    property bool isDir: false
    property color tint: Theme.accent
    property string ext: ""
    property int size: 20
    // Pfad der Datei: bei Bildern zeigt das Symbol eine Miniatur des Bildes
    property string path: ""
    readonly property bool bildDatei: !isDir && path.length > 0
        && ["JPG", "JPEG", "PNG", "GIF", "WEBP", "BMP", "SVG", "TIF", "TIFF", "AVIF", "HEIC", "ICO", "JXL"].indexOf(ext.toUpperCase()) >= 0
    readonly property bool zeigtBild: bildDatei && vorschau.status === Image.Ready

    width: size
    height: size

    // Miniatur: eckig, mit feinem Rahmen; scheitert das Laden, bleibt das farbige Blatt
    Image {
        id: vorschau
        anchors.centerIn: parent
        width: g.size; height: g.size
        source: g.bildDatei ? "file://" + g.path.split("/").map(encodeURIComponent).join("/") : ""
        sourceSize.width: Math.max(32, g.size * 2)
        sourceSize.height: Math.max(32, g.size * 2)
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        cache: true
        smooth: true
        visible: g.zeigtBild
    }
    Rectangle {
        visible: g.zeigtBild && g.size >= 32
        x: vorschau.x + (vorschau.width - vorschau.paintedWidth) / 2 - 1
        y: vorschau.y + (vorschau.height - vorschau.paintedHeight) / 2 - 1
        width: vorschau.paintedWidth + 2
        height: vorschau.paintedHeight + 2
        color: "transparent"
        border.color: Qt.rgba(0, 0, 0, 0.14)
    }

    // Ordner: Reiter + Mappe
    Rectangle {
        visible: g.isDir
        x: 0; y: g.size * 0.12
        width: g.size * 0.46; height: g.size * 0.3
        radius: Math.max(2, g.size * 0.08)
        color: Qt.darker(g.tint, 1.3)
    }
    Rectangle {
        visible: g.isDir
        y: g.size * 0.22
        width: g.size; height: g.size * 0.66
        radius: Math.max(3, g.size * 0.14)
        color: g.tint
    }

    // Datei: Blatt mit Endung
    Rectangle {
        visible: !g.isDir && !g.zeigtBild
        anchors.horizontalCenter: parent.horizontalCenter
        y: g.size >= 32 ? 0 : g.size * 0.1
        width: g.size >= 32 ? g.size * 0.78 : g.size
        height: g.size >= 32 ? g.size : g.size * 0.8
        radius: Math.max(3, g.size * 0.14)
        color: g.tint

        Text {
            visible: g.size >= 32 && g.ext.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: g.size * 0.12
            text: g.ext
            color: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: Math.round(g.size * 0.2)
            font.bold: true
        }
    }
}
