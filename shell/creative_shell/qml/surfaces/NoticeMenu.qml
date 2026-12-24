import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Benachrichtigungscenter (Glocke in der Taskleiste): alle Meldungen nach Quelle – E-Mail, Discord,
// WhatsApp, Andere –, „Nicht stören“ und pro Quelle: stumm, im Hintergrund empfangen.
Item {
    id: root
    readonly property string place: Window.window ? Window.window.placement : ""
    readonly property bool atTop: place === "topleft" || place === "topright"
    property string screenName
    property bool showSources: false
    focus: true
    Keys.onEscapePressed: shell.closePopups()
    function opened() { root.forceActiveFocus(); root.showSources = false; notices.markRead() }
    MouseArea { anchors.fill: parent; onClicked: shell.closePopups() }

    // Gruppen in fester Reihenfolge, nur die mit Einträgen
    readonly property var groups: {
        const order = [["mail", I18n.tr("E-Mail"), "creative-mail"], ["discord", "Discord", "discord"],
                       ["whatsapp", "WhatsApp", "creative-whatsapp"], ["andere", I18n.tr("Andere"), ""]]
        const out = []
        for (const g of order) {
            const list = notices.items.filter((e) => e.quelle === g[0])
            if (list.length) out.push({ key: g[0], name: g[1], icon: g[2], items: list })
        }
        return out
    }

    // Gibeon-Symbole für die Quellen (einfarbig wie im Tray)
    component QuellIcon: SvgIcon {
        property string quelle
        name: ({ mail: "mail", discord: "discord", whatsapp: "whatsapp" })[quelle] || "bell"
        size: 18
    }

    Rectangle {
        anchors.left: root.place === "topleft" ? parent.left : undefined
        anchors.leftMargin: 10
        anchors.right: root.place === "topleft" ? undefined : parent.right
        anchors.rightMargin: root.place === "topright" ? 10 : 24
        anchors.top: root.atTop ? parent.top : undefined
        anchors.topMargin: 6
        anchors.bottom: root.atTop ? undefined : parent.bottom
        anchors.bottomMargin: 10
        width: 400; height: Math.min(parent.height - 10, content.implicitHeight + 36)
        radius: Theme.radiusMenu; color: Theme.surface; border.color: Theme.hairline
        MouseArea { anchors.fill: parent }

        Flickable {
            id: flick
            anchors.fill: parent; anchors.margins: 18
            contentHeight: content.implicitHeight; clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}

            Column {
                id: content
                width: flick.width; spacing: 12

                // Kopf: Titel, Nicht stören, Einstellungen
                Item {
                    width: parent.width; height: 40
                    Row {
                        spacing: 10; anchors.verticalCenter: parent.verticalCenter
                        SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: notices.dnd ? "bell-off" : "bell"; size: 20 }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            Text { text: I18n.tr("Benachrichtigungen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
                            Text {
                                text: notices.dnd ? I18n.tr("Nicht stören ist an – Meldungen landen nur hier")
                                                  : (notices.items.length ? I18n.tr("%1 Meldungen").replace("%1", notices.items.length)
                                                                          : I18n.tr("Keine neuen Meldungen"))
                                color: notices.dnd ? Theme.accent : Theme.textMuted
                                font.family: Theme.fontFamily; font.pixelSize: 12
                            }
                        }
                    }
                    Rectangle {
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        width: 34; height: 34; radius: 10
                        color: gearMouse.containsMouse || root.showSources ? Theme.hover : "transparent"
                        SvgIcon { anchors.centerIn: parent; name: "settings"; size: 17 }
                        MouseArea { id: gearMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.showSources = !root.showSources }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Einstellungen der Benachrichtigungen")
                    }
                }

                // Nicht stören
                Rectangle {
                    width: parent.width; height: 48; radius: 12; color: Theme.subtle
                    Text {
                        x: 14; anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Nicht stören"); color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                    }
                    CSwitch {
                        anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                        checked: notices.dnd
                        label: I18n.tr("Nicht stören")
                        onToggled: (v) => notices.setDnd(v)
                    }
                }

                // ---- Quellen: E-Mail, Discord, WhatsApp ------------------------------------------
                Column {
                    visible: root.showSources
                    width: parent.width; spacing: 8
                    Text {
                        width: parent.width; wrapMode: Text.WordWrap
                        text: I18n.tr("Damit Nachrichten auch bei geschlossenem Fenster ankommen, muss die App im Hintergrund laufen.")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                    Repeater {
                        model: notices.sources
                        delegate: Rectangle {
                            required property var modelData
                            width: content.width; height: srcCol.implicitHeight + 20; radius: 12
                            color: Theme.subtle
                            QuellIcon { x: 14; y: 14; quelle: modelData.key }
                            Column {
                                id: srcCol
                                x: 46; y: 10; width: parent.width - 58; spacing: 6
                                Item {
                                    width: parent.width; height: 24
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: I18n.tr(modelData.name); color: Theme.text
                                        font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                                    }
                                    Row {
                                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        spacing: 8
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: I18n.tr("Melden"); color: Theme.textMuted
                                            font.family: Theme.fontFamily; font.pixelSize: 12
                                        }
                                        CSwitch {
                                            checked: !modelData.muted
                                            label: I18n.tr("Meldungen von %1").replace("%1", I18n.tr(modelData.name))
                                            onToggled: (v) => notices.setMuted(modelData.key, !v)
                                        }
                                    }
                                }
                                // E-Mail: Konto aus Mail im Hintergrund prüfen
                                Item {
                                    visible: modelData.key === "mail" && modelData.ready
                                    width: parent.width; height: 24
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: parent.width - 60; elide: Text.ElideRight
                                        text: I18n.tr("Postfach alle 2 Minuten prüfen"); color: Theme.text
                                        font.family: Theme.fontFamily; font.pixelSize: 12
                                    }
                                    CSwitch {
                                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        checked: modelData.background
                                        label: I18n.tr("Postfach alle 2 Minuten prüfen")
                                        onToggled: (v) => notices.setMailCheck(v)
                                    }
                                }
                                Row {
                                    visible: modelData.key === "mail" && !modelData.ready
                                    spacing: 8
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: I18n.tr("Noch kein Konto in Mail"); color: Theme.textMuted
                                        font.family: Theme.fontFamily; font.pixelSize: 12
                                    }
                                    CButton { height: 28; text: I18n.tr("Mail öffnen"); onClicked: { shell.closePopups(); notices.openApp("mail") } }
                                }
                                // Discord, WhatsApp: mit dem PC starten
                                Item {
                                    visible: modelData.key !== "mail" && modelData.installed
                                    width: parent.width; height: 24
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: parent.width - 60; elide: Text.ElideRight
                                        text: I18n.tr("Mit dem PC starten (im Hintergrund)"); color: Theme.text
                                        font.family: Theme.fontFamily; font.pixelSize: 12
                                    }
                                    CSwitch {
                                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        checked: modelData.background
                                        label: I18n.tr("%1 mit dem PC starten").replace("%1", modelData.name)
                                        onToggled: (v) => notices.setAutostart(modelData.key, v)
                                    }
                                }
                                // Discord: komplett stumm (auch Sprachchat) – gegen das Gedudel
                                Item {
                                    visible: modelData.key === "discord" && modelData.installed
                                    width: parent.width; height: tonHinweis.visible ? 40 : 24
                                    Column {
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: parent.width - 60; spacing: 1
                                        Text {
                                            width: parent.width; elide: Text.ElideRight
                                            text: I18n.tr("Discord stumm"); color: Theme.text
                                            font.family: Theme.fontFamily; font.pixelSize: 12
                                        }
                                        Text {
                                            id: tonHinweis
                                            visible: modelData.tonAus
                                            width: parent.width; elide: Text.ElideRight
                                            text: I18n.tr("Kein Ton – auch kein Sprachchat"); color: Theme.textMuted
                                            font.family: Theme.fontFamily; font.pixelSize: 11
                                        }
                                    }
                                    CSwitch {
                                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        checked: modelData.tonAus
                                        label: I18n.tr("Discord stumm")
                                        onToggled: (v) => notices.setTonAus("discord", v)
                                    }
                                }
                                Text {
                                    visible: modelData.key !== "mail" && !modelData.installed
                                    text: I18n.tr("Nicht installiert"); color: Theme.textMuted
                                    font.family: Theme.fontFamily; font.pixelSize: 12
                                }
                            }
                        }
                    }
                }

                // ---- Meldungen nach Quelle ------------------------------------------------------
                Column {
                    visible: !root.showSources
                    width: parent.width; spacing: 14

                    Column {
                        visible: root.groups.length === 0
                        width: parent.width; spacing: 6; topPadding: 26; bottomPadding: 26
                        SvgIcon { anchors.horizontalCenter: parent.horizontalCenter; name: "bell"; size: 30; opacity: 0.4 }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: I18n.tr("Alles gelesen"); color: Theme.textMuted
                            font.family: Theme.fontFamily; font.pixelSize: 13
                        }
                    }

                    Repeater {
                        model: root.groups
                        delegate: Column {
                            id: grp
                            required property var modelData
                            width: content.width; spacing: 6
                            Item {
                                width: parent.width; height: 26
                                Row {
                                    spacing: 8; anchors.verticalCenter: parent.verticalCenter
                                    QuellIcon { anchors.verticalCenter: parent.verticalCenter; quelle: grp.modelData.key; size: 15 }
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: grp.modelData.name + "  ·  " + grp.modelData.items.length
                                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true
                                        font.capitalization: Font.AllUppercase
                                    }
                                }
                                Text {
                                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                    text: I18n.tr("Löschen"); color: clearMouse.containsMouse ? Theme.accent : Theme.textMuted
                                    font.family: Theme.fontFamily; font.pixelSize: 12
                                    MouseArea { id: clearMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: notices.clearAll(grp.modelData.key) }
                                }
                            }
                            Repeater {
                                model: grp.modelData.items.slice(0, 8)
                                delegate: Rectangle {
                                    id: card
                                    required property var modelData
                                    width: content.width; height: cardCol.implicitHeight + 20; radius: 12
                                    color: cardMouse.containsMouse ? Theme.hover : Theme.subtle
                                    border.color: modelData.gelesen ? "transparent" : Theme.hairline
                                    MouseArea {
                                        id: cardMouse
                                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: { shell.closePopups(); notices.open(card.modelData.id) }
                                    }
                                    Rectangle {      // ungelesen: Punkt in der Akzentfarbe
                                        visible: !card.modelData.gelesen
                                        x: 8; y: 16; width: 6; height: 6; radius: 3; color: Theme.accent
                                    }
                                    Column {
                                        id: cardCol
                                        x: 20; y: 10; width: parent.width - 58; spacing: 3
                                        Row {
                                            width: parent.width; spacing: 6
                                            Text {
                                                width: parent.width - when.implicitWidth - 6; elide: Text.ElideRight
                                                text: card.modelData.summary || card.modelData.appName
                                                color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                                            }
                                            Text {
                                                id: when
                                                text: card.modelData.zeitText
                                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                            }
                                        }
                                        Text {
                                            visible: text !== ""
                                            width: parent.width; maximumLineCount: 2; wrapMode: Text.WordWrap; elide: Text.ElideRight
                                            text: card.modelData.body; textFormat: Text.PlainText
                                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                                        }
                                        Text {
                                            visible: grp.modelData.key === "andere"
                                            text: card.modelData.appName
                                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                        }
                                    }
                                    Rectangle {
                                        anchors.right: parent.right; anchors.rightMargin: 8; y: 8
                                        width: 26; height: 26; radius: 8
                                        color: xMouse.containsMouse ? Theme.hover : "transparent"
                                        visible: cardMouse.containsMouse || xMouse.containsMouse
                                        SvgIcon { anchors.centerIn: parent; name: "close"; size: 13 }
                                        MouseArea { id: xMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: notices.remove(card.modelData.id) }
                                        Accessible.role: Accessible.Button
                                        Accessible.name: I18n.tr("Meldung entfernen")
                                    }
                                }
                            }
                            Text {
                                visible: grp.modelData.items.length > 8
                                text: I18n.tr("und %1 weitere").replace("%1", grp.modelData.items.length - 8)
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                            }
                        }
                    }

                    CButton {
                        visible: root.groups.length > 0
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: I18n.tr("Alle löschen")
                        onClicked: notices.clearAll("")
                    }
                }
            }
        }
    }
}
