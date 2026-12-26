import QtCore
import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtWebEngine
import Creative
import Studio

// Studio – Aufnehmen und Streamen im Gibeon-Look.
// Links Chat (Twitch/YouTube), Mitte Titel + Vorschau + Tonmischer, rechts Quellen und Knöpfe.
ApplicationWindow {
    id: win
    width: 1440
    height: 900
    minimumWidth: 1100
    minimumHeight: 700
    visible: true
    title: I18n.tr("Studio Broadcaster")
    color: Theme.ground

    readonly property var st: studio.state
    readonly property var cfg: st.cfg || ({})
    readonly property var acc: st.accounts || ({})
    readonly property bool locked: !!st.locked
    property string chatTab: acc.twitch && acc.twitch.connected ? "twitch" : "youtube"
    property string loginService: ""
    property string loginCode: ""
    property string loginUrl: ""
    property string categoryId: ""
    property string categoryName: ""
    property var categoryHits: []
    property string selected: ""                 // ausgewählte Quelle (id) in der aktiven Szene
    property int renaming: -1                    // Szene, deren Namen gerade bearbeitet wird
    property int webReload: 0                    // „Seite neu laden“ bei Browserquellen
    // Quellen der Szene – nur neu setzen, wenn sich wirklich etwas geändert hat (der Zustand kommt
    // jede Sekunde neu für die Uhr; sonst würde die Bühne ständig neu aufgebaut und Ziehen bräche ab)
    property var items: []
    property string itemsSig: ""
    property bool stageDragging: false
    onStChanged: syncItems()
    onStageDraggingChanged: if (!stageDragging) syncItems()
    function syncItems() {
        if (stageDragging)
            return
        const list = st.items || []
        const sig = JSON.stringify(list)
        if (sig !== itemsSig) {
            itemsSig = sig
            items = list
        }
    }
    Component.onCompleted: syncItems()

    // Rechtsklick auf eine Quelle (Liste oder Vorschau): Löschen und Co.
    function openSourceMenu(pos) {
        sourceMenu.pos = pos
        sourceMenu.popup()
    }
    CMenu {
        id: sourceMenu
        property int pos: -1
        readonly property var it: pos >= 0 && pos < win.items.length ? win.items[pos] : null
        CMenuItem { text: sourceMenu.it && sourceMenu.it.hidden ? I18n.tr("Einblenden") : I18n.tr("Ausblenden"); onTriggered: studio.setItem(sourceMenu.pos, "hidden", !(sourceMenu.it && sourceMenu.it.hidden)) }
        CMenuItem { text: I18n.tr("Bildfüllend"); onTriggered: studio.fillItem(sourceMenu.pos) }
        CMenuItem { text: I18n.tr("Nach vorne"); enabled: sourceMenu.pos < win.items.length - 1; onTriggered: studio.orderItem(sourceMenu.pos, 1) }
        CMenuItem { text: I18n.tr("Nach hinten"); enabled: sourceMenu.pos > 0; onTriggered: studio.orderItem(sourceMenu.pos, -1) }
        // Nur Capture-Karten (z. B. Konsole): Bild pur auf einem anderen Monitor – bei Kameras sinnlos
        Instantiator {
            model: sourceMenu.it && sourceMenu.it.kind === "capture" && Qt.application.screens.length > 1 ? Qt.application.screens : []
            delegate: CMenuItem {
                required property var modelData
                required property int index
                text: I18n.tr("Spiel auf Monitor %1 zeigen").arg(index + 1) + (modelData.model ? " (" + modelData.model + ")" : "")
                onTriggered: studio.projectItem(sourceMenu.pos, modelData.name)
            }
            onObjectAdded: (i, o) => sourceMenu.insertItem(4 + i, o)
            onObjectRemoved: (i, o) => sourceMenu.removeItem(o)
        }
        CMenuItem {
            text: I18n.tr("Monitor-Anzeige beenden")
            visible: !!(st.projector && st.projector.screen)
            onTriggered: studio.stopProjector()
        }
        CMenuSeparator {}
        CMenuItem { text: I18n.tr("Löschen"); danger: true; onTriggered: { studio.removeItem(sourceMenu.pos); win.selected = "" } }
    }

    // Monitor-Anzeige: nur Bild (und Ton) der Capture-Karte, ganz ohne Studio-Overlays
    Window {
        id: projectorWin
        readonly property var p: st.projector || ({})
        readonly property var target: {
            const list = Qt.application.screens
            for (let i = 0; i < list.length; i++)
                if (list[i].name === p.screen) return list[i]
            return null
        }
        visible: !!p.screen && target !== null
        screen: target || Qt.application.screens[0]
        x: target ? target.virtualX : 0
        y: target ? target.virtualY : 0
        width: target ? target.width : 1280
        height: target ? target.height : 720
        flags: Qt.Window | Qt.FramelessWindowHint
        color: "black"
        title: I18n.tr("Studio Broadcaster – ") + (p.label || I18n.tr("Capture-Karte"))
        onVisibleChanged: if (visible) showFullScreen()
        onClosing: studio.stopProjector()
        ProjectorView { anchors.fill: parent }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: containsMouse && hideCursor.running ? Qt.ArrowCursor : Qt.BlankCursor
            onPositionChanged: hideCursor.restart()
            onDoubleClicked: studio.stopProjector()
            Timer { id: hideCursor; interval: 2000 }
        }
        Shortcut { sequence: "Esc"; onActivated: studio.stopProjector() }
    }
    readonly property int selIndex: items.findIndex(i => i.id === win.selected)
    readonly property var selItem: selIndex >= 0 ? items[selIndex] : null
    readonly property string redLive: "#e5484d"
    // Breite der Spalten links und rechts: am Rand zwischen den Spalten ziehen, wird gespeichert
    property real leftWidth: cfg.left_w || 300
    property real rightWidth: cfg.right_w || 320
    readonly property int colMin: 220
    readonly property int colMax: Math.max(260, Math.min(560, (width - 480) / 2))

    onClosing: (close) => {
        if (studio.busyOutputs()) {
            close.accepted = false
            quitDialog.open = true
        } else {
            studio.shutdown()
        }
    }

    Connections {
        target: studio
        function onToast(text) { toast.show(text) }
        function onLoginCode(service, code, url) {
            win.loginService = code ? service : ""
            win.loginCode = code
            win.loginUrl = url
        }
        function onCategories(service, hits) { win.categoryHits = hits }
    }

    // Titel und Kategorie aus den Konten übernehmen, sobald sie geladen sind
    function syncTitle() {
        const t = acc.twitch && acc.twitch.connected ? acc.twitch : (acc.youtube && acc.youtube.connected ? acc.youtube : null)
        if (t && !titleField.activeFocus && !titleField.edited) {
            titleField.text = t.title
            categoryField.text = acc.twitch && acc.twitch.connected ? acc.twitch.category : ""
            win.categoryId = acc.twitch && acc.twitch.connected ? acc.twitch.categoryId : ""
            win.categoryName = categoryField.text
        }
    }
    onAccChanged: syncTitle()

    // Strg+1 … Strg+9: Szene wechseln
    Repeater {
        model: 9
        delegate: Item {
            required property int index
            Shortcut { sequence: "Ctrl+" + (index + 1); onActivated: studio.setScene(index) }
        }
    }
    Shortcut { sequence: "Delete"; enabled: win.selIndex >= 0 && !(win.activeFocusItem && win.activeFocusItem.cursorPosition !== undefined); onActivated: { studio.removeItem(win.selIndex); win.selected = "" } }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 4

        // ---------------- Links: Quellen und Umfrage ----------------
        ColumnLayout {
            id: leftCol
            Layout.fillHeight: true
            Layout.preferredWidth: win.leftWidth
            Layout.minimumWidth: win.leftWidth
            Layout.maximumWidth: win.leftWidth
            spacing: 14

            Card {
                id: sourcesPane
                Layout.fillWidth: true
                Layout.fillHeight: true
                Flickable {
                    anchors.fill: parent
                    anchors.margins: 16
                    contentHeight: srcCol.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    ColumnLayout {
                        id: srcCol
                        width: parent.width
                        spacing: 10
                        Heading { text: I18n.tr("Quellen in „%1“").arg(((st.scenes || [])[st.scene] || {name: ""}).name) }
                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: win.items.length ? I18n.tr("In der Vorschau anklicken und ziehen. An den Ecken größer oder kleiner ziehen, Doppelklick füllt das Bild.")
                                                   : I18n.tr("Diese Szene ist noch leer – füge unten eine Quelle hinzu.")
                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                        }
                        // vorne liegende Quellen stehen oben
                        Repeater {
                            model: win.items.slice().reverse()
                            delegate: SourceRow {
                                required property var modelData
                                required property int index
                                item: modelData
                                pos: win.items.length - 1 - index
                            }
                        }
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 6
                            rowSpacing: 6
                            CButton { Layout.fillWidth: true; text: I18n.tr("+ Bildschirm"); onClicked: selectAt(studio.addSource("screen")) }
                            CButton { Layout.fillWidth: true; text: I18n.tr("+ Kamera"); onClicked: selectAt(studio.addSource("camera")) }
                            CButton { Layout.fillWidth: true; text: I18n.tr("+ Capture-Karte"); onClicked: selectAt(studio.addSource("capture")) }
                            CButton { Layout.fillWidth: true; text: I18n.tr("+ Bild"); onClicked: imagePicker.open() }
                            CButton { Layout.fillWidth: true; Layout.columnSpan: 2; text: I18n.tr("+ Handy als Kamera (übers Heimnetz)"); onClicked: selectAt(studio.addSource("handy")) }
                            CButton { Layout.fillWidth: true; Layout.columnSpan: 2; text: I18n.tr("+ Browserquelle (Alerts, Spenden, Subs …)"); onClicked: selectAt(studio.addSource("browser")) }
                        }
                        // Elgato-Karten ohne Treiber: lieber klar sagen als still nichts zeigen
                        Repeater {
                            model: st.unsupported || []
                            delegate: Rectangle {
                                required property string modelData
                                Layout.fillWidth: true
                                implicitHeight: unsupText.implicitHeight + 18
                                radius: Theme.radiusRow
                                color: Qt.rgba(0.95, 0.55, 0.2, 0.14)
                                border.color: Qt.rgba(0.95, 0.55, 0.2, 0.5)
                                Text {
                                    id: unsupText
                                    anchors.fill: parent
                                    anchors.margins: 9
                                    wrapMode: Text.WordWrap
                                    text: modelData
                                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 11
                                }
                            }
                        }

                        // Einstellungen der ausgewählten Quelle
                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: !!win.selItem
                            spacing: 8
                            Divider { Layout.fillWidth: true; Layout.topMargin: 4 }
                            Heading { text: win.selItem ? win.selItem.label : "" }
                            Pick {
                                Layout.fillWidth: true
                                visible: !!win.selItem && (win.selItem.kind === "camera" || win.selItem.kind === "capture")
                                enabled: !win.locked
                                items: st.videoDevices || []
                                current: win.selItem ? win.selItem.device : ""
                                empty: I18n.tr("Keine Kamera gefunden")
                                onChosen: (id) => { if (win.selIndex >= 0 && id !== win.selItem.device) studio.setItem(win.selIndex, "device", id) }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                visible: !!win.selItem && (win.selItem.kind === "camera" || win.selItem.kind === "capture")
                                Text { text: I18n.tr("Abgerundete Ecken"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; Layout.fillWidth: true }
                                CSwitch { checked: !!(win.selItem && win.selItem.round); label: I18n.tr("Abgerundete Ecken"); onToggled: (v) => studio.setItem(win.selIndex, "round", v) }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                visible: !!win.selItem && (win.selItem.kind === "camera" || win.selItem.kind === "capture")
                                Column {
                                    Layout.fillWidth: true
                                    Text { text: I18n.tr("Grünen Hintergrund entfernen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
                                    Text { text: I18n.tr("Für Greenscreen und die Gibeon Kamera"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                                }
                                CSwitch { checked: !!(win.selItem && win.selItem.green); label: I18n.tr("Grünen Hintergrund entfernen"); onToggled: (v) => studio.setItem(win.selIndex, "green", v) }
                            }
                            // Grünschlüssel nachträglich verfeinern (live, ohne Neustart der Kamera)
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: !!win.selItem && !!win.selItem.green && (win.selItem.kind === "camera" || win.selItem.kind === "capture")
                                spacing: 2
                                KeySlider {
                                    title: I18n.tr("Toleranz")
                                    hint: I18n.tr("Höher: mehr Grüntöne werden durchsichtig. Bleibt ein grüner Rand, etwas erhöhen.")
                                    from: 8; to: 70; stepSize: 1
                                    value: win.selItem ? win.selItem.keyTol : 24
                                    shown: Math.round(value)
                                    onMoved: (v) => studio.setItem(win.selIndex, "keyTol", v)
                                }
                                KeySlider {
                                    title: I18n.tr("Weiche Kanten")
                                    hint: I18n.tr("Glättet die Kante um dich herum. Zu hoch: Haare und Finger werden durchscheinend.")
                                    from: 0; to: 32; stepSize: 1
                                    value: win.selItem ? win.selItem.keySoft : 3
                                    shown: Math.round(value)
                                    onMoved: (v) => studio.setItem(win.selIndex, "keySoft", v)
                                }
                                Text {
                                    text: I18n.tr("Standard wiederherstellen")
                                    color: Theme.accent
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: studio.setItem(win.selIndex, "keyReset", true) }
                                }
                            }
                            KeySlider {
                                Layout.fillWidth: true
                                visible: !!win.selItem
                                title: I18n.tr("Deckkraft")
                                hint: ""
                                from: 5; to: 100; stepSize: 1
                                value: win.selItem ? Math.round((win.selItem.opacity === undefined ? 1 : win.selItem.opacity) * 100) : 100
                                shown: Math.round(value) + " %"
                                onMoved: (v) => studio.setItem(win.selIndex, "opacity", v / 100)
                            }
                            // Browserquelle: Adresse und Seitengröße
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: !!win.selItem && win.selItem.kind === "browser"
                                spacing: 6
                                Field {
                                    Layout.fillWidth: true
                                    placeholderText: I18n.tr("Adresse, z. B. von StreamElements › Overlays › Alertbox")
                                    text: win.selItem && win.selItem.kind === "browser" ? win.selItem.url : ""
                                    onEditingFinished: if (win.selItem && text.trim() !== win.selItem.url) studio.setItem(win.selIndex, "url", text)
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text { text: I18n.tr("Seite"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                                    Field {
                                        Layout.fillWidth: true
                                        inputMethodHints: Qt.ImhDigitsOnly
                                        text: win.selItem ? String(win.selItem.bw) : ""
                                        onEditingFinished: if (win.selItem && parseInt(text) !== win.selItem.bw) studio.setItem(win.selIndex, "bw", parseInt(text) || 800)
                                    }
                                    Text { text: "×"; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                                    Field {
                                        Layout.fillWidth: true
                                        inputMethodHints: Qt.ImhDigitsOnly
                                        text: win.selItem ? String(win.selItem.bh) : ""
                                        onEditingFinished: if (win.selItem && parseInt(text) !== win.selItem.bh) studio.setItem(win.selIndex, "bh", parseInt(text) || 600)
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: I18n.tr("Hintergrund ist durchsichtig. In der Vorschau ziehen und an den Ecken skalieren. Töne der Seite (z. B. Alert-Sounds) kommen über den Desktop-Ton.")
                                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                }
                                CButton { Layout.fillWidth: true; text: I18n.tr("Seite neu laden"); onClicked: win.webReload++ }
                            }
                            // Handy als Kamera: QR-Code zum Verbinden, Zustand, Hoch-/Querformat
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: !!win.selItem && win.selItem.kind === "handy"
                                spacing: 8
                                readonly property var h: win.selItem && win.selItem.kind === "handy" ? win.selItem : ({})
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 12
                                    Rectangle {
                                        Layout.preferredWidth: 132
                                        Layout.preferredHeight: 132
                                        radius: 14
                                        color: "white"
                                        border.color: Theme.hairline
                                        Image {
                                            anchors.fill: parent
                                            anchors.margins: 6
                                            source: parent.parent.parent.h.handyQr || ""
                                            sourceSize.width: 240
                                            sourceSize.height: 240
                                            smooth: false
                                            fillMode: Image.PreserveAspectFit
                                        }
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        RowLayout {
                                            spacing: 6
                                            Rectangle { width: 9; height: 9; radius: 4.5; color: parent.parent.parent.parent.h.handyOn ? Theme.ok : Theme.textMuted }
                                            Text {
                                                text: parent.parent.parent.parent.h.handyOn ? I18n.tr("Handy verbunden") : I18n.tr("Wartet aufs Handy")
                                                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                                            }
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            wrapMode: Text.WordWrap
                                            text: I18n.tr("Am besten mit der App Gibeon OS: unten „Kamera“ › „QR-Code scannen“. Oder den Code mit der Handy-Kamera scannen und im Browser „Kamera starten“ tippen – dort warnt der Browser beim ersten Mal vor dem Zertifikat: „Erweitert“ › „Weiter“. Die Verbindung bleibt in deinem Heimnetz.")
                                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                        }
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: parent.h.handyUrl || parent.h.handyFehler || ""
                                    elide: Text.ElideMiddle
                                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                }
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    CSwitch {
                                        checked: !!parent.parent.h.hochkant
                                        label: I18n.tr("Hochformat")
                                        onToggled: (v) => studio.setItem(win.selIndex, "hochkant", v)
                                    }
                                    Text { text: I18n.tr("Hochformat (Handy senkrecht)"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.fillWidth: true }
                                    CButton { text: I18n.tr("Neuer Link"); onClicked: studio.setItem(win.selIndex, "neuerLink", true) }
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                CButton { Layout.fillWidth: true; text: I18n.tr("Bildfüllend"); onClicked: studio.fillItem(win.selIndex) }
                                CButton { Layout.fillWidth: true; danger: true; text: I18n.tr("Entfernen"); onClicked: { studio.removeItem(win.selIndex); win.selected = "" } }
                            }
                        }
                    }
                }
            }

            // ---------------- Umfrage ----------------
            Card {
                id: pollPane
                Layout.fillWidth: true
                Layout.preferredHeight: pollPaneCol.implicitHeight + 28
                readonly property var p: st.poll || ({})
                readonly property bool running: p.phase === "laeuft"
                ColumnLayout {
                    id: pollPaneCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 14
                    spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Heading { text: I18n.tr("Umfrage"); Layout.fillWidth: true }
                        Badge {
                            visible: pollPane.running
                            text: Math.floor((pollPane.p.remaining || 0) / 60) + ":" + String((pollPane.p.remaining || 0) % 60).padStart(2, "0")
                            fill: win.redLive
                            pulse: true
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: pollPane.running ? (pollPane.p.question || "") + " · " + (pollPane.p.total || 0) + I18n.tr(" Stimmen")
                              : pollPane.p.phase === "ergebnis" ? I18n.tr("Ergebnis: ") + (pollPane.p.total || 0) + I18n.tr(" Stimmen")
                              : I18n.tr("Frage stellen – der Chat stimmt mit !1, !2 … ab, das Ergebnis erscheint im Bild.")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        CButton { Layout.fillWidth: true; primary: !pollPane.running; text: pollPane.running ? I18n.tr("Ansehen") : I18n.tr("Neue Umfrage …"); onClicked: pollDialog.open = true }
                        CButton { visible: pollPane.running; text: I18n.tr("Beenden"); onClicked: studio.endPoll() }
                    }
                }
            }
        }

        ColumnResizer { side: "left" }

        // ---------------- Mitte ----------------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // Titel, Kategorie, Konten
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Field {
                    id: titleField
                    property bool edited: false
                    Layout.fillWidth: true
                    placeholderText: I18n.tr("Stream-Titel")
                    onTextEdited: edited = true
                    onAccepted: applyBtn.clicked()
                }
                Field {
                    id: categoryField
                    Layout.preferredWidth: 220
                    placeholderText: I18n.tr("Kategorie (Twitch)")
                    visible: !!(acc.twitch && acc.twitch.connected)
                    onTextEdited: { win.categoryId = ""; catTimer.restart(); titleField.edited = true }
                    Timer { id: catTimer; interval: 300; onTriggered: studio.searchCategory(categoryField.text) }
                    Popup {
                        y: parent.height + 4
                        width: parent.width
                        visible: categoryField.activeFocus && win.categoryHits.length > 0 && win.categoryId === ""
                        padding: 6
                        background: Rectangle { radius: Theme.radiusRow; color: Theme.surface; border.color: Theme.hairline }
                        contentItem: Column {
                            spacing: 2
                            Repeater {
                                model: win.categoryHits
                                delegate: Rectangle {
                                    required property var modelData
                                    width: parent ? parent.width : 0
                                    height: 32
                                    radius: 8
                                    color: hit.containsMouse ? Theme.hover : "transparent"
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        x: 10
                                        width: parent.width - 20
                                        elide: Text.ElideRight
                                        text: modelData.name
                                        color: Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                    }
                                    MouseArea {
                                        id: hit
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        onClicked: {
                                            win.categoryId = modelData.id
                                            win.categoryName = modelData.name
                                            categoryField.text = modelData.name
                                            win.categoryHits = []
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                CButton {
                    id: applyBtn
                    primary: true
                    text: I18n.tr("Übernehmen")
                    enabled: (acc.twitch && acc.twitch.connected) || (acc.youtube && acc.youtube.connected)
                    onClicked: {
                        studio.applyTitle(titleField.text, win.categoryId, win.categoryName)
                        titleField.edited = false
                    }
                }
                AccountChip { service: "twitch"; label: I18n.tr("Twitch"); dotColor: "#9f7aea" }
                AccountChip { service: "youtube"; label: I18n.tr("YouTube"); dotColor: "#ff4e45" }
            }

            // Vorschau
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 16
                color: "#0b0d12"
                clip: true

                Preview {
                    id: preview
                    anchors.fill: parent
                    anchors.margins: 1
                }

                // Bearbeiten direkt im Bild: Quelle anklicken, ziehen zum Verschieben,
                // an den Ecken ziehen zum Vergrößern/Verkleinern (Seitenverhältnis bleibt)
                Item {
                    id: stage
                    readonly property real fitW: preview ? Math.min(preview.width, preview.height * 16 / 9) : 0
                    x: preview ? preview.x + (preview.width - fitW) / 2 : 0
                    y: preview ? preview.y + (preview.height - fitW * 9 / 16) / 2 : 0
                    width: fitW
                    height: fitW * 9 / 16
                    readonly property real snap: 0.012

                    function snapX(x, w) {
                        for (const t of [0, 1 - w, (1 - w) / 2])
                            if (Math.abs(x - t) < snap) return t
                        return x
                    }
                    function snapY(y, h) {
                        for (const t of [0, 1 - h, (1 - h) / 2])
                            if (Math.abs(y - t) < snap) return t
                        return y
                    }

                    MouseArea { anchors.fill: parent; onPressed: win.selected = "" }

                    Repeater {
                        model: win.items
                        delegate: Item {
                            id: box
                            required property var modelData
                            required property int index
                            readonly property bool sel: win.selected === modelData.id
                            readonly property real ratio: modelData.h / Math.max(0.0001, modelData.w)
                            visible: modelData.ok && !modelData.hidden
                            z: index + 1
                            // Beim Ziehen gilt die eigene Lage (lx/ly/lw); erst beim Loslassen wird
                            // gespeichert und die Liste neu geladen.
                            property bool dragging: false
                            property real lx: 0
                            property real ly: 0
                            property real lw: 0
                            function startDrag() { lx = modelData.x; ly = modelData.y; lw = modelData.w; dragging = true; win.stageDragging = true }
                            function dragTo(nx, ny, nw) {
                                lw = Math.max(0.03, Math.min(4.0, nw))
                                lx = Math.max(-lw + 0.03, Math.min(0.97, nx))
                                ly = Math.max(-lw * ratio + 0.03, Math.min(0.97, ny))
                                studio.dragItem(index, lx, ly, lw)
                            }
                            function endDrag() {
                                if (!dragging) return
                                studio.moveItem(index, lx, ly, lw)   // speichert; Liste folgt gleich
                                dragging = false
                                win.stageDragging = false
                            }
                            x: (dragging ? lx : modelData.x) * stage.width
                            y: (dragging ? ly : modelData.y) * stage.height
                            width: (dragging ? lw : modelData.w) * stage.width
                            height: (dragging ? lw * ratio : modelData.h) * stage.height

                            // Kein Rahmen um die Ebene (auch nicht in der Vorschau) – die Auswahl zeigen das
                            // Namensschild und die Eckpunkte; beim Drüberfahren nur eine dezente Linie
                            Rectangle {
                                anchors.fill: parent
                                color: "transparent"
                                visible: body.containsMouse && !box.sel
                                radius: box.modelData.round ? Math.min(width, height) * 0.14 : 0
                                border.width: 1
                                border.color: Qt.rgba(1, 1, 1, 0.35)
                            }
                            Rectangle {
                                visible: box.sel
                                x: 6; y: 6
                                width: selName.implicitWidth + 14; height: 22; radius: 6
                                color: Theme.accent
                                Text { id: selName; anchors.centerIn: parent; text: box.modelData.label; color: Theme.accentText; font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true }
                            }

                            MouseArea {
                                id: body
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                                property real sx; property real sy; property real ox; property real oy
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onPressed: (m) => {
                                    win.selected = box.modelData.id
                                    if (m.button === Qt.RightButton) {
                                        win.openSourceMenu(box.index)
                                        return
                                    }
                                    const p = mapToItem(stage, m.x, m.y)
                                    sx = p.x; sy = p.y; ox = box.modelData.x; oy = box.modelData.y
                                    box.startDrag()
                                }
                                onPositionChanged: (m) => {
                                    if (!pressed || !box.dragging) return
                                    // Koordinaten über die Bühne (die sich nicht bewegt) – das Feld selbst wandert mit
                                    const p = mapToItem(stage, m.x, m.y)
                                    const w = box.lw, h = box.lw * box.ratio
                                    const nx = stage.snapX(ox + (p.x - sx) / stage.width, w)
                                    const ny = stage.snapY(oy + (p.y - sy) / stage.height, h)
                                    box.dragTo(nx, ny, w)
                                }
                                onReleased: box.endDrag()
                                onCanceled: box.endDrag()
                                onDoubleClicked: studio.fillItem(box.index)
                            }

                            // Ecken: proportional skalieren, die gegenüberliegende Ecke bleibt stehen
                            Repeater {
                                model: box.sel ? [[0, 0], [1, 0], [0, 1], [1, 1]] : []
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property int cx: modelData[0]
                                    readonly property int cy: modelData[1]
                                    width: 14; height: 14; radius: 4
                                    x: cx * box.width - width / 2
                                    y: cy * box.height - height / 2
                                    color: "white"
                                    border.color: Theme.accent
                                    border.width: 2
                                    MouseArea {
                                        anchors.fill: parent
                                        anchors.margins: -6
                                        cursorShape: (parent.cx === parent.cy) ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
                                        property real ax; property real ay
                                        onPressed: {
                                            const d = box.modelData
                                            ax = parent.cx ? d.x : d.x + d.w          // Gegenecke in Anteilen
                                            ay = parent.cy ? d.y : d.y + d.h
                                            box.startDrag()
                                        }
                                        onReleased: box.endDrag()
                                        onCanceled: box.endDrag()
                                        onPositionChanged: (m) => {
                                            if (!pressed) return
                                            const p = mapToItem(stage, m.x, m.y)
                                            const fx = p.x / stage.width, fy = p.y / stage.height
                                            // Breite aus der Maus – waagrecht oder senkrecht, was weiter reicht
                                            const w = Math.max(0.03, Math.max(Math.abs(fx - ax), Math.abs(fy - ay) / box.ratio))
                                            const h = w * box.ratio
                                            const nx = parent.cx ? ax : ax - w
                                            const ny = parent.cy ? ay : ay - h
                                            box.dragTo(nx, ny, w)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                Column {
                    anchors.centerIn: parent
                    spacing: 12
                    visible: win.items.some(i => i.kind === "screen") && !st.screenReady
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: st.screenAsking ? I18n.tr("Wähle im Fenster von KDE aus, was Studio zeigen soll.") : I18n.tr("Noch kein Bildschirm gewählt.")
                        color: "#dce6ff"
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                    }
                    CButton {
                        anchors.horizontalCenter: parent.horizontalCenter
                        visible: !st.screenAsking
                        primary: true
                        text: I18n.tr("Bildschirm oder Fenster wählen")
                        onClicked: studio.chooseScreen()
                    }
                }
                Row {
                    x: 14; y: 14
                    spacing: 8
                    Badge { visible: !!st.live; text: I18n.tr("LIVE  ") + st.liveTime; fill: win.redLive; pulse: true }
                    // Ampel je Ziel: kommt der Upload hinterher?
                    Repeater {
                        model: st.live ? (st.upload || []) : []
                        delegate: Rectangle {
                            id: upItem
                            required property var modelData
                            readonly property color dot: modelData.state === "gut" ? "#3ecf8e" : modelData.state === "wackelig" ? "#f5b544" : "#e5484d"
                            height: 26
                            width: upRow.implicitWidth + 18
                            radius: 8
                            color: Qt.rgba(0.07, 0.08, 0.1, 0.78)
                            border.color: modelData.state === "gut" ? "transparent" : dot
                            Row {
                                id: upRow
                                anchors.centerIn: parent
                                spacing: 6
                                Rectangle {
                                    width: 8; height: 8; radius: 4
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: upItem.dot
                                    SequentialAnimation on opacity {
                                        running: upItem.modelData.state === "schlecht"
                                        loops: Animation.Infinite
                                        NumberAnimation { to: 0.3; duration: 400 }
                                        NumberAnimation { to: 1; duration: 400 }
                                    }
                                }
                                Text {
                                    text: upItem.modelData.label + (upItem.modelData.state === "gut" ? I18n.tr("  flüssig")
                                          : upItem.modelData.state === "wackelig" ? I18n.tr("  wackelig") : I18n.tr("  Upload zu langsam"))
                                    color: "white"; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true
                                }
                            }
                            ToolTip.visible: upHover.containsMouse
                            ToolTip.text: modelData.state === "gut" ? I18n.tr("Der Upload kommt hinterher.")
                                : I18n.tr("Rückstau ") + modelData.backlog.toFixed(1) + I18n.tr(" s – deine Leitung schafft die Bitrate gerade nicht. Bitrate senken hilft.")
                            MouseArea { id: upHover; anchors.fill: parent; hoverEnabled: true }
                        }
                    }
                    Badge { visible: !!st.recording; text: I18n.tr("● Aufnahme  ") + st.recTime; fill: Qt.rgba(0.07, 0.08, 0.1, 0.78) }
                }
                Text {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 12
                    text: (st.live ? (st.liveTargets || []).map(t => ({ twitch: I18n.tr("Twitch"), youtube: I18n.tr("YouTube"), kick: I18n.tr("Kick"), tiktok: I18n.tr("TikTok") })[t] || I18n.tr("Eigener Server")).join(" · ") + "  ·  " : "") + st.encoder
                    color: Qt.rgba(0.86, 0.9, 1, 0.55)
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 12
                    visible: !!st.error
                    height: errText.implicitHeight + 16
                    radius: 10
                    color: Qt.rgba(0.9, 0.28, 0.3, 0.92)
                    Text { id: errText; anchors.centerIn: parent; width: parent.width - 20; wrapMode: Text.WordWrap; text: st.error || ""; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 12 }
                }
            }

            // Szenen
            RowLayout {
                Layout.fillWidth: true
                spacing: 6
                Text { text: I18n.tr("Szenen"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true; rightPadding: 4 }
                Repeater {
                    model: st.scenes || []
                    delegate: Rectangle {
                        id: chipScene
                        required property var modelData
                        required property int index
                        readonly property bool cur: index === st.scene
                        implicitHeight: 36
                        implicitWidth: (win.renaming === index ? 160 : sceneLabel.implicitWidth) + 30
                        radius: Theme.radiusRow
                        color: cur ? Theme.accent : (sca.containsMouse ? Theme.hover : Theme.surface)
                        border.color: cur ? "transparent" : Theme.hairline
                        Behavior on color { ColorAnimation { duration: 120 } }
                        Text {
                            id: sceneLabel
                            visible: win.renaming !== chipScene.index
                            anchors.centerIn: parent
                            text: chipScene.modelData.name
                            color: chipScene.cur ? Theme.accentText : Theme.text
                            font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: chipScene.cur
                        }
                        MouseArea {
                            id: sca
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (m) => {
                                if (m.button === Qt.RightButton) { sceneMenu.popup(); return }
                                win.selected = ""
                                studio.setScene(chipScene.index)
                            }
                            onDoubleClicked: win.renaming = chipScene.index
                        }
                        TextField {
                            GibeonT.ContextMenu.menu: CTextMenu {}
                            visible: win.renaming === chipScene.index
                            anchors.fill: parent
                            anchors.margins: 3
                            text: chipScene.modelData.name
                            color: Theme.accentText
                            font.family: Theme.fontFamily; font.pixelSize: 13
                            background: Item {}
                            onVisibleChanged: if (visible) { forceActiveFocus(); selectAll() }
                            onAccepted: { studio.renameScene(chipScene.index, text); win.renaming = -1 }
                            onActiveFocusChanged: if (!activeFocus && visible) { studio.renameScene(chipScene.index, text); win.renaming = -1 }
                            Keys.onEscapePressed: win.renaming = -1
                        }
                        CMenu {
                            id: sceneMenu
                            CMenuItem { text: I18n.tr("Umbenennen"); onTriggered: win.renaming = chipScene.index }
                            CMenuItem { text: I18n.tr("Duplizieren"); onTriggered: studio.duplicateScene(chipScene.index) }
                            CMenuItem { text: I18n.tr("Löschen"); enabled: (st.scenes || []).length > 1; onTriggered: studio.removeScene(chipScene.index) }
                        }
                    }
                }
                IconBtn { icon: "plus"; tip: I18n.tr("Neue Szene"); onClicked: { win.selected = ""; studio.addScene() } }
                Item { Layout.fillWidth: true }
                Text {
                    text: I18n.tr("Strg+1 … 9 wechselt die Szene")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                }
            }

            // Tonmischer
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                AudioStrip { slot: "mic"; label: I18n.tr("Mikrofon") }
                AudioStrip { slot: "desktop"; label: I18n.tr("Desktop-Ton") }
                AudioStrip { slot: "extra"; label: I18n.tr("Weitere Tonquelle") }
            }
        }

        ColumnResizer { side: "right" }

        // ---------------- Rechts: Chat, Einstellungen, Live / Aufnahme ----------------
        ColumnLayout {
            id: rightCol
            Layout.fillHeight: true
            Layout.preferredWidth: win.rightWidth
            Layout.minimumWidth: win.rightWidth
            Layout.maximumWidth: win.rightWidth
            spacing: 14

            // ---------------- Chat ----------------
            Card {
                id: chatPane
                Layout.fillWidth: true
                Layout.fillHeight: !!cfg.chat_open
                Layout.preferredHeight: cfg.chat_open ? -1 : 52

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 10
                    visible: cfg.chat_open

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: ["twitch", "youtube"].concat(acc.kick && acc.kick.connected ? ["kick"] : [])
                            delegate: Pill {
                                required property string modelData
                                Layout.fillWidth: true
                                text: modelData === "twitch" ? I18n.tr("Twitch") : modelData === "kick" ? I18n.tr("Kick") : "YouTube"
                                dot: modelData === "twitch" ? "#9f7aea" : modelData === "kick" ? "#53fc18" : "#ff4e45"
                                checked: win.chatTab === modelData
                                onClicked: win.chatTab = modelData
                            }
                        }
                        IconBtn { icon: "chevron-down"; tip: I18n.tr("Chat einklappen"); onClicked: studio.set("chat_open", false) }
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        readonly property var a: acc[win.chatTab] || ({})

                        Rectangle {
                            anchors.fill: parent
                            radius: Theme.radiusRow
                            color: Theme.raised
                            clip: true
                            CWebMenu { id: chatMenu; view: chatView }
                            WebEngineView {
                                id: chatView
                                onContextMenuRequested: (request) => chatMenu.show(request)
                                anchors.fill: parent
                                anchors.margins: 1
                                visible: !!parent.parent.a.chat
                                url: parent.parent.a.chat || "about:blank"
                                backgroundColor: Theme.raised
                                settings.javascriptCanOpenWindows: false
                                profile: WebEngineProfile {
                                    storageName: "gibeon-studio-chat"
                                    offTheRecord: false
                                    persistentCookiesPolicy: WebEngineProfile.ForcePersistentCookies
                                }
                                // Eigenes Eingabefeld unten – das der Seite ausblenden, Hintergrund angleichen
                                onLoadingChanged: (info) => {
                                    if (info.status !== WebEngineView.LoadSucceededStatus)
                                        return
                                    const css = ".chat-input, .chat-input-tray__open, yt-live-chat-message-input-renderer, #input-panel"
                                        + "{display:none!important} body{background:" + Theme.raised + "!important}"
                                    runJavaScript("(function(){var s=document.createElement('style');s.textContent="
                                                  + JSON.stringify(css) + ";document.head.appendChild(s);})()")
                                }
                            }
                            Column {
                                anchors.centerIn: parent
                                width: parent.width - 40
                                spacing: 12
                                visible: !chatView.visible
                                Text {
                                    width: parent.width
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.WordWrap
                                    color: Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    text: win.chatTab === "kick" ? I18n.tr("Kick-Chat wird geladen …") : !parent.parent.parent.a.connected
                                          ? I18n.tr("Melde dich bei ") + (win.chatTab === "twitch" ? I18n.tr("Twitch") : "YouTube") + I18n.tr(" an – dann erscheint hier dein Chat.")
                                          : (win.chatTab === "youtube" ? I18n.tr("Der YouTube-Chat erscheint, sobald deine Übertragung bereit ist.") : I18n.tr("Chat wird geladen …"))
                                }
                                CButton {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    visible: !parent.parent.parent.a.connected
                                    primary: true
                                    text: "Mit " + (win.chatTab === "twitch" ? I18n.tr("Twitch") : "YouTube") + I18n.tr(" anmelden")
                                    onClicked: studio.login(win.chatTab)
                                }
                                CButton {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    visible: parent.parent.parent.a.connected && win.chatTab === "youtube"
                                    text: I18n.tr("Neu laden")
                                    onClicked: studio.reloadChannel("youtube")
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        visible: win.chatTab !== "kick"            // bei Kick schreibst du direkt im Chat oben
                    enabled: !!(acc[win.chatTab] && acc[win.chatTab].connected)
                        opacity: enabled ? 1 : 0.5
                        Field {
                            id: chatInput
                            Layout.fillWidth: true
                            placeholderText: I18n.tr("Nachricht an den Chat")
                            onAccepted: { studio.sendChat(win.chatTab, text); text = "" }
                        }
                        IconBtn { icon: "send"; tip: I18n.tr("Senden"); onClicked: { studio.sendChat(win.chatTab, chatInput.text); chatInput.text = "" } }
                    }
                }
                RowLayout {
                    visible: !cfg.chat_open
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 8
                    Text { text: I18n.tr("Chat"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true; Layout.fillWidth: true }
                    IconBtn { icon: "chevron-down"; turn: 180; tip: I18n.tr("Chat zeigen"); onClicked: studio.set("chat_open", true) }
                }
            }

        Card {
            Layout.fillWidth: true
            Layout.fillHeight: !cfg.chat_open
            Layout.preferredHeight: cfg.chat_open ? Math.min(side.implicitHeight + buttons.height + 60, rightCol.height * 0.6) : -1

            Flickable {
                anchors.fill: parent
                anchors.margins: 16
                anchors.bottomMargin: buttons.height + 28
                contentHeight: side.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds

                ColumnLayout {
                    id: side
                    width: parent.width
                    spacing: 10

                    Heading { text: I18n.tr("Einstellungen") }
                    Repeater {
                        model: [
                            [I18n.tr("Live an"), ["twitch", "youtube", "kick", "tiktok", "custom"].filter(k => cfg.targets && cfg.targets[k])
                                         .map(k => ({ twitch: I18n.tr("Twitch"), youtube: "YouTube", kick: I18n.tr("Kick"), tiktok: "TikTok", custom: I18n.tr("Eigener Server") })[k]).join(", ") || I18n.tr("noch kein Ziel")],
                            [I18n.tr("Bild"), (st.canvasHeight === 2160 ? "4K" : st.canvasHeight + "p") + " · " + st.canvasFps + I18n.tr(" Bilder/s")],
                            [I18n.tr("Stream"), (cfg.stream_res && cfg.stream_res !== "gleich" ? cfg.stream_res + "p" : I18n.tr("wie Bild")) + (cfg.stream_fps === "30" && st.canvasFps > 30 ? I18n.tr(" · 30 Bilder/s") : "") + " · " + ((cfg.kbps || 6000) / 1000).toFixed(1) + I18n.tr(" Mbit/s")],
                            [I18n.tr("Aufnahme"), (cfg.format || "mp4").toUpperCase() + " · " + ({ normal: I18n.tr("Normal"), hoch: I18n.tr("Hoch"), "sehr-hoch": I18n.tr("Sehr hoch") })[cfg.rec_quality || "normal"] + (cfg.upscale && cfg.upscale !== "aus" ? I18n.tr(" · danach 4K") : "")
                                         + (({ kamera: I18n.tr(" · Spiel + Kamera"), spiel: I18n.tr(" · nur Spiel") })[cfg.rec_inhalt || "alles"] || "")],
                            [I18n.tr("Kodierer"), cfg.encoder === "cpu" ? I18n.tr("Prozessor") : (st.encoder || I18n.tr("Automatisch"))]
                        ]
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            Text { text: modelData[0]; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.preferredWidth: 70 }
                            Text { text: modelData[1]; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                        }
                    }
                    CButton { Layout.fillWidth: true; text: I18n.tr("Einstellungen …"); onClicked: settingsDialog.open = true }
                    CButton { Layout.fillWidth: true; text: I18n.tr("Plattformen einrichten …"); onClicked: { settingsDialog.tab = "ziele"; settingsDialog.open = true } }
                    CButton { Layout.fillWidth: true; text: I18n.tr("Aufnahmen öffnen"); onClicked: studio.openRecordings() }
                    CButton { Layout.fillWidth: true; text: I18n.tr("Aufnahme in 4K umwandeln …"); onClicked: videoPicker.open() }
                    CButton { Layout.fillWidth: true; visible: studio.broadcastAvailable; text: I18n.tr("Broadcast (Mikrofon & Kamera) …"); onClicked: studio.openBroadcast() }
                    // laufendes Hochskalieren
                    Rectangle {
                        Layout.fillWidth: true
                        visible: !!(st.upscaleJob && st.upscaleJob.file)
                        implicitHeight: upCol.implicitHeight + 20
                        radius: Theme.radiusRow
                        color: Theme.raised
                        ColumnLayout {
                            id: upCol
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 6
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "4K (" + ((st.upscaleJob || {}).art === "ki" ? "KI" : "schnell") + "): " + ((st.upscaleJob || {}).pct || 0) + " %" + (st.upscaleQueue ? I18n.tr("  · noch ") + st.upscaleQueue + I18n.tr(" in der Warteschlange") : ""); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                                IconBtn { width: 28; height: 28; icon: "close"; tip: I18n.tr("Abbrechen"); onClicked: studio.cancelUpscale() }
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                height: 6; radius: 3
                                color: Theme.tint(0.1)
                                Rectangle { width: parent.width * ((st.upscaleJob || {}).pct || 0) / 100; height: 6; radius: 3; color: Theme.accent }
                            }
                        }
                    }
                }
            }

            Column {
                id: buttons
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: 16
                spacing: 8
                BigButton {
                    width: parent.width
                    text: st.live ? I18n.tr("Live beenden  ·  ") + st.liveTime : I18n.tr("Live gehen")
                    fill: win.redLive
                    onClicked: studio.toggleLive()
                }
                BigButton {
                    width: parent.width
                    text: st.recording ? I18n.tr("Aufnahme stoppen  ·  ") + st.recTime : I18n.tr("Aufnehmen")
                    fill: st.recording ? Theme.tint(0.16) : Theme.tint(0.08)
                    textColor: Theme.text
                    onClicked: studio.toggleRecord()
                }
            }
        }
        }
    }

    // Browserquellen: Seiten unsichtbar rendern (1 px großer Ausschnitt) und Bild für Bild ans Mischpult
    // geben – mit durchsichtigem Hintergrund, so wie OBS-Browserquellen
    WebEngineProfile {
        id: webProfile
        storageName: "gibeon-studio-quellen"
        offTheRecord: false
        persistentCookiesPolicy: WebEngineProfile.ForcePersistentCookies
    }
    Item {
        id: webHost
        x: 0; y: 0; z: -1
        width: 1; height: 1
        clip: true
        Repeater {
            model: st.webSources || []
            delegate: WebEngineView {
                id: wv
                required property var modelData
                property bool busy: false
                width: modelData.w
                height: modelData.h
                url: modelData.url
                profile: webProfile
                backgroundColor: "transparent"
                settings.javascriptCanOpenWindows: false
                settings.playbackRequiresUserGesture: false
                Connections { target: win; function onWebReloadChanged() { wv.reload() } }
                // Umfrage-Einblendung: Zustand und eigenes CSS hineinreichen
                Connections {
                    target: studio
                    enabled: !!wv.modelData.poll
                    function onPollUpdate(js) { wv.runJavaScript("window.gibeonUmfrage && window.gibeonUmfrage.apply(null, " + js + ")") }
                }
                onLoadingChanged: (info) => { if (wv.modelData.poll && info.status === WebEngineView.LoadSucceededStatus) studio.pollRefresh() }
                Timer {
                    interval: Math.round(1000 / Math.min(30, st.canvasFps || 30))
                    running: true
                    repeat: true
                    onTriggered: {
                        if (wv.busy) return
                        wv.busy = true
                        if (!wv.grabToImage(function (r) { studio.pushWeb(wv.modelData.key, r.image); wv.busy = false },
                                            Qt.size(wv.modelData.w, wv.modelData.h)))
                            wv.busy = false
                    }
                }
            }
        }
    }

    function selectAt(pos) {
        if (pos >= 0 && pos < win.items.length)
            win.selected = win.items[pos].id
    }

    // Fertige Aufnahme nachträglich auf 4K bringen
    FilePicker {
        id: videoPicker
        mode: "open"
        title: I18n.tr("Aufnahme in 4K umwandeln")
        nameFilters: ["*.mp4", "*.mkv", "*.mov"]
        startFolder: StandardPaths.writableLocation(StandardPaths.MoviesLocation) + "/Studio"
        onAccepted: (url) => studio.upscaleFile(url.toString())
    }

    ImagePicker {
        id: imagePicker
        title: I18n.tr("Bild für die Szene wählen")
        acceptText: I18n.tr("Einfügen")
        onAccepted: (url) => win.selectAt(studio.addImage(url.toString()))
    }

    // ---------------- Update (nur AppImage für andere Linux-Systeme) ----------------
    Rectangle {
        id: updateBar
        z: 40
        visible: appUpdate.visible && !updateDialog.open
        anchors.horizontalCenter: parent.horizontalCenter
        y: 10
        width: updRow.implicitWidth + 24
        height: 46
        radius: 12
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)
        border.color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.45)
        RowLayout {
            id: updRow
            anchors.centerIn: parent
            spacing: 10
            Column {
                Text { text: appUpdate.phase === "ready" ? I18n.tr("Update geladen") : I18n.tr("Update verfügbar: Version ") + appUpdate.version; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                Text { text: I18n.tr("Studio und Broadcast werden zusammen aktualisiert"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
            }
            CButton { text: I18n.tr("Später"); onClicked: appUpdate.later() }
            CButton { primary: true; text: appUpdate.phase === "ready" ? I18n.tr("Neu starten") : I18n.tr("Jetzt aktualisieren"); onClicked: updateDialog.open = true }
        }
    }
    Rectangle {
        id: updateDialog
        property bool open: false
        anchors.fill: parent
        z: 41
        visible: open
        color: Qt.rgba(0, 0, 0, 0.5)
        MouseArea { anchors.fill: parent }
        Rectangle {
            anchors.centerIn: parent
            width: 460
            height: updCol.implicitHeight + 40
            radius: Theme.radiusMenu
            color: Theme.surface
            border.color: Theme.hairline
            ColumnLayout {
                id: updCol
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 20
                spacing: 8
                Heading { text: I18n.tr("Update auf Version ") + appUpdate.version }
                Text {
                    text: I18n.tr("Installiert: ") + (appUpdate.currentVersion || "–") + I18n.tr(" · Download ") + appUpdate.sizeMb + I18n.tr(" MB")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                Text { visible: appUpdate.studioNotes.length > 0; Layout.topMargin: 6; text: I18n.tr("Studio"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                Repeater {
                    model: appUpdate.studioNotes
                    delegate: Text { required property string modelData; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "•  " + modelData; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
                }
                Text { visible: appUpdate.broadcastNotes.length > 0; Layout.topMargin: 6; text: I18n.tr("Broadcast"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                Repeater {
                    model: appUpdate.broadcastNotes
                    delegate: Text { required property string modelData; Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "•  " + modelData; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.topMargin: 10
                    visible: appUpdate.phase === "loading" || appUpdate.phase === "ready"
                    height: 6; radius: 3
                    color: Theme.tint(0.1)
                    Rectangle { width: parent.width * appUpdate.progressValue; height: 6; radius: 3; color: Theme.accent }
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    visible: text.length > 0
                    text: appUpdate.errorText !== "" ? appUpdate.errorText
                          : appUpdate.phase === "loading" ? I18n.tr("Wird geladen … ") + Math.round(appUpdate.progressValue * appUpdate.sizeMb) + I18n.tr(" von ") + appUpdate.sizeMb + " MB"
                          : appUpdate.phase === "ready" ? I18n.tr("Fertig geladen – beim Neustart läuft die neue Version.")
                          : !appUpdate.writable ? I18n.tr("Der Ordner mit dem AppImage ist schreibgeschützt oder voll – lade das neue AppImage bitte von der Webseite.")
                          : ""
                    color: appUpdate.errorText !== "" ? win.redLive : Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: 11
                }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 8
                    Item { Layout.fillWidth: true }
                    CButton { text: appUpdate.phase === "loading" ? "Im Hintergrund" : I18n.tr("Abbrechen"); onClicked: updateDialog.open = false }
                    CButton {
                        primary: true
                        enabled: appUpdate.writable && appUpdate.phase !== "loading"
                        text: appUpdate.phase === "ready" ? I18n.tr("Neu starten und fertig") : I18n.tr("Aktualisieren")
                        onClicked: appUpdate.phase === "ready" ? appUpdate.restart() : appUpdate.start()
                    }
                }
            }
        }
    }

    // ---------------- Anmeldung (Gerätecode) ----------------
    Rectangle {
        anchors.fill: parent
        visible: win.loginService !== ""
        color: Qt.rgba(0, 0, 0, 0.5)
        MouseArea { anchors.fill: parent }
        Rectangle {
            anchors.centerIn: parent
            width: 440
            height: loginCol.implicitHeight + 48
            radius: Theme.radiusMenu
            color: Theme.surface
            Column {
                id: loginCol
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 14
                Text { text: "Bei " + (win.loginService === "twitch" ? I18n.tr("Twitch") : "YouTube") + I18n.tr(" anmelden"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Öffne die Seite unten (auch am Handy möglich), melde dich an und gib diesen Code ein:")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                }
                Rectangle {
                    width: parent.width; height: 64; radius: 12; color: Theme.raised
                    Text { anchors.centerIn: parent; text: win.loginCode; color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 30; font.bold: true; font.letterSpacing: 4 }
                }
                Text { text: win.loginUrl; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                Row {
                    spacing: 8
                    CButton { primary: true; text: I18n.tr("Seite öffnen"); onClicked: studio.openUrl(win.loginUrl) }
                    CButton { text: I18n.tr("Abbrechen"); onClicked: { studio.cancelLogin(win.loginService); win.loginService = "" } }
                }
                Text { width: parent.width; wrapMode: Text.WordWrap; text: I18n.tr("Studio wartet, bis du bestätigt hast. Dein Passwort sieht Studio nicht."); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
            }
        }
    }

    // ---------------- Einstellungen ----------------
    Rectangle {
        id: settingsDialog
        objectName: "settingsDialog"
        property bool open: false
        property string tab: "bild"
        anchors.fill: parent
        visible: open
        color: Qt.rgba(0, 0, 0, 0.5)
        MouseArea { anchors.fill: parent; onClicked: settingsDialog.open = false }
        Rectangle {
            anchors.centerIn: parent
            width: 560
            height: Math.min(parent.height - 60, 640)
            radius: Theme.radiusMenu
            color: Theme.surface
            MouseArea { anchors.fill: parent }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 24
                spacing: 14
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: I18n.tr("Einstellungen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true; Layout.fillWidth: true }
                    IconBtn { icon: "close"; tip: I18n.tr("Schließen"); onClicked: settingsDialog.open = false }
                }
                Seg {
                    Layout.fillWidth: true
                    options: [["bild", I18n.tr("Bild")], ["stream", I18n.tr("Stream")], ["ziele", I18n.tr("Plattformen")], ["aufnahme", I18n.tr("Aufnahme")]]
                    value: settingsDialog.tab
                    onPicked: (v) => settingsDialog.tab = v
                }
                Text {
                    Layout.fillWidth: true
                    visible: win.locked
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Während Stream oder Aufnahme lassen sich nur manche Einstellungen ändern.")
                    color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 11
                }
                Flickable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentHeight: tabs.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    ColumnLayout {
                        id: tabs
                        width: parent.width - 12
                        spacing: 10
                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: settingsDialog.tab === "bild"
                            spacing: 10
                            Label2 { text: I18n.tr("Auflösung") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !win.locked
                                options: [["720", "720p"], ["1080", "1080p"], ["1440", "1440p"], ["2160", "4K"]]
                                value: String(st.canvasHeight || 1080)
                                onPicked: (v) => studio.set("canvas", v + "p" + (st.canvasFps || 30))
                            }
                            Label2 { text: I18n.tr("Bilder pro Sekunde") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !win.locked
                                options: [["24", "24"], ["25", "25"], ["30", "30"], ["50", "50"], ["60", "60"]]
                                value: String(st.canvasFps || 30)
                                onPicked: (v) => studio.set("canvas", (st.canvasHeight || 1080) + "p" + v)
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                visible: (st.canvasHeight || 1080) >= 1440
                                text: I18n.tr("1440p und 4K brauchen viel Leistung – am besten mit Grafikkarte. Für den Stream unten verkleinern.")
                                color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 11
                            }
                            Label2 { text: I18n.tr("Kodierer") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !win.locked
                                options: [["auto", I18n.tr("Automatisch")], ["cpu", I18n.tr("Prozessor")]]
                                value: cfg.encoder || "auto"
                                onPicked: (v) => studio.set("encoder", v)
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: settingsDialog.tab === "stream"
                            spacing: 10
                            Label2 { text: I18n.tr("Stream-Ausgabe") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !st.live
                                options: [["gleich", I18n.tr("Wie oben")], ["1080", "1080p"], ["936", "936p"], ["720", "720p"]]
                                value: cfg.stream_res || "gleich"
                                onPicked: (v) => studio.set("stream_res", v)
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                visible: (st.canvasFps || 30) > 30
                                Text { text: I18n.tr("Stream mit 30 Bildern/s (spart Bandbreite)"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                                CSwitch { checked: cfg.stream_fps === "30"; enabled: !st.live; label: I18n.tr("Stream mit 30 Bildern/s"); onToggled: (v) => studio.set("stream_fps", v ? "30" : "gleich") }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: I18n.tr("Bitrate"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                                CSlider {
                                    Layout.fillWidth: true
                                    from: 2500; to: 12000; stepSize: 500
                                    enabled: !win.locked
                                    value: cfg.kbps || 6000
                                    onMoved: studio.set("kbps", value)
                                }
                                Text { text: ((cfg.kbps || 6000) / 1000).toFixed(1) + I18n.tr(" Mbit/s"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: I18n.tr("Alle Ziele bekommen dasselbe Bild – einmal kodiert. Twitch und Kick empfehlen bis 6 Mbit/s.")
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: settingsDialog.tab === "ziele"
                            spacing: 10
                            TargetRow { key: "twitch"; label: I18n.tr("Twitch"); note: acc.twitch && acc.twitch.connected ? (acc.twitch.target ? acc.twitch.name : I18n.tr("kein Stream-Schlüssel")) : (cfg.twitch_key ? I18n.tr("Stream-Schlüssel eingetragen") : I18n.tr("anmelden oder Schlüssel eintragen")) }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.twitch && !(acc.twitch && acc.twitch.connected)
                                placeholderText: I18n.tr("Stream-Schlüssel (Twitch › Creator-Dashboard › Stream)")
                                echoMode: TextInput.Password
                                text: cfg.twitch_key || ""
                                onEditingFinished: studio.set("twitch_key", text.trim())
                            }
                            Field {
                                Layout.fillWidth: true
                                visible: !(acc.twitch && acc.twitch.connected)
                                placeholderText: I18n.tr("Twitch-Kanalname (für Umfragen im Chat)")
                                text: cfg.twitch_channel || ""
                                onEditingFinished: studio.set("twitch_channel", text.trim())
                            }
                            TargetRow { key: "youtube"; label: I18n.tr("YouTube"); note: acc.youtube && acc.youtube.connected ? (acc.youtube.target ? acc.youtube.name : I18n.tr("keine Übertragung")) : (cfg.youtube_key ? I18n.tr("Stream-Schlüssel eingetragen") : I18n.tr("anmelden oder Schlüssel eintragen")) }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.youtube && !(acc.youtube && acc.youtube.connected)
                                placeholderText: I18n.tr("Stream-Schlüssel (YouTube Studio › Livestream)")
                                echoMode: TextInput.Password
                                text: cfg.youtube_key || ""
                                onEditingFinished: studio.set("youtube_key", text.trim())
                            }
                            TargetRow { key: "kick"; label: I18n.tr("Kick"); note: cfg.kick_url ? I18n.tr("Stream-Schlüssel eingetragen") : I18n.tr("Server und Schlüssel eintragen") }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.kick
                                placeholderText: I18n.tr("Stream-URL (Kick › Einstellungen › Stream-Schlüssel)")
                                text: cfg.kick_url || ""
                                onEditingFinished: studio.set("kick_url", text)
                            }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.kick
                                placeholderText: I18n.tr("Stream-Schlüssel")
                                echoMode: TextInput.Password
                                text: cfg.kick_key || ""
                                onEditingFinished: studio.set("kick_key", text)
                            }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.kick
                                placeholderText: I18n.tr("Kanalname (für den Chat links)")
                                text: cfg.kick_channel || ""
                                onEditingFinished: studio.set("kick_channel", text)
                            }
                            TargetRow { key: "tiktok"; label: I18n.tr("TikTok"); note: cfg.tiktok_url ? I18n.tr("Stream-Schlüssel eingetragen") : I18n.tr("Server und Schlüssel eintragen") }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.tiktok
                                placeholderText: I18n.tr("Server-URL (TikTok LIVE Producer)")
                                text: cfg.tiktok_url || ""
                                onEditingFinished: studio.set("tiktok_url", text)
                            }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.tiktok
                                placeholderText: I18n.tr("Stream-Schlüssel")
                                echoMode: TextInput.Password
                                text: cfg.tiktok_key || ""
                                onEditingFinished: studio.set("tiktok_key", text)
                            }
                            TargetRow { key: "custom"; label: I18n.tr("Eigener Server"); note: "RTMP" }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.custom
                                placeholderText: "rtmp://server/app"
                                text: cfg.custom_url || ""
                                onEditingFinished: studio.set("custom_url", text)
                            }
                            Field {
                                Layout.fillWidth: true
                                visible: cfg.targets && cfg.targets.custom
                                placeholderText: I18n.tr("Stream-Schlüssel")
                                echoMode: TextInput.Password
                                text: cfg.custom_key || ""
                                onEditingFinished: studio.set("custom_key", text)
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            visible: settingsDialog.tab === "aufnahme"
                            spacing: 10
                            Seg {
                                Layout.fillWidth: true
                                enabled: !st.recording
                                options: [["mp4", "MP4"], ["mkv", "MKV"]]
                                value: cfg.format || "mp4"
                                onPicked: (v) => studio.set("format", v)
                            }
                            Label2 { text: I18n.tr("Was aufgenommen wird") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !st.recording && !st.live
                                options: [["alles", I18n.tr("Alles wie im Bild")], ["kamera", I18n.tr("Spiel + Kamera")], ["spiel", I18n.tr("Nur das Spiel")]]
                                value: cfg.rec_inhalt || "alles"
                                onPicked: (v) => studio.set("rec_inhalt", v)
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: cfg.rec_inhalt === "spiel"
                                      ? I18n.tr("Die Aufnahme zeigt nur Bildschirm und Capture-Karte – Kamera, Bilder, Browserquellen, Alerts und Umfragen bleiben draußen. Der Stream sieht weiter alles.")
                                      : cfg.rec_inhalt === "kamera"
                                      ? I18n.tr("Die Aufnahme zeigt Spiel und Kamera – Bilder, Browserquellen, Alerts und Umfragen bleiben draußen. Der Stream sieht weiter alles.")
                                      : I18n.tr("Die Aufnahme sieht genau so aus wie die Vorschau.")
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                            }
                            Label2 { text: I18n.tr("Qualität · ") + (st.recMbit || 12) + I18n.tr(" Mbit/s") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: !st.recording
                                options: [["normal", I18n.tr("Normal")], ["hoch", I18n.tr("Hoch")], ["sehr-hoch", I18n.tr("Sehr hoch")]]
                                value: cfg.rec_quality || "normal"
                                onPicked: (v) => studio.set("rec_quality", v)
                            }
                            Label2 { text: I18n.tr("Danach auf 4K hochskalieren") }
                            Seg {
                                Layout.fillWidth: true
                                enabled: (st.canvasHeight || 1080) < 2160
                                options: [["aus", "Aus"], ["schnell", I18n.tr("Schnell")], ["ki", "KI"]]
                                value: cfg.upscale || "aus"
                                onPicked: (v) => studio.set("upscale", v)
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                visible: cfg.upscale && cfg.upscale !== "aus"
                                text: cfg.upscale === "ki"
                                      ? (st.kiOk ? I18n.tr("KI macht das Bild deutlich schärfer (z. B. Capture-Karte in 1080p → 4K), dauert aber länger als die Aufnahme selbst.")
                                                 : I18n.tr("KI geht hier nicht (") + (st.kiWhy || I18n.tr("nur mit NVIDIA-Grafikkarte")) + I18n.tr(") – Studio nimmt „Schnell“."))
                                      : I18n.tr("Klassisch hochgerechnet – geht schnell, schärft aber nichts nach.")
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: I18n.tr("Gespeichert unter Videos › Studio")
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                            }
                        }
                    }
                }
            }
        }
    }

    // ---------------- Umfrage ----------------
    Rectangle {
        id: pollDialog
        property bool open: false
        property var answers: ["", ""]
        property int duration: cfg.poll_duration || 60
        property int show: cfg.poll_show || 20
        property bool css: false
        readonly property var p: st.poll || ({})
        readonly property bool running: p.phase === "laeuft"
        anchors.fill: parent
        visible: open
        color: Qt.rgba(0, 0, 0, 0.5)
        MouseArea { anchors.fill: parent; onClicked: pollDialog.open = false }
        Rectangle {
            anchors.centerIn: parent
            width: 520
            height: Math.min(parent.height - 60, pollCol.implicitHeight + 48)
            radius: Theme.radiusMenu
            color: Theme.surface
            MouseArea { anchors.fill: parent }
            Flickable {
                anchors.fill: parent
                anchors.margins: 24
                contentHeight: pollCol.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ColumnLayout {
                    id: pollCol
                    width: parent.width
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: I18n.tr("Umfrage"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true; Layout.fillWidth: true }
                        IconBtn { icon: "close"; tip: I18n.tr("Schließen"); onClicked: pollDialog.open = false }
                    }

                    // --- läuft gerade / Ergebnis ---
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: pollDialog.p.phase === "laeuft" || pollDialog.p.phase === "ergebnis"
                        spacing: 8
                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: pollDialog.p.question || ""; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
                        Repeater {
                            model: pollDialog.p.options || []
                            delegate: Rectangle {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true
                                height: 36; radius: 10
                                color: Theme.raised
                                clip: true
                                Rectangle { width: parent.width * modelData.pct / 100; height: parent.height; color: Theme.tint(modelData.lead ? 0.22 : 0.12); Behavior on width { NumberAnimation { duration: 300 } } }
                                Text { anchors.verticalCenter: parent.verticalCenter; x: 12; text: (index + 1) + "  " + modelData.text; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
                                Text { anchors.verticalCenter: parent.verticalCenter; anchors.right: parent.right; anchors.rightMargin: 12; text: modelData.votes + " · " + modelData.pct + " %"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                            }
                        }
                        Text {
                            text: pollDialog.running ? I18n.tr("Noch ") + Math.floor(pollDialog.p.remaining / 60) + ":" + String(pollDialog.p.remaining % 60).padStart(2, "0") + " · " + pollDialog.p.total + I18n.tr(" Stimmen · Kanal: ") + (st.pollChannel || "–")
                                                     : I18n.tr("Ergebnis · ") + pollDialog.p.total + I18n.tr(" Stimmen")
                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                        }
                        RowLayout {
                            spacing: 8
                            CButton { visible: pollDialog.running; text: I18n.tr("Jetzt beenden"); onClicked: studio.endPoll() }
                            CButton { text: I18n.tr("Ausblenden"); onClicked: studio.hidePoll() }
                        }
                        Divider { Layout.fillWidth: true; Layout.topMargin: 4 }
                    }

                    // --- neue Umfrage ---
                    ColumnLayout {
                        Layout.fillWidth: true
                        visible: !pollDialog.running
                        spacing: 8
                        Field { id: pollQuestion; Layout.fillWidth: true; placeholderText: I18n.tr("Frage, z. B. Welches Spiel als Nächstes?") }
                        Repeater {
                            model: pollDialog.answers.length
                            delegate: RowLayout {
                                required property int index
                                Layout.fillWidth: true
                                spacing: 6
                                Text { text: String(index + 1); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13; Layout.preferredWidth: 14 }
                                Field {
                                    Layout.fillWidth: true
                                    placeholderText: I18n.tr("Antwort ") + (index + 1)
                                    text: pollDialog.answers[index]
                                    onTextEdited: { const a = pollDialog.answers.slice(); a[index] = text; pollDialog.answers = a }
                                }
                                IconBtn {
                                    width: 30; height: 30; icon: "close"; tip: I18n.tr("Antwort entfernen")
                                    visible: pollDialog.answers.length > 2
                                    onClicked: { const a = pollDialog.answers.slice(); a.splice(index, 1); pollDialog.answers = a }
                                }
                            }
                        }
                        CButton {
                            visible: pollDialog.answers.length < 5
                            text: I18n.tr("+ Antwort")
                            onClicked: pollDialog.answers = pollDialog.answers.concat([""])
                        }
                        Label2 { text: I18n.tr("Dauer") }
                        Seg {
                            Layout.fillWidth: true
                            options: [["30", "30 s"], ["60", "1 min"], ["120", "2 min"], ["300", "5 min"], ["600", "10 min"]]
                            value: String(pollDialog.duration)
                            onPicked: (v) => pollDialog.duration = parseInt(v)
                        }
                        Label2 { text: I18n.tr("Ergebnis danach zeigen") }
                        Seg {
                            Layout.fillWidth: true
                            options: [["10", "10 s"], ["20", "20 s"], ["30", "30 s"], ["60", "1 min"]]
                            value: String(pollDialog.show)
                            onPicked: (v) => pollDialog.show = parseInt(v)
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            visible: !!st.twitchConnected
                            Column {
                                Layout.fillWidth: true
                                Text { text: I18n.tr("Auch als Twitch-Umfrage"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
                                Text { text: I18n.tr("Nur für Affiliates und Partner – sonst wird im Chat abgestimmt"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                            }
                            CSwitch { id: pollNative; checked: !!cfg.poll_native; label: I18n.tr("Auch als Twitch-Umfrage") }
                        }
                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: st.pollChannel ? I18n.tr("Abgestimmt wird im Twitch-Chat von „%1“ mit 1, 2, 3 … – jede Person zählt einmal.").arg(st.pollChannel)
                                                 : I18n.tr("Trage unter „Ziele › Twitch“ deinen Kanalnamen ein oder melde dich an – dann zählt Studio die Stimmen im Chat.")
                            color: st.pollChannel ? Theme.textMuted : Theme.flame
                            font.family: Theme.fontFamily; font.pixelSize: 11
                        }
                        CButton {
                            Layout.fillWidth: true
                            primary: true
                            text: I18n.tr("Umfrage starten")
                            onClicked: {
                                studio.startPoll(pollQuestion.text, pollDialog.answers, pollDialog.duration, pollDialog.show, pollNative.checked)
                            }
                        }
                    }

                    // --- Aussehen (CSS) ---
                    Divider { Layout.fillWidth: true; Layout.topMargin: 4 }
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: I18n.tr("Aussehen (CSS)"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true; Layout.fillWidth: true }
                        CButton { text: pollDialog.css ? I18n.tr("Zuklappen") : I18n.tr("Bearbeiten"); onClicked: pollDialog.css = !pollDialog.css }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        visible: pollDialog.css
                        implicitHeight: 200
                        radius: Theme.radiusRow
                        color: Theme.raised
                        ScrollView {
                            anchors.fill: parent
                            anchors.margins: 8
                            TextArea {
                                GibeonT.ContextMenu.menu: CTextMenu {}
                                id: cssEdit
                                text: cfg.poll_css || ""
                                color: Theme.text
                                font.family: "monospace"
                                font.pixelSize: 12
                                wrapMode: TextArea.NoWrap
                                background: null
                                selectByMouse: true
                                onTextChanged: if (activeFocus) cssTimer.restart()
                                Timer { id: cssTimer; interval: 400; onTriggered: studio.setPollCss(cssEdit.text) }
                            }
                        }
                    }
                    RowLayout {
                        visible: pollDialog.css
                        spacing: 8
                        CButton { text: I18n.tr("Standard wiederherstellen"); onClicked: { studio.resetPollCss(); cssEdit.text = cfg.poll_css } }
                        Text { text: I18n.tr("Änderungen sieht man sofort in der Vorschau."); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    }
                }
            }
        }
    }

    // ---------------- Beenden, während etwas läuft ----------------
    Rectangle {
        id: quitDialog
        property bool open: false
        anchors.fill: parent
        visible: open
        color: Qt.rgba(0, 0, 0, 0.5)
        MouseArea { anchors.fill: parent }
        Rectangle {
            anchors.centerIn: parent
            width: 420; height: qcol.implicitHeight + 48
            radius: Theme.radiusMenu; color: Theme.surface
            Column {
                id: qcol
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 14
                Text { text: I18n.tr("Studio beenden?"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
                Text { width: parent.width; wrapMode: Text.WordWrap; text: I18n.tr("Stream und Aufnahme werden beendet, die Aufnahme wird sauber gespeichert."); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13 }
                Row {
                    spacing: 8
                    CButton { danger: true; text: I18n.tr("Beenden"); onClicked: { studio.shutdown(); Qt.quit() } }
                    CButton { text: I18n.tr("Weiter"); onClicked: quitDialog.open = false }
                }
            }
        }
    }

    // ---------------- Hinweis unten ----------------
    Rectangle {
        id: toast
        property string text
        function show(t) { text = t; opacity = 1; hide.restart() }
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 28
        width: Math.min(parent.width - 80, toastText.implicitWidth + 36)
        height: toastText.implicitHeight + 20
        radius: 12
        color: Theme.raised
        border.color: Theme.hairline
        opacity: 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 180 } }
        Text { id: toastText; anchors.centerIn: parent; width: Math.min(implicitWidth, win.width - 116); wrapMode: Text.WordWrap; text: toast.text; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
        Timer { id: hide; interval: 4500; onTriggered: toast.opacity = 0 }
    }

    // =============== Bausteine ===============
    component Card: Rectangle { radius: 16; color: Theme.surface; border.color: Theme.hairline }

    component Label2: Text { color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; topPadding: 2 }

    component Heading: Text { color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }

    component Field: TextField {
        GibeonT.ContextMenu.menu: CTextMenu {}
        implicitHeight: 38
        color: Theme.text
        placeholderTextColor: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 13
        leftPadding: 12
        rightPadding: 12
        selectByMouse: true
        background: Rectangle { radius: Theme.radiusRow; color: Theme.raised; border.width: parent.activeFocus ? 1 : 0; border.color: Theme.accent }
    }

    component IconBtn: Rectangle {
        id: ib
        property string icon
        property real turn: 0
        property string tip
        signal clicked()
        width: 36; height: 36; radius: Theme.radiusRow
        color: ima.pressed ? Theme.pressed : (ima.containsMouse ? Theme.hover : "transparent")
        SvgIcon { anchors.centerIn: parent; name: ib.icon; size: 18; rotation: ib.turn }
        MouseArea { id: ima; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ib.clicked() }
        ToolTip.visible: ima.containsMouse && tip !== ""
        ToolTip.text: tip
        ToolTip.delay: 600
    }

    component Pill: Rectangle {
        id: pill
        property string text
        property color dot: Theme.accent
        property bool checked
        signal clicked()
        implicitHeight: 34
        implicitWidth: pl.implicitWidth + 36
        radius: Theme.radiusRow
        color: checked ? Theme.tint(0.12) : (pma.containsMouse ? Theme.hover : "transparent")
        Row {
            anchors.centerIn: parent
            spacing: 7
            Rectangle { width: 8; height: 8; radius: 4; color: pill.dot; anchors.verticalCenter: parent.verticalCenter }
            Text { id: pl; text: pill.text; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: pill.checked }
        }
        MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pill.clicked() }
    }

    component Seg: Rectangle {
        id: seg
        property var options: []
        property string value
        signal picked(string v)
        implicitHeight: 36
        radius: Theme.radiusRow
        color: Theme.raised
        opacity: enabled ? 1 : 0.55
        Row {
            anchors.fill: parent
            anchors.margins: 3
            Repeater {
                model: seg.options
                delegate: Rectangle {
                    required property var modelData
                    width: (seg.width - 6) / seg.options.length
                    height: parent.height
                    radius: Theme.radiusRow - 3
                    color: seg.value === modelData[0] ? Theme.accent : (sma.containsMouse ? Theme.hover : "transparent")
                    Behavior on color { ColorAnimation { duration: 120 } }
                    Text {
                        anchors.centerIn: parent
                        width: parent.width - 6
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: modelData[1]
                        color: seg.value === modelData[0] ? Theme.accentText : Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: seg.value === modelData[0]
                    }
                    MouseArea { id: sma; anchors.fill: parent; hoverEnabled: true; enabled: seg.enabled; cursorShape: Qt.PointingHandCursor; onClicked: seg.picked(modelData[0]) }
                }
            }
        }
    }

    component Pick: ComboBox {
        id: pick
        property var items: []
        property string current
        property string empty: "–"
        signal chosen(string id)
        implicitHeight: 38
        model: items.length ? items.map(i => i.name) : [empty]
        currentIndex: Math.max(0, items.findIndex(i => i.id === current))
        onActivated: (i) => { if (items.length) chosen(items[i].id) }
        Component.onCompleted: if (items.length && !current) chosen(items[0].id)
        font.family: Theme.fontFamily
        font.pixelSize: 13
        contentItem: Text { leftPadding: 12; rightPadding: 30; text: pick.displayText; color: Theme.text; font: pick.font; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        indicator: Text { x: pick.width - width - 12; anchors.verticalCenter: parent.verticalCenter; text: "⌄"; color: Theme.textMuted; font.pixelSize: 14 }
        background: Rectangle { radius: Theme.radiusRow; color: Theme.raised; opacity: pick.enabled ? 1 : 0.55 }
        delegate: ItemDelegate {
            required property int index
            required property var modelData
            width: pick.width - 8
            height: 34
            contentItem: Text { text: modelData; color: Theme.text; font: pick.font; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 8; color: parent.hovered ? Theme.hover : "transparent" }
        }
        popup: Popup {
            y: pick.height + 4
            width: pick.width
            padding: 4
            implicitHeight: Math.min(contentItem.implicitHeight + 8, 300)
            background: Rectangle { radius: Theme.radiusRow; color: Theme.surface; border.color: Theme.hairline }
            contentItem: ListView { clip: true; implicitHeight: contentHeight; model: pick.popup.visible ? pick.delegateModel : null }
        }
    }

    component AccountChip: Rectangle {
        id: chip
        property string service
        property string label
        property color dotColor
        readonly property var a: acc[service] || ({})
        implicitWidth: chipRow.implicitWidth + 24
        implicitHeight: 38
        radius: Theme.radiusRow
        color: cma.containsMouse ? Theme.hover : Theme.raised
        Row {
            id: chipRow
            anchors.centerIn: parent
            spacing: 7
            Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: chip.a.connected ? chip.dotColor : Theme.tint(0.25) }
            Text {
                text: chip.a.busy ? chip.a.busy : (chip.a.connected ? (chip.a.name || chip.label) : chip.label + I18n.tr(" anmelden"))
                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
            }
        }
        MouseArea {
            id: cma
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: chip.a.connected ? menu.popup() : studio.login(chip.service)
        }
        CMenu {
            id: menu
            CMenuItem { text: I18n.tr("Neu laden"); onTriggered: studio.reloadChannel(chip.service) }
            CMenuItem { text: I18n.tr("Abmelden"); onTriggered: studio.logout(chip.service) }
        }
    }

    component AudioStrip: Rectangle {
        id: strip
        property string slot
        property string label
        readonly property var a: (cfg.audio || {})[slot] || ({})
        readonly property real level: (studio.levelMap[slot] !== undefined) ? studio.levelMap[slot] : -90
        Layout.fillWidth: true
        implicitHeight: col.implicitHeight + 24
        radius: 14
        color: Theme.surface
        border.color: Theme.hairline
        opacity: a.on ? 1 : 0.6
        ColumnLayout {
            id: col
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                Text { text: strip.label; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                IconBtn {
                    width: 30; height: 30
                    icon: strip.a.muted ? "volume-off" : "volume"
                    tip: strip.a.muted ? I18n.tr("Ton an") : I18n.tr("Stumm")
                    onClicked: studio.set("audio." + strip.slot + ".muted", !strip.a.muted)
                }
                CSwitch { checked: !!strip.a.on; enabled: !win.locked; label: strip.label; onToggled: (v) => studio.set("audio." + strip.slot + ".on", v) }
            }
            // Pegel: grün bis -12 dB, orange bis -3 dB, darüber rot
            Rectangle {
                Layout.fillWidth: true
                height: 8
                radius: 4
                color: Theme.tint(0.1)
                Rectangle {
                    readonly property real frac: strip.a.on && !strip.a.muted ? Math.max(0, Math.min(1, (strip.level + 60) / 60)) : 0
                    width: parent.width * frac
                    height: parent.height
                    radius: 4
                    color: strip.level > -3 ? "#e5484d" : strip.level > -12 ? Theme.flame : Theme.ok
                    Behavior on width { NumberAnimation { duration: 90 } }
                }
            }
            CSlider {
                Layout.fillWidth: true
                from: 0; to: 150; stepSize: 1
                value: (strip.a.volume || 0) * 100
                onMoved: studio.set("audio." + strip.slot + ".volume", value / 100)
            }
            Pick {
                Layout.fillWidth: true
                enabled: !win.locked
                items: strip.slot === "desktop" ? (st.outputDevices || [])
                       : (strip.slot === "mic" ? [{ id: "", name: I18n.tr("Standard-Mikrofon") }] : []).concat(st.audioDevices || [])
                current: strip.a.device || ""
                empty: I18n.tr("Kein Gerät")
                onChosen: (id) => studio.set("audio." + strip.slot + ".device", id)
            }
            // Capture-Karte über Kopfhörer mithören (nicht fürs Mikrofon – da hörst du dich doppelt)
            RowLayout {
                Layout.fillWidth: true
                visible: strip.slot === "extra"
                Text { text: I18n.tr("Mithören"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; Layout.fillWidth: true }
                CSwitch { checked: !!strip.a.listen; enabled: !!strip.a.on; label: I18n.tr("Mithören"); onToggled: (v) => studio.set("audio.extra.listen", v) }
            }
            Pick {
                Layout.fillWidth: true
                visible: strip.slot === "extra" && !!strip.a.listen
                items: st.sinkDevices || []
                current: cfg.monitor_device || ""
                empty: I18n.tr("Standard-Ausgabe")
                onChosen: (id) => { if (id !== (cfg.monitor_device || "")) studio.set("monitor_device", id) }
            }
            Text {
                Layout.fillWidth: true
                visible: strip.slot === "extra" && !!st.monitorEcho
                wrapMode: Text.WordWrap
                text: I18n.tr("Achtung: Desktop-Ton nimmt dein Mithören mit auf – die Capture-Karte wäre doppelt im Stream. Wähle beim Desktop-Ton ein anderes Gerät oder hier eigene Kopfhörer.")
                color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 11
            }
        }
    }

    // Griff zwischen zwei Spalten: ziehen ändert die Breite, Doppelklick setzt sie zurück
    component ColumnResizer: Item {
        id: rz
        required property string side
        Layout.fillHeight: true
        Layout.preferredWidth: 10
        property real startX
        property real startW
        Rectangle {
            anchors.centerIn: parent
            width: 3
            height: 44
            radius: 1.5
            color: rzm.pressed ? Theme.accent : (rzm.containsMouse ? Theme.tint(0.35) : Theme.tint(0.12))
        }
        MouseArea {
            id: rzm
            anchors.fill: parent
            anchors.leftMargin: -3
            anchors.rightMargin: -3
            hoverEnabled: true
            cursorShape: Qt.SplitHCursor
            onPressed: (m) => {
                rz.startX = mapToItem(null, m.x, m.y).x
                rz.startW = rz.side === "left" ? win.leftWidth : win.rightWidth
            }
            onPositionChanged: (m) => {
                if (!pressed) return
                const dx = mapToItem(null, m.x, m.y).x - rz.startX
                const w = Math.round(Math.max(win.colMin, Math.min(win.colMax, rz.startW + (rz.side === "left" ? dx : -dx))))
                if (rz.side === "left") win.leftWidth = w
                else win.rightWidth = w
            }
            onReleased: studio.set(rz.side === "left" ? "left_w" : "right_w", Math.round(rz.side === "left" ? win.leftWidth : win.rightWidth))
            onDoubleClicked: {
                if (rz.side === "left") { win.leftWidth = 300; studio.set("left_w", 300) }
                else { win.rightWidth = 320; studio.set("right_w", 320) }
            }
        }
        Accessible.role: Accessible.Separator
        Accessible.name: rz.side === "left" ? I18n.tr("Breite der linken Spalte") : I18n.tr("Breite der rechten Spalte")
    }

    component SourceRow: Rectangle {
        id: sr
        property var item
        property int pos
        readonly property bool sel: win.selected === item.id
        Layout.fillWidth: true
        implicitHeight: 42
        radius: Theme.radiusRow
        color: sel ? Theme.tint(0.12) : (srm.containsMouse ? Theme.hover : Theme.raised)
        MouseArea {
            id: srm
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: (m) => {
                win.selected = sr.item.id
                if (m.button === Qt.RightButton) win.openSourceMenu(sr.pos)
            }
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 4
            spacing: 4
            SvgIcon {
                name: sr.item.kind === "screen" ? "pc" : sr.item.kind === "image" ? "image" : sr.item.kind === "capture" ? "capture"
                      : sr.item.kind === "browser" ? "browser" : sr.item.kind === "umfrage" ? "list"
                      : sr.item.kind === "handy" ? "phone" : "video"
                size: 16
                opacity: sr.item.hidden ? 0.4 : 1
            }
            Text {
                Layout.fillWidth: true
                leftPadding: 6
                text: sr.item.label + (sr.item.ok ? "" : (sr.item.kind === "browser" ? I18n.tr(" – Adresse fehlt") : I18n.tr(" – kein Gerät")))
                elide: Text.ElideRight
                color: sr.item.hidden ? Theme.textMuted : Theme.text
                font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: sr.sel
            }
            IconBtn { width: 28; height: 28; icon: "up"; tip: I18n.tr("Nach vorne"); visible: sr.sel && sr.pos < win.items.length - 1; onClicked: studio.orderItem(sr.pos, 1) }
            IconBtn { width: 28; height: 28; icon: "up"; turn: 180; tip: I18n.tr("Nach hinten"); visible: sr.sel && sr.pos > 0; onClicked: studio.orderItem(sr.pos, -1) }
            CSwitch { checked: !sr.item.hidden; label: sr.item.hidden ? I18n.tr("Einblenden") : I18n.tr("Ausblenden"); onToggled: (v) => studio.setItem(sr.pos, "hidden", !v) }
        }
    }

    component TargetRow: RowLayout {
        id: tr
        property string key
        property string label
        property string note
        Layout.fillWidth: true
        Column {
            Layout.fillWidth: true
            Text { text: tr.label; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
            Text { text: tr.note; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
        }
        CSwitch { checked: !!(cfg.targets && cfg.targets[tr.key]); enabled: !st.live; label: tr.label; onToggled: (v) => studio.set("targets." + tr.key, v) }
    }

    component Badge: Rectangle {
        id: badge
        property string text
        property color fill
        property bool pulse: false
        width: bt.implicitWidth + 20
        height: 26
        radius: 8
        color: fill
        Text { id: bt; anchors.centerIn: parent; text: badge.text; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
        SequentialAnimation on opacity {
            running: badge.pulse && badge.visible
            loops: Animation.Infinite
            NumberAnimation { to: 0.75; duration: 900; easing.type: Easing.InOutSine }
            NumberAnimation { to: 1; duration: 900; easing.type: Easing.InOutSine }
        }
    }

    component BigButton: Rectangle {
        id: bb
        property string text
        property color fill
        property color textColor: "white"
        signal clicked()
        height: 48
        radius: 14
        color: bma.pressed ? Qt.darker(fill, 1.15) : (bma.containsMouse ? Qt.lighter(fill, 1.08) : fill)
        Text { anchors.centerIn: parent; text: bb.text; color: bb.textColor; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
        MouseArea { id: bma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bb.clicked() }
    }

    // Schieberegler mit Titel, Wert und Hinweis (Grünschlüssel, Deckkraft)
    component KeySlider: ColumnLayout {
        id: ks
        property string title
        property string hint
        property alias from: sl.from
        property alias to: sl.to
        property alias stepSize: sl.stepSize
        property real value: 0
        property var shown: ""
        signal moved(real v)
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            Text { text: ks.title; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; Layout.fillWidth: true }
            Text { text: String(ks.shown); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
        }
        CSlider {
            id: sl
            Layout.fillWidth: true
            enabled: !win.locked
            value: ks.value
            onMoved: ks.moved(value)
        }
        Text {
            visible: ks.hint !== ""
            Layout.fillWidth: true
            text: ks.hint
            wrapMode: Text.WordWrap
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 11
        }
    }
}
