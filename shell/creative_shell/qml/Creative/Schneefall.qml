import QtQuick
import QtQuick.Shapes
import QtQuick.Particles

// „Let it snow“ auf dem Schreibtisch: Flocken fallen (Partikel auf der Grafikkarte, keine
// Python-Rechnerei), sammeln sich über der Taskleiste als Schneedecke und schmelzen danach weg.
// Sparsam: Das Partikelsystem läuft nur, solange Flocken unterwegs sind, und pausiert, wenn der
// Schreibtisch verdeckt ist. Etwa 20 Flocken pro Sekunde je Full-HD-Breite.
Item {
    id: snow

    property bool snowing: false      // fallen gerade Flocken?
    property real level: 0            // Schneedecke auf der Taskleiste 0 … 1
    property bool paused: false       // Schreibtisch verdeckt: anhalten
    property real groundY: height     // Oberkante der Taskleiste
    property real scaleFactor: 1      // Bildschirmgröße (Flocken auf 4K größer)

    readonly property real widthFactor: Math.max(0.5, width / 1920)
    readonly property real maxCap: 26 * scaleFactor

    // Winterstimmung: der Hintergrund wird beim Schneien eine Spur kühler, damit die Flocken leuchten
    Rectangle {
        anchors.fill: parent
        color: "#28325f"
        opacity: snow.snowing ? 0.10 : 0
        Behavior on opacity { NumberAnimation { duration: 4000; easing.type: Easing.InOutQuad } }
    }

    ParticleSystem {
        id: sys
        // nur rechnen, solange geschneit wird oder noch Flocken unterwegs sind
        running: snow.snowing || settle.running
        paused: snow.paused
    }
    Timer { id: settle; interval: 18000 }
    onSnowingChanged: if (!snowing) settle.restart()

    // weiche Flocken – die Masse, in zwei Tiefen
    Emitter {
        system: sys; group: "fern"
        enabled: snow.snowing
        x: -40; y: -30; width: snow.width + 80; height: 1
        emitRate: Math.round(12 * snow.widthFactor)
        lifeSpan: 22000
        size: 9 * snow.scaleFactor; sizeVariation: 3 * snow.scaleFactor
        velocity: PointDirection { y: 48 * snow.scaleFactor; yVariation: 14 * snow.scaleFactor; xVariation: 10 }
    }
    Emitter {
        system: sys; group: "nah"
        enabled: snow.snowing
        x: -40; y: -30; width: snow.width + 80; height: 1
        emitRate: Math.round(7 * snow.widthFactor)
        lifeSpan: 16000
        size: 14 * snow.scaleFactor; sizeVariation: 5 * snow.scaleFactor
        velocity: PointDirection { y: 80 * snow.scaleFactor; yVariation: 22 * snow.scaleFactor; xVariation: 18 }
    }
    // ein paar große Eiskristalle, die sich langsam drehen
    Emitter {
        system: sys; group: "kristall"
        enabled: snow.snowing
        x: -40; y: -40; width: snow.width + 80; height: 1
        emitRate: Math.max(1, Math.round(1.2 * snow.widthFactor))
        lifeSpan: 18000
        size: 26 * snow.scaleFactor; sizeVariation: 8 * snow.scaleFactor
        velocity: PointDirection { y: 62 * snow.scaleFactor; yVariation: 12 * snow.scaleFactor; xVariation: 12 }
    }

    ImageParticle {
        system: sys; groups: ["fern"]
        source: "schnee/flocke.png"
        opacity: 0.75
        entryEffect: ImageParticle.Fade
    }
    ImageParticle {
        system: sys; groups: ["nah"]
        source: "schnee/flocke.png"
        opacity: 0.95
        entryEffect: ImageParticle.Fade
    }
    ImageParticle {
        system: sys; groups: ["kristall"]
        source: "schnee/kristall.png"
        rotationVariation: 180
        rotationVelocity: 0; rotationVelocityVariation: 40
        entryEffect: ImageParticle.Fade
    }

    // sanftes Hin- und Herschweben, Wind in Böen
    Wander { system: sys; groups: ["fern", "nah"]; xVariance: 45; pace: 28; affectedParameter: Wander.Velocity }
    Wander { system: sys; groups: ["kristall"]; xVariance: 30; pace: 16; affectedParameter: Wander.Velocity }
    // auf der Schneedecke landen: dort kurz liegen bleiben und verschwinden
    Age {
        system: sys
        x: 0; y: snow.groundY - snow.maxCap * snow.level * 0.6
        width: snow.width; height: snow.height
        lifeLeft: 500
        once: true
        advancePosition: false
    }

    // Schneedecke direkt über der Taskleiste: runde Schneehügel, oben weiß, unten leicht bläulich,
    // mit einem feinen Glanz an der Oberkante. Feste Hügelform je Bildschirm (kein Zufall pro Bild).
    Shape {
        id: cap
        visible: snow.level > 0.01
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        readonly property real h: snow.maxCap * Math.sqrt(snow.level)
        readonly property real step: 70 * snow.scaleFactor
        readonly property var bumps: {
            const out = [], n = Math.ceil(snow.width / step) + 3
            for (let i = 0; i < n; i++)
                out.push(0.45 + 0.55 * (0.5 + 0.5 * Math.sin(i * 2.17 + 0.4) * Math.cos(i * 0.83 + 1.3)))
            return out
        }
        // weiche Kurve durch die Hügelspitzen (quadratisch über die Mittelpunkte)
        function outline(lift) {
            const g = snow.groundY, b = bumps, st = step
            let x0 = -st, y0 = g - h * b[0] - lift
            let d = "M " + (-st) + " " + (g + 3) + " L " + x0 + " " + y0
            for (let i = 1; i < b.length; i++) {
                const x1 = -st + i * st, y1 = g - h * b[i] - lift
                d += " Q " + x0 + " " + y0 + " " + (x0 + x1) / 2 + " " + (y0 + y1) / 2
                x0 = x1; y0 = y1
            }
            d += " L " + x0 + " " + y0 + " L " + x0 + " " + (g + 3) + " Z"
            return d
        }
        ShapePath {
            strokeColor: Qt.rgba(110 / 255, 132 / 255, 192 / 255, 0.28)
            strokeWidth: 1
            fillGradient: LinearGradient {
                x1: 0; y1: snow.groundY - cap.h; x2: 0; y2: snow.groundY
                GradientStop { position: 0; color: "#ffffff" }
                GradientStop { position: 0.55; color: "#f6f8ff" }
                GradientStop { position: 1; color: "#dbe3f8" }
            }
            PathSvg { path: cap.outline(0) }
        }
    }
}
