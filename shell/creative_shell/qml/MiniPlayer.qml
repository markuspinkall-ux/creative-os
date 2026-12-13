import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtWebEngine
import Creative

// Mini-Player: YouTube-Video oder Twitch-Stream klein nebenher schauen (creative_shell/miniplayer.py).
// Sieht aus wie die übrigen Desktop-Widgets: Glas-Karte mit runden Ecken, Griff-Punkte links zum
// Verschieben, Titelzeile oben. Unten rechts eine Ecke zum Größerziehen. Angeheftet bleibt das
// Fenster über allen anderen.
Window {
    id: win
    width: player.breite
    height: player.hoehe
    minimumWidth: 320
    minimumHeight: 220
    visible: true
    title: player.titel ? I18n.tr("Mini-Player") + " – " + player.titel : I18n.tr("Mini-Player")
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    readonly property bool leer: player.html === ""
    readonly property bool voll: win.visibility === Window.FullScreen

    Component.onCompleted: { win.lookUebernehmen(); player.fensterBereit() }

    // Design und Akzentfarbe aus der Systemsteuerung sofort übernehmen (Theme liest look.conf nur beim Start)
    function lookUebernehmen() {
        if (Theme.look.design !== player.design) Theme.look.design = player.design
        if (Theme.look.accent !== player.akzent) Theme.look.accent = player.akzent
        ecke.requestPaint()
    }
    Connections { target: player; function onLookChanged() { win.lookUebernehmen() } }

    // Die Widgets auf dem Schreibtisch zeigen den weichgezeichneten Hintergrund in der Akzentfarbe.
    // Ein eigenes Fenster kann das nicht – darum wird sein Glas im Farbton der Akzentfarbe getönt
    // (Blau = Glas des Designs) und bekommt oben einen Schimmer in der Akzentfarbe.
    readonly property var akzentTon: ({ "gruen": 164, "orange": 24, "lila": 260, "grau": "grau" })[Theme.accentName]
    readonly property color glas: Theme.hueTint(Theme.glassSolid, akzentTon)
    onWidthChanged: sichern.restart()
    onHeightChanged: sichern.restart()
    Timer { id: sichern; interval: 600; onTriggered: if (!win.voll) player.groesse(win.width, win.height) }

    // ---- Glas-Karte wie bei den Widgets (Wallpaper.qml › GlassBackdrop) -------------------------
    Rectangle {
        id: karte
        anchors.fill: parent
        radius: win.voll ? 0 : 22
        // ein eigenes Fenster kann den Desktop nicht weichzeichnen – dafür etwas dichteres Glas
        color: win.glas
        border.color: Theme.glassEdge
        border.width: win.voll ? 0 : 1
        Behavior on color { ColorAnimation { duration: 250 } }
        Rectangle {
            anchors.fill: parent
            radius: karte.radius
            visible: !win.voll
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, Theme.light ? 0.16 : 0.14) }
                GradientStop { position: 0.55; color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.0) }
            }
        }
        Rectangle {
            x: karte.radius
            y: 1
            width: Math.max(0, parent.width - 2 * karte.radius)
            height: 1
            color: Theme.glassShine
            visible: !win.voll
        }
        GlassSheen { radius: karte.radius; visible: !win.voll }
    }

    // Griff-Punkte links: verschieben (wie bei jedem Widget)
    Item {
        id: griff
        visible: !win.voll
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 30
        Grid {
            anchors.centerIn: parent
            columns: 2
            spacing: 3
            opacity: griffMaus.containsMouse || griffMaus.pressed ? 0.8 : 0.35
            Repeater { model: 6; Rectangle { width: 3; height: 3; radius: 1.5; color: Theme.text } }
        }
        MouseArea {
            id: griffMaus
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            onPressed: win.startSystemMove()
        }
        Accessible.role: Accessible.Grip
        Accessible.name: I18n.tr("Mini-Player verschieben")
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: win.voll ? 0 : 30
        anchors.rightMargin: win.voll ? 0 : 12
        anchors.topMargin: win.voll ? 0 : 10
        anchors.bottomMargin: win.voll ? 0 : 12
        spacing: 8

        // Titelzeile: Titel, Link, anheften, schließen – leere Stellen verschieben das Fenster
        RowLayout {
            visible: !win.voll
            Layout.fillWidth: true
            spacing: 6
            Item {
                Layout.fillHeight: true
                implicitWidth: titelText.implicitWidth
                Text {
                    id: titelText
                    anchors.verticalCenter: parent.verticalCenter
                    text: player.titel || I18n.tr("Mini-Player")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.bold: true
                    elide: Text.ElideRight
                }
                MouseArea { anchors.fill: parent; onPressed: win.startSystemMove() }
            }
            TextField {
                id: linkFeld
                Layout.fillWidth: true
                Layout.preferredHeight: 30
                placeholderText: I18n.tr("YouTube-Link oder Twitch-Kanal")
                placeholderTextColor: Theme.textMuted
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
                leftPadding: 10
                background: Rectangle {
                    radius: 10
                    color: Theme.light ? Qt.rgba(0, 0, 0, 0.05) : Qt.rgba(1, 1, 1, 0.07)
                    border.color: linkFeld.activeFocus ? Theme.accent : Theme.hairline
                }
                onAccepted: {
                    if (player.oeffnen(text)) { text = ""; web.forceActiveFocus() }
                    else fehler.visible = true
                }
                onTextChanged: fehler.visible = false
                Accessible.name: I18n.tr("YouTube-Link oder Twitch-Kanal")
            }
            IconButton {
                icon: "pin"; iconSize: 16; width: 28; height: 28
                opacity: player.angeheftet ? 1 : 0.45
                label: player.angeheftet ? I18n.tr("Nicht mehr über anderen Fenstern halten") : I18n.tr("Über anderen Fenstern halten")
                onClicked: player.anheften(!player.angeheftet)
            }
            IconButton {
                icon: "close"; iconSize: 16; width: 28; height: 28
                label: I18n.tr("Mini-Player schließen")
                onClicked: player.schliessen()
            }
        }
        Text {
            id: fehler
            visible: false
            Layout.fillWidth: true
            text: I18n.tr("Das ist kein YouTube-Link und kein Twitch-Kanal.")
            color: Theme.flame
            font.family: Theme.fontFamily
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }

        // Video in einer Fläche wie die Inhalte der anderen Widgets
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: win.voll ? 0 : 14
            color: win.leer ? (Theme.light ? Qt.rgba(0, 0, 0, 0.04) : Qt.rgba(1, 1, 1, 0.04)) : "#000000"
            border.color: win.leer ? Theme.hairline : "transparent"
            clip: true

            WebEngineView {
                id: web
                anchors.fill: parent
                anchors.margins: win.voll ? 0 : 1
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
                spacing: 8
                width: parent.width - 40
                SvgIcon { anchors.horizontalCenter: parent.horizontalCenter; name: "player"; size: 34; opacity: 0.6 }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: I18n.tr("YouTube-Link oder Twitch-Kanal oben einfügen und Enter drücken.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
        }
    }

    // Ecke unten rechts: Größe ändern
    Item {
        visible: !win.voll
        width: 20
        height: 20
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 2
        Canvas {
            id: ecke
            anchors.fill: parent
            opacity: eckeMaus.containsMouse ? 0.8 : 0.4
            onPaint: {
                const c = getContext("2d")
                c.reset()
                c.strokeStyle = Theme.text.toString(); c.lineWidth = 1.5
                c.beginPath(); c.moveTo(16, 7); c.lineTo(7, 16); c.moveTo(16, 12); c.lineTo(12, 16); c.stroke()
            }
        }
        MouseArea {
            id: eckeMaus
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.SizeFDiagCursor
            onPressed: win.startSystemResize(Qt.RightEdge | Qt.BottomEdge)
        }
    }
}
