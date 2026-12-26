import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtCore
import Creative
import "physik.js" as P

// Billard – 8-Ball im Aurora-Design: fliederblaues Tuch, weiße Bande, Hilfslinie mit Geisterkugel.
Window {
    id: win

    width: 1280
    height: 800
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: I18n.tr("Billard")
    color: "#eef0f8"

    readonly property color ink: "#1b1f3a"
    readonly property color muted: "#5a5f78"
    readonly property color accent: "#4f5be3"
    readonly property string font: Theme.fontFamily

    Settings {
        id: prefs
        category: "Billard"
        property string modus: "computer"       // computer | zweit | training
        property int stufe: 1                   // 0 leicht, 1 mittel, 2 schwer
        property bool hilfe: true               // Hilfslinie mit Geisterkugel
        property bool ton: true                 // Geräusche
        property int gespielt: 0
        property int gewonnen: 0
    }

    // ---- Spielstand ----------------------------------------------------------------------------
    property var st: P.neuesSpiel(prefs.modus, prefs.stufe)
    property int version: 0                     // erhöht sich bei jeder Änderung (für Bindungen)
    property var verlauf: []                    // für „Rückgängig“
    property real winkel: 0
    property real kraft: 0
    property real effet: 0                      // -1 Rückläufer … +1 Nachläufer
    property bool laedt: false                  // Maustaste/Leertaste gehalten
    property real ladeStart: 0
    property point maus: Qt.point(-1, -1)       // Mauszeiger in Tischkoordinaten (zum Legen)
    property bool computerZielt: false
    property real computerZielWinkel: 0
    property real computerKraft: 0

    readonly property bool menschDran: { version; return !P.computerDran(st) && st.phase !== "ende" }
    readonly property string phase: { version; return st.phase }

    function tr2(m) {
        if (!m || !m.t) return ""
        var s = I18n.tr(m.t)
        for (var i = 0; i < m.a.length; i++) s = s.replace("{" + i + "}", I18n.tr(String(m.a[i])))
        return s
    }
    // Damit tools/i18n.py alle Vorlagen aus physik.js findet:
    function _vorlagen() {
        return [I18n.tr("Freies Training – stoß einfach drauflos"), I18n.tr("Anstoß"),
                I18n.tr("Weiße versenkt – sie liegt wieder auf dem Kopfpunkt"), I18n.tr("Versenkt: {0}"),
                I18n.tr("Alle versenkt – neu aufgebaut"), I18n.tr("Die 8 beim Anstoß – sie kommt zurück auf den Fußpunkt"),
                I18n.tr("Die 8 sauber versenkt"), I18n.tr("Die 8 versenkt, aber mit Foul"), I18n.tr("Die 8 zu früh versenkt"),
                I18n.tr("Foul: {0} · Kugel in der Hand: {1}"), I18n.tr("Versenkt: {0} · Nächster Stoß: {1}"),
                I18n.tr("Anstoß ohne Versenken · Nächster Stoß: {0}"), I18n.tr("Nichts versenkt · Nächster Stoß: {0}"),
                I18n.tr("Weiße versenkt"), I18n.tr("Keine Kugel getroffen"), I18n.tr("Zuerst muss die 8 getroffen werden"),
                I18n.tr("Falsche Kugel zuerst getroffen"), I18n.tr("Die 8 darf nicht zuerst getroffen werden"),
                I18n.tr("Nach dem Treffer keine Bande berührt"), I18n.tr("Du"), I18n.tr("Computer"),
                I18n.tr("Spieler 1"), I18n.tr("Spieler 2")]
    }

    function neuesSpiel() {
        zielAnim.stop(); computerTimer.stop()
        st = P.neuesSpiel(prefs.modus, prefs.stufe)
        verlauf = []
        kraft = 0; effet = 0; laedt = false; computerZielt = false
        winkel = 0
        version++
        gezaehlt = false
        computerTimer.restart()
    }
    property bool gezaehlt: false

    function stoss(w, k) {
        if (st.phase !== "zielen") return
        if (!P.computerDran(st)) {
            var v = verlauf.slice(); v.push(JSON.stringify(st)); if (v.length > 30) v.shift(); verlauf = v
        }
        P.stossen(st, w, k, effet)
        kraft = 0; effet = 0
        version++
    }

    function rueckgaengig() {
        if (!verlauf.length || st.phase === "rollt") return
        zielAnim.stop(); computerTimer.stop(); computerZielt = false; kraft = 0
        var v = verlauf.slice()
        st = JSON.parse(v.pop())
        verlauf = v
        version++
    }

    Klaenge { id: klaenge; an: prefs.ton; arten: ["kugel", "bande", "stoss", "tasche"] }

    // Physik: mehrere kleine Schritte pro Bild, damit schnelle Kugeln nicht durcheinander „tunneln“
    FrameAnimation {
        running: win.phase === "rollt" || win.laedt
        onTriggered: {
            if (win.laedt) {
                var t = (Date.now() - win.ladeStart) / 1100
                win.kraft = Math.min(1, t)          // in gut einer Sekunde volle Kraft
            }
            if (win.st.phase === "rollt") {
                var dt = Math.min(frameTime, 0.05)
                var n = Math.max(4, Math.ceil(dt * 600))
                for (var i = 0; i < n; i++) P.schritt(win.st, dt / n)
                klaenge.abspielen(win.st)
                if (win.st.phase !== "rollt") { win.nachDemStoss() }
                win.version++
            }
        }
    }

    function nachDemStoss() {
        if (st.phase === "ende" && !gezaehlt) {
            gezaehlt = true
            if (st.modus === "computer") { prefs.gespielt++; if (st.sieger === 0) prefs.gewonnen++ }
        }
        computerTimer.restart()
    }

    // ---- Computergegner ------------------------------------------------------------------------
    Timer {
        id: computerTimer
        interval: 900
        onTriggered: {
            if (!P.computerDran(win.st)) return
            if (win.st.phase === "legen") { P.computerLegen(win.st); win.version++ }
            if (win.st.phase !== "zielen") return
            var s = P.computerStoss(win.st)
            win.computerZielWinkel = s.winkel
            win.computerKraft = s.kraft
            win.computerZielt = true
            zielAnim.from = win.winkel
            var d = s.winkel - win.winkel
            while (d > Math.PI) d -= 2 * Math.PI
            while (d < -Math.PI) d += 2 * Math.PI
            zielAnim.to = win.winkel + d
            zielAnim.restart()
        }
    }
    SequentialAnimation {
        id: zielAnim
        property alias from: dreh.from
        property alias to: dreh.to
        NumberAnimation { id: dreh; target: win; property: "winkel"; duration: 700; easing.type: Easing.InOutCubic }
        NumberAnimation { target: win; property: "kraft"; from: 0; to: win.computerKraft; duration: 450; easing.type: Easing.OutQuad }
        PauseAnimation { duration: 120 }
        ScriptAction { script: { win.computerZielt = false; win.stoss(win.computerZielWinkel, win.computerKraft) } }
    }

    Component.onCompleted: computerTimer.restart()

    // ---- Hintergrund (Aurora) ------------------------------------------------------------------
    Canvas {
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var c = getContext("2d")
            c.reset()
            c.fillStyle = "#eef0f8"; c.fillRect(0, 0, width, height)
            function blob(x, y, r, col) {
                var g = c.createRadialGradient(x, y, 0, x, y, r)
                g.addColorStop(0, col); g.addColorStop(1, "rgba(238,240,248,0)")
                c.fillStyle = g; c.fillRect(0, 0, width, height)
            }
            blob(width * 0.08, height * 0.1, width * 0.5, "rgba(227,230,255,1)")
            blob(width * 0.95, height * 0.08, width * 0.42, "rgba(243,228,255,1)")
            blob(width * 0.6, height * 1.05, width * 0.5, "rgba(255,227,214,1)")
        }
    }

    // ---- Kopfleiste ----------------------------------------------------------------------------
    Rectangle {
        id: kopf
        width: parent.width; height: 64
        color: Qt.rgba(1, 1, 1, 0.85)
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08) }
        Row {
            anchors.left: parent.left; anchors.leftMargin: 24; anchors.verticalCenter: parent.verticalCenter
            spacing: 14
            Image { source: "billard-symbol.svg"; width: 36; height: 36; sourceSize: Qt.size(72, 72); anchors.verticalCenter: parent.verticalCenter }
            Text { text: I18n.tr("Billard"); color: win.ink; font.family: win.font; font.pixelSize: 18; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                radius: height / 2; height: 26; width: chip.implicitWidth + 20; color: "#eceef8"
                Text {
                    id: chip; anchors.centerIn: parent
                    text: prefs.modus === "training" ? I18n.tr("Freies Training")
                        : prefs.modus === "zweit" ? I18n.tr("8-Ball · zu zweit an einem PC")
                        : I18n.tr("8-Ball · gegen den Computer") + " · " + [I18n.tr("Leicht"), I18n.tr("Mittel"), I18n.tr("Schwer")][prefs.stufe]
                    color: win.accent; font.family: win.font; font.pixelSize: 13; font.weight: Font.DemiBold
                }
            }
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            KnopfHell { text: prefs.ton ? I18n.tr("Ton an") : I18n.tr("Ton aus"); onClicked: prefs.ton = !prefs.ton }
            KnopfHell { text: I18n.tr("Neues Spiel"); onClicked: win.neuesSpiel() }
            KnopfHell { text: I18n.tr("Rückgängig"); enabled: win.verlauf.length > 0 && win.phase !== "rollt"; onClicked: win.rueckgaengig() }
            KnopfHell {
                id: menueKnopf
                symbol: true; text: I18n.tr("Einstellungen")
                onClicked: menue.open()
                Menu {
                    id: menue
                    y: menueKnopf.height + 6
                    MenuItem { text: I18n.tr("Gegen den Computer – Leicht"); checkable: true; checked: prefs.modus === "computer" && prefs.stufe === 0; onTriggered: { prefs.modus = "computer"; prefs.stufe = 0; win.neuesSpiel() } }
                    MenuItem { text: I18n.tr("Gegen den Computer – Mittel"); checkable: true; checked: prefs.modus === "computer" && prefs.stufe === 1; onTriggered: { prefs.modus = "computer"; prefs.stufe = 1; win.neuesSpiel() } }
                    MenuItem { text: I18n.tr("Gegen den Computer – Schwer"); checkable: true; checked: prefs.modus === "computer" && prefs.stufe === 2; onTriggered: { prefs.modus = "computer"; prefs.stufe = 2; win.neuesSpiel() } }
                    MenuItem { text: I18n.tr("Zu zweit an einem PC"); checkable: true; checked: prefs.modus === "zweit"; onTriggered: { prefs.modus = "zweit"; win.neuesSpiel() } }
                    MenuItem { text: I18n.tr("Freies Training"); checkable: true; checked: prefs.modus === "training"; onTriggered: { prefs.modus = "training"; win.neuesSpiel() } }
                    MenuSeparator {}
                    MenuItem { text: I18n.tr("Hilfslinie anzeigen"); checkable: true; checked: prefs.hilfe; onTriggered: prefs.hilfe = !prefs.hilfe }
                }
            }
        }
    }

    // ---- Spielerkarten -------------------------------------------------------------------------
    Item {
        id: spielerLeiste
        y: kopf.height; width: parent.width; height: 70
        SpielerKarte {
            anchors.left: parent.left; anchors.leftMargin: 24; anchors.verticalCenter: parent.verticalCenter
            spieler: 0; spiel: win.st; version: win.version; links: true
            name: prefs.modus === "computer" ? I18n.tr("Du") : I18n.tr("Spieler 1")
            kuerzel: prefs.modus === "computer" ? I18n.tr("DU") : "S1"
            visible: prefs.modus !== "training"
        }
        Text {
            anchors.centerIn: parent
            width: parent.width - 2 * 360
            horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
            text: { win.version; return win.tr2(win.st.meldung) }
            color: win.muted; font.family: win.font; font.pixelSize: 14
        }
        SpielerKarte {
            anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter
            spieler: 1; spiel: win.st; version: win.version; links: false
            name: prefs.modus === "computer" ? I18n.tr("Computer") : I18n.tr("Spieler 2")
            kuerzel: prefs.modus === "computer" ? "PC" : "S2"
            computer: prefs.modus === "computer"
            stufe: prefs.modus === "computer" ? [I18n.tr("Leicht"), I18n.tr("Mittel"), I18n.tr("Schwer")][prefs.stufe] : ""
            visible: prefs.modus !== "training"
        }
    }

    // ---- Tisch ---------------------------------------------------------------------------------
    Item {
        id: buehne
        anchors.top: spielerLeiste.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: seite.left
        anchors.margins: 16; anchors.bottomMargin: 40

        Item {
            id: tisch
            // Bande 40 rund um die Spielfläche 1000 × 500
            width: 1080; height: 580
            anchors.centerIn: parent
            scale: Math.min(buehne.width / width, buehne.height / height)

            Rectangle {
                anchors.fill: parent
                radius: 36
                gradient: Gradient {
                    GradientStop { position: 0; color: "#ffffff" }
                    GradientStop { position: 1; color: "#e6e9fa" }
                }
                border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.18); border.width: 1
            }
            Rectangle {     // weicher Schatten unter dem Tisch
                z: -1; anchors.fill: parent; anchors.topMargin: 18; anchors.leftMargin: 10; anchors.rightMargin: 10; anchors.bottomMargin: -14
                radius: 40; color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.12)
            }

            // Tuch (einmal gezeichnet)
            Canvas {
                id: tuch
                x: 40; y: 40; width: 1000; height: 500
                onPaint: {
                    var c = getContext("2d")
                    c.reset()
                    var g = c.createRadialGradient(500, 200, 30, 500, 250, 620)
                    g.addColorStop(0, "#a9b8f6"); g.addColorStop(0.55, "#8c9ef0"); g.addColorStop(1, "#7488e6")
                    c.fillStyle = g
                    c.beginPath(); c.roundedRect(0, 0, 1000, 500, 14, 14); c.fill()
                    // innerer Bandenrand
                    c.lineWidth = 6; c.strokeStyle = "#8597ec"
                    c.beginPath(); c.roundedRect(3, 3, 994, 494, 12, 12); c.stroke()
                    c.strokeStyle = "rgba(255,255,255,0.22)"; c.lineWidth = 2
                    c.beginPath(); c.moveTo(250, 0); c.lineTo(250, 500); c.stroke()
                    c.fillStyle = "rgba(255,255,255,0.3)"
                    c.beginPath(); c.arc(250, 250, 5, 0, Math.PI * 2); c.fill()
                    c.beginPath(); c.arc(750, 250, 5, 0, Math.PI * 2); c.fill()
                }
            }
            // Taschen
            Repeater {
                model: [[44, 44], [540, 34], [1036, 44], [44, 536], [540, 546], [1036, 536]]
                Rectangle {
                    x: modelData[0] - 23; y: modelData[1] - 23; width: 46; height: 46; radius: 23
                    color: "#1b1f3a"
                    border.color: "#c9cff5"; border.width: 3
                }
            }

            // Kugeln, Hilfslinie und Queue (jedes Bild neu)
            Canvas {
                id: spielfeld
                x: 40; y: 40; width: 1000; height: 500
                renderTarget: Canvas.FramebufferObject
                property int v: win.version
                property real w: win.winkel
                property real k: win.kraft
                property real e: win.effet
                property point m: win.maus
                property bool h: prefs.hilfe
                onVChanged: requestPaint()
                onWChanged: requestPaint()
                onKChanged: requestPaint()
                onMChanged: requestPaint()
                onHChanged: requestPaint()
                onPaint: win.zeichne(getContext("2d"))
            }

            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton
                cursorShape: win.phase === "legen" && win.menschDran ? Qt.OpenHandCursor : Qt.CrossCursor
                function feld(mx, my) { return Qt.point(mx - 40, my - 40) }
                onPositionChanged: (mouse) => {
                    var p = feld(mouse.x, mouse.y)
                    win.maus = p
                    if (!win.menschDran || win.st.phase !== "zielen") return
                    var w = P.weisse(win.st)
                    if (Math.abs(p.x - w.x) + Math.abs(p.y - w.y) > 4) win.winkel = Math.atan2(p.y - w.y, p.x - w.x)
                }
                onPressed: (mouse) => {
                    if (!win.menschDran) return
                    if (win.st.phase === "legen") {
                        var p = feld(mouse.x, mouse.y)
                        if (P.weisseLegen(win.st, p.x, p.y)) win.version++
                        return
                    }
                    if (win.st.phase !== "zielen") return
                    win.laedt = true; win.ladeStart = Date.now(); win.kraft = 0
                }
                onReleased: {
                    if (!win.laedt) return
                    win.laedt = false
                    if (win.kraft > 0.03) win.stoss(win.winkel, win.kraft)
                    else win.kraft = 0
                }
                onExited: win.maus = Qt.point(-1, -1)
            }

        }
        // Hinweis unter dem Tisch
        Text {
            anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: -30
                text: win.phase === "ende" || win.phase === "rollt" ? ""
                : !win.menschDran ? I18n.tr("Der Computer überlegt …")
                    : win.phase === "legen" ? I18n.tr("Kugel in der Hand: klick auf den Tisch, um die Weiße hinzulegen")
                    : win.phase === "zielen" ? I18n.tr("Zielen mit der Maus · gedrückt halten für Kraft, loslassen zum Stoßen")
                    : ""
                color: win.muted; font.family: win.font; font.pixelSize: 13
        }
    }

    // ---- Kraft und Effet ------------------------------------------------------------------------
    Column {
        id: seite
        anchors.right: parent.right; anchors.rightMargin: 24
        anchors.verticalCenter: buehne.verticalCenter
        width: 64; spacing: 10
        Text { text: I18n.tr("Kraft"); color: win.muted; font.family: win.font; font.pixelSize: 12; font.bold: true; anchors.horizontalCenter: parent.horizontalCenter }
        Rectangle {
            width: 18; height: Math.max(160, buehne.height * 0.55); radius: 9; color: "#dfe2f0"; clip: true
            anchors.horizontalCenter: parent.horizontalCenter
            Rectangle {
                anchors.bottom: parent.bottom; width: parent.width; radius: 9
                height: parent.height * win.kraft
                gradient: Gradient {
                    GradientStop { position: 0; color: "#ff9e8c" }
                    GradientStop { position: 0.4; color: "#8b5cf6" }
                    GradientStop { position: 1; color: "#4f5be3" }
                }
            }
        }
        Text { text: Math.round(win.kraft * 100) + " %"; color: win.ink; font.family: win.font; font.pixelSize: 14; font.bold: true; anchors.horizontalCenter: parent.horizontalCenter }
        Item { width: 1; height: 12 }
        Text { text: I18n.tr("Effet"); color: win.muted; font.family: win.font; font.pixelSize: 12; font.bold: true; anchors.horizontalCenter: parent.horizontalCenter }
        Rectangle {
            id: effetKugel
            width: 56; height: 56; radius: 28; color: "#f7f5ef"
            border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.15); border.width: 1
            anchors.horizontalCenter: parent.horizontalCenter
            Accessible.role: Accessible.Slider
            Accessible.name: I18n.tr("Effet: oben Nachläufer, unten Rückläufer")
            Rectangle { anchors.centerIn: parent; width: parent.width - 16; height: 1; color: Qt.rgba(0, 0, 0, 0.12) }
            Rectangle {
                width: 12; height: 12; radius: 6; color: win.accent
                x: parent.width / 2 - 6; y: parent.height / 2 - 6 - win.effet * 18
            }
            MouseArea {
                anchors.fill: parent
                function setze(my) { win.effet = Math.max(-1, Math.min(1, (parent.height / 2 - my) / 18)) }
                onPressed: (mouse) => setze(mouse.y)
                onPositionChanged: (mouse) => { if (pressed) setze(mouse.y) }
                onDoubleClicked: win.effet = 0
            }
        }
        Text {
            width: parent.width + 24; anchors.horizontalCenter: parent.horizontalCenter
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            text: win.effet > 0.15 ? I18n.tr("Nachläufer") : win.effet < -0.15 ? I18n.tr("Rückläufer") : I18n.tr("Mitte")
            color: win.muted; font.family: win.font; font.pixelSize: 11
        }
    }

    // ---- Spielende ------------------------------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        visible: win.phase === "ende"
        color: Qt.rgba(238 / 255, 240 / 255, 248 / 255, 0.6)
        MouseArea { anchors.fill: parent }
        Rectangle {
            anchors.centerIn: parent
            width: 420; height: endeSpalte.implicitHeight + 56; radius: 24
            color: "#ffffff"; border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.2)
            Column {
                id: endeSpalte
                anchors.centerIn: parent; width: parent.width - 56; spacing: 12
                Text {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                    text: { win.version
                        if (win.st.modus === "computer") return win.st.sieger === 0 ? I18n.tr("Gewonnen!") : I18n.tr("Der Computer gewinnt")
                        return win.st.sieger === 0 ? I18n.tr("Spieler 1 gewinnt!") : I18n.tr("Spieler 2 gewinnt!") }
                    color: win.ink; font.family: win.font; font.pixelSize: 26; font.bold: true
                }
                Text {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                    text: { win.version; return win.tr2(win.st.meldung) }
                    color: win.muted; font.family: win.font; font.pixelSize: 15
                }
                Text {
                    visible: win.st.modus === "computer"
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: I18n.tr("Gegen den Computer: {0} von {1} Spielen gewonnen").replace("{0}", prefs.gewonnen).replace("{1}", prefs.gespielt)
                    color: win.muted; font.family: win.font; font.pixelSize: 13
                }
                KnopfHell { anchors.horizontalCenter: parent.horizontalCenter; text: I18n.tr("Neues Spiel"); haupt: true; onClicked: win.neuesSpiel() }
            }
        }
    }

    // ---- Tastatur -------------------------------------------------------------------------------
    Item {
        focus: true
        Keys.onPressed: (event) => {
            if (!win.menschDran || win.st.phase !== "zielen") return
            var fein = (event.modifiers & Qt.ShiftModifier) ? 0.002 : 0.012
            if (event.key === Qt.Key_Left) { win.winkel -= fein; event.accepted = true }
            else if (event.key === Qt.Key_Right) { win.winkel += fein; event.accepted = true }
            else if (event.key === Qt.Key_Up) { win.effet = Math.min(1, win.effet + 0.25); event.accepted = true }
            else if (event.key === Qt.Key_Down) { win.effet = Math.max(-1, win.effet - 0.25); event.accepted = true }
            else if (event.key === Qt.Key_Space && !event.isAutoRepeat) { win.laedt = true; win.ladeStart = Date.now(); event.accepted = true }
        }
        Keys.onReleased: (event) => {
            if (event.key === Qt.Key_Space && !event.isAutoRepeat && win.laedt) {
                win.laedt = false
                if (win.kraft > 0.03) win.stoss(win.winkel, win.kraft)
                event.accepted = true
            }
        }
    }

    // ---- Zeichnen -------------------------------------------------------------------------------
    readonly property var farben: ["#f7f5ef", "#f2c12e", "#2459d6", "#d63a2f", "#6b3fa0", "#f07c1e", "#1c8a4e", "#8a2430", "#151515"]

    function kugelFarbe(n) { return n === 0 ? farben[0] : n === 8 ? farben[8] : farben[((n - 1) % 8) + 1] }

    function zeichneKugel(c, x, y, n, alpha) {
        var R = P.R
        c.save()
        c.globalAlpha = alpha === undefined ? 1 : alpha
        // Schatten
        c.fillStyle = "rgba(30,36,110,0.28)"
        c.beginPath(); c.ellipse(x - R + 2, y - R + 4, 2 * R, 2 * R); c.fill()
        // Grundfarbe
        c.beginPath(); c.arc(x, y, R, 0, Math.PI * 2); c.closePath()
        c.fillStyle = n > 8 ? "#f7f5ef" : kugelFarbe(n)
        c.fill()
        if (n > 8) {     // Halbe: farbiges Band
            c.save(); c.clip()
            c.fillStyle = kugelFarbe(n); c.fillRect(x - R, y - R * 0.52, 2 * R, R * 1.04)
            c.restore()
        }
        // Rundung und Glanz
        var g = c.createRadialGradient(x - R * 0.35, y - R * 0.4, R * 0.1, x, y, R)
        g.addColorStop(0, "rgba(255,255,255,0.75)"); g.addColorStop(0.35, "rgba(255,255,255,0.05)")
        g.addColorStop(1, "rgba(0,0,30,0.32)")
        c.fillStyle = g
        c.beginPath(); c.arc(x, y, R, 0, Math.PI * 2); c.fill()
        if (n > 0) {
            c.fillStyle = "#ffffff"
            c.beginPath(); c.arc(x, y, R * 0.48, 0, Math.PI * 2); c.fill()
            c.fillStyle = "#151515"
            c.font = "bold 8px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle"
            c.fillText(String(n), x, y + 0.5)
        }
        c.restore()
    }

    function zeichne(c) {
        c.reset()
        var st = win.st, R = P.R
        var w = P.weisse(st)
        var zielen = st.phase === "zielen" && (win.menschDran || win.computerZielt)
        // Hilfslinie
        if (zielen && !w.drin && (prefs.hilfe || win.computerZielt)) {
            var h = P.hilfslinie(st, win.winkel, win.kraft)
            c.save()
            c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,0.9)"
            c.setLineDash ? c.setLineDash([10, 8]) : null
            c.beginPath(); c.moveTo(h.weg[0][0], h.weg[0][1])
            for (var i = 1; i < h.weg.length; i++) c.lineTo(h.weg[i][0], h.weg[i][1])
            c.stroke()
            if (c.setLineDash) c.setLineDash([])
            if (h.geist) {
                var gx = h.geist[0], gy = h.geist[1]
                var farbe = h.erlaubt ? "rgba(255,255,255,0.95)" : "rgba(255,158,140,1)"
                // Geisterkugel: hier berührt die Weiße die Zielkugel
                c.strokeStyle = farbe; c.lineWidth = 2
                c.beginPath(); c.arc(gx, gy, R, 0, Math.PI * 2); c.stroke()
                c.fillStyle = h.erlaubt ? "rgba(255,255,255,0.18)" : "rgba(255,158,140,0.22)"
                c.fill()
                // Laufweg der getroffenen Kugel
                var zk = st.kugeln.filter(function (k) { return k.n === h.kugel })[0]
                var lang = Math.max(14, Math.min(40 + 230 * h.kugelRichtung[2], h.kugelFrei))
                c.lineWidth = 3; c.strokeStyle = farbe
                c.beginPath(); c.moveTo(zk.x, zk.y); c.lineTo(zk.x + h.kugelRichtung[0] * lang, zk.y + h.kugelRichtung[1] * lang); c.stroke()
                // Pfeilspitze
                var ax = zk.x + h.kugelRichtung[0] * lang, ay = zk.y + h.kugelRichtung[1] * lang
                var a = Math.atan2(h.kugelRichtung[1], h.kugelRichtung[0])
                c.beginPath(); c.moveTo(ax, ay)
                c.lineTo(ax - Math.cos(a - 0.45) * 12, ay - Math.sin(a - 0.45) * 12)
                c.lineTo(ax - Math.cos(a + 0.45) * 12, ay - Math.sin(a + 0.45) * 12)
                c.closePath(); c.fillStyle = farbe; c.fill()
                // Ablenkung der Weißen
                if (h.weissRichtung[2] > 0.05) {
                    var wl = 20 + 110 * h.weissRichtung[2]
                    c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,0.55)"
                    c.beginPath(); c.moveTo(gx, gy); c.lineTo(gx + h.weissRichtung[0] * wl, gy + h.weissRichtung[1] * wl); c.stroke()
                }
            }
            c.restore()
        }
        // Kugeln
        for (var j = 0; j < st.kugeln.length; j++) {
            var k = st.kugeln[j]
            if (k.drin) continue
            if (k.n === 0 && st.phase === "legen" && win.menschDran) continue
            zeichneKugel(c, k.x, k.y, k.n)
        }
        // Kugel in der Hand
        if (st.phase === "legen" && win.menschDran) {
            var mx = win.maus.x, my = win.maus.y
            if (mx >= 0) {
                var ok = P.legenErlaubt(st, mx, my)
                zeichneKugel(c, mx, my, 0, ok ? 0.95 : 0.45)
                if (!ok) { c.strokeStyle = "rgba(255,158,140,1)"; c.lineWidth = 2; c.beginPath(); c.arc(mx, my, R + 3, 0, Math.PI * 2); c.stroke() }
            }
        }
        // Queue
        if (zielen && !w.drin) {
            var ab = R + 8 + win.kraft * 70
            var dx = Math.cos(win.winkel), dy = Math.sin(win.winkel)
            var sx = w.x - dx * ab, sy = w.y - dy * ab
            var ex = w.x - dx * (ab + 440), ey = w.y - dy * (ab + 440)
            c.save()
            c.lineCap = "round"
            c.strokeStyle = "rgba(30,36,110,0.22)"; c.lineWidth = 11
            c.beginPath(); c.moveTo(sx + 3, sy + 6); c.lineTo(ex + 3, ey + 6); c.stroke()
            var g2 = c.createLinearGradient(sx, sy, ex, ey)
            g2.addColorStop(0, "#4f5be3"); g2.addColorStop(0.025, "#4f5be3"); g2.addColorStop(0.03, "#ffffff")
            g2.addColorStop(0.4, "#fff6ea"); g2.addColorStop(1, "#c9b8f6")
            c.strokeStyle = g2; c.lineWidth = 9
            c.beginPath(); c.moveTo(sx, sy); c.lineTo(ex, ey); c.stroke()
            c.restore()
        }
    }
}
