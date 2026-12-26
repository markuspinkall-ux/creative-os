import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtCore
import Creative
import "spiel.js" as S
import "kurse.js" as K

// Minigolf – zu zweit abwechselnd, vier Kurse mit je 9 Bahnen, im Aurora-Garten-Design.
Window {
    id: win

    width: 1280
    height: 800
    minimumWidth: 960
    minimumHeight: 640
    visible: true
    title: I18n.tr("Minigolf")
    color: "#eef0f8"

    readonly property color ink: "#1b1f3a"
    readonly property color muted: "#5a5f78"
    readonly property color accent: "#4f5be3"
    readonly property string font: Theme.fontFamily
    readonly property var ballFarben: ["#ffffff", "#ffd34d", "#ff9e8c", "#5ec9a6", "#8b5cf6"]

    Settings {
        id: prefs
        category: "Minigolf"
        property string name1: ""
        property string name2: ""
        property int farbe1: 0
        property int farbe2: 1
        property string reihenfolge: "schlag"   // schlag | bahn
        property int anzahl: 2                  // 1 = allein, 2 = zu zweit
        property bool ton: true                 // Geräusche
        property string kurs: "garten"
        property string bestwerte: "{}"         // { kurs: niedrigste Gesamtzahl }
    }

    property string ansicht: "start"            // start | spiel
    property bool neuerBestwert: false
    // Kamera für große Bahnen (Weltkoordinaten der Bildmitte)
    readonly property var groesse: { win.version; return win.st ? (S.aktuelleBahn(win.st).groesse || [880, 600]) : [880, 600] }
    readonly property real sichtB: bahnRahmen.width - 24
    readonly property real sichtH: bahnRahmen.height - 76
    readonly property real grundZoom: Math.min(sichtB / 880, sichtH / 600)
    readonly property real ganzZoom: Math.min(sichtB / groesse[0], sichtH / groesse[1])
    readonly property bool grosseBahn: ganzZoom < grundZoom * 0.98
    property bool uebersicht: false
    readonly property real zoomZiel: grosseBahn && !uebersicht ? grundZoom : ganzZoom
    property real zoom: 1
    property real camX: 440
    property real camY: 300
    readonly property bool zuZweit: { win.version; return win.st ? win.st.spieler.length > 1 : prefs.anzahl > 1 }
    property var st: null
    property int version: 0
    property real zeit: 0
    // Zielen
    property bool zielt: false
    property point zugStart: Qt.point(0, 0)
    property point zugJetzt: Qt.point(0, 0)
    readonly property real zielKraft: zielt ? Math.min(1, Math.hypot(zugJetzt.x - zugStart.x, zugJetzt.y - zugStart.y) / 190) : 0
    readonly property real zielWinkel: Math.atan2(zugStart.y - zugJetzt.y, zugStart.x - zugJetzt.x)

    function kursNach(id) { for (var i = 0; i < K.KURSE.length; i++) if (K.KURSE[i].id === id) return K.KURSE[i]; return K.KURSE[0] }
    function bestwert(id) { try { var b = JSON.parse(prefs.bestwerte); return b[id] || 0 } catch (e) { return 0 } }
    function tr2(m) {
        if (!m || !m.t) return ""
        var s = I18n.tr(m.t)
        for (var i = 0; i < m.a.length; i++) s = s.replace("{" + i + "}", I18n.tr(String(m.a[i])))
        return s
    }
    // Damit tools/i18n.py alle Vorlagen aus spiel.js findet:
    function _vorlagen() {
        return [I18n.tr("Ins Wasser – 1 Strafschlag"),
                I18n.tr("Vom Schwarzen Loch verschluckt – 1 Strafschlag"), I18n.tr("{0}: {1} – {2} Schläge"),
                I18n.tr("{0}: höchstens {1} Schläge pro Bahn"), I18n.tr("Ass!"), I18n.tr("Eagle!"), I18n.tr("Birdie!"),
                I18n.tr("Par"), I18n.tr("Bogey"), I18n.tr("eingelocht"),
                // Kurse aus kurse.js
                I18n.tr("Blütengarten"),
                I18n.tr("Windmühlen, Sand und ein Teich – zum Einspielen"),
                I18n.tr("Leicht"),
                I18n.tr("Strand"),
                I18n.tr("Dünen bremsen, Wellen schieben den Ball hin und her"),
                I18n.tr("Mittel"),
                I18n.tr("Eiswelt"),
                I18n.tr("Glatt wie Glas – der Ball rutscht fast ewig weiter"),
                I18n.tr("Schwer"),
                I18n.tr("Weltraum"),
                I18n.tr("Planeten ziehen den Ball mit ihrer Schwerkraft an"),
                I18n.tr("Abenteuerpark"), I18n.tr("Neun große Bahnen über mehrere Bildschirme – die Kamera folgt dem Ball"), I18n.tr("Riesig"),
                I18n.tr("Knifflig")]
    }

    // Ziel der Kamera: rollender Ball, sonst der Ball, der dran ist
    function kameraZiel() {
        var b = S.aktuelleBahn(st), ziel = null
        st.spieler.forEach(function (s) { if (s.aufBahn && !s.fertig && (s.vx !== 0 || s.vy !== 0) && !ziel) ziel = [s.x, s.y] })
        if (!ziel) { var s0 = st.spieler[st.dran]; ziel = s0 && s0.aufBahn && !s0.fertig ? [s0.x, s0.y] : b.abschlag }
        return ziel
    }
    function kameraNachfuehren(dt, sofort) {
        if (!st) return
        var z = kameraZiel(), f = sofort ? 1 : Math.min(1, dt * 3.2)
        zoom += (zoomZiel - zoom) * (sofort ? 1 : Math.min(1, dt * 5))
        // halbe Sicht in Weltkoordinaten; Kamera so begrenzen, dass die Bahn den Rahmen füllt
        var hb = sichtB / 2 / zoom, hh = sichtH / 2 / zoom, W = groesse[0], H = groesse[1]
        var zx = W <= 2 * hb ? W / 2 : Math.max(hb, Math.min(W - hb, z[0]))
        var zy = H <= 2 * hh ? H / 2 : Math.max(hh, Math.min(H - hh, z[1]))
        camX += (zx - camX) * f; camY += (zy - camY) * f
    }
    function bahnZeigen() {
        // große Bahn: kurz die ganze Bahn zeigen, dann zum Ball fliegen
        uebersicht = grosseBahn
        zoom = ganzZoom; camX = groesse[0] / 2; camY = groesse[1] / 2
        if (grosseBahn) vorschauTimer.restart()
    }

    function rundeStarten() {
        var kurs = kursNach(prefs.kurs)
        var n1 = prefs.name1.trim() || I18n.tr("Spieler 1"), n2 = prefs.name2.trim() || I18n.tr("Spieler 2")
        if (prefs.anzahl === 1)
            st = S.neueRunde(kurs, [prefs.name1.trim() || I18n.tr("Du")], [ballFarben[prefs.farbe1]], "bahn")
        else
            st = S.neueRunde(kurs, [n1, n2], [ballFarben[prefs.farbe1], ballFarben[prefs.farbe2]], prefs.reihenfolge)
        neuerBestwert = false
        version++
        bahnZeigen()
        zielt = false
        ansicht = "spiel"
        version++
        bahnBild.requestPaint()
    }

    function naechsteBahn() {
        bahnEndeTimer.stop()
        S.naechsteBahn(st)
        version++
        if (st.phase !== "ende") bahnZeigen()
        if (st.phase === "ende") {
            var gesamt = st.spieler.map(function (s) { return S.summe(s) })
            var b = {}
            try { b = JSON.parse(prefs.bestwerte) } catch (e) {}
            var min = Math.min.apply(null, gesamt)
            neuerBestwert = !b[st.kurs.id] || min < b[st.kurs.id]
            if (neuerBestwert) { b[st.kurs.id] = min; prefs.bestwerte = JSON.stringify(b) }
        }
        version++
        bahnBild.requestPaint()
    }

    Klaenge { id: klaenge; an: prefs.ton; arten: ["schlag", "wand", "ball", "pilz", "loch", "wasser", "sog", "portal"] }

    // Physik: mehrere kleine Schritte pro Bild; läuft auch, damit sich Windmühlen und Wellen bewegen
    FrameAnimation {
        running: win.ansicht === "spiel" && win.st !== null && win.visible
        onTriggered: {
            var dt = Math.min(frameTime, 0.05)
            win.zeit += dt
            var vorher = win.st.phase
            var n = Math.max(3, Math.ceil(dt * 360))
            for (var i = 0; i < n; i++) S.schritt(win.st, dt / n)
            klaenge.abspielen(win.st)
            if (win.st.phase === "zielen" || vorher === "rollt" || win.st.phase === "rollt") win.version++
            if (vorher !== "bahnEnde" && win.st.phase === "bahnEnde") bahnEndeTimer.restart()
            win.kameraNachfuehren(dt)
            spielfeld.requestPaint()
        }
    }
    Timer { id: bahnEndeTimer; interval: 3200; onTriggered: win.naechsteBahn() }
    Timer { id: vorschauTimer; interval: 1700; onTriggered: win.uebersicht = false }

    // ---- Hintergrund ----------------------------------------------------------------------------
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
            blob(width * 0.5, height * 1.05, width * 0.5, "rgba(255,227,214,1)")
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
            Image { source: "minigolf-symbol.svg"; width: 36; height: 36; sourceSize: Qt.size(72, 72); anchors.verticalCenter: parent.verticalCenter }
            Text { text: I18n.tr("Minigolf"); color: win.ink; font.family: win.font; font.pixelSize: 18; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
            Rectangle {
                visible: win.ansicht === "spiel" && win.st !== null
                anchors.verticalCenter: parent.verticalCenter
                radius: height / 2; height: 26; width: chip.implicitWidth + 20; color: "#eceef8"
                Text {
                    id: chip; anchors.centerIn: parent
                    text: { win.version; if (!win.st) return ""
                        var b = S.aktuelleBahn(win.st)
                        return I18n.tr(win.st.kurs.name) + " · " + I18n.tr("Bahn {0} von {1}").replace("{0}", win.st.bahn + 1).replace("{1}", win.st.kurs.bahnen.length)
                               + " · " + I18n.tr("Par") + " " + b.par }
                    color: win.accent; font.family: win.font; font.pixelSize: 13; font.weight: Font.DemiBold
                }
            }
        }
        Row {
            visible: win.ansicht === "spiel"
            anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            KnopfHell { text: prefs.ton ? I18n.tr("Ton an") : I18n.tr("Ton aus"); onClicked: prefs.ton = !prefs.ton }
            KnopfHell { text: I18n.tr("Kurs wechseln"); onClicked: { bahnEndeTimer.stop(); win.ansicht = "start" } }
            KnopfHell { text: I18n.tr("Neue Runde"); onClicked: { bahnEndeTimer.stop(); win.rundeStarten() } }
        }
    }

    // =============================================================================================
    // Startbildschirm: Kurs, Spieler, Reihenfolge
    // =============================================================================================
    Flickable {
        id: startSeite
        visible: win.ansicht === "start"
        anchors.top: kopf.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        contentHeight: startSpalte.implicitHeight + 64
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: startSpalte
            x: 40; y: 32
            width: startSeite.width - 80
            spacing: 22

            Column {
                spacing: 6
                Text { text: I18n.tr("MINIGOLF · ALLEIN ODER ZU ZWEIT"); color: win.accent; font.family: win.font; font.pixelSize: 13; font.bold: true; font.letterSpacing: 1 }
                Text { text: prefs.anzahl === 1 ? I18n.tr("Wo spielst du heute?") : I18n.tr("Wo spielt ihr heute?"); color: win.ink; font.family: win.font; font.pixelSize: 40; font.bold: true }
            }

            Grid {
                id: kursGitter
                width: parent.width
                columns: width > 1150 ? 5 : 3
                spacing: 18
                Repeater {
                    model: K.KURSE
                    Rectangle {
                        id: karte
                        readonly property bool gewaehlt: prefs.kurs === modelData.id
                        width: (kursGitter.width - (kursGitter.columns - 1) * 18) / kursGitter.columns
                        height: 150 + info.implicitHeight + 34
                        radius: 24
                        color: "#ffffff"
                        border.color: gewaehlt ? win.accent : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.1)
                        border.width: gewaehlt ? 3 : 1
                        clip: true
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: I18n.tr(modelData.name)
                        Accessible.checked: gewaehlt
                        Keys.onSpacePressed: prefs.kurs = modelData.id
                        Canvas {
                            id: vorschau
                            x: karte.border.width; y: karte.border.width
                            width: parent.width - 2 * karte.border.width; height: 150
                            onWidthChanged: requestPaint()
                            onPaint: {
                                var c = getContext("2d"); c.reset()
                                var b = modelData.bahnen[modelData.id === "garten" ? 2 : modelData.id === "strand" ? 7 : modelData.id === "eis" ? 3 : modelData.id === "park" ? 1 : 8]
                                var gw = (b.groesse || [880, 600])[0], gh = (b.groesse || [880, 600])[1]
                                var sk = Math.min(width / gw, height / gh) * 1.05
                                c.fillStyle = modelData.farben.grund; c.fillRect(0, 0, width, height)
                                c.save(); c.translate((width - gw * sk) / 2, (height - gh * sk) / 2); c.scale(sk, sk)
                                win.zeichneBahn(c, modelData, b, false)
                                c.restore()
                            }
                        }
                        Column {
                            id: info
                            x: 18; y: 150 + 14; width: parent.width - 36; spacing: 5
                            Text { text: I18n.tr(modelData.name); color: win.ink; font.family: win.font; font.pixelSize: 18; font.bold: true }
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: I18n.tr(modelData.text); color: win.muted; font.family: win.font; font.pixelSize: 13 }
                            Text {
                                text: { var bw = win.bestwert(modelData.id)
                                    return I18n.tr(modelData.stufe) + " · " + (bw ? I18n.tr("Bestwert {0}").replace("{0}", bw) : I18n.tr("noch nicht gespielt")) }
                                color: modelData.id === "garten" ? "#1c7a52" : modelData.id === "strand" ? "#b85a1f" : modelData.id === "eis" ? "#2459d6" : modelData.id === "park" ? "#1f6f7a" : "#6b3fa0"
                                font.family: win.font; font.pixelSize: 12; font.bold: true
                            }
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: prefs.kurs = modelData.id; onDoubleClicked: { prefs.kurs = modelData.id; win.rundeStarten() } }
                        Rectangle { visible: karte.activeFocus; anchors.fill: parent; anchors.margins: -4; radius: 28; color: "transparent"; border.color: win.accent; border.width: 2 }
                    }
                }
            }

            Row {
                width: parent.width
                spacing: 18
                Rectangle {
                    width: parent.width - 18 - 420; height: 220; radius: 24
                    color: Qt.rgba(1, 1, 1, 0.92); border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
                    Column {
                        x: 24; y: 22; width: parent.width - 48; spacing: 14
                        Item {
                            width: parent.width; height: 34
                            Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Wer spielt mit?"); color: win.ink; font.family: win.font; font.pixelSize: 16; font.bold: true }
                            // Allein | Zu zweit
                            Rectangle {
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                width: wahlZeile.implicitWidth + 8; height: 34; radius: 17; color: "#eceef8"
                                Row {
                                    id: wahlZeile
                                    anchors.centerIn: parent; spacing: 4
                                    Repeater {
                                        model: [[1, I18n.tr("Allein")], [2, I18n.tr("Zu zweit")]]
                                        Rectangle {
                                            readonly property bool an: prefs.anzahl === modelData[0]
                                            width: wahlText.implicitWidth + 28; height: 26; radius: 13
                                            color: an ? "#ffffff" : "transparent"
                                            border.color: an ? Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.35) : "transparent"
                                            Accessible.role: Accessible.RadioButton; Accessible.name: modelData[1]; Accessible.checked: an
                                            Text { id: wahlText; anchors.centerIn: parent; text: modelData[1]; color: parent.an ? win.accent : win.muted
                                                font.family: win.font; font.pixelSize: 13; font.bold: parent.an }
                                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: prefs.anzahl = modelData[0] }
                                        }
                                    }
                                }
                            }
                        }
                        Row {
                            width: parent.width; spacing: 16
                            Repeater {
                                model: prefs.anzahl
                                Column {
                                    width: (parent.width - 16) / 2; spacing: 8
                                    Text { text: prefs.anzahl === 1 ? I18n.tr("Dein Name") : index === 0 ? I18n.tr("Spieler 1") : I18n.tr("Spieler 2"); color: win.muted; font.family: win.font; font.pixelSize: 13 }
                                    Rectangle {
                                        width: parent.width; height: 48; radius: 14; color: "#ffffff"
                                        border.color: feld.activeFocus ? win.accent : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.14); border.width: feld.activeFocus ? 2 : 1
                                        Rectangle {
                                            x: 14; anchors.verticalCenter: parent.verticalCenter
                                            width: 18; height: 18; radius: 9
                                            color: win.ballFarben[index === 0 ? prefs.farbe1 : prefs.farbe2]
                                            border.color: "#c9cff5"; border.width: 2
                                        }
                                        TextInput {
                                            id: feld
                                            x: 44; width: parent.width - 58; anchors.verticalCenter: parent.verticalCenter
                                            text: index === 0 ? prefs.name1 : prefs.name2
                                            onTextEdited: { if (index === 0) prefs.name1 = text; else prefs.name2 = text }
                                            maximumLength: 20
                                            color: win.ink; font.family: win.font; font.pixelSize: 16
                                            selectByMouse: true
                                            Accessible.name: index === 0 ? I18n.tr("Name von Spieler 1") : I18n.tr("Name von Spieler 2")
                                            Text {
                                                visible: !feld.text.length
                                                text: prefs.anzahl === 1 ? I18n.tr("Du") : index === 0 ? I18n.tr("Spieler 1") : I18n.tr("Spieler 2")
                                                color: "#9aa0b8"; font: feld.font
                                            }
                                        }
                                    }
                                    Row {
                                        spacing: 8
                                        Repeater {
                                            model: win.ballFarben
                                            Rectangle {
                                                readonly property int spielerNr: index
                                                width: 28; height: 28; radius: 14; color: modelData
                                                border.color: ((parent.parent.spieler === 0 ? prefs.farbe1 : prefs.farbe2) === index) ? win.accent : Qt.rgba(0, 0, 0, 0.12)
                                                border.width: ((parent.parent.spieler === 0 ? prefs.farbe1 : prefs.farbe2) === index) ? 3 : 1
                                                Accessible.role: Accessible.RadioButton
                                                Accessible.name: I18n.tr("Ballfarbe")
                                                MouseArea {
                                                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                                    onClicked: {
                                                        var sp = parent.parent.parent.spieler
                                                        if (sp === 0) { if (prefs.farbe2 !== index || prefs.anzahl === 1) prefs.farbe1 = index }
                                                        else { if (prefs.farbe1 !== index) prefs.farbe2 = index }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    readonly property int spieler: index
                                }
                            }
                        }
                    }
                }
                Rectangle {
                    width: 420; height: 220; radius: 24
                    color: Qt.rgba(1, 1, 1, 0.92); border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
                    Column {
                        x: 24; y: 22; width: parent.width - 48; spacing: 10
                        Text { text: I18n.tr("Reihenfolge"); color: win.ink; font.family: win.font; font.pixelSize: 16; font.bold: true }
                        Text {
                            visible: prefs.anzahl === 1
                            width: parent.width; height: 114; wrapMode: Text.WordWrap
                            text: I18n.tr("Allein spielst du jede Bahn in Ruhe zu Ende. Schaffst du den Kurs unter Par? Dein Bestwert wird gespeichert.")
                            color: win.muted; font.family: win.font; font.pixelSize: 14; lineHeight: 1.25
                        }
                        Repeater {
                            model: prefs.anzahl === 1 ? [] : reihen
                            readonly property var reihen:
                                  [["schlag", I18n.tr("Abwechselnd pro Schlag"), I18n.tr("Beide Bälle liegen auf der Bahn, wer weiter weg ist, schlägt")],
                                    ["bahn", I18n.tr("Bahn für Bahn"), I18n.tr("Erst spielt einer die ganze Bahn, dann der andere")]]
                            Rectangle {
                                readonly property bool an: prefs.reihenfolge === modelData[0]
                                width: parent.width; height: 52; radius: 14
                                color: an ? "#eceef8" : "#ffffff"
                                border.color: an ? win.accent : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.12); border.width: an ? 2 : 1
                                Accessible.role: Accessible.RadioButton; Accessible.name: modelData[1]; Accessible.checked: an
                                Rectangle {
                                    x: 14; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; radius: 8
                                    color: "#ffffff"; border.color: parent.an ? win.accent : "#9aa0b8"; border.width: 2
                                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: win.accent; visible: parent.parent.an }
                                }
                                Column {
                                    x: 42; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54
                                    Text { text: modelData[1]; color: win.ink; font.family: win.font; font.pixelSize: 14; font.bold: true }
                                    Text { width: parent.width; elide: Text.ElideRight; text: modelData[2]; color: win.muted; font.family: win.font; font.pixelSize: 12 }
                                }
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: prefs.reihenfolge = modelData[0] }
                            }
                        }
                        KnopfHell { width: parent.width; height: 48; haupt: true; text: I18n.tr("Runde starten"); onClicked: win.rundeStarten() }
                    }
                }
            }
        }
    }

    // =============================================================================================
    // Spiel
    // =============================================================================================
    Item {
        id: spielSeite
        visible: win.ansicht === "spiel" && win.st !== null
        anchors.top: kopf.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 22

        // Bahn
        Rectangle {
            id: bahnRahmen
            anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
            anchors.right: seitenLeiste.left; anchors.rightMargin: 22
            radius: 28
            color: win.st && win.st.kurs.farben ? win.st.kurs.farben.grund : "#f4f5fb"
            border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.12)
            clip: true

            Item {
              id: sicht
              width: parent.width; height: 24 + win.sichtH
              clip: true
              Item {
                id: feld
                width: win.groesse[0]; height: win.groesse[1]
                transformOrigin: Item.TopLeft
                scale: win.zoom
                x: 12 + win.sichtB / 2 - win.camX * win.zoom
                y: 12 + win.sichtH / 2 - win.camY * win.zoom
                onWidthChanged: bahnBild.requestPaint()
                onHeightChanged: bahnBild.requestPaint()
                Canvas {
                    id: bahnBild
                    anchors.fill: parent
                    onPaint: {
                        var c = getContext("2d"); c.reset()
                        if (!win.st) return
                        win.zeichneBahn(c, win.st.kurs, S.aktuelleBahn(win.st), true)
                    }
                }
                Canvas {
                    id: spielfeld
                    anchors.fill: parent
                    renderTarget: Canvas.FramebufferObject
                    onPaint: win.zeichneSpiel(getContext("2d"))
                }
                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    cursorShape: win.zielt ? Qt.ClosedHandCursor : Qt.CrossCursor
                    onPressed: (mouse) => {
                        if (mouse.button === Qt.RightButton) { win.zielt = false; return }
                        if (!win.st || win.st.phase !== "zielen") return
                        win.zugStart = Qt.point(mouse.x, mouse.y); win.zugJetzt = win.zugStart; win.zielt = true
                    }
                    onPositionChanged: (mouse) => { if (win.zielt) win.zugJetzt = Qt.point(mouse.x, mouse.y) }
                    onReleased: (mouse) => {
                        if (!win.zielt || mouse.button !== Qt.LeftButton) return
                        var kraft = win.zielKraft, winkel = win.zielWinkel   // vor dem Zurücksetzen merken
                        win.zielt = false
                        if (kraft > 0.04) { S.schlagen(win.st, winkel, kraft); win.version++ }
                    }
                }
              }
            }

            // Zeiger zum Loch, wenn es außerhalb der Sicht liegt
            Item {
                id: lochZeiger
                readonly property var loch: { win.version; return win.st ? S.aktuelleBahn(win.st).loch : [0, 0] }
                readonly property real px: feld.x + loch[0] * win.zoom
                readonly property real py: feld.y + loch[1] * win.zoom
                readonly property bool aussen: px < 12 || py < 12 || px > 12 + win.sichtB || py > 12 + win.sichtH
                readonly property real mx: 12 + win.sichtB / 2
                readonly property real my: 12 + win.sichtH / 2
                readonly property real winkel: Math.atan2(py - my, px - mx)
                visible: win.ansicht === "spiel" && aussen && win.st && win.st.phase !== "ende"
                width: 46; height: 46
                x: Math.max(14, Math.min(12 + win.sichtB - 60, px - 23))
                y: Math.max(14, Math.min(12 + win.sichtH - 60, py - 23))
                Rectangle {
                    anchors.fill: parent; radius: 23; color: "#ffffff"
                    border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.35); border.width: 2
                }
                Canvas {
                    anchors.fill: parent
                    rotation: lochZeiger.winkel * 180 / Math.PI
                    onPaint: {
                        var c = getContext("2d"); c.reset()
                        c.fillStyle = "#4f5be3"
                        c.beginPath(); c.moveTo(40, 23); c.lineTo(31, 17); c.lineTo(31, 29); c.closePath(); c.fill()
                    }
                }
                Canvas {
                    anchors.fill: parent
                    onPaint: {
                        var c = getContext("2d"); c.reset()
                        c.strokeStyle = "#1b1f3a"; c.lineWidth = 2; c.lineCap = "round"
                        c.beginPath(); c.moveTo(19, 33); c.lineTo(19, 13); c.stroke()
                        c.fillStyle = "#4f5be3"; c.beginPath(); c.moveTo(19, 13); c.lineTo(29, 17); c.lineTo(19, 21); c.closePath(); c.fill()
                        c.fillStyle = "#1b1f3a"; c.beginPath(); c.ellipse(13, 31, 12, 5); c.fill()
                    }
                }
                Accessible.role: Accessible.Indicator
                Accessible.name: I18n.tr("Richtung zum Loch")
            }
            KnopfHell {
                visible: win.grosseBahn
                anchors.right: kraftAnzeige.left; anchors.rightMargin: 10; anchors.verticalCenter: kraftAnzeige.verticalCenter
                text: win.uebersicht ? I18n.tr("Zum Ball") : I18n.tr("Ganze Bahn zeigen")
                onClicked: { vorschauTimer.stop(); win.uebersicht = !win.uebersicht }
            }

            // Hinweis und Kraft
            Rectangle {
                anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: 18
                height: 40; radius: 14; width: Math.min(hinweis.implicitWidth + 28, bahnRahmen.width - 36 - 260 - (win.grosseBahn ? 180 : 0))
                color: Qt.rgba(1, 1, 1, 0.9); border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
                Text {
                    id: hinweis; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 28); elide: Text.ElideRight
                    text: { win.version
                        var m = win.st ? win.tr2(win.st.meldung) : ""
                        return m || I18n.tr("Irgendwo auf die Bahn drücken, nach hinten ziehen und loslassen – je weiter, desto fester") }
                    color: "#3a3f5a"; font.family: win.font; font.pixelSize: 13
                }
            }
            Rectangle {
                id: kraftAnzeige
                anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 18
                height: 40; radius: 14; width: 250
                color: Qt.rgba(1, 1, 1, 0.9); border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
                Row {
                    anchors.centerIn: parent; spacing: 10
                    Text { text: I18n.tr("Kraft"); color: win.muted; font.family: win.font; font.pixelSize: 12; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
                    Rectangle {
                        width: 140; height: 10; radius: 5; color: "#dfe2f0"; clip: true; anchors.verticalCenter: parent.verticalCenter
                        Rectangle {
                            height: parent.height; radius: 5; width: parent.width * win.zielKraft
                            gradient: Gradient { orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: "#4f5be3" } GradientStop { position: 0.6; color: "#8b5cf6" } GradientStop { position: 1; color: "#ff9e8c" } }
                        }
                    }
                    Text { text: Math.round(win.zielKraft * 100) + " %"; color: win.ink; font.family: win.font; font.pixelSize: 13; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
                }
            }
        }

        // Seitenleiste
        Column {
            id: seitenLeiste
            anchors.right: parent.right; anchors.top: parent.top
            width: 300; spacing: 16

            Repeater {
                model: 1
                Rectangle {
                    readonly property var s: { win.version; return win.st ? win.st.spieler[win.st.dran] : null }
                    width: 300; height: 88; radius: 22
                    color: "#ffffff"; border.color: win.accent; border.width: 2
                    Row {
                        anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                        Rectangle {
                            width: 46; height: 46; radius: 14; color: "#eef0ff"; border.color: "#c9cff5"; border.width: 2
                            Rectangle { anchors.centerIn: parent; width: 20; height: 20; radius: 10; color: parent.parent.parent.s ? parent.parent.parent.s.farbe : "#fff"; border.color: "#c9cff5" }
                        }
                        Column {
                            spacing: 2; anchors.verticalCenter: parent.verticalCenter
                            Text { text: win.zuZweit ? I18n.tr("AM ZUG") : I18n.tr("DEIN SCHLAG"); color: win.accent; font.family: win.font; font.pixelSize: 12; font.bold: true; font.letterSpacing: 0.8 }
                            Text { text: parent.parent.parent.s ? parent.parent.parent.s.name : ""; color: win.ink; font.family: win.font; font.pixelSize: 20; font.bold: true; width: 200; elide: Text.ElideRight }
                            Text {
                                text: { var s = parent.parent.parent.s; return s ? I18n.tr("Schlag {0} auf dieser Bahn").replace("{0}", s.schlaege + 1) : "" }
                                color: win.muted; font.family: win.font; font.pixelSize: 13
                            }
                        }
                    }
                }
            }

            // Punktekarte
            Rectangle {
                width: 300; height: karteSpalte.implicitHeight + 36; radius: 22
                color: Qt.rgba(1, 1, 1, 0.92); border.color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
                Column {
                    id: karteSpalte
                    x: 18; y: 18; width: parent.width - 36; spacing: 0
                    Text { text: { win.version; return I18n.tr("Punktekarte") + (win.st ? " · " + I18n.tr(win.st.kurs.name) : "") }
                        color: win.ink; font.family: win.font; font.pixelSize: 15; font.bold: true; bottomPadding: 10 }
                    Punktezeile { kopf: true; zwei: win.zuZweit; bahn: I18n.tr("Bahn"); par: I18n.tr("Par")
                        a: win.st ? (win.zuZweit ? win.kurz(win.st.spieler[0].name) : I18n.tr("Schläge")) : ""; b: win.st && win.zuZweit ? win.kurz(win.st.spieler[1].name) : "" }
                    Repeater {
                        model: { win.version; return win.st ? win.st.kurs.bahnen.length : 0 }
                        Punktezeile {
                            readonly property var sp: { win.version; return win.st.spieler }
                            zwei: win.zuZweit
                            aktiv: { win.version; return win.st.bahn === index && win.st.phase !== "ende" }
                            bahn: String(index + 1); par: String(win.st.kurs.bahnen[index].par)
                            a: sp[0].punkte[index] !== undefined ? String(sp[0].punkte[index]) : (aktiv && sp[0].schlaege ? "(" + sp[0].schlaege + ")" : "–")
                            b: !win.zuZweit ? "" : sp[1].punkte[index] !== undefined ? String(sp[1].punkte[index]) : (aktiv && sp[1].schlaege ? "(" + sp[1].schlaege + ")" : "–")
                            gutA: sp[0].punkte[index] !== undefined && sp[0].punkte[index] < win.st.kurs.bahnen[index].par
                            gutB: win.zuZweit && sp[1].punkte[index] !== undefined && sp[1].punkte[index] < win.st.kurs.bahnen[index].par
                        }
                    }
                    Punktezeile {
                        summe: true; zwei: win.zuZweit; bahn: I18n.tr("Gesamt")
                        par: { win.version; return win.st ? String(S.parSumme(win.st.kurs)) : "" }
                        a: { win.version; return win.st ? String(S.summe(win.st.spieler[0])) : "" }
                        b: { win.version; return win.st && win.zuZweit ? String(S.summe(win.st.spieler[1])) : "" }
                    }
                }
            }

            // allein: Stand gegen Par und Bestwert
            Rectangle {
                visible: !win.zuZweit
                width: 300; height: 64; radius: 22; color: "#232836"
                Column {
                    anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: { win.version; if (!win.st) return ""
                            var s = win.st.spieler[0], gespielt = s.punkte.filter(function (p) { return p !== undefined }).length
                            var d = S.summe(s) - S.parSumme(win.st.kurs, gespielt)
                            return gespielt === 0 ? I18n.tr("Noch keine Bahn gespielt") : I18n.tr("Stand: {0}").replace("{0}", d > 0 ? "+" + d : d === 0 ? I18n.tr("Par") : String(d)) }
                        color: "#ffffff"; font.family: win.font; font.pixelSize: 14; font.bold: true
                    }
                    Text {
                        text: { win.version; if (!win.st) return ""; var bw = win.bestwert(win.st.kurs.id)
                            return bw ? I18n.tr("Bestwert auf diesem Kurs: {0}").replace("{0}", bw) : I18n.tr("Noch kein Bestwert auf diesem Kurs") }
                        color: Qt.rgba(220 / 255, 230 / 255, 1, 0.7); font.family: win.font; font.pixelSize: 12
                    }
                }
            }

            // wer wartet
            Rectangle {
                visible: win.zuZweit
                readonly property var s: { win.version; return win.st && win.zuZweit ? win.st.spieler[1 - win.st.dran] : null }
                width: 300; height: 64; radius: 22; color: "#232836"
                Row {
                    anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 12
                    Rectangle { width: 16; height: 16; radius: 8; color: parent.parent.s ? parent.parent.s.farbe : "#fff"; border.color: "#ffffff"; border.width: 2; anchors.verticalCenter: parent.verticalCenter }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Text { text: parent.parent.parent.s ? parent.parent.parent.s.name : ""; color: "#ffffff"; font.family: win.font; font.pixelSize: 14; font.bold: true; width: 230; elide: Text.ElideRight }
                        Text {
                            text: { var s = parent.parent.parent.s; if (!s) return ""
                                return s.fertig ? I18n.tr("hat eingelocht") : s.schlaege === 0 ? I18n.tr("wartet · hat noch nicht abgeschlagen")
                                     : s.schlaege === 1 ? I18n.tr("wartet · 1 Schlag auf dieser Bahn")
                                     : I18n.tr("wartet · {0} Schläge auf dieser Bahn").replace("{0}", s.schlaege) }
                            color: Qt.rgba(220 / 255, 230 / 255, 1, 0.7); font.family: win.font; font.pixelSize: 12
                        }
                    }
                }
            }
        }

        // Bahn geschafft
        Rectangle {
            visible: { win.version; return win.st && win.st.phase === "bahnEnde" }
            anchors.centerIn: bahnRahmen
            width: 380; height: endeBahn.implicitHeight + 48; radius: 24
            color: "#ffffff"; border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.2)
            Column {
                id: endeBahn
                anchors.centerIn: parent; width: parent.width - 48; spacing: 10
                Text {
                    width: parent.width; horizontalAlignment: Text.AlignHCenter
                    text: { win.version; return win.st ? I18n.tr("Bahn {0} geschafft").replace("{0}", win.st.bahn + 1) : "" }
                    color: win.ink; font.family: win.font; font.pixelSize: 22; font.bold: true
                }
                Repeater {
                    model: { win.version; return win.st ? win.st.spieler : [] }
                    Text {
                        width: parent.width; horizontalAlignment: Text.AlignHCenter
                        text: modelData.name + ": " + modelData.schlaege + " " + (modelData.schlaege === 1 ? I18n.tr("Schlag") : I18n.tr("Schläge")) + " · " + win.wort(modelData.schlaege, S.aktuelleBahn(win.st).par)
                        color: win.muted; font.family: win.font; font.pixelSize: 15
                    }
                }
                KnopfHell { anchors.horizontalCenter: parent.horizontalCenter; haupt: true
                    text: { win.version; return win.st && win.st.bahn + 1 >= win.st.kurs.bahnen.length ? I18n.tr("Zum Ergebnis") : I18n.tr("Nächste Bahn") }
                    onClicked: win.naechsteBahn() }
            }
        }

        // Rundenende
        Rectangle {
            visible: { win.version; return win.st && win.st.phase === "ende" }
            anchors.fill: parent
            color: Qt.rgba(238 / 255, 240 / 255, 248 / 255, 0.7)
            MouseArea { anchors.fill: parent }
            Rectangle {
                anchors.centerIn: parent
                width: 440; height: endeRunde.implicitHeight + 56; radius: 24
                color: "#ffffff"; border.color: Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.2)
                Column {
                    id: endeRunde
                    anchors.centerIn: parent; width: parent.width - 56; spacing: 12
                    Text {
                        width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                        text: { win.version; if (!win.st) return ""
                            if (!win.zuZweit) return win.neuerBestwert ? I18n.tr("Neuer Bestwert!") : I18n.tr("Kurs geschafft!")
                            var a = S.summe(win.st.spieler[0]), b = S.summe(win.st.spieler[1])
                            if (a === b) return I18n.tr("Unentschieden!")
                            return I18n.tr("{0} gewinnt!").replace("{0}", a < b ? win.st.spieler[0].name : win.st.spieler[1].name) }
                        color: win.ink; font.family: win.font; font.pixelSize: 26; font.bold: true
                    }
                    Repeater {
                        model: { win.version; return win.st ? win.st.spieler : [] }
                        Text {
                            width: parent.width; horizontalAlignment: Text.AlignHCenter
                            text: { var sum = S.summe(modelData), par = S.parSumme(win.st.kurs), d = sum - par
                                return modelData.name + ": " + sum + " " + I18n.tr("Schläge") + " (" + (d > 0 ? "+" + d : d === 0 ? I18n.tr("Par") : d) + ")" }
                            color: win.muted; font.family: win.font; font.pixelSize: 15
                        }
                    }
                    Text {
                        width: parent.width; horizontalAlignment: Text.AlignHCenter
                        text: { win.version; return win.st ? I18n.tr("Bestwert auf diesem Kurs: {0}").replace("{0}", win.bestwert(win.st.kurs.id)) : "" }
                        color: win.accent; font.family: win.font; font.pixelSize: 13; font.bold: true
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter; spacing: 10
                        KnopfHell { text: I18n.tr("Anderer Kurs"); onClicked: win.ansicht = "start" }
                        KnopfHell { text: I18n.tr("Nochmal spielen"); haupt: true; onClicked: win.rundeStarten() }
                    }
                }
            }
        }
    }

    Item {
        focus: true
        Keys.onEscapePressed: win.zielt = false
        Keys.onSpacePressed: if (win.grosseBahn) { vorschauTimer.stop(); win.uebersicht = !win.uebersicht }
    }

    function kurz(name) {
        var m = /^(Spieler|Player) (\d)$/.exec(name)
        if (m) return "S" + m[2]
        return name.length > 5 ? name.substring(0, 4) + "." : name
    }
    function wort(schlaege, par) {
        var d = schlaege - par
        return schlaege === 1 ? I18n.tr("Ass!") : d <= -2 ? I18n.tr("Eagle!") : d === -1 ? I18n.tr("Birdie!") : d === 0 ? I18n.tr("Par")
             : d === 1 ? I18n.tr("Bogey") : "+" + d
    }

    // =============================================================================================
    // Zeichnen
    // =============================================================================================
    function pfad(c, p) {
        c.beginPath(); c.moveTo(p[0][0], p[0][1])
        for (var i = 1; i < p.length; i++) c.lineTo(p[i][0], p[i][1])
        c.closePath()
    }
    function ellipse(c, o) { c.beginPath(); c.ellipse(o.x - o.rx, o.y - o.ry, o.rx * 2, o.ry * 2) }

    // Die feste Bahn (alles, was sich nicht bewegt)
    function zeichneBahn(c, kurs, b, voll) {
        var f = kurs.farben, W = (b.groesse || [880, 600])[0], H = (b.groesse || [880, 600])[1]
        var flaeche = W * H / (880 * 600)
        c.fillStyle = f.grund; c.fillRect(0, 0, W, H)
        // Deko: zarte Kreise wie Blüten / Sterne
        if (kurs.dunkel) {
            c.fillStyle = "rgba(255,255,255,0.6)"
            for (var s = 0; s < 70 * flaeche; s++) { var sx = (s * 137) % W, sy = (s * 251) % H; c.fillRect(sx, sy, s % 3 === 0 ? 2 : 1, s % 3 === 0 ? 2 : 1) }
        } else {
            var deko = kurs.id === "garten" ? ["#ffd9e8", "#e8dcff", "#ffe7cf"] : kurs.id === "strand" ? ["#cdeef7", "#fff1d6", "#ffe0d2"] : ["#ffffff", "#dceaff", "#e8e3ff"]
            for (var d = 0; d < 6 * flaeche; d++) {
                c.fillStyle = deko[d % 3]; c.globalAlpha = 0.6
                c.beginPath(); c.arc((d * 173 + 60) % W, (d * 211 + 40) % H, 22 + (d * 7) % 26, 0, Math.PI * 2); c.fill()
            }
            c.globalAlpha = 1
        }
        // Bande (nach außen) mit Schatten, darauf der Rasen – so liegt der Ball nie „in“ der Bande
        c.save()
        c.shadowColor = kurs.dunkel ? "rgba(0,0,0,0.5)" : "rgba(59,75,176,0.22)"; c.shadowBlur = 14; c.shadowOffsetY = 6
        pfad(c, b.rand); c.lineJoin = "round"; c.lineWidth = 32; c.strokeStyle = f.bande; c.stroke()
        c.restore()
        pfad(c, b.rand)
        var g = c.createLinearGradient(0, 0, W, H)
        g.addColorStop(0, f.rasen1); g.addColorStop(1, f.rasen2)
        c.fillStyle = g; c.fill()
        // Mähstreifen
        c.save(); pfad(c, b.rand); c.clip()
        c.fillStyle = kurs.dunkel ? "rgba(255,255,255,0.035)" : "rgba(255,255,255,0.13)"
        for (var x = -H; x < W + H; x += 60) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x + 30, 0); c.lineTo(x + 30 - 0.7 * H, H); c.lineTo(x - 0.7 * H, H); c.closePath(); c.fill() }
        c.restore()
        // Hindernisse (fest)
        b.teile.forEach(function (o) {
            if (o.t === "sand" || o.t === "schnee") {
                ellipse(c, o)
                c.fillStyle = o.t === "sand" ? (kurs.id === "strand" ? "#e9c88a" : "#f7e6c8") : "#ffffff"
                c.fill(); c.lineWidth = 2; c.strokeStyle = o.t === "sand" ? "#ddb985" : "#d8e8fb"; c.stroke()
            } else if (o.t === "wasser") {
                ellipse(c, o); c.fillStyle = kurs.id === "eis" ? "#7fb6e8" : "#aee0f7"; c.fill()
                c.lineWidth = 3; c.strokeStyle = kurs.id === "eis" ? "#5a9ad6" : "#86cbee"; c.stroke()
                c.strokeStyle = "rgba(255,255,255,0.8)"; c.lineWidth = 2
                c.beginPath(); c.moveTo(o.x - o.rx * 0.4, o.y); c.quadraticCurveTo(o.x - o.rx * 0.2, o.y - 8, o.x, o.y); c.quadraticCurveTo(o.x + o.rx * 0.2, o.y + 8, o.x + o.rx * 0.4, o.y); c.stroke()
            } else if (o.t === "wand") {
                c.save(); c.shadowColor = "rgba(59,75,176,0.18)"; c.shadowBlur = 8; c.shadowOffsetY = 3
                pfad(c, o.punkte); c.fillStyle = kurs.dunkel ? "#3a4380" : (kurs.id === "eis" ? "#e9f4ff" : "#ffffff"); c.fill()
                c.restore()
                pfad(c, o.punkte); c.lineWidth = 2; c.strokeStyle = kurs.dunkel ? "#8fb3ff" : "#c9cff5"; c.stroke()
            } else if (o.t === "pilz") {
                c.beginPath(); c.arc(o.x, o.y, o.r, 0, Math.PI * 2)
                c.fillStyle = kurs.dunkel ? "#8a8fb3" : kurs.id === "eis" ? "#ffffff" : "#ffc6b0"; c.fill()
                c.lineWidth = 4; c.strokeStyle = kurs.dunkel ? "#c9cff5" : "#ffffff"; c.stroke()
            } else if (o.t === "planet") {
                var pg = c.createRadialGradient(o.x - o.r * 0.35, o.y - o.r * 0.35, o.r * 0.1, o.x, o.y, o.r)
                pg.addColorStop(0, "#fff3e6"); pg.addColorStop(0.5, "#ffc6b0"); pg.addColorStop(1, "#b9a8f0")
                c.beginPath(); c.arc(o.x, o.y, o.r, 0, Math.PI * 2); c.fillStyle = pg; c.fill()
                c.strokeStyle = "rgba(201,184,246,0.35)"; c.lineWidth = 1.5
                c.beginPath(); c.arc(o.x, o.y, o.r * 2.6, 0, Math.PI * 2); c.stroke()
            } else if (o.t === "sog") {
                var sg = c.createRadialGradient(o.x, o.y, 0, o.x, o.y, o.r * 3)
                sg.addColorStop(0, "#000000"); sg.addColorStop(0.35, "#0a0b18"); sg.addColorStop(1, "rgba(139,92,246,0)")
                c.beginPath(); c.arc(o.x, o.y, o.r * 3, 0, Math.PI * 2); c.fillStyle = sg; c.fill()
            } else if (o.t === "portal") {
                [[o.x1, o.y1, "#5ec9a6"], [o.x2, o.y2, "#8b5cf6"]].forEach(function (p) {
                    c.lineWidth = 4; c.strokeStyle = p[2]
                    c.beginPath(); c.arc(p[0], p[1], 17, 0, Math.PI * 2); c.stroke()
                    c.lineWidth = 2; c.globalAlpha = 0.5; c.beginPath(); c.arc(p[0], p[1], 10, 0, Math.PI * 2); c.stroke(); c.globalAlpha = 1
                })
            }
        })
        // feine Innenkante der Bande
        pfad(c, b.rand); c.lineJoin = "round"; c.lineWidth = 1.5; c.strokeStyle = kurs.dunkel ? "rgba(201,184,246,0.6)" : "rgba(201,207,245,0.9)"; c.stroke()
        // Abschlag
        c.save(); c.setLineDash ? c.setLineDash([6, 5]) : null
        c.lineWidth = 2; c.strokeStyle = kurs.dunkel ? "rgba(255,255,255,0.7)" : "#ffffff"
        c.fillStyle = "rgba(255,255,255,0.3)"
        c.beginPath(); c.roundedRect(b.abschlag[0] - 26, b.abschlag[1] - 26, 52, 52, 10, 10); c.fill(); c.stroke()
        c.restore()
        // Loch mit Fahne
        c.fillStyle = "#1b1f3a"
        c.beginPath(); c.ellipse(b.loch[0] - 13, b.loch[1] - 11, 26, 22); c.fill()
        if (voll) {
            c.strokeStyle = kurs.dunkel ? "#dce6ff" : "#1b1f3a"; c.lineWidth = 3; c.lineCap = "round"
            c.beginPath(); c.moveTo(b.loch[0] + 2, b.loch[1] - 2); c.lineTo(b.loch[0] + 2, b.loch[1] - 72); c.stroke()
            c.fillStyle = "#4f5be3"
            c.beginPath(); c.moveTo(b.loch[0] + 2, b.loch[1] - 70); c.lineTo(b.loch[0] + 40, b.loch[1] - 58); c.lineTo(b.loch[0] + 2, b.loch[1] - 46); c.closePath(); c.fill()
        }
    }

    // Bewegliches: Windmühlen, Wellen, Bälle, Zielhilfe
    function zeichneSpiel(c) {
        c.reset()
        if (!win.st) return
        var st = win.st, b = S.aktuelleBahn(st)
        b.teile.forEach(function (o) {
            if (o.t === "muehle") {
                var e = S.muehlenEnden(o, st.zeit)
                c.lineCap = "round"
                c.strokeStyle = "rgba(59,75,176,0.2)"; c.lineWidth = o.w + 2
                c.beginPath(); c.moveTo(e[0] + 2, e[1] + 4); c.lineTo(e[2] + 2, e[3] + 4); c.stroke()
                c.strokeStyle = "#ffffff"; c.lineWidth = o.w + 6
                c.beginPath(); c.moveTo(e[0], e[1]); c.lineTo(e[2], e[3]); c.stroke()
                c.strokeStyle = st.kurs.dunkel ? "#8fb3ff" : "#b9a8ff"; c.lineWidth = o.w
                c.beginPath(); c.moveTo(e[0], e[1]); c.lineTo(e[2], e[3]); c.stroke()
                c.fillStyle = "#232836"; c.beginPath(); c.arc(o.x, o.y, 15, 0, Math.PI * 2); c.fill()
                c.fillStyle = "#dce6ff"; c.beginPath(); c.arc(o.x, o.y, 5, 0, Math.PI * 2); c.fill()
            } else if (o.t === "welle") {
                var takt = Math.sin(st.zeit * Math.PI * 2 / (o.takt || 2.4))
                c.save(); c.beginPath(); c.rect(o.x, o.y, o.w, o.h); c.clip()
                c.fillStyle = "rgba(120,200,235," + (0.12 + 0.12 * Math.abs(takt)) + ")"; c.fillRect(o.x, o.y, o.w, o.h)
                c.strokeStyle = "rgba(255,255,255,0.75)"; c.lineWidth = 2
                var lx = o.fx !== 0, versatz = takt * 18
                for (var i = 0; i < 6; i++) {
                    c.beginPath()
                    if (lx) {
                        var x = o.x + (i + 0.5) * o.w / 6 + versatz
                        c.moveTo(x, o.y); for (var y = o.y; y <= o.y + o.h; y += 20) c.quadraticCurveTo(x + 8, y + 10, x, y + 20)
                    } else {
                        var yy = o.y + (i + 0.5) * o.h / 6 + versatz
                        c.moveTo(o.x, yy); for (var xx = o.x; xx <= o.x + o.w; xx += 20) c.quadraticCurveTo(xx + 10, yy + 8, xx + 20, yy)
                    }
                    c.stroke()
                }
                c.restore()
            }
        })
        // Bälle
        st.spieler.forEach(function (s, i) {
            var liegt = s.aufBahn && !s.fertig
            var wartetAmAbschlag = !s.aufBahn && !s.fertig && i === st.dran && st.phase === "zielen"
            if (!liegt && !wartetAmAbschlag) return
            var x = s.aufBahn ? s.x : b.abschlag[0], y = s.aufBahn ? s.y : b.abschlag[1]
            var r = S.BALL * (s.sinkt > 0 ? Math.max(0.2, s.sinkt / 0.5) : 1)
            c.fillStyle = "rgba(30,36,110,0.25)"
            c.beginPath(); c.ellipse(x - r + 1, y - r + 3, 2 * r, 2 * r); c.fill()
            var g = c.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r)
            g.addColorStop(0, "#ffffff"); g.addColorStop(0.45, s.farbe); g.addColorStop(1, Qt.darker(s.farbe, 1.25).toString())
            c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill()
            c.strokeStyle = s.farbe === "#ffffff" ? "#c9cff5" : "rgba(255,255,255,0.9)"; c.lineWidth = 2; c.stroke()
            if (i === st.dran && st.phase === "zielen") {
                c.strokeStyle = "rgba(79,91,227,0.4)"; c.lineWidth = 2
                c.beginPath(); c.arc(x, y, 20 + Math.sin(win.zeit * 4) * 2, 0, Math.PI * 2); c.stroke()
            }
        })
        // Zielhilfe: Gummiband nach hinten, Punkte nach vorn
        if (win.zielt && st.phase === "zielen") {
            var s0 = st.spieler[st.dran]
            var bx = s0.aufBahn ? s0.x : b.abschlag[0], by = s0.aufBahn ? s0.y : b.abschlag[1]
            var k = win.zielKraft, w = win.zielWinkel
            var dx = Math.cos(w), dy = Math.sin(w)
            c.strokeStyle = "rgba(27,31,58,0.35)"; c.lineWidth = 3; c.lineCap = "round"
            c.beginPath(); c.moveTo(bx, by); c.lineTo(bx - dx * k * 90, by - dy * k * 90); c.stroke()
            var n = 3 + Math.round(k * 7)
            for (var p = 1; p <= n; p++) {
                c.fillStyle = "rgba(79,91,227," + (1 - p / (n + 1) * 0.85) + ")"
                c.beginPath(); c.arc(bx + dx * (20 + p * 26), by + dy * (20 + p * 26), 5, 0, Math.PI * 2); c.fill()
            }
        }
    }
}
