import QtQuick
import QtQuick.Window
import Creative

// Die Taskleiste im Aurora-Design (wie im Entwurf): links das G und die Apps ohne Trenner,
// Mitte „Gerade läuft“, rechts Akku, Tray-Symbole, „Fr, 18. Dez • 14:32“ und ganz außen das Profilbild.
// Der Tray sitzt standardmäßig hier (Systemsteuerung › Darstellung › Systemtray: auch oben möglich).
Item {
    id: root

    property string screenName

    // Schmaler Monitor (z. B. hochkant, 1080 px): Vorschlag „C · Mittig“ – Start und Programme
    // mittig, was nicht passt, kommt hinter „⋯“ (mit dem Papierkorb); rechts nur Tray-Kapsel und Uhrzeit.
    readonly property bool schmal: width > 0 && width < 1300
    readonly property var alleItems: { tasks.revision; return tasks.taskbarItems(root.screenName) }
    readonly property real abstand: schmal ? 8 : 14
    readonly property real seitenBreite: Math.max(schneeLinks.visible ? schneeLinks.width + 24 : 12, rightRow.width + 28)
    readonly property int sichtbarAnzahl: {
        if (!schmal) return alleItems.length
        const platz = width - 2 * seitenBreite - 40          // Platz für die Mitte ohne Startknopf
        const alle = Math.floor((platz + abstand) / (40 + abstand)) - 1
        if (alle >= alleItems.length) return alleItems.length
        return Math.max(0, alle - 1)                          // einen Platz für „⋯“
    }
    readonly property var restItems: alleItems.slice(sichtbarAnzahl)

    // Fluid-Glas: KWin zeichnet den Hintergrund hinter der Leiste weich
    function updateBlur() {
        shell.setBlur(Window.window, [{ x: bar.x, y: bar.y, w: bar.width, h: bar.height, r: 0 }])
    }
    Component.onCompleted: Qt.callLater(updateBlur)
    onWidthChanged: { Qt.callLater(updateBlur); pointTimer.restart() }

    // Symbole per Ziehen umsortieren: welches gerade gezogen wird und wohin es fallen würde
    property int ziehVon: -1
    property int ziehZiel: -1
    readonly property real ziehSchritt: 40 + abstand     // Knopfbreite + Abstand in der Zeile
    function zielBei(x, vonIndex) {
        // Einfügestelle nach dem Herausnehmen: wie viele andere Symbole liegen links von x?
        let n = 0, fest = 0
        for (let i = 0; i < taskRepeater.count; i++) {
            const it = taskRepeater.itemAt(i)
            if (!it) continue
            if (it.modelData.pinned) fest++
            if (i !== vonIndex && it.x + it.width / 2 < x) n++
        }
        // nur innerhalb der eigenen Gruppe (angeheftet / nur laufend)
        const gezogen = taskRepeater.itemAt(vonIndex)
        if (gezogen && gezogen.modelData.pinned) return Math.min(n, fest - 1)
        return Math.max(n, fest)
    }

    // Fenster wachsen aus ihrem Symbol: Lage der Symbole an den KWin-Effekt melden
    Timer { id: pointTimer; interval: 300; onTriggered: root.reportPoints() }
    Connections { target: tasks; function onRevisionChanged() { pointTimer.restart() } }
    function reportPoints() {
        const win = Window.window
        const geo = shell.screenGeometry(root.screenName)
        if (!win || geo.width === undefined) return
        const top = geo.y + geo.height - win.height
        const pts = []
        for (let i = 0; i < taskRepeater.count; i++) {
            const it = taskRepeater.itemAt(i)
            if (!it || !it.modelData) continue
            const p = it.mapToItem(null, it.width / 2, it.height / 2)
            pts.push({ key: it.modelData.key, desktopId: it.modelData.desktopId || "",
                       x: geo.x + p.x, y: top + p.y })
        }
        windowAnim.setTaskPoints(root.screenName, pts)
    }
    onHeightChanged: Qt.callLater(updateBlur)

    // Fluid-Design: Glasleiste über die ganze Breite, bündig am unteren Rand,
    // oben eine feine Kante und darunter eine Lichtkante wie bei Glas.
    Rectangle {
        id: bar
        anchors {
            left: parent.left
            right: parent.right
            bottom: parent.bottom
        }
        height: 52
        radius: 0
        color: shell.blurAvailable ? Theme.glass : Theme.glassSolid

        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: 1
            color: Theme.glassEdge
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 1 }
            height: 1
            // Kristall: die Taskleiste bleibt bewusst ruhig – Lichtkante nur halb so hell
            color: Qt.rgba(Theme.glassShine.r, Theme.glassShine.g, Theme.glassShine.b, Theme.glassShine.a * 0.5)
        }

        // Klick auf freie Fläche schließt offene Menüs
        MouseArea {
            anchors.fill: parent
            onClicked: shell.closePopups()
        }

        // Schnee auf der Taskleiste („Let it snow“): feiner Frost an der Oberkante, schmilzt mit der Decke
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top }
            visible: jahreszeit.snowLevel > 0.01
            height: 7 * jahreszeit.snowLevel
            enabled: false
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.95) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }

        // Musik-Visualizer: dunkelblaue Balken über die ganze Breite, hinter allen Knöpfen.
        // Nimmt keine Klicks an – die Taskleiste bleibt voll bedienbar.
        Item {
            id: viz
            anchors.fill: parent
            anchors.leftMargin: 4
            anchors.rightMargin: 4
            anchors.topMargin: 6
            anchors.bottomMargin: 3
            enabled: false
            opacity: visualizer.active && visualizer.enabled ? visualizer.strength : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 450; easing.type: Easing.InOutQuad } }
            readonly property int count: visualizer.bars
            readonly property real step: width / count
            Repeater {
                model: viz.count
                delegate: Rectangle {
                    required property int index
                    readonly property real level: visualizer.levels[index] || 0
                    x: index * viz.step + 1
                    width: Math.max(2, viz.step - 3)
                    height: Math.max(2, viz.height * level)
                    anchors.bottom: parent.bottom
                    radius: Math.min(3, width / 2)
                    // dunkles Orbit-Blau, nach oben heller
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Qt.rgba(0.40, 0.55, 0.92, 0.62) }
                        GradientStop { position: 1.0; color: Qt.rgba(0.16, 0.27, 0.55, 0.45) }
                    }
                    Behavior on height { NumberAnimation { duration: 60 } }
                }
            }
        }

        // schmal: „Let it snow“ nur als Flocke, links außen
        SchneeKnopf {
            id: schneeLinks
            visible: root.schmal && jahreszeit.snowSeason
            kompakt: true
            anchors.left: parent.left
            anchors.leftMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            snowing: jahreszeit.snowing
            onClicked: jahreszeit.letItSnow()
        }

        Row {
            id: appsRow
            x: root.schmal ? Math.round((parent.width - width) / 2) : 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.abstand  // luftig wie im Entwurf, schmal etwas enger

            StartButton {
                open: shell.startMenuOpenOn === root.screenName
                kiZustand: typeof gibeon !== "undefined" ? gibeon.zustand : "aus"
                kiPegel: typeof gibeon !== "undefined" ? gibeon.pegel : 0
                onClicked: shell.toggleStartMenu(root.screenName)
                // Rechtsklick: Sprachassistent Gibeon an/aus (die Sprechblase erscheint auf diesem Monitor)
                onRightClicked: if (typeof gibeon !== "undefined") { shell.noteScreen(root.screenName); gibeon.umschalten() }
            }


            Repeater {
                id: taskRepeater
                // Angeheftete Apps + laufende Programme auf diesem Monitor
                onItemAdded: pointTimer.restart()
                onItemRemoved: pointTimer.restart()
                model: root.alleItems
                delegate: TaskButton {
                    id: knopf
                    required property var modelData
                    required property int index
                    visible: index < root.sichtbarAnzahl
                    // Beim Ziehen: das gezogene Symbol folgt der Maus, die anderen machen Platz
                    readonly property real versatz: {
                        const a = root.ziehVon, t = root.ziehZiel
                        if (a < 0 || t < 0 || index === a) return 0
                        if (a < t && index > a && index <= t) return -root.ziehSchritt
                        if (t < a && index >= t && index < a) return root.ziehSchritt
                        return 0
                    }
                    z: ziehen.active ? 10 : 0
                    opacity: ziehen.active ? 0.9 : 1
                    transform: Translate {
                        x: ziehen.active ? ziehen.activeTranslation.x : knopf.versatz
                        Behavior on x { enabled: !ziehen.active; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                    }
                    DragHandler {
                        id: ziehen
                        target: null
                        yAxis.enabled: false
                        acceptedButtons: Qt.LeftButton
                        dragThreshold: 10
                        cursorShape: Qt.ClosedHandCursor
                        onActiveChanged: {
                            if (active) {
                                shell.hideTaskTip(root.screenName)
                                root.ziehVon = knopf.index
                                root.ziehZiel = knopf.index
                            } else {
                                const ziel = root.ziehZiel
                                root.ziehVon = -1
                                root.ziehZiel = -1
                                if (ziel >= 0 && ziel !== knopf.index)
                                    tasks.verschieben(root.screenName, knopf.modelData.key, ziel)
                            }
                        }
                        onActiveTranslationChanged: if (active)
                            root.ziehZiel = root.zielBei(knopf.x + knopf.width / 2 + activeTranslation.x, knopf.index)
                    }
                    icon: modelData.icon
                    themeIcon: modelData.themeIcon
                    label: modelData.title
                    running: modelData.running
                    active: modelData.active
                    count: modelData.count
                    badge: modelData.badge || 0
                    progress: modelData.hasProgress && tasks.progressMap[modelData.key] ? tasks.progressMap[modelData.key].value : -1
                    onClicked: {
                        shell.closePopups()
                        tasks.activate(root.screenName, modelData.key, modelData.desktopId)
                    }
                    onMiddleClicked: tasks.launchNew(modelData.desktopId)
                    // Programmname beim Drüberfahren (eigene, durchlässige Fläche über der Leiste)
                    onHoveredChanged: {
                        if (hovered && root.ziehVon < 0)
                            shell.showTaskTipFor(root.screenName, modelData.name || modelData.title || "",
                                                 mapToItem(null, width / 2, 0).x, modelData.count || 0, modelData.key || "")
                        else
                            shell.hideTaskTip(root.screenName)
                    }
                    onRightClicked: shell.toggleTaskMenu(root.screenName, {
                        key: modelData.key, desktopId: modelData.desktopId, name: modelData.name,
                        running: modelData.running, count: modelData.count,
                        pinned: !!modelData.pinned   // ohne das zeigte das Menü nie „Von der Taskleiste lösen“
                    }, mapToItem(null, width / 2, 0).x)
                }
            }

            // „⋯“: die Programme, die nicht mehr passen (und der Papierkorb) als Raster darüber
            Rectangle {
                id: mehrKnopf
                visible: root.schmal
                anchors.verticalCenter: parent.verticalCenter
                width: 40; height: 40; radius: 11
                color: mehrMaus.containsMouse || shell.ueberlaufOpenOn === root.screenName
                       ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22) : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)
                Row {
                    anchors.centerIn: parent
                    spacing: 4
                    Repeater { model: 3; delegate: Rectangle { width: 4; height: 4; radius: 2; color: Theme.accent } }
                }
                Rectangle {   // Punkt: im Überlauf läuft ein Programm
                    visible: root.restItems.some(i => i.running)
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom; anchors.bottomMargin: 1
                    width: 6; height: 3; radius: 1.5; color: Theme.accent
                }
                MouseArea {
                    id: mehrMaus
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shell.toggleUeberlauf(root.screenName, root.restItems, mehrKnopf.mapToItem(null, mehrKnopf.width / 2, 0).x)
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Weitere Programme")
                Accessible.onPressAction: shell.toggleUeberlauf(root.screenName, root.restItems, mehrKnopf.mapToItem(null, mehrKnopf.width / 2, 0).x)
            }
        }

        // Gerade läuft: Interpret – Titel, mittig im freien Platz der Taskleiste
        Item {
            id: nowPlaying
            readonly property real freeL: appsRow.x + appsRow.width + 18
            readonly property real freeR: rightRow.x - 26
            // Breite aus dem Text selbst (nicht aus der Zeile – sonst bleibt sie bei 0 hängen)
            width: Math.max(0, Math.min(15 + 9 + npText.implicitWidth + 24, freeR - freeL, 460))
            x: Math.max(freeL, Math.min(bar.width / 2 - width / 2, freeR - width))
            height: 40
            anchors.verticalCenter: parent.verticalCenter
            opacity: nowplaying.active && width > 90 && !root.schmal ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 250 } }

            Rectangle {
                anchors.fill: parent
                radius: 20
                color: npMouse.containsMouse ? Theme.hover : "transparent"
            }
            Row {
                id: npRow
                anchors.centerIn: parent
                width: Math.min(implicitWidth, nowPlaying.width - 24)
                spacing: 9
                SvgIcon { id: npIcon; anchors.verticalCenter: parent.verticalCenter; name: "music"; size: 15 }
                Text {
                    id: npText
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, Math.max(0, nowPlaying.width - 24 - npIcon.width - 9))
                    elide: Text.ElideRight
                    text: nowplaying.artist.length ? nowplaying.artist + "  –  " + nowplaying.title : nowplaying.title
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
            MouseArea {
                id: npMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: nowplaying.raiseSource()
            }
            Accessible.role: Accessible.Button
            Accessible.name: I18n.tr("Gerade läuft: ") + nowplaying.artist + " – " + nowplaying.title
        }

        // Ganz rechts, von rechts nach links: Profilbild, Datum · Uhrzeit, Papierkorb, Tray-Kapsel, Akku
        Row {
            id: rightRow
            anchors.right: parent.right
            anchors.rightMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            spacing: root.schmal ? 10 : 18

            // Akku (nur bei Laptops)
            BatteryGlyph {
                anchors.verticalCenter: parent.verticalCenter
                visible: akku.present && widgetExtras.akkuInstalled
                width: 24; height: 12
                level: akku.percent
                charging: akku.charging
                low: akku.low
                Accessible.role: Accessible.StaticText
                Accessible.name: I18n.tr("Akku ") + akku.percent + I18n.tr(" Prozent, ") + akku.statusText
            }

            // „Let it snow“ – nur im Dezember und Januar
            SchneeKnopf {
                anchors.verticalCenter: parent.verticalCenter
                visible: jahreszeit.snowSeason && !root.schmal
                snowing: jahreszeit.snowing
                onClicked: jahreszeit.letItSnow()
            }

            // Tray-Kapsel (WLAN, Ton, Bluetooth, Programme – auf- und zuklappbar) und dahinter der Papierkorb.
            // Steht der Tray oben, bleibt hier nur der Papierkorb.
            TrayKapsel {
                id: trayIcons
                anchors.verticalCenter: parent.verticalCenter
                screenName: root.screenName
                trayZeigen: shell.trayInTaskbar
                schmal: root.schmal      // eigener Auf/Zu-Zustand, Papierkorb steckt im „⋯“
            }

            // „Fr, 18. Dez · 14:32“ – Klick öffnet den Kalender
            Item {
                id: clockPill
                anchors.verticalCenter: parent.verticalCenter
                width: clockText.implicitWidth + 16
                height: 34
                Rectangle {
                    anchors.fill: parent
                    radius: 10
                    color: clockMouse.containsMouse || (shell.quickPanelOpenOn === root.screenName && shell.panelFocus === "calendar") ? Theme.hover : "transparent"
                }
                Text {
                    id: clockText
                    anchors.centerIn: parent
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                }
                MouseArea {
                    id: clockMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shell.toggleCalendar(root.screenName)
                }
                Timer {
                    interval: 1000
                    running: true
                    repeat: true
                    triggeredOnStart: true
                    onTriggered: {
                        const now = new Date()
                        // z. B. „Fr, 18. Dez · 14:32“
                        clockText.text = root.schmal ? Qt.formatTime(now, "HH:mm")
                                         : now.toLocaleDateString(I18n.locale, "ddd, d. MMM").replace(".,", ",").replace(/\.$/, "")
                                           + "  •  " + Qt.formatTime(now, "HH:mm")
                    }
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Kalender – ") + clockText.text
                Accessible.onPressAction: shell.toggleCalendar(root.screenName)
            }

            // Profilbild – öffnet das Konto-Menü (Profilbild ändern)
            Item {
                anchors.verticalCenter: parent.verticalCenter
                width: 32; height: 32
                Avatar {
                    anchors.centerIn: parent
                    size: 30
                    source: session.avatar
                    initials: session.initials
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 16
                    color: "transparent"
                    border.color: avatarMouse.containsMouse ? Theme.accent : "transparent"
                    border.width: 2
                }
                MouseArea {
                    id: avatarMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shell.toggleAccount(root.screenName)
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Benutzer: ") + session.userName
                Accessible.onPressAction: shell.toggleAccount(root.screenName)
            }
        }
    }

}
