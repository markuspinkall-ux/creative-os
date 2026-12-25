import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Lesestift – Bücher, Spiele und Puzzles auf den tiptoi®-Stift laden. Kindgerecht: große Kacheln,
// wenig Text, ein Knopf pro Buch. Löschen gibt es nur für Erwachsene (nicht im Kinderkonto).
Window {
    id: win
    width: 1100
    height: 760
    minimumWidth: 720
    minimumHeight: 520
    visible: true
    title: I18n.tr("Lesestift")
    color: Theme.ground

    property int seite: 0            // 0 = Auf dem Stift, 1 = Neu dazu
    property string meldung: ""
    readonly property var liste: seite === 0 ? stift.aufDemStift : stift.treffer

    Connections {
        target: stift
        function onToast(t) { win.meldung = t; meldungZeit.restart() }
    }
    Timer { id: meldungZeit; interval: 3200; onTriggered: win.meldung = "" }

    // ---- Kopf: Stift-Zustand ---------------------------------------------------------------
    Rectangle {
        id: kopf
        x: 24; y: 20
        width: parent.width - 48
        height: 132
        radius: 26
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: stift.stiftDa ? "#6c7cf5" : "#b9bfd8" }
            GradientStop { position: 1; color: stift.stiftDa ? "#9b7bea" : "#cfd3e6" }
        }

        // Stift-Bild (eigenes Motiv: Stift mit Klangwellen)
        Item {
            id: stiftBild
            x: 26; anchors.verticalCenter: parent.verticalCenter
            width: 84; height: 84
            Rectangle {
                width: 26; height: 74; radius: 13; rotation: 28
                anchors.centerIn: parent
                color: "white"
                Rectangle { width: 26; height: 18; radius: 9; color: "#ffcf5c"; anchors.top: parent.top }
                Rectangle { width: 10; height: 10; radius: 5; color: "#6c7cf5"; anchors.horizontalCenter: parent.horizontalCenter; y: 34 }
            }
            Repeater {
                model: 2
                Rectangle {
                    width: 18 + index * 16; height: width; radius: width / 2
                    color: "transparent"; border.color: "white"; border.width: 4
                    opacity: stift.stiftDa ? 0.85 - index * 0.3 : 0.25
                    x: 4 - index * 8; y: 58 - index * 8
                    SequentialAnimation on opacity {
                        running: stift.aktiv > 0; loops: Animation.Infinite
                        NumberAnimation { to: 0.15; duration: 500 + index * 150 }
                        NumberAnimation { to: 0.9; duration: 500 + index * 150 }
                    }
                }
            }
        }

        Column {
            anchors.left: stiftBild.right; anchors.leftMargin: 22
            anchors.right: knoepfe.left; anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            spacing: 6
            Text {
                text: stift.stiftDa ? I18n.tr("Dein Stift ist da!") : I18n.tr("Steck den Stift an")
                color: "white"; font.pixelSize: 30; font.bold: true
                elide: Text.ElideRight; width: parent.width
            }
            Text {
                text: stift.stiftDa
                      ? (stift.aktiv > 0 ? I18n.tr("Lädt gerade …")
                         : I18n.tr("%1 Sachen drauf").replace("%1", stift.aufDemStift.length) + "  ·  " + stift.freiText)
                      : I18n.tr("Stift mit dem Kabel anstecken und einschalten.")
                color: "white"; opacity: 0.92; font.pixelSize: 17
                elide: Text.ElideRight; width: parent.width
            }
            // Platz auf dem Stift
            Rectangle {
                visible: stift.stiftDa
                width: Math.min(parent.width, 360); height: 10; radius: 5
                color: Qt.rgba(1, 1, 1, 0.3)
                Rectangle { width: parent.width * Math.min(1, stift.belegt); height: parent.height; radius: 5; color: "white" }
            }
        }

        Row {
            id: knoepfe
            anchors.right: parent.right; anchors.rightMargin: 22
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12
            GrossKnopf {
                visible: stift.stiftDa && stift.updates > 0
                text: I18n.tr("Alles neu laden (%1)").replace("%1", stift.updates)
                farbe: "#ffb84d"
                onClicked: stift.alleAktualisieren()
            }
        }
    }

    // ---- Reiter ----------------------------------------------------------------------------
    Row {
        id: reiter
        x: 24; anchors.top: kopf.bottom; anchors.topMargin: 18
        spacing: 12
        Repeater {
            model: [I18n.tr("Auf dem Stift"), I18n.tr("Neu dazu")]
            GrossKnopf {
                text: modelData
                farbe: win.seite === index ? Theme.accent : Theme.surface
                textFarbe: win.seite === index ? "white" : Theme.text
                onClicked: win.seite = index
            }
        }
    }

    // ---- Suche und Bereiche (nur „Neu dazu“) ----------------------------------------------
    Row {
        id: sucheZeile
        visible: win.seite === 1
        anchors.left: reiter.right; anchors.leftMargin: 18
        anchors.right: parent.right; anchors.rightMargin: 24
        anchors.verticalCenter: reiter.verticalCenter
        spacing: 10
        Rectangle {
            width: sucheZeile.width
            height: 52; radius: 26
            color: Theme.surface
            border.color: feld.activeFocus ? Theme.accent : Theme.track
            border.width: 2
            Text {
                text: "🔍"; font.pixelSize: 20
                anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: parent.verticalCenter
            }
            TextInput {
                id: feld
                anchors.left: parent.left; anchors.leftMargin: 52
                anchors.right: parent.right; anchors.rightMargin: 18
                anchors.verticalCenter: parent.verticalCenter
                font.pixelSize: 20; color: Theme.text
                clip: true
                onTextChanged: stift.suche = text
                Text {
                    visible: !feld.text
                    text: I18n.tr("Buch oder Spiel suchen …")
                    color: Theme.textMuted; font.pixelSize: 20
                }
            }
        }
    }

    Flow {
        id: bereichRow
        visible: win.seite === 1
        x: 24; width: parent.width - 48
        anchors.top: reiter.bottom; anchors.topMargin: 12
        spacing: 8
        Repeater {
            model: stift.bereiche
            Rectangle {
                height: 40; radius: 20
                width: lbl.implicitWidth + 28
                color: stift.bereich === modelData.key ? Theme.accent : Theme.raised
                Text {
                    id: lbl; anchors.centerIn: parent
                    text: modelData.label; font.pixelSize: 15; font.bold: true
                    color: stift.bereich === modelData.key ? "white" : Theme.text
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: stift.bereich = modelData.key }
            }
        }
    }

    // ---- Kacheln ---------------------------------------------------------------------------
    GridView {
        id: raster
        anchors.top: win.seite === 1 ? bereichRow.bottom : reiter.bottom; anchors.topMargin: 16
        anchors.left: parent.left; anchors.leftMargin: 24
        anchors.right: parent.right; anchors.rightMargin: 12
        anchors.bottom: parent.bottom; anchors.bottomMargin: 12
        clip: true
        cellWidth: Math.floor(width / Math.max(2, Math.floor(width / 220)))
        cellHeight: 286
        model: win.liste
        ScrollBar.vertical: ScrollBar { }

        delegate: Item {
            width: raster.cellWidth; height: raster.cellHeight
            readonly property bool laedt: stift.aktiv === modelData.pid
            readonly property bool wartet: stift.warteschlange.indexOf(modelData.pid) >= 0
            Rectangle {
                anchors.fill: parent; anchors.margins: 8; anchors.rightMargin: 12
                radius: 22; color: Theme.surface
                border.color: Theme.track; border.width: 1

                // Umschlag: Farbfläche mit großem Anfangsbuchstaben
                Rectangle {
                    id: umschlag
                    x: 12; y: 12; width: parent.width - 24; height: 150; radius: 16
                    color: modelData.farbe
                    Text {
                        anchors.centerIn: parent
                        text: modelData.buchstabe
                        color: "white"; font.pixelSize: 84; font.bold: true; opacity: 0.95
                    }
                    Text {
                        anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 10
                        text: ({ spiel: "🎲", puzzle: "🧩", globus: "🌍", lernen: "✏️", buch: "📖" })[modelData.bereich] || "📖"
                        font.pixelSize: 24
                    }
                    Rectangle {
                        visible: modelData.zustand === "neuer"
                        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 10
                        width: neuTxt.implicitWidth + 16; height: 26; radius: 13; color: "#ffb84d"
                        Text { id: neuTxt; anchors.centerIn: parent; text: I18n.tr("Neu!"); color: "white"; font.bold: true; font.pixelSize: 14 }
                    }
                }
                Text {
                    x: 14; anchors.top: umschlag.bottom; anchors.topMargin: 10
                    width: parent.width - 28
                    text: modelData.titel
                    color: Theme.text; font.pixelSize: 16; font.bold: true
                    wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                }
                // Knopf unten
                Rectangle {
                    id: knopf
                    x: 12; width: parent.width - 24; height: 46; radius: 23
                    anchors.bottom: parent.bottom; anchors.bottomMargin: 12
                    readonly property bool drauf: modelData.zustand === "aktuell"
                    color: laedt || wartet ? Theme.raised : drauf ? "#d4f2e6" : modelData.zustand === "neuer" ? "#ffb84d" : Theme.accent
                    Rectangle {
                        visible: laedt
                        width: parent.width * stift.fortschritt; height: parent.height; radius: 23
                        color: Theme.accent; opacity: 0.35
                    }
                    Text {
                        anchors.centerIn: parent
                        text: laedt ? I18n.tr("Lädt …") : wartet ? I18n.tr("Gleich …")
                              : knopf.drauf ? I18n.tr("✓ Drauf")
                              : modelData.zustand === "neuer" ? I18n.tr("Neu laden") : I18n.tr("Auf den Stift")
                        font.pixelSize: 17; font.bold: true
                        color: knopf.drauf ? "#1f7a5c" : laedt || wartet ? Theme.text : "white"
                    }
                    MouseArea {
                        anchors.fill: parent
                        enabled: !knopf.drauf && !laedt && !wartet
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: stift.aktivieren(modelData.pid)
                    }
                }
                // Löschen – nur Erwachsene, nur „Auf dem Stift“
                Rectangle {
                    visible: win.seite === 0 && !stift.kinder
                    anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 18
                    width: 34; height: 34; radius: 17; color: Qt.rgba(0, 0, 0, 0.28)
                    Text { anchors.centerIn: parent; text: "✕"; color: "white"; font.pixelSize: 16; font.bold: true }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: { loeschen.pid = modelData.pid; loeschen.titel = modelData.titel; loeschen.open() }
                    }
                }
            }
        }

        // Leere Seiten
        Column {
            anchors.centerIn: parent
            visible: raster.count === 0
            spacing: 12
            width: Math.min(parent.width - 40, 560)
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: win.seite === 0 ? (stift.stiftDa ? "📚" : "🔌") : (stift.laedt ? "⏳" : "🔍")
                font.pixelSize: 64
            }
            Text {
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                color: Theme.text; font.pixelSize: 20; font.bold: true
                text: win.seite === 0
                      ? (stift.stiftDa ? I18n.tr("Noch nichts drauf – bei „Neu dazu“ findest du Bücher und Spiele.")
                                       : I18n.tr("Steck den Stift an, dann siehst du hier alles, was drauf ist."))
                      : stift.fehler ? stift.fehler
                      : stift.laedt ? I18n.tr("Die Bücherliste wird geladen …")
                      : I18n.tr("Nichts gefunden. Probier ein anderes Wort.")
            }
            GrossKnopf {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: win.seite === 1 && stift.fehler !== ""
                text: I18n.tr("Noch einmal versuchen")
                farbe: Theme.accent
                onClicked: stift.katalogLaden(true)
            }
        }
    }

    // ---- Meldung ---------------------------------------------------------------------------
    Rectangle {
        visible: win.meldung !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 26
        width: Math.min(parent.width - 60, mtxt.implicitWidth + 48); height: 56; radius: 28
        color: "#1b1f3a"; opacity: 0.94
        Text {
            id: mtxt; anchors.centerIn: parent
            width: Math.min(implicitWidth, win.width - 108)
            text: win.meldung; color: "white"; font.pixelSize: 18; elide: Text.ElideRight
        }
    }

    // ---- Löschen bestätigen ----------------------------------------------------------------
    Popup {
        id: loeschen
        property int pid: 0
        property string titel: ""
        modal: true
        anchors.centerIn: parent
        width: 460; padding: 26
        background: Rectangle { radius: 22; color: Theme.surface }
        Column {
            width: parent.width; spacing: 18
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: I18n.tr("„%1“ vom Stift löschen?").replace("%1", loeschen.titel)
                color: Theme.text; font.pixelSize: 20; font.bold: true
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: I18n.tr("Du kannst es später jederzeit wieder auf den Stift laden.")
                color: Theme.textMuted; font.pixelSize: 16
            }
            Row {
                anchors.right: parent.right; spacing: 10
                GrossKnopf { text: I18n.tr("Abbrechen"); farbe: Theme.raised; textFarbe: Theme.text; onClicked: loeschen.close() }
                GrossKnopf { text: I18n.tr("Löschen"); farbe: "#e5484d"; onClicked: { stift.entfernen(loeschen.pid); loeschen.close() } }
            }
        }
    }

    component GrossKnopf: Rectangle {
        id: gk
        property string text: ""
        property color farbe: Theme.accent
        property color textFarbe: "white"
        signal clicked()
        height: 52; radius: 26
        width: gt.implicitWidth + 44
        color: gma.pressed ? Qt.darker(farbe, 1.12) : farbe
        border.color: Theme.track; border.width: farbe === Theme.surface ? 1 : 0
        Text { id: gt; anchors.centerIn: parent; text: gk.text; color: gk.textFarbe; font.pixelSize: 18; font.bold: true }
        MouseArea { id: gma; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: gk.clicked() }
    }
}
