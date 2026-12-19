import QtQuick
import QtQuick.Window
import QtQml.Models
import QtQuick.Controls.Basic
import Creative

// Kinder-Launcher – für Kinderkonten (Systemsteuerung › Benutzerkonten › Kinderkonten).
// Nach der Anmeldung ist das alles, was das Kind sieht: YouTube Kids, mBlock, die installierten
// Steam-Spiele und „Ausschalten“. Bedienbar mit Maus, Tastatur oder Controller.
Window {
    id: win
    width: 1920
    height: 1080
    visible: false
    title: I18n.tr("Kinder-Launcher")
    color: Theme.ground

    readonly property real s: Math.max(0.5, Math.min(width / 1920, height / 1080))
    function px(v) { return Math.round(v * s) }

    // Kacheln: YouTube Kids, mBlock (Roboter programmieren), App-Shop, freigegebene Programme (Startmenü › Rechtsklick › „Für Kinder freigeben“),
    // dann alle installierten Steam-Spiele (auch von weiteren Platten) – wie im Game Launcher;
    // Eltern blenden einzelne aus: „Für Erwachsene“ › Passwort › „Einträge löschen“
    readonly property var installedGames: launcher.games.filter(g => g.installed)
    readonly property var games: launcher.games.filter(g => g.installed && g.ready && launcher.kidHidden.indexOf(g.appid) < 0)
    readonly property var allItems: [{ kind: "youtube", bereich: "videos" }, { kind: "mblock", bereich: "lernen" }, { kind: "shop", bereich: "*" }]
        .concat(launcher.shopInstalled.map(a => ({ kind: "kidapp", app: a, bereich: a.bereich || "" })))
        .concat(launcher.kidApps.map(a => ({ kind: "app", app: a, bereich: a.bereich || "" })))
        .concat(games.map(g => ({ kind: "game", game: g, bereich: "spiele" })))
    // Bereiche oben (wie im Entwurf): Alles, Videos, Spiele, Lernen, Malen, Musik – nur die mit Inhalt
    readonly property var bereiche: [
        { key: "", label: I18n.tr("Alles"), icon: "grid", c1: "#d6e4ff", c2: "#e6d9ff" },
        { key: "videos", label: I18n.tr("Videos"), icon: "youtube", c1: "#ffd9d9", c2: "#ffe7d1" },
        { key: "spiele", label: I18n.tr("Spiele"), icon: "games", c1: "#d4f2e6", c2: "#d6e8ff" },
        { key: "lernen", label: I18n.tr("Lernen"), icon: "sparkle", c1: "#fff0c9", c2: "#ffe0d0" },
        { key: "malen", label: I18n.tr("Malen"), icon: "palette", c1: "#ffd9ec", c2: "#eadcff" },
        { key: "musik", label: I18n.tr("Musik"), icon: "music", c1: "#dcd9ff", c2: "#d4ecff" }
    ].filter(b => b.key === "" || allItems.some(i => i.bereich === b.key))
    property string kat: ""
    readonly property var items: allItems.filter(i => kat === "" || i.bereich === kat || i.bereich === "*")
    function nextKat(d) {
        const keys = bereiche.map(b => b.key)
        kat = keys[(keys.indexOf(kat) + d + keys.length) % keys.length]
        index = 0
    }
    // Auswahl: 0 … items.length-1 = Kacheln, items.length = „Ausschalten“
    property int index: 0
    readonly property bool onPower: index === items.length
    property bool asking: false
    onItemsChanged: if (index > items.length) index = items.length

    function move(d) {
        if (asking) { confirmYes = !confirmYes; return }
        index = Math.max(0, Math.min(items.length, index + d))
        if (!onPower) row.positionViewAtIndex(index, ListView.Contain)
    }
    function activate() {
        if (launcher.zeitAus && !asking && !onPower) return
        if (asking) { if (confirmYes) launcher.powerOff(); else asking = false; return }
        if (onPower) { asking = true; confirmYes = false; return }
        const it = items[index]
        if (it.kind === "youtube") launcher.youtubeKids()
        else if (it.kind === "mblock") launcher.mblock()
        else if (it.kind === "shop") openShop()
        else if (it.kind === "kidapp") launcher.launchKidApp(it.app.id)
        else if (it.kind === "app") launcher.launchApp(it.app.path)
        else launcher.play(it.game.appid, it.game.name)
    }
    property bool confirmYes: false
    function handle(name) {
        if (!win.active) return
        if (shopOpen) { shopHandle(name); return }
        if (manageOpen) { if (name === "b") { manageOpen = false; launcher.parentDone() } return }
        if (parentOpen) { if (name === "b") { parentOpen = false; launcher.parentDone() } return }
        switch (name) {
        case "left": move(-1); break
        case "right": move(1); break
        case "up": if (onPower && !asking) { index = Math.min(index - 1, items.length - 1) } break
        case "down": if (!asking) index = items.length; break
        case "a": activate(); break
        case "b": asking = false; break
        case "lb": nextKat(-1); break
        case "rb": nextKat(1); break
        }
    }
    Connections {
        target: launcher
        function onAction(name) { win.handle(name) }
        function onToast(text) { toastText.text = text; toast.opacity = 1; toastTimer.restart() }
    }
    onActiveChanged: if (active) launcher.refresh()

    Item {
        anchors.fill: parent
        focus: true
        Keys.onPressed: (event) => {
            const map = {}
            map[Qt.Key_Left] = "left"; map[Qt.Key_Right] = "right"; map[Qt.Key_Up] = "up"; map[Qt.Key_Down] = "down"
            map[Qt.Key_Return] = "a"; map[Qt.Key_Enter] = "a"; map[Qt.Key_Space] = "a"; map[Qt.Key_Escape] = "b"
            if (map[event.key] !== undefined) { win.handle(map[event.key]); event.accepted = true }
        }
    }

    // ---- Weitere Bildschirme: nur der Hintergrund, sonst nichts ----------------------------------
    // (Wird der Kindermodus mit „Für Erwachsene“ beendet, verschwinden diese Fenster mit dem Launcher
    // und der normale Desktop kommt auf allen Bildschirmen zurück.)
    Instantiator {
        model: Qt.application.screens
        delegate: Window {
            required property var modelData
            readonly property bool other: !!win.screen && modelData.name !== win.screen.name
            screen: modelData
            x: modelData.virtualX; y: modelData.virtualY
            width: modelData.width; height: modelData.height
            flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
            title: I18n.tr("Kinder-Launcher") + " – " + modelData.name
            color: "#000000"
            visibility: other && win.visible ? Window.FullScreen : Window.Hidden
            Image {
                anchors.fill: parent
                source: launcher.wallpaper
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                sourceSize: Qt.size(parent.width, parent.height)
            }
            MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
        }
    }

    // ---- Hintergrund: Aurora (wie der Schreibtisch), darüber ein heller Schleier ------------------
    Image {
        anchors.fill: parent
        source: launcher.wallpaper
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize: Qt.size(width, height)
    }
    Rectangle { anchors.fill: parent; color: Qt.rgba(1, 1, 1, 0.22) }

    // ---- Titelbild des gewählten Spiels (wie im Game Launcher) ---------------------------------
    readonly property var heroGame: !onPower && index < items.length && items[index].kind === "game" ? items[index].game : null
    Item {
        anchors.right: parent.right
        anchors.top: parent.top
        width: parent.width * 0.646
        height: parent.height * 0.648
        opacity: win.heroGame && heroImg.status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 260 } }
        Image {
            id: heroImg
            anchors.fill: parent
            source: win.heroGame ? (win.heroGame.hero || win.heroGame.cover || "") : ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            cache: true
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.ground }
                GradientStop { position: 0.35; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0.6) }
                GradientStop { position: 0.7; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0) }
            }
        }
        Rectangle {
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: win.px(260)
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0) }
                GradientStop { position: 1.0; color: Theme.ground }
            }
        }
        // oben abdunkeln, damit die Uhr lesbar bleibt
        Rectangle {
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
            height: win.px(240)
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0.75) }
                GradientStop { position: 1.0; color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0) }
            }
        }
    }

    // ---- Begrüßung und Uhr ----------------------------------------------------------------------
    Column {
        x: win.px(96)
        y: win.px(84)
        spacing: win.px(8)
        Text {
            text: launcher.userName ? I18n.tr("Hallo, {name}!").replace("{name}", launcher.userName) : I18n.tr("Hallo!")
            color: Theme.text
            font.family: Theme.fontFamily; font.pixelSize: win.px(76); font.bold: true
        }
        Text {
            text: I18n.tr("Was möchtest du machen?")
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: win.px(30)
        }
    }
    // Glaskarte oben rechts: Uhr, Datum und – wenn die Eltern ein Limit gesetzt haben – die Bildschirmzeit als Ring
    Rectangle {
        id: zeitKarte
        anchors.right: parent.right
        anchors.rightMargin: win.px(96)
        y: win.px(70)
        width: zeitRow.implicitWidth + win.px(56)
        height: win.px(150)
        radius: win.px(32)
        color: Qt.rgba(1, 1, 1, 0.6)
        border.color: Qt.rgba(1, 1, 1, 0.95)
        Row {
            id: zeitRow
            anchors.centerIn: parent
            spacing: win.px(28)
            Item {
                visible: launcher.zeitLimit > 0
                width: win.px(104); height: win.px(104)
                anchors.verticalCenter: parent.verticalCenter
                Canvas {
                    id: zeitRing
                    anchors.fill: parent
                    property real anteil: launcher.zeitGesamt > 0 ? Math.max(0, launcher.zeitRest) / launcher.zeitGesamt : 0
                    onAnteilChanged: requestPaint()
                    onPaint: {
                        const c = getContext("2d")
                        const r = width / 2 - win.px(7)
                        c.reset()
                        c.lineWidth = win.px(11)
                        c.lineCap = "round"
                        c.strokeStyle = Qt.rgba(0.31, 0.36, 0.89, 0.14)
                        c.beginPath(); c.arc(width / 2, height / 2, r, 0, 2 * Math.PI); c.stroke()
                        if (anteil > 0) {
                            const g = c.createLinearGradient(0, 0, width, height)
                            g.addColorStop(0, anteil < 0.15 ? "#f0a43a" : "#5b67f0")
                            g.addColorStop(1, anteil < 0.15 ? "#ef6f6f" : "#a35cf0")
                            c.strokeStyle = g
                            c.beginPath(); c.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * anteil); c.stroke()
                        }
                    }
                }
                Column {
                    anchors.centerIn: parent
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Math.max(0, launcher.zeitRest)
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: win.px(30); font.bold: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: I18n.tr("Min.")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily; font.pixelSize: win.px(15)
                    }
                }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: win.px(4)
                Text { id: clock; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(54); font.weight: Font.Light }
                Text { id: day; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: win.px(20) }
                Text {
                    visible: launcher.zeitLimit > 0
                    text: I18n.tr("Bildschirmzeit heute: noch %1 von %2 Min.").arg(Math.max(0, launcher.zeitRest)).arg(launcher.zeitGesamt)
                    color: launcher.zeitRest <= 5 ? "#d9773a" : Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: win.px(18); font.bold: launcher.zeitRest <= 5
                }
            }
        }
    }

    // ---- Bereiche: Alles, Videos, Spiele, Lernen, Malen, Musik --------------------------------
    Row {
        id: bereichRow
        x: win.px(96)
        y: win.px(250)
        spacing: win.px(16)
        Repeater {
            model: win.bereiche
            delegate: Rectangle {
                id: chip
                required property var modelData
                readonly property bool on: win.kat === modelData.key
                height: win.px(64)
                width: chipRow.implicitWidth + win.px(40)
                radius: height / 2
                color: on ? Theme.text : (chipMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(1, 1, 1, 0.6))
                border.color: Qt.rgba(1, 1, 1, 0.95)
                Row {
                    id: chipRow
                    anchors.centerIn: parent
                    spacing: win.px(12)
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: win.px(40); height: win.px(40); radius: win.px(13)
                        gradient: Gradient {
                            GradientStop { position: 0; color: chip.modelData.c1 }
                            GradientStop { position: 1; color: chip.modelData.c2 }
                        }
                        SvgIcon { anchors.centerIn: parent; name: chip.modelData.icon; size: win.px(22) }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: chip.modelData.label
                        color: chip.on ? "#ffffff" : Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: win.px(24); font.bold: true
                    }
                }
                MouseArea { id: chipMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { win.kat = chip.modelData.key; win.index = 0 } }
                Accessible.role: Accessible.Button
                Accessible.name: chip.modelData.label
            }
        }
    }
    Timer {
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            const d = new Date()
            clock.text = Qt.formatTime(d, "HH:mm")
            day.text = d.toLocaleDateString(Qt.locale(I18n.lang === "en" ? "en_GB" : "de_DE"), "dddd, d. MMMM")
        }
    }

    // ---- Kacheln --------------------------------------------------------------------------------
    ListView {
        id: row
        x: win.px(96) - win.px(24)
        y: win.px(336)
        width: win.width - x
        height: win.px(560)
        orientation: ListView.Horizontal
        spacing: win.px(36)
        leftMargin: win.px(24)
        rightMargin: win.px(120)
        clip: false
        model: win.items.length
        boundsBehavior: Flickable.StopAtBounds
        delegate: Item {
            id: tile
            required property int index
            readonly property var it: win.items[index] || ({ kind: "youtube" })
            readonly property bool on: win.index === index && !win.asking
            width: it.kind === "youtube" ? win.px(520) : win.px(346)
            height: win.px(518)
            y: win.px(20)
            scale: on ? 1.06 : (tileMouse.containsMouse ? 1.03 : 1)
            Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            z: on ? 2 : 1

            Rectangle {
                anchors.fill: parent
                anchors.margins: -win.px(8)
                radius: win.px(40)
                color: "transparent"
                border.color: Theme.accent
                border.width: win.px(6)
                visible: tile.on
            }
            Rectangle {
                id: card
                anchors.fill: parent
                radius: win.px(32)
                clip: true
                color: tile.it.kind === "youtube" ? "#ff3d3d" : tile.it.kind === "mblock" ? "#1c9bd6" : (tile.it.kind === "shop" ? "#4263eb" : (tile.it.kind === "app" || tile.it.kind === "kidapp" ? appColor : Theme.raised))
                readonly property color appColor: ["#7c5cff", "#16a085", "#f08c00", "#1c7ed6", "#d6336c"][tile.index % 5]
                gradient: tile.it.kind === "youtube" ? ytGrad : (tile.it.kind === "mblock" ? mbGrad : null)
                Gradient {
                    id: ytGrad
                    GradientStop { position: 0; color: "#ff5c5c" }
                    GradientStop { position: 1; color: "#e0242b" }
                }
                Gradient {
                    id: mbGrad
                    GradientStop { position: 0; color: "#2bb3f0" }
                    GradientStop { position: 1; color: "#1478c8" }
                }
                // YouTube Kids: großes Abspielzeichen
                Item {
                    visible: tile.it.kind === "youtube"
                    anchors.fill: parent
                    Rectangle {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -win.px(40)
                        width: win.px(220); height: win.px(156); radius: win.px(44)
                        color: "#ffffff"
                        Canvas {
                            anchors.centerIn: parent
                            anchors.horizontalCenterOffset: win.px(6)
                            width: win.px(70); height: win.px(80)
                            onPaint: {
                                const c = getContext("2d")
                                c.reset()
                                c.fillStyle = "#e0242b"
                                c.beginPath(); c.moveTo(0, 0); c.lineTo(width, height / 2); c.lineTo(0, height); c.closePath(); c.fill()
                            }
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: win.px(56)
                        text: "YouTube Kids"
                        color: "#ffffff"
                        font.family: Theme.fontFamily; font.pixelSize: win.px(48); font.bold: true
                    }
                }
                // mBlock: drei ineinandergreifende Programmier-Bausteine
                Item {
                    visible: tile.it.kind === "mblock"
                    anchors.fill: parent
                    Rectangle {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -win.px(40)
                        width: win.px(190); height: width; radius: win.px(44)
                        color: Qt.rgba(1, 1, 1, 0.92)
                        Canvas {
                            anchors.centerIn: parent
                            width: win.px(128); height: win.px(118)
                            onWidthChanged: requestPaint()
                            onPaint: {
                                const c = getContext("2d")
                                c.reset()
                                const w = width, bh = height / 3.7, gap = bh * 0.2, n = w * 0.16, nw = w * 0.2, r = bh * 0.22
                                const cols = ["#f08c00", "#1c9bd6", "#7c5cff"]
                                const lens = [0.7, 0.84, 0.62]
                                for (let i = 0; i < 3; i++) {
                                    const x = 0, y = i * (bh + gap), l = w * lens[i]
                                    c.fillStyle = cols[i]
                                    c.beginPath()
                                    c.moveTo(x + r, y)
                                    c.lineTo(x + n, y)
                                    if (i > 0) { c.lineTo(x + n + nw * 0.15, y + gap); c.lineTo(x + n + nw * 0.85, y + gap); c.lineTo(x + n + nw, y) }
                                    c.lineTo(x + l - r, y)
                                    c.quadraticCurveTo(x + l, y, x + l, y + r)
                                    c.lineTo(x + l, y + bh - r)
                                    c.quadraticCurveTo(x + l, y + bh, x + l - r, y + bh)
                                    c.lineTo(x + n + nw, y + bh)
                                    c.lineTo(x + n + nw * 0.85, y + bh + gap)
                                    c.lineTo(x + n + nw * 0.15, y + bh + gap)
                                    c.lineTo(x + n, y + bh)
                                    c.lineTo(x + r, y + bh)
                                    c.quadraticCurveTo(x, y + bh, x, y + bh - r)
                                    c.lineTo(x, y + r)
                                    c.quadraticCurveTo(x, y, x + r, y)
                                    c.closePath()
                                    c.fill()
                                }
                            }
                        }
                    }
                    Column {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: win.px(40)
                        spacing: win.px(4)
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "mBlock"
                            color: "#ffffff"
                            font.family: Theme.fontFamily; font.pixelSize: win.px(40); font.bold: true
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: I18n.tr("Roboter programmieren")
                            color: Qt.rgba(1, 1, 1, 0.85)
                            font.family: Theme.fontFamily; font.pixelSize: win.px(24)
                        }
                    }
                }
                // App-Shop
                Item {
                    visible: tile.it.kind === "shop"
                    anchors.fill: parent
                    Rectangle {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -win.px(40)
                        width: win.px(190); height: width; radius: win.px(44)
                        color: Theme.light ? Qt.rgba(1, 1, 1, 0.92) : Qt.rgba(0, 0, 0, 0.28)
                        SvgIcon { anchors.centerIn: parent; name: "store"; size: win.px(104) }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: win.px(56)
                        text: I18n.tr("App-Shop")
                        color: "#ffffff"
                        font.family: Theme.fontFamily; font.pixelSize: win.px(36); font.bold: true
                    }
                }
                // freigegebenes Programm oder App aus dem Kinder-Shop: großes Symbol und Name
                Item {
                    visible: tile.it.kind === "app" || tile.it.kind === "kidapp"
                    anchors.fill: parent
                    Rectangle {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -win.px(40)
                        width: win.px(190); height: width; radius: win.px(44)
                        color: Qt.rgba(1, 1, 1, 0.92)
                        Image {
                            anchors.centerIn: parent
                            width: win.px(128); height: width
                            sourceSize: Qt.size(256, 256)
                            source: tile.it.kind === "kidapp" ? (tile.it.app.icon ? "file://" + tile.it.app.icon : "")
                                  : (tile.it.kind === "app" && typeof iconFiles !== "undefined" ? iconFiles.app(tile.it.app.icon) : "")
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                        }
                    }
                    Text {
                        x: win.px(20); width: parent.width - win.px(40)
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: win.px(56)
                        horizontalAlignment: Text.AlignHCenter
                        text: tile.it.kind === "app" || tile.it.kind === "kidapp" ? tile.it.app.name : ""
                        color: "#ffffff"
                        elide: Text.ElideRight
                        font.family: Theme.fontFamily; font.pixelSize: win.px(36); font.bold: true
                    }
                }
                // Spiel: Titelbild
                Image {
                    visible: tile.it.kind === "game"
                    anchors.fill: parent
                    source: tile.it.kind === "game" ? (tile.it.game.cover || "") : ""
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    cache: true
                }
                Rectangle {
                    visible: tile.it.kind === "game"
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    height: win.px(150)
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.rgba(0, 0, 0, 0) }
                        GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.78) }
                    }
                }
                Text {
                    visible: tile.it.kind === "game"
                    x: win.px(26); width: parent.width - win.px(52)
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: win.px(28)
                    text: tile.it.kind === "game" ? tile.it.game.name : ""
                    color: "#ffffff"
                    elide: Text.ElideRight
                    font.family: Theme.fontFamily; font.pixelSize: win.px(32); font.bold: true
                }
            }
            MouseArea {
                id: tileMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: { win.asking = false; win.index = tile.index; win.activate() }
            }
            Accessible.role: Accessible.Button
            Accessible.name: tile.it.kind === "youtube" ? "YouTube Kids" : tile.it.kind === "mblock" ? "mBlock" : (tile.it.kind === "shop" ? I18n.tr("App-Shop")
                             : (tile.it.kind === "app" || tile.it.kind === "kidapp" ? tile.it.app.name : tile.it.game.name))
        }
        // keine Spiele: Hinweis neben YouTube Kids
        footer: Item {
            visible: win.games.length === 0 && (win.kat === "" || win.kat === "spiele")
            width: visible ? win.px(560) : 0
            height: win.px(600)
            Column {
                x: win.px(36)
                anchors.verticalCenter: parent.verticalCenter
                width: win.px(480)
                spacing: win.px(12)
                SvgIcon { name: "games"; size: win.px(56); opacity: 0.6 }
                Text {
                    width: parent.width
                    text: launcher.blockedDrives.length ? I18n.tr("Eine Spiele-Platte ist nur für ein anderes Konto verbunden. In der Systemsteuerung unter Laufwerke „Beim Start verbinden“ einschalten.") : I18n.tr("Noch keine Spiele da. Ein Erwachsener kann sie über Steam installieren.")
                    color: Theme.textMuted; wrapMode: Text.WordWrap
                    font.family: Theme.fontFamily; font.pixelSize: win.px(26)
                }
            }
        }
    }

    // ---- Ausschalten ----------------------------------------------------------------------------
    Rectangle {
        id: power
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: win.px(96)
        anchors.bottomMargin: win.px(72)
        width: powerRow.implicitWidth + win.px(64)
        height: win.px(96)
        radius: height / 2
        color: win.onPower && !win.asking ? Theme.text : (powerMouse.containsMouse ? Theme.pressed : (Theme.light ? "#ffffff" : Theme.raised))
        border.color: win.onPower ? Theme.accent : Theme.hairline
        border.width: win.onPower ? win.px(4) : 1
        Row {
            id: powerRow
            anchors.centerIn: parent
            spacing: win.px(16)
            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: "power"; size: win.px(36) }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: I18n.tr("Ausschalten")
                color: win.onPower && !win.asking ? Theme.ground : Theme.text
                font.family: Theme.fontFamily; font.pixelSize: win.px(32); font.bold: true
            }
        }
        MouseArea {
            id: powerMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { win.index = win.items.length; win.asking = true; win.confirmYes = false }
        }
        Accessible.role: Accessible.Button
        Accessible.name: I18n.tr("Ausschalten")
    }
    // Für Erwachsene: mit dem Passwort eines Administrators zum normalen Desktop (bis zum Abmelden)
    Rectangle {
        id: adult
        anchors.left: parent.left
        anchors.leftMargin: win.px(96)
        anchors.verticalCenter: power.verticalCenter
        width: adultRow.implicitWidth + win.px(36)
        height: win.px(56)
        radius: height / 2
        color: adultMouse.containsMouse ? Theme.pressed : "transparent"
        border.color: Theme.hairline
        Row {
            id: adultRow
            anchors.centerIn: parent
            spacing: win.px(10)
            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: "lock"; size: win.px(20); opacity: 0.7 }
            Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Für Erwachsene"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: win.px(20) }
        }
        MouseArea { id: adultMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: launcher.adultMode() }
        Accessible.role: Accessible.Button
        Accessible.name: I18n.tr("Für Erwachsene")
    }
    Text {
        anchors.left: adult.right
        anchors.leftMargin: win.px(28)
        anchors.verticalCenter: power.verticalCenter
        text: launcher.pads > 0 ? I18n.tr("Mit dem Controller: ◀ ▶ auswählen, A starten") : I18n.tr("Zum Starten einfach auf ein Bild klicken")
        color: Theme.textMuted
        font.family: Theme.fontFamily; font.pixelSize: win.px(22)
    }

    // ---- Lautstärke (links neben dem Ausschalten) ----------------------------------------------
    Rectangle {
        id: lautRegler
        anchors.right: power.left
        anchors.rightMargin: win.px(20)
        anchors.verticalCenter: power.verticalCenter
        width: lautRow.implicitWidth + win.px(24)
        height: win.px(72)
        radius: height / 2
        color: Theme.light ? "#ffffff" : Theme.raised
        border.color: Theme.hairline
        Component.onCompleted: launcher.refreshVolume()
        Row {
            id: lautRow
            anchors.centerIn: parent
            spacing: win.px(6)
            Repeater {
                model: [{ key: "leiser", text: "−", label: I18n.tr("Leiser") }, { key: "ton", text: "", label: I18n.tr("Ton an/aus") }, { key: "lauter", text: "+", label: I18n.tr("Lauter") }]
                delegate: Rectangle {
                    id: lautKnopf
                    required property var modelData
                    width: modelData.key === "ton" ? lautText.implicitWidth + win.px(70) : win.px(56)
                    height: win.px(56)
                    radius: height / 2
                    color: lautMouse.containsMouse ? Theme.pressed : "transparent"
                    Text {
                        visible: lautKnopf.modelData.key !== "ton"
                        anchors.centerIn: parent
                        text: lautKnopf.modelData.text
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: win.px(34); font.bold: true
                    }
                    Row {
                        visible: lautKnopf.modelData.key === "ton"
                        anchors.centerIn: parent
                        spacing: win.px(8)
                        SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: launcher.muted ? "volume-off" : "volume"; size: win.px(28) }
                        Text {
                            id: lautText
                            anchors.verticalCenter: parent.verticalCenter
                            text: launcher.muted ? I18n.tr("Aus") : launcher.volume + " %"
                            color: Theme.text
                            font.family: Theme.fontFamily; font.pixelSize: win.px(22)
                        }
                    }
                    MouseArea {
                        id: lautMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (lautKnopf.modelData.key === "leiser") launcher.stepVolume(-5)
                            else if (lautKnopf.modelData.key === "lauter") launcher.stepVolume(5)
                            else launcher.toggleMute()
                        }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.label
                }
            }
        }
    }

    // ---- Wirklich ausschalten? ------------------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        visible: win.asking
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: win.asking = false }
        Rectangle {
            anchors.centerIn: parent
            width: win.px(820)
            height: win.px(380)
            radius: win.px(36)
            color: Theme.surface
            border.color: Theme.hairline
            MouseArea { anchors.fill: parent }
            Column {
                anchors.centerIn: parent
                spacing: win.px(40)
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: I18n.tr("Computer ausschalten?")
                    color: Theme.text
                    font.family: Theme.fontFamily; font.pixelSize: win.px(54); font.bold: true
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: win.px(28)
                    Repeater {
                        model: [{ yes: false, t: I18n.tr("Nein") }, { yes: true, t: I18n.tr("Ja, ausschalten") }]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool on: win.confirmYes === modelData.yes
                            width: win.px(330); height: win.px(104); radius: height / 2
                            color: on ? (modelData.yes ? "#e5484d" : Theme.text) : Theme.raised
                            border.color: Theme.hairline
                            Text {
                                anchors.centerIn: parent
                                text: parent.modelData.t
                                color: parent.on ? (parent.modelData.yes ? "#ffffff" : Theme.ground) : Theme.text
                                font.family: Theme.fontFamily; font.pixelSize: win.px(34); font.bold: true
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: { win.confirmYes = parent.modelData.yes; win.activate() }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.t
                        }
                    }
                }
            }
        }
    }


    // ---- Kinder-App-Shop ------------------------------------------------------------------------
    // Flathub, gefiltert auf kindgerechte Apps (Altersangabe höchstens ab 12, Spiele/Lernen/Malen,
    // keine Sperrliste). Installiert wird nur für dieses Konto – die Apps erscheinen nur hier als Kachel.
    property bool shopOpen: false
    property int shopTab: 0
    property int shopIndex: 0
    readonly property var shopTabs: [
        { key: "spiele", t: I18n.tr("Spiele") }, { key: "lernen", t: I18n.tr("Lernen") },
        { key: "malen", t: I18n.tr("Malen und Musik") }, { key: "meine", t: I18n.tr("Meine Apps") }
    ]
    readonly property var shopShown: {
        const k = shopTabs[shopTab].key
        const all = launcher.shopApps
        if (k === "meine") {
            const drin = launcher.shopInstalled.map(a => a.id)
            return all.filter(a => drin.indexOf(a.id) >= 0)
                .concat(launcher.shopInstalled.filter(a => !all.some(b => b.id === a.id)).map(a => Object.assign({ installiert: true, summary: "", alter: -1 }, a)))
        }
        return all.filter(a => a.bereich === k)
    }
    function openShop() { shopOpen = true; shopIndex = 0; launcher.shopLoad() }
    Component.onCompleted: if (launcher.shopStartOpen) openShop()
    function shopAction(a) {
        if (!a || launcher.shopBusy) return
        if (a.installiert) launcher.shopRemove(a.id); else launcher.shopInstall(a.id)
    }
    function shopHandle(name) {
        const cols = 3
        switch (name) {
        case "left": shopIndex = Math.max(0, shopIndex - 1); break
        case "right": shopIndex = Math.min(shopShown.length - 1, shopIndex + 1); break
        case "up": shopIndex = Math.max(0, shopIndex - cols); break
        case "down": shopIndex = Math.min(shopShown.length - 1, shopIndex + cols); break
        case "lb": shopTab = (shopTab + shopTabs.length - 1) % shopTabs.length; shopIndex = 0; break
        case "rb": shopTab = (shopTab + 1) % shopTabs.length; shopIndex = 0; break
        case "a": shopAction(shopShown[shopIndex]); break
        case "b": shopOpen = false; break
        }
        shopGrid.positionViewAtIndex(shopIndex, GridView.Contain)
    }
    Rectangle {
        anchors.fill: parent
        visible: win.shopOpen
        color: Theme.ground
        MouseArea { anchors.fill: parent }
        // Kopf
        Rectangle {
            id: back
            x: win.px(96); y: win.px(64)
            width: backRow.implicitWidth + win.px(48)
            height: win.px(72)
            radius: height / 2
            color: backMouse.containsMouse ? Theme.pressed : (Theme.light ? "#ffffff" : Theme.raised)
            border.color: Theme.hairline
            Row {
                id: backRow
                anchors.centerIn: parent
                spacing: win.px(12)
                Text { anchors.verticalCenter: parent.verticalCenter; text: "←"; color: Theme.text; font.pixelSize: win.px(34); font.bold: true }
                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Zurück"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
            }
            MouseArea { id: backMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.shopOpen = false }
            Accessible.role: Accessible.Button
            Accessible.name: I18n.tr("Zurück")
        }
        Text {
            anchors.left: back.right; anchors.leftMargin: win.px(36)
            anchors.verticalCenter: back.verticalCenter
            text: I18n.tr("App-Shop")
            color: Theme.text
            font.family: Theme.fontFamily; font.pixelSize: win.px(56); font.bold: true
        }
        Text {
            anchors.right: parent.right; anchors.rightMargin: win.px(96)
            anchors.verticalCenter: back.verticalCenter
            text: I18n.tr("Nur Apps für Kinder bis {n} Jahre").replace("{n}", launcher.shopMaxAge)
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: win.px(22)
        }
        // Reiter
        Row {
            id: shopTabRow
            x: win.px(96); y: win.px(176)
            spacing: win.px(14)
            Repeater {
                model: win.shopTabs
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    readonly property bool on: win.shopTab === index
                    width: tabT.implicitWidth + win.px(56); height: win.px(64); radius: height / 2
                    color: on ? Theme.text : (tabM.containsMouse ? Theme.pressed : (Theme.light ? "#ffffff" : Theme.raised))
                    border.color: Theme.hairline
                    Text { id: tabT; anchors.centerIn: parent; text: parent.modelData.t; color: parent.on ? Theme.ground : Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(24); font.bold: true }
                    MouseArea { id: tabM; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { win.shopTab = parent.index; win.shopIndex = 0 } }
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.t
                }
            }
        }
        Text {
            visible: launcher.shopStatus.length > 0 || (win.shopShown.length === 0 && !launcher.shopLoading)
            anchors.left: shopTabRow.right; anchors.leftMargin: win.px(32)
            anchors.verticalCenter: shopTabRow.verticalCenter
            text: launcher.shopStatus || (win.shopTabs[win.shopTab].key === "meine" ? I18n.tr("Noch keine Apps installiert.") : I18n.tr("Hier gibt es gerade nichts."))
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: win.px(22)
        }
        GridView {
            id: shopGrid
            x: win.px(96)
            y: win.px(276)
            width: parent.width - win.px(192)
            height: parent.height - y - win.px(48)
            clip: true
            cellWidth: width / 3
            cellHeight: win.px(250)
            model: win.shopShown
            boundsBehavior: Flickable.StopAtBounds
            delegate: Item {
                id: sc
                required property var modelData
                required property int index
                readonly property bool on: win.shopIndex === index
                readonly property bool busy: launcher.shopBusy === modelData.id
                width: shopGrid.cellWidth
                height: shopGrid.cellHeight
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: win.px(12)
                    radius: win.px(28)
                    color: Theme.light ? "#ffffff" : Theme.raised
                    border.color: sc.on ? Theme.accent : Theme.hairline
                    border.width: sc.on ? win.px(4) : 1
                    Image {
                        id: appIcon
                        x: win.px(28); y: win.px(28)
                        width: win.px(112); height: width
                        sourceSize: Qt.size(128, 128)
                        source: sc.modelData.icon ? "file://" + sc.modelData.icon : ""
                        fillMode: Image.PreserveAspectFit
                    }
                    Column {
                        x: appIcon.x + appIcon.width + win.px(24)
                        y: win.px(30)
                        width: parent.width - x - win.px(24)
                        spacing: win.px(6)
                        Text { width: parent.width; text: sc.modelData.name; elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
                        Text { width: parent.width; text: sc.modelData.summary || ""; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: win.px(19) }
                    }
                    Rectangle {
                        visible: sc.modelData.alter >= 0
                        x: win.px(28)
                        anchors.bottom: parent.bottom; anchors.bottomMargin: win.px(28)
                        width: ageT.implicitWidth + win.px(28); height: win.px(40); radius: height / 2
                        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
                        Text { id: ageT; anchors.centerIn: parent; text: sc.modelData.alter > 0 ? I18n.tr("ab {n}").replace("{n}", sc.modelData.alter) : I18n.tr("für alle"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(18); font.bold: true }
                    }
                    Rectangle {
                        anchors.right: parent.right; anchors.rightMargin: win.px(24)
                        anchors.bottom: parent.bottom; anchors.bottomMargin: win.px(22)
                        width: actT.implicitWidth + win.px(52); height: win.px(60); radius: height / 2
                        color: sc.busy ? Theme.track : (sc.modelData.installiert ? (actM.containsMouse ? Theme.pressed : Theme.tint(0.08)) : Theme.accent)
                        border.color: sc.modelData.installiert ? Theme.hairline : "transparent"
                        opacity: launcher.shopBusy && !sc.busy ? 0.5 : 1
                        Text {
                            id: actT
                            anchors.centerIn: parent
                            text: sc.busy ? (sc.modelData.installiert ? I18n.tr("Wird entfernt …") : I18n.tr("Wird geladen …"))
                                          : (sc.modelData.installiert ? I18n.tr("Entfernen") : I18n.tr("Installieren"))
                            color: sc.modelData.installiert || sc.busy ? Theme.text : Theme.accentText
                            font.family: Theme.fontFamily; font.pixelSize: win.px(22); font.bold: true
                        }
                        MouseArea { id: actM; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { win.shopIndex = sc.index; win.shopAction(sc.modelData) } }
                        Accessible.role: Accessible.Button
                        Accessible.name: actT.text + " " + sc.modelData.name
                    }
                }
            }
        }
        BusyIndicator {
            anchors.centerIn: parent
            running: launcher.shopLoading && win.shopShown.length === 0
            visible: running
        }
    }
    // ---- Eltern-Menü: nach „Für Erwachsene“ und richtigem Passwort ------------------------------
    // ---- Bildschirmzeit vorbei: nur noch Ausschalten oder „Für Erwachsene“ ------------------------
    Rectangle {
        id: zeitAus
        anchors.fill: parent
        visible: launcher.zeitAus && !win.parentOpen
        color: Qt.rgba(0.93, 0.94, 0.98, 0.82)
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
        Rectangle {
            anchors.centerIn: parent
            width: win.px(820)
            height: ausCol.implicitHeight + win.px(110)
            radius: win.px(44)
            color: Qt.rgba(1, 1, 1, 0.85)
            border.color: "#ffffff"
            Column {
                id: ausCol
                anchors.centerIn: parent
                width: parent.width - win.px(110)
                spacing: win.px(22)
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: win.px(140); height: win.px(140); radius: width / 2
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#dcd7ff" }
                        GradientStop { position: 1; color: "#c3b4ff" }
                    }
                    Text { anchors.centerIn: parent; text: "☾"; color: "#5b4bd6"; font.pixelSize: win.px(78) }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: I18n.tr("Für heute ist Schluss!")
                    color: Theme.text
                    font.family: Theme.fontFamily; font.pixelSize: win.px(50); font.bold: true
                }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Deine Bildschirmzeit ist aufgebraucht. Morgen geht es weiter – oder frag deine Eltern.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: win.px(26)
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: win.px(18)
                    Rectangle {
                        width: ausA.implicitWidth + win.px(60); height: win.px(80); radius: height / 2
                        color: ausAMouse.containsMouse ? "#4250d6" : "#4f5be3"
                        Text { id: ausA; anchors.centerIn: parent; text: I18n.tr("Ausschalten"); color: "#ffffff"; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
                        MouseArea { id: ausAMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: launcher.powerOff() }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Ausschalten")
                    }
                    Rectangle {
                        width: ausB.implicitWidth + win.px(60); height: win.px(80); radius: height / 2
                        color: ausBMouse.containsMouse ? Qt.rgba(0, 0, 0, 0.06) : "transparent"
                        border.color: Theme.hairline
                        Text { id: ausB; anchors.centerIn: parent; text: I18n.tr("Für Erwachsene"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(26) }
                        MouseArea { id: ausBMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: launcher.adultMode() }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Für Erwachsene")
                    }
                }
            }
        }
    }

    property bool parentOpen: false
    Connections {
        target: launcher
        function onParentUnlocked() { win.asking = false; win.parentOpen = true }
    }
    Rectangle {
        anchors.fill: parent
        visible: win.parentOpen
        color: Qt.rgba(0, 0, 0, 0.55)
        MouseArea { anchors.fill: parent; onClicked: { win.parentOpen = false; launcher.parentDone() } }
        Rectangle {
            anchors.centerIn: parent
            width: win.px(760)
            height: pCol.implicitHeight + win.px(96)
            radius: win.px(36)
            color: Theme.light ? "#ffffff" : Theme.raised
            border.color: Theme.hairline
            MouseArea { anchors.fill: parent }
            Column {
                id: pCol
                anchors.centerIn: parent
                width: parent.width - win.px(96)
                spacing: win.px(18)
                Text {
                    text: I18n.tr("Für Erwachsene")
                    color: Theme.text
                    font.family: Theme.fontFamily; font.pixelSize: win.px(40); font.bold: true
                }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Was möchtest du tun?")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: win.px(24)
                }
                // Bildschirmzeit: heute mehr Zeit geben
                Row {
                    visible: launcher.zeitLimit > 0
                    spacing: win.px(14)
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Heute mehr Zeit:")
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: win.px(24); font.bold: true
                    }
                    Repeater {
                        model: [15, 30, 60]
                        delegate: Rectangle {
                            required property int modelData
                            width: win.px(118); height: win.px(64); radius: win.px(32)
                            color: plusMouse.containsMouse ? "#4250d6" : "#4f5be3"
                            Text { anchors.centerIn: parent; text: "+" + parent.modelData + " " + I18n.tr("Min."); color: "#ffffff"; font.family: Theme.fontFamily; font.pixelSize: win.px(22); font.bold: true }
                            MouseArea {
                                id: plusMouse
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: { launcher.zeitPlus(parent.modelData); win.parentOpen = false; launcher.parentDone() }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: I18n.tr("Heute %1 Minuten mehr").arg(modelData)
                        }
                    }
                }
                Repeater {
                    model: [
                        { key: "loeschen", icon: "trash", label: I18n.tr("Einträge löschen"), hint: I18n.tr("Spiele aus dem Kinder-Launcher entfernen oder zurückholen") },
                        { key: "desktop", icon: "pc", label: I18n.tr("Desktop-Modus starten"), hint: I18n.tr("Bis zum Abmelden den normalen Desktop zeigen") }
                    ]
                    delegate: Rectangle {
                        id: pBtn
                        required property var modelData
                        width: pCol.width
                        height: win.px(104)
                        radius: win.px(24)
                        color: pMouse.containsMouse ? Theme.pressed : (Theme.light ? "#f3f4f7" : Theme.ground)
                        border.color: Theme.hairline
                        Row {
                            anchors.left: parent.left; anchors.leftMargin: win.px(28)
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: win.px(22)
                            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: pBtn.modelData.icon; size: win.px(36) }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: win.px(4)
                                Text { text: pBtn.modelData.label; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
                                Text { text: pBtn.modelData.hint; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: win.px(20) }
                            }
                        }
                        MouseArea {
                            id: pMouse
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                win.parentOpen = false
                                if (pBtn.modelData.key === "loeschen") win.openManage()
                                else launcher.startDesktop()
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.label
                    }
                }
                Text {
                    text: I18n.tr("Abbrechen")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: win.px(22)
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { win.parentOpen = false; launcher.parentDone() } }
                }
            }
        }
    }

    // ---- Einträge löschen (für Eltern, nach dem Eltern-Menü) -------------------------------------
    // Alle installierten Steam-Spiele; Anklicken = Kachel ausblenden/zurückholen (manageDraft =
    // ausgeblendete appids). „Speichern“ fragt nach dem Passwort eines Administrators.
    property bool manageOpen: false
    property var manageDraft: []
    function openManage() { manageDraft = launcher.kidHidden.slice(); manageOpen = true }
    function toggleDraft(appid) {
        const d = manageDraft.slice()
        const i = d.indexOf(appid)
        if (i >= 0) d.splice(i, 1); else d.push(appid)
        manageDraft = d
    }
    Rectangle {
        anchors.fill: parent
        visible: win.manageOpen
        color: Theme.ground
        MouseArea { anchors.fill: parent }
        Rectangle {
            id: mBack
            x: win.px(96); y: win.px(64)
            width: mBackRow.implicitWidth + win.px(48)
            height: win.px(72)
            radius: height / 2
            color: mBackMouse.containsMouse ? Theme.pressed : (Theme.light ? "#ffffff" : Theme.raised)
            border.color: Theme.hairline
            Row {
                id: mBackRow
                anchors.centerIn: parent
                spacing: win.px(12)
                Text { anchors.verticalCenter: parent.verticalCenter; text: "←"; color: Theme.text; font.pixelSize: win.px(34); font.bold: true }
                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Abbrechen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
            }
            MouseArea { id: mBackMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { win.manageOpen = false; launcher.parentDone() } }
            Accessible.role: Accessible.Button
            Accessible.name: I18n.tr("Abbrechen")
        }
        Column {
            anchors.left: mBack.right; anchors.leftMargin: win.px(36)
            anchors.verticalCenter: mBack.verticalCenter
            spacing: win.px(4)
            Text {
                text: I18n.tr("Einträge löschen")
                color: Theme.text
                font.family: Theme.fontFamily; font.pixelSize: win.px(48); font.bold: true
            }
            Text {
                text: I18n.tr("{n} von {m} Spielen sichtbar – zum Entfernen oder Zurückholen auf ein Spiel klicken")
                    .replace("{n}", win.installedGames.filter(g => win.manageDraft.indexOf(g.appid) < 0).length)
                    .replace("{m}", win.installedGames.length)
                color: Theme.textMuted
                font.family: Theme.fontFamily; font.pixelSize: win.px(22)
            }
        }
        Rectangle {
            id: mSave
            anchors.right: parent.right; anchors.rightMargin: win.px(96)
            anchors.verticalCenter: mBack.verticalCenter
            width: mSaveRow.implicitWidth + win.px(56)
            height: win.px(72)
            radius: height / 2
            color: mSaveMouse.containsMouse ? Qt.darker(Theme.accent, 1.1) : Theme.accent
            Row {
                id: mSaveRow
                anchors.centerIn: parent
                spacing: win.px(12)
                Text { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Speichern"); color: Theme.accentText; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
            }
            MouseArea {
                id: mSaveMouse
                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: { launcher.saveKidGames(win.manageDraft); win.manageOpen = false }
            }
            Accessible.role: Accessible.Button
            Accessible.name: I18n.tr("Speichern")
        }
        GridView {
            id: manageGrid
            x: win.px(96)
            y: win.px(196)
            width: parent.width - win.px(192)
            height: parent.height - y - win.px(130)
            clip: true
            cellWidth: width / 6
            cellHeight: cellWidth * 1.5 + win.px(8)
            model: win.installedGames
            boundsBehavior: Flickable.StopAtBounds
            delegate: Item {
                id: mc
                required property var modelData
                readonly property bool frei: win.manageDraft.indexOf(modelData.appid) < 0     // sichtbar
                width: manageGrid.cellWidth
                height: manageGrid.cellHeight
                Rectangle {
                    id: mcCard
                    anchors.fill: parent
                    anchors.margins: win.px(10)
                    radius: win.px(22)
                    color: Theme.raised
                    border.color: mc.frei ? Theme.accent : Theme.hairline
                    border.width: mc.frei ? win.px(5) : 1
                    clip: true
                    Image {
                        anchors.fill: parent
                        anchors.margins: mcCard.border.width
                        source: mc.modelData.cover || ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        cache: true
                        opacity: mc.frei ? 1 : 0.45
                    }
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                        height: win.px(110)
                        gradient: Gradient {
                            GradientStop { position: 0; color: Qt.rgba(0, 0, 0, 0) }
                            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.8) }
                        }
                    }
                    Text {
                        x: win.px(16); width: parent.width - win.px(32)
                        anchors.bottom: parent.bottom; anchors.bottomMargin: win.px(16)
                        text: mc.modelData.name
                        color: "#ffffff"
                        elide: Text.ElideRight
                        font.family: Theme.fontFamily; font.pixelSize: win.px(20); font.bold: true
                    }
                    Rectangle {
                        anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: win.px(14)
                        width: win.px(46); height: width; radius: width / 2
                        color: mc.frei ? Theme.accent : Qt.rgba(0, 0, 0, 0.55)
                        border.color: "#ffffff"; border.width: mc.frei ? 0 : win.px(2)
                        Text { anchors.centerIn: parent; visible: mc.frei; text: "✓"; color: Theme.accentText; font.pixelSize: win.px(28); font.bold: true }
                    }
                    Rectangle {
                        visible: !mc.modelData.ready
                        x: win.px(14); y: win.px(14)
                        width: lt.implicitWidth + win.px(24); height: win.px(36); radius: height / 2
                        color: Qt.rgba(0, 0, 0, 0.6)
                        Text { id: lt; anchors.centerIn: parent; text: I18n.tr("Wird geladen …"); color: "#ffffff"; font.family: Theme.fontFamily; font.pixelSize: win.px(16) }
                    }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.toggleDraft(mc.modelData.appid) }
                Accessible.role: Accessible.CheckBox
                Accessible.checked: frei
                Accessible.name: modelData.name
            }
        }
        Text {
            visible: win.installedGames.length === 0
            anchors.centerIn: manageGrid
            width: win.px(900)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: I18n.tr("Noch keine Steam-Spiele installiert.")
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: win.px(30)
        }
        Text {
            x: win.px(96)
            anchors.bottom: parent.bottom; anchors.bottomMargin: win.px(48)
            width: parent.width - win.px(192)
            wrapMode: Text.WordWrap
            text: (launcher.blockedDrives.length ? I18n.tr("Eine Spiele-Platte ist nur für ein anderes Konto verbunden. In der Systemsteuerung unter Laufwerke „Beim Start verbinden“ einschalten.") + " " : "")
                  + I18n.tr("Zum Spielen muss im Steam dieses Kontos einmal ein Steam-Konto angemeldet sein, das die Spiele besitzt.")
            color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: win.px(20)
        }
    }

    // ---- Meldung --------------------------------------------------------------------------------
    Rectangle {
        id: toast
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: win.px(200)
        width: toastText.implicitWidth + win.px(64)
        height: win.px(76)
        radius: height / 2
        color: Theme.text
        opacity: 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        Text { id: toastText; anchors.centerIn: parent; color: Theme.ground; font.family: Theme.fontFamily; font.pixelSize: win.px(28); font.bold: true }
        Timer { id: toastTimer; interval: 3500; onTriggered: toast.opacity = 0 }
    }
}
