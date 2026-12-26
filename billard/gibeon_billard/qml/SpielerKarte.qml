import QtQuick
import Creative
import "physik.js" as P

// Spielerkarte: Kürzel, Name, Gruppe und die Kugeln, die noch versenkt werden müssen
Rectangle {
    id: karte
    property int spieler: 0
    property var spiel
    property int version: 0
    property bool links: true
    property bool computer: false
    property string name: ""
    property string kuerzel: ""
    property string stufe: ""

    readonly property bool dran: { version; return spiel && spiel.dran === spieler && spiel.phase !== "ende" }
    readonly property string gruppe: { version; return spiel ? (spiel.gruppe[spieler] || "") : "" }
    readonly property var kugeln: {
        version
        if (!spiel) return []
        var nums = gruppe === "volle" ? [1, 2, 3, 4, 5, 6, 7] : gruppe === "halbe" ? [9, 10, 11, 12, 13, 14, 15] : []
        return nums.map(function (n) {
            var k = spiel.kugeln.filter(function (x) { return x.n === n })[0]
            return { n: n, drin: k ? k.drin : true }
        })
    }

    height: 54
    width: inhalt.implicitWidth + 24
    radius: 16
    color: "#ffffff"
    border.color: dran ? "#4f5be3" : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.1)
    border.width: dran ? 2 : 1
    Behavior on border.color { ColorAnimation { duration: 200 } }

    readonly property var farben: ["#f7f5ef", "#f2c12e", "#2459d6", "#d63a2f", "#6b3fa0", "#f07c1e", "#1c8a4e", "#8a2430"]

    Row {
        id: inhalt
        anchors.verticalCenter: parent.verticalCenter
        x: 12
        spacing: 12
        layoutDirection: karte.links ? Qt.LeftToRight : Qt.RightToLeft

        Rectangle {
            width: 36; height: 36; radius: 11
            anchors.verticalCenter: parent.verticalCenter
            gradient: karte.computer ? null : verlauf
            color: karte.computer ? "#232836" : "transparent"
            Gradient { id: verlauf; orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#ffc6b0" } GradientStop { position: 1; color: "#d9c8ff" } }
            Text {
                anchors.centerIn: parent; text: karte.kuerzel
                color: karte.computer ? "#dce6ff" : "#1b1f3a"
                font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
            }
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Text {
                anchors.right: karte.links ? undefined : parent.right
                text: karte.name + (karte.dran ? " · " + I18n.tr("am Stoß") : "")
                color: "#1b1f3a"; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true
            }
            Text {
                anchors.right: karte.links ? undefined : parent.right
                text: (karte.gruppe === "volle" ? I18n.tr("Volle (1–7)") : karte.gruppe === "halbe" ? I18n.tr("Halbe (9–15)") : I18n.tr("Tisch noch offen"))
                      + (karte.stufe ? " · " + karte.stufe : "")
                color: "#5a5f78"; font.family: Theme.fontFamily; font.pixelSize: 12
            }
        }
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4
            layoutDirection: karte.links ? Qt.LeftToRight : Qt.RightToLeft
            Repeater {
                model: karte.kugeln
                Rectangle {
                    width: 14; height: 14; radius: 7
                    color: modelData.drin ? "#e3e6f2" : (modelData.n > 8 ? "#f7f5ef" : karte.farben[((modelData.n - 1) % 8) + 1])
                    border.color: Qt.rgba(0, 0, 0, 0.08)
                    clip: true
                    Rectangle {
                        visible: modelData.n > 8 && !modelData.drin
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width; height: 6
                        color: karte.farben[((modelData.n - 1) % 8) + 1]
                    }
                }
            }
            // nach der eigenen Gruppe kommt die 8
            Rectangle {
                visible: karte.gruppe !== "" && karte.kugeln.every(function (k) { return k.drin })
                width: 14; height: 14; radius: 7; color: "#151515"
                Text { anchors.centerIn: parent; text: "8"; color: "#ffffff"; font.pixelSize: 8; font.bold: true }
            }
        }
    }
}
