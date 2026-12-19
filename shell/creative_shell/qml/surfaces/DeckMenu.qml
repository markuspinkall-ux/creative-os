import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Deck direkt am Tray (wie Lautstärke und Bluetooth): verbundene Stream Decks und Helligkeit.
// Tasten einrichten geht im Editor – „Als Fenster öffnen“.
Item {
    id: root
    readonly property string place: Window.window ? Window.window.placement : ""
    readonly property bool atTop: place === "topleft" || place === "topright"
    property string screenName
    focus: true
    Keys.onEscapePressed: shell.closePopups()
    function opened() { root.forceActiveFocus() }
    MouseArea { anchors.fill: parent; onClicked: shell.closePopups() }

    Rectangle {
        anchors.left: root.place === "topleft" ? parent.left : undefined
        anchors.leftMargin: 10
        anchors.right: root.place === "topleft" ? undefined : parent.right
        anchors.rightMargin: root.place === "topright" ? 10 : 24
        anchors.top: root.atTop ? parent.top : undefined
        anchors.topMargin: 6
        anchors.bottom: root.atTop ? undefined : parent.bottom
        anchors.bottomMargin: 10
        width: 360; height: Math.min(parent.height - 10, content.implicitHeight + 36)
        radius: Theme.radiusMenu; color: Theme.surface; border.color: Theme.hairline
        MouseArea { anchors.fill: parent }

        Column {
            id: content
            x: 18; y: 18
            width: parent.width - 36; spacing: 12

            Row {
                spacing: 10
                SvgIcon { name: "deck"; size: 20; anchors.verticalCenter: parent.verticalCenter }
                Text { anchors.verticalCenter: parent.verticalCenter; text: "Deck"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: deckTray.connected ? I18n.tr("Deine Tasten sind bereit.")
                                         : I18n.tr("Kein Stream Deck verbunden – einfach einstecken, Deck erkennt es von selbst.")
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
            }
            Repeater {
                model: deckTray.devices
                delegate: Rectangle {
                    required property string modelData
                    width: content.width; height: 48; radius: 12; color: Theme.subtle
                    Row {
                        x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                        SvgIcon { name: "deck"; size: 18; anchors.verticalCenter: parent.verticalCenter }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: modelData; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                    }
                    Text {
                        anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                        text: I18n.tr("Verbunden"); color: Theme.ok; font.family: Theme.fontFamily; font.pixelSize: 11
                    }
                }
            }
            Column {
                width: parent.width; spacing: 6
                Text { text: I18n.tr("Helligkeit der Tasten"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                Row {
                    width: parent.width; spacing: 10
                    SvgIcon { name: "brightness"; size: 16; anchors.verticalCenter: parent.verticalCenter }
                    CSlider {
                        id: hell
                        width: parent.width - 76
                        anchors.verticalCenter: parent.verticalCenter
                        from: 5; to: 100; stepSize: 5
                        value: deckTray.brightness
                        onPressedChanged: if (!pressed) deckTray.setBrightness(Math.round(value))
                        Accessible.name: I18n.tr("Helligkeit der Tasten")
                    }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: Math.round(hell.value) + " %"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
                }
            }
            CButton {
                text: I18n.tr("Als Fenster öffnen")
                onClicked: {
                    shell.closePopups()
                    if (!tasks.focusApp("creative-deck.desktop")) deckTray.open()
                }
            }
        }
    }
}
