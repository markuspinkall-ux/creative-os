import QtQuick
import Creative

// Sprechblase von Gibeon (Sprachassistent) – steigt aus dem Startknopf auf:
// oben klein, was man gesagt hat, darunter die Antwort, unten der Zustand und „Stopp“.
Item {
    id: root
    property string screenName
    readonly property var g: gibeon
    readonly property string zustandText: ({
        "einrichten": I18n.tr("Gibeon wird eingerichtet") + (g.fortschritt >= 0 ? " · " + g.fortschritt + " %" : " …"),
        "laedt": I18n.tr("Gibeon startet …"),
        "zuhoeren": I18n.tr("Gibeon hört zu – sag „Gibeon …“"),
        "denkt": I18n.tr("Gibeon denkt nach …"),
        "spricht": I18n.tr("Gibeon spricht"),
        "aus": I18n.tr("Gibeon ist aus")
    })[g.zustand] || ""

    Rectangle {
        id: karte
        x: 10
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14
        width: Math.min(root.width - 20, 560)
        height: spalte.implicitHeight + 32
        radius: 22
        color: Theme.raised
        border.color: Theme.hairline

        // Zeiger hinunter zum Startknopf
        Rectangle {
            width: 18; height: 18; rotation: 45
            x: 22; y: karte.height - 10
            color: Theme.raised
            border.color: Theme.hairline
            z: -1
        }

        Column {
            id: spalte
            x: 20; y: 16
            width: karte.width - 40
            spacing: 8

            Row {
                visible: root.g.frage.length > 0
                spacing: 8
                width: parent.width
                SvgIcon { name: "mic"; size: 14; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    width: parent.width - 22
                    text: "„" + root.g.frage + "“"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
            }
            Text {
                visible: text.length > 0
                width: parent.width
                text: root.g.antwort || (root.g.frage.length ? "" : root.g.hinweis)
                color: root.g.antwort ? Theme.text : Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: root.g.antwort ? 17 : 14
                lineHeight: 1.15
                wrapMode: Text.Wrap
                maximumLineCount: 6
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
            // Einrichten: Fortschrittsbalken
            Rectangle {
                visible: root.g.zustand === "einrichten" && root.g.fortschritt >= 0
                width: parent.width; height: 6; radius: 3
                color: Theme.track
                Rectangle {
                    width: parent.width * Math.max(0, Math.min(100, root.g.fortschritt)) / 100
                    height: parent.height; radius: 3
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#5b67f0" }
                        GradientStop { position: 1; color: "#8b5cf6" }
                    }
                }
            }
            Item {
                width: parent.width
                height: 30
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 8
                    Rectangle {
                        width: 8; height: 8; radius: 4
                        anchors.verticalCenter: parent.verticalCenter
                        color: root.g.zustand === "aus" ? Theme.textMuted : "#8b5cf6"
                        SequentialAnimation on opacity {
                            running: root.g.zustand === "zuhoeren" || root.g.zustand === "denkt"
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.35; duration: 700 }
                            NumberAnimation { to: 1; duration: 700 }
                        }
                    }
                    Text {
                        text: root.zustandText
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
                Row {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6
                    CButton {
                        visible: root.g.zustand === "spricht" || root.g.zustand === "denkt"
                        text: I18n.tr("Stopp")
                        onClicked: root.g.stop()
                    }
                    CButton {
                        visible: root.g.zustand !== "spricht" && root.g.zustand !== "denkt"
                        text: I18n.tr("Ausblenden")
                        onClicked: root.g.ausblenden()
                    }
                }
            }
        }
    }
}
