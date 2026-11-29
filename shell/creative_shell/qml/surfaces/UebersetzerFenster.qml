import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import Creative

// Fenster des Übersetzers: links eintippen, rechts steht sofort die Übersetzung.
// Ein normales Fenster – der Schreibtisch selbst bekommt unter Wayland keine Tastatur.
Window {
    id: win
    property var tl
    title: I18n.tr("Übersetzer")
    width: 760
    height: 520
    minimumWidth: 480
    minimumHeight: 380
    color: Theme.surface
    flags: Qt.Dialog

    function openTranslator() {
        if (input.text !== tl.input) input.text = tl.input
        show()
        raise()
        requestActivate()
        Qt.callLater(() => input.forceActiveFocus())
    }
    function langName(code) {
        const list = win.tl.languageList
        for (let i = 0; i < list.length; i++)
            if (list[i].code === code) return list[i].name
        return code
    }

    Shortcut { sequence: "Escape"; onActivated: langPanel.opened ? langPanel.close() : win.close() }
    Shortcut { sequences: ["Ctrl+Return", "Ctrl+Enter"]; onActivated: win.tl.translateNow() }

    readonly property bool ready: tl.state === "bereit"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        // ---- Kopf: Sprachen wählen ------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            SvgIcon { name: "translate"; size: 20 }
            Text { text: I18n.tr("Übersetzer"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
            Item { Layout.fillWidth: true }
            CButton {
                text: I18n.tr("Sprachen …")
                enabled: win.tl.state !== "fehlt"
                onClicked: { win.tl.loadCatalogue(); langPanel.open() }
            }
        }

        RowLayout {
            visible: win.ready
            Layout.fillWidth: true
            spacing: 8
            CButton {
                id: srcBtn
                Layout.fillWidth: true
                text: win.langName(win.tl.source) + "  ▾"
                onClicked: srcMenu.popup(srcBtn, 0, srcBtn.height + 4)
                CMenu {
                    id: srcMenu
                    Repeater {
                        model: win.tl.languageList
                        CMenuItem { required property var modelData; text: modelData.name; onTriggered: win.tl.setLanguages(modelData.code, win.tl.target) }
                    }
                }
            }
            IconButton {
                width: 38; height: 38; icon: "replace"; iconSize: 17
                label: I18n.tr("Sprachen tauschen")
                onClicked: win.tl.swap()
            }
            CButton {
                id: dstBtn
                Layout.fillWidth: true
                text: win.langName(win.tl.target) + "  ▾"
                onClicked: dstMenu.popup(dstBtn, 0, dstBtn.height + 4)
                CMenu {
                    id: dstMenu
                    Repeater {
                        model: win.tl.languageList
                        CMenuItem { required property var modelData; text: modelData.name; onTriggered: win.tl.setLanguages(win.tl.source, modelData.code) }
                    }
                }
            }
        }

        // ---- Einrichten / fehlt ---------------------------------------------------
        ColumnLayout {
            visible: !win.ready
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
                text: win.tl.state === "fehlt"
                      ? I18n.tr("Der Übersetzer ist in dieser Version von Gibeon OS noch nicht enthalten. Bitte in der Systemsteuerung unter „Updates“ aktualisieren.")
                      : I18n.tr("Der Übersetzer arbeitet komplett offline auf deinem PC. Zum Einrichten lädt er einmal die Sprachpakete Deutsch → Englisch und Englisch → Deutsch (zusammen etwa 200 MB). Weitere Sprachen kannst du danach unter „Sprachen …“ dazuladen.")
            }
            Text {
                Layout.fillWidth: true
                visible: win.tl.state !== "fehlt"
                wrapMode: Text.Wrap
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
                text: I18n.tr("Die Sprachpakete stammen von Argos Translate (freie Modelle, u. a. OPUS-MT). Beim Laden sieht deren Server deine IP-Adresse – übersetzt wird danach ohne Internet.")
            }
            Rectangle {
                visible: win.tl.state === "laedt"
                Layout.fillWidth: true
                height: 6; radius: 3; color: Theme.tint(0.08)
                Rectangle { width: parent.width * Math.max(0.02, win.tl.progress / 100); height: 6; radius: 3; color: Theme.accent }
            }
            Text {
                Layout.fillWidth: true
                visible: win.tl.status.length > 0
                text: win.tl.status
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; wrapMode: Text.Wrap
            }
            CButton {
                visible: win.tl.state === "einrichten"
                primary: true
                enabled: !win.tl.job.length
                text: I18n.tr("Deutsch und Englisch einrichten")
                onClicked: win.tl.setup()
            }
            Item { Layout.fillHeight: true }
        }

        // ---- Text links, Übersetzung rechts ---------------------------------------
        GridLayout {
            visible: win.ready
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: win.width >= 640 ? 2 : 1
            columnSpacing: 12
            rowSpacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 16
                color: Theme.ground
                border.color: input.activeFocus ? Theme.accent : Theme.hairline
                border.width: input.activeFocus ? 1.5 : 1
                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 4
                    anchors.bottomMargin: 26
                    TextArea {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: input
                        placeholderText: I18n.tr("Text eingeben oder einfügen …")
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        background: null
                        Accessible.name: I18n.tr("Text zum Übersetzen")
                        Component.onCompleted: text = win.tl.input
                        onTextChanged: {
                            if (text.length > win.tl.maxChars) { remove(win.tl.maxChars, text.length); return }
                            if (text !== win.tl.input) win.tl.setInput(text)
                        }
                        Connections {
                            target: win.tl
                            function onChanged() { if (input.text !== win.tl.input) input.text = win.tl.input }
                        }
                    }
                }
                Text {
                    anchors.left: parent.left; anchors.bottom: parent.bottom
                    anchors.margins: 10
                    text: input.text.length + " / " + win.tl.maxChars
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                }
                IconButton {
                    anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 4
                    width: 30; height: 30; icon: "close"; iconSize: 13
                    visible: input.text.length > 0
                    label: I18n.tr("Text löschen")
                    onClicked: { win.tl.setInput(""); input.forceActiveFocus() }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: 16
                color: Theme.tint(0.04)
                border.color: Theme.hairline
                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 4
                    anchors.bottomMargin: 26
                    TextArea {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        readOnly: true
                        text: win.tl.output
                        placeholderText: win.tl.busy ? I18n.tr("Übersetze …") : I18n.tr("Übersetzung")
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        opacity: win.tl.busy ? 0.6 : 1
                        font.family: Theme.fontFamily
                        font.pixelSize: 15
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        background: null
                        Accessible.name: I18n.tr("Übersetzung")
                    }
                }
                Text {
                    anchors.left: parent.left; anchors.bottom: parent.bottom; anchors.right: copyBtn.left
                    anchors.margins: 10
                    text: win.tl.error.length ? win.tl.error : (win.tl.busy ? I18n.tr("Übersetze …") : "")
                    color: win.tl.error.length ? "#e5484d" : Theme.textMuted
                    font.family: Theme.fontFamily; font.pixelSize: 11; elide: Text.ElideRight
                }
                IconButton {
                    id: copyBtn
                    anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 4
                    width: 30; height: 30; icon: "copy"; iconSize: 14
                    visible: win.tl.output.length > 0
                    label: I18n.tr("Übersetzung kopieren")
                    onClicked: { win.tl.copyResult(); copied.restart() }
                }
                Text {
                    anchors.right: copyBtn.left; anchors.verticalCenter: copyBtn.verticalCenter
                    visible: copied.running
                    text: I18n.tr("Kopiert")
                    color: Theme.ok; font.family: Theme.fontFamily; font.pixelSize: 11
                    Timer { id: copied; interval: 1500 }
                }
            }
        }
    }

    // ---- Weitere Sprachen laden ----------------------------------------------------
    Popup {
        id: langPanel
        parent: Overlay.overlay
        width: Math.min(win.width - 32, 460)
        height: win.height - 48
        x: (win.width - width) / 2
        y: 24
        modal: true
        padding: 18
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
        contentItem: ColumnLayout {
            spacing: 10
            RowLayout {
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: I18n.tr("Sprachen"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
                IconButton { width: 32; height: 32; icon: "close"; iconSize: 14; label: I18n.tr("Schließen"); onClicked: langPanel.close() }
            }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                text: I18n.tr("Deutsch und Englisch sind fest dabei. Jede weitere Sprache lädt zwei Pakete (hin und zurück, zusammen etwa 200 MB); zwischen zwei Sprachen ohne direktes Paket wird über Englisch übersetzt.")
            }
            Text {
                Layout.fillWidth: true
                visible: win.tl.status.length > 0 && win.ready
                text: win.tl.status
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; wrapMode: Text.Wrap
            }
            Rectangle {
                visible: win.tl.job.length > 0 && win.tl.job !== "grund"
                Layout.fillWidth: true
                height: 6; radius: 3; color: Theme.tint(0.08)
                Rectangle { width: parent.width * Math.max(0.02, win.tl.progress / 100); height: 6; radius: 3; color: Theme.accent }
            }
            Text {
                Layout.fillWidth: true
                visible: win.tl.catalogueLoading || win.tl.catalogueError.length > 0
                text: win.tl.catalogueLoading ? I18n.tr("Lade die Liste der Sprachen …") : win.tl.catalogueError
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13; wrapMode: Text.Wrap
            }
            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 4
                model: win.tl.catalogue
                ScrollBar.vertical: ScrollBar {}
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view.width
                    height: 46
                    radius: 10
                    color: rowMouse.containsMouse ? Theme.tint(0.05) : "transparent"
                    MouseArea { id: rowMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                    Text {
                        anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                        text: modelData.name
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14
                    }
                    CButton {
                        anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter
                        text: modelData.loading ? I18n.tr("Lädt …") : modelData.installed ? I18n.tr("Entfernen") : I18n.tr("Laden")
                        primary: !modelData.installed && !modelData.loading
                        enabled: !win.tl.job.length && win.tl.state !== "fehlt"
                        onClicked: modelData.installed ? win.tl.removeLanguage(modelData.code) : win.tl.installLanguage(modelData.code)
                    }
                }
            }
        }
    }
}
