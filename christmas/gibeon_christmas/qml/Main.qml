import QtQuick
import QtQml

// Christmas Songs: ein Vollbild-Fenster pro Monitor, von links nach rechts. Zusammen zeigen sie
// ein durchgehendes Dorf-Panorama; links die Liste, in der Mitte der Player, rechts der Liedtext.
QtObject {
    id: app
    readonly property var bildschirme: Qt.application.screens.slice().sort((a, b) => a.virtualX - b.virtualX)
    readonly property int linksX: bildschirme.length ? bildschirme[0].virtualX : 0
    readonly property int gesamtBreite: bildschirme.reduce((summe, b) => summe + b.width, 0)

    property Instantiator fenster: Instantiator {
        model: app.bildschirme.length
        delegate: Bildschirm {
            required property int index
            nr: index
            anzahl: app.bildschirme.length
            bildschirm: app.bildschirme[index]
            versatz: app.bildschirme[index].virtualX - app.linksX
            panoramaBreite: app.gesamtBreite
        }
    }
}
