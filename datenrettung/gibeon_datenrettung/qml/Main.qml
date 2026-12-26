import QtQuick
import QtQuick.Window
import QtQuick.Dialogs
import Creative

// Gibeon Datenrettung – Layout „Live-Galerie“: links Fortschritt und Schritte, rechts die gefundenen Fotos.
Window {
    id: win
    width: 1180
    height: 760
    minimumWidth: 980
    minimumHeight: 640
    visible: true
    title: I18n.tr("Datenrettung")
    color: "#eef0f8"

    readonly property color ink: "#1b1f3a"
    readonly property color muted: "#5a5f78"
    readonly property color accent: "#4f5be3"
    readonly property color hair: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.08)
    readonly property string font: Theme.fontFamily
    property string filter: "alle"
    property bool loeschenFragen: false

    FileDialog {
        id: abbildDialog
        title: I18n.tr("Kopie einer Speicherkarte öffnen")
        nameFilters: [I18n.tr("Abbilder (*.img *.dd *.iso *.bin)"), I18n.tr("Alle Dateien (*)")]
        onAccepted: rettung.abbildWaehlen(selectedFile.toString())
    }
    FolderDialog {
        id: ablageDialog
        title: I18n.tr("Speicherort für die Kopie")
        onAccepted: rettung.ablageWaehlen(selectedFolder.toString())
    }

    // ---- Kopfleiste ----------------------------------------------------------------------------
    Rectangle {
        id: kopf
        width: parent.width; height: 68
        color: Qt.rgba(1, 1, 1, 0.88)
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.hair }
        Row {
            anchors.left: parent.left; anchors.leftMargin: 28; anchors.verticalCenter: parent.verticalCenter
            spacing: 14
            Image { source: "rettung-symbol.svg"; width: 38; height: 38; sourceSize: Qt.size(76, 76); anchors.verticalCenter: parent.verticalCenter }
            Text { text: I18n.tr("Datenrettung"); color: win.ink; font.family: win.font; font.pixelSize: 17; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
            Rectangle {
                visible: rettung.phase !== "wahl"
                anchors.verticalCenter: parent.verticalCenter
                height: 26; radius: 13; width: chip.implicitWidth + 24; color: "#eceef8"
                Text { id: chip; anchors.centerIn: parent; text: rettung.name; color: win.accent; font.family: win.font; font.pixelSize: 12; font.bold: true }
            }
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 28; anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            KnopfHell { visible: rettung.phase === "kopie" || rettung.phase === "suche"; text: I18n.tr("Anhalten"); onClicked: rettung.anhalten() }
            KnopfHell { visible: rettung.phase === "fertig"; text: I18n.tr("Neu anfangen"); onClicked: rettung.neuAnfangen() }
        }
    }

    // ---- Linke Spalte: Fortschritt -------------------------------------------------------------
    Column {
        id: links
        anchors.top: kopf.bottom; anchors.left: parent.left; anchors.margins: 24
        width: 300; spacing: 16

        Rectangle {
            width: parent.width; height: stand.implicitHeight + 40; radius: 22
            color: "white"; border.color: win.hair
            Column {
                id: stand
                x: 20; y: 20; width: parent.width - 40; spacing: 10
                Text {
                    text: rettung.phase === "wahl" ? I18n.tr("BEREIT") : rettung.phase === "kopie" ? I18n.tr("SICHERE KOPIE")
                          : rettung.phase === "suche" ? I18n.tr("SUCHE LÄUFT") : I18n.tr("FERTIG")
                    color: win.accent; font.family: win.font; font.pixelSize: 13; font.bold: true; font.letterSpacing: 1
                }
                Text {
                    text: rettung.phase === "wahl" ? "–" : rettung.phase === "kopie" ? Math.floor(rettung.kopieAnteil * 100) + " %" : String(rettung.fotos)
                    color: win.ink; font.family: win.font; font.pixelSize: 44; font.bold: true
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: rettung.phase === "wahl" ? I18n.tr("Wähle rechts die Speicherkarte.")
                          : rettung.phase === "kopie" ? rettung.kopieText
                          : (rettung.videos === 1 ? I18n.tr("Fotos gefunden, 1 Video") : I18n.tr("Fotos gefunden, {n} Videos").replace("{n}", rettung.videos))
                    color: win.muted; font.family: win.font; font.pixelSize: 14
                }
                Rectangle {
                    visible: rettung.phase === "kopie" || rettung.phase === "suche"
                    width: parent.width; height: 10; radius: 5; color: "#e3e6f2"; clip: true
                    Rectangle {
                        height: parent.height; radius: 5
                        width: parent.width * (rettung.phase === "kopie" ? rettung.kopieAnteil : rettung.suchAnteil)
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#5b67f0" } GradientStop { position: 1; color: "#8b5cf6" } }
                    }
                }
                Text {
                    visible: rettung.phase === "suche"
                    text: rettung.suchText; color: win.muted; font.family: win.font; font.pixelSize: 12
                }
            }
        }

        Rectangle {
            width: parent.width; height: stufen.implicitHeight + 36; radius: 22
            color: "white"; border.color: win.hair
            Column {
                id: stufen
                x: 20; y: 18; width: parent.width - 40; spacing: 14
                Repeater {
                    model: [
                        { t: I18n.tr("Sichere Kopie"), n: 1 },
                        { t: I18n.tr("Fotos suchen"), n: 2 },
                        { t: I18n.tr("Retten"), n: 3 }
                    ]
                    Row {
                        readonly property int stufe: rettung.phase === "wahl" ? 0 : rettung.phase === "kopie" ? 1 : rettung.phase === "suche" ? 2 : 3
                        readonly property bool fertig: stufe > modelData.n || (modelData.n === 3 && rettung.gespeichert.length > 0 && rettung.phase === "fertig")
                        readonly property bool aktiv: stufe === modelData.n
                        spacing: 10
                        Rectangle {
                            width: 22; height: 22; radius: 11; anchors.verticalCenter: parent.verticalCenter
                            color: parent.fertig ? "#1f9e7f" : parent.aktiv ? win.accent : "#c9cde0"
                            Text {
                                anchors.centerIn: parent
                                text: parent.parent.fertig ? "✓" : String(modelData.n)
                                color: "white"; font.family: win.font; font.pixelSize: 12; font.bold: true
                            }
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            Text { text: modelData.t; color: win.ink; font.family: win.font; font.pixelSize: 14; font.weight: Font.DemiBold }
                            Text {
                                width: 220; wrapMode: Text.WordWrap
                                color: win.muted; font.family: win.font; font.pixelSize: 12
                                text: modelData.n === 1 ? (parent.parent.stufe > 1 && !rettung.eigeneKopie ? I18n.tr("gespeicherte Kopie geöffnet")
                                                           : parent.parent.stufe > 1 && rettung.stellen === 1 ? I18n.tr("fertig · 1 unlesbare Stelle übersprungen")
                                                           : parent.parent.stufe > 1 && rettung.stellen > 1 ? I18n.tr("fertig · {n} unlesbare Stellen übersprungen").replace("{n}", rettung.stellen)
                                                           : parent.parent.stufe > 1 ? I18n.tr("fertig · alles gelesen") : I18n.tr("Karte einmal komplett auslesen"))
                                    : modelData.n === 2 ? (parent.parent.stufe > 2 ? I18n.tr("fertig") : parent.parent.aktiv ? I18n.tr("läuft in der Kopie") : I18n.tr("in der Kopie stöbern"))
                                    : I18n.tr("Auswählen und speichern")
                            }
                        }
                    }
                }
            }
        }
    }
    Text {
        anchors.left: links.left; anchors.bottom: parent.bottom; anchors.bottomMargin: 26
        width: links.width; wrapMode: Text.WordWrap
        text: I18n.tr("Die Karte wird nur gelesen, nie beschrieben. Dateinamen gehen bei kaputten Karten oft verloren – Gibeon ordnet die Fotos deshalb nach Aufnahmedatum.")
        color: win.muted; font.family: win.font; font.pixelSize: 12; lineHeight: 1.2
    }

    // ---- Rechte Seite --------------------------------------------------------------------------
    Item {
        id: rechts
        anchors.top: kopf.bottom; anchors.bottom: parent.bottom; anchors.right: parent.right
        anchors.left: links.right; anchors.margins: 24; anchors.leftMargin: 4

        // Fehler/Hinweis
        Rectangle {
            id: hinweis
            visible: rettung.fehler.length > 0
            width: parent.width; height: visible ? hinweisText.implicitHeight + 24 : 0
            radius: 14; color: "#fdecec"; border.color: "#f5c2c2"
            Text { id: hinweisText; x: 16; y: 12; width: parent.width - 32; wrapMode: Text.WordWrap; text: rettung.fehler; color: "#8a2424"; font.family: win.font; font.pixelSize: 13 }
        }

        // ===== Auswahl ========================================================================
        Column {
            visible: rettung.phase === "wahl"
            anchors.top: hinweis.bottom; anchors.topMargin: hinweis.visible ? 14 : 0
            width: parent.width; spacing: 12
            Text { text: I18n.tr("Welche Karte soll gerettet werden?"); color: win.ink; font.family: win.font; font.pixelSize: 26; font.bold: true }
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: I18n.tr("Steck die Speicherkarte in den Kartenleser. Nicht formatieren, auch wenn das System es anbietet.")
                color: win.muted; font.family: win.font; font.pixelSize: 14
            }
            Item { width: 1; height: 4 }
            Repeater {
                model: rettung.laufwerke
                Laufwerk {
                    width: rechts.width
                    titel: modelData.name; info: modelData.info
                    zustand: modelData.lesbar ? I18n.tr("lesbar") : I18n.tr("beschädigt?")
                    gut: modelData.lesbar
                    an: rettung.wahl === index
                    onGewaehlt: rettung.waehle(index)
                }
            }
            Rectangle {
                visible: rettung.laufwerke.length === 0
                width: rechts.width; height: 76; radius: 20; color: Qt.rgba(1, 1, 1, 0.7); border.color: win.hair
                Text {
                    anchors.left: parent.left; anchors.leftMargin: 20; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 180; wrapMode: Text.WordWrap
                    text: I18n.tr("Keine Speicherkarte gefunden. Steck sie ein und tippe auf „Neu suchen“.")
                    color: win.muted; font.family: win.font; font.pixelSize: 14
                }
                KnopfHell { anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Neu suchen"); onClicked: rettung.neuLaden() }
            }
            Laufwerk {
                width: rechts.width
                titel: rettung.wahl === -2 ? rettung.abbildDatei : I18n.tr("Gespeicherte Kopie öffnen")
                info: I18n.tr("Eine früher gezogene Kopie (.img) durchsuchen")
                zustand: I18n.tr("Abbild")
                datei: true
                an: rettung.wahl === -2
                onGewaehlt: abbildDialog.open()
            }
        }

        // ===== Kopie: Landkarte ===============================================================
        Rectangle {
            visible: rettung.phase === "kopie"
            anchors.top: hinweis.bottom; anchors.bottom: parent.bottom
            width: parent.width; radius: 24; color: "white"; border.color: win.hair
            Column {
                x: 22; y: 20; width: parent.width - 44; spacing: 14
                Text { text: I18n.tr("Die Karte wird einmal komplett gelesen"); color: win.ink; font.family: win.font; font.pixelSize: 20; font.bold: true }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Jedes Kästchen ist ein Stück der Karte. Erst kommen die guten Stellen, unlesbare werden am Ende noch einmal versucht. Danach wird nur noch in der Kopie gesucht.")
                    color: win.muted; font.family: win.font; font.pixelSize: 13
                }
                Grid {
                    id: raster
                    columns: 32; spacing: 4
                    readonly property real feld: (parent.width - 31 * 4) / 32
                    Repeater {
                        model: rettung.felder
                        Rectangle {
                            width: raster.feld; height: raster.feld; radius: 4
                            color: modelData === "g" ? win.accent : modelData === "u" ? "#ff7d6b" : modelData === "l" ? "#8b5cf6" : "#e3e6f2"
                        }
                    }
                    Accessible.role: Accessible.Graphic
                    Accessible.name: I18n.tr("Landkarte der Speicherkarte")
                }
                Flow {
                    width: parent.width; spacing: 18
                    Repeater {
                        model: [[win.accent, I18n.tr("gesichert")], ["#ff7d6b", I18n.tr("unlesbar")], ["#8b5cf6", I18n.tr("wird gelesen")], ["#e3e6f2", I18n.tr("noch offen")]]
                        Row {
                            spacing: 8
                            Rectangle { width: 14; height: 14; radius: 4; color: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: modelData[1]; color: "#3a3f5a"; font.family: win.font; font.pixelSize: 13 }
                        }
                    }
                }
            }
        }

        // ===== Galerie ========================================================================
        Item {
            visible: rettung.phase === "suche" || rettung.phase === "fertig"
            anchors.top: hinweis.bottom; anchors.topMargin: hinweis.visible ? 14 : 0
            anchors.bottom: leiste.top; anchors.bottomMargin: 14
            width: parent.width
            Item {
                id: galerieKopf
                width: parent.width; height: 36
                Text { text: I18n.tr("Gefundene Fotos"); color: win.ink; font.family: win.font; font.pixelSize: 20; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
              Row {
                anchors.right: parent.right; anchors.rightMargin: 6; height: parent.height; spacing: 10
                Repeater {
                    model: [["alle", I18n.tr("Alle")], ["foto", I18n.tr("Fotos")], ["video", I18n.tr("Videos")]]
                    Rectangle {
                        readonly property bool an: win.filter === modelData[0]
                        height: 34; width: ft.implicitWidth + 28; radius: 11
                        color: an ? "#232836" : "white"; border.color: an ? "transparent" : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.12)
                        anchors.verticalCenter: parent.verticalCenter
                        Accessible.role: Accessible.RadioButton; Accessible.name: modelData[1]; Accessible.checked: an
                        Text { id: ft; anchors.centerIn: parent; text: modelData[1]; color: parent.an ? "white" : win.ink; font.family: win.font; font.pixelSize: 13; font.weight: Font.DemiBold }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { win.filter = modelData[0]; rettung.filtern(modelData[0]) } }
                    }
                }
              }
            }
            GridView {
                id: galerie
                anchors.top: galerieKopf.bottom; anchors.topMargin: 14; anchors.bottom: parent.bottom
                width: parent.width; clip: true
                readonly property int spalten: Math.max(3, Math.floor(width / 190))
                cellWidth: width / spalten; cellHeight: cellWidth * 0.75 + 0
                model: rettung.fundeModell
                boundsBehavior: Flickable.StopAtBounds
                delegate: Item {
                    width: galerie.cellWidth; height: galerie.cellHeight
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 6; radius: 14; clip: true
                        color: "#dfe2f0"
                        border.color: gewaehlt ? win.accent : "transparent"; border.width: 2
                        Image {
                            visible: art === "foto"
                            anchors.fill: parent; anchors.margins: 2
                            source: art === "foto" ? pfad : ""
                            sourceSize: Qt.size(360, 270)
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true; cache: false
                        }
                        Text {
                            visible: art === "video"
                            anchors.centerIn: parent; text: "▶"; color: win.accent; font.pixelSize: 34
                        }
                        Rectangle {
                            anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.margins: 6
                            height: 20; radius: 6; width: dt.implicitWidth + 12; color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.72)
                            Text { id: dt; anchors.centerIn: parent; text: datum; color: "white"; font.family: win.font; font.pixelSize: 11; font.weight: Font.DemiBold }
                        }
                        Rectangle {
                            visible: teilweise
                            anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 6
                            height: 20; radius: 6; width: tw.implicitWidth + 12; color: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.78)
                            Text { id: tw; anchors.centerIn: parent; text: I18n.tr("teilweise"); color: "white"; font.family: win.font; font.pixelSize: 10; font.bold: true }
                        }
                        Rectangle {
                            anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 8
                            width: 22; height: 22; radius: 7
                            color: gewaehlt ? win.accent : Qt.rgba(1, 1, 1, 0.85); border.color: gewaehlt ? "transparent" : win.muted
                            Text { visible: gewaehlt; anchors.centerIn: parent; text: "✓"; color: "white"; font.pixelSize: 13; font.bold: true }
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: rettung.umschalten(nr) }
                        Accessible.role: Accessible.CheckBox
                        Accessible.name: datum
                        Accessible.checked: gewaehlt
                    }
                }
                Text {
                    visible: galerie.count === 0
                    anchors.centerIn: parent; width: parent.width * 0.7; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                    text: rettung.phase === "suche" ? I18n.tr("Gibeon durchsucht die Kopie … gefundene Fotos erscheinen hier sofort.")
                          : I18n.tr("Keine Fotos gefunden. Vielleicht wurde die Karte schon überschrieben – oder die Fotos liegen im internen Speicher des Handys.")
                    color: win.muted; font.family: win.font; font.pixelSize: 15
                }
            }
        }

        // ===== Untere Leiste ==================================================================
        Rectangle {
            id: leiste
            visible: rettung.phase !== "kopie"
            anchors.bottom: parent.bottom
            width: parent.width; height: 74; radius: 18
            color: "white"; border.color: win.hair
            Row {
                anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: leiste.width - knoepfe.width - 60; elide: Text.ElideRight
                    textFormat: Text.StyledText
                    color: "#3a3f5a"; font.family: win.font; font.pixelSize: 14
                    text: rettung.phase === "wahl"
                          ? I18n.tr("Kopie speichern in <b>{o}</b> · {f}").replace("{o}", rettung.ablage).replace("{f}", rettung.platzText)
                          : rettung.gespeichert.length ? rettung.gespeichert
                          : I18n.tr("{n} ausgewählt · speichern in <b>{o}</b>").replace("{n}", rettung.gewaehlt).replace("{o}", rettung.zielKurz)
                }
            }
            Row {
                id: knoepfe
                anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                // Auswahl
                KnopfHell { visible: rettung.phase === "wahl" && rettung.wahl !== -2; text: I18n.tr("Speicherort ändern"); onClicked: ablageDialog.open() }
                KnopfHell {
                    visible: rettung.phase === "wahl"; haupt: true; height: 46
                    enabled: rettung.wahl === -2 || (rettung.wahl >= 0 && rettung.platzOk)
                    text: rettung.wahl === -2 ? I18n.tr("Kopie durchsuchen") : I18n.tr("Rettung starten")
                    onClicked: rettung.starten()
                }
                // Galerie
                KnopfHell { visible: rettung.phase !== "wahl" && !win.loeschenFragen; text: rettung.gewaehlt > 0 ? I18n.tr("Keine") : I18n.tr("Alle"); onClicked: rettung.alleWaehlen(rettung.gewaehlt === 0) }
                KnopfHell { visible: rettung.gespeichert.length > 0 && rettung.phase === "fertig" && !win.loeschenFragen; text: I18n.tr("Ordner öffnen"); onClicked: rettung.zielOeffnen() }
                KnopfHell { visible: rettung.phase === "fertig" && rettung.gespeichert.length > 0 && !win.loeschenFragen; text: rettung.eigeneKopie ? I18n.tr("Kopie löschen") : I18n.tr("Funde löschen"); onClicked: win.loeschenFragen = true }
                KnopfHell { visible: win.loeschenFragen; gefahr: true; text: rettung.eigeneKopie ? I18n.tr("Ja, Kopie und Funde löschen") : I18n.tr("Ja, Funde löschen"); onClicked: { win.loeschenFragen = false; rettung.arbeitLoeschen() } }
                KnopfHell { visible: win.loeschenFragen; text: I18n.tr("Behalten"); onClicked: win.loeschenFragen = false }
                KnopfHell {
                    visible: rettung.phase !== "wahl" && !win.loeschenFragen; haupt: true; height: 46
                    enabled: rettung.gewaehlt > 0 && !rettung.speichert
                    text: rettung.speichert ? I18n.tr("Speichert …") : rettung.gewaehlt === 1 ? I18n.tr("1 Datei retten") : I18n.tr("{n} Dateien retten").replace("{n}", rettung.gewaehlt)
                    onClicked: rettung.retten()
                }
            }
        }
    }
}
