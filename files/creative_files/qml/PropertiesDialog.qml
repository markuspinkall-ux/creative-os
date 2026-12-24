import QtQuick
import QtQuick.Controls.Basic
import Creative

// Eigenschaften (Entwurf „C · Vorschau links“): links groß die Vorschau mit Name, „Ordner öffnen“ und
// „Pfad kopieren“, rechts die Details und die Rechte – je Besitzer, Gruppe und Alle ein Auswahlfeld
// („Lesen und schreiben“, „Nur lesen“, „Kein Zugriff“) statt eines Häkchen-Rasters.
Popup {
    id: dlg
    property var info: ({})
    // Rechte als Bitmaske (rwx für Besitzer, Gruppe, Alle); -1 = nicht verfügbar
    property int mode: -1
    property int originalMode: -1
    property string shownPath: ""
    onInfoChanged: {
        const m = info.mode === undefined ? -1 : info.mode
        if (m !== originalMode || info.path !== shownPath) { mode = m; originalMode = m; shownPath = info.path || "" }
    }

    readonly property bool ordner: !!info.isDir
    readonly property bool eine: info.single !== false
    readonly property bool bild: eine && !ordner
        && ["JPG", "JPEG", "PNG", "GIF", "WEBP", "BMP", "SVG", "TIF", "TIFF", "AVIF", "ICO", "JXL"].indexOf((info.ext || "").toUpperCase()) >= 0

    // Stufen je Gruppe (Bits Lesen 4, Schreiben 2); Ausführen regelt das Häkchen darunter,
    // bei Ordnern gehört es zum Lesen dazu (sonst kommt man nicht hinein)
    readonly property var stufen: [I18n.tr("Lesen und schreiben"), I18n.tr("Nur lesen"), I18n.tr("Kein Zugriff")]
    function stufeVon(shift) {
        const b = (mode >> shift) & 6
        return b === 6 ? stufen[0] : b === 4 ? stufen[1] : b === 0 ? stufen[2] : I18n.tr("Nur schreiben")
    }
    function setzeStufe(shift, text) {
        const i = stufen.indexOf(text)
        if (i < 0) return
        const rw = [6, 4, 0][i]
        let x = (mode >> shift) & 1
        if (ordner) x = rw ? 1 : 0              // Ordner: wer lesen darf, darf auch hinein
        else if (!rw) x = 0
        mode = (mode & ~(7 << shift)) | ((rw | x) << shift)
    }
    readonly property bool startbar: mode >= 0 && (mode & 0o100) !== 0
    function setzeStartbar(an) {
        let m = mode & ~0o111
        if (an) for (const s of [6, 3, 0]) if ((m >> s) & 4) m |= 1 << s
        mode = m
    }

    anchors.centerIn: Overlay.overlay
    width: Math.min(740, (parent ? parent.width : 740) - 40)
    modal: true
    focus: true
    padding: 0
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
    background: Rectangle { radius: 20; color: Theme.surface; border.color: Theme.hairline }
    onClosed: mode = originalMode            // Abbrechen / Esc: nichts übernehmen

    contentItem: Item {
        implicitHeight: Math.max(links.implicitHeight, rechts.implicitHeight + 48)
        clip: true

        // ---- links: Vorschau, Name, Knöpfe ----
        Rectangle {
            id: linksFlaeche
            x: 1; y: 1
            width: 279
            height: parent.height - 2
            radius: 19
            color: Theme.footer
            Rectangle { anchors.right: parent.right; width: 20; height: parent.height; color: parent.color }
        }
        Column {
            id: links
            width: 280
            padding: 22
            spacing: 14

            Rectangle {
                width: 236
                height: 177
                radius: 14
                color: Theme.raised
                Image {
                    id: bildVorschau
                    anchors.fill: parent
                    anchors.margins: 6
                    visible: dlg.bild && status === Image.Ready
                    source: dlg.bild ? "file://" + (dlg.info.path || "").split("/").map(encodeURIComponent).join("/") : ""
                    sourceSize.width: 472
                    sourceSize.height: 354
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    smooth: true
                }
                FileGlyph {
                    anchors.centerIn: parent
                    visible: !bildVorschau.visible
                    size: 88
                    isDir: dlg.ordner
                    tint: dlg.info.tint || Theme.accent
                    ext: dlg.info.ext || ""
                }
            }
            Column {
                width: 236
                spacing: 4
                Text {
                    width: parent.width
                    text: dlg.info.name || ""
                    wrapMode: Text.WrapAnywhere
                    maximumLineCount: 3
                    elide: Text.ElideMiddle
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 17
                    font.bold: true
                }
                Text {
                    width: parent.width
                    text: [dlg.info.type, (dlg.info.size || "").split(" (")[0]].filter(t => t).join(" · ")
                    elide: Text.ElideRight
                    color: Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
            Column {
                visible: dlg.eine && !!dlg.info.path
                width: 236
                spacing: 6
                Repeater {
                    model: [["files", I18n.tr("Ordner öffnen"), 0], ["copy", I18n.tr("Pfad kopieren"), 1]]
                    delegate: Rectangle {
                        id: knopf
                        function los() {
                            if (modelData[2] === 0) { dlg.close(); fm.showInFolder(dlg.info.path) }
                            else fm.copyPath(dlg.info.path)
                        }
                        width: 236
                        height: 38
                        radius: 10
                        color: km.containsMouse ? Theme.hover : Theme.surface
                        border.color: Theme.hairline
                        Row {
                            anchors.centerIn: parent
                            spacing: 8
                            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: modelData[0]; size: 15 }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData[1]
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.bold: true
                            }
                        }
                        MouseArea {
                            id: km
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: knopf.los()
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData[1]
                        Accessible.onPressAction: knopf.los()
                    }
                }
            }
        }

        // ---- rechts: Details und Rechte ----
        Column {
            id: rechts
            x: 280 + 26
            y: 24
            width: parent.width - x - 26
            spacing: 18

            Text {
                text: I18n.tr("DETAILS")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                font.bold: true
                font.letterSpacing: 1
            }
            Column {
                width: parent.width
                spacing: 10
                Repeater {
                    model: [
                        [I18n.tr("Art"), dlg.info.type], [I18n.tr("Ort"), dlg.info.location],
                        [I18n.tr("Größe"), dlg.info.size], [I18n.tr("Geändert"), dlg.info.changed],
                        [I18n.tr("Besitzer"), dlg.info.owner]
                    ].filter(r => r[1])
                    delegate: Row {
                        spacing: 14
                        Text { width: 96; text: modelData[0]; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        Text {
                            width: rechts.width - 110
                            text: modelData[1]
                            wrapMode: Text.WrapAnywhere
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                        }
                    }
                }
            }

            Rectangle { width: parent.width; height: 1; color: Theme.hairline }

            // Rechte ließen sich nicht abfragen (z. B. Gibeon Server noch ohne diese Funktion)
            Text {
                visible: dlg.mode < 0 && !!dlg.info.modeHint
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Rechte: ") + (dlg.info.modeHint || "")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            Column {
                visible: dlg.mode >= 0
                width: parent.width
                spacing: 12
                Item {
                    width: parent.width
                    height: rTitel.implicitHeight
                    Text {
                        id: rTitel
                        text: I18n.tr("RECHTE")
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: true
                        font.letterSpacing: 1
                    }
                    Text {
                        anchors.right: parent.right
                        text: dlg.mode >= 0 ? ("00" + dlg.mode.toString(8)).slice(-3) : ""
                        color: Theme.textMuted
                        font.family: "monospace"
                        font.pixelSize: 12
                    }
                }
                Repeater {
                    model: [
                        [dlg.info.owner ? I18n.tr("Ich ({name})").replace("{name}", dlg.info.owner) : I18n.tr("Besitzer"), I18n.tr("Besitzer"), 6],
                        [dlg.info.group ? I18n.tr("Gruppe {name}").replace("{name}", dlg.info.group) : I18n.tr("Gruppe"), I18n.tr("Konten in der Gruppe"), 3],
                        [I18n.tr("Alle anderen"), I18n.tr("Jedes Konto auf diesem PC"), 0]
                    ]
                    delegate: Item {
                        width: rechts.width
                        height: 40
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - auswahl.width - 12
                            Text {
                                width: parent.width
                                text: modelData[0]
                                elide: Text.ElideRight
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.bold: true
                            }
                            Text {
                                text: modelData[1]
                                color: Theme.textMuted
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                            }
                        }
                        CCombo {
                            id: auswahl
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            width: 200
                            implicitHeight: 38
                            label: modelData[0]
                            model: dlg.stufen
                            value: dlg.stufeVon(modelData[2])
                            onActivated: (text) => dlg.setzeStufe(modelData[2], text)
                        }
                    }
                }
                // Ausführen (nur Dateien): z. B. Skripte und AppImages
                Item {
                    visible: !dlg.ordner
                    width: startZeile.implicitWidth
                    height: 24
                    Row {
                        id: startZeile
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 10
                        Rectangle {
                            width: 20; height: 20; radius: 6
                            anchors.verticalCenter: parent.verticalCenter
                            color: dlg.startbar ? Theme.accent : (sm.containsMouse ? Theme.tint(0.1) : Theme.tint(0.05))
                            border.color: dlg.startbar ? Theme.accent : Theme.tint(0.25)
                            Text { anchors.centerIn: parent; visible: dlg.startbar; text: "✓"; color: Theme.accentText; font.pixelSize: 13; font.bold: true }
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: I18n.tr("Darf als Programm gestartet werden")
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                        }
                    }
                    MouseArea {
                        id: sm
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: dlg.setzeStartbar(!dlg.startbar)
                    }
                    Accessible.role: Accessible.CheckBox
                    Accessible.checked: dlg.startbar
                    Accessible.name: I18n.tr("Darf als Programm gestartet werden")
                    Accessible.onToggleAction: dlg.setzeStartbar(!dlg.startbar)
                }
            }

            Row {
                anchors.right: parent.right
                spacing: 10
                bottomPadding: 22
                CButton { text: I18n.tr("Abbrechen"); onClicked: dlg.close() }
                CButton {
                    text: I18n.tr("Fertig")
                    primary: true
                    onClicked: {
                        if (dlg.mode >= 0 && dlg.mode !== dlg.originalMode) {
                            if (!fm.setPermissions(dlg.info.path, dlg.mode)) return   // Hinweis kommt vom Dateibrowser
                            dlg.originalMode = dlg.mode
                        }
                        dlg.close()
                    }
                }
            }
        }
    }
}
