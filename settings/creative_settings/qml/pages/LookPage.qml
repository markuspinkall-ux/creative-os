import QtQuick
import Creative
import ".."

SettingsPage {
    id: root
    PageHeader {
        title: I18n.tr("Darstellung")
        subtitle: I18n.tr("Design, Hintergrundbild, Musik-Visualizer, Leistungsanzeige, Widgets")
        CButton { text: I18n.tr("Aktualisieren"); onClicked: look.refresh() }
    }

    Card {
        title: I18n.tr("Design")
        subtitle: I18n.tr("Aurora – hell, mit sanft bewegten Pastellwellen und Akzent in Indigo")
        Row {
            spacing: 16
            bottomPadding: 14
            Rectangle {
                width: 220; height: 124; radius: 14
                clip: true
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#fde9e4" }
                    GradientStop { position: 0.5; color: "#eaf1fd" }
                    GradientStop { position: 1; color: "#efe6fd" }
                }
                border.color: Theme.hairline
                Rectangle { x: -20; y: 70; width: 260; height: 70; radius: 35; rotation: -6; opacity: 0.7
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#bfe8f2" } GradientStop { position: 0.5; color: "#c3d3fb" } GradientStop { position: 1; color: "#dcc9fb" } } }
                Rectangle { x: 24; y: 18; width: 110; height: 56; radius: 10; color: Qt.rgba(1, 1, 1, 0.8); border.color: "#e0e3f0" }
                Rectangle { x: 30; y: 26; width: 34; height: 8; radius: 4; color: Theme.accent }
                Rectangle { x: 12; width: parent.width - 24; height: 16; radius: 8; anchors.bottom: parent.bottom; anchors.bottomMargin: 8
                    color: Qt.rgba(1, 1, 1, 0.85); border.color: "#e0e3f0" }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.max(160, root.width - 300)
                wrapMode: Text.WordWrap
                text: I18n.tr("Gibeon OS hat ein einheitliches Design. Farben und Akzent sind fest, damit Taskleiste, Startmenü und alle Gibeon-Programme zusammenpassen.")
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
            }
        }
    }

    Card {
        title: I18n.tr("Glas des Startmenüs")
        subtitle: I18n.tr("Wie durchsichtig das Glas des Startmenüs ist")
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
                { k: "weather", t: I18n.tr("Wetter"), h: I18n.tr("Wetter, Regenradar und Vorhersage für deinen Ort") },
                { k: "kalender", t: I18n.tr("Kalender"), h: I18n.tr("Monatsansicht und deine Termine (iCal)") },
                { k: "boerse", t: I18n.tr("Börse"), h: I18n.tr("Kurse mit Tagesverlauf") },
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
