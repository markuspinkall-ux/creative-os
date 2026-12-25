import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative

// Gibeon VM – virtuelle PCs im Gibeon-Design: links die PCs, rechts der gewählte mit großem Startknopf.
// „Neuer PC“ fragt nur drei Dinge: Name, was installiert werden soll (Gibeon OS mit einem Klick, eine
// ISO-Datei oder leer) und welche Hardware nachgebildet wird.
Window {
    id: win
    width: 1180
    height: 780
    minimumWidth: 860
    minimumHeight: 600
    visible: true
    title: "Gibeon VM"
    color: Theme.ground

    property string gewaehlt: ""
    property string meldung: ""
    property bool assistent: false
    readonly property var liste: vm.maschinen
    readonly property var aktuell: liste.find(m => m.id === gewaehlt) || (liste.length ? liste[0] : null)

    function gb(mb) { return mb >= 1024 ? (mb / 1024).toFixed(mb % 1024 ? 1 : 0) + " GB" : mb + " MB" }

    Connections {
        target: vm
        function onToast(t) { win.meldung = t; meldungZeit.restart() }
    }
    Timer { id: meldungZeit; interval: 4200; onTriggered: win.meldung = "" }

    // Aurora-Hintergrund
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.88, 0.89, 1, 1) }
            GradientStop { position: 0.55; color: Theme.ground }
            GradientStop { position: 1.0; color: Qt.rgba(0.96, 0.92, 1, 1) }
        }
    }

    component Knopf: GibeonT.Button {
        id: kn
        property bool haupt: false
        property bool gefahr: false
        implicitHeight: haupt ? 52 : 42
        implicitWidth: label.implicitWidth + (haupt ? 56 : 36)
        contentItem: Text {
            id: label
            text: kn.text
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            color: kn.haupt ? "white" : (kn.gefahr ? "#c2352b" : "#3a45c4")
            font.family: Theme.fontFamily
            font.pixelSize: kn.haupt ? 16 : 14
            font.bold: true
            opacity: kn.enabled ? 1 : 0.45
        }
        background: Rectangle {
            radius: kn.haupt ? 18 : 14
            gradient: kn.haupt ? hauptVerlauf : null
            color: kn.haupt ? "transparent" : (kn.hovered ? "#f1f2ff" : "white")
            border.color: kn.haupt ? "transparent" : (kn.gefahr ? Qt.rgba(0.76, 0.21, 0.17, 0.3) : Qt.rgba(0.31, 0.36, 0.89, 0.25))
            opacity: kn.enabled ? (kn.down ? 0.85 : 1) : 0.5
            Gradient {
                id: hauptVerlauf
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#4f5be3" }
                GradientStop { position: 1; color: "#7a68ee" }
            }
        }
    }

    // Kleiner Bildschirm als Motiv (eigenes Bild, kein Logo)
    component Monitor: Item {
        property bool an: false
        property real s: 1
        width: 120 * s; height: 96 * s
        Rectangle {
            width: parent.width; height: 74 * parent.s; radius: 12 * parent.s
            color: "#232836"
            border.color: "#8fb3ff"; border.width: 2
            Rectangle {
                anchors.fill: parent; anchors.margins: 7 * parent.parent.s; radius: 7 * parent.parent.s
                gradient: Gradient {
                    GradientStop { position: 0; color: parent.parent.parent.an ? "#6c7cf5" : "#3a4052" }
                    GradientStop { position: 1; color: parent.parent.parent.an ? "#9b7bea" : "#2b3042" }
                }
            }
        }
        Rectangle { x: parent.width / 2 - 8 * parent.s; y: 74 * parent.s; width: 16 * parent.s; height: 12 * parent.s; color: "#9aa0b4" }
        Rectangle { x: parent.width / 2 - 30 * parent.s; y: 86 * parent.s; width: 60 * parent.s; height: 7 * parent.s; radius: 3.5 * parent.s; color: "#9aa0b4" }
    }

    // ---- Seitenleiste ------------------------------------------------------------------------
    Rectangle {
        id: leiste
        width: 292
        height: parent.height
        color: Qt.rgba(1, 1, 1, 0.55)
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }

        Column {
            x: 18; y: 22
            width: parent.width - 36
            spacing: 6
            Row {
                spacing: 12
                Image { width: 42; height: 42; source: "logo.svg"; sourceSize: Qt.size(84, 84) }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: "Gibeon VM"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 17; font.bold: true }
                    Text { text: I18n.tr("Virtuelle PCs"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                }
            }
            Item { width: 1; height: 14 }
            Knopf {
                objectName: "neuKnopf"
                width: parent.width
                haupt: true
                text: I18n.tr("+ Neuer PC")
                onClicked: { neu.zuruecksetzen(); win.assistent = true }
            }
            Item { width: 1; height: 10 }
            Repeater {
                model: win.liste
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool sel: win.aktuell && win.aktuell.id === modelData.id
                    width: parent.width
                    height: 64
                    radius: 16
                    color: sel ? "white" : (zeileMaus.containsMouse ? Qt.rgba(1, 1, 1, 0.6) : "transparent")
                    border.color: sel ? Qt.rgba(0.31, 0.36, 0.89, 0.35) : "transparent"
                    Monitor { x: 12; anchors.verticalCenter: parent.verticalCenter; s: 0.34; an: parent.modelData.laeuft }
                    Column {
                        x: 64; anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 76
                        spacing: 3
                        Text { width: parent.width; text: parent.parent.modelData.name; elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                        Text {
                            width: parent.width
                            text: (parent.parent.modelData.laeuft ? "● " + I18n.tr("Läuft") + " · " : "") + parent.parent.modelData.profilName
                            elide: Text.ElideRight
                            color: parent.parent.modelData.laeuft ? Theme.ok : Theme.textMuted
                            font.family: Theme.fontFamily; font.pixelSize: 12
                        }
                    }
                    MouseArea { id: zeileMaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.gewaehlt = parent.modelData.id }
                }
            }
        }
        Text {
            visible: !!vm.bereit.hinweis
            x: 18; width: parent.width - 36
            anchors.bottom: parent.bottom; anchors.bottomMargin: 18
            wrapMode: Text.WordWrap
            text: vm.bereit.hinweis || ""
            color: "#8a5a10"; font.family: Theme.fontFamily; font.pixelSize: 12
        }
    }

    // ---- Hauptbereich ---------------------------------------------------------------------------
    Item {
        id: haupt
        anchors.left: leiste.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: 28

        // Ladebalken Gibeon-ISO
        Rectangle {
            id: ladeBalken
            visible: !!vm.laden.text
            width: parent.width; height: visible ? 56 : 0
            radius: 16; color: "white"
            Text { x: 18; anchors.verticalCenter: parent.verticalCenter; text: vm.laden.text || ""; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
            Rectangle {
                anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
                width: 260; height: 8; radius: 4; color: Theme.track
                Rectangle { width: parent.width * Math.max(0.03, vm.laden.anteil || 0); height: 8; radius: 4; color: Theme.accent }
            }
        }

        // Noch kein PC
        Column {
            visible: !win.aktuell
            anchors.centerIn: parent
            spacing: 16
            width: 460
            Monitor { anchors.horizontalCenter: parent.horizontalCenter; s: 1.4 }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: I18n.tr("Noch kein virtueller PC"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 28; font.bold: true }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: I18n.tr("Teste Gibeon OS oder ein anderes System gefahrlos in einem Fenster – auf verschiedener nachgebildeter Hardware."); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 15 }
            Knopf { anchors.horizontalCenter: parent.horizontalCenter; haupt: true; text: I18n.tr("Gibeon OS testen"); onClicked: { neu.zuruecksetzen(); win.assistent = true } }
        }

        // Der gewählte PC
        Flickable {
            visible: !!win.aktuell
            anchors.top: ladeBalken.bottom
            anchors.topMargin: ladeBalken.visible ? 16 : 0
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            contentHeight: spalte.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ColumnLayout {
                id: spalte
                width: parent.width
                spacing: 18
                readonly property var m: win.aktuell || ({})

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 260
                    radius: 28
                    color: Qt.rgba(1, 1, 1, 0.78)
                    border.color: Qt.rgba(1, 1, 1, 0.95)
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 32
                        spacing: 36
                        Monitor { s: 1.6; an: !!spalte.m.laeuft; Layout.alignment: Qt.AlignVCenter }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            Text {
                                text: spalte.m.laeuft ? "● " + I18n.tr("Läuft in eigenem Fenster") : I18n.tr("Ausgeschaltet")
                                color: spalte.m.laeuft ? Theme.ok : Theme.textMuted
                                font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true
                            }
                            Text { Layout.fillWidth: true; text: spalte.m.name || ""; elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 38; font.bold: true }
                            Text {
                                Layout.fillWidth: true
                                text: (spalte.m.profilName || "") + "  ·  " + spalte.m.kerne + " " + I18n.tr("Kerne") + "  ·  " + win.gb(spalte.m.ram || 0)
                                      + "  ·  " + I18n.tr("Festplatte") + " " + spalte.m.platte + " GB (" + I18n.tr("belegt") + " " + spalte.m.belegt + " GB)"
                                wrapMode: Text.WordWrap
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 14
                            }
                            RowLayout {
                                Layout.topMargin: 8
                                spacing: 10
                                Knopf { objectName: "startKnopf"; visible: !spalte.m.laeuft; haupt: true; text: I18n.tr("Starten"); onClicked: vm.starten(spalte.m.id) }
                                Knopf { visible: !!spalte.m.laeuft; haupt: true; text: I18n.tr("Ausschalten"); onClicked: vm.ausschalten(spalte.m.id) }
                                Knopf { visible: !!spalte.m.laeuft; text: I18n.tr("Neu starten"); onClicked: vm.neustart(spalte.m.id) }
                                Knopf { visible: !!spalte.m.laeuft; gefahr: true; text: I18n.tr("Sofort aus"); onClicked: vm.sofortAus(spalte.m.id) }
                            }
                        }
                    }
                }

                // Installationsmedium
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: mediumZeile.implicitHeight + 40
                    radius: 22; color: Qt.rgba(1, 1, 1, 0.72)
                    RowLayout {
                        id: mediumZeile
                        anchors.fill: parent; anchors.margins: 20
                        spacing: 12
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            Text { text: I18n.tr("Eingelegtes Installationsmedium"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
                            Text {
                                Layout.fillWidth: true
                                text: spalte.m.gibeon_iso ? I18n.tr("Gibeon OS (neueste Version)") + (spalte.m.mediumDa ? "" : " – " + I18n.tr("wird geladen"))
                                      : (spalte.m.medium || I18n.tr("Keins – der PC startet von seiner Festplatte"))
                                elide: Text.ElideMiddle
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                            }
                        }
                        Knopf { enabled: !spalte.m.laeuft; text: I18n.tr("Gibeon OS"); onClicked: vm.aendern(spalte.m.id, "gibeon", true) }
                        Knopf { enabled: !spalte.m.laeuft; text: I18n.tr("ISO-Datei …"); onClicked: { isoWahl.fuer = spalte.m.id; isoWahl.open() } }
                        Knopf { enabled: !spalte.m.laeuft && (!!spalte.m.medium || !!spalte.m.gibeon_iso); text: I18n.tr("Auswerfen"); onClicked: vm.aendern(spalte.m.id, "auswerfen", true) }
                    }
                }

                // Leistung
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: leistung.implicitHeight + 40
                    radius: 22; color: Qt.rgba(1, 1, 1, 0.72)
                    GridLayout {
                        id: leistung
                        anchors.fill: parent; anchors.margins: 20
                        columns: 3
                        columnSpacing: 14; rowSpacing: 8
                        Text { text: I18n.tr("Prozessorkerne"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        CSlider { Layout.fillWidth: true; enabled: !spalte.m.laeuft; from: 1; to: vm.maxKerne; stepSize: 1; value: spalte.m.kerne || 2; onMoved: vm.aendern(spalte.m.id, "kerne", Math.round(value)) }
                        Text { text: (spalte.m.kerne || 0) + ""; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true; Layout.preferredWidth: 70 }
                        Text { text: I18n.tr("Arbeitsspeicher"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        CSlider { Layout.fillWidth: true; enabled: !spalte.m.laeuft; from: 1024; to: vm.maxRam(); stepSize: 512; value: spalte.m.ram || 2048; onMoved: vm.aendern(spalte.m.id, "ram", Math.round(value)) }
                        Text { text: win.gb(spalte.m.ram || 0); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true; Layout.preferredWidth: 70 }
                        Text {
                            Layout.columnSpan: 3
                            visible: !!spalte.m.laeuft
                            text: I18n.tr("Ändern geht, wenn der PC aus ist.")
                            color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: I18n.tr("Tipp: Im Fenster des PCs gibt Strg + Alt + G die Maus wieder frei, Strg + Alt + F schaltet Vollbild um.")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                    Knopf { gefahr: true; enabled: !spalte.m.laeuft; text: I18n.tr("PC löschen …"); onClicked: loeschFrage.open() }
                }
            }
        }
    }

    // ---- Neuer PC ----------------------------------------------------------------------------------
    Rectangle {
        anchors.fill: parent
        visible: win.assistent
        color: Qt.rgba(0.12, 0.13, 0.2, 0.35)
        MouseArea { anchors.fill: parent; onClicked: win.assistent = false }
        Rectangle {
            id: neu
            objectName: "assistent"
            anchors.centerIn: parent
            width: Math.min(parent.width - 60, 860)
            height: Math.min(parent.height - 60, inhalt.implicitHeight + 56)
            radius: 28
            color: Theme.surface
            MouseArea { anchors.fill: parent }
            property string quelle: "gibeon"      // gibeon | iso | leer
            property string iso: ""
            property string profil: "modern"
            property int kerne: 4
            property int ram: 8192
            property int platte: 64
            function zuruecksetzen() {
                quelle = "gibeon"; iso = ""; waehleProfil("modern"); nameFeld.text = I18n.tr("Gibeon OS Test")
            }
            function waehleProfil(id) {
                profil = id
                const p = vm.profile.find(x => x.id === id)
                if (p) { kerne = Math.min(p.kerne, vm.maxKerne); ram = Math.min(p.ram, vm.maxRam()); platte = p.platte }
            }
            Flickable {
                anchors.fill: parent; anchors.margins: 28
                contentHeight: inhalt.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ColumnLayout {
                    id: inhalt
                    width: parent.width
                    spacing: 16
                    Text { text: I18n.tr("Neuer virtueller PC"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 24; font.bold: true }
                    TextField {
                        id: nameFeld
                        Layout.fillWidth: true
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        placeholderText: I18n.tr("Name")
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: 15
                        selectByMouse: true
                        background: Rectangle { implicitHeight: 44; radius: 14; color: Theme.ground; border.color: nameFeld.activeFocus ? Theme.accent : Theme.hairline; border.width: 1.5 }
                    }
                    Text { text: I18n.tr("Was soll darauf laufen?"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Repeater {
                            model: [{ id: "gibeon", t: I18n.tr("Gibeon OS (neueste)"), u: I18n.tr("lädt die Installations-ISO selbst") },
                                    { id: "iso", t: I18n.tr("ISO-Datei"), u: neu.iso ? neu.iso.split("/").pop() : I18n.tr("z. B. Windows oder Linux") },
                                    { id: "leer", t: I18n.tr("Leer"), u: I18n.tr("später einlegen") }]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: 72
                                radius: 18
                                color: neu.quelle === modelData.id ? Qt.rgba(0.31, 0.36, 0.89, 0.10) : Theme.ground
                                border.color: neu.quelle === modelData.id ? Theme.accent : Theme.hairline
                                border.width: neu.quelle === modelData.id ? 2 : 1
                                Column {
                                    anchors.verticalCenter: parent.verticalCenter; x: 16; width: parent.width - 32; spacing: 3
                                    Text { text: parent.parent.modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                                    Text { width: parent.width; text: parent.parent.modelData.u; elide: Text.ElideMiddle; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                                }
                                MouseArea {
                                    anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        neu.quelle = parent.modelData.id
                                        if (neu.quelle === "iso") { isoWahl.fuer = ""; isoWahl.open() }
                                        if (neu.quelle === "gibeon" && nameFeld.text === "") nameFeld.text = I18n.tr("Gibeon OS Test")
                                    }
                                }
                            }
                        }
                    }
                    Text { text: I18n.tr("Welche Hardware soll er haben?"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 15; font.bold: true }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        columnSpacing: 10; rowSpacing: 10
                        Repeater {
                            model: vm.profile
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: 92
                                radius: 18
                                color: neu.profil === modelData.id ? Qt.rgba(0.31, 0.36, 0.89, 0.10) : Theme.ground
                                border.color: neu.profil === modelData.id ? Theme.accent : Theme.hairline
                                border.width: neu.profil === modelData.id ? 2 : 1
                                Column {
                                    anchors.verticalCenter: parent.verticalCenter; x: 16; width: parent.width - 32; spacing: 4
                                    Text { text: I18n.tr(parent.parent.modelData.name); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                                    Text { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: I18n.tr(parent.parent.modelData.text); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 }
                                }
                                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: neu.waehleProfil(parent.modelData.id) }
                            }
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 3
                        columnSpacing: 14; rowSpacing: 6
                        Text { text: I18n.tr("Prozessorkerne"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        CSlider { Layout.fillWidth: true; from: 1; to: vm.maxKerne; stepSize: 1; value: neu.kerne; onMoved: neu.kerne = Math.round(value) }
                        Text { text: neu.kerne + ""; Layout.preferredWidth: 70; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                        Text { text: I18n.tr("Arbeitsspeicher"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        CSlider { Layout.fillWidth: true; from: 1024; to: vm.maxRam(); stepSize: 512; value: neu.ram; onMoved: neu.ram = Math.round(value) }
                        Text { text: win.gb(neu.ram); Layout.preferredWidth: 70; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                        Text { text: I18n.tr("Festplatte"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14 }
                        CSlider { Layout.fillWidth: true; from: 16; to: 512; stepSize: 8; value: neu.platte; onMoved: neu.platte = Math.round(value) }
                        Text { text: neu.platte + " GB"; Layout.preferredWidth: 70; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                    }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: I18n.tr("Die Festplatte belegt erst so viel Platz, wie wirklich darauf liegt.")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignRight
                        spacing: 10
                        Knopf { text: I18n.tr("Abbrechen"); onClicked: win.assistent = false }
                        Knopf {
                            objectName: "anlegenKnopf"
                            haupt: true
                            enabled: neu.quelle !== "iso" || neu.iso !== ""
                            text: I18n.tr("PC anlegen")
                            onClicked: {
                                win.gewaehlt = vm.anlegen(nameFeld.text, neu.profil, neu.quelle === "iso" ? neu.iso : "",
                                                          neu.kerne, neu.ram, neu.platte, neu.quelle === "gibeon")
                                win.assistent = false
                            }
                        }
                    }
                }
            }
        }
    }

    FilePicker {
        id: isoWahl
        property string fuer: ""
        mode: "open"
        nameFilters: ["*.iso", "*.ISO", "*.img"]
        onAccepted: (url) => {
            if (fuer) vm.aendern(fuer, "iso", url.toString())
            else neu.iso = url.toString().replace(/^file:\/\//, "")
        }
    }

    ConfirmDialog {
        id: loeschFrage
        title: I18n.tr("PC löschen?")
        text: I18n.tr("„%1“ und seine virtuelle Festplatte werden gelöscht. Das lässt sich nicht rückgängig machen.").arg(win.aktuell ? win.aktuell.name : "")
        confirmText: I18n.tr("Löschen")
        danger: true
        onConfirmed: { if (win.aktuell) vm.loeschen(win.aktuell.id); win.gewaehlt = "" }
    }

    // Meldung unten
    Rectangle {
        visible: win.meldung !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        width: Math.min(parent.width - 80, meldungText.implicitWidth + 40)
        height: meldungText.implicitHeight + 24
        radius: 16; color: "#232836"
        Text { id: meldungText; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.parent.width - 120); wrapMode: Text.WordWrap; text: win.meldung; color: "white"; font.family: Theme.fontFamily; font.pixelSize: 14 }
    }
}
