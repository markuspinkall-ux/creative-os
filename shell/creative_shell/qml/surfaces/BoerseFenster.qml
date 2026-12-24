import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import Creative

// „Börse einstellen“: oben die Werte im Widget (zum Herausnehmen), darunter suchen –
// nach Firmenname oder Kürzel – oder im Katalog antippen. Kein Kürzel-Wissen nötig.
Window {
    id: win
    property var w          // stocksWidget
    title: I18n.tr("Börse einstellen")
    width: 600
    height: 640
    minimumWidth: 460
    minimumHeight: 480
    color: Theme.surface
    flags: Qt.Dialog

    property int gruppe: 0
    property alias suchText: suchfeld.text
    property string meldung: ""
    readonly property var gewaehlt: (w ? w.value : "").split(" ").filter(x => x.length)
    readonly property bool suchmodus: suchfeld.text.trim().length > 0
    readonly property bool kuerzelArtig: /^[A-Za-z0-9^.=\-]{1,20}$/.test(suchfeld.text.trim())

    function oeffnen() {
        suchfeld.text = ""
        meldung = ""
        show()
        raise()
        requestActivate()
        Qt.callLater(() => suchfeld.forceActiveFocus())
    }
    function nameVon(sym) {
        const q = ((w && w.data) || ({})).quotes || []
        for (let i = 0; i < q.length; i++) if (q[i].symbol === sym) return q[i].name
        const k = w ? w.katalog : []
        for (let g = 0; g < k.length; g++)
            for (let e = 0; e < k[g].eintraege.length; e++) if (k[g].eintraege[e].symbol === sym) return k[g].eintraege[e].name
        return ""
    }
    function drin(sym) { return gewaehlt.indexOf(sym) >= 0 }
    function umschalten(sym) {
        if (drin(sym)) { w.aktieWeg(sym); meldung = "" }
        else meldung = w.aktieHinzu(sym)
    }

    Shortcut { sequence: "Escape"; onActivated: suchfeld.text.length ? suchfeld.text = "" : win.close() }
    Timer { id: suchPause; interval: 350; onTriggered: win.w.suchen(suchfeld.text) }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 14

        // ---- Kopf ---------------------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            SvgIcon { name: "chart"; size: 20 }
            Text { text: I18n.tr("Börse einstellen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
            Item { Layout.fillWidth: true }
            Text {
                text: I18n.tr("{n} von {max} im Widget").replace("{n}", win.gewaehlt.length).replace("{max}", win.w ? win.w.boerseMax : 6)
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
        }

        // ---- Im Widget ----------------------------------------------------------
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: win.gewaehlt
                delegate: Rectangle {
                    required property string modelData
                    height: 36
                    width: chipZeile.implicitWidth + 20
                    radius: 18
                    color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)
                    Row {
                        id: chipZeile
                        anchors.verticalCenter: parent.verticalCenter
                        x: 12
                        spacing: 8
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: win.nameVon(modelData) || modelData
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.bold: true
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: win.nameVon(modelData).length > 0
                            text: modelData
                            color: Theme.textMuted
                            font.family: "monospace"
                            font.pixelSize: 11
                        }
                        IconButton {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: win.gewaehlt.length > 1
                            icon: "close"; iconSize: 11; width: 22; height: 22
                            label: I18n.tr("Herausnehmen")
                            onClicked: win.umschalten(modelData)
                        }
                    }
                }
            }
        }

        // ---- Suche --------------------------------------------------------------
        TextField {
            id: suchfeld
            GibeonT.ContextMenu.menu: CTextMenu {}
            Layout.fillWidth: true
            Layout.preferredHeight: 42
            leftPadding: 38
            placeholderText: I18n.tr("Suchen: Firma, Index, Krypto oder Kürzel – z. B. Siemens, Bitcoin, AAPL")
            placeholderTextColor: Theme.textMuted
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 14
            selectByMouse: true
            onTextChanged: { win.meldung = ""; suchPause.restart() }
            Keys.onReturnPressed: { suchPause.stop(); win.w.suchen(text) }
            background: Rectangle {
                radius: 11
                color: Theme.ground
                border.color: suchfeld.activeFocus ? Theme.accent : Theme.hairline
                SvgIcon { anchors.verticalCenter: parent.verticalCenter; x: 12; name: "search"; size: 16 }
            }
        }

        Text {
            visible: win.meldung.length > 0
            Layout.fillWidth: true
            text: win.meldung
            color: Theme.flame
            wrapMode: Text.Wrap
            font.family: Theme.fontFamily
            font.pixelSize: 13
        }

        // ---- Katalog: Gruppen ---------------------------------------------------
        Flow {
            visible: !win.suchmodus
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: win.w ? win.w.katalog : []
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    readonly property bool an: win.gruppe === index
                    height: 34
                    width: gText.implicitWidth + 26
                    radius: 17
                    color: an ? Theme.accent : (gMaus.containsMouse ? Theme.tint(0.10) : Theme.tint(0.06))
                    Text {
                        id: gText
                        anchors.centerIn: parent
                        text: modelData.gruppe
                        color: parent.an ? Theme.accentText : Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.bold: parent.an
                    }
                    MouseArea { id: gMaus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: win.gruppe = index }
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.gruppe
                    Accessible.selected: an
                }
            }
        }

        // ---- Liste: Katalog oder Suchtreffer ------------------------------------
        ListView {
            id: liste
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 4
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            model: {
                if (!win.w) return []
                if (!win.suchmodus) {
                    const k = win.w.katalog[win.gruppe]
                    return k ? k.eintraege.map(e => ({ symbol: e.symbol, name: e.name, art: "", boerse: "" })) : []
                }
                const t = win.w.suche.slice()
                const s = suchfeld.text.trim().toUpperCase()
                // Kürzel direkt übernehmen, falls es nicht schon unter den Treffern ist
                if (win.kuerzelArtig && !t.some(x => x.symbol === s))
                    t.push({ symbol: s, name: I18n.tr("„{k}“ als Kürzel übernehmen").replace("{k}", s), art: "", boerse: "" })
                return t
            }
            delegate: Rectangle {
                required property var modelData
                readonly property bool drin: win.drin(modelData.symbol)
                width: liste.width - 12
                height: 52
                radius: 12
                color: zMaus.containsMouse ? Theme.hover : (drin ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.08) : "transparent")
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 10
                    spacing: 12
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            Layout.fillWidth: true
                            text: modelData.name
                            elide: Text.ElideRight
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.bold: true
                        }
                        Text {
                            Layout.fillWidth: true
                            text: [modelData.symbol, modelData.art ? I18n.tr(modelData.art) : "", modelData.boerse].filter(x => x).join(" · ")
                            elide: Text.ElideRight
                            color: Theme.textMuted
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                        }
                    }
                    Rectangle {
                        Layout.preferredWidth: 34
                        Layout.preferredHeight: 34
                        radius: 17
                        color: parent.parent.drin ? Theme.accent : Theme.tint(0.07)
                        SvgIcon { anchors.centerIn: parent; visible: !parent.parent.parent.drin; name: "plus"; size: 15 }
                        Text { anchors.centerIn: parent; visible: parent.parent.parent.drin; text: "✓"; color: Theme.accentText; font.pixelSize: 16; font.bold: true }
                    }
                }
                MouseArea {
                    id: zMaus
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: win.umschalten(modelData.symbol)
                }
                Accessible.role: Accessible.CheckBox
                Accessible.name: modelData.name + ", " + modelData.symbol
                Accessible.checked: drin
                Accessible.onToggleAction: win.umschalten(modelData.symbol)
            }

            Text {
                anchors.centerIn: parent
                width: parent.width - 40
                horizontalAlignment: Text.AlignHCenter
                visible: win.suchmodus && liste.count === 0
                text: win.w && win.w.sucheLaeuft ? I18n.tr("Suche läuft …") : (win.w ? win.w.sucheMeldung : "")
                color: Theme.textMuted
                wrapMode: Text.Wrap
                font.family: Theme.fontFamily
                font.pixelSize: 14
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Text {
                Layout.fillWidth: true
                text: I18n.tr("Kurse verzögert von Yahoo Finance")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            CButton { text: I18n.tr("Fertig"); primary: true; onClicked: win.close() }
        }
    }
}
