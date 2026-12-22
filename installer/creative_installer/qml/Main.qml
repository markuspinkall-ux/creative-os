import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Gibeon OS installieren – läuft in der Live-Umgebung über dem Desktop.
ApplicationWindow {
    id: win
    width: 1060
    height: 680
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    visibility: installer.demo ? Window.Windowed : Window.Maximized
    title: I18n.tr("Gibeon OS installieren")
    color: Theme.ground
    font.family: Theme.fontFamily

    property int step: Math.min(startStep, 4)
    readonly property var steps: [
        { title: I18n.tr("Willkommen"), icon: "sparkle" },
        { title: I18n.tr("Festplatte"), icon: "drive" },
        { title: I18n.tr("Benutzer"), icon: "lock" },
        { title: I18n.tr("Überblick"), icon: "list" },
        { title: I18n.tr("Installieren"), icon: "download" }
    ]

    // Auswahl
    property string disk: ""
    property string keyboard: "Deutsch"
    // Sprache des neuen Systems – die Installation selbst wechselt sofort mit
    property string lang: "de"
    readonly property var langs: [
        { code: "de", name: "Deutsch", keyboard: "Deutsch", zone: "Europe/Berlin" },
        { code: "en", name: "English", keyboard: "Englisch (UK)", zone: "Europe/London" }
    ]
    readonly property var langInfo: langs.filter(function (l) { return l.code === lang })[0] || langs[0]
    function setLang(code) {
        lang = code
        I18n.override = code
        keyboard = langInfo.keyboard
    }
    property string fullName: ""
    property string userName: ""
    property bool userEdited: false
    property string password: ""
    property string password2: ""
    property string hostName: "creative-os"
    property bool understood: false
    property string hint: ""
    property bool logOpen: autoMode

    // Testlauf in der VM (creative-installer --auto): Schritte nacheinander selbst ausfüllen
    Timer {
        running: autoMode && win.step < 4
        interval: 5000
        repeat: true
        onTriggered: {
            if (win.step === 1) {
                for (var i = 0; i < installer.disks.length; i++)
                    if (installer.disks[i].eligible) { win.disk = installer.disks[i].path; break }
            } else if (win.step === 2) {
                win.fullName = "Test"; win.userName = "tester"
                win.password = "creative-test"; win.password2 = "creative-test"
            } else if (win.step === 3) {
                win.understood = true
            }
            if (win.canGoOn()) win.next()
        }
    }

    readonly property var chosenDisk: {
        for (var i = 0; i < installer.disks.length; i++)
            if (installer.disks[i].path === disk) return installer.disks[i]
        return null
    }

    // KI gleich mit einrichten (empfohlen): Qwen 4, Spracherkennung und Stimme für den Sprachassistenten
    // „Gibeon“ – lädt nach dem ersten Start im Hintergrund
    property bool kiMitladen: true

    function config() {
        return { disk: disk, keyboard: keyboard, fullName: fullName, userName: userName,
                 password: password, password2: password2, hostName: hostName,
                 lang: lang, timezone: langInfo.zone, kiMitladen: kiMitladen }
    }

    function canGoOn() {
        if (step === 1) return chosenDisk !== null && chosenDisk.eligible
        if (step === 2) return fullName.trim().length > 0 && userName.length > 0
                               && password.length >= 6 && password === password2
        if (step === 3) return understood
        return true
    }

    function next() {
        hint = ""
        if (step === 2) {
            var err = installer.check(config())
            if (err.length > 0 && err.indexOf("Festplatte") < 0) { hint = I18n.tr(err); return }
        }
        if (step === 3) {
            installer.start(config())
            step = 4
            return
        }
        if (step < 3) step++
    }
    function back() { hint = ""; if (step > 0 && step < 4) step-- }

    component Field: Column {
        id: fieldRoot
        property alias label: lbl.text
        property alias text: input.text
        property alias echo: input.echoMode
        property string placeholder: ""
        signal edited(string value)
        spacing: 5
        Text { id: lbl; color: Theme.text; font.pixelSize: 12; font.bold: true }
        Rectangle {
            width: fieldRoot.width; height: 40; radius: Theme.radiusRow
            color: Theme.ground
            border.color: input.activeFocus ? Theme.accent : Theme.hairline
            TextInput {
                id: input
                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                verticalAlignment: TextInput.AlignVCenter
                color: Theme.text; font.pixelSize: 14
                selectionColor: Theme.accent; selectedTextColor: Theme.accentText
                clip: true
                onTextEdited: fieldRoot.edited(text)
            }
            Text {
                visible: !input.text && !input.activeFocus
                x: 12; anchors.verticalCenter: parent.verticalCenter
                text: fieldRoot.placeholder
                color: Theme.textMuted; font.pixelSize: 14
            }
        }
    }

    // ---- Hintergrund: wie der Desktop ----------------------------------------------------
    Image {
        anchors.fill: parent
        source: wallpaperUrl
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: 1920
    }
    Rectangle { anchors.fill: parent; color: Qt.rgba(1, 1, 1, 0.12) }

    // ---- Fenster-Karte ----------------------------------------------------------------------
    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 980)
        height: Math.min(parent.height - 80, 600)
        radius: 26
        color: Qt.rgba(1, 1, 1, 0.9)            // Glaskarte (Aurora)
        border.color: Qt.rgba(1, 1, 1, 0.95)
        clip: true

        // Seitenleiste mit den Schritten
        Rectangle {
            id: side
            width: 230
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            radius: 22
            color: Theme.footer
            Rectangle { anchors.right: parent.right; width: 22; height: parent.height; color: Theme.footer }
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.hairline }

            Row {
                x: 22; y: 24
                spacing: 12
                Rectangle {          // G-Logo im hellen Glaskreis
                    width: 42; height: 42; radius: 21
                    color: "#ffffff"
                    border.color: Theme.hairline
                    Image { anchors.centerIn: parent; source: logoUrl; width: 26; height: 26; sourceSize: Qt.size(52, 52); smooth: true }
                }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: I18n.tr("Gibeon OS"); color: Theme.text; font.pixelSize: 16; font.bold: true }
                    Text { text: I18n.tr("Installation"); color: Theme.textMuted; font.pixelSize: 12 }
                }
            }

            Column {
                x: 14; y: 96
                width: parent.width - 28
                spacing: 4
                Repeater {
                    model: win.steps
                    delegate: Rectangle {
                        width: parent.width
                        height: 40
                        radius: Theme.radiusRow
                        color: index === win.step ? Theme.accent : "transparent"
                        Row {
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 10
                            Rectangle {
                                width: 22; height: 22; radius: 11
                                anchors.verticalCenter: parent.verticalCenter
                                color: index < win.step ? Theme.ok : (index === win.step ? Theme.accentText : Qt.rgba(1, 1, 1, 0.08))
                                Text {
                                    anchors.centerIn: parent
                                    text: index < win.step ? "✓" : (index + 1)
                                    color: index < win.step ? Theme.accentText : (index === win.step ? Theme.accent : Theme.textMuted)
                                    font.pixelSize: 11; font.bold: true
                                }
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.title
                                color: index === win.step ? Theme.accentText : (index < win.step ? Theme.text : Theme.textMuted)
                                font.pixelSize: 13; font.bold: index === win.step
                            }
                        }
                    }
                }
            }

            Text {
                anchors.left: parent.left; anchors.leftMargin: 22
                anchors.bottom: parent.bottom; anchors.bottomMargin: 20
                width: parent.width - 44
                wrapMode: Text.WordWrap
                text: installer.demo ? I18n.tr("Vorführung – es wird nichts installiert")
                                     : I18n.tr("Ausgabe: ") + (installer.variant === "nvidia" ? "NVIDIA-Grafik" : "AMD/Intel-Grafik")
                color: Theme.textMuted; font.pixelSize: 11
            }
        }

        // Inhalt
        Item {
            id: content
            anchors.left: side.right
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: footer.top
            anchors.margins: 36

            // ---- 0) Willkommen ---------------------------------------------------------
            Column {
                visible: win.step === 0
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                spacing: 18
                Text { text: I18n.tr("Willkommen bei Gibeon OS"); color: Theme.text; font.pixelSize: 30; font.bold: true }
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    lineHeight: 1.3
                    text: I18n.tr("Du kannst Gibeon OS jetzt fest auf deinem PC einrichten. Das dauert etwa 10 bis 20 Minuten und klappt ohne Internet. Bis du auf „Jetzt installieren“ klickst, wird nichts verändert.")
                    color: Theme.text; font.pixelSize: 15
                }
                // Sprache wählen (Language · Langue · Idioma · Lingua)
                Flow {
                    width: parent.width
                    spacing: 8
                    Repeater {
                        model: win.langs
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool chosen: win.lang === modelData.code
                            width: langLabel.implicitWidth + 32; height: 38; radius: 19
                            color: chosen ? Theme.accent : (langMouse.containsMouse ? Theme.hover : Theme.raised)
                            border.color: chosen ? Theme.accent : Theme.hairline
                            Text {
                                id: langLabel
                                anchors.centerIn: parent
                                text: modelData.name
                                color: parent.chosen ? Theme.accentText : Theme.text
                                font.pixelSize: 14; font.bold: true
                            }
                            MouseArea {
                                id: langMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: win.setLang(modelData.code)
                            }
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: modelData.name
                            Accessible.checked: chosen
                        }
                    }
                }
                Rectangle {
                    width: parent.width; height: 70; radius: 14
                    color: Theme.raised; border.color: Theme.hairline
                    Row {
                        x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                        Text { text: "⌨"; color: Theme.accent; font.pixelSize: 22; anchors.verticalCenter: parent.verticalCenter }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            Text { text: I18n.tr("Sprache: ") + win.langInfo.name; color: Theme.text; font.pixelSize: 14; font.bold: true }
                            Text { text: I18n.tr("Zeitzone: ") + win.langInfo.zone + I18n.tr(" – alles lässt sich später ändern."); color: Theme.textMuted; font.pixelSize: 12 }
                        }
                    }
                    ComboBox {
                        id: kb
                        anchors.right: parent.right; anchors.rightMargin: 16
                        anchors.verticalCenter: parent.verticalCenter
                        width: 190; height: 36
                        model: installer.keyboards
                        currentIndex: Math.max(0, installer.keyboards.indexOf(win.keyboard))
                        onActivated: win.keyboard = currentText
                        contentItem: Text {
                            leftPadding: 12
                            text: I18n.tr(kb.displayText); color: Theme.text; font.pixelSize: 13
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle { radius: Theme.radiusRow; color: Theme.ground; border.color: Theme.hairline }
                        indicator: SvgIcon { x: kb.width - 26; anchors.verticalCenter: parent.verticalCenter; name: "chevron-down"; size: 14 }
                        popup.background: Rectangle { radius: Theme.radiusRow; color: Theme.raised; border.color: Theme.hairline }
                        delegate: ItemDelegate {
                            width: kb.width
                            contentItem: Text { text: I18n.tr(modelData); color: Theme.text; font.pixelSize: 13 }
                            background: Rectangle { color: highlighted ? Theme.hover : "transparent"; radius: 8 }
                            highlighted: kb.highlightedIndex === index
                        }
                    }
                }
                Text {
                    text: I18n.tr("Etwas Besonderes vor, z. B. neben Windows installieren? → Fedora-Installer öffnen")
                    color: Theme.accent; font.pixelSize: 12
                    visible: !installer.demo
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: installer.openExpert() }
                }
            }

            // ---- 1) Festplatte -------------------------------------------------------------
            Column {
                visible: win.step === 1
                width: parent.width
                spacing: 8
                Text { text: I18n.tr("Wohin soll Gibeon OS?"); color: Theme.text; font.pixelSize: 24; font.bold: true }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Die gewählte Festplatte wird komplett für Gibeon OS genutzt – alles, was bisher darauf ist, wird gelöscht.")
                    color: Theme.textMuted; font.pixelSize: 13
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: I18n.tr("Platzbedarf: Gibeon OS selbst braucht mindestens 40 GB. Mit allen KI-Werkzeugen (Qwen 4, 3D Studio, KI-Bildgenerator, Musikstudio, Stimmen) belegt es ca. 125 GB, mit TRELLIS.2 ca. 155 GB – dafür mindestens 250 GB einplanen. Spiele kommen noch dazu.")
                    color: Theme.textMuted; font.pixelSize: 12
                }
                Item { width: 1; height: 8 }
                Repeater {
                    model: installer.disks
                    delegate: Rectangle {
                        width: content.width
                        height: 68
                        radius: 14
                        readonly property bool chosen: win.disk === modelData.path
                        color: chosen ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.14)
                                      : (dm.containsMouse && modelData.eligible ? Theme.hover : Theme.raised)
                        border.width: chosen ? 2 : 1
                        border.color: chosen ? Theme.accent : Theme.hairline
                        opacity: modelData.eligible ? 1 : 0.5
                        Row {
                            x: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 14
                            SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: modelData.removable ? "usb" : "drive"; size: 26 }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 3
                                Text { text: modelData.model + " · " + modelData.sizeText; color: Theme.text; font.pixelSize: 14; font.bold: true }
                                Text {
                                    text: modelData.eligible ? (I18n.tr(modelData.kind) + I18n.tr(" · bisher: ") + I18n.tr(modelData.previous)) : I18n.tr(modelData.reason).replace("%1", modelData.reasonArg || "")
                                    color: modelData.eligible ? Theme.textMuted : Theme.flame; font.pixelSize: 12
                                }
                            }
                        }
                        Rectangle {
                            visible: parent.chosen
                            anchors.right: parent.right; anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            width: 24; height: 24; radius: 12; color: Theme.accent
                            Text { anchors.centerIn: parent; text: "✓"; color: Theme.accentText; font.bold: true; font.pixelSize: 13 }
                        }
                        MouseArea {
                            id: dm
                            anchors.fill: parent
                            hoverEnabled: true
                            enabled: modelData.eligible
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { win.disk = modelData.path; win.understood = false }
                        }
                    }
                }
                Text {
                    visible: installer.disks.length === 0
                    text: I18n.tr("Keine Festplatte gefunden.")
                    color: Theme.flame; font.pixelSize: 13
                }
                Text {
                    text: I18n.tr("↻ Liste aktualisieren")
                    color: Theme.accent; font.pixelSize: 12
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: installer.refreshDisks() }
                }
            }

            // ---- 2) Benutzer ------------------------------------------------------------------
            Column {
                visible: win.step === 2
                width: parent.width
                spacing: 10
                Text { text: I18n.tr("Dein Benutzerkonto"); color: Theme.text; font.pixelSize: 24; font.bold: true }
                Text { text: I18n.tr("Damit meldest du dich später an. Das Konto bekommt Administratorrechte."); color: Theme.textMuted; font.pixelSize: 13 }
                Item { width: 1; height: 6 }

                Row {
                    width: parent.width; spacing: 16
                    Field {
                        width: (parent.width - 16) / 2
                        label: I18n.tr("Dein Name"); placeholder: I18n.tr("Markus Beispiel")
                        text: win.fullName
                        onEdited: function(v) { win.fullName = v; if (!win.userEdited) win.userName = installer.suggestUser(v) }
                    }
                    Field {
                        width: (parent.width - 16) / 2
                        label: I18n.tr("Benutzername"); placeholder: "markus"
                        text: win.userName
                        onEdited: function(v) { win.userName = v; win.userEdited = true }
                    }
                }
                Row {
                    width: parent.width; spacing: 16
                    Field {
                        width: (parent.width - 16) / 2
                        label: I18n.tr("Passwort"); echo: TextInput.Password
                        text: win.password
                        onEdited: function(v) { win.password = v }
                    }
                    Field {
                        width: (parent.width - 16) / 2
                        label: I18n.tr("Passwort wiederholen"); echo: TextInput.Password
                        text: win.password2
                        onEdited: function(v) { win.password2 = v }
                    }
                }
                Row {
                    spacing: 6
                    readonly property int s: installer.strength(win.password)
                    Repeater {
                        model: 3
                        delegate: Rectangle {
                            width: 60; height: 6; radius: 3
                            anchors.verticalCenter: parent.verticalCenter
                            color: index < parent.s ? (parent.s === 1 ? Theme.flame : (parent.s === 2 ? "#e6d27a" : Theme.ok)) : Theme.track
                        }
                    }
                    Text {
                        text: win.password.length === 0 ? "" : (win.password !== win.password2 && win.password2.length > 0
                              ? I18n.tr("Passwörter stimmen nicht überein") : ["", I18n.tr("schwach"), I18n.tr("mittel"), I18n.tr("gut")][parent.s])
                        color: win.password !== win.password2 && win.password2.length > 0 ? Theme.flame : Theme.textMuted
                        font.pixelSize: 12
                    }
                }
                Field {
                    width: (parent.width - 16) / 2
                    label: I18n.tr("Name des Computers")
                    text: win.hostName
                    onEdited: function(v) { win.hostName = v }
                }
            }

            // ---- 3) Überblick --------------------------------------------------------------
            Column {
                visible: win.step === 3
                width: parent.width
                spacing: 10
                Text { text: I18n.tr("Alles bereit"); color: Theme.text; font.pixelSize: 24; font.bold: true }
                Text { text: I18n.tr("Bitte prüfe deine Auswahl. Erst mit „Jetzt installieren“ geht es los."); color: Theme.textMuted; font.pixelSize: 13 }
                Item { width: 1; height: 4 }
                Rectangle {
                    width: parent.width; height: sumCol.implicitHeight + 24; radius: 14
                    color: Theme.raised; border.color: Theme.hairline
                    Column {
                        id: sumCol
                        x: 18; y: 12; width: parent.width - 36
                        spacing: 0
                        Repeater {
                            model: [
                                [I18n.tr("Sprache"), win.langInfo.name],
                                [I18n.tr("Festplatte"), win.chosenDisk ? win.chosenDisk.model + " · " + win.chosenDisk.sizeText + " (" + win.chosenDisk.path + ")" : "–"],
                                [I18n.tr("Benutzer"), win.fullName + " (" + win.userName + ")"],
                                [I18n.tr("Computer"), win.hostName],
                                [I18n.tr("Tastatur"), I18n.tr(win.keyboard)],
                                [I18n.tr("Zeitzone"), win.langInfo.zone],
                                [I18n.tr("Grafik"), installer.variant === "nvidia" ? I18n.tr("NVIDIA-Treiber enthalten") : "AMD/Intel"]
                            ]
                            delegate: Item {
                                width: sumCol.width; height: 36
                                Text { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Theme.textMuted; font.pixelSize: 13 }
                                Text { x: 130; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; color: Theme.text; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight; width: parent.width - 130 }
                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.hairline; visible: index < 6 }
                            }
                        }
                    }
                }
                // Empfehlung: KI gleich mit einrichten – dann geht „Gibeon“ (Rechtsklick auf Start) sofort
                Rectangle {
                    width: parent.width; height: kiRow.implicitHeight + 24; radius: 14
                    color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.10)
                    border.color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.45)
                    Row {
                        id: kiRow
                        x: 16; y: 12; width: parent.width - 32; spacing: 14
                        CSwitch {
                            anchors.verticalCenter: parent.verticalCenter
                            checked: win.kiMitladen
                            label: I18n.tr("KI gleich mit einrichten")
                            onToggled: function(v) { win.kiMitladen = v }
                        }
                        Column {
                            width: parent.width - 60
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 3
                            Text {
                                width: parent.width; wrapMode: Text.WordWrap
                                text: I18n.tr("KI gleich mit einrichten (empfohlen)")
                                color: Theme.text; font.pixelSize: 13; font.bold: true
                            }
                            Text {
                                width: parent.width; wrapMode: Text.WordWrap
                                text: I18n.tr("Qwen 4, Spracherkennung und Frauenstimme für den Sprachassistenten „Gibeon“ – dann kannst du ihn direkt nach dem ersten Start nutzen (Rechtsklick auf Start). Lädt im Hintergrund rund 34 GB aus dem Internet; den PC kannst du dabei normal benutzen.")
                                color: Theme.textMuted; font.pixelSize: 12
                            }
                        }
                    }
                }
                Rectangle {
                    width: parent.width; height: warnRow.implicitHeight + 24; radius: 14
                    color: Qt.rgba(229 / 255, 72 / 255, 77 / 255, 0.12)
                    border.color: Qt.rgba(229 / 255, 72 / 255, 77 / 255, 0.5)
                    Row {
                        id: warnRow
                        x: 16; y: 12; width: parent.width - 32; spacing: 14
                        CSwitch {
                            anchors.verticalCenter: parent.verticalCenter
                            checked: win.understood
                            label: I18n.tr("Daten werden gelöscht")
                            onToggled: function(v) { win.understood = v }
                        }
                        Text {
                            width: parent.width - 60
                            anchors.verticalCenter: parent.verticalCenter
                            wrapMode: Text.WordWrap
                            text: I18n.tr("Mir ist klar, dass alles auf ") + (win.chosenDisk ? win.chosenDisk.model + " (" + win.chosenDisk.sizeText + I18n.tr(", bisher: ") + I18n.tr(win.chosenDisk.previous) + ")" : I18n.tr("der Festplatte")) + I18n.tr(" gelöscht wird.")
                            color: Theme.text; font.pixelSize: 13
                        }
                    }
                }
            }

            // ---- 4) Installieren / Fertig ---------------------------------------------------
            Column {
                visible: win.step === 4
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width
                spacing: 16
                Rectangle {
                    width: 72; height: 72; radius: 22
                    color: installer.error.length > 0 ? "#e5484d" : (installer.done ? Theme.ok : "#ffffff")
                    border.color: installer.done || installer.error.length > 0 ? "transparent" : Theme.hairline
                    Image { anchors.centerIn: parent; source: logoUrl; width: 44; height: 44; sourceSize: Qt.size(88, 88); smooth: true; visible: !installer.done && installer.error.length === 0 }
                    Text { anchors.centerIn: parent; visible: installer.done || installer.error.length > 0; text: installer.done ? "✓" : "!"; color: Theme.accentText; font.pixelSize: 34; font.bold: true }
                }
                Text {
                    text: installer.error.length > 0 ? I18n.tr("Das hat leider nicht geklappt")
                          : (installer.done ? I18n.tr("Gibeon OS ist installiert!") : I18n.tr("Gibeon OS wird installiert …"))
                    color: Theme.text; font.pixelSize: 26; font.bold: true
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: installer.error.length > 0 ? I18n.tr(installer.error)
                          : (installer.done ? I18n.tr("Zieh den USB-Stick ab und starte neu. Danach meldest du dich als „%1“ an.").arg(win.userName)
                                            : I18n.tr(installer.stage) + I18n.tr(" – du kannst nebenbei weiter ausprobieren."))
                    color: installer.error.length > 0 ? Theme.flame : Theme.textMuted; font.pixelSize: 14
                }
                Item {
                    visible: !installer.done && installer.error.length === 0
                    width: parent.width; height: 26
                    Rectangle {
                        width: parent.width; height: 10; radius: 5; color: Theme.track
                        anchors.verticalCenter: parent.verticalCenter
                        Rectangle {
                            width: Math.max(10, parent.width * installer.percent / 100)
                            height: parent.height; radius: 5; color: Theme.accent
                            Behavior on width { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Text {
                    visible: !installer.done && installer.error.length === 0
                    text: installer.percent + " %"
                    color: Theme.text; font.pixelSize: 13; font.bold: true
                }
                Rectangle {
                    visible: win.logOpen
                    width: parent.width; height: 140; radius: 12
                    color: Theme.ground; border.color: Theme.hairline
                    Flickable {
                        id: logView
                        anchors.fill: parent; anchors.margins: 10
                        contentHeight: logText.implicitHeight
                        clip: true
                        onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
                        Text { id: logText; width: parent.width; text: installer.log; color: Theme.textMuted; font.family: "monospace"; font.pixelSize: 11; wrapMode: Text.WrapAnywhere }
                    }
                }
                Row {
                    spacing: 10
                    CSwitch { checked: win.logOpen; label: I18n.tr("Details"); onToggled: function(v) { win.logOpen = v } }
                    Text { text: I18n.tr("Details anzeigen"); color: Theme.textMuted; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                }
            }
        }

        // ---- Fußleiste ---------------------------------------------------------------------
        Item {
            id: footer
            anchors.left: side.right
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 76
            Rectangle { width: parent.width; height: 1; color: Theme.hairline }
            Text {
                visible: win.hint.length > 0
                anchors.left: parent.left; anchors.leftMargin: 36
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 360; wrapMode: Text.WordWrap
                text: win.hint; color: Theme.flame; font.pixelSize: 12
            }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 36
                anchors.verticalCenter: parent.verticalCenter
                spacing: 10
                CButton {
                    visible: win.step === 0
                    text: I18n.tr("Erst ausprobieren")
                    onClicked: installer.quit()
                }
                CButton {
                    visible: win.step > 0 && win.step < 4
                    text: I18n.tr("Zurück")
                    onClicked: win.back()
                }
                CButton {
                    visible: win.step < 4
                    primary: win.step !== 3
                    danger: win.step === 3
                    enabled: win.canGoOn()
                    text: win.step === 3 ? I18n.tr("Jetzt installieren") : I18n.tr("Weiter")
                    onClicked: win.next()
                }
                CButton {
                    visible: win.step === 4 && installer.error.length > 0 && !installer.busy
                    text: I18n.tr("Zurück zur Auswahl")
                    onClicked: win.step = 3
                }
                CButton {
                    visible: win.step === 4 && installer.done
                    primary: true
                    text: I18n.tr("Jetzt neu starten")
                    onClicked: installer.reboot()
                }
            }
        }
    }
}
