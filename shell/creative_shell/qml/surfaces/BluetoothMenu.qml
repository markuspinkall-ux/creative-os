import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

Item {
    id: root
    // Lage der Fläche: oben unter der Leiste (links/rechts) oder unten über der Taskleiste
    readonly property string place: Window.window ? Window.window.placement : ""
    readonly property bool atTop: place === "topleft" || place === "topright"
    property string screenName
    focus: true
    Keys.onEscapePressed: shell.closePopups()
    function opened() { bluetooth.refresh(); root.forceActiveFocus() }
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
        Flickable {
            id: flick
            anchors.fill: parent; anchors.margins: 18
            contentHeight: content.implicitHeight; clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            Column {
                id: content
                width: flick.width; spacing: 12
                Item {
                    width: parent.width; height: 36
                    Row {
                        spacing: 10; anchors.verticalCenter: parent.verticalCenter
                        SvgIcon { name: "bluetooth"; size: 20 }
                        Text { text: I18n.tr("Bluetooth"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
                    }
                    CSwitch {
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        label: I18n.tr("Bluetooth einschalten"); checked: bluetooth.powered
                        enabled: bluetooth.available && !bluetooth.busy
                        onToggled: (v) => bluetooth.setPowered(v)
                    }
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: bluetooth.busy ? I18n.tr("Bluetooth wird aktualisiert …") : (!bluetooth.available ? I18n.tr("Kein Bluetooth-Adapter verfügbar. Bitte Adapter und Flugmodus prüfen.") : (bluetooth.powered ? I18n.tr("Geräte verbinden oder neue Geräte koppeln.") : I18n.tr("Bluetooth ist ausgeschaltet.")))
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                Text {
                    visible: bluetooth.error.length > 0
                    width: parent.width; wrapMode: Text.WrapAnywhere
                    text: bluetooth.error; color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                Row {
                    spacing: 8
                    CButton { text: I18n.tr("Suchen"); enabled: bluetooth.powered && !bluetooth.busy; onClicked: bluetooth.scan() }
                    CButton { text: I18n.tr("Koppeln …"); enabled: bluetooth.powered && !bluetooth.busy; onClicked: { bluetooth.pair(); shell.closePopups() } }
                }
                Divider { width: parent.width }
                Repeater {
                    model: bluetooth.devices
                    delegate: Rectangle {
                        required property var modelData
                        width: content.width; height: 76; radius: 12; color: Theme.subtle
                        Column {
                            x: 12; y: 8; width: parent.width - 24; spacing: 4
                            Text { width: parent.width; text: modelData.name; elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                            Row {
                                spacing: 8
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: modelData.connected ? I18n.tr("Verbunden") : (modelData.paired ? I18n.tr("Gekoppelt") : I18n.tr("Nicht gekoppelt"))
                                    color: modelData.connected ? Theme.ok : Theme.textMuted
                                    font.family: Theme.fontFamily; font.pixelSize: 11
                                }
                                CButton {
                                    text: modelData.connected ? I18n.tr("Trennen") : (modelData.paired ? I18n.tr("Verbinden") : I18n.tr("Koppeln …"))
                                    enabled: bluetooth.powered && !bluetooth.busy
                                    onClicked: {
                                        if (modelData.paired) bluetooth.setConnected(modelData.address, !modelData.connected)
                                        else { bluetooth.pair(); shell.closePopups() }
                                    }
                                }
                            }
                        }
                    }
                }
                Text {
                    visible: bluetooth.powered && bluetooth.devices.length === 0 && !bluetooth.busy
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Keine Geräte gefunden. Versetze das Gerät in den Kopplungsmodus und klicke auf Suchen.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
            }
        }
    }
}
