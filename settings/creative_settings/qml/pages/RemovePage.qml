import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

// Software entfernen – wie „Programme deinstallieren“ bei Windows: alles, was nachträglich installiert
// wurde (Apps aus „Software“, zusätzliche Systempakete). Was Gibeon OS selbst mitbringt, steht hier nicht.
SettingsPage {
    id: root

    readonly property string needle: search.text.trim().toLowerCase()
    readonly property var shown: softwareRemoval.items.filter(a => !needle || (a.name + " " + a.id).toLowerCase().indexOf(needle) >= 0)
    Component.onCompleted: softwareRemoval.refresh()

    PageHeader {
        title: I18n.tr("Software entfernen")
        subtitle: I18n.tr("Programme, die du nachträglich installiert hast – Gibeon OS selbst bleibt unangetastet")
        CButton { text: I18n.tr("Aktualisieren"); enabled: !softwareRemoval.loading; onClicked: softwareRemoval.refresh() }
    }

    Card {
        Item {
            width: parent.width
            height: 64
            Rectangle {
                width: 48; height: 48; radius: 14
                anchors.verticalCenter: parent.verticalCenter
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.15)
                SvgIcon { anchors.centerIn: parent; name: "trash"; size: 22 }
            }
            Column {
                x: 64
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3
                Text {
                    text: softwareRemoval.loading ? I18n.tr("Wird gesucht …")
                          : softwareRemoval.items.length === 1 ? I18n.tr("1 Programm installiert")
                          : I18n.tr("%1 Programme installiert").arg(softwareRemoval.items.length)
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true
                }
                Text {
                    width: root.width - 160
                    wrapMode: Text.WordWrap
                    text: softwareRemoval.message || I18n.tr("Apps und eigene Programme verschwinden sofort. Systempakete sind nach dem nächsten Neustart weg.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
            }
        }
        Item { width: 1; height: 10 }
        Rectangle {
            width: parent.width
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
                placeholderText: I18n.tr("Programm suchen")
                placeholderTextColor: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 13
                background: null
            }
        }
        Item { width: 1; height: 6 }
    }

    Card {
        title: I18n.tr("Installierte Programme")
        subtitle: I18n.tr("Nach Namen sortiert")
        Text {
            visible: !softwareRemoval.loading && root.shown.length === 0
            width: parent.width
            topPadding: 6
            bottomPadding: 10
            wrapMode: Text.WordWrap
            text: softwareRemoval.items.length === 0 ? I18n.tr("Du hast noch keine zusätzlichen Programme installiert. Neue Apps gibt es in „Software“.")
                                                     : I18n.tr("Kein Programm passt zur Suche.")
            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
        }
        Repeater {
            model: root.shown
            delegate: Item {
                id: zeile
                required property var modelData
                required property int index
                width: parent.width
                height: 62
                Rectangle {
                    anchors.fill: parent
                    anchors.topMargin: 2; anchors.bottomMargin: 2
                    radius: 12
                    color: zeileMouse.containsMouse ? Theme.hover : "transparent"
                }
                MouseArea { id: zeileMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                Rectangle {
                    id: symbol
                    x: 8
                    anchors.verticalCenter: parent.verticalCenter
                    width: 40; height: 40; radius: 11
                    color: Theme.tint(0.05)
                    // eigene Programme: Symbolname aus dem Startmenü-Eintrag
                    readonly property string bild: zeile.modelData.icon !== "" ? zeile.modelData.icon
                        : (zeile.modelData.iconName ? iconFiles.app(zeile.modelData.iconName) : "")
                    Image {
                        id: bildIcon
                        anchors.centerIn: parent
                        visible: symbol.bild !== "" && status !== Image.Error
                        width: 30; height: 30
                        sourceSize: Qt.size(60, 60)
                        source: symbol.bild
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                    }
                    SvgIcon {
                        anchors.centerIn: parent; visible: !bildIcon.visible; size: 20
                        name: zeile.modelData.kind === "paket" ? "archive" : zeile.modelData.kind === "eigen" ? "grid" : "store"
                    }
                }
                Column {
                    anchors.left: symbol.right
                    anchors.leftMargin: 14
                    anchors.right: knopf.left
                    anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 3
                    Text {
                        width: parent.width
                        text: zeile.modelData.name
                        elide: Text.ElideRight
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true
                    }
                    Text {
                        width: parent.width
                        elide: Text.ElideRight
                        text: [zeile.modelData.source, zeile.modelData.version, zeile.modelData.size].filter(t => t).join("  ·  ")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                }
                CButton {
                    id: knopf
                    anchors.right: parent.right
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    text: softwareRemoval.busy === zeile.modelData.id ? I18n.tr("Wird entfernt …") : I18n.tr("Deinstallieren")
                    enabled: softwareRemoval.busy === ""
                    onClicked: { entfernenDialog.app = zeile.modelData; entfernenDialog.open() }
                }
                Divider {
                    visible: zeile.index < root.shown.length - 1
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.leftMargin: 62
                }
            }
        }
    }

    ConfirmDialog {
        id: entfernenDialog
        property var app
        danger: true
        title: app ? I18n.tr("„%1“ deinstallieren?").arg(app.name) : ""
        text: !app ? "" : app.kind === "eigen"
              ? (app.files ? I18n.tr("Der Startmenü-Eintrag und das Programm werden gelöscht:") + "\n" + app.files
                           : I18n.tr("Der Startmenü-Eintrag wird gelöscht."))
              : app.kind === "paket"
              ? I18n.tr("Das Systempaket wird beim nächsten Neustart entfernt. Programme, die es brauchen, laufen danach nicht mehr. Zum Bestätigen fragt das System nach deinem Passwort.")
              : app.scope === "system"
              ? I18n.tr("Die App wird für alle Konten entfernt. Zum Bestätigen fragt das System nach deinem Passwort. Deine Dateien bleiben erhalten.")
              : I18n.tr("Die App wird entfernt. Deine Dateien bleiben erhalten.")
        confirmText: I18n.tr("Deinstallieren")
        onConfirmed: if (app) softwareRemoval.remove(app.kind, app.id, app.scope, app.name)
    }
}
