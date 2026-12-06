import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Broadcast – rauschfreies Mikrofon und virtueller Greenscreen.
Window {
    id: win
    width: 980
    height: 760
    minimumWidth: 820
    minimumHeight: 640
    visible: true
    title: I18n.tr("Broadcast")
    color: Theme.surface

    // Statusmeldungen des Hintergrunddienstes kommen deutsch (Protokoll) – hier übersetzen,
    // auch zusammengesetzte wie „fehlt: KI (OSError)“: Teil vor und nach „: “ einzeln.
    function statusText(s) {
        s = String(s || "")
        var whole = I18n.tr(s)
        if (whole !== s || I18n.lang === "de")
            return whole
        var i = s.indexOf(": ")
        return i > 0 ? I18n.tr(s.substring(0, i)) + ": " + I18n.tr(s.substring(i + 2)) : s
    }

    onActiveChanged: bc.setPreview(active && bc.camera)
    Connections { target: bc; function onChanged() { bc.setPreview(win.active && bc.camera) } }

    // ---- Kopf --------------------------------------------------------------------------
    Row {
        x: 26
        y: 20
        spacing: 12
        Rectangle {
            width: 38; height: 38; radius: 12
            color: Theme.accent
            SvgIcon { anchors.centerIn: parent; name: "broadcast"; size: 18 }
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            Text { text: I18n.tr("Broadcast"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 20; font.bold: true }
            Text { text: I18n.tr("Rauschfreies Mikrofon und virtueller Hintergrund für Discord, Teams, OBS und Co."); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
        }
    }

    Row {
        id: cards
        x: 20
        y: 84
        width: parent.width - 40
        height: parent.height - 104
        spacing: 16

        // ---- Mikrofon ------------------------------------------------------------------------
        Panel {
            width: (cards.width - 16) * 0.42
            height: cards.height
            icon: "mic"
            title: I18n.tr("Mikrofon")
            on: bc.voice
            onToggled: (v) => bc.setVoice(v)

            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Rauschentfernung filtert Tastatur, Lüfter, Hintergrundgeräusche und Hall – deine Stimme bleibt natürlich.")
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
            }
            Item { width: 1; height: 6 }
            Text { text: I18n.tr("Stärke"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
            Row {
                width: parent.width
                spacing: 10
                CSlider {
                    id: strength
                    width: parent.width - 54
                    anchors.verticalCenter: parent.verticalCenter
                    from: 0; to: 100; stepSize: 5
                    value: bc.strength
                    enabled: bc.voice
                    onMoved: bc.setStrength(Math.round(value))
                    Accessible.name: I18n.tr("Stärke der Rauschentfernung")
                }
                Text { anchors.verticalCenter: parent.verticalCenter; text: Math.round(strength.value) + " %"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12 }
            }
            Item { width: 1; height: 8 }
            Row {
                width: parent.width
                spacing: 6
                ComboBox {
                    width: parent.width - refreshMics.width - parent.spacing
                    model: [{ id: "", label: I18n.tr("Echtes Mikrofon wählen") }].concat(bc.microphones)
                    textRole: "label"
                    valueRole: "id"
                    currentIndex: Math.max(0, indexOfValue(bc.voiceInput))
                    Accessible.name: I18n.tr("Echtes Mikrofon")
                    onActivated: bc.setVoiceInput(currentValue)
                }
                CButton { id: refreshMics; text: I18n.tr("Aktualisieren"); onClicked: bc.refreshMicrophones() }
            }
            InfoRow { label: I18n.tr("Neue Eingabe"); value: I18n.tr("Gibeon Mikrofon (rauschfrei)") }
            InfoRow { label: I18n.tr("Technik"); value: bc.deepFilter ? I18n.tr("DeepFilterNet (KI)") : "WebRTC (Ersatz)" }
            InfoRow { label: I18n.tr("Zustand"); value: bc.voice ? bc.voiceStatus : "Aus" }
            Item { width: 1; height: 8 }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                visible: bc.voice
                text: I18n.tr("In Discord, Teams oder Zoom „Gibeon Mikrofon (rauschfrei)“ als Mikrofon wählen.")
                color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 12
            }
        }

        // ---- Kamera --------------------------------------------------------------------------
        Panel {
            width: (cards.width - 16) * 0.58
            height: cards.height
            icon: "screen-tool"
            title: I18n.tr("Kamera")
            on: bc.camera
            onToggled: (v) => bc.setCamera(v)

            // Vorschau
            Rectangle {
                width: parent.width
                height: width * 9 / 16
                radius: 12
                color: Theme.ground
                clip: true
                Image {
                    anchors.fill: parent
                    visible: bc.camera && bc.previewUrl.length > 0
                    source: bc.camera ? bc.previewUrl : ""
                    fillMode: Image.PreserveAspectFit
                    cache: false
                    asynchronous: true
                    retainWhileLoading: true
                }
                Text {
                    anchors.centerIn: parent
                    visible: !bc.camera || bc.previewUrl.length === 0
                    width: parent.width - 40
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: bc.camera ? (bc.cameraStatus.indexOf("fehlt") === 0 || bc.cameraStatus.indexOf("keine") === 0 ? win.statusText(bc.cameraStatus) : I18n.tr("Vorschau wird geladen …"))
                                    : I18n.tr("Kamera-Effekt einschalten, um die Vorschau zu sehen.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                }
                Rectangle {
                    visible: bc.camera && bc.fps > 0
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 10
                    width: fpsText.implicitWidth + 16
                    height: 24
                    radius: 8
                    color: Qt.rgba(0, 0, 0, 0.55)
                    Text { id: fpsText; anchors.centerIn: parent; text: bc.fps + I18n.tr(" Bilder/s · ") + bc.engine; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 11 }
                }
            }

            Text { text: I18n.tr("Hintergrund"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
            Row {
                spacing: 6
                Repeater {
                    model: [
                        { k: "blur", t: I18n.tr("Unscharf") },
                        { k: "replace", t: I18n.tr("Eigenes Bild") },
                        { k: "green", t: I18n.tr("Greenscreen") },
                        { k: "none", t: I18n.tr("Aus") }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool cur: bc.effect === modelData.k
                        width: chipText.implicitWidth + 26
                        height: 32
                        radius: 16
                        color: cur ? Theme.accent : (chipMouse.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                        Text { id: chipText; anchors.centerIn: parent; text: modelData.t; color: parent.cur ? Theme.accentText : Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: true }
                        MouseArea {
                            id: chipMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: modelData.k === "replace" && !bc.background ? imageDialog.open() : bc.setEffect(modelData.k)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Hintergrund: ") + modelData.t
                    }
                }
            }
            Row {
                visible: bc.effect === "replace"
                spacing: 10
                Rectangle {
                    width: 64; height: 36; radius: 6
                    color: Theme.ground
                    clip: true
                    Image { anchors.fill: parent; source: bc.backgroundUrl; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 128 }
                }
                CButton { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Bild wählen …"); onClicked: imageDialog.open() }
            }

            Row {
                spacing: 18
                Column {
                    spacing: 4
                    Text { text: I18n.tr("Kamera"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    ComboBox {
                        id: camBox
                        width: 240
                        model: [{ device: "", name: I18n.tr("Automatisch") }].concat(bc.cameras)
                        textRole: "name"
                        currentIndex: Math.max(0, model.findIndex(c => c.device === bc.cameraDevice))
                        onActivated: (i) => bc.setCameraDevice(model[i].device)
                        background: Rectangle { radius: 8; color: Theme.tint(0.06) }
                        contentItem: Text { leftPadding: 12; text: camBox.displayText; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
                    }
                }
                Column {
                    spacing: 4
                    Text { text: I18n.tr("Qualität"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    Row {
                        spacing: 6
                        Repeater {
                            model: [{ k: "sparsam", t: I18n.tr("Sparsam") }, { k: "hoch", t: I18n.tr("Beste Qualität") }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool cur: bc.quality === modelData.k
                                width: qText.implicitWidth + 24
                                height: 32
                                radius: 16
                                color: cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25) : (qm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                                Text { id: qText; anchors.centerIn: parent; text: modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: parent.cur }
                                MouseArea { id: qm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bc.setQuality(modelData.k) }
                            }
                        }
                    }
                }
            }
            // Auflösung: bis 1080p (flüssigste Bildrate) oder volle Auflösung der Kamera (z. B. 2K)
            Row {
                spacing: 12
                Column {
                    spacing: 4
                    Text { text: I18n.tr("Auflösung"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    Row {
                        spacing: 6
                        Repeater {
                            model: [{ k: "1080p", t: "Bis 1080p" }, { k: "max", t: I18n.tr("Volle Auflösung (2K/4K)") }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool cur: bc.resolution === modelData.k
                                width: rText.implicitWidth + 24
                                height: 32
                                radius: 16
                                color: cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25) : (rm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.06))
                                Text { id: rText; anchors.centerIn: parent; text: modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: parent.cur }
                                MouseArea { id: rm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bc.setResolution(modelData.k) }
                                Accessible.role: Accessible.Button
                                Accessible.name: I18n.tr("Auflösung: ") + modelData.t
                            }
                        }
                    }
                }
            }
            // KI-Upscaling auf 1080p
            Row {
                spacing: 12
                Column {
                    spacing: 4
                    Text { text: I18n.tr("KI-Upscaling auf 1080p"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11 }
                    Row {
                        spacing: 6
                        Repeater {
                            model: [{ k: "aus", t: "Aus" }, { k: "schnell", t: I18n.tr("Schnell") }, { k: "beste", t: I18n.tr("Beste Schärfe") }]
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool cur: bc.upscale === modelData.k
                                readonly property bool allowed: modelData.k === "aus" || bc.upscaleAvailable === ""
                                width: uText.implicitWidth + 24
                                height: 32
                                radius: 16
                                opacity: allowed ? 1 : 0.45
                                color: cur ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25) : (um.containsMouse && allowed ? Theme.tint(0.1) : Theme.tint(0.06))
                                Text { id: uText; anchors.centerIn: parent; text: modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12; font.bold: parent.cur }
                                MouseArea { id: um; anchors.fill: parent; hoverEnabled: true; enabled: parent.allowed; cursorShape: Qt.PointingHandCursor; onClicked: bc.setUpscale(modelData.k) }
                                Accessible.role: Accessible.Button
                                Accessible.name: I18n.tr("KI-Upscaling: ") + modelData.t
                            }
                        }
                    }
                }
            }
            InfoRow {
                visible: bc.camera && bc.cameraMode !== ""
                label: I18n.tr("Bild")
                value: bc.outputMode !== "" && bc.upscaleState === "aktiv"
                       ? bc.cameraMode.split(" (")[0].split(" · ")[0] + " → " + bc.outputMode
                       : bc.cameraMode
            }
            InfoRow {
                visible: bc.camera && bc.fps > 0
                label: I18n.tr("Rechenzeit pro Bild")
                valueColor: bc.slow ? Theme.flame : Theme.text
                value: I18n.tr("Freistellen ") + bc.processingMs.toFixed(1)
                       + (bc.upscaleState === "aktiv" ? " · KI " + bc.upscaleMs.toFixed(1) : "")
                       + I18n.tr(" ms von ") + bc.budgetMs.toFixed(1) + " ms"
            }
            Text {
                id: upWarn
                width: parent.width
                wrapMode: Text.WordWrap
                readonly property string msg: bc.upscale === "aus" ? ""
                    : bc.upscaleAvailable !== "" ? I18n.tr("KI-Upscaling ") + win.statusText(bc.upscaleAvailable) + "."
                    : bc.upscaleState !== "" && bc.upscaleState !== "aus" && bc.upscaleState !== "aktiv" ? I18n.tr("KI-Upscaling ") + win.statusText(bc.upscaleState) + "."
                    : bc.slow ? I18n.tr("Zu viel Rechenlast für ") + bc.budgetMs.toFixed(1) + I18n.tr(" ms pro Bild – ")
                                + (bc.upscale === "beste" ? I18n.tr("„Schnell“ wählen") : I18n.tr("Upscaling ausschalten"))
                                + I18n.tr(", damit Spiel und Stream flüssig bleiben.")
                    : ""
                visible: msg !== ""
                text: msg
                color: bc.slow ? Theme.flame : Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                visible: bc.camera && !upWarn.visible
                text: I18n.tr("In Discord, Teams, Zoom oder OBS die Kamera „Gibeon Kamera“ wählen. Gerechnet wird nur, solange ein Programm sie benutzt.")
                color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 12
            }
        }
    }

    ImagePicker {
        id: imageDialog
        title: I18n.tr("Hintergrundbild wählen")
        acceptText: I18n.tr("Als Hintergrund nehmen")
        onAccepted: (url) => bc.setBackground(url.toString())
    }

    // ---- Bausteine ----------------------------------------------------------------------------------
    component Panel: Rectangle {
        id: panel
        property string icon
        property string title
        property bool on: false
        signal toggled(bool v)
        default property alias content: body.data
        radius: 18
        color: Theme.raised
        border.color: panel.on ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.45) : Theme.hairline
        Row {
            x: 20; y: 18
            spacing: 10
            Rectangle {
                width: 32; height: 32; radius: 10
                color: panel.on ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22) : Theme.tint(0.06)
                SvgIcon { anchors.centerIn: parent; name: panel.icon; size: 16 }
            }
            Text { anchors.verticalCenter: parent.verticalCenter; text: panel.title; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
        }
        CSwitch {
            anchors.right: parent.right
            anchors.rightMargin: 20
            y: 24
            checked: panel.on
            label: panel.title + I18n.tr(" an")
            onToggled: (v) => panel.toggled(v)
        }
        Column {
            id: body
            x: 20
            y: 66
            width: parent.width - 40
            spacing: 10
        }
    }
    component InfoRow: Item {
        property string label
        property string value
        property color valueColor: Theme.text
        width: parent ? parent.width : 300
        height: 22
        Text { text: parent.label; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
        Text {
            anchors.right: parent.right
            width: parent.width * 0.62
            horizontalAlignment: Text.AlignRight
            elide: Text.ElideLeft
            text: parent.value
            color: parent.valueColor
            font.family: Theme.fontFamily
            font.pixelSize: 12
        }
    }

    Component.onDestruction: bc.setPreview(false)
}
