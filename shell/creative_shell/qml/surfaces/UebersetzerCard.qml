import QtQuick
import QtQuick.Layouts
import Creative

// Desktop-Karte des Übersetzers: Sprachrichtung, letzte Übersetzung,
// ein Klick öffnet das Fenster zum Eintippen (UebersetzerFenster.qml).
ColumnLayout {
    id: card
    property var tl: uebersetzer
    signal open()
    spacing: 8

    function langName(code) {
        const list = card.tl.languageList
        for (let i = 0; i < list.length; i++)
            if (list[i].code === code) return list[i].name
        return code
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        SvgIcon { name: "translate"; size: 18 }
        Text { Layout.fillWidth: true; text: I18n.tr("Übersetzer"); color: Theme.text; font.bold: true; font.family: Theme.fontFamily }
        Rectangle {
            visible: card.tl.state === "bereit"
            implicitWidth: dir.implicitWidth + 14; implicitHeight: 20; radius: 10
            color: Theme.tint(0.06)
            Text {
                id: dir
                anchors.centerIn: parent
                text: card.langName(card.tl.source) + " → " + card.langName(card.tl.target)
                color: Theme.textMuted
                font.family: Theme.fontFamily; font.pixelSize: 11
            }
        }
    }
    Text {
        Layout.fillWidth: true
        Layout.fillHeight: true
        visible: card.tl.state !== "laedt"
        text: card.tl.state === "fehlt" ? I18n.tr("Der Übersetzer ist in dieser Version noch nicht enthalten. Bitte Gibeon OS aktualisieren.")
              : card.tl.state === "einrichten" ? I18n.tr("Übersetzt Texte offline auf deinem PC – Deutsch und Englisch, weitere Sprachen lassen sich dazuladen.")
              : card.tl.output.length ? card.tl.output
              : I18n.tr("Tipp einen Text ein – er wird sofort übersetzt, ganz ohne Internet.")
        color: card.tl.output.length && card.tl.state === "bereit" ? Theme.text : Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 13
        wrapMode: Text.Wrap
        elide: Text.ElideRight
        maximumLineCount: 3
        textFormat: Text.PlainText
    }
    ColumnLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        visible: card.tl.state === "laedt"
        spacing: 6
        Text { text: I18n.tr("Sprachpakete werden geladen …"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13 }
        Rectangle {
            Layout.fillWidth: true
            height: 6; radius: 3; color: Theme.tint(0.08)
            Rectangle { width: parent.width * Math.max(0.02, card.tl.progress / 100); height: 6; radius: 3; color: Theme.accent }
        }
        Text {
            Layout.fillWidth: true
            text: card.tl.status; color: Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: 11; elide: Text.ElideRight
        }
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 38
        radius: 19
        color: openMouse.containsMouse ? Theme.hover : Theme.tint(0.05)
        border.color: Theme.hairline
        Text {
            anchors.left: parent.left
            anchors.leftMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: card.tl.state === "einrichten" ? I18n.tr("Einrichten …") : I18n.tr("Text übersetzen …")
            color: card.tl.state === "einrichten" ? Theme.accent : Theme.textMuted
            font.family: Theme.fontFamily; font.pixelSize: 13
            font.bold: card.tl.state === "einrichten"
        }
        SvgIcon { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; name: "translate"; size: 16 }
        MouseArea { id: openMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: card.open() }
        Accessible.role: Accessible.Button
        Accessible.name: I18n.tr("Übersetzer öffnen")
        Accessible.onPressAction: card.open()
    }
}
