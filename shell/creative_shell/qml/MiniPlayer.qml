import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Window
import QtWebEngine
import Creative

// Mini-Player: YouTube-Video oder Twitch-Stream klein nebenher schauen (creative_shell/miniplayer.py).
// Ohne Fensterrahmen: oben eine Leiste zum Verschieben (erscheint beim Drüberfahren),
// unten rechts eine Ecke zum Größerziehen. Angeheftet bleibt das Fenster über allen anderen.
Window {
    id: win
    width: player.breite
    height: player.hoehe
    minimumWidth: 280
    minimumHeight: 170
    visible: true
    title: player.titel ? I18n.tr("Mini-Player") + " – " + player.titel : I18n.tr("Mini-Player")
    color: "#000000"
    flags: Qt.Window | Qt.FramelessWindowHint

    readonly property bool leer: player.html === ""
    readonly property bool zeigen: leer || hover.hovered || linkFeld.activeFocus

    Component.onCompleted: player.fensterBereit()
    onWidthChanged: sichern.restart()
    onHeightChanged: sichern.restart()
    Timer { id: sichern; interval: 600; onTriggered: player.groesse(win.width, win.height) }

    HoverHandler { id: hover }

    WebEngineView {
        id: web
        anchors.fill: parent
        visible: !win.leer
        settings.playbackRequiresUserGesture: false
        settings.fullScreenSupportEnabled: true
        backgroundColor: "#000000"
        onFullScreenRequested: (req) => {
            req.accept()
            if (req.toggleOn) win.showFullScreen(); else win.showNormal()
        }
        Component.onCompleted: if (player.html) loadHtml(player.html, player.herkunft)
        Connections {
            target: player
            function onChanged() { if (player.html && web.lastHtml !== player.html) { web.lastHtml = player.html; web.loadHtml(player.html, player.herkunft) } }
        }
        property string lastHtml: player.html
    }

    // Leer: kurze Anleitung
    Column {
        visible: win.leer
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 18
        spacing: 8
        width: parent.width - 48
        SvgIcon { anchors.horizontalCenter: parent.horizontalCenter; name: "player"; size: 34; opacity: 0.6 }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: I18n.tr("YouTube-Link oder Twitch-Kanal oben einfügen und Enter drücken.")
            color: "#dce6ff"
            opacity: 0.75
            font.family: Theme.fontFamily
            font.pixelSize: 13
        }
    }

    // Leiste oben: verschieben, Link eingeben, anheften, schließen
    Rectangle {
        id: leiste
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 44
        color: Qt.rgba(18 / 255, 21 / 255, 27 / 255, 0.88)
        opacity: win.zeigen ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 160 } }

        DragHandler {
            target: null
            onActiveChanged: if (active) win.startSystemMove()
        }
        Row {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 6
            spacing: 6
            TextField {
                id: linkFeld
                width: parent.width - pin.width - zu.width - 12
                height: 30
                anchors.verticalCenter: parent.verticalCenter
                placeholderText: I18n.tr("YouTube-Link oder Twitch-Kanal")
                placeholderTextColor: Qt.rgba(220 / 255, 230 / 255, 255 / 255, 0.45)
                color: "#dce6ff"
                font.family: Theme.fontFamily
                font.pixelSize: 13
                leftPadding: 10
                background: Rectangle { radius: 8; color: Qt.rgba(1, 1, 1, 0.08); border.color: linkFeld.activeFocus ? Theme.accent : Qt.rgba(1, 1, 1, 0.12) }
                onAccepted: {
                    if (player.oeffnen(text)) { text = ""; web.forceActiveFocus() }
                    else fehler.visible = true
                }
                onTextChanged: fehler.visible = false
                Accessible.name: I18n.tr("YouTube-Link oder Twitch-Kanal")
            }
            IconButton {
                id: pin
                anchors.verticalCenter: parent.verticalCenter
                icon: "pin"; iconSize: 16; width: 30; height: 30
                opacity: player.angeheftet ? 1 : 0.45
                label: player.angeheftet ? I18n.tr("Nicht mehr über anderen Fenstern halten") : I18n.tr("Über anderen Fenstern halten")
                onClicked: player.anheften(!player.angeheftet)
            }
            IconButton {
                id: zu
                anchors.verticalCenter: parent.verticalCenter
                icon: "close"; iconSize: 16; width: 30; height: 30
                label: I18n.tr("Mini-Player schließen")
                onClicked: Qt.quit()
            }
        }
    }
    Text {
        id: fehler
        visible: false
        anchors.top: leiste.bottom
        anchors.left: parent.left
        anchors.leftMargin: 10
        anchors.topMargin: 6
        text: I18n.tr("Das ist kein YouTube-Link und kein Twitch-Kanal.")
        color: "#ffb07a"
        font.family: Theme.fontFamily
        font.pixelSize: 12
    }

    // Ecke unten rechts: Größe ändern
    Rectangle {
        width: 18
        height: 18
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        color: "transparent"
        opacity: win.zeigen ? 0.8 : 0
        Canvas {
            anchors.fill: parent
            onPaint: {
                const c = getContext("2d")
                c.strokeStyle = "#dce6ff"; c.lineWidth = 1.5
                c.beginPath(); c.moveTo(16, 6); c.lineTo(6, 16); c.moveTo(16, 11); c.lineTo(11, 16); c.stroke()
            }
        }
        DragHandler {
            target: null
            cursorShape: Qt.SizeFDiagCursor
            onActiveChanged: if (active) win.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
        }
    }
}
