import QtQuick
import Creative

// Eine Zeile in Systemsteuerung › Apps: Symbol, Name, Kategorie und ein großer Schieberegler.
// Schieberegler aus = App verschwindet sofort aus dem Startmenü.
Item {
    id: row
    required property var app
    property bool last: false
    width: parent ? parent.width : 600
    height: 58

    Image {
        id: icon
        anchors.verticalCenter: parent.verticalCenter
        width: 34; height: 34
        sourceSize.width: 68; sourceSize.height: 68
        source: iconFiles.app(row.app.icon)
        asynchronous: true
        smooth: true
        opacity: row.app.enabled ? 1 : 0.4
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }
    Column {
        anchors.left: icon.right
        anchors.leftMargin: 14
        anchors.right: slider.left
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Text {
            width: parent.width
            text: row.app.name
            elide: Text.ElideRight
            color: Theme.text
            opacity: row.app.enabled ? 1 : 0.6
            font.family: Theme.fontFamily
            font.pixelSize: 14
        }
        Text {
            width: parent.width
            elide: Text.ElideRight
            text: row.app.locked ? I18n.tr("Gehört zum System und bleibt immer im Startmenü")
                : I18n.tr(row.app.category) + (row.app.comment ? "  ·  " + row.app.comment : "")
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 11
        }
    }

    // Schieberegler: groß, mit weichem Knopf und Häkchen
    Rectangle {
        id: slider
        readonly property bool checked: row.app.enabled
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: 52; height: 28; radius: 14
        opacity: row.app.locked ? 0.45 : 1
        color: checked ? Theme.accent : Theme.track
        border.color: checked ? Qt.lighter(Theme.accent, 1.15) : Theme.hairline
        Behavior on color { ColorAnimation { duration: 180 } }
        Rectangle {     // dezenter Glanz oben
            x: 2; y: 2; width: parent.width - 4; height: parent.height / 2 - 2; radius: 12
            color: Qt.rgba(1, 1, 1, slider.checked ? 0.14 : 0.06)
        }
        Rectangle {
            id: knob
            width: 22; height: 22; radius: 11
            y: 3
            x: slider.checked ? slider.width - width - 3 : 3
            color: "white"
            border.color: Qt.rgba(0, 0, 0, 0.12)
            Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.OutBack; easing.overshoot: 1.2 } }
            Rectangle {   // kleiner Punkt in Akzentfarbe, wenn eingeschaltet
                anchors.centerIn: parent
                width: 8; height: 8; radius: 4
                color: Theme.accent
                opacity: slider.checked ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 160 } }
            }
        }
        MouseArea {
            anchors.fill: parent
            anchors.margins: -8
            enabled: !row.app.locked
            cursorShape: Qt.PointingHandCursor
            onClicked: apps.setEnabled(row.app.desktopId, !slider.checked)
        }
        Accessible.role: Accessible.CheckBox
        Accessible.name: row.app.name
        Accessible.checkable: true
        Accessible.checked: checked
        Accessible.onToggleAction: if (!row.app.locked) apps.setEnabled(row.app.desktopId, !checked)
    }
    Rectangle {
        visible: !row.last
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.tint(0.05)
    }
}
