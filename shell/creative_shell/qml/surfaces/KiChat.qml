import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Window
import Creative

// Chat-Fenster des KI-Helfers (lokales Open-Source-Modell).
// Ein normales Fenster – der Schreibtisch selbst bekommt unter Wayland keine Tastatur.
Window {
    id: win
    property var ki
    title: "Qwen 4"
    width: 500
    height: 680
    minimumWidth: 380
    minimumHeight: 460
    color: Theme.surface
    // Eigenes Programm „Qwen 4“ (Startmenü) – mit Symbol in der Taskleiste
    flags: Qt.Window

    function openChat(prefill) {
        if (!visible) {
            ki.programmKennung(true)
            show()
            Qt.callLater(() => ki.programmKennung(false))
        }
        raise()
        requestActivate()
        if (prefill !== undefined && prefill.length) input.text = prefill
        Qt.callLater(() => { input.forceActiveFocus(); list.positionViewAtEnd() })
    }
    function send() {
        const t = input.text.trim()
        if (!t.length || ki.busy) return
        ki.ask(t)
        input.text = ""
    }

    // Esc: erst das Vorlesen anhalten, dann das Fenster schließen
    Shortcut {
        sequence: "Escape"
        onActivated: {
            if (voicePanel.opened) voicePanel.close()
            else if (win.ki.voice.speaking) win.ki.voice.stop()
            else win.close()
        }
    }

    Connections {
        target: win.ki
        function onMessagesChanged() { Qt.callLater(() => list.positionViewAtEnd()) }
    }

    readonly property bool setupMode: ki.state !== "bereit"

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ---- Kopf ------------------------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 14
            Layout.bottomMargin: 10
            spacing: 10
            Rectangle {
                width: 38; height: 38; radius: 12
                color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.18)
                SvgIcon { anchors.centerIn: parent; name: "sparkle"; size: 20 }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text { text: "Qwen 4"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 16; font.bold: true }
                Text {
                    Layout.fillWidth: true
                    text: (ki.modelName ? ki.modelName + " · " : "") + I18n.tr("läuft auf deinem PC · Open Source")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }
            IconButton {
                visible: !win.setupMode && ki.voice.speaking
                icon: "stop"; iconSize: 18; width: 34; height: 34
                label: I18n.tr("Vorlesen anhalten")
                onClicked: ki.voice.stop()
            }
            IconButton {
                visible: !win.setupMode && ki.voice.available
                icon: ki.voice.autoRead ? "volume" : "volume-off"; iconSize: 18; width: 34; height: 34
                active: ki.voice.autoRead
                label: ki.voice.autoRead ? I18n.tr("Antworten vorlesen: an") : I18n.tr("Antworten vorlesen: aus")
                onClicked: ki.voice.setAutoRead(!ki.voice.autoRead)
            }
            IconButton {
                visible: !win.setupMode
                icon: "settings"; iconSize: 18; width: 34; height: 34
                label: I18n.tr("Stimme wählen")
                onClicked: voicePanel.open()
            }
            IconButton {
                visible: !win.setupMode
                icon: "repo"; iconSize: 18; width: 34; height: 34
                active: ki.githubUser.length > 0
                label: ki.githubUser.length ? I18n.tr("GitHub: verbunden als %1").arg(ki.githubUser) : I18n.tr("GitHub verbinden")
                onClicked: githubPanel.open()
            }
            IconButton {
                visible: !win.setupMode
                icon: "plus"; iconSize: 18; width: 34; height: 34
                label: I18n.tr("Neues Gespräch")
                onClicked: { ki.clear(); input.forceActiveFocus() }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.hairline }

        // ---- Einrichten ---------------------------------------------------------------
        Flickable {
            visible: win.setupMode
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentHeight: setupCol.implicitHeight + 32
            clip: true
            ColumnLayout {
                id: setupCol
                x: 20; y: 18
                width: parent.width - 40
                spacing: 12
                Text {
                    Layout.fillWidth: true
                    text: I18n.tr("Einmal einrichten")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 20; font.bold: true
                }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                    text: I18n.tr("Qwen 4 beantwortet Wissensfragen und formuliert E-Mails – ohne Konto und ohne Cloud. ")
                        + I18n.tr("Dafür wird einmalig ein Sprachmodell (Qwen4-35B-A3B von Alibaba, Apache-2.0-Lizenz, rund 33 GB) geladen. ")
                        + I18n.tr("Es gilt danach für alle Benutzerkonten auf diesem PC.")
                }
                Repeater {
                    model: ki.models
                    delegate: Rectangle {
                        id: option
                        required property var modelData
                        readonly property bool chosen: ki.choice === modelData.key
                        Layout.fillWidth: true
                        implicitHeight: optCol.implicitHeight + 22
                        radius: 14
                        color: chosen ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.13)
                                      : (optMouse.containsMouse ? Theme.hover : Theme.subtle)
                        border.color: chosen ? Theme.accent : Theme.hairline
                        border.width: chosen ? 1.5 : 1
                        opacity: ki.state === "laedt" && !chosen ? 0.5 : 1
                        RowLayout {
                            anchors.fill: parent
                            anchors.margins: 12
                            spacing: 12
                            Rectangle {
                                width: 18; height: 18; radius: 9
                                color: "transparent"
                                border.color: option.chosen ? Theme.accent : Theme.track
                                border.width: 2
                                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Theme.accent; visible: option.chosen }
                            }
                            ColumnLayout {
                                id: optCol
                                Layout.fillWidth: true
                                spacing: 2
                                RowLayout {
                                    spacing: 8
                                    Text { text: option.modelData.name; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                                    Rectangle {
                                        visible: option.modelData.empfohlen
                                        implicitWidth: rec.implicitWidth + 14; implicitHeight: 20; radius: 10
                                        color: Qt.rgba(Theme.ok.r, Theme.ok.g, Theme.ok.b, 0.18)
                                        Text { id: rec; anchors.centerIn: parent; text: I18n.tr("Empfohlen für deinen PC"); color: Theme.ok; font.family: Theme.fontFamily; font.pixelSize: 11; font.bold: true }
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: option.modelData.beschreibung + " · " + String(option.modelData.gb).replace(".", ",") + I18n.tr(" GB")
                                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                        MouseArea {
                            id: optMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: ki.state !== "laedt"
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ki.chooseModel(option.modelData.key)
                        }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.name
                        Accessible.checked: chosen
                    }
                }
                // Fortschritt
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: ki.state === "laedt"
                    spacing: 6
                    Rectangle {
                        Layout.fillWidth: true
                        height: 8; radius: 4
                        color: Theme.tint(0.08)
                        Rectangle {
                            width: parent.width * Math.max(0.02, ki.progress / 100)
                            height: parent.height; radius: 4
                            color: Theme.accent
                            Behavior on width { NumberAnimation { duration: 300 } }
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: ki.progress + " % · " + ki.status
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: I18n.tr("Du kannst das Fenster schließen – der Download läuft weiter.")
                        color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: ki.state === "einrichten" && ki.status.length > 0
                    text: ki.status
                    color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 13
                    wrapMode: Text.Wrap
                }
                CButton {
                    Layout.alignment: Qt.AlignRight
                    visible: ki.state === "einrichten"
                    primary: true
                    text: I18n.tr("Jetzt einrichten")
                    onClicked: ki.install()
                }
            }
        }

        // ---- Verlauf --------------------------------------------------------------------
        ListView {
            id: list
            visible: !win.setupMode
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 10
            topMargin: 14
            bottomMargin: 14
            model: ki.messages
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            // Leerer Verlauf: Begrüßung + Beispiele
            Column {
                visible: list.count === 0
                anchors.centerIn: parent
                width: Math.min(parent.width - 48, 380)
                spacing: 12
                SvgIcon { anchors.horizontalCenter: parent.horizontalCenter; name: "sparkle"; size: 34 }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: I18n.tr("Was möchtest du wissen?")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true
                }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    text: I18n.tr("Frag nach Allgemeinwissen, lass dir etwas erklären oder eine E-Mail formulieren.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 13
                }
                Repeater {
                    model: [
                        I18n.tr("Wer war der erste Bundeskanzler?"),
                        I18n.tr("Erklär mir einfach, wie ein Regenbogen entsteht."),
                        I18n.tr("Schreib eine kurze E-Mail an meinen Vermieter: Die Heizung im Bad ist kaputt."),
                        I18n.tr("Wie viele Einwohner hat Deutschland?")
                    ]
                    delegate: Rectangle {
                        required property string modelData
                        width: parent.width
                        height: exText.implicitHeight + 18
                        radius: 12
                        color: exMouse.containsMouse ? Theme.hover : Theme.subtle
                        border.color: Theme.hairline
                        Text {
                            id: exText
                            anchors.fill: parent
                            anchors.margins: 9
                            anchors.leftMargin: 14
                            text: parent.modelData
                            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13
                            wrapMode: Text.Wrap
                            verticalAlignment: Text.AlignVCenter
                        }
                        MouseArea { id: exMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ki.ask(parent.modelData) }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData
                    }
                }
            }

            delegate: Item {
                id: msg
                required property var modelData
                required property int index
                readonly property bool mine: modelData.role === "user"
                readonly property bool last: index === list.count - 1
                width: list.width
                height: bubble.height + (tools.visible ? tools.height + 4 : 0)

                Rectangle {
                    id: bubble
                    x: msg.mine ? parent.width - width - 14 : 14
                    width: Math.min(list.width * (msg.mine ? 0.8 : 0.9), body.implicitWidth + 28)
                    height: Math.max(40, body.implicitHeight + 20)
                    radius: 16
                    color: msg.mine ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, Theme.light ? 0.16 : 0.22)
                                    : Theme.raised
                    border.color: msg.modelData.fehler ? Theme.flame : "transparent"
                    TextEdit {
                        id: body
                        x: 14; y: 10
                        width: Math.min(implicitWidth, list.width * (msg.mine ? 0.8 : 0.9) - 28)
                        // einzelne Zeilenumbrüche (E-Mails!) im Markdown erhalten
                        text: msg.modelData.text.length ? (msg.mine ? msg.modelData.text : msg.modelData.text.replace(/\n/g, "  \n"))
                              : (win.ki.status.length ? win.ki.status : I18n.tr("Denkt nach …"))
                        textFormat: msg.mine ? TextEdit.PlainText : TextEdit.MarkdownText
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.Wrap
                        color: msg.modelData.text.length ? Theme.text : Theme.textMuted
                        selectionColor: Theme.accent
                        selectedTextColor: Theme.accentText
                        font.family: Theme.fontFamily
                        font.pixelSize: 14
                        onLinkActivated: (link) => Qt.openUrlExternally(link)
                        Accessible.name: msg.mine ? I18n.tr("Du: ") + text : "Qwen 4: " + text
                    }
                }
                Flow {
                    id: tools
                    visible: !msg.mine && msg.modelData.text.length > 0 && !(msg.last && win.ki.busy)
                    x: 18
                    width: list.width - 36
                    anchors.top: bubble.bottom
                    anchors.topMargin: 4
                    spacing: 6
                    Rectangle {
                        width: copyRow.implicitWidth + 16; height: 24; radius: 12
                        color: copyMouse.containsMouse ? Theme.hover : "transparent"
                        Row {
                            id: copyRow
                            anchors.centerIn: parent
                            spacing: 5
                            SvgIcon { name: "copy"; size: 13; anchors.verticalCenter: parent.verticalCenter }
                            Text { id: copyLabel; text: I18n.tr("Kopieren"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                        }
                        MouseArea {
                            id: copyMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { win.ki.copy(msg.index); copyLabel.text = I18n.tr("Kopiert ✓"); copyReset.restart() }
                        }
                        Timer { id: copyReset; interval: 1600; onTriggered: copyLabel.text = I18n.tr("Kopieren") }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Antwort kopieren")
                    }
                    Rectangle {
                        visible: win.ki.voice.available
                        width: speakRow.implicitWidth + 16; height: 24; radius: 12
                        color: speakMouse.containsMouse ? Theme.hover : "transparent"
                        Row {
                            id: speakRow
                            anchors.centerIn: parent
                            spacing: 5
                            SvgIcon { name: "volume"; size: 13; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: I18n.tr("Vorlesen"); color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                        }
                        MouseArea {
                            id: speakMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: win.ki.speak(msg.index)
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: I18n.tr("Antwort vorlesen")
                    }
                    Repeater {
                        model: msg.modelData.quellen || []
                        delegate: Rectangle {
                            required property var modelData
                            width: srcText.width + 16; height: 24; radius: 12
                            color: srcMouse.containsMouse ? Theme.hover : "transparent"
                            border.color: Theme.hairline
                            Text {
                                id: srcText
                                anchors.centerIn: parent
                                text: "W  " + parent.modelData.titel
                                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 11
                                width: Math.min(implicitWidth, 200)
                                elide: Text.ElideRight
                            }
                            MouseArea { id: srcMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Qt.openUrlExternally(parent.modelData.url) }
                            Accessible.role: Accessible.Link
                            Accessible.name: I18n.tr("Wikipedia: ") + modelData.titel
                        }
                    }
                }
            }
        }

        // ---- Rückfrage vor dem Schreiben auf GitHub ------------------------------------------------
        Rectangle {
            visible: !win.setupMode && !!win.ki.confirm.text
            Layout.fillWidth: true
            Layout.leftMargin: 12
            Layout.rightMargin: 12
            Layout.bottomMargin: 8
            Layout.preferredHeight: confirmCol.implicitHeight + 24
            radius: 16
            color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)
            border.color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.55)
            ColumnLayout {
                id: confirmCol
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8
                RowLayout {
                    spacing: 8
                    SvgIcon { name: "repo"; size: 16 }
                    Text {
                        Layout.fillWidth: true
                        text: win.ki.confirm.text || ""
                        wrapMode: Text.Wrap
                        color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                    }
                }
                Rectangle {
                    visible: (win.ki.confirm.vorschau || "").length > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(140, prevText.implicitHeight + 16)
                    radius: 10
                    color: Theme.ground
                    clip: true
                    Flickable {
                        anchors.fill: parent
                        anchors.margins: 8
                        contentHeight: prevText.implicitHeight
                        clip: true
                        Text {
                            id: prevText
                            width: parent.width
                            text: win.ki.confirm.vorschau || ""
                            wrapMode: Text.Wrap
                            color: Theme.textMuted; font.family: "monospace"; font.pixelSize: 11
                        }
                    }
                }
                RowLayout {
                    spacing: 8
                    Item { Layout.fillWidth: true }
                    CButton { text: I18n.tr("Nein"); onClicked: win.ki.confirmAction(false) }
                    CButton { text: I18n.tr("Ja, ausführen"); primary: true; onClicked: win.ki.confirmAction(true) }
                }
            }
        }

        // ---- Eingabe ------------------------------------------------------------------------
        Rectangle { visible: !win.setupMode; Layout.fillWidth: true; height: 1; color: Theme.hairline }
        Item {
            visible: !win.setupMode
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(160, Math.max(52, input.implicitHeight + 8)) + 24
            Rectangle {
                anchors.fill: parent
                anchors.margins: 12
                radius: 22
                color: Theme.ground
                border.color: input.activeFocus ? Theme.accent : Theme.hairline
                border.width: input.activeFocus ? 1.5 : 1
                ScrollView {
                    anchors.left: parent.left
                    anchors.right: sendBtn.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 8
                    TextArea {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: input
                        placeholderText: I18n.tr("Frag mich etwas …")
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        font.family: Theme.fontFamily
                        font.pixelSize: 14
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        background: null
                        topPadding: 13
                        bottomPadding: 13
                        Accessible.name: I18n.tr("Frage an Qwen 4")
                        Keys.onReturnPressed: (event) => {
                            if (event.modifiers & Qt.ShiftModifier) event.accepted = false
                            else win.send()
                        }
                        Keys.onEnterPressed: win.send()
                    }
                }
                Rectangle {
                    id: sendBtn
                    anchors.right: parent.right
                    anchors.rightMargin: 7
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 7
                    width: 38; height: 38; radius: 19
                    color: win.ki.busy ? Theme.tint(0.12) : (input.text.trim().length ? Theme.accent : Theme.tint(0.08))
                    SvgIcon {
                        anchors.centerIn: parent
                        name: win.ki.busy ? "stop" : "send"
                        size: 18
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: win.ki.busy ? win.ki.stop() : win.send()
                    }
                    Accessible.role: Accessible.Button
                    Accessible.name: win.ki.busy ? I18n.tr("Antwort anhalten") : I18n.tr("Senden")
                }
            }
        }
    }

    // ---- GitHub verbinden ------------------------------------------------------------------------
    Popup {
        id: githubPanel
        parent: Overlay.overlay
        width: Math.min(win.width - 32, 460)
        height: Math.min(win.height - 60, ghCol.implicitHeight + 36)
        x: (win.width - width) / 2
        y: 56
        modal: true
        padding: 18
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
        contentItem: ColumnLayout {
            id: ghCol
            spacing: 10
            Text { text: "GitHub"; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
            Text {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                text: I18n.tr("Qwen 4 kann Dateien lesen, Issues schreiben und Änderungen vorschlagen – nur in den freigegebenen Repositories. Bevor etwas geändert wird, fragt Qwen 4 im Chat nach. Dateien landen nie direkt im Hauptzweig, sondern als Pull Request.")
            }
            // nicht verbunden: Token einfügen
            ColumnLayout {
                visible: ki.githubUser.length === 0
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12
                    text: I18n.tr("Erstelle auf GitHub einen „Fine-grained“-Token nur für dein Test-Repo (Rechte: Contents, Issues und Pull requests – Lesen und Schreiben) und füge ihn hier ein. Er wird im Schlüsselbund dieses PCs gespeichert.")
                }
                Text {
                    text: I18n.tr("Token auf GitHub erstellen ↗")
                    color: Theme.accent; font.family: Theme.fontFamily; font.pixelSize: 12; font.underline: tokLink.containsMouse
                    MouseArea { id: tokLink; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: Qt.openUrlExternally("https://github.com/settings/personal-access-tokens/new") }
                }
                Rectangle {
                    Layout.fillWidth: true
                    height: 38; radius: 10
                    color: Theme.ground
                    border.color: tokField.activeFocus ? Theme.accent : Theme.hairline
                    TextField {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: tokField
                        anchors.fill: parent
                        leftPadding: 12
                        echoMode: TextInput.Password
                        placeholderText: "github_pat_…"
                        placeholderTextColor: Theme.textMuted
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: 13
                        background: null
                        Accessible.name: I18n.tr("GitHub-Token")
                        onAccepted: ki.connectGithub(text)
                    }
                }
                CButton {
                    text: ki.githubBusy ? I18n.tr("Verbinde …") : I18n.tr("Verbinden")
                    primary: true
                    enabled: !ki.githubBusy && tokField.text.trim().length > 0
                    onClicked: { ki.connectGithub(tokField.text); tokField.text = "" }
                }
            }
            // verbunden: Konto und Freigaben
            ColumnLayout {
                visible: ki.githubUser.length > 0
                Layout.fillWidth: true
                spacing: 8
                Text {
                    text: I18n.tr("Verbunden als %1").arg(ki.githubUser)
                    color: Theme.ok; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true
                }
                Text {
                    text: I18n.tr("Freigegebene Repositories (mit Komma trennen)")
                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                Rectangle {
                    Layout.fillWidth: true
                    height: 38; radius: 10
                    color: Theme.ground
                    border.color: repoField.activeFocus ? Theme.accent : Theme.hairline
                    TextField {
                        GibeonT.ContextMenu.menu: CTextMenu {}
                        id: repoField
                        anchors.fill: parent
                        leftPadding: 12
                        text: ki.githubRepos
                        color: Theme.text
                        font.family: Theme.fontFamily; font.pixelSize: 13
                        background: null
                        Accessible.name: I18n.tr("Freigegebene Repositories")
                        onAccepted: ki.setGithubRepos(text)
                    }
                }
                RowLayout {
                    spacing: 8
                    CButton { text: I18n.tr("Speichern"); primary: true; onClicked: ki.setGithubRepos(repoField.text) }
                    CButton { text: I18n.tr("Trennen"); onClicked: ki.disconnectGithub() }
                }
            }
            Text {
                visible: ki.githubError.length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: "⚠ " + ki.githubError
                color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 12
            }
        }
    }

    // ---- Stimme wählen ------------------------------------------------------------------------
    Popup {
        id: voicePanel
        parent: Overlay.overlay
        width: Math.min(win.width - 32, 440)
        height: Math.min(win.height - 60, voiceCol.implicitHeight + 36)
        x: (win.width - width) / 2
        y: 56
        modal: true
        padding: 18
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
        contentItem: Flickable {
            contentHeight: voiceCol.implicitHeight
            clip: true
            ColumnLayout {
                id: voiceCol
                width: parent.width
                spacing: 10
                Text { text: I18n.tr("Stimme"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
                Text {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: ki.voice.available
                        ? I18n.tr("Qwen 4 liest seine Antworten vor – offline auf deinem PC. Code wird nicht vorgelesen.")
                        : I18n.tr("Die Sprachausgabe ist auf diesem PC noch nicht verfügbar.")
                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                }
                CSwitch {
                    Layout.fillWidth: true
                    label: I18n.tr("Antworten automatisch vorlesen")
                    checked: ki.voice.autoRead
                    onToggled: (value) => ki.voice.setAutoRead(value)
                }
                Repeater {
                    model: ki.voice.voices
                    delegate: Rectangle {
                        id: vopt
                        required property var modelData
                        readonly property bool chosen: ki.voice.voice === modelData.key
                        readonly property bool loading: ki.voice.loadingVoice === modelData.key
                        Layout.fillWidth: true
                        implicitHeight: 58
                        radius: 14
                        color: chosen ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.13)
                                      : (vMouse.containsMouse ? Theme.hover : Theme.subtle)
                        border.color: chosen ? Theme.accent : Theme.hairline
                        border.width: chosen ? 1.5 : 1
                        MouseArea {
                            id: vMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: vopt.modelData.installiert
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ki.voice.setVoice(vopt.modelData.key)
                        }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 10
                            spacing: 10
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    text: vopt.modelData.name + "  ·  " + vopt.modelData.geschlecht
                                    color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: vopt.loading ? ki.voice.progress + " % · " + ki.voice.status : vopt.modelData.beschreibung
                                    color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12
                                    elide: Text.ElideRight
                                }
                            }
                            CButton {
                                visible: vopt.modelData.installiert
                                text: I18n.tr("Probe")
                                onClicked: ki.voice.preview(vopt.modelData.key)
                            }
                            CButton {
                                visible: !vopt.modelData.installiert
                                enabled: ki.voice.loadingVoice === ""
                                text: vopt.loading ? I18n.tr("Lädt …") : I18n.tr("Laden · ") + vopt.modelData.mb + I18n.tr(" MB")
                                onClicked: ki.voice.installVoice(vopt.modelData.key)
                            }
                        }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.name + ", " + modelData.geschlecht
                        Accessible.checked: chosen
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: ki.voice.loadingVoice === "" && ki.voice.status.length > 0
                    text: ki.voice.status
                    color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
                Text { text: I18n.tr("Tempo"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                CSlider {
                    Layout.fillWidth: true
                    from: 0.7; to: 1.5; stepSize: 0.05
                    value: ki.voice.speed
                    onMoved: ki.voice.setSpeed(value)
                    Accessible.name: I18n.tr("Tempo der Stimme")
                }
                Text { text: I18n.tr("Lautstärke"); color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
                CSlider {
                    Layout.fillWidth: true
                    from: 0.1; to: 1.0; stepSize: 0.05
                    value: ki.voice.volume
                    onMoved: ki.voice.setVolume(value)
                    Accessible.name: I18n.tr("Lautstärke der Stimme")
                }
                CButton {
                    Layout.alignment: Qt.AlignRight
                    text: I18n.tr("Fertig")
                    primary: true
                    onClicked: voicePanel.close()
                }
            }
        }
    }
}
