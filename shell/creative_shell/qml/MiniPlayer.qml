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
    // Chat unter dem Video (Twitch-Kanal oder YouTube-Livestream) – an- und abschaltbar
    readonly property bool chatZeigen: player.chatAn && player.chatUrl !== "" && !voll

    // Eigenes, bleibendes Profil für den Chat: Anmeldung bei Twitch/YouTube bleibt erhalten
    WebEngineProfile {
        id: chatProfil
        storageName: "gibeon-miniplayer-chat"
        offTheRecord: false
        persistentCookiesPolicy: WebEngineProfile.ForcePersistentCookies
        httpUserAgent: player.browserKennung
    }

    Component.onCompleted: { win.lookUebernehmen(); player.fensterBereit() }

    // Design und Akzentfarbe aus der Systemsteuerung sofort übernehmen (Theme liest look.conf nur beim Start)
    function lookUebernehmen() {
        if (Theme.look.design !== player.design) Theme.look.design = player.design
        if (Theme.look.accent !== player.akzent) Theme.look.accent = player.akzent
        ecke.requestPaint()
    }
    Connections { target: player; function onLookChanged() { win.lookUebernehmen() } }

    onWidthChanged: sichern.restart()
    onHeightChanged: sichern.restart()
    Timer { id: sichern; interval: 600; onTriggered: if (!win.voll) player.groesse(win.width, win.height) }

    // ---- Karte wie die Aurora-Widgets auf dem Schreibtisch: helles Glas, feiner Rand ---------------
    Rectangle {
        id: karte
        anchors.fill: parent
        radius: win.voll ? 0 : 20
        // ein eigenes Fenster kann den Desktop nicht weichzeichnen – darum etwas dichter
        color: win.voll ? "#000000" : (Theme.light ? Qt.rgba(1, 1, 1, 0.93) : Qt.rgba(28 / 255, 33 / 255, 46 / 255, 0.94))
        border.color: Theme.light ? Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.10) : Qt.rgba(1, 1, 1, 0.13)
        border.width: win.voll ? 0 : 1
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
            Layout.preferredHeight: 36
            Layout.maximumHeight: 36
            spacing: 6
            Rectangle {
                Layout.preferredWidth: 32; Layout.preferredHeight: 32
                radius: 10
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Qt.rgba(91 / 255, 103 / 255, 240 / 255, 0.16) }
                    GradientStop { position: 1.0; color: Qt.rgba(155 / 255, 92 / 255, 240 / 255, 0.16) }
                }
                Text { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; text: "▶"; color: Theme.accent; font.pixelSize: 14 }
                MouseArea { anchors.fill: parent; onPressed: win.startSystemMove() }
            }
            Item {
                Layout.fillHeight: true
                Layout.maximumWidth: Math.max(80, win.width * 0.35)
                implicitWidth: titelText.implicitWidth
                Text {
                    id: titelText
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    text: player.titel || I18n.tr("Mini-Player")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 15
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
                    color: Theme.light ? "#ffffff" : Qt.rgba(1, 1, 1, 0.07)
                    border.color: linkFeld.activeFocus ? Theme.accent : Theme.hairline
                    border.width: linkFeld.activeFocus ? 2 : 1
                }
                onAccepted: {
                    if (player.oeffnen(text)) { text = ""; web.forceActiveFocus() }
                    else fehler.visible = true
                }
                onTextChanged: fehler.visible = false
                Accessible.name: I18n.tr("YouTube-Link oder Twitch-Kanal")
            }
            IconButton {
                visible: player.chatUrl !== ""
                icon: "chat"; iconSize: 16; width: 28; height: 28
                active: player.chatAn
                label: player.chatAn ? I18n.tr("Chat ausblenden") : I18n.tr("Chat einblenden")
                onClicked: {
                    player.chatUmschalten()
                    if (player.chatAn && win.height < 560) win.height = Math.min(Screen.desktopAvailableHeight - 40, win.height + 300)
                }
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
            color: "#d64545"
            font.family: Theme.fontFamily
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }

        // Video in einer Fläche wie die Inhalte der anderen Widgets
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: win.voll ? 0 : 12
            color: win.leer ? (Theme.light ? "#eef0f8" : Qt.rgba(1, 1, 1, 0.04)) : "#000000"
            border.color: "transparent"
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
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: "▶"; color: Theme.accent; opacity: 0.7; font.pixelSize: 30 }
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

        // Chat: Twitch-Pop-out-Chat bzw. YouTube-Live-Chat, mit Anmelden und Mitschreiben
        Rectangle {
            visible: win.chatZeigen
            Layout.fillWidth: true
            Layout.preferredHeight: Math.max(170, win.height * 0.46)
            Layout.maximumHeight: Math.max(170, win.height * 0.46)
            radius: 12
            color: Theme.light ? "#ffffff" : "#18181b"
            border.color: Theme.hairline
            clip: true

            WebEngineView {
                id: chatWeb
                anchors.fill: parent
                anchors.margins: 1
                profile: chatProfil
                readonly property string ziel: win.chatZeigen ? player.chatUrl : ""
                onZielChanged: if (ziel) url = ziel
                Component.onCompleted: if (ziel) url = ziel
                // „Anmelden“ öffnet bei Twitch/YouTube ein neues Fenster: hier im Chat-Bereich zeigen
                onNewWindowRequested: (req) => { chatWeb.url = req.requestedUrl }
                settings.focusOnNavigationEnabled: true
            }
            // Nach dem Anmelden (oder wenn man sich verklickt hat): zurück zum Chat
            Rectangle {
                visible: win.chatZeigen && chatWeb.url.toString().indexOf("/chat") < 0 && chatWeb.url.toString().indexOf("live_chat") < 0
                anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8
                height: 30; width: zurueckText.implicitWidth + 24; radius: 15
                color: Theme.accent
                Text { id: zurueckText; anchors.centerIn: parent; text: I18n.tr("Zurück zum Chat"); color: "white"; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: chatWeb.url = player.chatUrl }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Zurück zum Chat")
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
