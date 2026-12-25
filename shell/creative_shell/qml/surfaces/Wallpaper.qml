import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects
import QtQuick.Shapes
import Creative

// Hintergrundbild – liegt hinter allen Fenstern, auf jedem Monitor.
// Die Schreibtisch-Symbole werden nach ihrem Zielmonitor gefiltert.
Item {
    id: root
    focus: true

    // Tastatur auf dem Schreibtisch: Entf = in den Papierkorb, Eingabe = öffnen
    Keys.onDeletePressed: desktop.trashSelected()
    Keys.onReturnPressed: desktop.openSelected()
    Keys.onEnterPressed: desktop.openSelected()
    Keys.onEscapePressed: { if (root.movePath !== "") root.cancelMove(); else desktop.clearSelection() }
    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_F2) {
            root.startRename()
            event.accepted = true
        } else if (event.matches(StandardKey.Copy)) {
            desktop.copySelected()
            event.accepted = true
        } else if (event.matches(StandardKey.Paste)) {
            desktop.paste()
            event.accepted = true
        }
    }

    // ---- Umbenennen (F2, Rechtsklick › Umbenennen, neuer Ordner) ----
    property string renamePath: ""
    property string renameError: ""
    function startRename() {
        const sel = desktop.selectedPaths()
        if (sel.length === 1) { root.renameError = ""; root.renamePath = sel[0] }
    }
    function commitRename(path, text) {
        if (root.renamePath !== path) return
        const err = desktop.rename(path, text)
        if (err) root.renameError = err
        else { root.renamePath = ""; root.renameError = ""; root.takeKeyboard() }
    }
    function cancelRename() { root.renamePath = ""; root.renameError = ""; root.takeKeyboard() }
    Connections {
        target: desktop
        function onRenameRequested(path) { root.renameError = ""; root.renamePath = path }
    }

    // Tastatur holen (Entf, Strg+C …): Fenster aktivieren + Fokus aufs Schreibtisch-Element
    function takeKeyboard() {
        if (root.Window.window && !root.Window.window.active) root.Window.window.requestActivate()
        root.forceActiveFocus()
    }

    property string screenName
    readonly property string iconDragFormat: "application/x-creative-desktop-icon"
    readonly property int barSpace: 52
    // obere Leiste mit dem Systemtray: Widgets und Symbole bleiben darunter. Sitzt der Tray in der
    // Taskleiste, gibt es oben keine Leiste – dann docken Widgets direkt am oberen Bildschirmrand an.
    // Kommt der Tray wieder nach oben, rücken sie automatisch darunter (Positionen sind relativ gespeichert).
    readonly property int topSpace: (typeof shell !== "undefined" && shell && shell.trayInTaskbar) ? 0 : 50
    readonly property int minY: topSpace + 8
    // Fluid-Glas der Widgets: diese Ebene liegt weichgezeichnet hinter jedem Widget
    readonly property Item wallLayer: wallLayerItem

    // Milchglas hinter einem Widget: weichgezeichneter Hintergrund, Glas-Tönung, heller Rand,
    // Lichtkante oben. Das Widget selbst ist durchsichtig; diese Fläche liegt ganz unten darin.
    component GlassBackdrop: Item {
        id: gb
        required property Item target
        property color edge: Theme.glassEdge
        property int edgeWidth: 1
        anchors.fill: parent
        z: -1
        // Der Ausschnitt ist ringsum etwas größer als das Widget (rand), damit die Weichzeichnung
        // auch an den Kanten echten Hintergrund hat. Die Maske schneidet genau auf die Widget-Form
        // zu. Ohne autoPadding: Sonst malte MultiEffect einen Streifen über den Rand hinaus – auf dem
        // bewegten Hintergrund sah man ihn als Rechteck unter dem Widget.
        readonly property int rand: 32
        ShaderEffectSource {
            id: gbSrc
            x: -gb.rand
            y: -gb.rand
            width: gb.width + 2 * gb.rand
            height: gb.height + 2 * gb.rand
            sourceItem: root.wallLayer
            sourceRect: Qt.rect(gb.target.x - gb.rand, gb.target.y - gb.rand,
                                gb.target.width + 2 * gb.rand, gb.target.height + 2 * gb.rand)
            live: true
            visible: false
        }
        MultiEffect {
            x: -gb.rand
            y: -gb.rand
            width: gb.width + 2 * gb.rand
            height: gb.height + 2 * gb.rand
            source: gbSrc
            autoPaddingEnabled: false
            paddingRect: Qt.rect(0, 0, 0, 0)
            blurEnabled: true
            blur: 1.0
            blurMax: 48
            saturation: 0.15
            maskEnabled: true
            maskSource: gbMask
        }
        Item {
            id: gbMask
            x: -gb.rand
            y: -gb.rand
            width: gb.width + 2 * gb.rand
            height: gb.height + 2 * gb.rand
            layer.enabled: true
            visible: false
            Rectangle {
                x: gb.rand
                y: gb.rand
                width: gb.width
                height: gb.height
                radius: gb.target.radius
                color: "black"
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: gb.target.radius
            color: Theme.light ? Qt.rgba(1, 1, 1, 0.45) : Qt.rgba(28 / 255, 33 / 255, 46 / 255, 0.42)
            border.color: gb.edge
            border.width: gb.edgeWidth
        }
        Rectangle {
            x: gb.target.radius
            y: 1
            width: Math.max(0, parent.width - 2 * gb.target.radius)
            height: 1
            color: Theme.glassShine
        }
        GlassSheen { radius: gb.target.radius }
    }

    // Eine Position auf dem Ersatzmonitor ändert die gespeicherte Zielposition nicht.
    property var fallbackPositions: ({})

    function onFallback(key) {
        const target = shell.widgetScreens[key]
        return !!target && !shell.screenNames.includes(target)
    }

    function widgetOnScreen(key) {
        const target = shell.widgetScreens[key]
        const screens = shell.screenNames
        if (target && screens.includes(target))
            return root.screenName === target
        const primary = shell.primaryScreen
        return root.screenName === (screens.includes(primary) ? primary : screens[0])
    }

    function widgetPosition(key, source, axis) {
        const fallback = onFallback(key) ? fallbackPositions[key] : undefined
        return fallback ? fallback[axis] : (axis === "x" ? source.posX : source.posY)
    }

    function setFallbackPosition(key, x, y) {
        fallbackPositions = Object.assign({}, fallbackPositions, { [key]: { x: x, y: y } })
    }

    function saveWidgetPosition(key, source, item) {
        const x = item.maxX > 8 ? (item.x - 8) / (item.maxX - 8) : 0
        const y = item.maxY > root.minY ? (item.y - root.minY) / (item.maxY - root.minY) : 0
        if (onFallback(key))
            setFallbackPosition(key, x, y)
        else
            source.setPos(x, y)
    }

    // ---- Widget auf einen anderen Monitor ziehen ----------------------------------------------
    // Beim Ziehen am Griff bekommt diese Fläche die Maus auch außerhalb ihres Monitors (Wayland).
    // Liegt der Zeiger über einem anderen Monitor, zeigt der dort einen Umriss; beim Loslassen
    // wandert das Widget an genau diese Stelle (Position bleibt wie gewohnt gespeichert).
    function crossTarget(item, handle, mouse) {
        const p = handle.mapToItem(root, mouse.x, mouse.y)
        if (p.x >= 0 && p.y >= 0 && p.x < root.width && p.y < root.height)
            return null
        const here = shell.screenGeometry(root.screenName)
        if (here.width === undefined)
            return null
        const gx = here.x + p.x, gy = here.y + p.y
        const name = shell.screenAt(gx, gy)
        if (!name || name === root.screenName)
            return null
        const g = shell.screenGeometry(name)
        const grab = handle.mapToItem(item, mouse.x, mouse.y)
        const maxX = Math.max(8, g.width - item.width - 8)
        const maxY = Math.max(root.minY, g.height - root.barSpace - item.height - 8)
        const x = Math.max(8, Math.min(maxX, gx - g.x - grab.x))
        const y = Math.max(root.minY, Math.min(maxY, gy - g.y - grab.y))
        return { screen: name, x: x, y: y, nx: maxX > 8 ? (x - 8) / (maxX - 8) : 0,
                 ny: maxY > root.minY ? (y - root.minY) / (maxY - root.minY) : 0 }
    }

    function crossDragMove(key, item, handle, mouse) {
        const t = crossTarget(item, handle, mouse)
        item.opacity = t ? 0.35 : 1
        if (t)
            shell.setWidgetGhost({ key: key, screen: t.screen, x: t.x, y: t.y, w: item.width, h: item.height })
        else if (shell.widgetGhost.key === key)
            shell.setWidgetGhost({})
    }

    // true = Widget ist auf einen anderen Monitor gewandert
    function crossDragDrop(key, item, handle, mouse, setPos) {
        const t = crossTarget(item, handle, mouse)
        item.opacity = 1
        shell.setWidgetGhost({})
        if (!t)
            return false
        setPos(t.nx, t.ny)
        const err = shell.setWidgetScreen(key, t.screen)
        if (err) {
            console.warn(err)
            return false
        }
        const positions = Object.assign({}, root.fallbackPositions)
        delete positions[key]
        root.fallbackPositions = positions
        return true
    }

    function crossDragCancel(key, item) {
        item.opacity = 1
        if (shell.widgetGhost.key === key)
            shell.setWidgetGhost({})
    }

    // Umriss des Widgets, das gerade von einem anderen Monitor hierher gezogen wird
    Rectangle {
        z: 50
        readonly property var g: shell.widgetGhost
        visible: g.screen === root.screenName
        x: g.x || 0
        y: g.y || 0
        width: g.w || 0
        height: g.h || 0
        radius: g.icon ? 10 : 22
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
        border.color: Theme.accent
        border.width: 2
    }

    // Ziehen: Schreibtisch-Symbol → Ablage, oder Ablage-Eintrag heraus (= entfernen)
    property string dragPath: ""
    property bool dragIsDir: false
    property string dragTint: ""
    property string dragExt: ""
    property string dragShelfKey: ""
    property var dragShelfItem: null
    property string dragUris: ""        // text/uri-list für andere Programme (Dateien, Brave …)
    property int pendingRow: -1          // Klick auf Ausgewähltes: erst beim Loslassen nur dieses wählen

    // Ziehen einer Datei beenden – auch wenn das Betriebssystem kein „fertig“ meldet
    function endFileDrag() {
        dragPath = ""
        dragUris = ""
    }

    // ---- Symbole auf dem Schreibtisch verschieben (ohne System-Ziehen, damit es immer klappt) ----
    property string movePath: ""          // gerade verschobenes Symbol
    property var moveCell: null           // Zielplatz [Spalte, Zeile] (Vorschau)
    property string moveFolder: ""        // Ordner unter dem Mauszeiger
    property bool moveShelf: false        // über der Ablage

    function cellBlocked(c, r) { return !!icons.blocked[c + ":" + r] }
    function nearestFree(c, r) {
        if (!cellBlocked(c, r)) return [c, r]
        let best = null, bestD = 1e9
        for (let cc = 0; cc < icons.cols; ++cc)
            for (let rr = 0; rr < icons.rows; ++rr) {
                if (cellBlocked(cc, rr)) continue
                const d = (cc - c) * (cc - c) * 1.2 + (rr - r) * (rr - r)
                if (d < bestD) { bestD = d; best = [cc, rr] }
            }
        return best || [c, r]
    }
    function folderAt(px, py) {
        for (let i = 0; i < icons.count; ++i) {
            const it = icons.itemAtIndex(i)
            if (!it || !it.visible || !it.isDir || it.path === movePath) continue
            const q = it.mapToItem(root, 0, 0)
            if (px >= q.x + 6 && px < q.x + it.width - 6 && py >= q.y + 6 && py < q.y + it.height - 6)
                return it.path
        }
        return ""
    }
    function overShelf(px, py) {
        return shelfBox.visible && px > shelfBox.x - 12 && px < shelfBox.x + shelfBox.width + 12
               && py > shelfBox.y - 12 && py < shelfBox.y + shelfBox.height + 12
    }
    function updateMove(px, py) {
        ghost.x = px - ghost.width / 2
        ghost.y = py - ghost.height / 2
        moveShelf = overShelf(px, py)
        moveFolder = moveShelf ? "" : folderAt(px, py)
        moveCell = (moveShelf || moveFolder !== "") ? null : nearestFree.apply(null, icons.cellAt(px, py))
    }
    // ---- Symbol auf einen anderen Monitor ziehen (wie bei den Widgets) ------------------------
    // Liegt der Zeiger über dem Schreibtisch eines anderen Monitors, zeigt der dort einen Umriss
    // im Raster; beim Loslassen landet das Symbol (samt Auswahl) genau in dieser Zelle.
    // Der Platz wird wie gewohnt gespeichert (desktopIconCells).
    property var crossIcon: null          // { screen, col, row } oder null

    function iconCrossTarget(px, py) {
        const here = shell.screenGeometry(root.screenName)
        if (here.width === undefined)
            return null
        const gx = here.x + px, gy = here.y + py
        const name = shell.screenAt(gx, gy)
        if (!name || name === root.screenName)
            return null
        const g = shell.screenGeometry(name)
        const lx = gx - g.x, ly = gy - g.y
        if (tasks.windowAt(name, lx, ly))
            return null                   // über einem Fenster: an das Programm übergeben
        // gleiches Raster wie „icons“ auf jedem Monitor
        const left = icons.x, top = root.topSpace + 12
        const cols = Math.max(1, Math.floor((g.width - 24) / icons.cellWidth))
        const rows = Math.max(1, Math.floor((g.height - root.barSpace - root.topSpace - 24) / icons.cellHeight))
        const col = Math.max(0, Math.min(cols - 1, Math.floor((lx - left) / icons.cellWidth)))
        const row = Math.max(0, Math.min(rows - 1, Math.floor((ly - top) / icons.cellHeight)))
        return { screen: name, col: col, row: row,
                 x: left + col * icons.cellWidth, y: top + row * icons.cellHeight }
    }

    function crossIconMove(t) {
        crossIcon = t
        moveCell = null
        moveFolder = ""
        moveShelf = false
        shell.setWidgetGhost({ key: "icon", icon: true, screen: t.screen, x: t.x, y: t.y,
                               w: icons.cellWidth, h: icons.cellHeight })
    }

    function clearCrossIcon() {
        crossIcon = null
        if (shell.widgetGhost.key === "icon")
            shell.setWidgetGhost({})
    }

    function finishMove() {
        const path = movePath
        if (crossIcon) {
            desktop.placeDragged(path, crossIcon.screen, crossIcon.col, crossIcon.row)
        } else if (moveShelf) {
            const sel = desktop.selectedPaths()
            ;(sel.includes(path) ? sel : [path]).forEach(p => shelf.addPath(p))
        } else if (moveFolder !== "") {
            const sel = desktop.selectedPaths()
            desktop.dropUrls((sel.includes(path) ? sel : [path]).map(p => "file://" + p), moveFolder, "auto")
        } else if (moveCell) {
            desktop.pinCells(root.screenName, icons.slots)    // die anderen bleiben, wo sie sind
            desktop.placeDragged(path, root.screenName, moveCell[0], moveCell[1])
        }
        cancelMove()
    }
    function cancelMove() {
        clearCrossIcon()
        movePath = ""
        moveCell = null
        moveFolder = ""
        moveShelf = false
    }

    // Strg = kopieren, Umschalt = verschieben, sonst gleiches Laufwerk → verschieben
    function dropMode(drop) {
        if ((drop.modifiers & Qt.ControlModifier) || drop.proposedAction === Qt.CopyAction) return "copy"
        if (drop.modifiers & Qt.ShiftModifier) return "move"
        return "auto"
    }

    // Hintergrund (Farbe, Bild, bewegte Erde) als eine Ebene – Widgets im Fluid-Stil
    // zeigen diese Ebene weichgezeichnet hinter sich (Milchglas).
    Item {
        id: wallLayerItem
        anchors.fill: parent
        Rectangle {
            anchors.fill: parent
            color: Theme.ground
        }

        Image {
            anchors.fill: parent
            source: wallpaperUrl
            // Beim bewegten Hintergrund liegt dieselbe Szene in Ebenen darüber
            visible: !(wallAnim.on && wallGround.status === Image.Ready)
            fillMode: Image.PreserveAspectCrop
            sourceSize.width: width
            sourceSize.height: height
            asynchronous: true
            smooth: true
            cache: true
        }

        // Bewegter Hintergrund „Welle“ (in der Akzentfarbe): Lichtbänder wogen, Lichtpunkte funkeln.
        // Sehr ruhig (eine Runde = 24 s) und nur, solange man den Schreibtisch auch sieht.
        Item {
            id: wallAnim
            objectName: "wallAnim"
            readonly property var d: (typeof wallpaperAnim !== "undefined" && wallpaperAnim) ? wallpaperAnim : ({})
            readonly property bool on: !!d.folder
            readonly property real s: Math.max(root.width / 3840, root.height / 2160)
            readonly property bool covered: {
                tasks.revision
                return tasks.largestWindowArea(root.screenName) > root.width * root.height * 0.85
            }
            readonly property bool running: on && root.visible && !covered
            property real phase: 0
            visible: on
            x: (root.width - width) / 2
            y: (root.height - height) / 2
            width: 3840 * s
            height: 2160 * s

            readonly property bool scene: !!d.layers
            NumberAnimation on phase {
                from: 0; to: 1
                duration: wallAnim.d.duration || 24000
                loops: Animation.Infinite
                running: wallAnim.running
            }

            Image {
                id: wallGround
                anchors.fill: parent
                source: wallAnim.on ? wallAnim.d.folder + (wallAnim.d.grund || "grund.svg") : ""
                z: -2
                sourceSize: Qt.size(width, height)
                asynchronous: true
            }
            // Wolken: zweite Lage mit verschobenen Schleiern, langsam überblendet
            Image {
                anchors.fill: parent
                visible: !wallAnim.scene
                source: wallAnim.on && !wallAnim.scene ? wallAnim.d.folder + "wolken.svg" : ""
                sourceSize: Qt.size(width, height)
                asynchronous: true
                opacity: 0.5 - 0.5 * Math.cos(2 * Math.PI * wallAnim.phase)
            }
            Repeater {
                model: wallAnim.on ? wallAnim.d.stars : []
                delegate: Rectangle {
                    required property var modelData
                    x: modelData.x * wallAnim.s - width / 2
                    y: modelData.y * wallAnim.s - height / 2
                    width: Math.max(1.5, modelData.r * 2 * wallAnim.s)
                    height: width
                    radius: width / 2
                    color: wallAnim.d.starColor || "#dce6ff"
                    opacity: modelData.o * (0.55 + 0.45 * Math.sin(2 * Math.PI * (wallAnim.phase * 6 * modelData.s + modelData.p)))
                }
            }
            // Rakete samt Spur schwebt in Flugrichtung vor und zurück
            Image {
                id: wallRocket
                anchors.fill: parent
                visible: !wallAnim.scene
                source: wallAnim.on && !wallAnim.scene ? wallAnim.d.folder + "rakete.svg" : ""
                sourceSize: Qt.size(width, height)
                asynchronous: true
                readonly property real heading: ((wallAnim.d.rocket ? wallAnim.d.rocket.angle : 90) - 90) * Math.PI / 180
                readonly property real bob: 18 * wallAnim.s * Math.sin(2 * Math.PI * wallAnim.phase * 2)
                transform: Translate { x: wallRocket.bob * Math.cos(wallRocket.heading); y: wallRocket.bob * Math.sin(wallRocket.heading) }
            }
            // Bewegte Szenen (Umlaufbahn, Nordlicht, Mondbasis): Ebenen aus ebenen.json, je nach Art bewegt.
            // grund liegt schon oben (wallGround); Sterne funkeln darüber, die Ebenen darüber.
            Repeater {
                model: wallAnim.scene ? wallAnim.d.layers : []
                delegate: Item {
                    id: lay
                    required property var modelData
                    required property int index
                    readonly property var ly: modelData
                    readonly property real sc: wallAnim.s
                    readonly property real t: 2 * Math.PI * (wallAnim.phase * (ly.speed || 1) + (ly.ph || 0))
                    readonly property bool sprite: ly.kind === "orbit" || ly.kind === "line"
                    // Umlaufbahn: Ort und Flugrichtung auf der gekippten Ellipse
                    readonly property real tilt: (ly.tilt || 0) * Math.PI / 180
                    readonly property real ox: (ly.rx || 0) * Math.cos(t)
                    readonly property real oy: (ly.ry || 0) * Math.sin(t)
                    readonly property real behind: Math.sin(t) < 0 ? 1 : 0       // obere Hälfte = hinter der Erde
                    readonly property real px: ly.kind === "orbit" ? (ly.cx + ox * Math.cos(tilt) - oy * Math.sin(tilt))
                                             : ly.kind === "line" ? (ly.x0 + (ly.x1 - ly.x0) * ((wallAnim.phase * (ly.speed || 1) + (ly.ph || 0)) % 1)) : 0
                    readonly property real py: ly.kind === "orbit" ? (ly.cy + ox * Math.sin(tilt) + oy * Math.cos(tilt))
                                             : ly.kind === "line" ? (ly.y0 + (ly.y1 - ly.y0) * ((wallAnim.phase * (ly.speed || 1) + (ly.ph || 0)) % 1)) : 0
                    readonly property real heading: ly.kind === "orbit"
                        ? Math.atan2(-(ly.rx || 0) * Math.sin(t) * Math.sin(tilt) + (ly.ry || 0) * Math.cos(t) * Math.cos(tilt),
                                     -(ly.rx || 0) * Math.sin(t) * Math.cos(tilt) - (ly.ry || 0) * Math.cos(t) * Math.sin(tilt)) * 180 / Math.PI
                        : (ly.angle || 0)
                    // Eigene Ebenenhöhe (z) aus ebenen.json, sonst: Planet/Verdecker 20, Monde hinten 10, vorne darüber
                    z: ly.kind === "orbit" ? (behind > 0 ? 10 : 30 + index)
                     : ly.z !== undefined ? ly.z
                     : ly.kind === "occluder" || ly.kind === "planet" ? 20 : 30 + index
                    anchors.fill: parent
                    visible: ly.kind !== "static" && (ly.kind !== "occluder" || occ.behindNow)
                    QtObject {
                        id: occ
                        // Planet vor dem Raumschiff nur zeigen, wenn das Schiff gerade hinter der Erde ist
                        readonly property bool behindNow: Math.sin(lay.t) < 0
                    }
                    opacity: ly.kind === "fade" ? 0.5 - 0.5 * Math.cos(t)
                           : ly.kind === "sway" || ly.kind === "waves" ? (ly.min || 0.4) + ((ly.max || 1) - (ly.min || 0.4)) * (0.5 + 0.5 * Math.sin(t))
                           : ly.kind === "blink" ? 0.35 + 0.65 * Math.max(0, Math.sin(t))
                           : ly.kind === "orbit" ? (behind > 0 ? 0.85 : 1)
                           : 1
                    // Art „waves“ (Welle): Lichtbänder live als Kurven, die wie bei einer Konsole sanft wogen.
                    // Je Streifen eine Fläche zwischen oberer und unterer Kurve; die Ränder blenden über
                    // einen Farbverlauf aus. 25 Bilder pro Sekunde reichen für die ruhige Bewegung.
                    Item {
                        id: waveBox
                        readonly property bool active: lay.ly.kind === "waves"
                        visible: active
                        anchors.fill: parent
                        readonly property real dur: wallAnim.d.duration || 24000
                        readonly property int frame: active ? Math.floor(wallAnim.phase * dur / 40) : 0
                        readonly property real tt: 2 * Math.PI * frame * 40 / dur
                        readonly property color col: lay.ly.color || "#bcd4ff"
                        readonly property int n: lay.ly.points || 72
                        function curve(r, o, a, p, T, out, back) {
                            const W = 3840, sc = lay.sc, dir = lay.ly.dir || 1, k2 = lay.ly.k2 || 1
                            const amp = r.amp * (1 + (r.breath !== undefined ? r.breath : (lay.ly.breath || 0)) * Math.sin(T + r.p1))
                            for (let j = 0; j <= n; ++j) {
                                const i = back ? n - j : j
                                const x = -200 + (W + 400) * i / n
                                const y = r.y0 + o + amp * a * Math.sin(2 * Math.PI * r.wv * x / W + p + dir * T)
                                        + r.amp * 0.35 * Math.sin(2 * Math.PI * r.wv * 2.3 * x / W + 1.7 * p - dir * k2 * T)
                                out.push(Qt.point(x * sc, y * sc))
                            }
                        }
                        Repeater {
                            model: waveBox.active ? lay.ly.ribbons : []
                            delegate: Shape {
                                id: rib
                                required property var modelData
                                anchors.fill: parent
                                opacity: modelData.op
                                preferredRendererType: Shape.CurveRenderer
                                readonly property var pts: {
                                    const out = []
                                    waveBox.curve(modelData, modelData.o1, modelData.a1, modelData.p1, waveBox.tt, out, false)
                                    waveBox.curve(modelData, modelData.o2, modelData.a2, modelData.p2, waveBox.tt, out, true)
                                    return out
                                }
                                // Farben je Band (Aurora: Eisblau → Blau → Flieder), sonst die Farbe der Ebene
                                readonly property color c0: modelData.c ? modelData.c[0] : waveBox.col
                                readonly property color c1: modelData.c ? modelData.c[1] : waveBox.col
                                readonly property color c2: modelData.c ? modelData.c[2] : waveBox.col
                                readonly property real edge: modelData.c ? 0.06 : 0.12
                                ShapePath {
                                    strokeWidth: -1
                                    strokeColor: "transparent"
                                    fillGradient: LinearGradient {
                                        x1: -200 * lay.sc; y1: 0; x2: 4040 * lay.sc; y2: 0
                                        GradientStop { position: 0; color: Qt.rgba(rib.c0.r, rib.c0.g, rib.c0.b, 0) }
                                        GradientStop { position: rib.edge; color: rib.c0 }
                                        GradientStop { position: 0.5; color: rib.c1 }
                                        GradientStop { position: 1 - rib.edge; color: rib.c2 }
                                        GradientStop { position: 1; color: Qt.rgba(rib.c2.r, rib.c2.g, rib.c2.b, 0) }
                                    }
                                    PathPolyline { path: rib.pts }
                                }
                            }
                        }
                    }
                    // Art „planet“ (Jolly Jupiter): Kugel im Shader, die abgewickelte Textur dreht sich.
                    // Läuft der Shader nicht, steht das fertige Planetenbild (still) an derselben Stelle.
                    Item {
                        id: planetBox
                        readonly property bool active: lay.ly.kind === "planet"
                        visible: active
                        readonly property real rim: lay.ly.rand || 1.25
                        width: active ? 2 * lay.ly.r * rim * lay.sc : 0
                        height: width
                        x: active ? lay.ly.cx * lay.sc - width / 2 : 0
                        y: active ? lay.ly.cy * lay.sc - height / 2 : 0
                        Image {
                            id: planetTex
                            visible: false
                            source: planetBox.active ? wallAnim.d.folder + lay.ly.file : ""
                            asynchronous: true
                            smooth: true
                        }
                        ShaderEffect {
                            id: planetFx
                            anchors.fill: parent
                            visible: planetBox.active && planetTex.status === Image.Ready && status !== ShaderEffect.Error
                            readonly property var tex: planetTex
                            readonly property real spin: ((wallAnim.phase * (lay.ly.speed || 1) + (lay.ly.ph || 0)) % 1 + 1) % 1
                            readonly property real tilt: (lay.ly.tilt || 0) * Math.PI / 180
                            readonly property real rim: planetBox.rim
                            readonly property real px: Math.max(1, lay.ly.r * lay.sc)
                            readonly property vector4d light: lay.ly.light ? Qt.vector4d(lay.ly.light[0], lay.ly.light[1], lay.ly.light[2], 0)
                                                                            : Qt.vector4d(-0.62, -0.5, 0.62, 0)
                            fragmentShader: planetBox.active ? Qt.resolvedUrl("../Creative/shaders/jupiter.frag.qsb") : ""
                        }
                        Image {
                            anchors.fill: parent
                            visible: planetBox.active && !planetFx.visible
                            source: planetBox.active && lay.ly.still ? wallAnim.d.folder + lay.ly.still : ""
                            sourceSize: Qt.size(width, height)
                            asynchronous: true
                        }
                    }
                    Image {
                        visible: !lay.sprite && lay.ly.kind !== "waves" && lay.ly.kind !== "planet"
                        anchors.fill: parent
                        source: wallAnim.scene && !lay.sprite && lay.ly.kind !== "static" && lay.ly.kind !== "waves" && lay.ly.kind !== "planet" ? wallAnim.d.folder + lay.ly.file : ""
                        sourceSize: Qt.size(width, height)
                        asynchronous: true
                        transform: Translate {
                            x: lay.ly.kind === "sway" ? (lay.ly.amp || 0) * lay.sc * Math.sin(lay.t * 0.5)
                             : lay.ly.kind === "bob" ? (lay.ly.amp || 0) * lay.sc * Math.sin(lay.t) * Math.cos(((lay.ly.angle || 0) - 90) * Math.PI / 180) : 0
                            y: lay.ly.kind === "bob" ? (lay.ly.amp || 0) * lay.sc * Math.sin(lay.t) * Math.sin(((lay.ly.angle || 0) - 90) * Math.PI / 180) : 0
                        }
                    }
                    Image {
                        visible: lay.sprite
                        readonly property real k: (lay.ly.scale || 1) * (lay.ly.kind === "orbit" && lay.behind > 0 ? 0.82 : 1)
                        width: (lay.ly.w || 100) * lay.sc * k
                        height: (lay.ly.h || 50) * lay.sc * k
                        x: lay.px * lay.sc - width / 2
                        y: lay.py * lay.sc - height / 2
                        // nach links fliegend: spiegeln statt auf den Kopf drehen
                        // turn: false (Monde): nicht in Flugrichtung drehen, das Licht bleibt oben links
                        readonly property bool turns: lay.ly.turn !== false
                        readonly property bool goesLeft: turns && Math.abs(lay.heading) > 90
                        mirror: goesLeft
                        rotation: !turns ? 0 : goesLeft ? lay.heading - (lay.heading > 0 ? 180 : -180) : lay.heading
                        source: wallAnim.scene && lay.sprite ? wallAnim.d.folder + lay.ly.file : ""
                        sourceSize: Qt.size((lay.ly.w || 100) * 2, (lay.ly.h || 50) * 2)
                        smooth: true
                        asynchronous: true
                    }
                }
            }
        }

        // Lebendiger Hintergrund: ganz leichte Farbschicht nach Tageszeit und Wetter (jahreszeit.py).
        // Nur über dem bewegten Hintergrund, nicht über eigenen Fotos. Übergänge dauern eine Minute.
        Item {
            id: livingLayer
            anchors.fill: parent
            visible: wallAnim.on && jahreszeit.livingWallpaper
            readonly property var m: jahreszeit.mood
            Rectangle {
                anchors.fill: parent
                opacity: parent.m.staerke || 0
                Behavior on opacity { NumberAnimation { duration: 60000; easing.type: Easing.InOutSine } }
                gradient: Gradient {
                    GradientStop { position: 0; color: livingLayer.m.oben || "#ffffff"; Behavior on color { ColorAnimation { duration: 60000 } } }
                    GradientStop { position: 1; color: livingLayer.m.unten || "#ffffff"; Behavior on color { ColorAnimation { duration: 60000 } } }
                }
            }
            Rectangle {
                anchors.fill: parent
                color: parent.m.wetter || "#ffffff"
                opacity: parent.m.wetterStaerke || 0
                Behavior on color { ColorAnimation { duration: 60000 } }
                Behavior on opacity { NumberAnimation { duration: 60000; easing.type: Easing.InOutSine } }
            }
        }
    }

    // „Let it snow“ (Dezember/Januar, Knopf in der Taskleiste): Flocken über dem Hintergrund, hinter
    // Symbolen und Widgets; die Schneedecke liegt direkt auf der Oberkante der Taskleiste.
    Schneefall {
        anchors.fill: parent
        visible: jahreszeit.snowing || jahreszeit.snowLevel > 0
        snowing: jahreszeit.snowing
        level: jahreszeit.snowLevel
        paused: !root.visible || wallAnim.covered
        groundY: root.height - 52
        scaleFactor: Math.max(1, Math.min(2, root.height / 1080))
    }

    // Klick auf den freien Desktop: Menüs schließen, Auswahl aufheben, Rechtsklick-Menü
    MouseArea {
        id: backgroundMouse
        property point origin
        property bool selecting: false
        anchors.fill: parent
        onPressed: (mouse) => {
            root.endFileDrag()
            if (mouse.button !== Qt.LeftButton) return
            marquee.width = 0
            marquee.height = 0
            origin = Qt.point(mouse.x, mouse.y)
        }
        onPositionChanged: (mouse) => {
            if (!(mouse.buttons & Qt.LeftButton)) return
            if (!selecting && Math.abs(mouse.x - origin.x) + Math.abs(mouse.y - origin.y) < 6) return
            if (!selecting) {
                root.takeKeyboard()
                shell.closePopups()
                selecting = true
            }
            marquee.x = Math.min(origin.x, mouse.x)
            marquee.y = Math.min(origin.y, mouse.y)
            marquee.width = Math.abs(mouse.x - origin.x)
            marquee.height = Math.abs(mouse.y - origin.y)
            const rows = []
            for (let i = 0; i < icons.count; ++i) {
                const item = icons.itemAtIndex(i)
                if (!item) continue
                const p = item.mapToItem(root, 3, 3)
                if (p.x < marquee.x + marquee.width && p.x + item.width - 6 > marquee.x
                        && p.y < marquee.y + marquee.height && p.y + item.height - 6 > marquee.y)
                    rows.push(icons.model.sourceRow(i))
            }
            desktop.selectRows(rows)
        }
        onReleased: (mouse) => {
            if (mouse.button === Qt.LeftButton) selecting = false
        }
        onCanceled: selecting = false
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: (mouse) => {
            if (marquee.width > 0 || marquee.height > 0) {
                marquee.width = 0
                marquee.height = 0
                if (mouse.button === Qt.LeftButton) return
            }
            root.takeKeyboard()
            shell.closePopups()
            if (mouse.button === Qt.RightButton) {
                if (desktop.selectedCount > 0) itemMenu.openAt(mouse.x, mouse.y)
                else bgMenu.openAt(mouse.x, mouse.y)
            } else {
                desktop.clearSelection()
            }
        }
        // Doppelklick auf den freien Schreibtisch: alle Fenster minimieren (nochmal: zurückholen)
        onDoubleClicked: (mouse) => { if (mouse.button === Qt.LeftButton) tasks.showDesktop() }
    }

    // Ablegen auf dem Schreibtisch: eigene Symbole wandern auf diesen Monitor,
    // Dateien aus anderen Programmen (z. B. „Dateien“) landen im Ordner „Schreibtisch“.
    DropArea {
        id: desktopDrop
        anchors.fill: parent
        onEntered: (drag) => { drag.accepted = drag.formats.includes(root.iconDragFormat) || drag.hasUrls }
        onDropped: (drop) => {
            if (drop.formats.includes(root.iconDragFormat)) {
                const c = icons.cellAt(drop.x, drop.y)
                desktop.placeDragged(drop.getDataAsString(root.iconDragFormat), root.screenName, c[0], c[1])
                drop.accept(Qt.MoveAction)
                root.endFileDrag()
            } else if (drop.hasUrls) {
                desktop.dropUrls(drop.urls, "", root.dropMode(drop))
                drop.accept(Qt.CopyAction)   // wir erledigen das selbst – die Quelle löscht nichts
            }
        }
    }

    Rectangle {
        id: marquee
        z: 4
        visible: backgroundMouse.selecting
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.2)
        border.color: Theme.accent
    }

    // Kopfzeile der Widgets im Aurora-Design: Pastell-Kachel mit Symbol, Titel, darunter ein Hinweis
    component WidgetHead: RowLayout {
        id: head
        property string icon: ""
        property string title: ""
        property string subtitle: ""
        property color c1: "#d6e4ff"
        property color c2: "#e6d9ff"
        spacing: 10
        Rectangle {
            Layout.preferredWidth: 32
            Layout.preferredHeight: 32
            radius: 10
            gradient: Gradient {
                GradientStop { position: 0; color: head.c1 }
                GradientStop { position: 1; color: head.c2 }
            }
            border.color: Qt.rgba(1, 1, 1, 0.9)
            SvgIcon { anchors.centerIn: parent; name: head.icon; size: 17 }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            Text {
                Layout.fillWidth: true
                text: head.title
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                font.bold: true
                elide: Text.ElideRight
            }
            Text {
                visible: head.subtitle.length > 0
                Layout.fillWidth: true
                text: head.subtitle
                textFormat: Text.PlainText
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                elide: Text.ElideRight
            }
        }
    }

    component WidgetGrip: Item {
        property bool highlighted: false
        implicitWidth: dots.implicitWidth
        implicitHeight: dots.implicitHeight
        opacity: highlighted ? 0.8 : 0.35
        Grid {
            id: dots
            columns: 2
            spacing: 3
            Repeater { model: 6; Rectangle { width: 3; height: 3; radius: 1.5; color: Theme.text } }
        }
    }

    DesktopFeed {
        id: feedRss
        source: rssWidget
        widgetKey: "rss"
        title: I18n.tr("RSS-Nachrichten")
        hint: I18n.tr("Eine Feed-Adresse pro Zeile")
        defaultY: 230
    }


    component DesktopFeed: Rectangle {
        id: widget
        required property var source
        required property string widgetKey
        required property string title
        required property string hint
        required property int defaultY
        property bool isWeather: false
        readonly property real maxX: Math.max(8, root.width - width - 8)
        readonly property real maxY: Math.max(root.minY, root.height - root.barSpace - height - 8)
        function homeX() {
            const pos = root.widgetPosition(widgetKey, source, "x")
            return pos < 0 ? maxX : 8 + pos * (maxX - 8)
        }
        function homeY() {
            const pos = root.widgetPosition(widgetKey, source, "y")
            return pos < 0 ? Math.max(root.minY, Math.min(defaultY, maxY)) : root.minY + pos * (maxY - root.minY)
        }
        function restorePosition() {
            x = Qt.binding(() => widget.homeX())
            y = Qt.binding(() => widget.homeY())
        }
        x: homeX()
        y: homeY()
        width: 320
        height: content.implicitHeight + 24
        visible: root.widgetOnScreen(widgetKey) && source.enabled
        radius: 22
        color: "transparent"
        GlassBackdrop { target: widget }

        WidgetGrip {
            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter
            highlighted: handle.containsMouse || handle.pressed
            MouseArea {
                id: handle
                anchors.fill: parent
                anchors.margins: -7
                hoverEnabled: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                drag.target: widget
                drag.minimumX: 8
                drag.minimumY: root.minY
                drag.maximumX: widget.maxX
                drag.maximumY: widget.maxY
                onPositionChanged: (mouse) => { if (pressed) root.crossDragMove(widget.widgetKey, widget, handle, mouse) }
                onReleased: (mouse) => {
                    const moved = root.crossDragDrop(widget.widgetKey, widget, handle, mouse,
                                                     (x, y) => widget.source.setPos(x, y))
                    if (!moved && drag.active) root.saveWidgetPosition(widget.widgetKey, widget.source, widget)
                    widget.restorePosition()
                }
                onCanceled: { root.crossDragCancel(widget.widgetKey, widget); widget.restorePosition() }
            }
        }

        Column {
            id: content
            x: 30
            y: 12
            width: parent.width - x - 12
            spacing: 5
            RowLayout {
                width: parent.width
                spacing: 6
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "rss"
                    title: widget.title
                    c1: "#ffe1d2"
                    c2: "#ffd6e6"
                }
                CButton {
                    text: I18n.tr("Einstellen")
                    onClicked: widgetEditor.edit(widget.source, widget.title, widget.hint, widget.isWeather)
                }
                IconButton {
                    icon: "refresh"
                    label: I18n.tr("Aktualisieren")
                    iconSize: 18
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 36
                    onClicked: widget.source.refresh()
                }
            }
            Text {
                width: parent.width
                visible: text.length > 0
                text: widget.source.message || (widget.source.value ? "" : widget.hint)
                textFormat: Text.PlainText
                color: Theme.textMuted
                wrapMode: Text.Wrap
            }
            Repeater {
                model: widget.source.rows
                delegate: Text {
                    required property var modelData
                    width: content.width
                    text: modelData.title
                    textFormat: Text.PlainText
                    // schwarz wie normaler Text; beim Überfahren unterstrichen
                    color: Theme.text
                    font.underline: rssMaus.containsMouse
                    elide: Text.ElideRight
                    MouseArea {
                        id: rssMaus
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: !!parent.modelData.url
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: Qt.openUrlExternally(parent.modelData.url)
                    }
                }
            }
        }
    }

    component ExtraWidget: Rectangle {
        id: extra
        required property string key
        required property real posX
        required property real posY
        required property real defaultX
        required property real defaultY
        required property Component body
        readonly property real maxX: Math.max(8, root.width - width - 8)
        readonly property real maxY: Math.max(root.minY, root.height - root.barSpace - height - 8)
        function homeX() {
            const pos = root.widgetPosition(key, extra, "x")
            return pos < 0 ? Math.min(defaultX, maxX) : 8 + pos * (maxX - 8)
        }
        function homeY() {
            const pos = root.widgetPosition(key, extra, "y")
            return pos < 0 ? Math.max(root.minY, Math.min(defaultY, maxY)) : root.minY + pos * (maxY - root.minY)
        }
        // Höhe aus dem Inhalt (für Widgets, die mitwachsen)
        readonly property real bodyHeight: bodyLoader.item ? bodyLoader.item.implicitHeight : 0
        function setPos(x, y) {
            if (key === "weather") weatherWidget.setPos(x, y)
            else if (key === "kalender") calendarWidget.setPos(x, y)
            else if (key === "boerse") stocksWidget.setPos(x, y)
            else if (key === "kino") kinoWidget.setPos(x, y)
            else if (key === "ki") kiHelper.setPos(x, y)
            else if (key === "uebersetzer") uebersetzer.setPos(x, y)
            else if (key === "entwickler") devStats.setPos(x, y)
            else widgetExtras.setPosition(key, x, y)
        }
        function restorePosition() {
            x = Qt.binding(() => extra.homeX())
            y = Qt.binding(() => extra.homeY())
        }
        x: homeX()
        y: homeY()
        radius: 22
        color: "transparent"
        GlassBackdrop { target: extra }
        Loader {
            id: bodyLoader
            anchors.fill: parent
            anchors.leftMargin: 30
            anchors.rightMargin: 12
            anchors.topMargin: 10
            anchors.bottomMargin: 10
            active: extra.visible
            sourceComponent: extra.body
        }
        WidgetGrip {
            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter
            highlighted: extraGrip.containsMouse || extraGrip.pressed
            MouseArea {
                id: extraGrip
                anchors.fill: parent
                anchors.margins: -7
                hoverEnabled: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                drag.target: extra
                drag.minimumX: 8
                drag.minimumY: root.minY
                drag.maximumX: extra.maxX
                drag.maximumY: extra.maxY
                onPositionChanged: (mouse) => { if (pressed) root.crossDragMove(extra.key, extra, extraGrip, mouse) }
                onReleased: (mouse) => {
                    const moved = root.crossDragDrop(extra.key, extra, extraGrip, mouse, (x, y) => extra.setPos(x, y))
                    if (!moved && drag.active)
                        root.saveWidgetPosition(extra.key, extra, extra)
                    extra.restorePosition()
                }
                onCanceled: { root.crossDragCancel(extra.key, extra); extra.restorePosition() }
            }
        }
    }

    ExtraWidget {
        id: extraClock
        key: "clock"
        visible: root.widgetOnScreen("clock") && widgetExtras.clockEnabled
        posX: widgetExtras.clockX
        posY: widgetExtras.clockY
        defaultX: Math.max(8, root.width - 570)
        defaultY: 24
        width: 190
        height: 168
        body: Canvas {
            id: face
            Accessible.name: I18n.tr("Analoge Uhr")
            Timer { interval: 1000; running: true; repeat: true; onTriggered: face.requestPaint() }
            onPaint: {
                const ctx = getContext("2d")
                const time = new Date()
                const r = Math.min(width, height) / 2 - 5
                ctx.reset()
                ctx.translate(width / 2, height / 2)
                ctx.beginPath()
                ctx.arc(0, 0, r, 0, Math.PI * 2)
                ctx.fillStyle = Theme.ground.toString()
                ctx.fill()
                ctx.strokeStyle = Theme.track.toString()
                ctx.lineWidth = 1
                ctx.stroke()
                function hand(turn, inner, outer, color, thickness) {
                    const angle = turn * Math.PI * 2 - Math.PI / 2
                    ctx.beginPath()
                    ctx.moveTo(Math.cos(angle) * inner, Math.sin(angle) * inner)
                    ctx.lineTo(Math.cos(angle) * outer, Math.sin(angle) * outer)
                    ctx.strokeStyle = color
                    ctx.lineWidth = thickness
                    ctx.stroke()
                }
                for (let i = 0; i < 60; i++)
                    hand(i / 60, r - (i % 5 === 0 ? 9 : 5), r - 3,
                         i % 5 === 0 ? Theme.text.toString() : Theme.track.toString(), 1)
                hand((time.getHours() + time.getMinutes() / 60) / 12, 0, r * 0.48, Theme.text.toString(), 4)
                hand((time.getMinutes() + time.getSeconds() / 60) / 60, 0, r * 0.72, Theme.text.toString(), 3)
                hand(time.getSeconds() / 60, -8, r * 0.79, Theme.accent.toString(), 1.5)
                ctx.beginPath()
                ctx.arc(0, 0, 3, 0, 2 * Math.PI)
                ctx.fillStyle = Theme.accent.toString()
                ctx.fill()
            }
        }
    }

    ExtraWidget {
        id: extraTwitch
        key: "twitch"
        visible: root.widgetOnScreen("twitch") && widgetExtras.twitchEnabled
        posX: widgetExtras.twitchX
        posY: widgetExtras.twitchY
        defaultX: Math.max(8, root.width - 665)
        defaultY: 230
        width: 295
        height: 78 + 31 * widgetExtras.twitchRows.length
        // Wer live ist, steht oben (sonst Reihenfolge wie eingetragen)
        readonly property var sortiert: {
            const rows = (widgetExtras.twitchRows || []).slice()
            const live = rows.filter(r => r.status === "live")
            return live.concat(rows.filter(r => r.status !== "live"))
        }
        body: Column {
            spacing: 4
            RowLayout {
                width: parent.width
                WidgetHead { Layout.fillWidth: true; icon: "twitch"; title: I18n.tr("Twitch-Favoriten"); c1: "#e5dbff"; c2: "#d9c8ff" }
                IconButton {
                    icon: "refresh"; iconSize: 16; width: 28; height: 28
                    label: I18n.tr("Twitch-Status aktualisieren")
                    enabled: !widgetExtras.busy
                    onClicked: widgetExtras.refresh()
                }
            }
            Text {
                visible: widgetExtras.twitchRows.length === 0
                text: widgetExtras.busy ? I18n.tr("Status wird geprüft …") : I18n.tr("Kanäle in Widgets hinzufügen.")
                color: Theme.textMuted
                width: parent.width
                elide: Text.ElideRight
            }
            Repeater {
                model: extraTwitch.sortiert
                delegate: Rectangle {
                    id: streamRow
                    required property var modelData
                    width: parent.width
                    height: 27
                    radius: 8
                    color: live && rowMaus.containsMouse ? Qt.rgba(79 / 255, 91 / 255, 227 / 255, 0.08) : "transparent"
                    readonly property bool live: modelData.status === "live"
                    function openChannel() {
                        if (live) Qt.openUrlExternally("https://www.twitch.tv/" + modelData.name)
                    }
                    Text {
                        anchors.left: parent.left
                        anchors.leftMargin: 6
                        anchors.right: badge.left
                        anchors.rightMargin: 8
                        anchors.verticalCenter: parent.verticalCenter
                        text: streamRow.modelData.name
                        textFormat: Text.PlainText
                        color: streamRow.live ? Theme.text : Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.weight: streamRow.live ? Font.DemiBold : Font.Normal
                        elide: Text.ElideRight
                    }
                    Rectangle {               // Live: kleines Kennzeichen, sonst grauer Text
                        id: badge
                        anchors.right: parent.right
                        anchors.rightMargin: 4
                        anchors.verticalCenter: parent.verticalCenter
                        width: badgeText.implicitWidth + (streamRow.live ? 16 : 0)
                        height: 19
                        radius: 10
                        color: streamRow.live ? Qt.rgba(31 / 255, 158 / 255, 127 / 255, 0.14) : "transparent"
                        Text {
                            id: badgeText
                            anchors.centerIn: parent
                            text: streamRow.live ? "● LIVE" : streamRow.modelData.status === "offline" ? I18n.tr("Offline") : I18n.tr("Unbekannt")
                            color: streamRow.live ? "#1f9e7f" : Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.bold: streamRow.live
                        }
                    }
                    MouseArea {
                        id: rowMaus
                        hoverEnabled: true
                        anchors.fill: parent
                        enabled: streamRow.live
                        cursorShape: Qt.PointingHandCursor
                        onClicked: streamRow.openChannel()
                    }
                    Accessible.role: Accessible.Link
                    Accessible.name: modelData.name + " – " + badgeText.text
                    Accessible.onPressAction: streamRow.openChannel()
                }
            }
        }
    }

    // Entwickler (nur für den Besitzer von Gibeon OS, „gibeon-entwickler an“): Besuche der GitHub-Seite,
    // wie oft das System und die AppImages geladen wurden, offene Fehlermeldungen von Nutzern
    ExtraWidget {
        id: extraDev
        key: "entwickler"
        visible: root.widgetOnScreen("entwickler") && devStats.enabled
        posX: devStats.posX
        posY: devStats.posY
        defaultX: Math.max(8, root.width - 1000)
        defaultY: 24
        width: 360
        height: Math.max(120, bodyHeight + 22)
        body: Column {
            id: devBody
            spacing: 10
            RowLayout {
                width: parent.width
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "code"
                    title: I18n.tr("Gibeon OS – Entwickler")
                    subtitle: devStats.busy ? I18n.tr("Wird geladen …") : I18n.tr("Besuche, Downloads und Meldungen")
                    c1: "#d4e6ff"
                    c2: "#d9d2ff"
                }
                IconButton {
                    icon: "refresh"; iconSize: 16; width: 28; height: 28
                    label: I18n.tr("Zahlen aktualisieren")
                    enabled: !devStats.busy
                    onClicked: devStats.refresh()
                }
            }
            // Kennzahlen als Kacheln: große Zahl, kleine Beschriftung
            Flow {
                id: devTiles
                spacing: 8
                width: parent.width
                Repeater {
                    model: devStats.rows
                    delegate: Rectangle {
                        required property var modelData
                        // lange Werte („1.284 Besuche · 391 Personen“) bekommen die ganze Breite
                        width: String(modelData.value).length > 10 ? devTiles.width : (devTiles.width - devTiles.spacing) / 2
                        height: 54
                        radius: 12
                        color: Qt.rgba(1, 1, 1, 0.55)
                        border.color: Qt.rgba(1, 1, 1, 0.9)
                        Column {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 12
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Text {
                                width: parent.width
                                text: modelData.value
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 17
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                text: modelData.label
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
            // Jetzt online: PCs, die in den letzten 15 Minuten „PC läuft“ gemeldet haben (mit Zustimmung)
            Rectangle {
                visible: devStats.regionsSetup && devStats.onlineNow >= 0
                width: parent.width
                height: 84
                radius: 12
                color: Qt.rgba(1, 1, 1, 0.55)
                border.color: Qt.rgba(1, 1, 1, 0.9)
                Row {
                    x: 12; y: 10
                    spacing: 8
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 10; height: 10; radius: 5
                        color: devStats.onlineNow > 0 ? Theme.ok : Theme.track
                        SequentialAnimation on opacity {
                            running: devStats.onlineNow > 0 && devStats.visible !== false
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.35; duration: 1200; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 1; duration: 1200; easing.type: Easing.InOutSine }
                        }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: devStats.onlineNow
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 24; font.bold: true
                    }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        Text { text: I18n.tr("Jetzt online"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                        Text { text: devStats.onlineLands || I18n.tr("gerade kein Gibeon-PC an"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    }
                }
                // Verlauf der letzten 24 Stunden (je 15 Minuten ein Balken)
                Row {
                    id: onlineBars
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.leftMargin: 12; anchors.rightMargin: 12; anchors.bottomMargin: 8
                    height: 22
                    spacing: 1
                    readonly property real maxN: Math.max(1, ...devStats.onlineHistory)
                    readonly property real barW: Math.max(1, (width - (devStats.onlineHistory.length - 1)) / Math.max(1, devStats.onlineHistory.length))
                    Repeater {
                        model: devStats.onlineHistory
                        delegate: Rectangle {
                            required property var modelData
                            anchors.bottom: parent.bottom
                            width: onlineBars.barW
                            height: Math.max(1, onlineBars.height * modelData / onlineBars.maxN)
                            radius: 1
                            color: modelData > 0 ? Qt.rgba(0.36, 0.40, 0.94, 0.55) : Qt.rgba(0.36, 0.40, 0.94, 0.12)
                        }
                    }
                }
                Text {
                    anchors.right: parent.right; anchors.rightMargin: 12; y: 12
                    text: I18n.tr("24 Std.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 10
                }
            }
            // Regionen: woher die Nutzer kommen (nur gemeldet mit Zustimmung, nur das Land)
            Column {
                visible: devStats.regionsSetup
                width: parent.width
                spacing: 4
                RowLayout {
                    width: parent.width
                    Text { Layout.fillWidth: true; text: I18n.tr("Regionen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                    Text { text: I18n.tr("Installiert · aktiv ") + devStats.regionsMonth + I18n.tr(" · online"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                }
                Text {
                    visible: devStats.regions.length === 0
                    text: devStats.busy ? I18n.tr("Wird geladen …") : I18n.tr("Noch keine Meldungen")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
                Repeater {
                    model: devStats.regionsSetup ? devStats.regions : []
                    delegate: Item {
                        required property var modelData
                        readonly property real maxInst: Math.max(1, ...devStats.regions.map(r => r.inst || 0))
                        width: devBody.width
                        height: 22
                        Rectangle {       // Balken: Anteil an den Installationen
                            anchors.verticalCenter: parent.verticalCenter
                            height: 18
                            radius: 6
                            width: Math.max(6, parent.width * (modelData.inst || 0) / parent.maxInst)
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: Qt.rgba(0.31, 0.36, 0.89, 0.16) }
                                GradientStop { position: 1; color: Qt.rgba(0.61, 0.36, 0.94, 0.10) }
                            }
                        }
                        Text {
                            x: 8
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 90
                            text: modelData.land
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                        Text {
                            anchors.right: parent.right
                            anchors.rightMargin: 4
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.inst + " · " + modelData.aktiv + " · " + (modelData.online || 0)
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.bold: true
                        }
                    }
                }
            }
            Column {
                width: parent.width
                spacing: 4
                RowLayout {
                    width: parent.width
                    Text {
                        Layout.fillWidth: true
                        text: I18n.tr("Fehlermeldungen (") + devStats.reports.length + I18n.tr(" offen)")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.bold: true
                    }
                    Text {
                        text: I18n.tr("Alle ansehen")
                        color: Theme.accent
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: devStats.openReports() }
                    }
                }
                Text {
                    visible: devStats.reports.length === 0
                    text: devStats.busy ? I18n.tr("Wird geladen …") : I18n.tr("Keine offenen Meldungen")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
                Repeater {
                    model: devStats.reports.slice(0, 8)
                    delegate: Rectangle {
                        required property var modelData
                        width: devBody.width
                        height: 26
                        radius: 8
                        color: repMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.6) : "transparent"
                        Rectangle {        // Quelle als kleines Etikett
                            id: tag
                            anchors.right: parent.right
                            anchors.rightMargin: 4
                            anchors.verticalCenter: parent.verticalCenter
                            width: tagText.implicitWidth + 12
                            height: 18
                            radius: 9
                            color: Qt.rgba(0.31, 0.36, 0.89, 0.10)
                            Text { id: tagText; anchors.centerIn: parent; text: modelData.quelle; color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 10 }
                        }
                        Text {
                            anchors.left: parent.left
                            anchors.leftMargin: 6
                            anchors.right: tag.left
                            anchors.rightMargin: 6
                            anchors.verticalCenter: parent.verticalCenter
                            text: "#" + modelData.number + "  " + modelData.title
                            textFormat: Text.PlainText
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                        MouseArea {
                            id: repMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: Qt.openUrlExternally(parent.modelData.url)
                        }
                    }
                }
            }
            Text {
                visible: devStats.message.length > 0
                width: parent.width
                text: devStats.message
                textFormat: Text.PlainText
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                wrapMode: Text.Wrap
            }
        }
    }

    // ---- Aurora-Widgets: Wetter mit Regenradar, Kalender, Börse --------------------------------
    readonly property var wochentage: [I18n.tr("So"), I18n.tr("Mo"), I18n.tr("Di"), I18n.tr("Mi"), I18n.tr("Do"), I18n.tr("Fr"), I18n.tr("Sa")]
    readonly property var monate: [I18n.tr("Januar"), I18n.tr("Februar"), I18n.tr("März"), I18n.tr("April"), I18n.tr("Mai"), I18n.tr("Juni"),
                                    I18n.tr("Juli"), I18n.tr("August"), I18n.tr("September"), I18n.tr("Oktober"), I18n.tr("November"), I18n.tr("Dezember")]
    function isoDay(text) {               // "2026-12-24" oder "2026-12-24T18:00" → Date (lokal)
        const p = text.split(/[-T:]/).map(Number)
        return new Date(p[0], p[1] - 1, p[2], p[3] || 0, p[4] || 0)
    }
    function zahl(v, stellen) {           // 1234.5 → „1.234,50“
        return Number(v).toLocaleString(Qt.locale(), "f", stellen)
    }

    // Wetter: aktuelle Lage, Regenradar der letzten zwei Stunden, fünf Tage Vorhersage
    ExtraWidget {
        id: feedWeather
        key: "weather"
        readonly property var w: weatherWidget.data || ({})
        visible: root.widgetOnScreen("weather") && weatherWidget.enabled
        posX: weatherWidget.posX
        posY: weatherWidget.posY
        defaultX: Math.max(8, root.width - 440)
        defaultY: 430
        width: 360
        height: Math.max(120, bodyHeight + 22)
        body: Column {
            id: wBody
            spacing: 10
            RowLayout {
                width: parent.width
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "cloud"
                    title: I18n.tr("Wetter")
                    subtitle: feedWeather.w.place || weatherWidget.message || I18n.tr("Ort oder Postleitzahl")
                    c1: "#d2ecff"
                    c2: "#dcd7ff"
                }
                IconButton {
                    icon: "settings"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Ort einstellen")
                    onClicked: widgetEditor.edit(weatherWidget, I18n.tr("Wetter"), I18n.tr("Ort oder Postleitzahl"), true)
                }
                IconButton {
                    icon: "refresh"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Aktualisieren")
                    onClicked: { weatherWidget.refresh(); radar.refresh() }
                }
            }
            // Jetzt
            RowLayout {
                visible: feedWeather.w.temp !== undefined
                width: parent.width
                spacing: 12
                WetterSymbol { code: feedWeather.w.code || 0; day: feedWeather.w.isDay !== false; size: 58 }
                Text {
                    text: (feedWeather.w.temp !== undefined ? feedWeather.w.temp : "–") + "°"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 42
                    font.weight: Font.Light
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text { Layout.fillWidth: true; text: feedWeather.w.text || ""; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true; elide: Text.ElideRight }
                    Text {
                        Layout.fillWidth: true
                        text: I18n.tr("Gefühlt %1°").arg(feedWeather.w.feels) + "  ·  " + I18n.tr("Wind %1 km/h").arg(feedWeather.w.wind)
                              + (feedWeather.w.humidity !== undefined && feedWeather.w.humidity !== null ? "  ·  " + feedWeather.w.humidity + " %" : "")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }
                }
            }
            Text {
                visible: feedWeather.w.temp === undefined
                width: parent.width
                text: weatherWidget.value ? (weatherWidget.message || I18n.tr("Wird geladen …"))
                                          : I18n.tr("Über das Zahnrad deinen Ort eintragen – dann erscheinen Wetter und Regenradar.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            // Regenradar: Karte + die letzten Radarbilder als Schleife
            Rectangle {
                id: radarBox
                visible: radar.mapUrl.length > 0
                width: parent.width
                height: Math.round(width * 340 / 560)
                color: Theme.raised
                clip: true
                property int frame: 0
                Timer {
                    interval: radarBox.frame === radar.frames.length - 1 ? 1600 : 650
                    running: radarBox.visible && radar.frames.length > 1 && feedWeather.visible
                    repeat: true
                    onTriggered: radarBox.frame = (radarBox.frame + 1) % radar.frames.length
                }
                Image { anchors.fill: parent; source: radar.mapUrl; fillMode: Image.PreserveAspectCrop; asynchronous: true; cache: false }
                Repeater {
                    model: radar.frames
                    delegate: Image {
                        required property int index
                        required property string modelData
                        anchors.fill: parent
                        source: modelData
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        cache: false
                        opacity: index === radarBox.frame ? 0.85 : 0
                        Behavior on opacity { NumberAnimation { duration: 250 } }
                    }
                }
                Rectangle {       // der Ort
                    anchors.centerIn: parent
                    width: 12; height: 12; radius: 6
                    color: Theme.accent
                    border.color: "white"
                    border.width: 2
                }
                Rectangle {
                    x: 8; y: parent.height - height - 8
                    height: 20
                    width: radarTime.implicitWidth + 16
                    radius: 10
                    color: Qt.rgba(1, 1, 1, 0.8)
                    Text {
                        id: radarTime
                        anchors.centerIn: parent
                        text: radar.times.length ? radar.times[Math.min(radarBox.frame, radar.times.length - 1)] : ""
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        font.bold: true
                    }
                }
                Rectangle { anchors.fill: parent; color: "transparent"; border.color: Qt.rgba(1, 1, 1, 0.9); border.width: 1 }
                Text {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.margins: 6
                    text: radar.attribution
                    color: Qt.rgba(0.1, 0.12, 0.23, 0.55)
                    font.family: Theme.fontFamily
                    font.pixelSize: 9
                }
            }
            Text {
                visible: radar.message.length > 0
                width: parent.width
                text: radar.message
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                wrapMode: Text.Wrap
            }
            // Vorhersage
            Row {
                visible: (feedWeather.w.days || []).length > 0
                width: parent.width
                Repeater {
                    model: feedWeather.w.days || []
                    delegate: Column {
                        required property var modelData
                        required property int index
                        width: wBody.width / Math.max(1, (feedWeather.w.days || []).length)
                        spacing: 3
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: index === 0 ? I18n.tr("Heute") : root.wochentage[root.isoDay(modelData.date).getDay()]
                            color: index === 0 ? Theme.text : Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.bold: index === 0
                        }
                        WetterSymbol { anchors.horizontalCenter: parent.horizontalCenter; code: modelData.code; size: 26 }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: modelData.max + "° <font color=\"" + Theme.textMuted + "\">" + modelData.min + "°</font>"
                            textFormat: Text.StyledText
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                    }
                }
            }
            Text {
                text: I18n.tr("Wetterdaten: Open-Meteo")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 10
            }
        }
    }

    // Kalender: Monat mit heute, Punkte an Tagen mit Terminen, darunter die nächsten Termine (iCal)
    ExtraWidget {
        id: extraKalender
        key: "kalender"
        readonly property var events: (calendarWidget.data || ({})).events || []
        property date heute: new Date()
        Timer { interval: 60000; running: extraKalender.visible; repeat: true; onTriggered: extraKalender.heute = new Date() }
        visible: root.widgetOnScreen("kalender") && calendarWidget.enabled
        posX: calendarWidget.posX
        posY: calendarWidget.posY
        defaultX: Math.max(8, root.width - 760)
        defaultY: 430
        width: 320
        height: Math.max(120, bodyHeight + 22)
        // Alle Termine (Gibeon + iCal, auch vergangene) – ein Tag lässt sich antippen
        readonly property var alle: typeof terminListe !== "undefined" ? terminListe.eintraege : events
        property var gewaehlt: null
        function tagKey(d) { return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2) }
        readonly property var kommend: alle.filter(e => e.start.slice(0, 10) >= tagKey(heute))
        readonly property var amTag: gewaehlt ? alle.filter(e => e.start.slice(0, 10) === tagKey(gewaehlt)) : []
        function hatTermin(d) {
            const k = tagKey(d)
            return alle.some(e => e.start.slice(0, 10) === k)
        }
        function uhrzeit(e) { return e.allDay ? I18n.tr("Ganztägig") : Qt.formatTime(root.isoDay(e.start), "HH:mm") }
        function wann(e) {
            const t = root.isoDay(e.start)
            const h = new Date(heute.getFullYear(), heute.getMonth(), heute.getDate())
            const tage = Math.round((new Date(t.getFullYear(), t.getMonth(), t.getDate()) - h) / 86400000)
            const tag = tage === 0 ? I18n.tr("Heute") : tage === 1 ? I18n.tr("Morgen")
                      : root.wochentage[t.getDay()] + " " + t.getDate() + "." + (t.getMonth() + 1) + "."
            return e.allDay ? tag : tag + ", " + Qt.formatTime(t, "HH:mm")
        }
        body: Column {
            id: kBody
            spacing: 10
            readonly property date erster: new Date(extraKalender.heute.getFullYear(), extraKalender.heute.getMonth(), 1)
            readonly property int versatz: (erster.getDay() + 6) % 7          // Montag zuerst
            readonly property int tage: new Date(extraKalender.heute.getFullYear(), extraKalender.heute.getMonth() + 1, 0).getDate()
            RowLayout {
                width: parent.width
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "calendar"
                    title: root.monate[extraKalender.heute.getMonth()] + " " + extraKalender.heute.getFullYear()
                    subtitle: root.wochentage[extraKalender.heute.getDay()] + ", " + extraKalender.heute.getDate() + ". " + root.monate[extraKalender.heute.getMonth()]
                    c1: "#ffdfe6"
                    c2: "#e8dcff"
                }
                IconButton {
                    icon: "settings"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Kalender einstellen")
                    onClicked: widgetEditor.edit(calendarWidget, I18n.tr("Kalender"), I18n.tr("iCal-Adressen, eine pro Zeile (z. B. Google-Kalender › Privatadresse im iCal-Format)"), false)
                }
            }
            Grid {
                columns: 7
                width: parent.width
                Repeater {
                    model: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
                    delegate: Text {
                        required property string modelData
                        width: kBody.width / 7
                        horizontalAlignment: Text.AlignHCenter
                        text: I18n.tr(modelData)
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 10
                        font.bold: true
                    }
                }
                Repeater {
                    model: 42
                    delegate: Item {
                        required property int index
                        readonly property int tag: index - kBody.versatz + 1
                        readonly property bool gueltig: tag >= 1 && tag <= kBody.tage
                        readonly property bool istHeute: gueltig && tag === extraKalender.heute.getDate()
                        readonly property date datum: new Date(extraKalender.heute.getFullYear(), extraKalender.heute.getMonth(), Math.max(1, tag))
                        readonly property bool gewaehlt: gueltig && extraKalender.gewaehlt !== null
                                                         && extraKalender.tagKey(extraKalender.gewaehlt) === extraKalender.tagKey(datum)
                        visible: index < Math.ceil((kBody.versatz + kBody.tage) / 7) * 7
                        width: kBody.width / 7
                        height: 30
                        Rectangle {          // gewählter Tag / Maus darüber
                            anchors.centerIn: parent
                            width: 28; height: 28; radius: 14
                            visible: parent.gueltig && (parent.gewaehlt || tagMaus.containsMouse)
                            color: parent.gewaehlt && !parent.istHeute ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18) : Theme.hover
                            border.width: parent.gewaehlt ? 2 : 0
                            border.color: Theme.accent
                        }
                        Rectangle {
                            anchors.centerIn: parent
                            width: 26; height: 26; radius: 13
                            visible: parent.istHeute
                            gradient: Gradient {
                                GradientStop { position: 0; color: "#5b67f0" }
                                GradientStop { position: 1; color: "#8b5cf6" }
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: parent.gueltig
                            text: parent.tag
                            color: parent.istHeute ? "white" : Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.bold: parent.istHeute
                        }
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            width: 4; height: 4; radius: 2
                            color: Theme.accent
                            visible: parent.gueltig && !parent.istHeute && extraKalender.hatTermin(parent.datum)
                        }
                        MouseArea {
                            id: tagMaus
                            anchors.fill: parent
                            enabled: parent.gueltig
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: extraKalender.gewaehlt = parent.gewaehlt ? null : parent.datum
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: gueltig ? tag + ". " + root.monate[extraKalender.heute.getMonth()] : ""
                    }
                }
            }
            Text {
                text: extraKalender.gewaehlt
                      ? I18n.tr("Termine am {tag}").replace("{tag}", root.wochentage[extraKalender.gewaehlt.getDay()] + ", "
                                + extraKalender.gewaehlt.getDate() + "." + (extraKalender.gewaehlt.getMonth() + 1) + ".")
                      : I18n.tr("Nächste Termine")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                visible: extraKalender.gewaehlt !== null && extraKalender.amTag.length === 0
                width: parent.width
                text: I18n.tr("Keine Termine an diesem Tag.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            Text {
                visible: extraKalender.gewaehlt === null && extraKalender.kommend.length === 0
                width: parent.width
                text: calendarWidget.value ? (calendarWidget.message || I18n.tr("Keine Termine in den nächsten Wochen"))
                                           : I18n.tr("Über das Zahnrad deinen Kalender verbinden (iCal-Adresse) – oder sag: „Gibeon, trag am Samstag um 14 Uhr Zahnarzt ein“.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            Repeater {
                model: extraKalender.gewaehlt ? extraKalender.amTag.slice(0, 6) : extraKalender.kommend.slice(0, 4)
                delegate: Row {
                    required property var modelData
                    required property int index
                    spacing: 10
                    width: kBody.width
                    Rectangle {
                        width: 4; height: 32; radius: 2
                        color: ["#5b67f0", "#ef8bb0", "#43b89c", "#f0a43a"][index % 4]
                    }
                    Column {
                        width: parent.width - 14
                        spacing: 1
                        Text { width: parent.width; text: modelData.title; textFormat: Text.PlainText; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true; elide: Text.ElideRight }
                        Text { text: extraKalender.gewaehlt ? extraKalender.uhrzeit(modelData) : extraKalender.wann(modelData); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    }
                }
            }
        }
    }

    // Börse: Kurse mit Tagesverlauf (Kürzel stellt man am Widget ein)
    ExtraWidget {
        id: extraBoerse
        key: "boerse"
        readonly property var quotes: (stocksWidget.data || ({})).quotes || []
        visible: root.widgetOnScreen("boerse") && stocksWidget.enabled
        posX: stocksWidget.posX
        posY: stocksWidget.posY
        defaultX: Math.max(8, root.width - 1100)
        defaultY: 430
        width: 330
        height: Math.max(120, bodyHeight + 22)
        Timer { interval: 5 * 60 * 1000; running: extraBoerse.visible; repeat: true; onTriggered: stocksWidget.refresh() }
        body: Column {
            id: bBody
            spacing: 8
            RowLayout {
                width: parent.width
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "chart"
                    title: I18n.tr("Börse")
                    subtitle: stocksWidget.busy ? I18n.tr("Wird geladen …") : I18n.tr("Verzögert · Yahoo Finance")
                    c1: "#d6f3e9"
                    c2: "#d6e4ff"
                }
                IconButton {
                    icon: "settings"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Börse einstellen")
                    onClicked: boerseFenster.oeffnen()
                }
                IconButton {
                    icon: "refresh"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Aktualisieren")
                    enabled: !stocksWidget.busy
                    onClicked: stocksWidget.refresh()
                }
            }
            Text {
                visible: extraBoerse.quotes.length === 0
                width: parent.width
                text: stocksWidget.message || I18n.tr("Wird geladen …")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            Repeater {
                model: extraBoerse.quotes
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool plus: modelData.change >= 0
                    readonly property color farbe: plus ? "#1f9e7f" : "#d23c45"
                    width: bBody.width
                    height: 48
                    radius: 12
                    color: Qt.rgba(1, 1, 1, 0.5)
                    border.color: Qt.rgba(1, 1, 1, 0.9)
                    Column {
                        x: 10
                        anchors.verticalCenter: parent.verticalCenter
                        width: 96
                        spacing: 1
                        Text { width: parent.width; text: modelData.symbol; textFormat: Text.PlainText; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight }
                        Text { width: parent.width; text: modelData.name; textFormat: Text.PlainText; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 10; elide: Text.ElideRight }
                    }
                    Canvas {            // Tagesverlauf
                        id: spark
                        x: 112
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 112 - 104
                        height: 28
                        property var pts: parent.modelData.points || []
                        property color farbe: parent.farbe
                        onPtsChanged: requestPaint()
                        onWidthChanged: requestPaint()
                        onPaint: {
                            const ctx = getContext("2d")
                            ctx.reset()
                            if (pts.length < 2) return
                            const lo = Math.min(...pts), hi = Math.max(...pts), span = (hi - lo) || 1
                            ctx.beginPath()
                            for (let i = 0; i < pts.length; i++) {
                                const x = i / (pts.length - 1) * width
                                const y = height - 2 - (pts[i] - lo) / span * (height - 4)
                                if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                            }
                            ctx.strokeStyle = farbe.toString()
                            ctx.lineWidth = 1.6
                            ctx.lineJoin = "round"
                            ctx.stroke()
                            ctx.lineTo(width, height); ctx.lineTo(0, height); ctx.closePath()
                            ctx.fillStyle = Qt.rgba(farbe.r, farbe.g, farbe.b, 0.12).toString()
                            ctx.fill()
                        }
                    }
                    Column {
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 1
                        Text {
                            anchors.right: parent.right
                            text: root.zahl(modelData.price, modelData.price >= 1000 ? 0 : 2) + (modelData.currency === "EUR" ? " €" : modelData.currency === "USD" ? " $" : "")
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: true
                        }
                        Text {
                            anchors.right: parent.right
                            text: (parent.parent.plus ? "▲ +" : "▼ ") + root.zahl(modelData.change, 2) + " %"
                            color: parent.parent.farbe
                            font.family: Theme.fontFamily
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }
                }
            }
        }
    }

    // Mini-Player: Karte wie jedes Widget (auch auf andere Monitore ziehbar). Das Video läuft in einem
    // eigenen kleinen Fenster (Chromium mit H.264), das KWin genau über die schwarze Fläche legt.
    ExtraWidget {
        id: extraMini
        key: "miniplayer"
        visible: root.widgetOnScreen("miniplayer") && widgetExtras.miniplayerEnabled
        posX: widgetExtras.miniplayerX
        posY: widgetExtras.miniplayerY
        defaultX: Math.max(8, root.width - 1100)
        defaultY: 140
        width: miniPlayerLink.breite + 42
        height: miniPlayerLink.hoehe + 64
        property bool versteckt: false
        function legen(zeigen) {
            if (!visible) return
            const g = shell.screenGeometry(root.screenName)
            if (g.width === undefined || !miniFlaeche) return
            const p = miniFlaeche.mapToItem(root, 0, 0)
            widgetExtras.placeMiniPlayer(g.x + p.x, g.y + p.y, miniPlayerLink.breite, miniPlayerLink.hoehe, zeigen)
        }
        property Item miniFlaeche: null
        // Beim Ziehen das Video kurz ausblenden, danach an die neue Stelle legen
        function bewegt() {
            if (!visible) return
            if (!versteckt) { versteckt = true; legen(false) }
            miniLegen.restart()
        }
        onXChanged: bewegt()
        onYChanged: bewegt()
        onVisibleChanged: if (visible) miniLegen.restart()
        Timer { id: miniLegen; interval: 300; onTriggered: { extraMini.versteckt = false; extraMini.legen(true) } }
        // Player-Fenster neu gestartet → hierher legen (mehrfach: KWin kennt es evtl. erst später)
        Connections {
            target: widgetExtras
            function onMiniPlayerBereit() { miniLegen.restart(); miniNochmal.restart() }
        }
        // Chat ein/aus oder anderer Kanal: Karte wird höher/niedriger, Fenster neu legen
        Connections {
            target: miniPlayerLink
            function onChanged() { miniLegen.restart(); miniNochmal.restart() }
        }
        Timer { id: miniNochmal; interval: 1500; onTriggered: extraMini.legen(true) }
        Connections {
            target: shell
            function onScreensChanged() { miniLegen.restart() }
        }
        body: Column {
            spacing: 8
            RowLayout {
                width: parent.width
                height: 36
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "player"
                    title: miniPlayerLink.titel || I18n.tr("Mini-Player")
                    subtitle: I18n.tr("YouTube und Twitch")
                    c1: "#ffd9e0"
                    c2: "#e7dcff"
                }
                IconButton {
                    visible: miniPlayerLink.chatMoeglich
                    icon: "chat"; iconSize: 15; width: 28; height: 28
                    active: miniPlayerLink.chatAn
                    label: miniPlayerLink.chatAn ? I18n.tr("Chat ausblenden") : I18n.tr("Chat einblenden")
                    onClicked: miniPlayerLink.chatUmschalten()
                }
                IconButton {
                    icon: "settings"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Link einfügen")
                    onClicked: widgetEditor.edit(miniPlayerLink, I18n.tr("Mini-Player"), I18n.tr("YouTube-Link oder Twitch-Kanal"), true)
                }
                IconButton {
                    icon: "close"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Mini-Player schließen")
                    onClicked: widgetExtras.disable("miniplayer")
                }
            }
            Item {                    // hier liegt das Video-Fenster (mit Chat darunter)
                id: flaeche
                width: miniPlayerLink.breite
                height: miniPlayerLink.hoehe
                Component.onCompleted: extraMini.miniFlaeche = flaeche
                Rectangle {
                    width: parent.width
                    height: miniPlayerLink.videoHoehe
                    radius: 12
                    color: "#0d0f1a"
                    Text {
                        anchors.centerIn: parent
                        width: parent.width - 40
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: I18n.tr("Video wird geladen …")
                        color: Qt.rgba(1, 1, 1, 0.5)
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
                Rectangle {
                    visible: miniPlayerLink.chatAn
                    y: miniPlayerLink.videoHoehe + 8
                    width: parent.width
                    height: parent.height - y
                    radius: 12
                    color: Theme.light ? "#ffffff" : "#18181b"
                    border.color: Theme.hairline
                    Text {
                        anchors.centerIn: parent
                        text: I18n.tr("Chat wird geladen …")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
            }
        }
    }

    // Kino: aktuell in deutschen Kinos mit Bewertung (TMDB); die Lupe öffnet die Filmsuche
    component FilmZeile: Rectangle {
        id: zeile
        property var film: ({})
        signal geklickt()
        height: 58
        radius: 12
        color: zeileMaus.containsMouse ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(1, 1, 1, 0.5)
        border.color: Qt.rgba(1, 1, 1, 0.9)
        Rectangle {               // Plakat (eckig), sonst ein Film-Symbol
            id: plakat
            x: 6
            anchors.verticalCenter: parent.verticalCenter
            width: 31; height: 46
            color: "#e8eaf3"
            Image {
                anchors.fill: parent
                source: zeile.film.bild || ""
                sourceSize.width: 62; sourceSize.height: 92
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                visible: status === Image.Ready
            }
            SvgIcon { anchors.centerIn: parent; name: "video"; size: 14; visible: !zeile.film.bild; opacity: 0.5 }
        }
        Column {
            anchors.left: plakat.right
            anchors.leftMargin: 10
            anchors.right: note.left
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Text { width: parent.width; text: zeile.film.titel || ""; textFormat: Text.PlainText; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight }
            Text {
                width: parent.width
                text: [zeile.film.jahr, zeile.film.original].filter(x => !!x).join("  ·  ")
                textFormat: Text.PlainText
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11; elide: Text.ElideRight
            }
        }
        Rectangle {               // Bewertung 0–10 (TMDB-Nutzer), Farbe wie bei Metacritic
            id: note
            readonly property real w: zeile.film.wertung || 0
            readonly property bool da: (zeile.film.stimmen || 0) > 0
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: 40; height: 30
            radius: 8
            color: !da ? "#c9ccd8" : w >= 7.5 ? "#21a366" : w >= 6 ? "#e0a400" : "#d64545"
            Text {
                anchors.centerIn: parent
                text: note.da ? root.zahl(note.w, 1) : "–"
                color: "#ffffff"
                font.family: Theme.fontFamily
                font.pixelSize: 14
                font.bold: true
            }
        }
        MouseArea {
            id: zeileMaus
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: zeile.geklickt()
        }
    }

    ExtraWidget {
        id: extraKino
        key: "kino"
        readonly property var filme: (kinoWidget.data || ({})).kino || []
        visible: root.widgetOnScreen("kino") && kinoWidget.enabled
        posX: kinoWidget.posX
        posY: kinoWidget.posY
        defaultX: Math.max(8, root.width - 1460)
        defaultY: 140
        width: 340
        height: Math.max(120, bodyHeight + 22)
        Timer { interval: 6 * 60 * 60 * 1000; running: extraKino.visible; repeat: true; onTriggered: kinoWidget.refresh() }
        body: Column {
            id: kBody
            spacing: 8
            RowLayout {
                width: parent.width
                WidgetHead {
                    Layout.fillWidth: true
                    icon: "video"
                    title: I18n.tr("Kino")
                    subtitle: kinoWidget.busy ? I18n.tr("Wird geladen …") : I18n.tr("Jetzt im Kino · TMDB")
                    c1: "#ffdfe6"
                    c2: "#e7dcff"
                }
                IconButton {
                    icon: "search"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Film suchen")
                    enabled: kinoWidget.value.length > 0
                    onClicked: kinoSuche.oeffnen()
                }
                IconButton {
                    icon: "settings"; iconSize: 15; width: 28; height: 28
                    label: I18n.tr("Kino einstellen")
                    onClicked: widgetEditor.edit(kinoWidget, I18n.tr("Kino"), I18n.tr("TMDB-API-Schlüssel – kostenlos auf themoviedb.org › Einstellungen › API"), true)
                }
            }
            Text {
                visible: extraKino.filme.length === 0
                width: parent.width
                text: !kinoWidget.value ? I18n.tr("Für Kinofilme und Bewertungen einmal einen kostenlosen TMDB-API-Schlüssel eintragen (Zahnrad).")
                                        : (kinoWidget.message || I18n.tr("Wird geladen …"))
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            Repeater {
                model: extraKino.filme.slice(0, 6)
                delegate: FilmZeile {
                    required property var modelData
                    width: kBody.width
                    film: modelData
                    onGeklickt: kinoWidget.oeffnen(modelData.link)
                }
            }
        }
    }

    // Filmsuche: ein normales Fenster (der Schreibtisch bekommt unter Wayland keine Tastatur)
    Window {
        id: kinoSuche
        transientParent: null
        visible: false
        flags: Qt.Dialog
        title: I18n.tr("Film suchen")
        width: 460
        height: 560
        minimumWidth: 360
        minimumHeight: 320
        color: Theme.ground

        function oeffnen() {
            show()
            raise()
            requestActivate()
            Qt.callLater(() => { suchFeld.forceActiveFocus(); suchFeld.selectAll() })
        }
        Shortcut { sequence: "Escape"; onActivated: kinoSuche.close() }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Rectangle {
                    Layout.preferredWidth: 32; Layout.preferredHeight: 32
                    radius: 10
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#ffdfe6" }
                        GradientStop { position: 1; color: "#e7dcff" }
                    }
                    SvgIcon { anchors.centerIn: parent; name: "video"; size: 17 }
                }
                Text { text: I18n.tr("Film suchen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
            }
            TextField {
                GibeonT.ContextMenu.menu: CTextMenu {}
                id: suchFeld
                Layout.fillWidth: true
                placeholderText: I18n.tr("Filmtitel eingeben und Enter drücken")
                color: Theme.text
                placeholderTextColor: Theme.textMuted
                selectByMouse: true
                font.family: Theme.fontFamily
                font.pixelSize: 14
                leftPadding: 12
                onAccepted: kinoWidget.suchen(text)
                background: Rectangle {
                    implicitHeight: 40
                    radius: 10
                    color: "#ffffff"
                    border.color: suchFeld.activeFocus ? Theme.accent : Theme.hairline
                    border.width: suchFeld.activeFocus ? 2 : 1
                }
            }
            Text {
                Layout.fillWidth: true
                visible: text.length > 0
                text: kinoWidget.sucheLaeuft ? I18n.tr("Wird gesucht …") : kinoWidget.sucheMeldung
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                wrapMode: Text.Wrap
            }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 6
                model: kinoWidget.suche
                delegate: FilmZeile {
                    required property var modelData
                    width: ListView.view.width
                    film: modelData
                    onGeklickt: kinoWidget.oeffnen(modelData.link)
                }
                ScrollBar.vertical: ScrollBar {}
            }
            Text {
                Layout.fillWidth: true
                text: I18n.tr("Bewertung der TMDB-Nutzer (0–10). Klick öffnet den Film auf themoviedb.org.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 11
                wrapMode: Text.Wrap
            }
        }
    }

    // Akku (nur bei Laptops): großer Ring mit Prozent, Laden/Entladen und Restzeit
    ExtraWidget {
        id: extraAkku
        key: "akku"
        visible: root.widgetOnScreen("akku") && widgetExtras.akkuEnabled && akku.present
        posX: widgetExtras.akkuX
        posY: widgetExtras.akkuY
        defaultX: Math.max(8, root.width - 790)
        defaultY: 24
        width: 250
        height: 120
        body: RowLayout {
            spacing: 14
            Accessible.role: Accessible.StaticText
            Accessible.name: I18n.tr("Akku ") + akku.percent + I18n.tr(" Prozent, ") + akku.statusText
            readonly property color levelColor: akku.low ? Theme.flame
                                                : (akku.charging || akku.full ? "#6fdcc0" : Theme.accent)
            Canvas {
                id: akkuRing
                Layout.preferredWidth: 92
                Layout.preferredHeight: 92
                property real level: akku.percent / 100
                property color fill: parent.levelColor
                onLevelChanged: requestPaint()
                onFillChanged: requestPaint()
                onPaint: {
                    const ctx = getContext("2d")
                    const r = Math.min(width, height) / 2 - 6
                    ctx.reset()
                    ctx.translate(width / 2, height / 2)
                    ctx.lineCap = "round"
                    ctx.lineWidth = 8
                    ctx.beginPath()
                    ctx.arc(0, 0, r, 0, Math.PI * 2)
                    ctx.strokeStyle = Theme.track.toString()
                    ctx.stroke()
                    if (level > 0) {
                        ctx.beginPath()
                        ctx.arc(0, 0, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * level)
                        ctx.strokeStyle = fill.toString()
                        ctx.stroke()
                    }
                }
                Text {
                    anchors.centerIn: parent
                    text: akku.percent + "%"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 22
                    font.bold: true
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                RowLayout {
                    spacing: 6
                    BatteryGlyph { level: akku.percent; charging: akku.charging; low: akku.low; Layout.preferredWidth: 26; Layout.preferredHeight: 13 }
                    Text {
                        text: I18n.tr("Akku")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        font.bold: true
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: akku.statusText
                    color: akku.low ? Theme.flame : Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }
        }
    }

    // Notizen: direkt auf dem Schreibtisch tippen, wird von selbst gespeichert
    ExtraWidget {
        id: extraNotes
        key: "notes"
        visible: root.widgetOnScreen("notes") && widgetExtras.notesEnabled
        posX: widgetExtras.notesX
        posY: widgetExtras.notesY
        defaultX: Math.max(8, root.width - 990)
        defaultY: 24
        width: 300
        height: 280
        body: ColumnLayout {
            id: notesBody
            spacing: 6
            property string error: ""
            function store() {
                saveTimer.stop()
                notesBody.error = widgetExtras.saveNotes(notesArea.text)
            }
            Component.onDestruction: if (saveTimer.running) store()
            Timer { id: saveTimer; interval: 700; onTriggered: notesBody.store() }
            Connections {
                target: widgetExtras
                // anderswo geändert (zweiter Monitor, Neustart): nur übernehmen, wenn hier niemand tippt
                function onChanged() {
                    if (!notesArea.activeFocus && !saveTimer.running && notesArea.text !== widgetExtras.notesText)
                        notesArea.text = widgetExtras.notesText
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: I18n.tr("Notizen"); color: Theme.text; font.bold: true }
                Text {
                    text: notesBody.error ? notesBody.error
                        : saveTimer.running ? I18n.tr("Speichert …") : I18n.tr("Gespeichert")
                    color: notesBody.error ? Theme.flame : Theme.textMuted
                    font.pixelSize: 11
                    elide: Text.ElideLeft
                    Layout.maximumWidth: 170
                }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                TextArea {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: notesArea
                    objectName: "notesArea"
                    text: widgetExtras.notesText
                    placeholderText: I18n.tr("Hier tippen – alles wird automatisch gespeichert.")
                    placeholderTextColor: Theme.textMuted
                    color: Theme.text
                    selectionColor: Theme.accent
                    selectByMouse: true
                    persistentSelection: true
                    wrapMode: TextEdit.Wrap
                    font.pixelSize: 14
                    Accessible.name: I18n.tr("Notizen")
                    background: Rectangle {
                        color: Theme.ground
                        radius: 12
                        border.color: notesArea.activeFocus ? Theme.accent : Theme.hairline
                    }
                    onPressed: {
                        // Der Hintergrund bekommt die Tastatur nur auf Wunsch
                        if (root.Window.window && !root.Window.window.active) root.Window.window.requestActivate()
                        notesArea.forceActiveFocus()
                    }
                    onTextChanged: {
                        if (text.length > widgetExtras.notesMax) {
                            remove(widgetExtras.notesMax, text.length)
                            return
                        }
                        if (text !== widgetExtras.notesText) saveTimer.restart()
                    }
                    onActiveFocusChanged: if (!activeFocus && saveTimer.running) notesBody.store()
                    Keys.onEscapePressed: { notesBody.store(); root.takeKeyboard() }
                }
            }
        }
    }

    // KI-Helfer: lokales Open-Source-Sprachmodell – Fragen stellt man im eigenen Fenster
    KiChat { id: kiChat; ki: kiHelper }
    Connections {   // Startmenü: „AI fragen“ – Chat auf dem Monitor des Startmenüs, die Frage steht schon drin
        target: kiHelper
        function onChatRequested(screen, text) {
            if (screen === root.screenName || (screen === "" && root.screenName === shell.screenNames[0]))
                kiChat.openChat(text)
        }
    }

    ExtraWidget {
        id: extraKi
        key: "ki"
        visible: root.widgetOnScreen("ki") && kiHelper.enabled
        posX: kiHelper.posX
        posY: kiHelper.posY
        defaultX: Math.max(8, root.width - 700)
        defaultY: 420
        width: 330
        height: 178
        body: KiCard { onOpen: kiChat.openChat() }
    }

    // Börse einstellen: Katalog und Suche statt Kürzel tippen
    BoerseFenster { id: boerseFenster; w: stocksWidget }

    // Übersetzer: offline (CTranslate2 + Argos-Sprachpakete) – eingetippt wird im eigenen Fenster
    UebersetzerFenster { id: uebersetzerFenster; tl: uebersetzer }

    ExtraWidget {
        id: extraUebersetzer
        key: "uebersetzer"
        visible: root.widgetOnScreen("uebersetzer") && uebersetzer.enabled
        posX: uebersetzer.posX
        posY: uebersetzer.posY
        defaultX: Math.max(8, root.width - 700)
        defaultY: 620
        width: 330
        height: 178
        body: UebersetzerCard { onOpen: uebersetzerFenster.openTranslator() }
    }

    // Ein normales Fenster bekommt Tastaturfokus. Der Wayland-Hintergrund
    // selbst bleibt eine Layer-Shell-Fläche ohne Tastaturinteraktion.
    Window {
        id: widgetEditor
        transientParent: null
        visible: false
        flags: Qt.Dialog
        width: 440
        height: 250
        minimumWidth: 320
        minimumHeight: 230
        color: Theme.surface

        property var source
        property bool isWeather: false

        function edit(model, heading, hint, weather) {
            source = model
            title = heading + I18n.tr(" einstellen")
            isWeather = weather
            field.placeholderText = hint
            field.text = model.value
            error.text = ""
            show()
            requestActivate()
            field.forceActiveFocus()
        }

        function save() {
            error.text = source.saveInput(field.text)
            if (!error.text)
                close()
        }

        Shortcut { sequence: "Escape"; onActivated: widgetEditor.close() }
        Shortcut { sequence: "Ctrl+Return"; onActivated: widgetEditor.save() }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10

            Label {
                Layout.fillWidth: true
                text: widgetEditor.title
                color: Theme.text
                font.bold: true
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                TextArea {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: field
                    selectByMouse: true
                    color: Theme.text
                    placeholderTextColor: Theme.textMuted
                    wrapMode: TextEdit.WrapAnywhere
                    Accessible.name: placeholderText
                    Keys.onReturnPressed: (event) => {
                        if (widgetEditor.isWeather) widgetEditor.save()
                        else event.accepted = false
                    }
                    background: Rectangle {
                        color: Theme.ground
                        radius: 8
                        border.color: field.activeFocus ? Theme.accent : Theme.hairline
                    }
                }
            }

            Label {
                id: error
                Layout.fillWidth: true
                visible: text.length > 0
                color: Theme.flame
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }

            RowLayout {
                Layout.fillWidth: true
                CButton { text: I18n.tr("Einfügen"); enabled: field.canPaste; onClicked: { field.paste(); field.forceActiveFocus() } }
                Item { Layout.fillWidth: true }
                CButton { text: I18n.tr("Abbrechen"); onClicked: widgetEditor.close() }
                CButton { text: I18n.tr("Speichern"); primary: true; onClicked: widgetEditor.save() }
            }
        }
    }

    // Leistungsanzeige über dem Hintergrund und unter den Schreibtisch-Symbolen.
    Rectangle {
        id: statsBox
        visible: root.widgetOnScreen("stats") && desktopStats.enabled && desktopStats.tiles.length > 0
        readonly property real maxX: Math.max(8, root.width - width - 8)
        readonly property real maxY: Math.max(root.minY, root.height - root.barSpace - height - 8)
        x: homeX()
        y: homeY()
        function homeX() {
            const pos = root.widgetPosition("stats", desktopStats, "x")
            return pos < 0 ? Math.max(8, maxX - 10) : 8 + pos * (maxX - 8)
        }
        function homeY() {
            const pos = root.widgetPosition("stats", desktopStats, "y")
            return pos < 0 ? Math.max(root.minY, Math.min(16, maxY)) : root.minY + pos * (maxY - root.minY)
        }
        function restoreBindings() {
            x = Qt.binding(() => statsBox.homeX())
            y = Qt.binding(() => statsBox.homeY())
        }
        width: stats.implicitWidth + 42
        height: stats.implicitHeight + 24
        radius: 22
        color: "transparent"
        GlassBackdrop { target: statsBox }

        WidgetGrip {
            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter
            highlighted: statsMove.containsMouse || statsMove.pressed
            MouseArea {
                id: statsMove
                anchors.fill: parent
                anchors.margins: -7
                hoverEnabled: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                drag.target: statsBox
                drag.minimumX: 8
                drag.maximumX: statsBox.maxX
                drag.minimumY: root.minY
                drag.maximumY: statsBox.maxY
                onPositionChanged: (mouse) => { if (pressed) root.crossDragMove("stats", statsBox, statsMove, mouse) }
                onReleased: (mouse) => {
                    const moved = root.crossDragDrop("stats", statsBox, statsMove, mouse, (x, y) => desktopStats.setPos(x, y))
                    if (!moved && drag.active) root.saveWidgetPosition("stats", desktopStats, statsBox)
                    statsBox.restoreBindings()
                }
                onCanceled: { root.crossDragCancel("stats", statsBox); statsBox.restoreBindings() }
            }
        }

        Grid {
            id: stats
            x: 30
            y: 12
            columns: 2           // CPU | Arbeitsspeicher  –  Datenträger | Netzwerk  (–  GPU)
            spacing: 6
            Repeater {
                model: desktopStats.tiles
                delegate: PerfTile {
                    plain: true
                    width: 196
                    height: 58
                    graphWidth: 64
                    title: modelData.title
                    value: modelData.value
                    sub: modelData.sub
                    history: modelData.history
                    color: modelData.color
                    onClicked: desktopStats.openTaskManager()
                }
            }
        }
    }

    // ---- Schreibtisch-Symbole ------------------------------------------------------
    // Feste Plätze im Raster (wie bei Windows): Ein Symbol liegt dort, wo man es hingezogen hat.
    // Neue Dateien (z. B. Downloads) suchen sich den ersten freien Platz – nie unter einem Widget.
    Item {
        id: icons
        x: 12
        y: root.topSpace + 12
        width: parent.width - 24
        height: parent.height - root.barSpace - root.topSpace - 24
        readonly property int cellWidth: 104
        readonly property int cellHeight: 108
        readonly property int cols: Math.max(1, Math.floor(width / cellWidth))
        readonly property int rows: Math.max(1, Math.floor(height / cellHeight))
        property var model: desktop.screenModel(root.screenName, shell.screenNames, shell.primaryScreen)
        readonly property int count: iconRepeater.count
        function itemAtIndex(i) { return iconRepeater.itemAt(i) }
        property var slots: ({})          // Pfad → [Spalte, Zeile]
        property var blocked: ({})        // "Spalte:Zeile" unter Widgets

        // Alle Widgets auf diesem Monitor – ändert sich eins (Lage, Größe, an/aus), neu anordnen
        readonly property var widgetItems: [feedRss, feedWeather, extraKalender, extraBoerse, extraDev, extraClock, extraNotes, extraTwitch, extraKi, statsBox, shelfBox, helpBox]
        readonly property string widgetSig: widgetItems.map(w => w && w.visible
            ? [Math.round(w.x), Math.round(w.y), Math.round(w.width), Math.round(w.height)].join(",") : "-").join(";")
        onWidgetSigChanged: relayoutTimer.restart()
        onColsChanged: relayoutTimer.restart()
        onRowsChanged: relayoutTimer.restart()
        onCountChanged: relayoutTimer.restart()
        Connections {
            target: icons.model
            function onModelReset() { relayoutTimer.restart() }
            function onRowsInserted() { relayoutTimer.restart() }
            function onRowsRemoved() { relayoutTimer.restart() }
            function onLayoutChanged() { relayoutTimer.restart() }
        }
        Connections {
            target: desktop
            function onCellsChanged() { relayoutTimer.restart() }
        }
        Timer { id: relayoutTimer; interval: 60; onTriggered: icons.relayout() }
        Component.onCompleted: relayoutTimer.restart()

        // Zelle unter einem Punkt (Koordinaten von root)
        function cellAt(px, py) {
            return [Math.max(0, Math.min(cols - 1, Math.floor((px - x) / cellWidth))),
                    Math.max(0, Math.min(rows - 1, Math.floor((py - y) / cellHeight)))]
        }

        function relayout() {
            const taken = {}
            const key = (c, r) => c + ":" + r
            // Zellen unter Widgets sperren (mit etwas Abstand)
            for (const w of widgetItems) {
                if (!w || !w.visible) continue
                const left = w.x - x - 6, top = w.y - y - 6
                const right = left + w.width + 12, bottom = top + w.height + 12
                for (let c = 0; c < cols; ++c)
                    for (let r = 0; r < rows; ++r) {
                        const cx = c * cellWidth, cy = r * cellHeight
                        if (cx + cellWidth - 8 > left && cx + 8 < right && cy + cellHeight - 8 > top && cy + 8 < bottom)
                            taken[key(c, r)] = "widget"
                    }
            }
            const saved = (desktop.cells || {})[root.screenName] || {}
            const paths = []
            for (let i = 0; i < iconRepeater.count; ++i) {
                const it = iconRepeater.itemAt(i)
                if (it) paths.push(it.path)
            }
            const result = {}
            // 1. Symbole mit eigenem Platz (sofern frei)
            for (const p of paths) {
                const c = saved[p]
                if (c && c[0] < cols && c[1] < rows && !taken[key(c[0], c[1])]) {
                    result[p] = [c[0], c[1]]
                    taken[key(c[0], c[1])] = p
                }
            }
            // 2. Der Rest: erster freier Platz, von oben nach unten, dann nach rechts
            let col = 0, row = 0
            for (const p of paths) {
                if (result[p]) continue
                while (col < cols && taken[key(col, row)]) {
                    row += 1
                    if (row >= rows) { row = 0; col += 1 }
                }
                if (col >= cols) { result[p] = [cols - 1, rows - 1]; continue }   // Schreibtisch voll
                result[p] = [col, row]
                taken[key(col, row)] = p
            }
            slots = result
            const widgetCells = {}
            for (const k in taken) if (taken[k] === "widget") widgetCells[k] = true
            blocked = widgetCells
        }

        Repeater {
            id: iconRepeater
            model: icons.model
        delegate: Item {
            id: cell
            readonly property string path: model.path
            readonly property bool isDir: model.isDir
            readonly property var slot: icons.slots[model.path]
            property url dragImage: ""
            visible: !!slot
            x: slot ? slot[0] * icons.cellWidth : 0
            y: slot ? slot[1] * icons.cellHeight : 0
            Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            opacity: root.movePath === model.path ? 0.35 : 1
            width: icons.cellWidth
            height: icons.cellHeight

            Rectangle {
                anchors.fill: parent
                anchors.margins: 3
                radius: 10
                color: (folderDrop.containsDrag || (root.moveFolder !== "" && root.moveFolder === model.path)) ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.4)
                       : model.selected ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.28)
                                        : (m.containsMouse ? Theme.tint(0.1) : "transparent")
                border.color: (folderDrop.containsDrag || (root.moveFolder !== "" && root.moveFolder === model.path)) ? Theme.accent
                              : (model.selected ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.7) : "transparent")
            }
            // Auf einen Ordner ziehen: hinein verschieben (Strg: kopieren)
            DropArea {
                id: folderDrop
                anchors.fill: parent
                enabled: model.isDir
                onEntered: (drag) => { drag.accepted = drag.hasUrls && root.dragPath !== model.path }
                onDropped: (drop) => {
                    desktop.dropUrls(drop.urls, model.path, root.dropMode(drop))
                    drop.accept(Qt.CopyAction)
                }
            }
            FileIcon {
                id: cellIcon
                y: 12
                anchors.horizontalCenter: parent.horizontalCenter
                size: 46
                isDir: model.isDir
                tint: model.tint
                ext: model.ext
                path: model.path
                // Bild, das beim Ziehen am Mauszeiger hängt (das Betriebssystem zeichnet es)
                function prepareDragImage() {
                    if (cell.dragImage.toString() === "" && visible && width > 0)
                        grabToImage(r => cell.dragImage = r.url, Qt.size(46, 46))
                }
                Component.onCompleted: Qt.callLater(prepareDragImage)
            }
            // Beschriftung: auf jedem Hintergrund lesbar, ohne harten Rand –
            // „kasten“: leicht durchsichtiges, abgerundetes Kästchen; „schatten“: weicher Schatten
            readonly property bool labelBox: desktop.labelStyle !== "schatten"
            Rectangle {
                visible: cell.labelBox && cellLabel.visible
                x: (parent.width - width) / 2
                y: cellLabel.y - 2
                width: Math.min(parent.width - 8, cellLabel.contentWidth + 12)
                height: cellLabel.contentHeight + 4
                radius: 6
                color: Qt.rgba(0, 0, 0, 0.38)
            }
            // „schatten“: weiche dunkle Kopie hinter der Schrift (ohne Grafikeffekt – läuft überall)
            Repeater {
                model: cell.labelBox ? [] : [[0, 1, 0.55], [1, 1, 0.35], [-1, 1, 0.35], [0, 2, 0.3], [0, 0, 0.25]]
                delegate: Text {
                    required property var modelData
                    x: cellLabel.x + modelData[0]
                    y: cellLabel.y + modelData[1]
                    width: cellLabel.width
                    visible: cellLabel.visible
                    horizontalAlignment: Text.AlignHCenter
                    text: cellLabel.text
                    wrapMode: Text.WrapAnywhere
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    color: "black"
                    opacity: modelData[2]
                    font: cellLabel.font
                }
            }
            Text {
                id: cellLabel
                y: 64
                x: 8
                visible: root.renamePath !== model.path
                width: parent.width - 16
                horizontalAlignment: Text.AlignHCenter
                text: model.name
                wrapMode: Text.WrapAnywhere
                maximumLineCount: 2
                elide: Text.ElideRight
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            MouseArea {
                id: m
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                property point pressPos
                onPositionChanged: (mouse) => {
                    if (!(mouse.buttons & Qt.LeftButton) || root.dragPath !== "")
                        return
                    const p = cell.mapToItem(root, mouse.x, mouse.y)
                    if (root.movePath === "") {
                        if (Math.abs(mouse.x - pressPos.x) + Math.abs(mouse.y - pressPos.y) <= 8)
                            return
                        // Verschieben auf dem Schreibtisch beginnt
                        root.pendingRow = -1
                        root.movePath = model.path
                        root.dragIsDir = model.isDir
                        root.dragTint = model.tint
                        root.dragExt = model.ext
                        tasks.refreshWindows()
                    }
                    if (root.movePath !== model.path)
                        return
                    const outside = p.x < 0 || p.y < 0 || p.x > root.width || p.y > root.height
                    // Über dem Schreibtisch eines anderen Monitors: dort im Raster ablegen
                    const cross = outside ? root.iconCrossTarget(p.x, p.y) : null
                    if (cross) {
                        root.crossIconMove(cross)
                        return
                    }
                    root.clearCrossIcon()
                    // Über einem Fenster: an das Programm übergeben
                    // (System-Ziehen, z. B. in Discord, Brave oder „Dateien“)
                    if (outside || tasks.windowAt(root.screenName, p.x, p.y)) {
                        root.cancelMove()
                        root.dragUris = desktop.dragUris(model.path)
                        root.dragPath = model.path
                        ghost.Drag.imageSource = cell.dragImage
                        ghost.Drag.startDrag()
                        root.endFileDrag()
                        return
                    }
                    root.updateMove(p.x, p.y)
                }
                onCanceled: root.cancelMove()
                onEntered: cellIcon.prepareDragImage()
                onPressed: (mouse) => {
                    pressPos = Qt.point(mouse.x, mouse.y)
                    root.endFileDrag()
                    root.takeKeyboard()
                    shell.closePopups()
                    if (mouse.button === Qt.RightButton) {
                        desktop.selectKeep(icons.model.sourceRow(index))
                        const p = cell.mapToItem(root, mouse.x, mouse.y)
                        itemMenu.openAt(p.x, p.y)
                    } else if (model.selected && !(mouse.modifiers & Qt.ControlModifier) && desktop.selectedCount > 1) {
                        root.pendingRow = icons.model.sourceRow(index)   // Auswahl zum Ziehen behalten
                    } else {
                        root.pendingRow = -1
                        desktop.select(icons.model.sourceRow(index), (mouse.modifiers & Qt.ControlModifier) !== 0)
                    }
                }
                onReleased: (mouse) => {
                    if (mouse.button === Qt.LeftButton && root.movePath === model.path) {
                        root.finishMove()
                        root.pendingRow = -1
                        return
                    }
                    if (mouse.button === Qt.LeftButton && root.pendingRow === icons.model.sourceRow(index) && root.dragPath === "")
                        desktop.select(root.pendingRow, false)
                    root.pendingRow = -1
                }
                onDoubleClicked: (mouse) => { if (mouse.button === Qt.LeftButton) desktop.open(icons.model.sourceRow(index)) }
            }
            // Namen bearbeiten – direkt unter dem Symbol
            TextField {
                GibeonT.ContextMenu.menu: CTextMenu {}
                id: renameField
                readonly property bool editing: root.renamePath === model.path
                visible: editing
                y: 60
                x: -8
                width: parent.width + 16
                height: 28
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 12
                horizontalAlignment: TextInput.AlignHCenter
                selectByMouse: true
                padding: 4
                background: Rectangle {
                    radius: 7
                    color: Theme.raised
                    border.width: 2
                    border.color: root.renameError ? "#e5707e" : Theme.accent
                }
                onEditingChanged: {
                    if (!editing) return
                    text = model.name
                    root.takeKeyboard()
                    forceActiveFocus()
                    // Wie bei Windows: Name ohne Dateiendung markieren
                    const dot = model.isDir ? -1 : text.lastIndexOf(".")
                    select(0, dot > 0 ? dot : text.length)
                }
                onTextEdited: root.renameError = ""
                Keys.onReturnPressed: root.commitRename(model.path, text)
                Keys.onEnterPressed: root.commitRename(model.path, text)
                Keys.onEscapePressed: root.cancelRename()
                onActiveFocusChanged: if (!activeFocus && editing) root.commitRename(model.path, text)
                Accessible.name: I18n.tr("Neuer Name")
            }
            Rectangle {
                visible: renameField.editing && root.renameError !== ""
                y: 92
                x: -20
                width: parent.width + 40
                height: errText.implicitHeight + 12
                radius: 8
                color: "#3a1f26"
                border.color: "#e5707e"
                z: 5
                Text {
                    id: errText
                    anchors.centerIn: parent
                    width: parent.width - 12
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: root.renameError
                    color: "#ffd9de"
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
            }
            Accessible.role: Accessible.ListItem
            Accessible.name: model.name
        }
        }
    }

    // Zielplatz beim Verschieben
    Rectangle {
        visible: root.movePath !== "" && root.moveCell !== null
        x: icons.x + (root.moveCell ? root.moveCell[0] : 0) * icons.cellWidth + 3
        y: icons.y + (root.moveCell ? root.moveCell[1] : 0) * icons.cellHeight + 3
        width: icons.cellWidth - 6
        height: icons.cellHeight - 6
        radius: 10
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)
        border.color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.8)
        border.width: 2
        Behavior on x { NumberAnimation { duration: 90 } }
        Behavior on y { NumberAnimation { duration: 90 } }
    }

    // ---- Hilfe-Knöpfe oben rechts: Gibeon-Forum und Fehler melden ----------------------------
    // Fest auf dem Hauptbildschirm (statt im Startmenü). Runde Glas-Knöpfe nur mit Symbol,
    // der Name erscheint beim Drüberfahren links daneben.
    Column {
        id: helpBox
        visible: root.widgetOnScreen("hilfe")
        x: root.width - width - 16
        y: root.topSpace + 16
        spacing: 10
        Repeater {
            model: [
                { id: "gibeon-forum.desktop", icon: "forum", label: I18n.tr("Gibeon-Forum") },
                { id: "gibeon-fehler-melden.desktop", icon: "fehler", label: I18n.tr("Fehler melden") }
            ]
            delegate: Item {
                id: helpItem
                required property var modelData
                width: 44
                height: 44
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: helpMouse.pressed ? Theme.pressed : Theme.glass
                    border.color: helpMouse.containsMouse ? Theme.glassShine : Theme.glassEdge
                    border.width: 1
                    SvgIcon { anchors.centerIn: parent; name: helpItem.modelData.icon; size: 20 }
                }
                Rectangle {
                    visible: helpMouse.containsMouse
                    anchors.right: parent.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    width: helpLabel.implicitWidth + 20
                    height: 28
                    radius: 8
                    color: Theme.glassSolid
                    border.color: Theme.glassEdge
                    Text {
                        id: helpLabel
                        anchors.centerIn: parent
                        text: helpItem.modelData.label
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
                MouseArea {
                    id: helpMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: apps.launch(helpItem.modelData.id)
                }
                Accessible.role: Accessible.Button
                Accessible.name: modelData.label
            }
        }
    }

    // ---- Ablage oben mittig (wie das Dock bei macOS) ------------------------------------
    Rectangle {
        id: shelfBox
        visible: root.widgetOnScreen("shelf") && shelf.enabled
        readonly property bool dropHover: shelfDrop.containsDrag || root.moveShelf
        // frei verschiebbar (am Griff links oder an einer freien Stelle ziehen); Position bleibt gespeichert
        readonly property real maxX: Math.max(8, root.width - width - 8)
        readonly property real maxY: Math.max(root.minY, root.height - root.barSpace - height - 8)
        property bool moving: false
        function homeX() {
            const pos = root.widgetPosition("shelf", shelf, "x")
            return pos >= 0 ? 8 + pos * (maxX - 8) : Math.max(8, (root.width - width) / 2)
        }
        function homeY() {
            const pos = root.widgetPosition("shelf", shelf, "y")
            return pos >= 0 ? root.minY + pos * (maxY - root.minY) : root.topSpace + 12
        }
        function rebind() {
            x = Qt.binding(() => shelfBox.homeX())
            y = Qt.binding(() => shelfBox.homeY())
        }
        x: homeX()
        y: homeY()
        z: 5
        height: 66
        width: shelf.items.length ? shelfRow.implicitWidth + 44 : emptyHint.implicitWidth + 64
        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        radius: 22
        color: "transparent"
        GlassBackdrop {
            target: shelfBox
            edge: shelfBox.dropHover ? Theme.accent : Theme.glassEdge
            edgeWidth: shelfBox.dropHover ? 2 : 1
        }
        scale: dropHover ? 1.04 : 1
        Behavior on scale { NumberAnimation { duration: 140 } }

        // Verschieben: freie Fläche der Ablage ziehen (liegt unter den Symbolen)
        MouseArea {
            id: shelfMove
            anchors.fill: parent
            cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            property point start
            property point origin
            onPressed: (mouse) => {
                shell.closePopups()
                if (mouse.button !== Qt.LeftButton) return
                const p = mapToItem(root, mouse.x, mouse.y)
                start = p
                origin = Qt.point(shelfBox.x, shelfBox.y)
                shelfBox.moving = true
            }
            onPositionChanged: (mouse) => {
                if (!shelfBox.moving) return
                const p = mapToItem(root, mouse.x, mouse.y)
                shelfBox.x = Math.max(8, Math.min(shelfBox.maxX, origin.x + p.x - start.x))
                shelfBox.y = Math.max(root.minY, Math.min(shelfBox.maxY, origin.y + p.y - start.y))
                root.crossDragMove("shelf", shelfBox, shelfMove, mouse)
            }
            onReleased: (mouse) => {
                if (!shelfBox.moving) return
                shelfBox.moving = false
                const moved = root.crossDragDrop("shelf", shelfBox, shelfMove, mouse, (x, y) => shelf.setPos(x, y))
                if (!moved && Math.abs(shelfBox.x - origin.x) + Math.abs(shelfBox.y - origin.y) > 3)
                    root.saveWidgetPosition("shelf", shelf, shelfBox)
                shelfBox.rebind()
            }
            onCanceled: {
                shelfBox.moving = false
                root.crossDragCancel("shelf", shelfBox)
                shelfBox.rebind()
            }
            onClicked: (mouse) => {
                if (mouse.button === Qt.RightButton) {
                    const p = mapToItem(root, mouse.x, mouse.y)
                    shelfBgMenu.openAt(p.x, p.y)
                }
            }
        }
        // Griff links (zeigt, dass man die Ablage verschieben kann)
        WidgetGrip {
            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter
            highlighted: shelfMove.containsMouse || shelfMove.pressed
        }

        // leer: Hinweis
        Row {
            id: emptyHint
            visible: shelf.items.length === 0
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 8
            spacing: 10
            opacity: 0.75
            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: "plus"; size: 16 }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: I18n.tr("Ablage – Apps, Ordner und Dateien hierher ziehen")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
        }

        Row {
            id: shelfRow
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 8
            spacing: 6
            Repeater {
                model: shelf.items
                delegate: Item {
                    id: slot
                    required property var modelData
                    readonly property bool dragged: root.dragShelfKey === modelData.key
                    width: 52
                    height: 52
                    opacity: dragged ? 0.25 : (modelData.missing ? 0.45 : 1)

                    Rectangle {
                        anchors.fill: parent
                        radius: 14
                        color: sm.containsMouse ? Theme.tint(0.09) : "transparent"
                    }
                    Item {
                        id: slotIcon
                        anchors.centerIn: parent
                        width: 38; height: 38
                        scale: sm.containsMouse && !sm.pressed ? 1.15 : 1
                        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        Image {
                            visible: slot.modelData.kind === "app"
                            anchors.fill: parent
                            sourceSize.width: 76
                            sourceSize.height: 76
                            source: slot.modelData.kind === "app" ? iconFiles.app(slot.modelData.icon) : ""
                            // The icon provider creates QPixmaps on the GUI thread.
                            asynchronous: false
                            smooth: true
                        }
                        FileIcon {
                            visible: slot.modelData.kind !== "app"
                            anchors.centerIn: parent
                            size: 36
                            isDir: slot.modelData.kind === "dir"
                            tint: slot.modelData.tint
                            ext: slot.modelData.ext
                            path: slot.modelData.kind === "file" ? slot.modelData.key : ""
                        }
                    }
                    // Entfernen-Knopf beim Darüberfahren (alternativ: herausziehen oder Rechtsklick)
                    Rectangle {
                        id: removeBadge
                        visible: (sm.containsMouse || rmMouse.containsMouse) && root.dragShelfKey === ""
                        z: 3
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: -3
                        width: 18; height: 18; radius: 9
                        color: rmMouse.containsMouse ? "#e5484d" : Theme.raised
                        border.color: Theme.hairline
                        Text { anchors.centerIn: parent; text: "×"; color: "white"; font.pixelSize: 13; font.bold: true }
                        MouseArea {
                            id: rmMouse
                            anchors.fill: parent
                            anchors.margins: -3
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: shelf.remove(slot.modelData.key)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Von der Ablage entfernen")
                    }
                    // Name unter der Ablage beim Darüberfahren
                    Rectangle {
                        visible: sm.containsMouse && root.dragShelfKey === ""
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: parent.height + 14
                        width: tipText.implicitWidth + 18
                        height: 26
                        radius: 9
                        color: Theme.raised
                        border.color: Theme.hairline
                        Text {
                            id: tipText
                            anchors.centerIn: parent
                            text: slot.modelData.name
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                    }
                    MouseArea {
                        id: sm
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: Qt.PointingHandCursor
                        property point pressPos
                        onPressed: (mouse) => { pressPos = Qt.point(mouse.x, mouse.y); shell.closePopups() }
                        onPositionChanged: (mouse) => {
                            if (!(mouse.buttons & Qt.LeftButton))
                                return
                            if (root.dragShelfKey === "" && Math.abs(mouse.x - pressPos.x) + Math.abs(mouse.y - pressPos.y) > 12) {
                                root.dragShelfKey = slot.modelData.key
                                root.dragShelfItem = slot.modelData
                            }
                            if (root.dragShelfKey !== "") {
                                const p = slot.mapToItem(root, mouse.x, mouse.y)
                                ghost.x = p.x - ghost.width / 2
                                ghost.y = p.y - ghost.height / 2
                            }
                        }
                        onReleased: (mouse) => {
                            if (root.dragShelfKey === "")
                                return
                            const p = slot.mapToItem(shelfBox, mouse.x, mouse.y)
                            const inside = p.x >= 0 && p.y >= 0 && p.x <= shelfBox.width && p.y <= shelfBox.height + 20
                            if (!inside)
                                shelf.remove(root.dragShelfKey)          // herausgezogen = entfernt
                            else
                                shelf.move(root.dragShelfKey, Math.floor((p.x - shelfRow.x) / (52 + 6)))
                            root.dragShelfKey = ""
                            root.dragShelfItem = null
                        }
                        onClicked: (mouse) => {
                            if (mouse.button === Qt.RightButton) {
                                shelfMenu.key = slot.modelData.key
                                shelfMenu.isApp = slot.modelData.kind === "app"
                                const p = slot.mapToItem(root, mouse.x, mouse.y)
                                shelfMenu.openAt(p.x, p.y + 10)
                            } else if (root.dragShelfKey === "") {
                                shelf.open(slot.modelData.key)
                            }
                        }
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: slot.modelData.name
                }
            }
        }

        // Aus anderen Programmen hineinziehen (z. B. aus „Dateien“)
        DropArea {
            id: shelfDrop
            anchors.fill: parent
            anchors.margins: -12
            onDropped: (drop) => {
                if (drop.formats.includes(root.iconDragFormat)) {
                    shelf.addPath(drop.getDataAsString(root.iconDragFormat))
                    drop.acceptProposedAction()
                } else if (drop.hasUrls) {
                    shelf.addUrls(drop.urls)
                    drop.acceptProposedAction()
                }
            }
        }
    }

    // Was gerade gezogen wird
    Item {
        id: ghost
        Drag.mimeData: root.dragPath !== ""
            ? ({ [root.iconDragFormat]: root.dragPath, "text/uri-list": root.dragUris })
            : ({ [root.iconDragFormat]: root.dragPath })
        Drag.supportedActions: root.dragPath !== "" ? (Qt.MoveAction | Qt.CopyAction) : Qt.MoveAction
        Drag.proposedAction: Qt.MoveAction
        Drag.onDragFinished: root.endFileDrag()
        Drag.hotSpot.x: 23
        Drag.hotSpot.y: 23
        // Dateien zeigt das Betriebssystem am Mauszeiger – hier nur Einträge aus der Ablage
        visible: root.dragShelfKey !== "" || root.movePath !== ""
        z: 20
        width: 52; height: 52
        opacity: 0.85
        Image {
            visible: root.dragShelfItem !== null && root.dragShelfItem.kind === "app"
            anchors.centerIn: parent
            width: 38; height: 38
            sourceSize.width: 76; sourceSize.height: 76
            source: root.dragShelfItem && root.dragShelfItem.kind === "app" ? iconFiles.app(root.dragShelfItem.icon) : ""
        }
        FileIcon {
            visible: root.dragPath !== "" || root.movePath !== "" || (root.dragShelfItem !== null && root.dragShelfItem.kind !== "app")
            anchors.centerIn: parent
            size: 38
            isDir: (root.dragPath !== "" || root.movePath !== "") ? root.dragIsDir : (root.dragShelfItem ? root.dragShelfItem.kind === "dir" : false)
            tint: (root.dragPath !== "" || root.movePath !== "") ? root.dragTint : (root.dragShelfItem ? root.dragShelfItem.tint : "")
            ext: (root.dragPath !== "" || root.movePath !== "") ? root.dragExt : (root.dragShelfItem ? root.dragShelfItem.ext : "")
        }
    }

    // ---- Menüs ------------------------------------------------------------------------
    DesktopMenu {
        id: shelfMenu
        property string key: ""
        property bool isApp: false
        entries: isApp ? [
            { label: I18n.tr("Öffnen"), icon: "open", act: "open" },
            { sep: true },
            { label: I18n.tr("Von der Ablage entfernen"), icon: "trash", act: "remove" }
        ] : [
            { label: I18n.tr("Öffnen"), icon: "open", act: "open" },
            { label: I18n.tr("In Dateien zeigen"), icon: "files", act: "files" },
            { sep: true },
            { label: I18n.tr("Von der Ablage entfernen"), icon: "trash", act: "remove" }
        ]
        onTriggered: (act) => {
            if (act === "open") shelf.open(key)
            else if (act === "files") shelf.showInFiles(key)
            else if (act === "remove") shelf.remove(key)
        }
    }
    DesktopMenu {
        id: shelfBgMenu
        entries: [
            { label: I18n.tr("Ablage oben mittig anordnen"), icon: "restore", act: "center" },
            { label: I18n.tr("Ablage ausblenden"), icon: "close", act: "hide" }
        ]
        onTriggered: (act) => {
            if (act === "center") {
                if (root.onFallback("shelf")) root.setFallbackPosition("shelf", -1, -1)
                else shelf.resetPos()
            } else if (act === "hide") shelf.setEnabled(false)
        }
    }
    DesktopMenu {
        id: itemMenu
        entries: [
            { label: I18n.tr("Öffnen"), icon: "open", act: "open" }
        ].concat(desktop.selectedFilePaths().length > 0 ? [{ label: I18n.tr("Öffnen mit …"), icon: "open", act: "openwith" }] : []).concat([
            { label: I18n.tr("In Dateien zeigen"), icon: "files", act: "files" },
            { label: I18n.tr("Zur Ablage hinzufügen"), icon: "plus", act: "shelf" },
            { sep: true },
            { label: I18n.tr("Kopieren"), icon: "files", act: "copy" }
        ].concat(desktop.selectedCount === 1 ? [{ label: I18n.tr("Umbenennen  ·  F2"), icon: "rename", act: "rename" }] : []).concat([
            { label: I18n.tr("Löschen (in den Papierkorb)  ·  Entf"), icon: "trash", act: "trash" }
        ]).concat(desktop.canPaste ? [{ label: I18n.tr("Einfügen"), icon: "plus", act: "paste" }] : []).concat([
            { sep: true },
            { label: I18n.tr("Eigenschaften"), icon: "info", act: "properties" }
        ]))
        onTriggered: (act) => {
            if (act === "shelf") desktop.selectedPaths().forEach(p => shelf.addPath(p))
            else if (act === "open") desktop.openSelected()
            else if (act === "openwith") desktop.openWith()
            else if (act === "files") desktop.openInFiles()
            else if (act === "trash") desktop.trashSelected()
            else if (act === "copy") desktop.copySelected()
            else if (act === "rename") root.startRename()
            else if (act === "paste") desktop.paste()
            // derselbe Dialog wie im Dateibrowser; nur wenn der nicht startet, der eingebaute
            else if (act === "properties") { if (!desktop.propertiesInFiles()) { propsPopup.info = ({}); desktop.requestProperties(); propsPopup.open() } }
        }
    }

    // ---- Eigenschaften (Rechtsklick auf Datei/Ordner) ----
    Connections {
        target: desktop
        function onPropertiesReady(info) { propsPopup.info = info }
    }
    Popup {
        id: propsPopup
        property var info: ({})
        anchors.centerIn: parent
        width: 460
        modal: true
        focus: true
        padding: 22
        closePolicy: Popup.CloseOnPressOutside | Popup.CloseOnEscape
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
        background: Rectangle { radius: 16; color: Theme.raised; border.color: Theme.hairline }
        contentItem: Column {
            spacing: 16
            Text {
                width: parent.width
                text: propsPopup.info.name || ""
                elide: Text.ElideMiddle
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 17
                font.bold: true
            }
            Column {
                spacing: 9
                width: parent.width
                Repeater {
                    model: (propsPopup.info.rows || []).slice(0, 2)
                        .concat([[I18n.tr("Größe"), propsPopup.info.size || ""], [I18n.tr("Inhalt"), propsPopup.info.content || ""]])
                        .concat((propsPopup.info.rows || []).slice(2))
                        .filter(r => r[1])
                    delegate: Row {
                        required property var modelData
                        spacing: 14
                        Text { width: 110; text: modelData[0]; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13 }
                        Text {
                            width: 290
                            text: modelData[1]
                            wrapMode: Text.WrapAnywhere
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                        }
                    }
                }
            }
            CButton { anchors.right: parent.right; text: I18n.tr("Schließen"); primary: true; onClicked: propsPopup.close() }
        }
    }

    DesktopMenu {
        id: bgMenu
        entries: (desktop.canPaste ? [{ label: I18n.tr("Einfügen"), icon: "plus", act: "paste" }] : []).concat([
            { label: I18n.tr("Neuer Ordner"), icon: "folder-plus", act: "new" },
            { label: I18n.tr("Schreibtisch in Dateien öffnen"), icon: "files", act: "folder" },
            { sep: true },
            { label: I18n.tr("Taskmanager"), icon: "taskmanager", act: "taskmanager" },
            { sep: true },
            { label: I18n.tr("Widgets auswählen …"), icon: "grid", act: "widgets" },
            { label: I18n.tr("Systemsteuerung"), icon: "settings", act: "settings" }
        ])
        onTriggered: (act) => {
            if (act === "paste") desktop.paste()
            else if (act === "new") desktop.newFolder()
            else if (act === "folder") desktop.openFolder()
            else if (act === "settings") session.openSettings()
            else if (act === "widgets") shell.openWidgetManager()
            else if (act === "taskmanager") desktopStats.openTaskManager()
        }
    }

    component DesktopMenu: Popup {
        id: menu
        property var entries: []
        signal triggered(string act)

        // Wie bei Windows: die Ecke des Menüs sitzt am Mauszeiger. Passt es unten nicht mehr hin,
        // geht es nach oben auf (Unterkante am Zeiger) statt irgendwo höher zu landen; ebenso links/rechts.
        function openAt(px, py) {
            const h = implicitHeight
            const maxY = root.height - root.barSpace - 8
            x = px + width > root.width - 8 ? Math.max(8, px - width) : px
            y = py + h > maxY ? Math.max(root.minY || 8, py - h) : py
            open()
        }

        padding: 6
        width: 250
        closePolicy: Popup.CloseOnPressOutside | Popup.CloseOnEscape
        background: Rectangle { radius: 14; color: Theme.raised; border.color: Theme.hairline }
        contentItem: Column {
            spacing: 1
            Repeater {
                model: menu.entries
                delegate: Item {
                    width: menu.width - 12
                    height: modelData.sep ? 9 : 36
                    Rectangle {
                        visible: !!modelData.sep
                        anchors.centerIn: parent
                        width: parent.width - 16
                        height: 1
                        color: Theme.hairline
                    }
                    Rectangle {
                        visible: !modelData.sep
                        anchors.fill: parent
                        radius: 9
                        color: rm.containsMouse ? Theme.tint(0.08) : "transparent"
                        SvgIcon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon || ""; size: 15 }
                        Text {
                            x: 39
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.label || ""
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                        }
                        MouseArea {
                            id: rm
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: { menu.close(); menu.triggered(modelData.act) }
                        }
                    }
                }
            }
        }
    }
}
