import QtQuick

// Das Gibeon-„G“ (für Kopf und Fuß von Seitenleisten)
Image {
    property int size: 32
    width: size
    height: size
    source: Qt.resolvedUrl("gibeon-g.svg")
    sourceSize.width: size * 2
    sourceSize.height: size * 2
    fillMode: Image.PreserveAspectFit
    smooth: true
    Accessible.ignored: true
}
