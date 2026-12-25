import QtQuick
import Creative
import ".."

// KI-Updates – alle eingerichteten KIs (Gibeon, KI-Helfer Qwen, TRELLIS, Bildgenerator, Musik, Stimmenklon):
// prüfen, ob es eine neuere Fassung gibt, und sie mit einem Klick aktualisieren.
SettingsPage {
    id: root
    Component.onCompleted: kiUpdates.check()

    PageHeader {
        title: I18n.tr("KI-Updates")
        subtitle: I18n.tr("Neue Fassungen der KIs von Gibeon OS laden – deine eigenen Daten bleiben")
    }

    Card {
        Item {
            width: parent.width
            height: 76
            Rectangle {
                width: 52; height: 52; radius: 14
                anchors.verticalCenter: parent.verticalCenter
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.15)
                SvgIcon { anchors.centerIn: parent; name: "sparkle"; size: 24 }
            }
            Column {
                x: 70
                width: parent.width - 70 - knoepfe.width - 16
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Text {
                    objectName: "kiSummary"
                    width: parent.width
                    text: kiUpdates.busy ? I18n.tr("Suche nach Updates …")
                          : kiUpdates.rows.length === 0 ? I18n.tr("Noch keine KI eingerichtet")
                          : kiUpdates.updates > 0 ? (kiUpdates.updates === 1 ? I18n.tr("1 Update verfügbar")
                                                                             : I18n.tr("%1 Updates verfügbar").arg(kiUpdates.updates))
                          : I18n.tr("Alle KIs sind aktuell")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: I18n.tr("Große KIs laden mehrere GB – am besten über LAN und wenn du den PC gerade nicht brauchst.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                }
            }
            Row {
                id: knoepfe
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 8
                CButton { objectName: "kiCheck"; text: I18n.tr("Erneut prüfen"); enabled: !kiUpdates.busy && kiUpdates.running === ""
                          onClicked: kiUpdates.check() }
                CButton { objectName: "kiAll"; text: I18n.tr("Alle aktualisieren"); primary: true
                          enabled: !kiUpdates.busy && kiUpdates.updates > 0 && kiUpdates.running === ""
                          onClicked: kiUpdates.updateAll() }
            }
        }
    }

    Card {
        title: I18n.tr("Eingerichtete KIs")
        visible: kiUpdates.rows.length > 0
        Repeater {
            id: rows
            model: kiUpdates.rows
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.name
                hint: modelData.note || modelData.hint
                last: index === rows.count - 1
                Row {
                    spacing: 14
                    // Fortschritt beim Aktualisieren
                    Rectangle {
                        visible: modelData.status === "laeuft"
                        anchors.verticalCenter: parent.verticalCenter
                        width: 140; height: 6; radius: 3
                        color: Theme.track
                        Rectangle {
                            width: parent.width * Math.max(0.04, modelData.progress / 100)
                            height: parent.height; radius: 3
                            color: Theme.accent
                        }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: modelData.status !== "laeuft"
                        text: modelData.status === "aktuell" ? "✓ " + I18n.tr("Aktuell")
                              : modelData.status === "update" ? I18n.tr("Update verfügbar")
                              : I18n.tr("Nicht prüfbar (offline?)")
                        color: modelData.status === "aktuell" ? Theme.ok
                               : modelData.status === "update" ? Theme.accent : Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.bold: modelData.status === "update"
                    }
                    CButton {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: modelData.status === "update" || modelData.status === "unbekannt"
                        text: modelData.system ? I18n.tr("Aktualisieren …") : I18n.tr("Aktualisieren")
                        primary: modelData.status === "update"
                        enabled: !kiUpdates.busy && kiUpdates.running === ""
                        onClicked: kiUpdates.update(modelData.key)
                    }
                    CButton {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: modelData.status === "laeuft"
                        text: I18n.tr("Abbrechen")
                        onClicked: kiUpdates.cancel()
                    }
                }
            }
        }
    }

    Card {
        visible: !kiUpdates.busy && kiUpdates.rows.length === 0
        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            text: I18n.tr("Hier erscheinen KIs, sobald du sie eingerichtet hast – zum Beispiel den KI-Helfer, Gibeon oder TRELLIS im 3D Studio.")
            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 14
        }
    }
}
