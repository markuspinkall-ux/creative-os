import QtQuick
import Creative

// Tray-Kapsel in der Taskleiste (Vorschlag „B · Kapsel“):
//  - zugeklappt: eine Glas-Kapsel mit drei Mini-Symbolen und „+N“ – Klick klappt auf
//  - aufgeklappt: alle Tray-Symbole in der Kapsel, rechts ein Knopf zum Zuklappen
// Der Zustand wird gemerkt (shell.trayOffen). Dahinter der Papierkorb als eigene Kapsel:
// leer ein runder Knopf, voll mit der Anzahl der Dateien; Dateien lassen sich darauf ziehen.
Row {
    id: root
    property string screenName
    // Tray steht oben (Systemsteuerung › Darstellung › Systemtray): dann hier nur der Papierkorb
    property bool trayZeigen: true
    // Schmaler Monitor: eigener Auf/Zu-Zustand (startet zugeklappt), der Papierkorb steckt im „⋯“
    property bool schmal: false
    property bool lokalOffen: false
    function setOffen(an) { if (root.schmal) root.lokalOffen = an; else shell.setTrayOffen(an) }
    spacing: 8

    readonly property bool offen: schmal ? lokalOffen : shell.trayOffen
    readonly property int nachrichten: messenger.available ? messenger.unread + messenger.requests.length : 0
    readonly property bool neues: notices.unread > 0 || nachrichten > 0

    // Alle Symbole, die der aufgeklappte Tray zeigt (für „+N“)
    readonly property int alleSymbole: 5 + (printers.available ? 1 : 0) + trayApps.items.length
                                       + (messenger.available ? 1 : 0) + (broadcast.available ? 1 : 0)
                                       + (deckTray.available ? 1 : 0)

    // Die drei Mini-Symbole: Neues rückt nach vorn, sonst Netzwerk, Ton, Glocke
    readonly property var mini: {
        const netz = network.wired ? "wired" : (network.connected ? "wifi" : "wifi-off")
        const ton = audioOutput.muted || audioOutput.value === 0 ? "volume-off" : "volume"
        const glocke = notices.dnd ? "bell-off" : "bell"
        const liste = []
        if (notices.unread > 0) liste.push(glocke)
        if (nachrichten > 0) liste.push("chat")
        for (const n of [netz, ton, glocke])
            if (liste.length < 3 && liste.indexOf(n) < 0) liste.push(n)
        return liste
    }

    // ---- Tray-Kapsel ----
    Item {
        id: kapsel
        objectName: "trayKapsel"
        visible: root.trayZeigen
        anchors.verticalCenter: parent.verticalCenter
        height: 36
        width: root.offen ? offenRow.implicitWidth + 12 : zuRow.implicitWidth + 18
        clip: true
        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: !root.offen && zuMaus.containsMouse ? Theme.tint(0.11) : Theme.tint(0.07)
            border.width: 1
            border.color: Theme.tint(0.10)
        }

        // zugeklappt
        Row {
            id: zuRow
            visible: !root.offen
            anchors.verticalCenter: parent.verticalCenter
            x: 6
            spacing: 8
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: -6
                Repeater {
                    model: root.mini
                    delegate: Rectangle {
                        width: 26; height: 26; radius: 13
                        color: Theme.raised
                        border.width: 2
                        border.color: Theme.surface
                        SvgIcon { anchors.centerIn: parent; name: modelData; size: 14 }
                    }
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.alleSymbole > 3
                text: "+" + (root.alleSymbole - 3)
                color: Theme.accent
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
        }
        // Punkt oben rechts: es gibt neue Mitteilungen oder Nachrichten
        Rectangle {
            visible: !root.offen && root.neues
            anchors.right: parent.right; anchors.top: parent.top
            anchors.rightMargin: 4; anchors.topMargin: 3
            width: 8; height: 8; radius: 4
            color: Theme.flame
        }
        MouseArea {
            id: zuMaus
            visible: !root.offen
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: { shell.noteScreen(root.screenName); root.setOffen(true) }
        }

        // aufgeklappt
        Row {
            id: offenRow
            visible: root.offen
            anchors.verticalCenter: parent.verticalCenter
            x: 8
            spacing: 6
            TrayIcons {
                anchors.verticalCenter: parent.verticalCenter
                screenName: root.screenName
            }
            Rectangle {
                id: zuKnopf
                anchors.verticalCenter: parent.verticalCenter
                width: 28; height: 28; radius: 14
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, zuKnopfMaus.containsMouse ? 0.28 : 0.18)
                SvgIcon { anchors.centerIn: parent; name: "chevron-left"; size: 14; rotation: 180 }
                MouseArea {
                    id: zuKnopfMaus
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.setOffen(false)
                }
                Accessible.role: Accessible.Button
                Accessible.name: I18n.tr("Tray zuklappen")
                Accessible.onPressAction: root.setOffen(false)
            }
        }

        Accessible.role: root.offen ? Accessible.Grouping : Accessible.Button
        Accessible.name: root.offen ? I18n.tr("Systemtray")
                                    : I18n.tr("Tray aufklappen") + (root.neues ? I18n.tr(", es gibt Neues") : "")
        Accessible.onPressAction: if (!root.offen) root.setOffen(true)
    }

    // ---- Papierkorb ----
    Item {
        id: korb
        objectName: "papierkorb"
        visible: !root.schmal
        anchors.verticalCenter: parent.verticalCenter
        height: 36
        width: trash.full ? korbRow.implicitWidth + 22 : 36
        readonly property bool ziel: ablage.containsDrag

        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: korb.ziel ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.26)
                 : trash.full ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, korbMaus.containsMouse || shell.trashMenuOpenOn === root.screenName ? 0.22 : 0.14)
                 : (korbMaus.containsMouse || shell.trashMenuOpenOn === root.screenName ? Theme.tint(0.11) : Theme.tint(0.07))
            border.width: korb.ziel ? 2 : 0
            border.color: Theme.accent
        }
        Row {
            id: korbRow
            anchors.centerIn: parent
            spacing: 6
            SvgIcon {
                anchors.verticalCenter: parent.verticalCenter
                name: trash.full ? "trash-full" : "trash"
                size: 17
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: trash.full
                text: trash.count > 999 ? "999+" : trash.count
                color: Theme.accent
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
        }
        MouseArea {
            id: korbMaus
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: Qt.PointingHandCursor
            onClicked: { shell.noteScreen(root.screenName); shell.toggleTrashMenu(root.screenName) }
        }
        DropArea {
            id: ablage
            anchors.fill: parent
            onEntered: (drag) => { if (!drag.hasUrls) drag.accepted = false }
            onDropped: (drop) => {
                if (!drop.hasUrls) return
                trash.wegwerfen(drop.urls)
                drop.acceptProposedAction()
            }
        }
        Accessible.role: Accessible.Button
        Accessible.name: trash.full ? I18n.tr("Papierkorb, ") + trash.count + I18n.tr(" Elemente") : I18n.tr("Papierkorb, leer")
        Accessible.onPressAction: shell.toggleTrashMenu(root.screenName)
    }
}
