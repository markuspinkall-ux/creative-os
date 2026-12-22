import QtQuick
import QtQuick.Controls.Basic
import Creative

// Seitenleiste: Einträge als kleine Karten (wie in der Systemsteuerung)
Item {
    id: side
    signal addServerRequested()
    signal serverMenuRequested(var drive, int index, Item src, real mx, real my)

    // Kopf: App-Symbol und Name
    Row {
        id: appKopf
        x: 20
        y: 16
        spacing: 11
        Rectangle {
            width: 34; height: 34; radius: 10
            gradient: Gradient {
                GradientStop { position: 0; color: "#ffc59c" }
                GradientStop { position: 1; color: "#f39a5b" }
            }
            SvgIcon { anchors.centerIn: parent; name: "files"; size: 20 }
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            Text { text: I18n.tr("Dateien"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
            Text { text: fm.homePath.split("/").pop(); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 12
        anchors.topMargin: appKopf.y + appKopf.height + 10
        anchors.bottomMargin: 62
        contentHeight: col.height + 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: col
            y: 2
            width: flick.width - (flick.contentHeight > flick.height ? 10 : 0)
            spacing: 5

            SectionLabel { text: I18n.tr("SCHNELLZUGRIFF") }
            NavRow {
                text: I18n.tr("Persönlicher Ordner")
                icon: "home"
                dropTarget: fm.homePath
                current: fm.page === "folder" && fm.currentPath === fm.homePath
                onClicked: fm.navigate(fm.homePath)
            }
            Repeater {
                model: fm.quickPlaces
                delegate: NavRow {
                    text: modelData.name
                    chip: modelData.color
                    dropTarget: modelData.path
                    current: fm.page === "folder" && fm.currentPath === modelData.path
                    onClicked: fm.navigate(modelData.path)
                }
            }

            SectionLabel { text: I18n.tr("GERÄTE"); topPadding: 10 }
            NavRow {
                text: I18n.tr("Dieser PC")
                icon: "pc"
                current: fm.page === "pc"
                onClicked: fm.openPage("pc")
            }
            Repeater {
                model: fm.drives
                delegate: NavRow {
                    id: driveRow
                    indent: 10
                    text: modelData.name
                    icon: modelData.server ? "server" : (modelData.removable ? "usb" : "drive")
                    ejectable: (modelData.removable || modelData.server === true) && modelData.mounted
                    dropTarget: !modelData.system && modelData.mounted && modelData.mountPath ? modelData.mountPath : ""
                    current: fm.page === "folder" && !modelData.system && modelData.mountPath.length > 0
                             && fm.currentPath.indexOf(modelData.mountPath) === 0
                    onClicked: fm.openDrive(index)
                    onEjectClicked: fm.ejectDrive(index)
                    onMenuRequested: (mx, my) => side.serverMenuRequested(modelData, index, driveRow, mx, my)
                }
            }
            NavRow {
                indent: 10
                text: I18n.tr("Server hinzufügen")
                icon: "plus"
                onClicked: side.addServerRequested()
            }
        }
    }

    NavRow {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 14
        anchors.rightMargin: 12
        anchors.bottomMargin: 14
        text: I18n.tr("Papierkorb")
        icon: "trash"
        dropTarget: "trash"
        current: fm.page === "trash"
        onClicked: fm.openPage("trash")
    }

    component SectionLabel: Text {
        leftPadding: 8
        topPadding: 4
        bottomPadding: 2
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 10
        font.bold: true
        font.letterSpacing: 1.2
    }
}
