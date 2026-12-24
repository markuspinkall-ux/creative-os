import QtQuick

// Schneefall für Christmas Songs: eine feste Zahl Flocken, die mit Animatoren (auf der Grafikkarte)
// endlos fallen. Kein Partikelsystem – der Speicher bleibt gleich, egal wie lange es schneit.
// (Das Partikelsystem des Schreibtischs ist in drei Vollbild-Fenstern auf viele GB angewachsen.)
Item {
    id: schnee
    property real massstab: 1                       // Bildschirmgröße (Flocken auf 4K größer)
    readonly property int anzahl: Math.round(Math.min(260, 110 * Math.max(0.6, width / 1920) * Math.max(0.8, height / 1080)))

    Repeater {
        model: schnee.anzahl
        delegate: Rectangle {
            id: flocke
            required property int index
            // feste Zufallswerte je Flocke (aus dem Index, damit nichts neu gewürfelt wird)
            readonly property real r1: (Math.sin(index * 12.9898) * 43758.5453) % 1
            readonly property real r2: (Math.sin(index * 78.233 + 1.3) * 12543.853) % 1
            readonly property real r3: (Math.sin(index * 39.425 + 2.7) * 24634.634) % 1
            readonly property real tiefe: Math.abs(r3)                 // 0 fern … 1 nah
            readonly property real dauer: (26000 - 13000 * tiefe) * (0.85 + 0.3 * Math.abs(r2))
            width: (3 + 7 * tiefe * tiefe) * schnee.massstab
            height: width
            radius: width / 2
            color: "white"
            opacity: 0.45 + 0.5 * tiefe
            y: -20

            readonly property real fall: flocke.dauer * (1 + Math.abs(r2) * schnee.height / Math.max(1, schnee.height + 40))
            readonly property real start: Math.abs(r1) * schnee.width
            readonly property real drift: (r2 * 120 + 30) * schnee.massstab      // leichter Wind, je Flocke anders

            YAnimator on y {
                from: -20 - Math.abs(flocke.r2) * schnee.height   // versetzt starten, damit es sofort überall schneit
                to: schnee.height + 20
                duration: flocke.fall
                loops: Animation.Infinite
                running: schnee.visible
            }
            XAnimator on x {
                from: flocke.start
                to: flocke.start + flocke.drift
                duration: flocke.fall
                loops: Animation.Infinite
                running: schnee.visible
            }
        }
    }
}
