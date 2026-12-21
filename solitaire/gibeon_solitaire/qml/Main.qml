import QtQuick
import QtQuick.Window
import QtCore
import Creative
import "logic.js" as Logic

// Solitaire – Klondike wie bei Windows, mit dem Gibeon-„G“ auf der Kartenrückseite.
Window {
    id: win

    width: 1180
    height: 800
    minimumWidth: 760
    minimumHeight: 560
    visible: true
    title: I18n.tr("Solitaire")
    color: "#0f5132"

    Settings {
        id: prefs
        category: "Solitaire"
        property int draw: 1                    // 1 oder 3 Karten ziehen
        property string felt: "gruen"           // gruen | aurora | nacht
        property int played: 0
        property int won: 0
        property int best: 0                    // höchste Punktzahl
        property int fastest: 0                 // schnellstes Spiel in Sekunden
    }

    // ---- Spielstand ----------------------------------------------------------------
    property var st: Logic.newGame(prefs.draw)
    property var history: []                    // für „Rückgängig“
    property int seconds: 0
    property bool started: false
    property bool finished: false
    property bool autoFinishing: false
    property int stateVersion: 0                // erhöht sich bei jeder Änderung (für Bindungen)

    property var dragIds: []
    property real dragDX: 0
    property real dragDY: 0
    property var hintIds: []
    property bool hintStock: false
    property bool animate: false
    property bool dealing: false

    function commit() { stateVersion++ }

    function startGame() {
        cascade.stop()
        finished = false
        autoFinishing = false
        started = false
        seconds = 0
        history = []
        hintIds = []
        hintStock = false
        dragIds = []
        animate = false
        st = Logic.newGame(prefs.draw)
        dealing = true
        // erst alle Karten verdeckt auf den Talon, dann austeilen
        dealFromStock = true
        commit()
        dealStart.restart()
    }
    property bool dealFromStock: false
    Timer {
        id: dealStart; interval: 60
        onTriggered: { win.animate = true; win.dealFromStock = false; win.commit(); dealEnd.restart() }
    }
    Timer { id: dealEnd; interval: 1500; onTriggered: win.dealing = false }

    function remember() {
        var h = history.slice()
        h.push(JSON.stringify(st))
        if (h.length > 300) h.shift()
        history = h
    }

    function firstMove() {
        if (!started) {
            started = true
            prefs.played++
        }
    }

    function doMove(ids, target) {
        remember()
        firstMove()
        Logic.move(st, ids, target)
        afterChange()
    }

    function doDraw() {
        if (finished || autoFinishing) return
        if (!st.stock.length && !st.waste.length) return
        remember()
        firstMove()
        Logic.drawCards(st)
        afterChange()
    }

    function undo() {
        if (!history.length || finished || autoFinishing) return
        var h = history.slice()
        st = JSON.parse(h.pop())
        history = h
        hintIds = []
        commit()
    }

    function afterChange() {
        hintIds = []
        hintStock = false
        commit()
        if (Logic.won(st)) { win.onWon(); return }
        if (Logic.canAutoFinish(st)) { autoFinishing = true; autoTimer.start() }
    }

    function onWon() {
        finished = true
        autoFinishing = false
        var bonus = Logic.timeBonus(seconds)
        st.score += bonus
        lastBonus = bonus
        commit()
        prefs.won++
        if (st.score > prefs.best) prefs.best = st.score
        if (!prefs.fastest || seconds < prefs.fastest) prefs.fastest = seconds
        cascadeDelay.restart()
    }
    property int lastBonus: 0

    function showHint() {
        if (finished || autoFinishing) return
        var h = Logic.hint(st)
        if (!h) { toast.show(I18n.tr("Keine Züge mehr möglich – starte ein neues Spiel.")); return }
        if (h.draw) { hintStock = true; hintIds = [] }
        else { hintIds = h.ids; hintStock = false }
        hintOff.restart()
    }
    Timer { id: hintOff; interval: 1400; onTriggered: { win.hintIds = []; win.hintStock = false } }

    Timer {
        id: autoTimer
        interval: 110; repeat: true
        onTriggered: {
            var step = Logic.autoStep(win.st)
            if (!step) { stop(); win.autoFinishing = false; return }
            Logic.move(win.st, step.ids, step.target)
            win.commit()
            if (Logic.won(win.st)) { stop(); win.onWon() }
        }
    }

    Timer {
        interval: 1000; repeat: true
        running: win.started && !win.finished
        onTriggered: {
            win.seconds++
            if (win.seconds % 10 === 0 && win.st.score > 0) {       // Zeitstrafe wie bei Windows
                win.st.score = Math.max(0, win.st.score - 2)
                win.commit()
            }
        }
    }

    function timeText(s) {
        var m = Math.floor(s / 60), r = s % 60
        return m + ":" + (r < 10 ? "0" : "") + r
    }

    // ---- Maße ----------------------------------------------------------------------
    readonly property real barH: 58
    readonly property real margin: Math.max(14, board.width * 0.018)
    readonly property real gap: Math.max(8, board.width * 0.014)
    readonly property real cardW: Math.min((board.width - 2 * margin - 6 * gap) / 7, (board.height - 2 * margin) / 4.1)
    readonly property real cardH: cardW * 1.4
    readonly property real left0: (board.width - 7 * cardW - 6 * gap) / 2
    readonly property real tabY: margin + cardH + gap * 1.8

    function colX(i) { return left0 + i * (cardW + gap) }

    function pileRect(name) {
        if (name === "stock") return Qt.rect(colX(0), margin, cardW, cardH)
        if (name === "waste") return Qt.rect(colX(1), margin, cardW * 1.6, cardH)
        if (name.charAt(0) === "f") return Qt.rect(colX(3 + (+name.substring(1))), margin, cardW, cardH)
        var i = +name.substring(1)
        return Qt.rect(colX(i), tabY, cardW, Math.max(cardH, board.height - tabY))
    }

    // Lage aller Karten: [{x, y, z, up}] – hängt von Stand und Fenstergröße ab
    readonly property var layout: {
        var v = stateVersion, w = cardW, h = board.height         // Abhängigkeiten
        var out = []
        var s = st
        var i, p
        if (dealFromStock) {
            for (i = 0; i < 52; i++) out[i] = { x: colX(0), y: margin, z: i, up: false }
            return out
        }
        for (i = 0; i < s.stock.length; i++)
            out[s.stock[i]] = { x: colX(0) + Math.floor(i / 8) * 1.2, y: margin - Math.floor(i / 8) * 1.2, z: i, up: false }
        var fan = s.draw === 3 ? 3 : 1
        var start = Math.max(0, s.waste.length - fan)
        for (i = 0; i < s.waste.length; i++) {
            var off = i >= start ? (i - start) * cardW * 0.26 : 0
            out[s.waste[i]] = { x: colX(1) + off, y: margin, z: 400 + i, up: true }
        }
        for (var f = 0; f < 4; f++) {
            p = s.found[f]
            for (i = 0; i < p.length; i++) out[p[i]] = { x: colX(3 + f), y: margin, z: 300 + i, up: true }
        }
        var avail = board.height - tabY - cardH - margin * 0.6
        for (var t = 0; t < 7; t++) {
            p = s.tab[t]
            var down = cardH * 0.1, upGap = cardH * 0.27, total = 0
            for (i = 0; i < p.length - 1; i++) total += s.cards[p[i]].up ? upGap : down
            var k = total > avail && total > 0 ? avail / total : 1
            var y = tabY
            for (i = 0; i < p.length; i++) {
                out[p[i]] = { x: colX(t), y: y, z: 200 + i, up: s.cards[p[i]].up }
                y += (s.cards[p[i]].up ? upGap : down) * k
            }
        }
        return out
    }

    onCardWChanged: { animate = false; Qt.callLater(function () { win.animate = !win.dealFromStock }) }

    // ---- Hintergrund ---------------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: prefs.felt === "aurora" ? "#c9d4ff" : prefs.felt === "nacht" ? "#1d2250" : "#1d7a4c" }
            GradientStop { position: 0.55; color: prefs.felt === "aurora" ? "#e6dcff" : prefs.felt === "nacht" ? "#161a3c" : "#136a3f" }
            GradientStop { position: 1.0; color: prefs.felt === "aurora" ? "#ffe0ef" : prefs.felt === "nacht" ? "#0f1230" : "#0c4f2e" }
        }
    }
    // Lichtschein von oben und Aurora-Wellen
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: -parent.height * 0.55
        width: parent.width * 1.3; height: parent.height * 1.1
        radius: width / 2
        color: Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.22 : 0.07)
    }
    Repeater {
        model: prefs.felt === "gruen" ? 0 : 3
        Rectangle {
            required property int index
            x: -win.width * 0.3
            y: win.height * (0.35 + index * 0.2)
            width: win.width * 1.6; height: win.height * 0.16
            radius: height / 2
            rotation: -12 + index * 6
            color: prefs.felt === "aurora" ? Qt.rgba(1, 1, 1, 0.18 - index * 0.04) : Qt.rgba(140 / 255, 120 / 255, 1, 0.07)
        }
    }

    // ---- Leiste --------------------------------------------------------------------
    Rectangle {
        id: bar
        x: 12; y: 10
        width: parent.width - 24; height: win.barH - 10
        radius: 16
        color: Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.62 : 0.86)
        border.color: Qt.rgba(1, 1, 1, 0.9)
        z: 2000

        Row {
            anchors.left: parent.left; anchors.leftMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Image {
                anchors.verticalCenter: parent.verticalCenter
                width: 26; height: 26
                source: "gibeon-g.svg"; sourceSize.width: 64; sourceSize.height: 64
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: I18n.tr("Solitaire"); color: Theme.text
                font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true
                rightPadding: 6
            }
            CButton { anchors.verticalCenter: parent.verticalCenter; primary: true; text: I18n.tr("Neues Spiel"); onClicked: win.startGame() }
            CButton { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Rückgängig"); enabled: win.history.length > 0 && !win.finished && !win.autoFinishing; onClicked: win.undo() }
            CButton { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Tipp"); enabled: !win.finished; onClicked: win.showHint() }
            // Ziehen: 1 oder 3 Karten
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: drawRow.width + 6; height: 36; radius: Theme.radiusRow
                color: Theme.tint(0.06)
                Row {
                    id: drawRow
                    anchors.centerIn: parent
                    Repeater {
                        model: [1, 3]
                        Rectangle {
                            required property int modelData
                            width: drawLabel.implicitWidth + 22; height: 30; radius: Theme.radiusRow - 2
                            color: prefs.draw === modelData ? Theme.accent : (dm.containsMouse ? Theme.hover : "transparent")
                            Text {
                                id: drawLabel
                                anchors.centerIn: parent
                                text: modelData === 1 ? I18n.tr("1 Karte") : I18n.tr("3 Karten")
                                color: prefs.draw === parent.modelData ? Theme.accentText : Theme.text
                                font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true
                            }
                            MouseArea {
                                id: dm
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (prefs.draw === parent.modelData) return
                                    prefs.draw = parent.modelData
                                    if (!win.started || win.finished) win.startGame()
                                    else toast.show(I18n.tr("Gilt ab dem nächsten Spiel."))
                                }
                            }
                        }
                    }
                }
            }
            // Tisch
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: 36; height: 36; radius: Theme.radiusRow
                color: feltMouse.containsMouse ? Theme.hover : Theme.tint(0.06)
                Rectangle {
                    anchors.centerIn: parent; width: 18; height: 18; radius: 9
                    border.color: "white"; border.width: 2
                    color: prefs.felt === "aurora" ? "#b9a6ff" : prefs.felt === "nacht" ? "#1d2250" : "#1d7a4c"
                }
                MouseArea {
                    id: feltMouse
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: prefs.felt = prefs.felt === "gruen" ? "aurora" : prefs.felt === "aurora" ? "nacht" : "gruen"
                }
                ToolTipText { visible: feltMouse.containsMouse; text: I18n.tr("Tisch wechseln") }
            }
        }

        Row {
            anchors.right: parent.right; anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            spacing: 18
            Repeater {
                model: [
                    [I18n.tr("Zeit"), win.timeText(win.seconds)],
                    [I18n.tr("Züge"), (win.stateVersion, win.st.moves)],
                    [I18n.tr("Punkte"), (win.stateVersion, win.st.score)]
                ]
                Column {
                    required property var modelData
                    Text { text: modelData[0]; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 10; font.bold: true; font.capitalization: Font.AllUppercase }
                    Text { text: String(modelData[1]); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
                }
            }
        }
    }

    component ToolTipText: Rectangle {
        property alias text: tipLabel.text
        y: parent.height + 6
        anchors.horizontalCenter: parent.horizontalCenter
        width: tipLabel.implicitWidth + 16; height: 26; radius: 8
        color: "#1b1f3a"
        Text { id: tipLabel; anchors.centerIn: parent; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 12 }
    }

    // leere Plätze
    component Slot: Rectangle {
        property string label: ""
        width: win.cardW; height: win.cardH
        radius: win.cardW * 0.085
        color: Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.28 : 0.08)
        border.color: Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.75 : 0.3)
        border.width: Math.max(1.5, win.cardW * 0.016)
        Text {
            anchors.centerIn: parent
            text: parent.label
            color: Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.85 : 0.35)
            font.pixelSize: win.cardW * 0.34
            font.bold: true
        }
    }

    // ---- Spieltisch ----------------------------------------------------------------
    Item {
        id: board
        x: 0; y: win.barH
        width: parent.width; height: parent.height - win.barH


        Slot {
            x: win.colX(0); y: win.margin
            label: (win.stateVersion, win.st.stock.length === 0 && win.st.waste.length > 0) ? "↻" : ""
            border.color: win.hintStock ? "#ffcf4a" : Qt.rgba(1, 1, 1, prefs.felt === "aurora" ? 0.75 : 0.3)
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.doDraw() }
        }
        Repeater {
            model: 4
            Slot {
                required property int index
                x: win.colX(3 + index); y: win.margin
                label: "A"
            }
        }
        Repeater {
            model: 7
            Slot {
                required property int index
                x: win.colX(index); y: win.tabY
                label: "K"
                opacity: 0.8
            }
        }

        // Karten
        Repeater {
            id: cards
            model: 52
            Card {
                id: c
                required property int index
                readonly property var spot: win.layout[index] || { x: 0, y: 0, z: 0, up: false }
                readonly property int dragPos: win.dragIds.indexOf(index)
                readonly property bool dragged: dragPos >= 0

                suit: Math.floor(index / 13)
                rank: index % 13 + 1
                width: win.cardW; height: win.cardH
                faceUp: spot.up
                instant: !win.animate || win.dealing
                lifted: dragged
                highlight: win.hintIds.indexOf(index) >= 0
                x: dragged ? spot.x + win.dragDX : spot.x
                y: dragged ? spot.y + win.dragDY : spot.y
                z: dragged ? 1000 + dragPos : spot.z

                Behavior on x { enabled: win.animate && !c.dragged; NumberAnimation { duration: c.moveTime; easing.type: Easing.OutCubic } }
                Behavior on y { enabled: win.animate && !c.dragged; NumberAnimation { duration: c.moveTime; easing.type: Easing.OutCubic } }
                // beim Austeilen nacheinander: Spalte für Spalte, Reihe für Reihe
                readonly property int moveTime: win.dealing ? 260 + Math.round((spot.x - win.left0) / (win.cardW + win.gap)) * 70 + (spot.z % 100) * 110 : 190

                MouseArea {
                    anchors.fill: parent
                    cursorShape: c.spot.up ? Qt.OpenHandCursor : Qt.PointingHandCursor
                    property point start
                    property bool moved: false

                    onPressed: function (mouse) {
                        if (win.finished || win.autoFinishing) return
                        var at = Logic.locate(win.st, c.index)
                        if (at && at.pile === "stock") { win.doDraw(); return }
                        var ids = Logic.grab(win.st, c.index)
                        if (!ids.length) return
                        start = mapToItem(board, mouse.x, mouse.y)
                        moved = false
                        win.dragDX = 0; win.dragDY = 0
                        win.dragIds = ids
                    }
                    onPositionChanged: function (mouse) {
                        if (!win.dragIds.length) return
                        var p = mapToItem(board, mouse.x, mouse.y)
                        if (!moved && Math.abs(p.x - start.x) + Math.abs(p.y - start.y) < 5) return
                        moved = true
                        win.dragDX = p.x - start.x
                        win.dragDY = p.y - start.y
                    }
                    onReleased: function (mouse) {
                        var ids = win.dragIds
                        if (!ids.length) return
                        var target = ""
                        if (moved) target = win.dropTarget(ids)
                        else if (Logic.locate(win.st, ids[0]).pile.charAt(0) !== "f")
                            target = Logic.bestTarget(win.st, ids[0])     // Klick: passender Platz (wie bei Windows 10)
                        win.dragIds = []
                        if (target) win.doMove(ids, target)
                    }
                }
            }
        }

        // Siegesanimation wie bei Windows: Karten springen mit Spur über den Tisch
        Canvas {
            id: cascade
            anchors.fill: parent
            z: 1500
            visible: running || painted
            property bool running: false
            property bool painted: false
            property var flying: null
            property var queue: []
            renderStrategy: Canvas.Cooperative

            function begin() {
                if (!available) return
                var q = []
                for (var r = 13; r >= 1; r--)
                    for (var f = 0; f < 4; f++) {
                        var p = win.st.found[f]
                        for (var i = 0; i < p.length; i++)
                            if (win.st.cards[p[i]].rank === r) q.push({ id: p[i], f: f })
                    }
                queue = q
                flying = null
                painted = true
                running = true
                var ctx = getContext("2d")
                ctx.reset()
                requestPaint()
                tick.start()
            }
            function stop() {
                tick.stop()
                running = false
                painted = false
                flying = null
                queue = []
                if (!available) return
                getContext("2d").reset()
                requestPaint()
            }
            function launch() {
                if (!queue.length) { tick.stop(); running = false; return }
                var next = queue.shift()
                var dir = Math.random() < 0.5 ? -1 : 1
                flying = { id: next.id, x: win.colX(3 + next.f), y: win.margin,
                           vx: dir * (2 + Math.random() * 5) * win.cardW / 90, vy: -(Math.random() * 6) * win.cardW / 90 }
            }
            Timer {
                id: tick
                interval: 16; repeat: true
                onTriggered: {
                    var c = cascade
                    if (!c.flying) c.launch()
                    var f = c.flying
                    if (!f) return
                    f.vy += 0.55 * win.cardW / 90
                    f.x += f.vx; f.y += f.vy
                    if (f.y + win.cardH > board.height) { f.y = board.height - win.cardH; f.vy = -f.vy * 0.78 }
                    if (f.x + win.cardW < 0 || f.x > board.width) c.flying = null
                    c.requestPaint()
                }
            }
            onPaint: {
                var ctx = getContext("2d")
                var f = flying
                if (!f) return
                var card = win.st.cards[f.id]
                var w = win.cardW, h = win.cardH, r = w * 0.085
                ctx.save()
                ctx.beginPath()
                ctx.roundedRect(f.x, f.y, w, h, r, r)
                ctx.fillStyle = "#ffffff"
                ctx.fill()
                ctx.lineWidth = 1
                ctx.strokeStyle = "rgba(27,31,58,0.25)"
                ctx.stroke()
                var red = card.suit === 1 || card.suit === 2
                ctx.fillStyle = red ? "#d42a4c" : "#1b1f3a"
                ctx.font = "bold " + Math.round(w * 0.2) + "px sans-serif"
                ctx.fillText(Logic.RANKS[card.rank], f.x + w * 0.08, f.y + w * 0.24)
                ctx.font = Math.round(w * 0.17) + "px sans-serif"
                ctx.fillText(Logic.SUITS[card.suit], f.x + w * 0.08, f.y + w * 0.42)
                ctx.font = Math.round(w * 0.5) + "px sans-serif"
                ctx.fillText(Logic.SUITS[card.suit], f.x + w * 0.32, f.y + h * 0.62)
                ctx.restore()
            }
            MouseArea { anchors.fill: parent; enabled: cascade.visible; onClicked: cascade.stop() }
        }
        Timer { id: cascadeDelay; interval: 450; onTriggered: cascade.begin() }
    }

    // Wohin passt das gezogene Bündel? Der Stapel mit der größten Überdeckung, der es annimmt.
    function dropTarget(ids) {
        var spot = layout[ids[0]]
        var x = spot.x + dragDX, y = spot.y + dragDY
        var names = Logic.allPiles()
        var best = "", bestArea = 0
        for (var i = 0; i < names.length; i++) {
            var n = names[i]
            if (n === "stock" || n === "waste") continue
            var r = pileRect(n)
            if (n.charAt(0) === "t") {            // Tableau: nur der Bereich der obersten Karte zählt
                var p = st.tab[+n.substring(1)]
                var topY = p.length ? layout[p[p.length - 1]].y : tabY
                r = Qt.rect(r.x, topY, cardW, cardH)
            }
            var ox = Math.min(x + cardW, r.x + r.width) - Math.max(x, r.x)
            var oy = Math.min(y + cardH, r.y + r.height) - Math.max(y, r.y)
            if (ox <= 0 || oy <= 0) continue
            var area = ox * oy
            if (area > bestArea && Logic.canDrop(st, ids, n)) { best = n; bestArea = area }
        }
        return best
    }

    // ---- Gewonnen ------------------------------------------------------------------
    Rectangle {
        id: winCard
        visible: win.finished
        anchors.horizontalCenter: parent.horizontalCenter
        y: win.barH + 18
        z: 2100
        width: winCol.width + 48; height: winCol.height + 36
        radius: 20
        color: Qt.rgba(1, 1, 1, 0.94)
        border.color: "white"
        Column {
            id: winCol
            anchors.centerIn: parent
            spacing: 8
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: I18n.tr("Gewonnen!"); color: Theme.text
                font.family: Theme.fontFamily; font.pixelSize: 24; font.bold: true
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: I18n.tr("%1 Punkte in %2 · Zeitbonus %3").replace("%1", (win.stateVersion, win.st.score))
                      .replace("%2", win.timeText(win.seconds)).replace("%3", win.lastBonus)
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: I18n.tr("Gewonnen: %1 von %2 Spielen · Bestwert %3").replace("%1", prefs.won)
                      .replace("%2", prefs.played).replace("%3", prefs.best)
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
            }
            CButton {
                anchors.horizontalCenter: parent.horizontalCenter
                primary: true; text: I18n.tr("Neues Spiel")
                onClicked: win.startGame()
            }
        }
    }

    // ---- Hinweis unten -------------------------------------------------------------
    Rectangle {
        id: toast
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height - height - 20
        z: 2200
        width: toastText.implicitWidth + 32; height: 40; radius: 20
        color: "#1b1f3a"
        opacity: 0
        Behavior on opacity { NumberAnimation { duration: 180 } }
        function show(text) { toastText.text = text; opacity = 0.94; toastOff.restart() }
        Text { id: toastText; anchors.centerIn: parent; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 13 }
        Timer { id: toastOff; interval: 2600; onTriggered: toast.opacity = 0 }
    }

    Shortcut { sequences: [StandardKey.Undo]; onActivated: win.undo() }
    Shortcut { sequences: ["F2", "Ctrl+N"]; onActivated: win.startGame() }
    Shortcut { sequence: "H"; onActivated: win.showHint() }

    Component.onCompleted: startGame()
}
