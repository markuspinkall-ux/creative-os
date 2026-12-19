import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

// Apps – alle installierten Programme (auch die von Gibeon OS) mit Schieberegler:
// aus = sofort raus aus dem Startmenü, an = wieder drin.
SettingsPage {
    id: root

    property string filter: "alle"          // „alle“, „aktiv“, „aus“
    readonly property string needle: search.text.trim().toLowerCase()

    function matches(app) {
        if (filter === "aktiv" && !app.enabled) return false
        if (filter === "aus" && app.enabled) return false
        if (!needle) return true
        return (app.name + " " + app.comment + " " + I18n.tr(app.category)).toLowerCase().indexOf(needle) >= 0
    }
    readonly property var own: apps.apps.filter(a => a.own && matches(a))
    readonly property var others: apps.apps.filter(a => !a.own && matches(a))

    PageHeader {
        title: I18n.tr("Apps")
        subtitle: I18n.tr("Alle installierten Apps – ausgeschaltete Apps verschwinden sofort aus dem Startmenü")
    }

    // ---- Übersicht, Suche und Filter --------------------------------------------------------
    Card {
        Item {
            width: parent.width
            height: 64
            Rectangle {
                width: 48; height: 48; radius: 14
                anchors.verticalCenter: parent.verticalCenter
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.15)
                SvgIcon { anchors.centerIn: parent; name: "grid"; size: 22 }
            }
            Column {
                x: 64
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3
                Text {
                    text: I18n.tr("%1 von %2 Apps im Startmenü").arg(apps.enabledCount).arg(apps.apps.length)
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true
                }
                Text {
                    text: I18n.tr("Ausgeschaltete Apps bleiben installiert und lassen sich jederzeit wieder einschalten.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
            }
        }
        Item { width: 1; height: 10 }
        Row {
            width: parent.width
            spacing: 10
            Rectangle {
                width: parent.width - chips.width - 10
                height: 36
                radius: 10
                color: Theme.ground
                border.color: search.activeFocus ? Theme.accent : "transparent"
                SvgIcon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 14 }
                TextField {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: search
                    anchors.fill: parent
                    leftPadding: 34
                    color: Theme.text
                    placeholderText: I18n.tr("App suchen")
                    placeholderTextColor: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    background: null
                }
            }
            // Filter als Segment-Leiste
            Rectangle {
                id: chips
                height: 36
                width: chipRow.width + 8
                radius: 10
                color: Theme.ground
                Row {
                    id: chipRow
                    x: 4
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Repeater {
                        model: [{ k: "alle", t: I18n.tr("Alle") }, { k: "aktiv", t: I18n.tr("Eingeschaltet") },
                                { k: "aus", t: I18n.tr("Ausgeschaltet") }]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool on: root.filter === modelData.k
                            height: 28
                            width: chipText.implicitWidth + 24
                            radius: 8
                            color: on ? Theme.accent : (chipMouse.containsMouse ? Theme.hover : "transparent")
                            Behavior on color { ColorAnimation { duration: 140 } }
                            Text {
                                id: chipText
                                anchors.centerIn: parent
                                text: modelData.t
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
                                onClicked: root.filter = modelData.k
                            }
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: modelData.t
                            Accessible.checked: on
                        }
                    }
                }
            }
        }
        Item { width: 1; height: 6 }
    }

    Card {
        visible: root.own.length > 0
        title: I18n.tr("Apps von Gibeon OS")
        subtitle: I18n.tr("Die hauseigenen Programme")
        Repeater {
            model: root.own
            delegate: AppRow {
                required property var modelData
                required property int index
                app: modelData
                last: index === root.own.length - 1
            }
        }
    }

    Card {
        visible: root.others.length > 0
        title: I18n.tr("Weitere Apps") + "  ★"
        subtitle: I18n.tr("Installierte Programme anderer Hersteller, z. B. Flatpak-Apps oder selbst angelegte Verknüpfungen")
        Repeater {
            model: root.others
            delegate: AppRow {
                required property var modelData
                required property int index
                app: modelData
                last: index === root.others.length - 1
            }
        }
    }

    Card {
        visible: root.own.length === 0 && root.others.length === 0
        SettingRow {
            label: apps.apps.length ? I18n.tr("Keine passende App gefunden") : I18n.tr("Apps werden gesucht …")
            hint: apps.apps.length ? I18n.tr("Anderen Suchbegriff oder Filter wählen") : ""
            last: true
        }
    }

    // Ausgeblendete Apps (früher unter Darstellung): zuerst nur der erste Eintrag; beim Drüberfahren
    // (oder Klick auf „weitere“) klappt die Karte auf und bleibt offen, solange die Seite offen ist.
    property bool hiddenOpen: false

    Card {
        title: I18n.tr("Ausgeblendete Apps")
        subtitle: I18n.tr("Apps, die du im Startmenü per Rechtsklick › „Aus Startmenü entfernen“ ausgeblendet hast")
        HoverHandler {
            onHoveredChanged: if (hovered && look.hiddenApps.length > 1) root.hiddenOpen = true
        }
        Repeater {
            model: look.hiddenApps
            delegate: SettingRow {
                required property var modelData
                required property int index
                visible: index === 0 || root.hiddenOpen
                label: modelData.name
                hint: I18n.tr("Ausgeblendet")
                last: root.hiddenOpen ? index === look.hiddenApps.length - 1
                                         : look.hiddenApps.length === 1
                CButton {
                    text: I18n.tr("Wieder anzeigen")
                    onClicked: { look.showInStartMenu(modelData.desktopId); apps.refresh() }
                }
            }
        }
        SettingRow {
            visible: !root.hiddenOpen && look.hiddenApps.length > 1
            label: "+ " + (look.hiddenApps.length - 1) + (look.hiddenApps.length === 2 ? I18n.tr(" weitere App") : I18n.tr(" weitere Apps"))
            hint: I18n.tr("Mit der Maus drüberfahren, um alle zu sehen")
            last: true
            CButton { text: I18n.tr("Alle zeigen"); onClicked: root.hiddenOpen = true }
        }
        SettingRow {
            visible: look.hiddenApps.length === 0
            label: I18n.tr("Keine ausgeblendeten Apps")
            hint: I18n.tr("Alle Apps erscheinen im Startmenü")
            last: true
        }
    }

    // Schalter hier aus/an = App im Startmenü aus-/eingeblendet – Liste unten mitziehen
    Connections { target: apps; function onChanged() { look.refreshHiddenApps() } }
    Component.onCompleted: { apps.refresh(); look.refreshHiddenApps() }
}
