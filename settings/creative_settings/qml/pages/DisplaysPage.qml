import QtQuick
import Creative
import ".."

SettingsPage {
    id: root
    readonly property var d: displays.details

    PageHeader {
        title: I18n.tr("Bildschirme")
        subtitle: displays.screens.length === 1 ? I18n.tr("1 Bildschirm verbunden")
                  : displays.screens.length + I18n.tr(" Bildschirme verbunden · Ziehen zum Anordnen")
        CButton { text: I18n.tr("Bildschirme erkennen"); onClicked: displays.refresh() }
        CButton { text: I18n.tr("Übernehmen"); primary: true; enabled: displays.dirty && displays.confirmSeconds === 0; onClicked: displays.apply() }
    }

    Message { text: displays.message; warning: true }

    // Rückfrage nach dem Übernehmen (wie bei Windows)
    Rectangle {
        visible: displays.confirmSeconds > 0
        width: parent.width
        height: 74
        radius: 14
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)
        border.color: Theme.accent
        Column {
            x: 18
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text { text: I18n.tr("Diese Einstellung behalten?"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
            Text {
                text: I18n.tr("Ohne Antwort wird in ") + displays.confirmSeconds + I18n.tr(" Sekunden automatisch zurückgestellt.")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
        }
        Row {
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            CButton { text: I18n.tr("Zurücksetzen"); onClicked: displays.revert() }
            CButton { text: I18n.tr("Behalten"); primary: true; onClicked: displays.keep() }
        }
    }

    // ---- Vorschau zum Anordnen ---------------------------------------------------------
    Rectangle {
        id: stage
        width: parent.width
        height: 230
        radius: 16
        color: Theme.ground
        border.color: Theme.tint(0.05)

        readonly property var list: displays.screens
        readonly property real totalW: {
            let r = 1
            for (const s of list) r = Math.max(r, s.x + s.w)
            return r
        }
        readonly property real totalH: {
            let r = 1
            for (const s of list) r = Math.max(r, s.y + s.h)
            return r
        }
        readonly property real k: Math.min((width - 80) / totalW, (height - 60) / totalH)
        readonly property real ox: (width - totalW * k) / 2
        readonly property real oy: (height - totalH * k) / 2

        Repeater {
            model: stage.list
            delegate: Rectangle {
                id: mon
                readonly property bool sel: modelData.index === displays.selected
                x: stage.ox + modelData.x * stage.k
                y: stage.oy + modelData.y * stage.k
                width: Math.max(40, modelData.w * stage.k - 6)
                height: Math.max(30, modelData.h * stage.k - 6)
                radius: 10
                opacity: modelData.enabled ? 1 : 0.4
                color: sel ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.15) : Theme.raised
                border.color: sel ? Theme.accent : Theme.tint(0.1)
                border.width: sel ? 2 : 1
                z: dragArea.drag.active ? 10 : 1

                // Nummer, Name und Auflösung untereinander – passt auch bei hochkant gestellten Bildschirmen
                Column {
                    anchors.centerIn: parent
                    width: mon.width - 14
                    spacing: 3
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData.number
                        color: mon.sel ? Theme.accent : Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: Math.max(16, Math.min(28, mon.width / 4))
                        font.bold: true
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: modelData.name
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        font.bold: true
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        text: !modelData.enabled ? I18n.tr("Aus")
                            : (modelData.primary ? I18n.tr("Hauptbildschirm") + (mon.width < 150 ? "\n" : " · ") : "")
                              + (modelData.shown || modelData.resolution) + (modelData.portrait ? I18n.tr(" · hochkant") : "")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 11
                        lineHeight: 1.15
                    }
                }

                MouseArea {
                    id: dragArea
                    anchors.fill: parent
                    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    drag.target: displays.screens.length > 1 ? mon : null
                    drag.threshold: 6
                    onPressed: displays.select(modelData.index)
                    onReleased: {
                        if (Math.abs(mon.x - (stage.ox + modelData.x * stage.k)) > 2
                                || Math.abs(mon.y - (stage.oy + modelData.y * stage.k)) > 2) {
                            displays.moveTo(modelData.index,
                                            Math.round((mon.x - stage.ox) / stage.k),
                                            Math.round((mon.y - stage.oy) / stage.k))
                        }
                    }
                }
            }
        }
    }

    // ---- Einstellungen des gewählten Bildschirms -----------------------------------------
    Card {
        title: root.d.number ? I18n.tr("Bildschirm ") + root.d.number + " · " + root.d.name : ""
        visible: !!root.d.number
        SettingRow {
            label: I18n.tr("Eingeschaltet")
            hint: I18n.tr("Ein ausgeschalteter Bildschirm bleibt dunkel")
            CSwitch { checked: !!root.d.enabled; label: I18n.tr("Eingeschaltet"); onToggled: (v) => displays.setEnabled(v) }
        }
        SettingRow {
            label: I18n.tr("Hauptbildschirm")
            hint: I18n.tr("Hier erscheinen neue Fenster und die Schreibtisch-Symbole")
            CButton {
                text: root.d.primary ? I18n.tr("Ist Hauptbildschirm") : I18n.tr("Zum Hauptbildschirm machen")
                enabled: !root.d.primary && !!root.d.enabled
                onClicked: displays.makePrimary()
            }
        }
        SettingRow {
            label: I18n.tr("Auflösung")
            CCombo { label: I18n.tr("Auflösung"); enabled: !!root.d.enabled; model: root.d.resolutions || []; value: root.d.resolution || ""; onActivated: (t) => displays.setResolution(t) }
        }
        SettingRow {
            label: I18n.tr("Bildwiederholrate")
            hint: I18n.tr("Höher = flüssiger, z. B. beim Spielen")
            CCombo { label: I18n.tr("Bildwiederholrate"); enabled: !!root.d.enabled; model: root.d.rates || []; value: root.d.rate || ""; onActivated: (t) => displays.setRate(t) }
        }
        SettingRow {
            label: I18n.tr("Skalierung")
            hint: I18n.tr("Macht Schrift und Fenster größer – sinnvoll bei 4K")
            CCombo { label: I18n.tr("Skalierung"); enabled: !!root.d.enabled; model: root.d.scales || []; value: root.d.scale || ""; onActivated: (t) => displays.setScale(t) }
        }
        SettingRow {
            label: I18n.tr("Ausrichtung")
            last: true
            CCombo { label: I18n.tr("Ausrichtung"); enabled: !!root.d.enabled; model: root.d.rotations || []; value: root.d.rotation || ""; onActivated: (t) => displays.setRotation(t) }
        }
    }

    Card {
        title: I18n.tr("Tipps für mehrere Bildschirme")
        SettingRow { label: I18n.tr("Fenster auf einen anderen Bildschirm schieben"); hint: I18n.tr("Windows-Taste + Umschalt + Pfeil links/rechts"); Text { text: "⊞ ⇧ ← →"; color: Theme.textMuted; font.pixelSize: 13 } }
        SettingRow { label: I18n.tr("Fenster an den Rand einrasten (halbe Breite)"); hint: I18n.tr("Windows-Taste + Pfeil links/rechts – oder Fenster an den Rand ziehen"); Text { text: "⊞ ← →"; color: Theme.textMuted; font.pixelSize: 13 } }
        SettingRow { label: I18n.tr("Jeder Bildschirm hat seine eigene Taskleiste"); hint: I18n.tr("Sie zeigt nur die Fenster, die auf diesem Bildschirm liegen"); last: true; Item { width: 1; height: 1 } }
    }
}
