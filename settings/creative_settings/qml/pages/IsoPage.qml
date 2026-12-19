import QtCore
import QtQuick
import QtQuick.Controls.Basic
import Creative
import ".."

// Installations-ISO und bootfähiger USB-Stick (früher die App „Iso“).
// Die Arbeit macht /usr/libexec/creative-iso-helper mit Administratorrechten.
SettingsPage {
    id: root

    property string mode: "net"     // net | usb
    property bool usbConfirm: false
    property bool showLog: false
    onModeChanged: { usbConfirm = false; if (mode === "usb") iso.refreshUsb() }
    // Sticks ein- und ausstecken wird laufend erkannt
    Timer { interval: 2500; repeat: true; running: root.visible && root.mode === "usb" && !iso.running; onTriggered: iso.refreshUsb() }

    PageHeader {
        title: I18n.tr("Installations-ISO")
        subtitle: I18n.tr("Gibeon OS als Installations-ISO erstellen und bootfähige USB-Sticks daraus machen")
    }

    // ---- Was soll entstehen? ----------------------------------------------------------------
    Row {
        id: modes
        width: parent.width
        spacing: 14
        enabled: !iso.running
        opacity: enabled ? 1 : 0.6
        ModeCard {
            width: (modes.width - 14) / 2
            key: "net"
            icon: "download"
            title: I18n.tr("Kleine Installations-ISO")
            text: I18n.tr("Unter 1 GB. Gibeon OS wird während der Installation frisch aus dem Internet geladen – immer die neueste Version.")
        }
        ModeCard {
            width: (modes.width - 14) / 2
            key: "usb"
            icon: "usb"
            title: I18n.tr("Bootfähiger USB-Stick")
            text: I18n.tr("Schreibt eine ISO auf einen USB-Stick. Davon startet jeder PC die Installation. Alles auf dem Stick wird gelöscht.")
        }
    }

    // ---- Einstellungen ---------------------------------------------------------------------
    Card {
        title: root.mode === "usb" ? I18n.tr("USB-Stick") : I18n.tr("ISO")
        enabled: !iso.running
        opacity: enabled ? 1 : 0.6
        Column {
            width: parent.width
            spacing: 14
            OptRow {
                visible: root.mode === "net"
                label: I18n.tr("Grafik")
                Chips {
                    current: iso.variant
                    items: [{ k: "amd", t: "AMD / Intel / VM" }, { k: "nvidia", t: "NVIDIA" }]
                    onPicked: (k) => iso.setVariant(k)
                }
            }
            OptRow {
                visible: root.mode === "net"
                label: I18n.tr("Version")
                Chips {
                    current: iso.channel
                    items: [{ k: "stabil", t: I18n.tr("Stabil") }, { k: "test", t: I18n.tr("Test (Vorabversion)") }]
                    onPicked: (k) => iso.setChannel(k)
                }
            }
            OptRow {
                visible: root.mode === "net"
                label: I18n.tr("Grundlage")
                Chips {
                    current: iso.source === "" ? "dl" : "file"
                    items: [{ k: "dl", t: I18n.tr("Automatisch herunterladen") }, { k: "file", t: iso.sourceName ? iso.sourceName : I18n.tr("Heruntergeladene ISO wählen …") }]
                    onPicked: (k) => { if (k === "dl") iso.setSource(""); else sourceDialog.open() }
                }
            }
            OptRow {
                visible: root.mode !== "usb"
                label: I18n.tr("Speichern in")
                Row {
                    spacing: 10
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, 380)
                        elide: Text.ElideMiddle
                        text: iso.outdir
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
                    }
                    CButton { text: I18n.tr("Ändern …"); onClicked: folderDialog.open() }
                }
            }
            OptRow {
                visible: root.mode === "usb"
                label: I18n.tr("ISO-Datei")
                Row {
                    spacing: 10
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, 380)
                        elide: Text.ElideMiddle
                        text: iso.usbIsoName ? iso.usbIsoName + "  (" + iso.usbIsoSize + ")" : I18n.tr("Noch keine gewählt")
                        color: iso.usbIsoName ? Theme.text : Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                    }
                    CButton { text: I18n.tr("ISO wählen …"); onClicked: usbIsoDialog.open() }
                }
            }
            OptRow {
                visible: root.mode === "usb"
                label: I18n.tr("USB-Stick")
                Item {
                    width: Math.max(stickChips.width, noStick.width)
                    height: Math.max(stickChips.height, noStick.height)
                    Chips {
                        id: stickChips
                        visible: iso.sticks.length > 0
                        current: iso.usbDevice
                        items: iso.sticks.map(s => ({ k: s.device, t: s.label }))
                        onPicked: (k) => { iso.setUsbDevice(k); root.usbConfirm = false }
                    }
                    Text {
                        id: noStick
                        visible: iso.sticks.length === 0
                        width: Math.min(implicitWidth, root.width - 260)
                        wrapMode: Text.WordWrap
                        text: I18n.tr("Kein USB-Stick gefunden – bitte einstecken (in einer VM unter „Geräte › USB“ durchreichen).")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                    }
                }
            }
            Row {
                visible: root.mode === "usb" && iso.usbDevice !== ""
                spacing: 10
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 20; height: 20; radius: 6
                    color: root.usbConfirm ? Theme.flame : "transparent"
                    border.color: root.usbConfirm ? Theme.flame : Theme.tint(0.35)
                    border.width: 1.5
                    Text { anchors.centerIn: parent; visible: root.usbConfirm; text: "✓"; color: "white"; font.pixelSize: 14; font.bold: true }
                    MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: root.usbConfirm = !root.usbConfirm }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: I18n.tr("Ja, alles auf diesem Stick darf gelöscht werden")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.usbConfirm = !root.usbConfirm }
                }
                Accessible.role: Accessible.CheckBox
                Accessible.name: I18n.tr("Löschen bestätigen")
                Accessible.checked: root.usbConfirm
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: root.mode === "usb"
                      ? (iso.usbIso && iso.usbDevice && !iso.usbFits ? I18n.tr("Der Stick ist zu klein für diese ISO.")
                         : I18n.tr("Danach den Stick in den PC stecken, beim Einschalten das Startmenü öffnen (meist F12, F11 oder Esc) und den Stick wählen."))
                      : (I18n.tr("Benötigt etwa 6 GB freien Speicher (frei: ") + iso.freeSpace.toFixed(0) + I18n.tr(" GB). Ohne eigene ISO wird die Fedora-Netzinstallation (etwa 1 GB) geladen."))
                color: (root.mode === "usb" ? (iso.usbIso && iso.usbDevice && !iso.usbFits) : iso.freeSpace < 6) ? Theme.flame : Theme.textMuted
                font.family: Theme.fontFamily; font.pixelSize: 12
            }
        }
    }

    // ---- Start, Fortschritt, Ergebnis --------------------------------------------------------
    Card {
        Column {
            width: parent.width
            spacing: 12
            Row {
                width: parent.width
                spacing: 12
                Column {
                    width: parent.width - btnRow.width - 12
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 3
                    Text {
                        width: parent.width
                        elide: Text.ElideRight
                        text: iso.result ? (iso.result.indexOf("/dev/") === 0 ? I18n.tr("USB-Stick ist fertig") : I18n.tr("ISO ist fertig"))
                              : (iso.error ? I18n.tr("Hat nicht geklappt") : (iso.running ? iso.status : I18n.tr("Bereit")))
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true
                    }
                    Text {
                        width: parent.width
                        wrapMode: Text.WordWrap
                        text: iso.result ? (iso.result.indexOf("/dev/") === 0 ? I18n.tr("Du kannst den Stick jetzt abziehen und davon starten.") : iso.result)
                              : (iso.error ? iso.error
                              : (iso.running ? (root.mode === "usb" ? I18n.tr("Den Stick bitte nicht abziehen.") : I18n.tr("Du kannst nebenbei normal weiterarbeiten."))
                                 : (root.mode === "usb" ? I18n.tr("Mit „Stick erstellen“ geht es los. Dein Passwort wird einmal abgefragt.")
                                                        : I18n.tr("Mit „ISO erstellen“ geht es los. Dein Passwort wird einmal abgefragt."))))
                        color: iso.error ? Theme.flame : Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                }
                Row {
                    id: btnRow
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 8
                    CButton { visible: iso.result !== "" && iso.result.indexOf("/dev/") !== 0; text: I18n.tr("Ordner öffnen"); onClicked: iso.openFolder() }
                    CButton {
                        visible: iso.result !== "" && iso.result.indexOf("/dev/") !== 0
                        text: I18n.tr("Auf USB-Stick schreiben")
                        onClicked: { iso.useResultForUsb(); root.mode = "usb" }
                    }
                    CButton { visible: iso.running; text: I18n.tr("Abbrechen"); onClicked: iso.cancel() }
                    CButton {
                        visible: !iso.running
                        primary: true
                        text: root.mode === "usb" ? I18n.tr("Stick erstellen") : (iso.result || iso.error ? I18n.tr("Neue ISO erstellen") : I18n.tr("ISO erstellen"))
                        enabled: root.mode !== "usb" || (iso.usbIso !== "" && iso.usbDevice !== "" && iso.usbFits && root.usbConfirm)
                        onClicked: {
                            if (root.mode === "usb") { root.usbConfirm = false; iso.makeUsb() }
                            else iso.makeNet()
                        }
                    }
                }
            }
            Rectangle {
                visible: iso.running || iso.result !== ""
                width: parent.width
                height: 8
                radius: 4
                color: Theme.tint(0.08)
                Rectangle {
                    width: parent.width * Math.max(0.02, iso.percent / 100)
                    height: parent.height
                    radius: 4
                    color: iso.result ? Theme.ok : Theme.accent
                    Behavior on width { NumberAnimation { duration: 400 } }
                }
            }
            Text {
                text: (root.showLog ? "▾ " : "▸ ") + I18n.tr("Protokoll")
                color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 12
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.showLog = !root.showLog }
            }
            Rectangle {
                visible: root.showLog
                width: parent.width
                height: 220
                radius: 10
                color: Theme.ground
                Flickable {
                    id: logView
                    anchors.fill: parent
                    anchors.margins: 10
                    clip: true
                    contentHeight: logText.implicitHeight
                    boundsBehavior: Flickable.StopAtBounds
                    onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
                    Text {
                        id: logText
                        width: logView.width
                        wrapMode: Text.WrapAnywhere
                        text: iso.log || I18n.tr("Noch keine Ausgabe.")
                        color: Theme.textMuted
                        font.family: "monospace"
                        font.pixelSize: 11
                    }
                }
            }
        }
    }

    FilePicker {
        id: sourceDialog
        title: I18n.tr("Fedora-Netzinstallation wählen")
        nameFilters: ["*.iso"]
        startFolder: StandardPaths.writableLocation(StandardPaths.DownloadLocation)
        onAccepted: (url) => iso.setSource(url.toString())
    }
    FilePicker {
        id: usbIsoDialog
        title: I18n.tr("ISO für den USB-Stick wählen")
        nameFilters: ["*.iso"]
        startFolder: iso.outdirUrl
        onAccepted: (url) => iso.setUsbIso(url.toString())
    }
    FilePicker {
        id: folderDialog
        mode: "folder"
        title: I18n.tr("Speicherort für die ISO")
        startFolder: iso.outdirUrl
        onAccepted: (url) => iso.setOutdir(url.toString())
    }

    // ---- Bausteine ------------------------------------------------------------------------------
    component ModeCard: Rectangle {
        id: mc
        property string key
        property string icon
        property string title
        property string text
        readonly property bool cur: root.mode === key
        height: 104
        radius: 16
        color: cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.10) : (mcMouse.containsMouse ? Theme.tint(0.05) : Theme.tint(0.03))
        border.color: cur ? Theme.accent : Theme.hairline
        border.width: cur ? 2 : 1
        Row {
            x: 18; y: 16
            spacing: 10
            Rectangle {
                width: 32; height: 32; radius: 10
                color: mc.cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.2) : Theme.tint(0.06)
                SvgIcon { anchors.centerIn: parent; name: mc.icon; size: 16 }
            }
            Text { anchors.verticalCenter: parent.verticalCenter; text: mc.title; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
        }
        Text {
            x: 18; y: 58
            width: parent.width - 36
            wrapMode: Text.WordWrap
            text: mc.text
            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
        }
        MouseArea { id: mcMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.mode = mc.key }
        Accessible.role: Accessible.RadioButton
        Accessible.name: mc.title
    }

    component OptRow: Row {
        property string label
        spacing: 16
        Text {
            width: 120
            anchors.verticalCenter: parent.verticalCenter
            text: parent.label
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
        }
    }

    component Chips: Row {
        id: chips
        property var items: []
        property string current
        signal picked(string k)
        spacing: 6
        Repeater {
            model: chips.items
            delegate: Rectangle {
                required property var modelData
                readonly property bool cur: chips.current === modelData.k
                width: Math.min(chText.implicitWidth + 28, 320)
                height: 32
                radius: 16
                color: cur ? Theme.accent : (cm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                Text {
                    id: chText
                    anchors.centerIn: parent
                    width: Math.min(implicitWidth, 292)
                    elide: Text.ElideMiddle
                    text: modelData.t
                    color: parent.cur ? Theme.accentText : Theme.text
                    font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true
                }
                MouseArea { id: cm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: chips.picked(modelData.k) }
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.t
            }
        }
    }
}
