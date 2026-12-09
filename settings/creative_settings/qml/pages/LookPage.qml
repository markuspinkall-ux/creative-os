import QtQuick
import Creative
import ".."

SettingsPage {
    id: root
    PageHeader {
        title: I18n.tr("Darstellung")
        subtitle: I18n.tr("Design, Akzentfarbe, Hintergrundbild, Musik-Visualizer, Leistungsanzeige, Widgets")
        CButton { text: I18n.tr("Aktualisieren"); onClicked: look.refresh() }
    }

    Card {
        title: I18n.tr("Design")
        subtitle: I18n.tr("Gilt für Taskleiste, Startmenü, Einstellungen und alle Gibeon-Programme")
        Row {
            spacing: 14
            bottomPadding: 6
            Repeater {
                model: [
                    { id: "graphit", name: I18n.tr("Graphit"), hint: I18n.tr("dunkel"), ground: "#12151b", win: "#1c2029", bar: "#232836", line: "#2a303d" },
                    { id: "porzellan", name: I18n.tr("Porzellan"), hint: I18n.tr("hell"), ground: "#e9eef6", win: "#ffffff", bar: "#ffffff", line: "#d9dfe9" }
                ]
                delegate: Rectangle {
                    readonly property bool current: look.design === modelData.id
                    width: 220; height: 156; radius: 14
                    color: Theme.raised
                    border.color: current ? Theme.accent : (dm.containsMouse ? Theme.tint(0.25) : Theme.hairline)
                    border.width: current ? 3 : 1
                    Rectangle {
                        x: 10; y: 10; width: parent.width - 20; height: 100; radius: 10
                        color: modelData.ground
                        Rectangle { x: 14; y: 12; width: 110; height: 58; radius: 8; color: modelData.win; border.color: modelData.line }
                        Rectangle { x: 18; y: 18; width: 34; height: 8; radius: 4; color: Theme.accent }
                        Rectangle { x: 10; width: parent.width - 20; height: 14; radius: 7; anchors.bottom: parent.bottom; anchors.bottomMargin: 8; color: modelData.bar; border.color: modelData.line }
                    }
                    Text {
                        x: 14; anchors.bottom: parent.bottom; anchors.bottomMargin: 12
                        text: (parent.current ? "✓ " : "") + modelData.name + "  ·  " + modelData.hint
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: parent.current
                    }
                    MouseArea { id: dm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: look.setDesign(modelData.id) }
                    Accessible.role: Accessible.Button
                    Accessible.name: I18n.tr("Design ") + modelData.name
                }
            }
        }
        SettingRow {
            label: I18n.tr("Akzentfarbe")
            hint: I18n.tr("Knöpfe, Auswahl, Schalter und Markierungen – der Hintergrund „Welle“ färbt sich mit")
            last: true
            Row {
                spacing: 10
                Repeater {
                    model: [
                        { id: "blau", name: I18n.tr("Blau"), dark: "#8fb3ff", light: "#3d6fe0" },
                        { id: "gruen", name: I18n.tr("Grün"), dark: "#6fdcc0", light: "#1f9e7f" },
                        { id: "orange", name: I18n.tr("Orange"), dark: "#ffb07a", light: "#d9773a" },
                        { id: "lila", name: I18n.tr("Lila"), dark: "#c3a6ff", light: "#7c4ddb" },
                        { id: "grau", name: I18n.tr("Grau"), dark: "#444448", light: "#505055" }
                    ]
                    delegate: Rectangle {
                        readonly property bool current: look.accent === modelData.id
                        width: 30; height: 30; radius: 15
                        color: Theme.light ? modelData.light : modelData.dark
                        border.width: current ? 3 : 0
                        border.color: Theme.text
                        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: look.setAccent(modelData.id) }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Akzentfarbe ") + modelData.name
                    }
                }
            }
        }
        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            topPadding: 6
            text: I18n.tr("Beim Umschalten lädt die Taskleiste kurz neu. Offene Programme übernehmen das Design beim nächsten Start.")
            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
        }
    }

    Card {
        title: I18n.tr("Fenster und Startmenü")
        subtitle: I18n.tr("Passen sich der Akzentfarbe an – so dezent wie das Design selbst")
        SettingRow {
            label: I18n.tr("In der Akzentfarbe tönen")
            hint: I18n.tr("Fenster, Fensterrahmen und Startmenü nehmen den Farbton der Akzentfarbe an. Bei Blau bleibt alles wie im Design, bei Grau wird es neutral grau.")
            CSwitch {
                checked: look.accentTint
                label: I18n.tr("In der Akzentfarbe tönen")
                onToggled: (v) => look.setAccentTint(v)
            }
        }
        SettingRow {
            label: I18n.tr("Deckkraft des Startmenüs")
            hint: I18n.tr("10 % = fast durchsichtig, 100 % = undurchsichtig")
            last: true
            Row {
                spacing: 12
                CSwitch {
                    anchors.verticalCenter: parent.verticalCenter
                    checked: look.menuOpacity > 0
                    label: I18n.tr("Eigene Deckkraft für das Startmenü")
                    onToggled: (v) => look.setMenuOpacity(v ? Math.round(menuOp.value) : 0)
                }
                CSlider {
                    id: menuOp
                    anchors.verticalCenter: parent.verticalCenter
                    width: 220
                    from: 10; to: 100; stepSize: 5
                    value: look.menuOpacity > 0 ? look.menuOpacity : 70
                    enabled: look.menuOpacity > 0
                    opacity: enabled ? 1 : 0.4
                    onPressedChanged: if (!pressed) look.setMenuOpacity(Math.round(value))
                    Accessible.name: I18n.tr("Deckkraft des Startmenüs")
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 44
                    text: Math.round(menuOp.value) + " %"
                    color: Theme.text
                    opacity: menuOp.enabled ? 1 : 0.45
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
        }
    }

    Card {
        title: I18n.tr("Hintergrundbild")
        subtitle: I18n.tr("Eigene Bilder: direkt in den Ordner „Bilder“ legen – nur die erscheinen hier, Unterordner nicht.")
        Flow {
            id: flow
            width: parent.width
            spacing: 12
            bottomPadding: 6
            Repeater {
                model: look.images
                delegate: Rectangle {
                    readonly property bool current: modelData.path === look.current
                    width: 200
                    height: 140
                    radius: 12
                    color: Theme.ground
                    border.color: current ? Theme.accent : (tm.containsMouse ? Theme.tint(0.25) : Theme.tint(0.08))
                    border.width: current ? 3 : 1
                    Image {
                        anchors.fill: parent
                        anchors.margins: 4
                        anchors.bottomMargin: 28
                        source: modelData.url
                        sourceSize.width: 400
                        sourceSize.height: 240
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        clip: true
                    }
                    Text {
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 7
                        x: 10
                        width: parent.width - 20
                        elide: Text.ElideRight
                        text: (parent.current ? "✓ " : "") + modelData.label
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.bold: parent.current
                    }
                    MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: look.setWallpaper(modelData.path) }
                    Accessible.role: Accessible.Button
                    Accessible.name: I18n.tr("Hintergrundbild ") + modelData.label
                }
            }
        }
        SettingRow {
            label: I18n.tr("Hintergrund bewegt")
            readonly property bool moving: look.current === "" || look.current.indexOf("szene:") === 0
            hint: moving ? I18n.tr("Lichtbänder wogen, Lichtpunkte funkeln – pausiert, sobald ein Fenster den Schreibtisch verdeckt")
                         : I18n.tr("Nur bei den mitgelieferten bewegten Hintergründen")
            enabled: moving
            opacity: enabled ? 1 : 0.45
            last: true
            CSwitch {
                checked: look.wallpaperAnimated
                label: I18n.tr("Hintergrund bewegt")
                onToggled: (v) => look.setWallpaperAnimated(v)
            }
        }
    }

    Card {
        title: I18n.tr("Musik-Visualizer")
        subtitle: I18n.tr("Balken hinter der Taskleiste, wenn Musik läuft")
        SettingRow {
            label: I18n.tr("Visualizer anzeigen")
            hint: I18n.tr("Aus = keine Balken und keine Messung im Hintergrund")
            CSwitch {
                checked: look.visualizer
                label: I18n.tr("Musik-Visualizer anzeigen")
                onToggled: (v) => look.setVisualizer(v)
            }
        }
        SettingRow {
            label: I18n.tr("Deckkraft")
            hint: I18n.tr("Wie kräftig die Balken zu sehen sind")
            last: true
            enabled: look.visualizer
            opacity: enabled ? 1 : 0.45
            Row {
                spacing: 12
                CSlider {
                    id: vizOpacity
                    anchors.verticalCenter: parent.verticalCenter
                    width: 220
                    from: 10; to: 100; stepSize: 5
                    value: Math.round(look.visualizerOpacity * 100)
                    onMoved: look.setVisualizerOpacity(value / 100)
                    Accessible.name: I18n.tr("Deckkraft des Visualizers")
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 44
                    text: Math.round(vizOpacity.value) + " %"
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
            }
        }
    }

    Card {
        title: I18n.tr("Systemtray")
        subtitle: I18n.tr("WLAN, Ton, Bluetooth, Tastatur und die Symbole anderer Programme")
        SettingRow {
            label: I18n.tr("Position")
            hint: look.trayPosition === "taskleiste"
                  ? I18n.tr("In der Taskleiste vor der Uhr, im gleichen Glasfeld wie die Uhr. Die obere Leiste entfällt.")
                  : I18n.tr("Oben links in der oberen Leiste. Bei maximiertem Fenster fährt sie weg und kommt wieder, wenn die Maus oben links an den Rand geht.")
            last: true
            Row {
                spacing: 8
                CButton {
                    text: I18n.tr("Oben links")
                    primary: look.trayPosition !== "taskleiste"
                    onClicked: look.setTrayPosition("oben")
                }
                CButton {
                    text: I18n.tr("Taskleiste (vor der Uhr)")
                    primary: look.trayPosition === "taskleiste"
                    onClicked: look.setTrayPosition("taskleiste")
                }
            }
        }
    }

    Card {
        title: I18n.tr("Startmenü")
        subtitle: I18n.tr("Wie die Apps im Startmenü sortiert sind")
        SettingRow {
            label: I18n.tr("Ansicht")
            hint: look.startMenuStyle === "alphabet" ? I18n.tr("Alle Apps von A bis Z, wie früher")
                  : (look.startMenuStyle === "kacheln" ? I18n.tr("Oben eine Leiste mit Kategorien, darunter die Apps als Kacheln")
                                                       : I18n.tr("Apps nach Kategorien (Internet, Kreativ und Medien, Büro, Spiele …), immer aufgeklappt"))
            Row {
                spacing: 8
                CButton { text: I18n.tr("Kategorien"); primary: look.startMenuStyle === "kategorien"; onClicked: look.setStartMenuStyle("kategorien") }
                CButton { text: "A–Z"; primary: look.startMenuStyle === "alphabet"; onClicked: look.setStartMenuStyle("alphabet") }
                CButton { text: I18n.tr("Kacheln"); primary: look.startMenuStyle === "kacheln"; onClicked: look.setStartMenuStyle("kacheln") }
            }
        }
        SettingRow {
            label: I18n.tr("Schnellstart unter der Suche")
            hint: (look.startMenuQuick === "kacheln" ? I18n.tr("Vier Kacheln mit Symbol und Namen")
                   : look.startMenuQuick === "chips" ? I18n.tr("Zwei Reihen mit Symbol und Namen nebeneinander, in der Akzentfarbe")
                                                     : I18n.tr("Runde Knöpfe mit dem Namen darunter"))
                  + I18n.tr(" – für Dateien, Terminal, Systemsteuerung und Software")
            last: true
            Row {
                spacing: 8
                CButton { text: I18n.tr("Symbole"); primary: look.startMenuQuick === "symbole"; onClicked: look.setStartMenuQuick("symbole") }
                CButton { text: I18n.tr("Kacheln"); primary: look.startMenuQuick === "kacheln"; onClicked: look.setStartMenuQuick("kacheln") }
                CButton { text: I18n.tr("Chips"); primary: look.startMenuQuick === "chips"; onClicked: look.setStartMenuQuick("chips") }
            }
        }
    }

    Card {
        title: I18n.tr("Taskleiste")
        subtitle: I18n.tr("Reihenfolge der angehefteten Apps")
        SettingRow {
            label: I18n.tr("Nach Nutzung sortieren")
            hint: I18n.tr("Die meistgenutzte App steht vorne. Umsortiert wird beim Anmelden, damit nichts unter der Maus wegspringt. Aus: die Reihenfolge, in der du die Apps angeheftet hast.")
            last: true
            CSwitch {
                checked: look.sortByUse
                label: I18n.tr("Taskleiste nach Nutzung sortieren")
                onToggled: (v) => look.setSortByUse(v)
            }
        }
    }

    Card {
        title: I18n.tr("Gerade läuft")
        subtitle: I18n.tr("Interpret und Titel des laufenden Liedes mittig in der Taskleiste")
        SettingRow {
            label: I18n.tr("In der Taskleiste anzeigen")
            hint: I18n.tr("Gilt für den Player, YouTube Music und andere Musikprogramme")
            last: true
            CSwitch {
                checked: look.nowPlaying
                label: I18n.tr("Interpret und Titel in der Taskleiste anzeigen")
                onToggled: (v) => look.setNowPlaying(v)
            }
        }
    }

    Card {
        title: I18n.tr("Leistungsanzeige")
        subtitle: I18n.tr("CPU, Arbeitsspeicher, Datenträger und Netzwerk oben rechts auf dem Schreibtisch")
        SettingRow {
            label: I18n.tr("Auf dem Schreibtisch anzeigen")
            last: true
            CSwitch {
                checked: look.desktopStats
                label: I18n.tr("Leistungsanzeige anzeigen")
                onToggled: (v) => look.setDesktopStats(v)
            }
        }
    }

    Card {
        title: I18n.tr("Widgets")
        subtitle: I18n.tr("Auf dem Schreibtisch – wie in Widgets. Ort, Feeds und Kanäle stellst du am Widget selbst ein")
        Repeater {
            model: [
                { k: "shelf", t: I18n.tr("Ablage"), h: I18n.tr("Dateien kurz zwischenlagern") },
                { k: "weather", t: I18n.tr("Wetter"), h: I18n.tr("Wetter für deinen Ort (Daten: Open-Meteo)") },
                { k: "rss", t: "RSS-Nachrichten", h: I18n.tr("Schlagzeilen aus bis zu fünf Feeds") },
                { k: "ki", t: "Qwen 4", h: I18n.tr("Lokale KI zum Fragen und Formulieren (Open Source)") },
                { k: "uebersetzer", t: I18n.tr("Übersetzer"), h: I18n.tr("Deutsch ↔ Englisch offline, weitere Sprachen ladbar") },
                { k: "twitch", t: I18n.tr("Twitch-Favoriten"), h: I18n.tr("Wer von deinen Kanälen gerade live ist") },
                { k: "clock", t: I18n.tr("Analoge Uhr"), h: look.widgets.clockInstalled ? I18n.tr("Uhr mit Sekundenzeiger") : I18n.tr("Erst in Widgets herunterladen") },
                { k: "notes", t: I18n.tr("Notizen"), h: look.widgets.notesInstalled ? I18n.tr("Notizzettel, wird automatisch gespeichert") : I18n.tr("Erst in Widgets installieren") }
            ]
            delegate: SettingRow {
                required property var modelData
                label: modelData.t
                hint: modelData.h
                enabled: look.widgets.shell && (modelData.k !== "clock" || look.widgets.clockInstalled)
                         && (modelData.k !== "notes" || look.widgets.notesInstalled)
                opacity: enabled ? 1 : 0.45
                CSwitch {
                    checked: !!look.widgets[modelData.k]
                    label: modelData.t + I18n.tr(" anzeigen")
                    onToggled: (v) => look.setGadget(modelData.k, v)
                }
            }
        }
        SettingRow {
            label: I18n.tr("Bildschirm und mehr")
            hint: look.widgets.shell ? I18n.tr("Auf welchem Monitor ein Widget erscheint, neue Widgets herunterladen")
                                     : I18n.tr("Der Schreibtisch ist gerade nicht erreichbar – Widgets lassen sich nach der Anmeldung schalten")
            last: true
            CButton { text: I18n.tr("Widgets öffnen"); onClicked: look.openWidgets() }
        }
    }

    // Startmenü-Karte: zuerst nur der erste Eintrag; beim Drüberfahren (oder Klick auf „weitere“)
    // klappt sie auf und bleibt offen, solange die Seite offen ist.
    property bool startMenuOpen: false

    Card {
        title: I18n.tr("Ausgeblendete Apps")
        subtitle: I18n.tr("Apps, die du im Startmenü per Rechtsklick › „Aus Startmenü entfernen“ ausgeblendet hast")
        HoverHandler {
            onHoveredChanged: if (hovered && look.hiddenApps.length > 1) root.startMenuOpen = true
        }
        Repeater {
            model: look.hiddenApps
            delegate: SettingRow {
                required property var modelData
                required property int index
                visible: index === 0 || root.startMenuOpen
                label: modelData.name
                hint: I18n.tr("Ausgeblendet")
                last: root.startMenuOpen ? index === look.hiddenApps.length - 1
                                         : look.hiddenApps.length === 1
                CButton {
                    text: I18n.tr("Wieder anzeigen")
                    onClicked: look.showInStartMenu(modelData.desktopId)
                }
            }
        }
        SettingRow {
            visible: !root.startMenuOpen && look.hiddenApps.length > 1
            label: "+ " + (look.hiddenApps.length - 1) + (look.hiddenApps.length === 2 ? I18n.tr(" weitere App") : I18n.tr(" weitere Apps"))
            hint: I18n.tr("Mit der Maus drüberfahren, um alle zu sehen")
            last: true
            CButton { text: I18n.tr("Alle zeigen"); onClicked: root.startMenuOpen = true }
        }
        SettingRow {
            visible: look.hiddenApps.length === 0
            label: I18n.tr("Keine ausgeblendeten Apps")
            hint: I18n.tr("Alle Apps erscheinen im Startmenü")
            last: true
        }
    }

    Component.onCompleted: look.refreshHiddenApps()
}
