import QtQuick

// Farbiges Wettersymbol (Aurora) zum WMO-Wettercode von Open-Meteo
Image {
    property int code: 0
    property bool day: true
    property int size: 32

    function symbol(c, d) {
        if (c === 0 || c === 1) return d ? "sonne" : "mond"
        if (c === 2) return "teilweise"
        if (c === 3) return "wolke"
        if (c <= 48) return "nebel"
        if ([71, 73, 75, 77, 85, 86].indexOf(c) >= 0) return "schnee"
        if (c >= 95) return "gewitter"
        return "regen"
    }
    width: size
    height: size
    source: Qt.resolvedUrl("wetter/" + symbol(code, day) + ".svg")
    sourceSize.width: size * 2
    sourceSize.height: size * 2
    fillMode: Image.PreserveAspectFit
    smooth: true
    Accessible.ignored: true
}
