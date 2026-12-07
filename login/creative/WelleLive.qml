// Anmeldebildschirm: bewegte Welle wie auf dem Schreibtisch (Lichtbänder wogen, Lichtpunkte funkeln).
// Daten aus welle.json (tools/szenen-wallpaper.py --creative), Farben je Akzentfarbe.
// Liegt in eigener Datei: Fehlt QtQuick.Shapes, zeigt Main.qml einfach das Standbild.
import QtQuick
import QtQuick.Shapes

Item {
    id: welle
    property var d: ({})              // welle.json › graphit/porzellan
    property string accent: "blau"
    readonly property var acc: (d.accents && (d.accents[accent] || d.accents["blau"])) || ({})
    readonly property color lightColor: acc.color || "#bcd4ff"
    readonly property color starColor: acc.starColor || d.starColor || "#dce9ff"
    readonly property real s: Math.max(width / 3840, height / 2160)
    readonly property real dur: d.duration || 40000
    property real phase: 0

    NumberAnimation on phase {
        from: 0; to: 1
        duration: welle.dur
        loops: Animation.Infinite
        running: welle.visible && !!welle.d.layers
    }

    Item {
        id: box
        width: 3840 * welle.s
        height: 2160 * welle.s
        x: (welle.width - width) / 2
        y: (welle.height - height) / 2

        // Lichtpunkte
        Repeater {
            model: welle.d.stars || []
            delegate: Rectangle {
                required property var modelData
                x: modelData.x * welle.s - width / 2
                y: modelData.y * welle.s - height / 2
                width: Math.max(1.5, modelData.r * 2 * welle.s)
                height: width
                radius: width / 2
                color: welle.starColor
                opacity: modelData.o * (0.55 + 0.45 * Math.sin(2 * Math.PI * (welle.phase * 6 * modelData.s + modelData.p)))
            }
        }

        // Lichtbänder (Art „waves“), 25 Bilder pro Sekunde reichen für die ruhige Bewegung
        Repeater {
            model: (welle.d.layers || []).filter(l => l.kind === "waves")
            delegate: Item {
                id: lay
                required property var modelData
                readonly property var ly: modelData
                readonly property real t: 2 * Math.PI * (welle.phase * (ly.speed || 1) + (ly.ph || 0))
                readonly property int frame: Math.floor(welle.phase * welle.dur / 40)
                readonly property real tt: 2 * Math.PI * frame * 40 / welle.dur
                readonly property int n: ly.points || 72
                anchors.fill: parent
                opacity: (ly.min || 0.4) + ((ly.max || 1) - (ly.min || 0.4)) * (0.5 + 0.5 * Math.sin(t))
                function curve(r, o, a, p, T, out, back) {
                    const W = 3840, sc = welle.s, dir = ly.dir || 1, k2 = ly.k2 || 1
                    const amp = r.amp * (1 + (ly.breath || 0) * Math.sin(T + r.p1))
                    for (let j = 0; j <= n; ++j) {
                        const i = back ? n - j : j
                        const x = -200 + (W + 400) * i / n
                        const y = r.y0 + o + amp * a * Math.sin(2 * Math.PI * r.wv * x / W + p + dir * T)
                                + r.amp * 0.35 * Math.sin(2 * Math.PI * r.wv * 2.3 * x / W + 1.7 * p - dir * k2 * T)
                        out.push(Qt.point(x * sc, y * sc))
                    }
                }
                Repeater {
                    model: lay.ly.ribbons || []
                    delegate: Shape {
                        id: rib
                        required property var modelData
                        anchors.fill: parent
                        opacity: modelData.op
                        preferredRendererType: Shape.CurveRenderer
                        readonly property var pts: {
                            const out = []
                            lay.curve(modelData, modelData.o1, modelData.a1, modelData.p1, lay.tt, out, false)
                            lay.curve(modelData, modelData.o2, modelData.a2, modelData.p2, lay.tt, out, true)
                            return out
                        }
                        ShapePath {
                            strokeWidth: -1
                            strokeColor: "transparent"
                            fillGradient: LinearGradient {
                                x1: -200 * welle.s; y1: 0; x2: 4040 * welle.s; y2: 0
                                GradientStop { position: 0; color: Qt.rgba(welle.lightColor.r, welle.lightColor.g, welle.lightColor.b, 0) }
                                GradientStop { position: 0.12; color: welle.lightColor }
                                GradientStop { position: 0.88; color: welle.lightColor }
                                GradientStop { position: 1; color: Qt.rgba(welle.lightColor.r, welle.lightColor.g, welle.lightColor.b, 0) }
                            }
                            PathPolyline { path: rib.pts }
                        }
                    }
                }
            }
        }
    }
}
