import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Startmenü im Aurora-Design: Suche oben („In Gibeon OS suchen oder AI fragen…“), darunter die
// Startseite mit „Angeheftet“ und „Zuletzt geöffnet“; „Alle Apps“ zeigt die Liste im gewählten Stil.
// Unten Benutzer, Sperren und Ein/Aus.
Item {
    id: root

    property string screenName
    // Schnellstart unter der Suche – Aussehen: "symbole", "kacheln" oder "chips" (Systemsteuerung › Darstellung)
    property string quickStyle: apps.quickStyle || "symbole"
    // Startseite (Angeheftet + Zuletzt geöffnet) oder die Liste aller Apps
    property bool allApps: false
    readonly property bool home: !allApps && search.text.length === 0 && apps.folder === ""

    function openAppMenu(desktopId, name, item, mouse, fromQuick) {
        appMenu.desktopId = desktopId
        appMenu.appName = name
        appMenu.pinned = apps.isPinned(desktopId)
        appMenu.startPinned = apps.isStartPinned(desktopId)
        appMenu.autostart = apps.isAutostart(desktopId)
        appMenu.kidApp = apps.isKidApp(desktopId)
        appMenu.kids = apps.hasKids()
        appMenu.confirming = false
        appMenu.fromQuick = fromQuick
        const p = item.mapToItem(menu, mouse.x, mouse.y)
        appMenu.x = Math.max(8, Math.min(p.x, menu.width - appMenu.width - 8))
        appMenu.y = Math.max(8, Math.min(p.y, menu.height - appMenu.height - 8))
        appMenu.visible = true
    }

    // Frage an die Gibeon KI (Chatfenster auf diesem Monitor)
    function askAi(text) {
        if (typeof kiHelper === "undefined" || !text.trim().length) return
        kiHelper.openChat(root.screenName, text.trim())
        shell.closePopups()
    }

    // „vor 5 Min.“, „Gestern“ … für „Zuletzt geöffnet“
    function since(when) {
        const sec = Math.max(0, Date.now() / 1000 - when)
        if (sec < 60) return I18n.tr("Gerade eben")
        if (sec < 3600) return I18n.tr("vor %1 Min.").arg(Math.floor(sec / 60))
        if (sec < 86400) return I18n.tr("vor %1 Std.").arg(Math.floor(sec / 3600))
        if (sec < 2 * 86400) return I18n.tr("Gestern")
        return I18n.tr("vor %1 Tagen").arg(Math.floor(sec / 86400))
    }

    // Rechtsklick auf einen Schnellstart-Knopf: dasselbe Menü wie in der Liste (ohne „Aus Startmenü entfernen“)
    function openQuickMenu(key, name, item, mouse) {
        const id = apps.quickId(key)
        if (!id) return
        appMenu.desktopId = id
        appMenu.appName = name
        appMenu.pinned = apps.isPinned(id)
        appMenu.startPinned = apps.isStartPinned(id)
        appMenu.autostart = apps.isAutostart(id)
        appMenu.kidApp = apps.isKidApp(id)
        appMenu.kids = apps.hasKids()
        appMenu.confirming = false
        appMenu.fromQuick = true
        const p = item.mapToItem(menu, mouse.x, mouse.y)
        appMenu.x = Math.max(8, Math.min(p.x, menu.width - appMenu.width - 8))
        appMenu.y = Math.min(p.y, menu.height - appMenu.height - 8)
        appMenu.visible = true
    }

    // Wird beim Öffnen aufgerufen
    // Fluid-Glas unter dem Menü
    // Startmenü-Stil (Kategorien / A–Z / Kacheln) aus der Systemsteuerung beim Öffnen übernehmen
    Connections {
        target: Window.window
        function onVisibleChanged() { if (Window.window && Window.window.visible) apps.refreshStyle() }
    }
    Component.onCompleted: apps.refreshStyle()

    // Fenster wachsen aus dem angeklickten Eintrag (KWin-Effekt „gibeon-fenster“).
    // Das Startmenü sitzt links unten direkt über der Taskleiste (52 px, BAR_HEIGHT).
    function noteLaunch(item) {
        const win = Window.window
        const geo = shell.screenGeometry(root.screenName)
        if (!item || !win || geo.width === undefined) return
        const p = item.mapToItem(null, 32, item.height / 2)
        windowAnim.noteLaunch(geo.x + p.x, geo.y + geo.height - 52 - win.height + p.y)
    }

    function updateBlur() {
        shell.setBlur(Window.window, [{ x: menu.x, y: menu.y, w: menu.width, h: menu.height, r: menu.radius }])
    }

    function opened() {
        Qt.callLater(updateBlur)
        apps.closeFolder()
        root.allApps = false
        search.text = ""
        powerMenu.visible = false
        powerMenu.confirmServer = false
        session.refreshServer()
        session.refreshAvatar()
        appMenu.visible = false
        editor.visible = false
        list.currentIndex = -1
        list.positionViewAtBeginning()
        search.forceActiveFocus()
    }

    Keys.onEscapePressed: root.back()

    // Startmenü-Editor: Strg + Rechtsklick irgendwo im Startmenü
    function openEditor() {
        appMenu.visible = false
        powerMenu.visible = false
        editor.visible = true
        editor.forceActiveFocus()
    }
    function wantsEditor(mouse) {
        if (mouse.button === Qt.RightButton && (mouse.modifiers & Qt.ControlModifier)) {
            root.openEditor()
            return true
        }
        return false
    }

    // Esc: erst aus dem Ordner „Gibeon OS Suite“ zurück, dann Menü schließen
    function back() {
        if (editor.visible) {
            editor.visible = false
            search.forceActiveFocus()
        } else if (apps.folder !== "") {
            apps.closeFolder()
            list.currentIndex = -1
            search.forceActiveFocus()
        } else if (root.allApps && search.text.length === 0) {
            root.allApps = false
            search.forceActiveFocus()
        } else {
            shell.closePopups()
        }
    }

    // Fluid-Design: Glasfläche mit runden Ecken und Lichtkante oben
    Rectangle {
        id: menu
        x: 8
        width: 540
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 10
        radius: 30
        color: Theme.menuBackground(shell.blurAvailable)   // eigene Farbe/Deckkraft: Systemsteuerung › Darstellung
        border.color: Theme.glassEdge
        border.width: 1

        // Eintrag gedrückt halten und ziehen: innerhalb seiner Kategorie verschieben (wird gespeichert)
        property string ziehId: ""
        property string ziehKat: ""
        property string ziehName: ""
        property string ziehIcon: ""
        property string zielId: ""
        property bool zielDahinter: false
        property point ziehPunkt: Qt.point(0, 0)        // Mauszeiger in menu-Koordinaten
        function ziehStart(item, mouse) {
            if (!apps.kannSortieren()) return false
            ziehId = item.desktopId; ziehKat = item.kategorie; ziehName = item.name; ziehIcon = item.icon
            zielId = ""
            ziehPunkt = item.mapToItem(menu, mouse.x, mouse.y)
            return true
        }
        // view: ListView oder GridView; waagerecht: bei Kacheln entscheidet links/rechts
        function ziehBewegen(item, mouse, view, waagerecht) {
            if (ziehId === "") return
            ziehPunkt = item.mapToItem(menu, mouse.x, mouse.y)
            const p = item.mapToItem(view.contentItem, mouse.x, mouse.y)
            const i = view.indexAt(p.x, p.y)
            const ziel = i >= 0 ? view.itemAtIndex(i) : null
            if (!ziel || ziel.kategorie !== ziehKat || ziel.desktopId === ziehId) { zielId = ""; return }
            zielId = ziel.desktopId
            zielDahinter = waagerecht ? p.x > ziel.x + ziel.width / 2 : p.y > ziel.y + ziel.height / 2
            // am Rand automatisch weiterscrollen
            const v = item.mapToItem(view, mouse.x, mouse.y)
            ziehScroll.view = view
            ziehScroll.richtung = v.y < 40 ? -1 : v.y > view.height - 40 ? 1 : 0
        }
        function ziehEnde() {
            if (ziehId !== "" && zielId !== "")
                apps.einreihen(ziehId, zielId, zielDahinter)
            ziehId = ""; zielId = ""; ziehScroll.richtung = 0
        }
        Timer {
            id: ziehScroll
            property var view: null
            property int richtung: 0
            interval: 16; repeat: true
            running: richtung !== 0 && menu.ziehId !== ""
            onTriggered: {
                if (!view) return
                view.contentY = Math.max(view.originY, Math.min(view.originY + view.contentHeight - view.height,
                                                                 view.contentY + richtung * 8))
            }
        }

        Rectangle {
            x: menu.radius
            y: 1
            width: menu.width - 2 * menu.radius
            height: 1
            color: Theme.glassShine
        }
        GlassSheen { radius: menu.radius }
        // Strg + Rechtsklick auf eine freie Stelle öffnet den Startmenü-Editor
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.RightButton
            onClicked: (mouse) => root.wantsEditor(mouse)
        }
        // Fluid-Glas: durchscheinend, KWin zeichnet den Hintergrund dahinter weich
        onHeightChanged: Qt.callLater(root.updateBlur)

        TextField {
            GibeonT.ContextMenu.menu: CTextMenu {}
            id: search
            anchors {
                top: parent.top
                left: parent.left
                right: parent.right
                topMargin: 18
                leftMargin: 18
                rightMargin: 18
            }
            height: 42
            leftPadding: 42
            rightPadding: 14
            placeholderText: I18n.tr("In Gibeon OS suchen oder AI fragen…")
            placeholderTextColor: Theme.textMuted
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: 14
            selectByMouse: true
            background: Rectangle {
                radius: 21
                color: Qt.rgba(Theme.ground.r, Theme.ground.g, Theme.ground.b, 0.55)
                border.color: Theme.accent
                border.width: 1.5
            }

            SvgIcon {
                anchors.left: parent.left
                anchors.leftMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                name: "search"
                size: 16
            }

            onTextChanged: {
                if (text.length > 0)
                    apps.closeFolder()
                apps.filterText = text
                list.currentIndex = (text.length > 0 && list.count > 0) ? 0 : -1
            }
            Keys.onDownPressed: {
                list.forceActiveFocus()
                if (list.currentIndex < 0 && list.count > 0)
                    list.currentIndex = 0
            }
            // Enter: erste passende App – gibt es keine, geht die Frage an die Gibeon KI
            Keys.onReturnPressed: list.count > 0 ? list.launchCurrent() : root.askAi(text)
            Keys.onEnterPressed: list.count > 0 ? list.launchCurrent() : root.askAi(text)
            Keys.onEscapePressed: root.back()

            Accessible.name: I18n.tr("Apps suchen")
        }

        // Schnellstart unter der Suche: Dateien, Terminal, Systemsteuerung, Software
        // (stehen deshalb nicht mehr in der Liste – über die Suche findet man sie weiter)
        Item {
            id: quick
            readonly property var items: [
                { key: "dateien", name: I18n.tr("Dateien"), icon: "files" },
                { key: "terminal", name: I18n.tr("Terminal"), icon: "terminal" },
                { key: "systemsteuerung", name: I18n.tr("Systemsteuerung"), icon: "settings" },
                { key: "software", name: I18n.tr("Software"), icon: "store" }
            ]
            readonly property real cell: (width - 3 * 8) / 4
            visible: search.text.length === 0 && root.allApps
            anchors.top: search.bottom
            anchors.topMargin: visible ? 14 : 0
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 18
            anchors.rightMargin: 18
            height: !visible ? 0 : root.quickStyle === "kacheln" ? 74 : root.quickStyle === "chips" ? 80 : 66
            function start(item, key) {
                try { root.noteLaunch(item) } catch (e) {}   // nur die Öffnen-Animation – darf den Start nie verhindern
                apps.launchQuick(key)
                shell.closePopups()
            }

            // A) Symbole: runde Knöpfe mit Namen darunter
            Row {
                visible: root.quickStyle === "symbole"
                spacing: 8
                Repeater {
                    model: quick.items
                    delegate: Item {
                        id: qa
                        required property var modelData
                        width: quick.cell
                        height: 66
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 44; height: 44; radius: 22
                            color: qaMouse.containsMouse ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.28) : Theme.tint(0.08)
                            border.color: qaMouse.containsMouse ? Theme.accent : Theme.hairline
                            SvgIcon { anchors.centerIn: parent; name: qa.modelData.icon; size: 21 }
                        }
                        Text {
                            anchors.bottom: parent.bottom
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            text: qa.modelData.name
                            fontSizeMode: Text.HorizontalFit
                            minimumPixelSize: 9
                            color: Theme.text
                            font.family: Theme.fontFamily; font.pixelSize: 11
                        }
                        MouseArea {
                            id: qaMouse
                            objectName: "quick-" + qa.modelData.key
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (mouse) => {
                                if (root.wantsEditor(mouse)) return
                                if (mouse.button === Qt.RightButton) root.openQuickMenu(qa.modelData.key, qa.modelData.name, qa, mouse)
                                else quick.start(qa, qa.modelData.key)
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: qa.modelData.name
                    }
                }
            }

            // B) Kacheln: vier Glas-Kacheln mit Symbol und Namen
            Row {
                visible: root.quickStyle === "kacheln"
                spacing: 8
                Repeater {
                    model: quick.items
                    delegate: Rectangle {
                        id: qb
                        required property var modelData
                        width: quick.cell
                        height: 74
                        radius: 16
                        color: qbMouse.containsMouse ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22) : Theme.tint(0.06)
                        border.color: qbMouse.containsMouse ? Theme.accent : Theme.hairline
                        SvgIcon { anchors.horizontalCenter: parent.horizontalCenter; y: 13; name: qb.modelData.icon; size: 24 }
                        Text {
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 10
                            x: 4; width: parent.width - 8
                            horizontalAlignment: Text.AlignHCenter
                            text: qb.modelData.name
                            fontSizeMode: Text.HorizontalFit
                            minimumPixelSize: 9
                            color: Theme.text
                            font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true
                        }
                        MouseArea {
                            id: qbMouse
                            objectName: "quick-" + qb.modelData.key
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (mouse) => {
                                if (root.wantsEditor(mouse)) return
                                if (mouse.button === Qt.RightButton) root.openQuickMenu(qb.modelData.key, qb.modelData.name, qb, mouse)
                                else quick.start(qb, qb.modelData.key)
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: qb.modelData.name
                    }
                }
            }

            // C) Chips: zwei Reihen mit Symbol und Namen nebeneinander
            Grid {
                visible: root.quickStyle === "chips"
                columns: 2
                rowSpacing: 8
                columnSpacing: 8
                Repeater {
                    model: quick.items
                    delegate: Rectangle {
                        id: qc
                        required property var modelData
                        width: (quick.width - 8) / 2
                        height: 36
                        radius: 18
                        color: qcMouse.containsMouse ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.30)
                                                     : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)
                        border.color: qcMouse.containsMouse ? Theme.accent : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.35)
                        SvgIcon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: qc.modelData.icon; size: 17 }
                        Text {
                            x: 40
                            width: parent.width - 52
                            anchors.verticalCenter: parent.verticalCenter
                            text: qc.modelData.name
                            elide: Text.ElideRight
                            color: Theme.text
                            font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                        }
                        MouseArea {
                            id: qcMouse
                            objectName: "quick-" + qc.modelData.key
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onClicked: (mouse) => {
                                if (root.wantsEditor(mouse)) return
                                if (mouse.button === Qt.RightButton) root.openQuickMenu(qc.modelData.key, qc.modelData.name, qc, mouse)
                                else quick.start(qc, qc.modelData.key)
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: qc.modelData.name
                    }
                }
            }
        }

        Item {
            id: heading
            visible: !root.home
            anchors.top: quick.bottom
            anchors.topMargin: 12
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            height: 26

            // Zurück aus dem Ordner
            Rectangle {
                id: backButton
                visible: apps.folder !== "" || (root.allApps && search.text.length === 0)
                width: 26
                height: 26
                radius: 13
                anchors.verticalCenter: parent.verticalCenter
                color: backMouse.containsMouse ? Theme.hover : "transparent"
                SvgIcon {
                    anchors.centerIn: parent
                    name: "chevron-left"
                    size: 14
                }
                MouseArea {
                    id: backMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.back()
                }
                Accessible.role: Accessible.Button
                Accessible.name: apps.folder !== "" ? I18n.tr("Zurück zu allen Apps") : I18n.tr("Zurück zur Startseite")
            }

            // Suche: dieselbe Frage an die Gibeon KI stellen
            Rectangle {
                id: aiButton
                visible: search.text.trim().length > 0 && typeof kiHelper !== "undefined"
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                height: 26
                width: aiText.implicitWidth + 34
                radius: 13
                color: aiMouse.containsMouse ? Qt.darker(Theme.accent, 1.08) : Theme.accent
                Text { x: 10; anchors.verticalCenter: parent.verticalCenter; text: "✦"; color: Theme.accentText; font.pixelSize: 12 }
                Text {
                    id: aiText
                    x: 26
                    anchors.verticalCenter: parent.verticalCenter
                    text: I18n.tr("AI fragen")
                    color: Theme.accentText
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.bold: true
                }
                MouseArea {
                    id: aiMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.askAi(search.text)
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Gibeon KI fragen")
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                x: backButton.visible ? backButton.width + 6 : 8
                text: search.text.length > 0 ? I18n.tr("Ergebnisse") : (apps.folder !== "" ? apps.folderName : I18n.tr("Alle Apps"))
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
        }

        // Kachel-Ansicht: Kategorien zum Antippen (Systemsteuerung › Darstellung › Startmenü)
        readonly property bool tilesMode: apps.style === "kacheln" && search.text.length === 0 && apps.folder === "" && !root.home
        Flickable {
            id: chips
            visible: menu.tilesMode
            anchors.top: heading.bottom
            anchors.topMargin: 6
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            height: visible ? 32 : 0
            clip: true
            contentWidth: chipRow.width
            flickableDirection: Flickable.HorizontalFlick
            boundsBehavior: Flickable.StopAtBounds
            Row {
                id: chipRow
                spacing: 6
                Repeater {
                    model: [""].concat(apps.categories)
                    delegate: Rectangle {
                        required property string modelData
                        readonly property bool on: apps.category === modelData
                        height: 28
                        width: chipText.implicitWidth + 22
                        radius: 14
                        color: on ? Theme.accent : (chipMouse.containsMouse ? Theme.hover : Theme.tint(0.06))
                        Text {
                            id: chipText
                            anchors.centerIn: parent
                            text: parent.modelData === "" ? I18n.tr("Alle") : I18n.tr(parent.modelData)
                            color: parent.on ? Theme.accentText : Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.bold: parent.on
                        }
                        MouseArea {
                            id: chipMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: apps.setCategory(parent.modelData)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Kategorie ") + chipText.text
                    }
                }
            }
        }

        GridView {
            id: tiles
            objectName: "startTiles"
            visible: menu.tilesMode
            anchors {
                top: chips.bottom
                topMargin: 8
                left: parent.left
                right: parent.right
                bottom: footer.top
                leftMargin: 10
                rightMargin: 10
                bottomMargin: 6
            }
            clip: true
            model: menu.tilesMode ? apps : null
            cellWidth: Math.floor(width / 3)
            cellHeight: 92
            boundsBehavior: Flickable.StopAtBounds
            delegate: Item {
                id: tile
                required property int index
                required property string name
                required property string icon
                required property string desktopId
                required property bool foreign
                required property bool isFolder
                required property string kategorie
                width: tiles.cellWidth
                height: tiles.cellHeight
                opacity: menu.ziehId === tile.desktopId ? 0.35 : 1
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 3
                    radius: 14
                    color: tileMouse.pressed ? Theme.pressed : (tileMouse.containsMouse ? Theme.tint(Theme.light ? 0.06 : 0.10) : "transparent")
                }
                Rectangle {   // Einfügemarke beim Verschieben
                    visible: menu.zielId === tile.desktopId
                    x: menu.zielDahinter ? parent.width - 2 : -1
                    y: 10; width: 3; height: parent.height - 20; radius: 2
                    color: Theme.accent
                }
                Rectangle {   // eigener Ordner (Startmenü-Editor): Kachel mit Rahmen
                    visible: tile.isFolder
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 6
                    width: 46; height: 46; radius: 14
                    color: Theme.raised
                    border.color: Theme.hairline
                }
                Image {
                    id: tileIcon
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 12
                    // Symbole wie in der Taskleiste: nur das Zeichen, ohne runde Fläche
                    width: 34; height: 34
                    sourceSize.width: 68; sourceSize.height: 68
                    fillMode: Image.PreserveAspectFit
                    source: iconFiles.flat(tile.icon)
                    asynchronous: true
                    smooth: true
                }
                Row {
                    anchors.top: tileIcon.bottom
                    anchors.topMargin: 6
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 4
                    Text {
                        width: Math.min(implicitWidth, tile.width - 12 - (tile.foreign ? tileStar.implicitWidth + 4 : 0))
                        text: tile.name
                        elide: Text.ElideRight
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                    Text {   // nicht von Gibeon OS: dezenter Stern
                        id: tileStar
                        visible: tile.foreign
                        text: "★"
                        color: Theme.text
                        opacity: 0.1
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
                MouseArea {
                    id: tileMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    cursorShape: menu.ziehId !== "" ? Qt.ClosedHandCursor : Qt.PointingHandCursor
                    pressAndHoldInterval: 450
                    preventStealing: menu.ziehId !== ""
                    onPressAndHold: (mouse) => { if (mouse.button === Qt.LeftButton) menu.ziehStart(tile, mouse) }
                    onPositionChanged: (mouse) => menu.ziehBewegen(tile, mouse, tiles, true)
                    onReleased: menu.ziehEnde()
                    onCanceled: { menu.ziehId = ""; menu.zielId = "" }
                    onClicked: (mouse) => {
                        if (root.wantsEditor(mouse)) return
                        if (mouse.button === Qt.RightButton) {
                            if (tile.isFolder)
                                return
                            appMenu.desktopId = tile.desktopId
                            appMenu.fromQuick = false
                            appMenu.appName = tile.name
                            appMenu.pinned = apps.isPinned(tile.desktopId)
                            appMenu.autostart = apps.isAutostart(tile.desktopId)
                            appMenu.kidApp = apps.isKidApp(tile.desktopId)
                            appMenu.kids = apps.hasKids()
                            appMenu.confirming = false
                            const p = tile.mapToItem(menu, mouse.x, mouse.y)
                            appMenu.x = Math.min(p.x, menu.width - appMenu.width - 8)
                            appMenu.y = Math.min(p.y, menu.height - appMenu.height - 8)
                            appMenu.visible = true
                            return
                        }
                        root.noteLaunch(tile)
                        if (apps.launchAt(tile.index))
                            shell.closePopups()
                    }
                }
                Accessible.role: Accessible.Button
                Accessible.name: tile.name
            }
        }

        ListView {
            id: list
            visible: !menu.tilesMode && !root.home

            function launchCurrent() {
                if (count === 0)
                    return
                root.noteLaunch(currentItem)
                if (apps.launchAt(currentIndex >= 0 ? currentIndex : 0))
                    shell.closePopups()
                else
                    currentIndex = 0
            }

            anchors {
                top: heading.bottom
                topMargin: 4
                left: parent.left
                right: parent.right
                bottom: footer.top
                leftMargin: 10
                rightMargin: 10
                bottomMargin: 6
            }
            clip: true
            model: apps
            spacing: 4
            keyNavigationEnabled: true
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: 0

            section.property: "letter"
            section.criteria: ViewSection.FullString
            section.delegate: Item {
                required property string section
                width: ListView.view.width
                height: section.length > 0 ? 34 : 0
                visible: section.length > 0
                Text {
                    x: 12
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6
                    text: parent.section.length > 1 ? I18n.tr(parent.section) : parent.section
                    color: Theme.accent
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.bold: true
                }
            }

            delegate: Rectangle {
                id: row
                required property int index
                required property string name
                required property string icon
                required property string comment
                required property string desktopId
                required property bool foreign
                required property bool isFolder
                required property var folderIcons
                required property int folderCount
                required property string kategorie

                width: ListView.view.width
                height: 46
                radius: 16
                opacity: menu.ziehId === row.desktopId ? 0.35 : 1
                Rectangle {   // Einfügemarke beim Verschieben
                    visible: menu.zielId === row.desktopId
                    x: 12; width: parent.width - 24; height: 3; radius: 2
                    y: menu.zielDahinter ? parent.height : -3
                    z: 2
                    color: Theme.accent
                }
                color: rowMouse.pressed ? Theme.pressed
                       : ((rowMouse.containsMouse || ListView.isCurrentItem) ? Theme.tint(Theme.light ? 0.06 : 0.10) : "transparent")
                // Auswahl als leuchtende Glasfläche: Lichtkante oben
                Rectangle {
                    visible: rowMouse.containsMouse || row.ListView.isCurrentItem
                    x: 12
                    y: 0
                    width: parent.width - 24
                    height: 1
                    color: Qt.rgba(1, 1, 1, Theme.light ? 0.9 : 0.2)
                }

                // Ordner „Gibeon OS Suite“: kleine Vorschau der Apps darin
                Rectangle {
                    visible: row.isFolder
                    x: 10
                    anchors.verticalCenter: parent.verticalCenter
                    width: 30
                    height: 30
                    radius: 8
                    color: Theme.raised
                    border.color: Theme.hairline
                    Grid {
                        anchors.centerIn: parent
                        columns: 2
                        spacing: 2
                        Repeater {
                            model: row.folderIcons
                            delegate: Image {
                                required property string modelData
                                width: 11
                                height: 11
                                sourceSize.width: 24
                                sourceSize.height: 24
                                source: iconFiles.flat(modelData)
                                asynchronous: true
                                smooth: true
                            }
                        }
                    }
                }

                Text {
                    visible: row.isFolder
                    anchors.right: parent.right
                    anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.folderCount + "  ›"
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }

                Image {
                    id: appIcon
                    visible: !row.isFolder
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    // wie in der Taskleiste: Gibeon-Symbole ohne runde Fläche, fremde Logos wie sie sind
                    width: 24
                    height: 24
                    sourceSize.width: 48
                    sourceSize.height: 48
                    fillMode: Image.PreserveAspectFit
                    source: iconFiles.flat(row.icon)
                    asynchronous: true
                    smooth: true
                }

                Text {
                    id: rowName
                    anchors.left: appIcon.right
                    anchors.leftMargin: 14
                    anchors.right: parent.right
                    anchors.rightMargin: 12 + (row.foreign ? rowStar.implicitWidth + 8 : 0)
                    anchors.verticalCenter: parent.verticalCenter
                    text: row.name
                    elide: Text.ElideRight
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                }
                Text {   // nicht von Gibeon OS: dezenter Stern direkt hinter dem Namen
                    id: rowStar
                    visible: row.foreign
                    x: rowName.x + Math.min(rowName.contentWidth, rowName.width) + 8
                    anchors.verticalCenter: parent.verticalCenter
                    text: "★"
                    color: Theme.text
                    opacity: 0.1
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                }

                MouseArea {
                    id: rowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    cursorShape: menu.ziehId !== "" ? Qt.ClosedHandCursor : Qt.PointingHandCursor
                    pressAndHoldInterval: 450
                    preventStealing: menu.ziehId !== ""
                    onPressAndHold: (mouse) => { if (mouse.button === Qt.LeftButton) menu.ziehStart(row, mouse) }
                    onPositionChanged: (mouse) => menu.ziehBewegen(row, mouse, list, false)
                    onReleased: menu.ziehEnde()
                    onCanceled: { menu.ziehId = ""; menu.zielId = "" }
                    onClicked: (mouse) => {
                        if (root.wantsEditor(mouse)) return
                        if (mouse.button === Qt.RightButton) {
                            if (row.isFolder)
                                return
                            appMenu.desktopId = row.desktopId
                            appMenu.fromQuick = false
                            appMenu.appName = row.name
                            appMenu.pinned = apps.isPinned(row.desktopId)
                            appMenu.autostart = apps.isAutostart(row.desktopId)
                            appMenu.kidApp = apps.isKidApp(row.desktopId)
                            appMenu.kids = apps.hasKids()
                            appMenu.confirming = false
                            const p = row.mapToItem(menu, mouse.x, mouse.y)
                            appMenu.x = Math.min(p.x, menu.width - appMenu.width - 8)
                            appMenu.y = Math.min(p.y, menu.height - appMenu.height - 8)
                            appMenu.visible = true
                            return
                        }
                        root.noteLaunch(row)
                        if (apps.launchAt(row.index))
                            shell.closePopups()
                        else
                            list.positionViewAtBeginning()
                    }
                }

                Accessible.role: Accessible.ListItem
                Accessible.name: row.name
                Accessible.description: row.comment
            }

            Keys.onReturnPressed: launchCurrent()
            Keys.onEnterPressed: launchCurrent()
            Keys.onUpPressed: {
                if (currentIndex <= 0)
                    search.forceActiveFocus()
                else
                    decrementCurrentIndex()
            }
            Keys.onPressed: (event) => {
                // Einfach lostippen springt zurück in die Suche
                if (event.text.length > 0 && event.text.trim().length > 0 && !(event.modifiers & Qt.ControlModifier)) {
                    search.forceActiveFocus()
                    search.text += event.text
                    event.accepted = true
                }
            }

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
                // Scrollbalken passend zum Design, beim Drüberfahren in Akzentfarbe
                contentItem: Rectangle {
                    implicitWidth: 6
                    radius: 3
                    color: parent.hovered || parent.pressed ? Theme.accent : Theme.tint(Theme.light ? 0.22 : 0.28)
                }
            }

            Text {
                anchors.centerIn: parent
                visible: list.count === 0
                text: I18n.tr("Keine App gefunden")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
            }
        }

        // Startseite: Angeheftet (Raster) und Zuletzt geöffnet
        Item {
            id: homePage
            objectName: "startHome"
            visible: root.home
            anchors {
                top: search.bottom
                topMargin: 18
                left: parent.left
                right: parent.right
                bottom: footer.top
                leftMargin: 18
                rightMargin: 18
                bottomMargin: 8
            }

            component SectionTitle: Text {
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                font.bold: true
            }

            SectionTitle { id: pinTitle; text: I18n.tr("Angeheftet") }
            Rectangle {
                id: allButton
                objectName: "allAppsButton"
                anchors.right: parent.right
                anchors.verticalCenter: pinTitle.verticalCenter
                height: 28
                width: allText.implicitWidth + 36
                radius: 14
                color: allMouse.containsMouse ? Theme.tint(0.10) : Theme.tint(0.05)
                Text {
                    id: allText
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: I18n.tr("Alle Apps")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
                SvgIcon {
                    anchors.right: parent.right
                    anchors.rightMargin: 9
                    anchors.verticalCenter: parent.verticalCenter
                    name: "chevron-left"
                    size: 11
                    rotation: 180
                }
                MouseArea {
                    id: allMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: { root.allApps = true; list.currentIndex = -1; list.positionViewAtBeginning() }
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Alle Apps")
            }

            GridView {
                id: pinGrid
                objectName: "startPins"
                anchors.top: pinTitle.bottom
                anchors.topMargin: 12
                anchors.left: parent.left
                anchors.right: parent.right
                readonly property int rows: Math.max(1, Math.min(3, Math.ceil(count / 6)))
                height: rows * cellHeight
                interactive: false
                cellWidth: Math.floor(width / 6)
                cellHeight: 88
                model: apps.startPins
                delegate: Item {
                    id: pin
                    required property var modelData
                    width: pinGrid.cellWidth
                    height: pinGrid.cellHeight
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 3
                        radius: 14
                        color: pinMouse.pressed ? Theme.pressed : (pinMouse.containsMouse ? Theme.tint(0.06) : "transparent")
                    }
                    Rectangle {      // helle Glaskachel hinter dem Symbol
                        id: pinBack
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 10
                        width: 46; height: 46; radius: 14
                        color: Theme.tint(0.045)
                        border.color: Theme.tint(0.05)
                        Image {
                            anchors.centerIn: parent
                            width: 30; height: 30
                            sourceSize.width: 60; sourceSize.height: 60
                            fillMode: Image.PreserveAspectFit
                            source: iconFiles.flat(pin.modelData.icon)
                            asynchronous: true
                            smooth: true
                        }
                    }
                    Text {
                        anchors.top: pinBack.bottom
                        anchors.topMargin: 6
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: parent.width - 8
                        horizontalAlignment: Text.AlignHCenter
                        text: pin.modelData.name
                        elide: Text.ElideRight
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                    MouseArea {
                        id: pinMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: Qt.PointingHandCursor
                        onClicked: (mouse) => {
                            if (root.wantsEditor(mouse)) return
                            if (mouse.button === Qt.RightButton) {
                                root.openAppMenu(pin.modelData.desktopId, pin.modelData.name, pin, mouse, false)
                                return
                            }
                            try { root.noteLaunch(pin) } catch (e) {}
                            apps.launch(pin.modelData.desktopId)
                            shell.closePopups()
                        }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: pin.modelData.name
                }
            }
            Text {
                visible: pinGrid.count === 0
                anchors.top: pinTitle.bottom
                anchors.topMargin: 16
                text: I18n.tr("Rechtsklick auf eine App › „An Start anheften“")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }

            SectionTitle {
                id: recentTitle
                visible: recentGrid.count > 0
                anchors.top: pinGrid.bottom
                anchors.topMargin: 18
                text: I18n.tr("Zuletzt geöffnet")
            }
            GridView {
                id: recentGrid
                objectName: "startRecent"
                anchors.top: recentTitle.bottom
                anchors.topMargin: 10
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                clip: true
                interactive: false
                cellWidth: Math.floor(width / 2)
                cellHeight: 56
                model: apps.recent
                delegate: Item {
                    id: rec
                    required property var modelData
                    width: recentGrid.cellWidth
                    height: recentGrid.cellHeight
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 3
                        radius: 12
                        color: recMouse.pressed ? Theme.pressed : (recMouse.containsMouse ? Theme.tint(0.06) : "transparent")
                    }
                    Rectangle {
                        id: recBack
                        x: 10
                        anchors.verticalCenter: parent.verticalCenter
                        width: 36; height: 36; radius: 11
                        color: Theme.tint(0.045)
                        border.color: Theme.tint(0.05)
                        Image {
                            anchors.centerIn: parent
                            width: 22; height: 22
                            sourceSize.width: 44; sourceSize.height: 44
                            fillMode: Image.PreserveAspectFit
                            source: iconFiles.flat(rec.modelData.icon)
                            asynchronous: true
                            smooth: true
                        }
                    }
                    Column {
                        anchors.left: recBack.right
                        anchors.leftMargin: 10
                        anchors.right: parent.right
                        anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2
                        Text {
                            width: parent.width
                            text: rec.modelData.name
                            elide: Text.ElideRight
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                        }
                        Text {
                            text: root.since(rec.modelData.when)
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                        }
                    }
                    MouseArea {
                        id: recMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: Qt.PointingHandCursor
                        onClicked: (mouse) => {
                            if (root.wantsEditor(mouse)) return
                            if (mouse.button === Qt.RightButton) {
                                root.openAppMenu(rec.modelData.desktopId, rec.modelData.name, rec, mouse, false)
                                return
                            }
                            try { root.noteLaunch(rec) } catch (e) {}
                            apps.launch(rec.modelData.desktopId)
                            shell.closePopups()
                        }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: rec.modelData.name
                }
            }
        }

        // Ein/Aus-Menü
        Rectangle {
            id: powerMenu
            // Server-Modus fragt erst nach, weil dabei alle Programme schließen
            property bool confirmServer: false
            visible: false
            onVisibleChanged: if (!visible) confirmServer = false
            anchors.right: parent.right
            anchors.rightMargin: 12
            anchors.bottom: footer.top
            anchors.bottomMargin: 8
            width: confirmServer ? 300 : 200
            height: confirmServer ? serverConfirm.implicitHeight + 28 : powerColumn.implicitHeight + 12
            radius: 14
            color: Theme.raised
            border.color: Theme.hairline
            border.width: 1
            z: 2

            Column {
                id: powerColumn
                visible: !powerMenu.confirmServer
                anchors.fill: parent
                anchors.margins: 6
                spacing: 2

                Repeater {
                    model: [
                        { label: I18n.tr("Bereitschaft"), action: "suspend" },
                        { label: I18n.tr("Neu starten"), action: "reboot" },
                        { label: I18n.tr("Ausschalten"), action: "poweroff" },
                        { label: I18n.tr("Abmelden"), action: "logout" }
                    ].concat(session.serverModeAvailable
                             ? [{ label: I18n.tr("Server-Modus"), action: "serverMode", icon: "server" }] : [])
                    delegate: Rectangle {
                        required property var modelData
                        width: powerColumn.width
                        height: 40
                        radius: 10
                        color: pm.containsMouse ? Theme.hover : "transparent"
                        SvgIcon {
                            visible: !!parent.modelData.icon
                            anchors.right: parent.right
                            anchors.rightMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                            name: parent.modelData.icon || "server"
                            size: 15
                        }
                        Text {
                            x: 14
                            anchors.verticalCenter: parent.verticalCenter
                            text: parent.modelData.label
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                        }
                        MouseArea {
                            id: pm
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (parent.modelData.action === "serverMode") {
                                    powerMenu.confirmServer = true
                                    return
                                }
                                shell.closePopups()
                                session[parent.modelData.action]()
                            }
                        }
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.label
                    }
                }
            }

            // Rückfrage für den Server-Modus
            Column {
                id: serverConfirm
                visible: powerMenu.confirmServer
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 14
                spacing: 10

                Row {
                    spacing: 10
                    SvgIcon { name: "server"; size: 18; anchors.verticalCenter: parent.verticalCenter }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Server-Modus starten?")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.bold: true
                    }
                }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Alle Programme werden geschlossen – speichere vorher deine Arbeit. ")
                          + I18n.tr("Nur „Mein Server“ bleibt online, der PC geht nicht in Bereitschaft. ")
                          + I18n.tr("Zurück geht es über den Anmeldebildschirm.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    lineHeight: 1.25
                }
                Row {
                    anchors.right: parent.right
                    spacing: 8
                    bottomPadding: 2
                    CButton { text: I18n.tr("Abbrechen"); onClicked: powerMenu.confirmServer = false }
                    CButton {
                        text: I18n.tr("Starten")
                        primary: true
                        onClicked: {
                            shell.closePopups()
                            session.serverMode()
                        }
                    }
                }
            }
        }

        // Rechtsklick auf eine App
        // Angeheftete Apps lassen sich nur in der Taskleiste lösen (Rechtsklick dort) – hier steht dann
        // nur ein Hinweis. „Aus Startmenü entfernen“ fragt vorher nach.
        Rectangle {
            id: appMenu
            property string desktopId: ""
            property string appName: ""
            property bool pinned: false
            property bool startPinned: false   // im Startmenü › Angeheftet
            property bool autostart: false
            property bool confirming: false
            property bool fromQuick: false     // vom Schnellstart: nicht „Aus Startmenü entfernen“
            property bool kidApp: false        // im Kinder-Launcher freigegeben
            property bool kids: false          // gibt es Kinderkonten?
            visible: false
            z: 3
            width: 270
            height: confirming ? confirmCol.implicitHeight + 24 : menuCol.implicitHeight + 8
            radius: 12
            color: Theme.raised
            border.color: Theme.hairline
            onVisibleChanged: {
                if (!visible) confirming = false
                else startPinned = apps.isStartPinned(desktopId)
            }

            component MenuRow: Rectangle {
                id: mrow
                property string icon: ""
                property string label: ""
                property bool active: true
                property bool danger: false
                signal triggered()
                width: appMenu.width - 8
                height: 36
                radius: 9
                color: active && mrowMouse.containsMouse ? Theme.tint(0.08) : "transparent"
                SvgIcon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: mrow.icon; size: 15; visible: mrow.icon.length > 0; opacity: mrow.active ? 1 : 0.5 }
                Text {
                    x: mrow.icon.length > 0 ? 36 : 12
                    width: parent.width - x - 8
                    anchors.verticalCenter: parent.verticalCenter
                    text: mrow.label
                    color: mrow.danger ? Theme.flame : (mrow.active ? Theme.text : Theme.textMuted)
                    elide: Text.ElideRight
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
                MouseArea {
                    id: mrowMouse
                    anchors.fill: parent
                    enabled: mrow.active
                    hoverEnabled: true
                    cursorShape: mrow.active ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: mrow.triggered()
                }
                Accessible.role: Accessible.MenuItem
                Accessible.name: mrow.label
                Accessible.onPressAction: if (mrow.active) mrow.triggered()
            }

            Column {
                id: menuCol
                visible: !appMenu.confirming
                x: 4; y: 4
                spacing: 4
                MenuRow {
                    icon: "plus"
                    objectName: "shelfRow"
                    label: I18n.tr("Zur Ablage hinzufügen")
                    onTriggered: { shelf.addApp(appMenu.desktopId); appMenu.visible = false }
                }
                MenuRow {
                    objectName: "kidRow"
                    visible: appMenu.kids
                    icon: "users"
                    label: appMenu.kidApp ? I18n.tr("Für Kinder sperren") : I18n.tr("Für Kinder freigeben")
                    onTriggered: { apps.setKidApp(appMenu.desktopId, !appMenu.kidApp); appMenu.visible = false }
                }
                MenuRow {
                    objectName: "startPinRow"
                    icon: "pin"
                    label: appMenu.startPinned ? I18n.tr("Vom Start lösen") : I18n.tr("An Start anheften")
                    onTriggered: {
                        if (appMenu.startPinned) apps.unpinStart(appMenu.desktopId)
                        else apps.pinStart(appMenu.desktopId)
                        appMenu.visible = false
                    }
                }
                MenuRow {
                    objectName: "pinRow"
                    icon: "pin"
                    active: !appMenu.pinned
                    label: appMenu.pinned ? I18n.tr("In der Taskleiste angeheftet") : I18n.tr("An die Taskleiste anheften")
                    onTriggered: { apps.pin(appMenu.desktopId); appMenu.visible = false }
                }
                MenuRow {
                    objectName: "autostartRow"
                    icon: appMenu.autostart ? "check" : "power"
                    label: appMenu.autostart ? I18n.tr("Startet beim Anmelden – ausschalten") : I18n.tr("Beim Anmelden starten (Autostart)")
                    onTriggered: {
                        apps.setAutostart(appMenu.desktopId, !appMenu.autostart)
                        appMenu.visible = false
                    }
                }
                MenuRow {
                    objectName: "editorRow"
                    icon: "rename"
                    label: I18n.tr("Startmenü bearbeiten …")
                    onTriggered: root.openEditor()
                }
                MenuRow {
                    objectName: "hideRow"
                    visible: !appMenu.fromQuick
                    label: I18n.tr("Aus Startmenü entfernen …")
                    onTriggered: appMenu.confirming = true
                }
            }

            // Nachfrage vor dem Entfernen
            Column {
                id: confirmCol
                visible: appMenu.confirming
                x: 12; y: 12
                width: appMenu.width - 24
                spacing: 10
                Text {
                    width: parent.width
                    text: I18n.tr("„%1“ aus dem Startmenü entfernen?").arg(appMenu.appName)
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                    font.bold: true
                    wrapMode: Text.Wrap
                }
                Text {
                    width: parent.width
                    text: I18n.tr("Die App bleibt installiert. Wieder einblenden: Systemsteuerung › Darstellung › Startmenü.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
                Row {
                    anchors.right: parent.right
                    spacing: 8
                    CButton {
                        objectName: "hideCancel"
                        text: I18n.tr("Abbrechen")
                        onClicked: appMenu.confirming = false
                    }
                    CButton {
                        objectName: "hideConfirm"
                        text: I18n.tr("Entfernen")
                        primary: true
                        onClicked: {
                            appMenu.visible = false
                            apps.hideFromStartMenu(appMenu.desktopId)
                        }
                    }
                }
            }
        }

        StartMenuEditor {
            id: editor
            visible: false
            anchors.fill: parent
            z: 8
            onFertig: { visible = false; search.forceActiveFocus() }
            Keys.onEscapePressed: root.back()
        }

        // Der gezogene Eintrag schwebt unter dem Mauszeiger mit
        Rectangle {
            visible: menu.ziehId !== ""
            z: 50
            x: Math.max(8, Math.min(menu.width - width - 8, menu.ziehPunkt.x - 30))
            y: menu.ziehPunkt.y - height / 2
            width: ghostRow.implicitWidth + 28; height: 42; radius: 14
            color: Theme.raised
            border.color: Theme.accent; border.width: 2
            Row {
                id: ghostRow
                anchors.centerIn: parent
                spacing: 10
                Image {
                    width: 22; height: 22; sourceSize.width: 44; sourceSize.height: 44
                    fillMode: Image.PreserveAspectFit
                    source: menu.ziehIcon !== "" ? iconFiles.flat(menu.ziehIcon) : ""
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    text: menu.ziehName
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }

        Rectangle {
            id: footer
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 1
            height: 56
            radius: menu.radius - 1
            color: "transparent"

            // eckige Oberkante, runde Unterkante
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                height: parent.radius
                color: "transparent"
            }
            Divider {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
            }

            Row {
                anchors.left: parent.left
                anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10

                Avatar {
                    size: 30
                    source: session.avatar
                    initials: session.initials
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: session.userName
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    font.bold: true
                }
            }

            Row {
                anchors.right: parent.right
                anchors.rightMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2

                // Papierkorb (seit Aurora nicht mehr in der Taskleiste)
                IconButton {
                    width: 40
                    height: 40
                    icon: "trash"
                    iconSize: 16
                    label: I18n.tr("Papierkorb")
                    onClicked: {
                        shell.closePopups()
                        if (typeof trash !== "undefined") trash.open()
                    }
                }
                IconButton {
                    width: 40
                    height: 40
                    icon: "lock"
                    iconSize: 16
                    label: I18n.tr("Sperren")
                    onClicked: {
                        shell.closePopups()
                        session.lock()
                    }
                }
                IconButton {
                    width: 40
                    height: 40
                    icon: "power"
                    iconSize: 16
                    label: I18n.tr("Ein/Aus")
                    active: powerMenu.visible
                    onClicked: powerMenu.visible = !powerMenu.visible
                }
            }
        }
    }
}
