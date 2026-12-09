import QtQuick
import Creative
import ".."

// Lüfter – Kurven für Grafikkarte und Gehäuselüfter. Live-Werte, solange die Seite offen ist.
SettingsPage {
    id: root
    readonly property var st: luefter.status
    readonly property var gk: st.grafikkarte || {}
    readonly property var modi: [
        { k: "auto", t: I18n.tr("Automatisch") }, { k: "leise", t: I18n.tr("Leise") },
        { k: "ausgewogen", t: I18n.tr("Ausgewogen") }, { k: "leistung", t: I18n.tr("Leistung") },
        { k: "eigen", t: I18n.tr("Eigene Kurve") }
    ]
    function val(v, unit, digits) {
        if (v === undefined || v === null) return "–"
        return Number(v).toFixed(digits || 0).replace(".", ",") + (unit ? " " + unit : "")
    }
    function css(c, a) { return "rgba(" + Math.round(c.r * 255) + "," + Math.round(c.g * 255) + "," + Math.round(c.b * 255) + "," + (a === undefined ? c.a : a) + ")" }
    function gpuPercent() { const p = root.gk.prozent || []; return p.length ? Math.max(...p) : undefined }
    function caseTemp() {
        const s = luefter.caseSource
        if (s === "cpu") return root.st.cpu
        if (s === "gpu") return root.st.gpu
        const t = [root.st.cpu, root.st.gpu].filter(x => x !== undefined && x !== null)
        return t.length ? Math.max(...t) : undefined
    }
    function curveAt(curve, temp) {
        if (!curve || !curve.length || temp === undefined || temp === null) return undefined
        if (temp <= curve[0][0]) return curve[0][1]
        for (let i = 1; i < curve.length; i++) {
            if (temp <= curve[i][0]) {
                const a = curve[i - 1], b = curve[i]
                return a[1] + (b[1] - a[1]) * (temp - a[0]) / (b[0] - a[0])
            }
        }
        return curve[curve.length - 1][1]
    }

    // ---- Bausteine ---------------------------------------------------------------------
    component ModeButtons: Flow {
        id: mb
        property string group
        property string mode
        width: parent ? parent.width : 600
        spacing: 6
        Repeater {
            model: root.modi
            delegate: CButton {
                required property var modelData
                text: modelData.t
                primary: mb.mode === modelData.k
                enabled: !luefter.busy
                onClicked: luefter.setMode(mb.group, modelData.k)
            }
        }
    }

    // Diagramm: Temperatur (20–100 °C) → Lüfter (0–100 %). Punkte lassen sich ziehen.
    component CurveEditor: Item {
        id: ed
        property var curve: []
        property string group
        property var temp
        property var percent
        property int minPercent: 0
        property int danger: 85
        width: parent ? parent.width : 600
        height: 250
        readonly property real padL: 46
        readonly property real padR: 26
        readonly property real padT: 12
        readonly property real padB: 30
        readonly property real plotW: width - padL - padR
        readonly property real plotH: height - padT - padB
        function px(t) { return padL + (Math.max(20, Math.min(100, t)) - 20) / 80 * plotW }
        function py(p) { return padT + (1 - Math.max(0, Math.min(100, p)) / 100) * plotH }
        onCurveChanged: cv.requestPaint()
        onWidthChanged: cv.requestPaint()
        onTempChanged: cv.requestPaint()

        Canvas {
            id: cv
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                ctx.font = "11px " + Theme.fontFamily
                ctx.lineWidth = 1
                // Gefahrenzone
                ctx.fillStyle = "rgba(229,72,77,0.10)"
                ctx.fillRect(ed.px(ed.danger), ed.padT, ed.px(100) - ed.px(ed.danger), ed.plotH)
                // Raster
                for (let p = 0; p <= 100; p += 25) {
                    ctx.strokeStyle = root.css(Theme.text, 0.08)
                    ctx.beginPath(); ctx.moveTo(ed.padL, ed.py(p) + 0.5); ctx.lineTo(ed.padL + ed.plotW, ed.py(p) + 0.5); ctx.stroke()
                    ctx.fillStyle = root.css(Theme.text, 0.55)
                    ctx.textAlign = "right"
                    ctx.fillText(p + " %", ed.padL - 8, ed.py(p) + 4)
                }
                for (let t = 20; t <= 100; t += 10) {
                    ctx.strokeStyle = root.css(Theme.text, 0.05)
                    ctx.beginPath(); ctx.moveTo(ed.px(t) + 0.5, ed.padT); ctx.lineTo(ed.px(t) + 0.5, ed.padT + ed.plotH); ctx.stroke()
                    ctx.fillStyle = root.css(Theme.text, 0.55)
                    ctx.textAlign = "center"
                    ctx.fillText(t + " °C", ed.px(t), ed.height - 10)
                }
                // Untergrenze der Karte
                if (ed.minPercent > 0) {
                    ctx.setLineDash([4, 4])
                    ctx.strokeStyle = root.css(Theme.text, 0.25)
                    ctx.beginPath(); ctx.moveTo(ed.padL, ed.py(ed.minPercent)); ctx.lineTo(ed.padL + ed.plotW, ed.py(ed.minPercent)); ctx.stroke()
                    ctx.setLineDash([])
                }
                const c = ed.curve || []
                if (!c.length) return
                // Fläche unter der Kurve
                ctx.beginPath()
                ctx.moveTo(ed.px(20), ed.py(0))
                ctx.lineTo(ed.px(20), ed.py(c[0][1]))
                for (let i = 0; i < c.length; i++) ctx.lineTo(ed.px(c[i][0]), ed.py(c[i][1]))
                ctx.lineTo(ed.px(100), ed.py(c[c.length - 1][1]))
                ctx.lineTo(ed.px(100), ed.py(0))
                ctx.closePath()
                const grad = ctx.createLinearGradient(0, ed.padT, 0, ed.padT + ed.plotH)
                grad.addColorStop(0, root.css(Theme.accent, 0.32))
                grad.addColorStop(1, root.css(Theme.accent, 0.02))
                ctx.fillStyle = grad
                ctx.fill()
                // Linie
                ctx.lineWidth = 2.5
                ctx.strokeStyle = root.css(Theme.accent, 1)
                ctx.beginPath()
                ctx.moveTo(ed.px(20), ed.py(c[0][1]))
                for (let i = 0; i < c.length; i++) ctx.lineTo(ed.px(c[i][0]), ed.py(c[i][1]))
                ctx.lineTo(ed.px(100), ed.py(c[c.length - 1][1]))
                ctx.stroke()
                // Jetzt
                if (ed.temp !== undefined && ed.temp !== null) {
                    ctx.lineWidth = 1
                    ctx.setLineDash([3, 3])
                    ctx.strokeStyle = root.css(Theme.text, 0.45)
                    ctx.beginPath(); ctx.moveTo(ed.px(ed.temp), ed.padT); ctx.lineTo(ed.px(ed.temp), ed.padT + ed.plotH); ctx.stroke()
                    ctx.setLineDash([])
                }
            }
        }
        // aktueller Punkt
        Rectangle {
            visible: ed.temp !== undefined && ed.temp !== null && ed.percent !== undefined && ed.percent !== null
            x: ed.px(ed.temp || 0) - 6; y: ed.py(ed.percent || 0) - 6
            width: 12; height: 12; radius: 6
            color: Theme.text
            border.color: Theme.surface; border.width: 2
            Behavior on y { NumberAnimation { duration: 300 } }
        }
        Text {
            visible: ed.temp !== undefined && ed.temp !== null
            x: Math.min(ed.px(ed.temp || 0) + 8, ed.width - width - ed.padR)
            y: ed.padT + 2
            text: I18n.tr("jetzt ") + root.val(ed.temp, "°C")
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true
        }
        // Stützpunkte zum Ziehen (Anzahl als Modell, damit beim Ziehen nichts neu entsteht)
        Repeater {
            model: (ed.curve || []).length
            delegate: Rectangle {
                id: knob
                required property int index
                readonly property var pt: ed.curve[index] || [0, 0]
                x: ed.px(pt[0]) - width / 2
                y: ed.py(pt[1]) - height / 2
                width: drag.pressed || drag.containsMouse ? 18 : 14
                height: width
                radius: width / 2
                color: Theme.accent
                border.color: Theme.surface
                border.width: 3
                MouseArea {
                    id: drag
                    anchors.fill: parent
                    anchors.margins: -8
                    hoverEnabled: true
                    cursorShape: Qt.SizeAllCursor
                    enabled: !luefter.busy
                    onPositionChanged: (m) => {
                        if (!pressed) return
                        const q = mapToItem(ed, m.x, m.y)
                        luefter.setPoint(ed.group, knob.index, 20 + (q.x - ed.padL) / ed.plotW * 80,
                                         (1 - (q.y - ed.padT) / ed.plotH) * 100)
                    }
                }
                Rectangle {
                    visible: drag.pressed || drag.containsMouse
                    anchors.bottom: parent.top
                    anchors.bottomMargin: 6
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: tipText.implicitWidth + 14; height: 22; radius: 6
                    color: Theme.raised
                    border.color: Theme.hairline
                    Text {
                        id: tipText
                        anchors.centerIn: parent
                        text: knob.pt[0] + " °C → " + knob.pt[1] + " %"
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true
                    }
                }
            }
        }
    }

    component Tile: Rectangle {
        property string title
        property string value
        property var percent
        property bool hot: false
        width: (parent.width - 20) / 3
        height: 84
        radius: 12
        color: Theme.tint(0.04)
        border.color: hot ? "#e5484d" : Theme.hairline
        Column {
            x: 14; y: 12
            width: parent.width - 28
            spacing: 4
            Text { text: title; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
            Text { text: value; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true; elide: Text.ElideRight; width: parent.width }
            Rectangle {
                visible: percent !== undefined && percent !== null
                width: parent.width; height: 5; radius: 3
                color: Theme.tint(0.08)
                Rectangle {
                    width: parent.width * Math.max(0, Math.min(1, (percent || 0) / 100))
                    height: parent.height; radius: 3
                    color: hot ? "#e5484d" : Theme.accent
                    Behavior on width { NumberAnimation { duration: 300 } }
                }
            }
        }
    }

    // ---- Seite -------------------------------------------------------------------------
    PageHeader {
        title: I18n.tr("Lüfter")
        subtitle: I18n.tr("Grafikkarte und Gehäuselüfter leiser oder kühler einstellen")
    }

    Rectangle {
        visible: !!root.st.notfall
        width: parent.width
        height: hotText.implicitHeight + 24
        radius: 12
        color: Qt.rgba(229 / 255, 72 / 255, 77 / 255, 0.14)
        border.color: "#e5484d"
        Text {
            id: hotText
            x: 16; y: 12; width: parent.width - 32
            text: I18n.tr("Sehr warm – alle gesteuerten Lüfter laufen gerade mit voller Kraft.")
            color: Theme.text; wrapMode: Text.WordWrap
            font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
        }
    }

    Card {
        title: I18n.tr("Gerade jetzt")
        subtitle: root.st.dienst === false ? I18n.tr("Nur Anzeige – die Lüftersteuerung startet mit dem ersten „Übernehmen“")
                                           : I18n.tr("Wird alle 2 Sekunden aktualisiert, solange diese Seite offen ist")
        Flow {
            width: parent.width
            spacing: 10
            bottomPadding: 8
            Tile { title: I18n.tr("Prozessor"); value: root.val(root.st.cpu, "°C"); percent: root.st.cpu; hot: (root.st.cpu || 0) >= luefter.safety[1] - 10 }
            Tile { title: I18n.tr("Grafikkarte"); value: root.val(root.st.gpu, "°C"); percent: root.st.gpu; hot: (root.st.gpu || 0) >= luefter.safety[0] - 5 }
            Tile { title: I18n.tr("Grafikkarten-Lüfter"); value: root.val(root.gpuPercent(), "%"); percent: root.gpuPercent() }
        }
    }

    Card {
        title: I18n.tr("Grafikkarte")
        subtitle: root.gk.name || I18n.tr("Lüfter der Grafikkarte")
        Text {
            visible: root.gk.steuerbar === false
            width: parent.width
            bottomPadding: 10
            text: I18n.tr("Die Lüfter dieser Grafikkarte lassen sich nicht steuern – sie regelt sie selbst.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
        }
        ModeButtons { visible: root.gk.steuerbar !== false; group: "gpu"; mode: luefter.gpuMode; bottomPadding: 12 }
        Text {
            visible: luefter.gpuMode === "auto" && root.gk.steuerbar !== false
            width: parent.width
            bottomPadding: 10
            text: I18n.tr("Die Grafikkarte regelt ihre Lüfter selbst – so wie ab Werk. Viele Karten lassen sie dabei bis etwa 50 °C ganz stehen.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
        }
        CurveEditor {
            visible: luefter.gpuMode !== "auto" && root.gk.steuerbar !== false
            group: "gpu"
            curve: luefter.gpuCurve
            temp: root.st.gpu
            percent: root.gpuPercent()
            minPercent: root.gk.min || 0
            danger: luefter.safety[0]
        }
        Text {
            visible: luefter.gpuMode !== "auto" && (root.gk.min || 0) > 0
            width: parent.width
            topPadding: 4
            bottomPadding: 8
            text: I18n.tr("Gestrichelt: Darunter dreht die Karte ihre Lüfter nicht – kleinere Werte werden auf ") + root.gk.min + I18n.tr(" % angehoben.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 12
        }
    }

    Card {
        title: I18n.tr("Gehäuselüfter")
        subtitle: I18n.tr("Lüfter an den Anschlüssen des Mainboards")
        Column {
            visible: luefter.fans.length === 0
            width: parent.width
            spacing: 10
            bottomPadding: 10
            Text {
                width: parent.width
                text: I18n.tr("Keine steuerbaren Gehäuselüfter gefunden. Bei vielen Mainboards (z. B. ASUS) gibt der Lüfter-Chip seine Lüfter erst frei, wenn Gibeon OS ihn beim Start anmelden darf.")
                color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
            }
            CButton {
                text: luefter.needsRestart ? I18n.tr("Freigeschaltet – bitte neu starten") : I18n.tr("Mainboard-Lüfter freischalten")
                enabled: !luefter.busy && !luefter.needsRestart
                onClicked: luefter.unlockBoard()
            }
        }
        ModeButtons { visible: luefter.fans.length > 0; group: "case"; mode: luefter.caseMode; bottomPadding: 6 }
        SettingRow {
            visible: luefter.fans.length > 0 && luefter.caseMode !== "auto"
            label: I18n.tr("Richten sich nach")
            hint: I18n.tr("Beim Spielen wird vor allem die Grafikkarte warm – „Wärmerem Teil“ kühlt dann mit")
            CCombo {
                readonly property var keys: ["max", "cpu", "gpu"]
                readonly property var names: [I18n.tr("Wärmerem Teil"), I18n.tr("Prozessor"), I18n.tr("Grafikkarte")]
                label: I18n.tr("Richten sich nach")
                model: names
                value: names[Math.max(0, keys.indexOf(luefter.caseSource))]
                enabled: !luefter.busy
                onActivated: (t) => luefter.setSource(keys[names.indexOf(t)])
            }
        }
        Text {
            visible: luefter.fans.length > 0 && luefter.caseMode === "auto"
            width: parent.width
            topPadding: 6
            bottomPadding: 10
            text: I18n.tr("Das Mainboard regelt die Gehäuselüfter selbst – so wie im BIOS eingestellt.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
        }
        CurveEditor {
            visible: luefter.fans.length > 0 && luefter.caseMode !== "auto"
            group: "case"
            curve: luefter.caseCurve
            temp: root.caseTemp()
            percent: root.curveAt(luefter.caseCurve, root.caseTemp())
            danger: luefter.caseSource === "cpu" ? luefter.safety[1] : luefter.safety[0]
        }
        // einzelne Lüfter
        Repeater {
            model: luefter.fans
            delegate: Item {
                id: fanRow
                required property var modelData
                required property int index
                width: parent.width
                height: 64
                Rectangle { width: parent.width; height: 1; color: Theme.tint(0.05) }
                // Lüfter-Symbol, dreht sich mit der Drehzahl
                SvgIcon {
                    id: fanIcon
                    x: 0
                    anchors.verticalCenter: parent.verticalCenter
                    name: "fan"
                    size: 26
                    opacity: fanRow.modelData.rpm ? 1 : 0.4
                    RotationAnimation on rotation {
                        running: !!fanRow.modelData.rpm && root.visible
                        from: 0; to: 360; loops: Animation.Infinite
                        duration: Math.max(400, 600000 / Math.max(1, fanRow.modelData.rpm || 1))
                    }
                }
                Rectangle {
                    id: nameBox
                    x: 42
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(230, parent.width * 0.32); height: 34; radius: 8
                    color: Theme.ground
                    border.color: nameInput.activeFocus ? Theme.accent : Theme.hairline
                    TextInput {
                        id: nameInput
                        anchors.fill: parent
                        anchors.leftMargin: 10; anchors.rightMargin: 10
                        verticalAlignment: TextInput.AlignVCenter
                        text: fanRow.modelData.name
                        maximumLength: 40
                        color: Theme.text
                        selectionColor: Theme.accent
                        selectedTextColor: Theme.accentText
                        font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                        clip: true
                        onEditingFinished: if (text !== fanRow.modelData.name) luefter.setFanName(fanRow.modelData.id, text)
                    }
                    Text {
                        visible: nameInput.text.length === 0 && !nameInput.activeFocus
                        x: 10; anchors.verticalCenter: parent.verticalCenter
                        text: fanRow.modelData.label
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                    }
                }
                Column {
                    x: nameBox.x + nameBox.width + 18
                    width: parent.width - x - switchBox.width - 24
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5
                    Text {
                        text: (fanRow.modelData.rpm ? fanRow.modelData.rpm + I18n.tr(" U/min") : I18n.tr("steht"))
                              + (fanRow.modelData.prozent !== undefined && fanRow.modelData.prozent !== null ? "  ·  " + fanRow.modelData.prozent + " %" : "")
                              + (fanRow.modelData.name ? "  ·  " + fanRow.modelData.label : "")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                    Rectangle {
                        width: parent.width; height: 5; radius: 3
                        color: Theme.tint(0.08)
                        Rectangle {
                            width: parent.width * Math.max(0, Math.min(1, (fanRow.modelData.prozent || 0) / 100))
                            height: parent.height; radius: 3
                            color: Theme.accent
                            Behavior on width { NumberAnimation { duration: 300 } }
                        }
                    }
                }
                Row {
                    id: switchBox
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 10
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: fanRow.modelData.steuerbar ? I18n.tr("Mitsteuern") : I18n.tr("nur Anzeige")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                    CSwitch {
                        visible: fanRow.modelData.steuerbar
                        anchors.verticalCenter: parent.verticalCenter
                        checked: fanRow.modelData.gesteuert
                        enabled: !luefter.busy && luefter.caseMode !== "auto"
                        opacity: enabled ? 1 : 0.45
                        label: I18n.tr("Mitsteuern")
                        onToggled: (v) => luefter.setFanControlled(fanRow.modelData.id, v)
                    }
                }
            }
        }
    }

    Card {
        title: I18n.tr("Sicherheit")
        Text {
            width: parent.width
            bottomPadding: 6
            text: I18n.tr("Wird die Grafikkarte ") + luefter.safety[0] + I18n.tr(" °C oder der Prozessor ") + luefter.safety[1]
                  + I18n.tr(" °C warm, laufen alle gesteuerten Lüfter sofort mit voller Kraft – egal welche Kurve. Gehäuselüfter dürfen nur unter 50 °C stehen bleiben. Wird die Lüftersteuerung beendet, übernehmen Mainboard und Grafikkarte wieder selbst.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
        }
    }

    // Übernehmen
    Row {
        width: parent.width
        spacing: 10
        layoutDirection: Qt.RightToLeft
        CButton {
            text: luefter.busy ? I18n.tr("Wird übernommen …") : I18n.tr("Übernehmen")
            primary: true
            enabled: luefter.dirty && !luefter.busy && luefter.canSave
            onClicked: luefter.apply()
        }
        CButton {
            text: I18n.tr("Verwerfen")
            visible: luefter.dirty
            enabled: !luefter.busy
            onClicked: luefter.reset()
        }
        Text {
            width: parent.width - 260
            anchors.verticalCenter: parent.verticalCenter
            horizontalAlignment: Text.AlignRight
            text: luefter.note || (luefter.dirty ? I18n.tr("Noch nicht übernommen – zum Übernehmen wird das Administrator-Passwort gebraucht.") : "")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 12
        }
    }

    onVisibleChanged: luefter.setActive(visible)
    Component.onCompleted: luefter.setActive(visible)
    Component.onDestruction: luefter.setActive(false)
}
