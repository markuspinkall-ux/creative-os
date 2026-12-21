import QtQuick

// Eine Spielkarte: Vorderseite (Ecken, Bilder wie bei echten Karten, Figuren im Aurora-Look)
// oder Rückseite mit dem Gibeon-„G“.
Item {
    id: card

    property int suit: 0            // 0 ♠, 1 ♥, 2 ♦, 3 ♣
    property int rank: 1            // 1 Ass … 13 König
    property bool faceUp: false
    property bool highlight: false  // Tipp: Karte leuchtet kurz auf
    property bool lifted: false     // wird gerade gezogen: größerer Schatten

    // Umdrehen mit kurzer Wende-Animation; beim Austeilen ohne Animation
    property bool shownUp: faceUp
    property bool instant: false
    onFaceUpChanged: {
        if (instant) { shownUp = faceUp; return }
        flip.restart()
    }

    readonly property bool red: suit === 1 || suit === 2
    readonly property color ink: red ? "#d42a4c" : "#1b1f3a"
    readonly property string suitChar: ["♠", "♥", "♦", "♣"][suit]
    readonly property string rankText: ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"][rank]
    readonly property real r: width * 0.085

    // Bilder (Spalte 0–2, Zeile 0–1) wie auf echten Karten
    readonly property var pips: ({
        1: [[1, 0.5]],
        2: [[1, 0], [1, 1]],
        3: [[1, 0], [1, 0.5], [1, 1]],
        4: [[0, 0], [2, 0], [0, 1], [2, 1]],
        5: [[0, 0], [2, 0], [1, 0.5], [0, 1], [2, 1]],
        6: [[0, 0], [2, 0], [0, 0.5], [2, 0.5], [0, 1], [2, 1]],
        7: [[0, 0], [2, 0], [1, 0.25], [0, 0.5], [2, 0.5], [0, 1], [2, 1]],
        8: [[0, 0], [2, 0], [1, 0.25], [0, 0.5], [2, 0.5], [1, 0.75], [0, 1], [2, 1]],
        9: [[0, 0], [2, 0], [0, 1 / 3], [2, 1 / 3], [1, 0.5], [0, 2 / 3], [2, 2 / 3], [0, 1], [2, 1]],
        10: [[0, 0], [2, 0], [1, 1 / 6], [0, 1 / 3], [2, 1 / 3], [0, 2 / 3], [2, 2 / 3], [1, 5 / 6], [0, 1], [2, 1]]
    })

    transform: Scale {
        id: flipScale
        origin.x: card.width / 2
        xScale: 1
    }
    SequentialAnimation {
        id: flip
        NumberAnimation { target: flipScale; property: "xScale"; to: 0; duration: 85; easing.type: Easing.InQuad }
        ScriptAction { script: card.shownUp = card.faceUp }
        NumberAnimation { target: flipScale; property: "xScale"; to: 1; duration: 85; easing.type: Easing.OutQuad }
    }

    // Schatten
    Rectangle {
        x: card.lifted ? card.width * 0.035 : card.width * 0.012
        y: card.lifted ? card.width * 0.06 : card.width * 0.02
        width: card.width; height: card.height; radius: card.r
        color: Qt.rgba(0.05, 0.06, 0.18, card.lifted ? 0.28 : 0.18)
    }

    // ---- Vorderseite ---------------------------------------------------------------
    Rectangle {
        id: face
        anchors.fill: parent
        visible: card.shownUp
        radius: card.r
        color: "#ffffff"
        border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.16)
        border.width: 1
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#ffffff" }
            GradientStop { position: 1.0; color: "#f6f5fc" }
        }

        // Ecken
        Column {
            x: card.width * 0.055; y: card.width * 0.04
            spacing: -card.width * 0.04
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.rankText; color: card.ink
                font.family: "Arial"; font.bold: true
                font.pixelSize: card.width * 0.175
                font.letterSpacing: card.rank === 10 ? -card.width * 0.02 : 0
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.suitChar; color: card.ink
                font.pixelSize: card.width * 0.145
            }
        }
        Column {
            x: card.width - width - card.width * 0.055; y: card.height - height - card.width * 0.04
            spacing: -card.width * 0.04
            rotation: 180
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.rankText; color: card.ink
                font.family: "Arial"; font.bold: true
                font.pixelSize: card.width * 0.175
                font.letterSpacing: card.rank === 10 ? -card.width * 0.02 : 0
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: card.suitChar; color: card.ink
                font.pixelSize: card.width * 0.145
            }
        }

        // Ass: ein großes Zeichen
        Text {
            visible: card.rank === 1
            anchors.centerIn: parent
            text: card.suitChar; color: card.ink
            font.pixelSize: card.width * (card.suit === 0 ? 0.62 : 0.52)
        }

        // 2–10: Bilder
        Item {
            id: pipArea
            visible: card.rank >= 2 && card.rank <= 10
            x: card.width * 0.3; width: card.width * 0.4
            y: card.height * 0.2; height: card.height * 0.6
            Repeater {
                model: pipArea.visible ? card.pips[card.rank] : []
                Text {
                    required property var modelData
                    readonly property real s: card.width * (card.rank >= 9 ? 0.17 : 0.2)
                    x: modelData[0] * pipArea.width / 2 - width / 2
                    y: modelData[1] * pipArea.height - height / 2
                    width: s; height: s * 1.15
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    rotation: modelData[1] > 0.5 ? 180 : 0
                    text: card.suitChar; color: card.ink
                    font.pixelSize: s
                }
            }
        }

        // Bube, Dame, König: Bild im Aurora-Look
        Rectangle {
            visible: card.rank > 10
            x: card.width * 0.25; y: card.height * 0.12
            width: card.width * 0.5; height: card.height * 0.76
            radius: card.r * 0.6
            border.width: Math.max(1, card.width * 0.012)
            border.color: card.red ? Qt.rgba(212 / 255, 42 / 255, 76 / 255, 0.45) : Qt.rgba(90 / 255, 63 / 255, 224 / 255, 0.45)
            gradient: Gradient {
                GradientStop { position: 0.0; color: card.red ? "#ffe3ea" : "#e3e6ff" }
                GradientStop { position: 0.5; color: "#f3e9ff" }
                GradientStop { position: 1.0; color: card.red ? "#ffe3ea" : "#e3e6ff" }
            }
            // Pastellwelle wie im Aurora-Hintergrund
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 1.3; height: parent.height * 0.18
                rotation: -24; radius: height / 2
                color: Qt.rgba(155 / 255, 92 / 255, 240 / 255, 0.12)
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height * 0.06
                text: card.rank > 10 ? ["♝", "♛", "♚"][card.rank - 11] : ""
                color: card.red ? "#c0264a" : "#3a2fb8"
                font.pixelSize: card.width * 0.26
            }
            Text {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: parent.height * 0.05
                text: card.rankText
                color: card.ink
                font.family: "Georgia"; font.bold: true
                font.pixelSize: card.width * 0.3
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom; anchors.bottomMargin: parent.height * 0.05
                text: card.suitChar; color: card.ink
                font.pixelSize: card.width * 0.175
            }
        }
    }

    // ---- Rückseite mit dem G ---------------------------------------------------------
    Rectangle {
        id: back
        anchors.fill: parent
        visible: !card.shownUp
        radius: card.r
        color: "#ffffff"
        border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.2)
        border.width: 1

        Rectangle {
            id: backInner
            anchors.fill: parent
            anchors.margins: card.width * 0.055
            radius: card.r * 0.7
            clip: true
            gradient: Gradient {
                orientation: Gradient.Vertical
                GradientStop { position: 0.0; color: "#2335c9" }
                GradientStop { position: 0.55; color: "#5a3fe0" }
                GradientStop { position: 1.0; color: "#9b5cf0" }
            }
            // feine Aurora-Wellen
            Repeater {
                model: 5
                Rectangle {
                    required property int index
                    x: -backInner.width * 0.5
                    y: backInner.height * (0.05 + index * 0.22)
                    width: backInner.width * 2; height: backInner.height * 0.09
                    radius: height / 2
                    rotation: -28
                    color: Qt.rgba(1, 1, 1, index % 2 ? 0.07 : 0.11)
                }
            }
            // Rahmenlinie
            Rectangle {
                anchors.fill: parent
                anchors.margins: card.width * 0.04
                radius: card.r * 0.5
                color: "transparent"
                border.color: Qt.rgba(1, 1, 1, 0.35)
                border.width: Math.max(1, card.width * 0.01)
            }
            // G im Glaskreis
            Rectangle {
                anchors.centerIn: parent
                width: card.width * 0.56; height: width; radius: width / 2
                color: Qt.rgba(1, 1, 1, 0.88)
                border.color: Qt.rgba(1, 1, 1, 0.95)
                border.width: Math.max(1, card.width * 0.012)
                Image {
                    anchors.centerIn: parent
                    width: parent.width * 0.78; height: width
                    source: "gibeon-g.svg"
                    sourceSize.width: 256; sourceSize.height: 256
                    smooth: true
                }
            }
        }
    }

    // Tipp-Leuchten
    Rectangle {
        anchors.fill: parent
        anchors.margins: -card.width * 0.03
        radius: card.r * 1.3
        color: "transparent"
        border.color: "#ffcf4a"
        border.width: Math.max(2, card.width * 0.035)
        opacity: card.highlight ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 160 } }
    }
}
