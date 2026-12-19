// Anmeldebildschirm: derselbe bewegte Aurora-Hintergrund wie auf dem Schreibtisch – Pastellwolken,
// darüber Wellenbänder mit eigenem Farbverlauf, die sich langsam bewegen (eine Runde: duration).
// Daten aus aurora/ebenen.json (tools/aurora-wallpaper.py). Liegt in eigener Datei: fehlt
// QtQuick.Shapes, zeigt Main.qml einfach das Standbild aurora/bild.svg.
import QtQuick
import QtQuick.Shapes

Item {
    id: au
    property var d: ({})
    readonly property real s: Math.max(width / 3840, height / 2160)
    readonly property real dur: d.duration || 90000
    property real phase: 0
    readonly property bool ready: !!d.layers

    function load() {
        const xhr = new XMLHttpRequest()
        xhr.onreadystatechange = function () {
            if (xhr.readyState !== XMLHttpRequest.DONE) return
            try { if (xhr.responseText) au.d = JSON.parse(xhr.responseText) } catch (e) { }
        }
        xhr.open("GET", Qt.resolvedUrl("aurora/ebenen.json"))
        xhr.send()
    }
    Component.onCompleted: load()

    NumberAnimation on phase {
        from: 0; to: 1
        duration: au.dur
        loops: Animation.Infinite
        running: au.visible && au.ready
    }

    Image {
        anchors.fill: parent
        source: Qt.resolvedUrl("aurora/grund.svg")
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: width
        sourceSize.height: height
        asynchronous: true
    }

    Item {
        width: 3840 * au.s
        height: 2160 * au.s
        x: (au.width - width) / 2
        y: (au.height - height) / 2
        Repeater {
            model: au.ready ? au.d.layers.filter(l => l.kind === "waves") : []
            delegate: Item {
                id: lay
                required property var modelData
                readonly property var ly: modelData
                anchors.fill: parent
                readonly property real t: 2 * Math.PI * (au.phase * (ly.speed || 1) + (ly.ph || 0))
                opacity: (ly.min || 0.4) + ((ly.max || 1) - (ly.min || 0.4)) * (0.5 + 0.5 * Math.sin(t))
                readonly property int frame: Math.floor(au.phase * au.dur / 40)       // 25 Bilder pro Sekunde
                readonly property real tt: 2 * Math.PI * frame * 40 / au.dur
                readonly property int n: ly.points || 72
                function curve(r, o, a, p, T, out, back) {
                    const W = 3840, dir = ly.dir || 1, k2 = ly.k2 || 1
                    const amp = r.amp * (1 + (r.breath !== undefined ? r.breath : (ly.breath || 0)) * Math.sin(T + r.p1))
                    for (let j = 0; j <= n; ++j) {
                        const i = back ? n - j : j
                        const x = -200 + (W + 400) * i / n
                        const y = r.y0 + o + amp * a * Math.sin(2 * Math.PI * r.wv * x / W + p + dir * T)
                                + r.amp * 0.35 * Math.sin(2 * Math.PI * r.wv * 2.3 * x / W + 1.7 * p - dir * k2 * T)
                        out.push(Qt.point(x * au.s, y * au.s))
                    }
                }
                Repeater {
                    model: lay.ly.ribbons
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
                        readonly property color c0: modelData.c ? modelData.c[0] : (lay.ly.color || "#bcd4ff")
                        readonly property color c1: modelData.c ? modelData.c[1] : c0
                        readonly property color c2: modelData.c ? modelData.c[2] : c0
                        ShapePath {
                            strokeWidth: -1
                            strokeColor: "transparent"
                            fillGradient: LinearGradient {
                                x1: -200 * au.s; y1: 0; x2: 4040 * au.s; y2: 0
                                GradientStop { position: 0; color: Qt.rgba(rib.c0.r, rib.c0.g, rib.c0.b, 0) }
                                GradientStop { position: 0.06; color: rib.c0 }
                                GradientStop { position: 0.5; color: rib.c1 }
                                GradientStop { position: 0.94; color: rib.c2 }
                                GradientStop { position: 1; color: Qt.rgba(rib.c2.r, rib.c2.g, rib.c2.b, 0) }
                            }
                            PathPolyline { path: rib.pts }
                        }
                    }
                }
            }
        }
    }
}
