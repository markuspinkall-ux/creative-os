import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import Creative

// Ein Monitor von Christmas Songs: sein Ausschnitt des Dorf-Panoramas, der Schneefall von
// Gibeon OS und – je nach Lage – die Liederliste, der Player oder der Liedtext (Entwurf A).
Window {
    id: win
    property int nr: 0
    property int anzahl: 1
    property real referenzHoehe: height
    property real versatz: 0
    property real panoramaBreite: width

    readonly property var rolle: songs.rollen(anzahl, nr)
    readonly property bool alles: rolle.liste && rolle.player && rolle.text
    // Maß aus dem Entwurf (dort halbe Größe): auf Full HD ist u = 2
    readonly property bool hochkant: height > width
    // Monitor hochkant: Karten so breit, wie der Monitor es zulässt
    readonly property real u: alles ? Math.min(height / 540, width / 1500)
                                    : Math.min(height / 540, width / (hochkant ? 560 : 960))
    readonly property color gold: "#ffd27a"
    readonly property string serif: "Noto Serif, DejaVu Serif, serif"

    // Monitor, Größe und Vollbild setzt das Programm (fenster_oeffnen in __main__.py)
    visible: false
    color: "#050a22"          // gleiche Farbe wie der Himmel oben im Bild: hochkant geht er nahtlos weiter
    title: "Christmas Songs"

    function zeit(ms) {
        const s = Math.max(0, Math.round(ms / 1000))
        return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2)
    }

    Shortcut { sequences: ["Escape", "Q"]; onActivated: songs.beenden() }
    Shortcut { sequence: "Space"; onActivated: songs.umschalten() }
    Shortcut { sequence: "Right"; onActivated: songs.weiter() }
    Shortcut { sequence: "Left"; onActivated: songs.zurueck() }
    Shortcut { sequence: "S"; onActivated: songs.schneeUmschalten() }

    // Symbol aus einem SVG-Pfad (24 × 24), eingefärbt
    component Symbol: Shape {
        id: sym
        property string d
        property color farbe: "white"
        property real groesse: 20
        width: groesse; height: groesse
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: sym.farbe
            strokeColor: "transparent"
            scale: Qt.size(sym.groesse / 24, sym.groesse / 24)
            PathSvg { path: sym.d }
        }
    }
    component Glas: Rectangle {
        radius: 22 * win.u
        color: Qt.rgba(14 / 255, 22 / 255, 60 / 255, 0.62)
        border.color: Qt.rgba(1, 1, 1, 0.12)
        border.width: Math.max(1, win.u / 2)
    }
    component Rund: Rectangle {
        id: rund
        property string d
        property real groesse: 46
        property bool haupt: false
        property string hilfe
        signal geklickt()
        width: groesse * win.u; height: width; radius: width / 2
        color: haupt ? win.gold : (maus.containsMouse ? Qt.rgba(1, 1, 1, 0.2) : Qt.rgba(14 / 255, 22 / 255, 60 / 255, 0.55))
        Symbol { anchors.centerIn: parent; d: rund.d; groesse: rund.width * 0.42; farbe: rund.haupt ? "#2a1d08" : "white" }
        MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rund.geklickt() }
        Accessible.role: Accessible.Button
        Accessible.name: hilfe
        Accessible.onPressAction: rund.geklickt()
    }

    // ---- Dorf und Schnee ---------------------------------------------------------------------
    Image {
        id: dorf
        source: dorfBild
        // gleiche Höhe auf allen Monitoren, unten bündig; mittig über die Gesamtbreite gelegt
        height: win.referenzHoehe
        width: implicitHeight > 0 ? height * implicitWidth / implicitHeight : height * 16 / 3
        x: -win.versatz - (width - win.panoramaBreite) / 2
        y: win.height - height
        fillMode: Image.Stretch
        asynchronous: true
        smooth: true
    }
    Loader {                      // Schneefall nur, solange er an ist (spart Grafikspeicher)
        anchors.fill: parent
        active: songs.schnee
        sourceComponent: Schneefall {
            snowing: true
            level: 0
            groundY: height
            scaleFactor: win.height / 1080
        }
    }

    // ---- Liederliste --------------------------------------------------------------------------
    Glas {
        id: liste
        visible: win.rolle.liste
        x: 40 * win.u; y: 36 * win.u
        width: 380 * win.u
        height: win.height - 72 * win.u
        Column {
            id: kopf
            x: 20 * win.u; y: 20 * win.u
            width: parent.width - 40 * win.u
            spacing: 4 * win.u
            Row {
                spacing: 10 * win.u
                Symbol { anchors.verticalCenter: parent.verticalCenter; groesse: 26 * win.u; farbe: win.gold; d: "M12 2l3.2 5h-6.4zM12 6l4.6 7H7.4zM12 11l6 8H6zM11 19h2v3h-2z" }
                Text { text: "Christmas Songs"; color: "white"; font.family: win.serif; font.pixelSize: 26 * win.u; font.bold: true }
            }
        }
        ListView {
            id: lv
            anchors.top: kopf.bottom; anchors.topMargin: 12 * win.u
            anchors.bottom: statusText.top; anchors.bottomMargin: 8 * win.u
            x: 20 * win.u; width: parent.width - 40 * win.u
            clip: true
            spacing: 2 * win.u
            model: songs.liste
            currentIndex: songs.aktuell
            boundsBehavior: Flickable.StopAtBounds
            delegate: Rectangle {
                required property var modelData
                required property int index
                width: lv.width; height: 40 * win.u; radius: 12 * win.u
                color: index === songs.aktuell ? Qt.rgba(1, 210 / 255, 122 / 255, 0.22) : (zm.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : "transparent")
                border.color: index === songs.aktuell ? Qt.rgba(1, 210 / 255, 122 / 255, 0.5) : "transparent"
                border.width: Math.max(1, win.u / 2)
                opacity: modelData.bereit ? 1 : 0.55
                Text { x: 12 * win.u; anchors.verticalCenter: parent.verticalCenter; text: modelData.nr; color: "#aab6e0"; font.pixelSize: 12 * win.u }
                Column {
                    x: 40 * win.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 52 * win.u
                    Text { width: parent.width; elide: Text.ElideRight; text: modelData.titel; color: "white"; font.pixelSize: 14 * win.u; font.bold: true }
                    Text { width: parent.width; elide: Text.ElideRight; color: "#c3cbea"; font.pixelSize: 11 * win.u
                           text: modelData.laedt ? "wird geladen …" : (modelData.bereit ? modelData.herkunft : modelData.herkunft + " · keine Aufnahme") }
                }
                MouseArea { id: zm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: songs.waehlen(index) }
            }
        }
        Text {
            id: statusText
            anchors.bottom: parent.bottom; anchors.bottomMargin: 16 * win.u
            x: 20 * win.u; width: parent.width - 40 * win.u
            wrapMode: Text.WordWrap
            text: songs.status || "Leertaste: Pause · ← → Lied · S: Schnee · Esc: Beenden"
            color: "#c3cbea"; font.pixelSize: 11 * win.u
        }
    }

    // ---- Player --------------------------------------------------------------------------------
    Glas {
        id: player
        visible: win.rolle.player
        width: 540 * win.u
        height: spalte.implicitHeight + 40 * win.u
        x: (!win.rolle.liste && win.rolle.text) ? 40 * win.u : (win.width - width) / 2
        y: 30 * win.u
        radius: 26 * win.u
        color: Qt.rgba(14 / 255, 22 / 255, 60 / 255, 0.58)
        Column {
            id: spalte
            x: 24 * win.u; y: 18 * win.u
            width: parent.width - 48 * win.u
            spacing: 10 * win.u
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "JETZT LÄUFT"; color: win.gold; font.pixelSize: 12 * win.u; font.bold: true; font.letterSpacing: 1.6 * win.u }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: songs.titel; color: "white"
                   font.family: win.serif; font.pixelSize: 52 * win.u; font.bold: true; lineHeight: 1.05 }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: songs.herkunft; color: "#d3daf3"; font.pixelSize: 14 * win.u }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 10 * win.u
                Text { anchors.verticalCenter: parent.verticalCenter; text: win.zeit(songs.position); color: "#e6eafa"; font.pixelSize: 11 * win.u }
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 300 * win.u; height: 5 * win.u; radius: height / 2
                    color: Qt.rgba(1, 1, 1, 0.22)
                    Rectangle { width: songs.dauer > 0 ? parent.width * songs.position / songs.dauer : 0; height: parent.height; radius: parent.radius; color: win.gold }
                    MouseArea { anchors.fill: parent; anchors.margins: -8 * win.u; cursorShape: Qt.PointingHandCursor; onClicked: (m) => songs.springen((m.x - 8 * win.u) / (parent.width)) }
                }
                Text { anchors.verticalCenter: parent.verticalCenter; text: win.zeit(songs.dauer); color: "#e6eafa"; font.pixelSize: 11 * win.u }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 18 * win.u
                Rund { anchors.verticalCenter: parent.verticalCenter; d: "M6 5h2v14H6zM20 5v14L9 12z"; hilfe: "Zurück"; onGeklickt: songs.zurueck() }
                Rund { anchors.verticalCenter: parent.verticalCenter; groesse: 64; haupt: true; hilfe: songs.spielt ? "Pause" : "Abspielen"
                       d: songs.spielt ? "M7 5h4v14H7zM13 5h4v14h-4z" : "M8 5v14l11-7z"; onGeklickt: songs.umschalten() }
                Rund { anchors.verticalCenter: parent.verticalCenter; d: "M16 5h2v14h-2zM4 5v14l11-7z"; hilfe: "Weiter"; onGeklickt: songs.weiter() }
            }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: songs.aufnahme; color: "#c3cbea"; font.pixelSize: 11 * win.u }
        }
    }

    // ---- Liedtext ------------------------------------------------------------------------------
    Glas {
        id: textKarte
        visible: win.rolle.text
        width: 460 * win.u
        height: textSpalte.implicitHeight + 44 * win.u
        x: win.width - width - 40 * win.u
        y: 36 * win.u
        Column {
            id: textSpalte
            x: 26 * win.u; y: 22 * win.u
            width: parent.width - 52 * win.u
            spacing: 10 * win.u
            Item {
                width: parent.width; height: 32 * win.u
                Text { anchors.verticalCenter: parent.verticalCenter; text: "LIEDTEXT · 1. STROPHE"; color: win.gold; font.pixelSize: 12 * win.u; font.bold: true; font.letterSpacing: 1.6 * win.u }
                Rectangle {
                    visible: songs.andereMoeglich
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    height: 30 * win.u; width: andereText.implicitWidth + 24 * win.u; radius: 10 * win.u
                    color: am.containsMouse ? Qt.rgba(1, 1, 1, 0.2) : Qt.rgba(1, 1, 1, 0.1)
                    Text { id: andereText; anchors.centerIn: parent; text: "Andere Aufnahme"; color: "white"; font.pixelSize: 12 * win.u }
                    MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: songs.andereAufnahme() }
                }
            }
            Text { width: parent.width; wrapMode: Text.WordWrap; text: songs.liedtext; color: "#eef1fb"
                   font.family: win.serif; font.pixelSize: 20 * win.u; lineHeight: 1.5 }
        }
    }

    // ---- Schnee an/aus und Beenden: oben rechts auf dem rechten Monitor -------------------------
    Row {
        visible: win.nr === win.anzahl - 1
        anchors.right: parent.right; anchors.top: parent.top
        anchors.rightMargin: 10 * win.u; anchors.topMargin: 6 * win.u
        spacing: 8 * win.u
        Rund { groesse: 26; hilfe: songs.schnee ? "Schnee aus" : "Schnee an"; onGeklickt: songs.schneeUmschalten()
               d: "M11 2h2v20h-2zM2 11h20v2H2zM4.9 6.3l1.4-1.4 12.8 12.8-1.4 1.4zM17.7 4.9l1.4 1.4L6.3 19.1l-1.4-1.4z" }
        Rund { groesse: 26; hilfe: "Beenden"; onGeklickt: songs.beenden(); d: "M6.4 5L12 10.6 17.6 5 19 6.4 13.4 12 19 17.6 17.6 19 12 13.4 6.4 19 5 17.6 10.6 12 5 6.4z" }
    }
}
