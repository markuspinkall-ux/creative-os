import QtCore
import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtMultimedia
import Creative

// IPTV: links Senderliste mit Suche und Kategorien, rechts das Bild.
// Zurück/Weiter oder Bild auf/ab wechselt den Sender, Doppelklick = Vollbild.
Item {
    id: root

    property var host
    property var mediaPlayer
    property alias videoOutput: video
    readonly property bool active: host.queueModel === iptv

    function askDelete(key, name) {
        deleteAsk.key = key
        deleteAsk.title = I18n.tr("Sender „%1“ löschen?").arg(name)
        deleteAsk.open()
    }
    // EPG des laufenden Senders (wird jede Minute aufgefrischt)
    property var epgNow: ({})
    function updateEpg() { epgNow = active ? iptv.epgFor(mediaPlayer.source.toString()) : ({}) }
    onActiveChanged: updateEpg()
    Connections { target: iptv; function onEpgChanged() { root.updateEpg() } }
    Connections { target: root.mediaPlayer; function onSourceChanged() { root.updateEpg() } }

    // ---- Senderliste ------------------------------------------------------------------
    Item {
        id: listPane
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: 24
        width: 340

        Text {
            id: heading
            text: I18n.tr("IPTV")
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 24
            font.bold: true
        }
        Text {
            anchors.right: parent.right
            anchors.baseline: heading.baseline
            text: iptv.total + I18n.tr(" Sender")
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }

        TextField {
            GibeonT.ContextMenu.menu: CTextMenu {}
            id: search
            anchors.top: heading.bottom
            anchors.topMargin: 14
            width: parent.width
            height: 38
            leftPadding: 38
            placeholderText: I18n.tr("Sender suchen")
            placeholderTextColor: Theme.textMuted
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 13
            selectByMouse: true
            background: Rectangle { radius: 19; color: Theme.ground; border.color: search.activeFocus ? Theme.accent : Theme.hairline; border.width: 1 }
            SvgIcon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 15 }
            onTextChanged: iptv.filterText = text
            Accessible.name: I18n.tr("Sender suchen")
        }

        Flow {
            id: cats
            anchors.top: search.bottom
            anchors.topMargin: 12
            width: parent.width
            spacing: 6
            Repeater {
                model: iptv.categories
                delegate: Rectangle {
                    id: chip
                    required property string modelData
                    readonly property bool current: iptv.category === modelData
                    width: chipText.implicitWidth + 24
                    height: 30
                    radius: 15
                    color: current ? Theme.accent : (chipMouse.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                    Text {
                        id: chipText
                        anchors.centerIn: parent
                        text: chip.modelData
                        color: chip.current ? Theme.accentText : Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: true
                    }
                    MouseArea {
                        id: chipMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: iptv.category = chip.modelData
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: I18n.tr("Kategorie ") + modelData
                }
            }
        }

        ListView {
            id: channels
            anchors.top: cats.bottom
            anchors.topMargin: 12
            anchors.bottom: listTools.visible ? listTools.top : parent.bottom
            anchors.bottomMargin: listTools.visible ? 8 : 0
            width: parent.width
            clip: true
            model: iptv
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            currentIndex: -1
            keyNavigationEnabled: true
            // Entf löscht den ausgewählten Sender (mit Rückfrage), Enter spielt ihn
            Keys.onDeletePressed: {
                const item = channels.currentItem
                if (item)
                    root.askDelete(item.key, item.name)
            }
            Keys.onReturnPressed: if (currentIndex >= 0) root.host.playFrom(iptv, currentIndex)
            Keys.onEnterPressed: if (currentIndex >= 0) root.host.playFrom(iptv, currentIndex)
            ScrollBar.vertical: ScrollBar {
                contentItem: Rectangle { implicitWidth: 4; radius: 2; color: Theme.tint(0.2) }
            }
            delegate: Rectangle {
                id: ch
                required property int index
                required property string name
                required property string group
                required property string url
                required property int number
                required property string key
                required property string now
                required property string next
                required property real progress
                readonly property bool current: root.active && root.mediaPlayer.source.toString() === url
                readonly property bool tools: rowHover.hovered || numEdit.visible

                width: ListView.view.width
                height: ch.now.length > 0 ? 54 : 42
                radius: Theme.radiusRow
                color: current ? Qt.rgba(143 / 255, 179 / 255, 255 / 255, 0.12)
                               : (chMouse.containsMouse ? Theme.hover : "transparent")
                HoverHandler { id: rowHover }
                MouseArea {
                    id: chMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        channels.currentIndex = ch.index
                        channels.forceActiveFocus()
                        root.host.playFrom(iptv, ch.index)
                    }
                }
                // Ausgewählt (für Entf und Pfeiltasten)
                Rectangle {
                    anchors.fill: parent
                    radius: parent.radius
                    color: "transparent"
                    border.color: Theme.accent
                    border.width: 1
                    visible: ch.ListView.isCurrentItem && channels.activeFocus
                }
                // Sendeplatz: Klick auf die Nummer → neue Nummer eintippen
                Rectangle {
                    id: numBox
                    x: 6
                    width: 40
                    height: 28
                    radius: 7
                    anchors.verticalCenter: parent.verticalCenter
                    color: numMouse.containsMouse ? Theme.tint(0.1) : "transparent"
                    Text {
                        anchors.centerIn: parent
                        visible: !numEdit.visible
                        text: ch.number
                        color: ch.current ? Theme.accent : Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: true
                    }
                    MouseArea {
                        id: numMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.IBeamCursor
                        onClicked: { numEdit.text = ch.number; numEdit.visible = true; numEdit.selectAll(); numEdit.forceActiveFocus() }
                    }
                    TextField {
                        id: numEdit
                        anchors.fill: parent
                        visible: false
                        padding: 0
                        horizontalAlignment: TextInput.AlignHCenter
                        validator: IntValidator { bottom: 1; top: 99999 }
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: true
                        background: Rectangle { radius: 7; color: Theme.ground; border.color: Theme.accent; border.width: 1 }
                        onAccepted: { if (text.length) iptv.moveChannel(ch.key, parseInt(text)); visible = false }
                        onActiveFocusChanged: if (!activeFocus) visible = false
                        Keys.onEscapePressed: visible = false
                        Accessible.name: I18n.tr("Neuer Sendeplatz für ") + ch.name
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: I18n.tr("Sendeplatz ") + ch.number + I18n.tr(" ändern")
                }
                Column {
                    anchors.left: numBox.right
                    anchors.leftMargin: 6
                    anchors.right: ch.tools ? tools.left : grp.left
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text {
                        width: parent.width
                        text: ch.name
                        elide: Text.ElideRight
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.bold: ch.current
                    }
                    // EPG: was gerade läuft
                    Text {
                        visible: ch.now.length > 0
                        width: parent.width
                        text: ch.now
                        elide: Text.ElideRight
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                    }
                    Rectangle {
                        visible: ch.now.length > 0 && ch.progress >= 0
                        width: parent.width
                        height: 2
                        radius: 1
                        color: Theme.tint(0.12)
                        Rectangle {
                            width: parent.width * Math.max(0, ch.progress)
                            height: parent.height
                            radius: 1
                            color: Theme.accent
                        }
                    }
                }
                Text {
                    id: grp
                    visible: !ch.tools
                    anchors.right: parent.right
                    anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, 110)
                    elide: Text.ElideRight
                    text: ch.group
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
                // Beim Darüberfahren: nach oben, nach unten, löschen
                Row {
                    id: tools
                    visible: ch.tools
                    anchors.right: parent.right
                    anchors.rightMargin: 6
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Repeater {
                        model: [
                            { t: "▲", tip: I18n.tr("Einen Platz nach oben"), run: () => iptv.moveBy(ch.key, -1) },
                            { t: "▼", tip: I18n.tr("Einen Platz nach unten"), run: () => iptv.moveBy(ch.key, 1) },
                            { t: "×", tip: I18n.tr("Sender löschen"), run: () => root.askDelete(ch.key, ch.name) }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            width: 26
                            height: 26
                            radius: 7
                            color: toolMouse.containsMouse ? Theme.tint(0.14) : "transparent"
                            Text {
                                anchors.centerIn: parent
                                text: parent.modelData.t
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: parent.modelData.t === "×" ? 16 : 11
                            }
                            MouseArea {
                                id: toolMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: parent.modelData.run()
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.tip + " (" + ch.name + ")"
                        }
                    }
                }
                Accessible.role: Accessible.ListItem
                Accessible.name: I18n.tr("Sender ") + ch.number + " " + ch.name + (ch.now ? I18n.tr(", jetzt: ") + ch.now : "")
                ToolTip.visible: rowHover.hovered && ch.next.length > 0 && !ch.tools
                ToolTip.delay: 600
                ToolTip.text: I18n.tr("Danach: ") + ch.next
                Accessible.onPressAction: root.host.playFrom(iptv, ch.index)
            }
        }

        // Gelöschte Sender zurückholen, eigene Reihenfolge zurücksetzen
        Row {
            id: listTools
            anchors.bottom: parent.bottom
            visible: iptv.hiddenCount > 0 || iptv.customOrder
            spacing: 6
            CButton {
                visible: iptv.hiddenCount > 0
                text: iptv.hiddenCount + I18n.tr(" gelöschte wiederherstellen")
                onClicked: iptv.restoreChannels()
            }
            CButton {
                visible: iptv.customOrder
                text: I18n.tr("Reihenfolge zurücksetzen")
                onClicked: iptv.resetOrder()
            }
        }

        Text {
            anchors.centerIn: channels
            width: channels.width - 20
            visible: channels.count === 0
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: iptv.loading ? I18n.tr("Senderliste wird geladen …") : (iptv.total === 0 ? iptv.status : I18n.tr("Kein Sender gefunden."))
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 13
        }
    }

    // ---- Bild und Steuerung (scrollbar, wenn das Fenster zu klein ist) --------------------
    Flickable {
        id: rightScroll
        anchors.left: listPane.right
        anchors.leftMargin: 24
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        contentWidth: width
        contentHeight: rightCol.implicitHeight + 48
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
            contentItem: Rectangle { implicitWidth: 6; radius: 3; color: Theme.tint(0.25) }
        }

    Column {
        id: rightCol
        x: 0
        y: 24
        width: rightScroll.width - 24
        spacing: 14

        Rectangle {
            id: screen
            width: parent.width
            height: width * 9 / 16
            radius: 14
            color: "#0b0d11"
            clip: true
            border.color: Theme.hairline
            border.width: 1

            VideoOutput {
                id: video
                anchors.fill: parent
                fillMode: VideoOutput.PreserveAspectFit
            }

            Column {
                anchors.centerIn: parent
                spacing: 12
                visible: !root.active
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 74
                    height: 74
                    radius: 37
                    color: Theme.tint(0.08)
                    SvgIcon { anchors.centerIn: parent; name: "play"; size: 28 }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: I18n.tr("Wähle links einen Sender aus")
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 14
                }
            }

            Rectangle {
                x: 16
                y: 16
                visible: root.active
                width: liveText.implicitWidth + 20
                height: 24
                radius: 6
                color: "#e5484d"
                Text {
                    id: liveText
                    anchors.centerIn: parent
                    text: I18n.tr("LIVE")
                    color: "white"
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                    font.bold: true
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: root.epgNow.now ? 86 : 66
                visible: root.active
                color: Qt.rgba(11 / 255, 13 / 255, 17 / 255, 0.75)
                Column {
                    x: 18
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    Text {
                        text: root.host.nowTitle
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 16
                        font.bold: true
                    }
                    Text {
                        visible: text.length > 0
                        width: screen.width - 36
                        elide: Text.ElideRight
                        text: root.epgNow.now ? I18n.tr("Jetzt") + (root.epgNow.nowTime ? " " + root.epgNow.nowTime : "") + ": " + root.epgNow.now
                                                + (root.epgNow.next ? "   ·   " + root.epgNow.nextTime + " " + root.epgNow.next : "") : ""
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                    Text {
                        text: root.mediaPlayer.mediaStatus === MediaPlayer.LoadingMedia
                              || root.mediaPlayer.mediaStatus === MediaPlayer.BufferingMedia
                              ? I18n.tr("Wird geladen …") : I18n.tr("Vollbild per Doppelklick · Esc beendet")
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                }
            }

            MouseArea {
                anchors.fill: parent
                onDoubleClicked: root.host.setFullscreen(true)
            }
        }

        Item {
            width: parent.width
            height: 38

            Row {
                spacing: 8
                CButton { text: I18n.tr("■  Stopp"); primary: root.active; enabled: root.active; onClicked: root.host.stopPlayback() }
                CButton { text: I18n.tr("‹  Zurück"); enabled: root.active; onClicked: root.host.step(-1) }
                CButton { text: I18n.tr("Weiter  ›"); enabled: root.active; onClicked: root.host.step(1) }
                CButton { text: I18n.tr("Vollbild"); enabled: root.active; onClicked: root.host.setFullscreen(true) }
            }
            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: settings.volume > 0 ? "volume" : "volume-off"; size: 17 }
                CSlider {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 120
                    from: 0
                    to: 1
                    stepSize: 0.01
                    value: settings.volume
                    onMoved: settings.volume = value
                    Accessible.name: I18n.tr("Lautstärke")
                }
            }
        }

        // Meine Senderlisten: Internetadressen und M3U-Dateien vom Rechner
        Rectangle {
            width: parent.width
            height: sourceCol.implicitHeight + 28
            radius: 14
            color: Theme.subtle

            Column {
                id: sourceCol
                x: 16
                y: 14
                width: parent.width - 32
                spacing: 10

                Column {
                    width: parent.width
                    spacing: 10
                    Column {
                        width: parent.width
                        spacing: 4
                        Text {
                            text: I18n.tr("Meine Senderlisten (M3U) – alle in einer Senderliste")
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: true
                        }
                        Text {
                            width: parent.width
                            elide: Text.ElideRight
                            text: iptv.status
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                    }
                    Flow {
                        id: sourceButtons
                        width: parent.width
                        spacing: 8
                        CButton { text: I18n.tr("Aktualisieren"); enabled: !iptv.loading; onClicked: { iptv.reload(); iptv.refreshEpg() } }
                        CButton {
                            text: I18n.tr("EPG")
                            onClicked: {
                                epgEdit.visible = !epgEdit.visible
                                epgField.text = iptv.epgUrl
                                if (epgEdit.visible)
                                    epgField.forceActiveFocus()
                            }
                            Accessible.name: I18n.tr("Programmführer (EPG) einstellen")
                        }
                        CButton {
                            text: I18n.tr("Adresse eintragen")
                            onClicked: {
                                sourceEdit.visible = !sourceEdit.visible
                                sourceField.text = ""
                                if (sourceEdit.visible)
                                    sourceField.forceActiveFocus()
                            }
                        }
                        CButton {
                            text: I18n.tr("M3U-Datei laden …")
                            onClicked: m3uPicker.open()
                        }
                        CButton {
                            text: iptv.apkBusy ? I18n.tr("Gibeon TV wird gebaut …") : I18n.tr("Gibeon TV APK bauen")
                            primary: true
                            enabled: !iptv.apkBusy && iptv.total > 0
                            onClicked: iptv.buildTvApk()
                            Accessible.description: I18n.tr("Baut die Fire-TV- und Android-App mit genau dieser Senderliste als GibeonTV.apk in deinen persönlichen Ordner.")
                        }
                    }
                }

                // Gespeicherte Listen – Klick wechselt, × entfernt
                Flow {
                    width: parent.width
                    spacing: 6
                    Repeater {
                        model: iptv.lists
                        delegate: Rectangle {
                            id: listChip
                            required property var modelData
                            readonly property bool current: false
                            width: listRow.implicitWidth + 16
                            height: 26
                            radius: 13
                            color: current ? Theme.accent : (listMouse.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                            MouseArea {
                                id: listMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.ArrowCursor
                            }
                            Row {
                                id: listRow
                                x: 9
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 5
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: listChip.modelData.isFile ? I18n.tr("Datei") : I18n.tr("Web")
                                    color: listChip.current ? Theme.accentText : Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.bold: true
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: Math.min(implicitWidth, 150)
                                    elide: Text.ElideRight
                                    text: listChip.modelData.name
                                    color: listChip.current ? Theme.accentText : Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    font.bold: true
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: listChip.modelData.loading ? I18n.tr("lädt …") : (listChip.modelData.error ? I18n.tr("Fehler") : listChip.modelData.count)
                                    color: listChip.modelData.error ? "#ff8f8f" : Theme.textMuted
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    ToolTip.visible: listMouse.containsMouse && listChip.modelData.error.length > 0
                                    ToolTip.text: listChip.modelData.error
                                }
                                Rectangle {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 18
                                    height: 18
                                    radius: 9
                                    color: removeMouse.containsMouse ? Theme.tint(0.18) : "transparent"
                                    Text {
                                        anchors.centerIn: parent
                                        text: "×"
                                        color: listChip.current ? Theme.accentText : Theme.text
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 15
                                    }
                                    MouseArea {
                                        id: removeMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            removeConfirm.source = listChip.modelData.source
                                            removeConfirm.name = listChip.modelData.name
                                            removeConfirm.visible = true
                                        }
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: I18n.tr("Senderliste ") + listChip.modelData.name + I18n.tr(" entfernen")
                                }
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: I18n.tr("Senderliste ") + modelData.name
                        }
                    }
                }

                // Rückfrage vor dem Entfernen
                Row {
                    id: removeConfirm
                    property string source: ""
                    property string name: ""
                    visible: false
                    width: parent.width
                    spacing: 8
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 230
                        elide: Text.ElideRight
                        text: I18n.tr("„%1“ entfernen? Ihre Sender verschwinden aus der Senderliste.").arg(removeConfirm.name)
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                    }
                    CButton {
                        text: I18n.tr("Entfernen")
                        danger: true
                        onClicked: {
                            iptv.removeList(removeConfirm.source)
                            removeConfirm.visible = false
                        }
                    }
                    CButton { text: I18n.tr("Abbrechen"); onClicked: removeConfirm.visible = false }
                }

                Row {
                    id: sourceEdit
                    visible: false
                    width: parent.width
                    spacing: 8
                    TextField {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: sourceField
                        width: parent.width - 220
                        height: 36
                        leftPadding: 12
                        placeholderText: "https://…/senderliste.m3u"
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        selectByMouse: true
                        background: Rectangle { radius: 10; color: Theme.ground; border.color: Theme.accent; border.width: 1 }
                        Keys.onReturnPressed: applySource.clicked()
                        Accessible.name: I18n.tr("Adresse der Senderliste")
                    }
                    CButton {
                        id: applySource
                        text: I18n.tr("Hinzufügen")
                        primary: true
                        enabled: sourceField.text.trim().length > 0
                        onClicked: {
                            iptv.setSource(sourceField.text)
                            sourceEdit.visible = false
                        }
                    }
                    CButton { text: I18n.tr("Abbrechen"); onClicked: sourceEdit.visible = false }
                }

                // EPG-Adresse (XMLTV) für Sender, die nicht öffentlich-rechtlich sind
                Column {
                    id: epgEdit
                    visible: false
                    width: parent.width
                    spacing: 6
                    Text {
                        width: parent.width
                        wrapMode: Text.WordWrap
                        text: I18n.tr("Programm für ARD, ZDF und die Dritten kommt automatisch. Für andere Sender kannst du hier einen Programmführer im XMLTV-Format eintragen (Adresse oder Datei, auch .xml.gz) – Listen, die selbst einen mitbringen (url-tvg), werden ebenfalls genutzt.")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                    }
                    Row {
                        width: parent.width
                        spacing: 8
                        TextField {
                            GibeonT.ContextMenu.menu: CTextMenu {}
                            id: epgField
                            width: parent.width - 220
                            height: 36
                            leftPadding: 12
                            placeholderText: "https://…/epg.xml.gz"
                            placeholderTextColor: Theme.textMuted
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            selectByMouse: true
                            background: Rectangle { radius: 10; color: Theme.ground; border.color: Theme.accent; border.width: 1 }
                            Keys.onReturnPressed: epgApply.clicked()
                            Accessible.name: I18n.tr("Adresse des Programmführers")
                        }
                        CButton {
                            id: epgApply
                            text: I18n.tr("Übernehmen")
                            primary: true
                            onClicked: { iptv.setEpgUrl(epgField.text); epgEdit.visible = false }
                        }
                        CButton { text: I18n.tr("Abbrechen"); onClicked: epgEdit.visible = false }
                    }
                }

                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: I18n.tr("„Gibeon TV APK bauen“ legt die Fire-TV-/Android-App mit genau dieser Senderliste als GibeonTV.apk in deinen persönlichen Ordner. Alle Listen ergeben eine gemeinsame Senderliste – doppelte Sender werden nur einmal übernommen. Sendeplatz ändern: auf die Nummer klicken oder ▲ ▼. Sender löschen: ×. M3U-Dateien (.m3u, .m3u8) kannst du auch einfach hierher ziehen.")
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                }
            }
        }
    }
    }

    // ---- Sender löschen (Entf oder ×): Rückfrage, Enter oder Klick bestätigt -------------
    ConfirmDialog {
        id: deleteAsk
        objectName: "iptvDeleteAsk"
        property string key: ""
        danger: true
        text: I18n.tr("Der Sender verschwindet aus deiner Senderliste – auch nach dem Aktualisieren. Unten unter „gelöschte wiederherstellen“ holst du ihn zurück.")
        confirmText: I18n.tr("Löschen")
        onConfirmed: {
            const row = channels.currentIndex
            iptv.removeChannel(key)
            channels.currentIndex = Math.min(row, channels.count - 1)
            channels.forceActiveFocus()
        }
        onClosed: channels.forceActiveFocus()
    }

    // ---- M3U-Datei laden ----------------------------------------------------------------
    FilePicker {
        id: m3uPicker
        mode: "open"
        title: I18n.tr("M3U-Senderliste laden")
        acceptText: I18n.tr("Laden")
        nameFilters: ["*.m3u", "*.m3u8", "*.M3U", "*.M3U8"]
        startFolder: StandardPaths.writableLocation(StandardPaths.DownloadLocation)
        onAccepted: (url) => iptv.importFile(url.toString())
    }

    // Hineinziehen aus dem Dateimanager
    DropArea {
        id: drop
        anchors.fill: parent
        keys: ["text/uri-list"]
        function m3uUrls(urls) {
            return Array.from(urls).map(u => u.toString()).filter(u => /\.m3u8?$/i.test(u) && u.startsWith("file:"))
        }
        onEntered: (ev) => ev.accepted = m3uUrls(ev.urls).length > 0
        onDropped: (ev) => {
            const urls = m3uUrls(ev.urls)
            for (const u of urls)
                iptv.importFile(u)
            if (urls.length)
                ev.acceptProposedAction()
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 12
        visible: drop.containsDrag
        radius: 18
        color: Qt.rgba(143 / 255, 179 / 255, 255 / 255, 0.12)
        border.color: Theme.accent
        border.width: 2
        Text {
            anchors.centerIn: parent
            text: I18n.tr("M3U-Senderliste hier loslassen")
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 18
            font.bold: true
        }
    }
}
