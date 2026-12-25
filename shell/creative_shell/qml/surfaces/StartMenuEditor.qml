import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative

// Startmenü-Editor – öffnet mit Strg + Rechtsklick im Startmenü.
// Apps per Ziehen (oder Rechtsklick › Verschieben nach) in eine andere Kategorie oder einen Ordner legen,
// Kategorien anlegen, umbenennen, verschieben und löschen, Ordner anlegen und benennen.
Rectangle {
    id: ed
    objectName: "startMenuEditor"
    signal fertig()

    property var daten: []
    property string fehler: ""
    property string umbenennenKat: ""       // gerade umbenannte Kategorie
    property string umbenennenOrdner: ""    // gerade umbenannter Ordner (ID)
    property bool neueKat: false
    // Ziehen einer App
    property bool zieht: false
    property string ziehId: ""
    property string ziehName: ""
    property string ziehIcon: ""

    function neu() { daten = apps.editorDaten() }
    function melde(text) { fehler = text || "" }
    function verschiebe(id, kat, ordnerId) { melde(apps.editorAppVerschieben(id, kat, ordnerId)) }
    // Abgelegt: erst nach dem Loslassen verschieben (das Modell baut die Chips dabei neu)
    function ablegen(kat, ordnerId) {
        const id = ziehId
        zieht = false
        Qt.callLater(verschiebe, id, kat, ordnerId)
    }

    Connections {
        target: apps
        function onLayoutChanged() { ed.neu() }
    }
    onVisibleChanged: if (visible) { neu(); fehler = ""; neueKat = false; umbenennenKat = ""; umbenennenOrdner = "" }

    radius: 30
    color: Theme.surface
    border.color: Theme.glassEdge
    clip: true

    // Alle Ziele für „Verschieben nach“: Kategorien und ihre Ordner
    function ziele() {
        const out = []
        for (const k of daten) {
            out.push({ label: I18n.tr(k.name), kat: k.name, ordner: "" })
            for (const o of k.ordner) out.push({ label: "    " + o.name, kat: k.name, ordner: o.id })
        }
        return out
    }

    component Feld: TextField {
        GibeonT.ContextMenu.menu: CTextMenu {}
        height: 34
        leftPadding: 12
        rightPadding: 12
        color: Theme.text
        placeholderTextColor: Theme.textMuted
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentText
        font.family: Theme.fontFamily
        font.pixelSize: 14
        selectByMouse: true
        background: Rectangle { radius: 12; color: Theme.ground; border.color: Theme.accent; border.width: 1.5 }
    }

    component Knopf: Rectangle {
        id: kn
        property string icon
        property string tip
        property bool danger: false
        signal clicked()
        width: 30; height: 30; radius: 10
        color: knMouse.containsMouse ? (danger ? Qt.rgba(0.85, 0.47, 0.23, 0.14) : Theme.hover) : "transparent"
        SvgIcon { anchors.centerIn: parent; name: kn.icon; size: 15 }
        MouseArea {
            id: knMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: kn.clicked()
        }
        ToolTip.visible: knMouse.containsMouse && tip.length > 0
        ToolTip.delay: 500
        ToolTip.text: tip
        Accessible.role: Accessible.Button
        Accessible.name: tip
        Accessible.onPressAction: kn.clicked()
    }

    // Eine App als Chip: ziehen zum Verschieben, Rechtsklick für „Verschieben nach“
    component AppChip: Rectangle {
        id: chip
        required property var app
        height: 32
        width: Math.min(chipRow.implicitWidth + 20, 230)
        radius: 11
        color: chipMouse.containsMouse ? Theme.hover : Theme.raised
        border.color: Theme.hairline
        opacity: ed.zieht && ed.ziehId === app.desktopId ? 0.35 : 1
        Row {
            id: chipRow
            x: 10
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Image {
                width: 18; height: 18
                sourceSize.width: 36; sourceSize.height: 36
                source: iconFiles.flat(chip.app.icon)
                asynchronous: true
            }
            Text {
                width: Math.min(implicitWidth, 180)
                text: chip.app.name
                elide: Text.ElideRight
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
        }
        MouseArea {
            id: chipMouse
            anchors.fill: parent
            hoverEnabled: true
            preventStealing: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: ed.zieht ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            property point start
            onPressed: (mouse) => { start = Qt.point(mouse.x, mouse.y) }
            onPositionChanged: (mouse) => {
                if (!(mouse.buttons & Qt.LeftButton)) return
                const p = chip.mapToItem(ed, mouse.x, mouse.y)
                if (!ed.zieht && Math.abs(mouse.x - start.x) + Math.abs(mouse.y - start.y) > 6) {
                    ed.ziehId = chip.app.desktopId
                    ed.ziehName = chip.app.name
                    ed.ziehIcon = chip.app.icon
                    ed.zieht = true
                }
                if (ed.zieht) {
                    geist.x = p.x - geist.width / 2
                    geist.y = p.y - geist.height / 2
                }
            }
            onReleased: (mouse) => {
                if (ed.zieht) {
                    geist.Drag.drop()
                    ed.zieht = false      // ohne Ziel losgelassen
                }
            }
            onClicked: (mouse) => {
                if (mouse.button !== Qt.RightButton) return
                const p = chip.mapToItem(ed, mouse.x, mouse.y)
                zielMenu.desktopId = chip.app.desktopId
                zielMenu.appName = chip.app.name
                zielMenu.x = Math.max(8, Math.min(p.x, ed.width - zielMenu.width - 8))
                zielMenu.y = Math.max(8, Math.min(p.y, ed.height - zielMenu.height - 8))
                zielMenu.visible = true
            }
        }
        Accessible.role: Accessible.Button
        Accessible.name: chip.app.name
    }

    // ---- Kopf ----------------------------------------------------------------------------
    Column {
        id: kopf
        x: 22; y: 20
        width: ed.width - 44
        spacing: 10
        Row {
            width: parent.width
            spacing: 8
            Column {
                width: parent.width - zurueck.width - fertigKnopf.width - 16
                spacing: 2
                Text {
                    text: I18n.tr("Startmenü bearbeiten")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 18
                    font.bold: true
                }
                Text {
                    width: parent.width
                    text: I18n.tr("Apps in eine Kategorie oder einen Ordner ziehen – Rechtsklick für mehr")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }
            CButton {
                id: zurueck
                objectName: "editorReset"
                text: I18n.tr("Zurücksetzen")
                onClicked: { apps.editorZuruecksetzen(); ed.melde("") }
            }
            CButton {
                id: fertigKnopf
                objectName: "editorDone"
                text: I18n.tr("Fertig")
                primary: true
                onClicked: ed.fertig()
            }
        }
        Row {
            spacing: 8
            CButton {
                objectName: "editorNewCategory"
                visible: !ed.neueKat
                text: I18n.tr("+ Neue Kategorie")
                onClicked: { ed.neueKat = true; neuFeld.text = ""; neuFeld.forceActiveFocus() }
            }
            Feld {
                id: neuFeld
                visible: ed.neueKat
                width: 240
                placeholderText: I18n.tr("Name der Kategorie")
                onAccepted: {
                    const f = apps.editorKategorieNeu(text)
                    ed.melde(f)
                    if (!f) { ed.neueKat = false; ed.neu() }
                }
                Keys.onEscapePressed: ed.neueKat = false
            }
            CButton {
                visible: ed.neueKat
                text: I18n.tr("Anlegen")
                primary: true
                onClicked: neuFeld.accepted()
            }
        }
        Text {
            visible: ed.fehler.length > 0
            width: parent.width
            text: ed.fehler
            color: Theme.flame
            font.family: Theme.fontFamily
            font.pixelSize: 12
            wrapMode: Text.Wrap
        }
    }

    // ---- Kategorien ----------------------------------------------------------------------
    Flickable {
        id: flick
        anchors.top: kopf.bottom
        anchors.topMargin: 12
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        anchors.bottomMargin: 14
        clip: true
        interactive: !ed.zieht
        contentHeight: spalte.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle { implicitWidth: 6; radius: 3; color: Theme.tint(0.22) }
        }

        Column {
            id: spalte
            width: flick.width - 8
            spacing: 10

            Repeater {
                model: ed.daten
                delegate: Rectangle {
                    id: karte
                    required property var modelData
                    required property int index
                    readonly property var kat: modelData
                    width: spalte.width
                    height: karteInhalt.implicitHeight + 24
                    radius: 20
                    color: katDrop.containsDrag ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.10) : Theme.ground
                    border.color: katDrop.containsDrag ? Theme.accent : Theme.hairline
                    border.width: katDrop.containsDrag ? 2 : 1

                    DropArea {
                        id: katDrop
                        anchors.fill: parent
                        keys: ["gibeon-app"]
                        onDropped: ed.ablegen(karte.kat.name, "")
                    }

                    Column {
                        id: karteInhalt
                        x: 12; y: 12
                        width: parent.width - 24
                        spacing: 8

                        Row {
                            width: parent.width
                            height: 30
                            spacing: 2
                            Text {
                                visible: ed.umbenennenKat !== karte.kat.name
                                width: parent.width - knoepfe.width - 4
                                anchors.verticalCenter: parent.verticalCenter
                                text: I18n.tr(karte.kat.name)
                                elide: Text.ElideRight
                                color: Theme.accent
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.bold: true
                            }
                            Feld {
                                id: katFeld
                                visible: ed.umbenennenKat === karte.kat.name
                                width: parent.width - knoepfe.width - 4
                                onVisibleChanged: if (visible) { text = I18n.tr(karte.kat.name); forceActiveFocus(); selectAll() }
                                onAccepted: {
                                    const f = apps.editorKategorieUmbenennen(karte.kat.name, text)
                                    ed.melde(f)
                                    if (!f) ed.umbenennenKat = ""
                                }
                                Keys.onEscapePressed: ed.umbenennenKat = ""
                            }
                            Row {
                                id: knoepfe
                                spacing: 2
                                Knopf { icon: "up"; tip: I18n.tr("Nach oben"); visible: karte.index > 0
                                        onClicked: apps.editorKategorieVerschieben(karte.kat.name, -1) }
                                Knopf { icon: "chevron-down"; tip: I18n.tr("Nach unten"); visible: karte.index < ed.daten.length - 1
                                        onClicked: apps.editorKategorieVerschieben(karte.kat.name, 1) }
                                Knopf { icon: "folder-plus"; tip: I18n.tr("Ordner anlegen")
                                        onClicked: {
                                            const id = apps.editorOrdnerNeu(karte.kat.name, I18n.tr("Neuer Ordner"))
                                            if (id.indexOf("ordner-") === 0) { ed.melde(""); ed.umbenennenOrdner = id }
                                            else ed.melde(id)
                                        } }
                                Knopf { icon: "rename"; tip: I18n.tr("Umbenennen"); visible: !karte.kat.fest
                                        onClicked: ed.umbenennenKat = karte.kat.name }
                                Knopf { icon: "trash"; tip: I18n.tr("Kategorie löschen – die Apps kommen zu „Sonstige“"); danger: true
                                        visible: !karte.kat.fest
                                        onClicked: ed.melde(apps.editorKategorieLoeschen(karte.kat.name)) }
                            }
                        }

                        // Ordner dieser Kategorie
                        Repeater {
                            model: karte.kat.ordner
                            delegate: Rectangle {
                                id: ordnerBox
                                required property var modelData
                                readonly property var ord: modelData
                                width: karteInhalt.width
                                height: ordnerInhalt.implicitHeight + 16
                                radius: 14
                                color: ordnerDrop.containsDrag ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16) : Theme.surface
                                border.color: ordnerDrop.containsDrag ? Theme.accent : Theme.hairline
                                border.width: ordnerDrop.containsDrag ? 2 : 1
                                DropArea {
                                    id: ordnerDrop
                                    anchors.fill: parent
                                    keys: ["gibeon-app"]
                                    onDropped: ed.ablegen(karte.kat.name, ordnerBox.ord.id)
                                }
                                Column {
                                    id: ordnerInhalt
                                    x: 10; y: 8
                                    width: parent.width - 20
                                    spacing: 6
                                    Row {
                                        width: parent.width
                                        height: 30
                                        spacing: 8
                                        SvgIcon { name: "files"; size: 16; anchors.verticalCenter: parent.verticalCenter }
                                        Text {
                                            visible: ed.umbenennenOrdner !== ordnerBox.ord.id
                                            width: parent.width - 24 - ordnerKnoepfe.width - 16
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: ordnerBox.ord.name + "  ·  " + ordnerBox.ord.apps.length
                                            elide: Text.ElideRight
                                            color: Theme.text
                                            font.family: Theme.fontFamily
                                            font.pixelSize: 13
                                            font.bold: true
                                        }
                                        Feld {
                                            visible: ed.umbenennenOrdner === ordnerBox.ord.id
                                            width: parent.width - 24 - ordnerKnoepfe.width - 16
                                            onVisibleChanged: if (visible) { text = ordnerBox.ord.name; forceActiveFocus(); selectAll() }
                                            onAccepted: {
                                                const f = apps.editorOrdnerUmbenennen(ordnerBox.ord.id, text)
                                                ed.melde(f)
                                                if (!f) ed.umbenennenOrdner = ""
                                            }
                                            Keys.onEscapePressed: ed.umbenennenOrdner = ""
                                        }
                                        Row {
                                            id: ordnerKnoepfe
                                            spacing: 2
                                            Knopf { icon: "rename"; tip: I18n.tr("Ordner umbenennen")
                                                    onClicked: ed.umbenennenOrdner = ordnerBox.ord.id }
                                            Knopf { icon: "trash"; tip: I18n.tr("Ordner auflösen – die Apps bleiben in der Kategorie"); danger: true
                                                    onClicked: apps.editorOrdnerLoeschen(ordnerBox.ord.id) }
                                        }
                                    }
                                    Flow {
                                        width: parent.width
                                        spacing: 6
                                        Repeater {
                                            model: ordnerBox.ord.apps
                                            delegate: AppChip { required property var modelData; app: modelData }
                                        }
                                    }
                                    Text {
                                        visible: ordnerBox.ord.apps.length === 0
                                        text: I18n.tr("Leer – Apps hierher ziehen")
                                        color: Theme.textMuted
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                    }
                                }
                            }
                        }

                        Flow {
                            width: parent.width
                            spacing: 6
                            Repeater {
                                model: karte.kat.apps
                                delegate: AppChip { required property var modelData; app: modelData }
                            }
                        }
                        Text {
                            visible: karte.kat.apps.length === 0 && karte.kat.ordner.length === 0
                            text: I18n.tr("Noch leer – Apps hierher ziehen")
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                    }
                }
            }
        }
    }

    // Die gezogene App folgt der Maus
    Rectangle {
        id: geist
        visible: ed.zieht
        z: 10
        width: geistRow.implicitWidth + 24
        height: 36
        radius: 12
        color: Theme.accent
        Drag.active: ed.zieht
        Drag.keys: ["gibeon-app"]
        Drag.hotSpot.x: width / 2
        Drag.hotSpot.y: height / 2
        Row {
            id: geistRow
            anchors.centerIn: parent
            spacing: 8
            Image {
                width: 18; height: 18
                sourceSize.width: 36; sourceSize.height: 36
                source: ed.ziehIcon ? iconFiles.flat(ed.ziehIcon) : ""
            }
            Text {
                text: ed.ziehName
                color: Theme.accentText
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
        }
    }

    // Rechtsklick auf eine App: Verschieben nach …
    MouseArea {
        anchors.fill: parent
        visible: zielMenu.visible
        z: 19
        onClicked: zielMenu.visible = false
    }
    Rectangle {
        id: zielMenu
        objectName: "editorMoveMenu"
        property string desktopId: ""
        property string appName: ""
        visible: false
        z: 20
        width: 250
        height: Math.min(zielSpalte.implicitHeight + 12, ed.height - 16)
        radius: 12
        color: Theme.raised
        border.color: Theme.hairline
        Flickable {
            anchors.fill: parent
            anchors.margins: 6
            contentHeight: zielSpalte.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: zielSpalte
                width: parent.width
                spacing: 2
                Text {
                    x: 8
                    width: parent.width - 16
                    height: 26
                    verticalAlignment: Text.AlignVCenter
                    text: I18n.tr("„%1“ verschieben nach").arg(zielMenu.appName)
                    elide: Text.ElideRight
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
                Repeater {
                    model: zielMenu.visible ? ed.ziele() : []
                    delegate: Rectangle {
                        required property var modelData
                        width: zielSpalte.width
                        height: 32
                        radius: 9
                        color: zMouse.containsMouse ? Theme.tint(0.08) : "transparent"
                        Text {
                            x: 10
                            width: parent.width - 20
                            anchors.verticalCenter: parent.verticalCenter
                            text: parent.modelData.label
                            elide: Text.ElideRight
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: parent.modelData.ordner === ""
                        }
                        MouseArea {
                            id: zMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const z = parent.modelData
                                Qt.callLater(ed.verschiebe, zielMenu.desktopId, z.kat, z.ordner)
                                zielMenu.visible = false
                            }
                        }
                    }
                }
            }
        }
    }
}
