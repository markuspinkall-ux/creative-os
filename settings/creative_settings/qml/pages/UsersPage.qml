import QtQuick
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root

    // Eingabefeld im Gibeon-Stil
    component Field: Rectangle {
        id: field
        property alias text: input.text
        property alias input: input
        property string placeholder
        property bool password: false
        property bool bad: false
        width: 320; height: 38; radius: 10
        color: Theme.ground
        border.color: bad ? "#ff8a8e" : (input.activeFocus ? Theme.accent : Theme.hairline)
        TextInput {
            id: input
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            verticalAlignment: TextInput.AlignVCenter
            echoMode: field.password ? TextInput.Password : TextInput.Normal
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font.family: Theme.fontFamily
            font.pixelSize: 14
            clip: true
        }
        Text {
            visible: input.text.length === 0
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            text: field.placeholder
            color: Theme.textMuted
            font.family: Theme.fontFamily
            font.pixelSize: 14
        }
    }

    component FieldLabel: Text {
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 12
    }

    // Schalter mit sichtbarer Frage links und Erklärung darunter
    component SwitchRow: Item {
        id: srow
        property alias checked: sw.checked
        property string text
        property string hint
        property bool enabledRow: true
        signal toggled(bool value)
        width: parent ? parent.width : 400
        height: Math.max(sw.height, col.implicitHeight) + 4
        opacity: enabledRow ? 1 : 0.45
        Column {
            id: col
            anchors.left: parent.left
            anchors.right: sw.left
            anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Text {
                width: parent.width
                text: srow.text
                wrapMode: Text.WordWrap
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 14
            }
            Text {
                visible: srow.hint.length > 0
                width: parent.width
                text: srow.hint
                wrapMode: Text.WordWrap
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
        }
        CSwitch {
            id: sw
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            label: srow.text
            enabled: srow.enabledRow
            onToggled: value => { if (srow.enabledRow) srow.toggled(value) }
        }
    }

    component Badge: Rectangle {
        property string text
        property color tint: Theme.accent
        height: 22; radius: 11
        width: badgeText.implicitWidth + 18
        color: Qt.rgba(tint.r, tint.g, tint.b, 0.16)
        Text {
            id: badgeText
            anchors.centerIn: parent
            text: parent.text
            color: Theme.text
            font.family: Theme.fontFamily
            font.pixelSize: 11
            font.bold: true
        }
    }

    Connections {
        target: users
        function onDone(ok, text) {
            if (ok) { addPopup.close(); passwordPopup.close(); deletePopup.close() }
            status.warning = !ok
            status.text = text
        }
    }

    PageHeader {
        title: I18n.tr("Benutzerkonten")
        subtitle: I18n.tr("Wer diesen PC benutzt – jedes Konto hat eigene Dateien, Einstellungen und ein eigenes Passwort")
        CButton { text: I18n.tr("Konto hinzufügen"); primary: true; enabled: !users.busy; onClicked: addPopup.openFresh() }
    }

    Message { id: status; text: "" }

    Card {
        title: I18n.tr("Konten auf diesem PC")
        subtitle: I18n.tr("Änderungen brauchen das Passwort eines Administrators")
        Repeater {
            model: users.accounts
            // Zwei Zeilen: oben Bild, Name, Kennzeichen und Ordner; darunter die Knöpfe. Kennzeichen und
            // Knöpfe brechen bei schmalem Fenster um, statt übereinander zu liegen.
            delegate: Item {
                id: konto
                required property var modelData
                required property int index
                width: parent ? parent.width : 600
                height: inhalt.implicitHeight + 28
                Rectangle {
                    visible: konto.index > 0
                    width: parent.width; height: 1
                    color: Theme.hairline
                }
                Avatar {
                    id: face
                    y: 16
                    size: 46
                    source: konto.modelData.picture
                    initials: konto.modelData.initials
                }
                Column {
                    id: inhalt
                    x: 62
                    y: 14
                    width: parent.width - 62
                    spacing: 6
                    Flow {
                        width: parent.width
                        spacing: 8
                        Text {
                            height: 24
                            verticalAlignment: Text.AlignVCenter
                            text: konto.modelData.name
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.bold: true
                        }
                        Badge { visible: konto.modelData.me; text: I18n.tr("Du"); y: 2 }
                        Badge { visible: konto.modelData.admin; text: I18n.tr("Administrator"); tint: "#ffb07a"; y: 2 }
                        Badge { visible: konto.modelData.active && !konto.modelData.me; text: I18n.tr("angemeldet"); tint: "#6fdcc0"; y: 2 }
                        Badge { visible: konto.modelData.nopassword; text: I18n.tr("ohne Passwort"); tint: "#c3a6ff"; y: 2 }
                        Badge { visible: konto.modelData.gesicht; text: I18n.tr("Gesichtsschlüssel"); tint: "#8fb3ff"; y: 2 }
                        Badge { visible: !!konto.modelData.kind; text: I18n.tr("Kinderkonto"); tint: "#ffd166"; y: 2 }
                    }
                    Text {
                        width: parent.width
                        elide: Text.ElideMiddle
                        text: konto.modelData.login + "  ·  " + konto.modelData.home
                        color: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                    }
                    Item { width: 1; height: 2 }
                    Flow {
                        id: actions
                        width: parent.width
                        spacing: 8
                        CButton {
                            text: konto.modelData.nopassword ? I18n.tr("Passwort vergeben") : I18n.tr("Passwort ändern")
                            enabled: !users.busy
                            onClicked: passwordPopup.openFor(konto.modelData)
                        }
                        CButton {
                            text: I18n.tr("Gesichtsschlüssel")
                            enabled: !users.busy && !konto.modelData.nopassword
                            onClicked: facePopup.openFor(konto.modelData.login)
                        }
                        CButton {
                            text: konto.modelData.admin ? I18n.tr("Zum Standardkonto") : I18n.tr("Zum Administrator")
                            enabled: !users.busy && !(konto.modelData.admin && (konto.modelData.me || users.adminCount <= 1)) && !(konto.modelData.nopassword && !konto.modelData.admin) && !konto.modelData.kind
                            onClicked: users.setAdmin(konto.modelData.login, !konto.modelData.admin)
                        }
                        CButton {
                            text: I18n.tr("Löschen")
                            danger: true
                            enabled: !users.busy && !konto.modelData.me
                            onClicked: deletePopup.openFor(konto.modelData)
                        }
                    }
                }
            }
        }
    }

    // Kinderkonten: nach der Anmeldung nur der Kinder-Launcher, der Rest ist gesperrt
    Card {
        id: kidCard
        readonly property var candidates: users.accounts.filter(a => !a.admin && !a.me)
        title: I18n.tr("Kinderkonten")
        subtitle: I18n.tr("Nach der Anmeldung öffnet sich nur der Kinder-Launcher – Desktop, Startmenü und Einstellungen bleiben gesperrt")
        Row {
            id: kidRow
            width: parent.width
            spacing: 14
            bottomPadding: 14
            Repeater {
                model: [
                    { icon: "youtube", t: I18n.tr("YouTube Kids") },
                    { icon: "games", t: I18n.tr("Steam-Spiele") },
                    { icon: "power", t: I18n.tr("Ausschalten") }
                ]
                delegate: Rectangle {
                    required property var modelData
                    width: (kidRow.width - 28) / 3
                    height: 52
                    radius: 12
                    color: Theme.tint(0.05)
                    border.color: Theme.hairline
                    Row {
                        anchors.centerIn: parent
                        spacing: 10
                        SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 20 }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: modelData.t; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 14; font.bold: true }
                    }
                }
            }
        }
        Text {
            visible: kidCard.candidates.length === 0
            width: parent.width
            bottomPadding: 8
            text: I18n.tr("Lege zuerst ein Standardkonto für dein Kind an – Administratoren können keine Kinderkonten sein.")
            color: Theme.textMuted; wrapMode: Text.WordWrap; font.family: Theme.fontFamily; font.pixelSize: 13
        }
        Repeater {
            model: kidCard.candidates
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.name
                hint: modelData.kind ? (modelData.zeitLimit > 0
                                        ? I18n.tr("Kinderkonto – heute %1 von %2 Minuten genutzt").arg(modelData.zeitHeute).arg(modelData.zeitLimit)
                                        : I18n.tr("Kinderkonto – sieht nach der Anmeldung nur den Kinder-Launcher"))
                                     : I18n.tr("Normales Standardkonto")
                last: index === kidCard.candidates.length - 1
                Row {
                    spacing: 14
                    // Bildschirmzeit pro Tag (nur bei Kinderkonten)
                    CCombo {
                        id: zeitWahl
                        visible: modelData.kind
                        anchors.verticalCenter: parent.verticalCenter
                        enabled: !users.busy
                        readonly property var werte: [0, 30, 60, 90, 120, 180]
                        model: [I18n.tr("Unbegrenzt"), I18n.tr("30 Minuten am Tag"), I18n.tr("1 Stunde am Tag"),
                                I18n.tr("1,5 Stunden am Tag"), I18n.tr("2 Stunden am Tag"), I18n.tr("3 Stunden am Tag")]
                        value: model[Math.max(0, werte.indexOf(modelData.zeitLimit || 0))]
                        label: I18n.tr("Bildschirmzeit für ") + modelData.name
                        onActivated: (t) => users.setScreenTime(modelData.login, werte[model.indexOf(t)])
                    }
                    CSwitch {
                        anchors.verticalCenter: parent.verticalCenter
                        checked: modelData.kind
                        enabled: !users.busy
                        label: I18n.tr("Kinderkonto")
                        onToggled: (v) => users.setChild(modelData.login, v)
                    }
                }
            }
        }
    }

    Message {
        text: I18n.tr("Administratoren dürfen Programme installieren, Updates einspielen und Konten verwalten. ")
              + I18n.tr("Standardkonten können alles andere – gut für Kinder oder Gäste.")
    }

    // ---- Konto hinzufügen ---------------------------------------------------------------
    Popup {
        id: addPopup
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 460
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        property bool loginTouched: false
        property string loginHint: loginField.text.length ? users.check(loginField.text) : ""
        property bool ready: nameField.text.trim().length > 0 && loginHint === "" && loginField.text.length > 0
                             && (noPw.checked || (pw1.text.length >= 4 && pw1.text === pw2.text))

        function openFresh() {
            nameField.text = ""; loginField.text = ""; pw1.text = ""; pw2.text = ""
            loginTouched = false; adminSwitch.checked = false; noPw.checked = false
            open()
            nameField.input.forceActiveFocus()
        }

        contentItem: Column {
            spacing: 10
            Text {
                text: I18n.tr("Neues Konto")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 19
                font.bold: true
            }
            Item { width: 1; height: 2 }
            FieldLabel { text: I18n.tr("Name") }
            Field {
                id: nameField
                width: parent.width
                placeholder: I18n.tr("z. B. Anna Müller")
                input.onTextEdited: if (!addPopup.loginTouched) loginField.text = users.suggest(nameField.text)
            }
            FieldLabel { text: I18n.tr("Benutzername (zum Anmelden, klein geschrieben)") }
            Field {
                id: loginField
                width: parent.width
                placeholder: "anna"
                bad: addPopup.loginHint !== ""
                input.onTextEdited: addPopup.loginTouched = true
            }
            FieldLabel { visible: addPopup.loginHint !== ""; text: addPopup.loginHint; color: "#ff8a8e" }
            SwitchRow {
                id: noPw
                text: I18n.tr("Kein Passwort?")
                hint: I18n.tr("Anmelden mit einem Klick – gut für Kinder oder einen Familien-PC")
                onToggled: value => { noPw.checked = value; if (value) adminSwitch.checked = false }
            }
            FieldLabel { visible: !noPw.checked; text: I18n.tr("Passwort") }
            Field { id: pw1; visible: !noPw.checked; width: parent.width; password: true; placeholder: I18n.tr("mindestens 4 Zeichen") }
            Field {
                id: pw2
                visible: !noPw.checked
                width: parent.width
                password: true
                placeholder: I18n.tr("Passwort wiederholen")
                bad: pw2.text.length > 0 && pw2.text !== pw1.text
            }
            FieldLabel { visible: !noPw.checked && pw2.text.length > 0 && pw2.text !== pw1.text; text: I18n.tr("Die Passwörter sind verschieden."); color: "#ff8a8e" }
            Item { width: 1; height: 2 }
            SwitchRow {
                id: adminSwitch
                text: I18n.tr("Administrator?")
                hint: noPw.checked ? I18n.tr("Geht nur mit Passwort – Administratoren dürfen alles am PC ändern")
                                   : I18n.tr("Darf Programme installieren, Updates einspielen und Konten verwalten")
                enabledRow: !noPw.checked
                onToggled: value => adminSwitch.checked = value
            }
            Item { width: 1; height: 6 }
            Row {
                anchors.right: parent.right
                spacing: 8
                CButton { text: I18n.tr("Abbrechen"); onClicked: addPopup.close() }
                CButton {
                    text: users.busy ? I18n.tr("Wird angelegt …") : I18n.tr("Konto anlegen")
                    primary: true
                    enabled: addPopup.ready && !users.busy
                    onClicked: users.add(nameField.text, loginField.text, noPw.checked ? "" : pw1.text,
                                         adminSwitch.checked && !noPw.checked)
                }
            }
        }
    }

    // ---- Passwort ändern ------------------------------------------------------------------
    Popup {
        id: passwordPopup
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 420
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        property var account: ({})
        function openFor(a) { account = a; np1.text = ""; np2.text = ""; open(); np1.input.forceActiveFocus() }
        contentItem: Column {
            spacing: 10
            Text {
                text: I18n.tr("Neues Passwort für ") + (passwordPopup.account.name || "")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 18
                font.bold: true
            }
            Field { id: np1; width: parent.width; password: true; placeholder: I18n.tr("Neues Passwort (mindestens 4 Zeichen)") }
            Field { id: np2; width: parent.width; password: true; placeholder: I18n.tr("Wiederholen"); bad: np2.text.length > 0 && np2.text !== np1.text }
            Item { width: 1; height: 6 }
            Text {
                visible: passwordPopup.account.admin === true
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Administratoren brauchen immer ein Passwort.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            Row {
                anchors.right: parent.right
                spacing: 8
                CButton {
                    visible: !passwordPopup.account.admin && !passwordPopup.account.nopassword
                    text: I18n.tr("Ohne Passwort")
                    enabled: !users.busy
                    onClicked: users.setPassword(passwordPopup.account.login, "")
                }
                CButton { text: I18n.tr("Abbrechen"); onClicked: passwordPopup.close() }
                CButton {
                    text: I18n.tr("Passwort ändern")
                    primary: true
                    enabled: np1.text.length >= 4 && np1.text === np2.text && !users.busy
                    onClicked: users.setPassword(passwordPopup.account.login, np1.text)
                }
            }
        }
    }

    // ---- Gesichtsschlüssel ----------------------------------------------------------------
    Popup {
        id: facePopup
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 480
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        property string login: ""
        // immer frisch aus der Liste (nach jeder Änderung neu geladen)
        readonly property var account: {
            const list = users.accounts
            for (let i = 0; i < list.length; i++)
                if (list[i].login === login) return list[i]
            return ({})
        }
        function openFor(l) { login = l; status.text = ""; open() }
        contentItem: Column {
            spacing: 12
            Text {
                text: I18n.tr("Gesichtsschlüssel für ") + (facePopup.account.name || "")
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 18
                font.bold: true
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Am Anmelde- und Sperrbildschirm das Passwortfeld leer lassen, Enter drücken und in die Kamera schauen. Klappt es nicht, einfach das Passwort eingeben.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
            SwitchRow {
                text: I18n.tr("Mit dem Gesicht entsperren")
                hint: facePopup.account.gesichtBilder > 0
                      ? I18n.tr("%1 Referenzbilder gespeichert").arg(facePopup.account.gesichtBilder)
                      : I18n.tr("Noch keine Referenzbilder – erst Bilder hinzufügen")
                checked: facePopup.account.gesicht === true
                enabledRow: !users.busy && facePopup.account.gesichtBilder > 0
                onToggled: value => users.setFace(facePopup.login, value)
            }
            Flow {
                width: parent.width
                spacing: 8
                CButton {
                    text: I18n.tr("Foto hinzufügen …")
                    primary: !(facePopup.account.gesichtBilder > 0)
                    enabled: !users.busy
                    onClicked: faceDialog.open()
                }
                CButton {
                    text: users.busy ? I18n.tr("Schau in die Kamera …") : I18n.tr("Mit der Kamera aufnehmen")
                    enabled: !users.busy
                    onClicked: users.captureFace(facePopup.login)
                }
                CButton {
                    text: I18n.tr("Alle löschen")
                    danger: true
                    visible: facePopup.account.gesichtBilder > 0
                    enabled: !users.busy
                    onClicked: users.clearFaces(facePopup.login)
                }
            }
            Text {   // Ergebnis der letzten Aktion (z. B. „3 Bilder gelernt.“)
                visible: users.message.length > 0 && !users.busy
                width: parent.width
                wrapMode: Text.WordWrap
                text: users.message
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Gespeichert werden nur Gesichtsmerkmale, keine Fotos. Mehrere Bilder (mit und ohne Brille, verschiedenes Licht) machen die Erkennung zuverlässiger. Hinweis: Eine normale Webcam lässt sich mit einem Foto überlisten – für Zuhause bequem, aber nicht so sicher wie ein Passwort.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
            Row {
                anchors.right: parent.right
                CButton { text: I18n.tr("Fertig"); onClicked: facePopup.close() }
            }
        }
    }
    ImagePicker {
        id: faceDialog
        title: I18n.tr("Foto mit deinem Gesicht wählen")
        acceptText: I18n.tr("Als Referenzbild nehmen")
        onAccepted: (url) => users.addFace(facePopup.login, url.toString())
    }

    // ---- Löschen ----------------------------------------------------------------------------
    Popup {
        id: deletePopup
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 460
        modal: true
        focus: true
        padding: 24
        Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }
        background: Rectangle { radius: 18; color: Theme.raised; border.color: Theme.hairline }
        property var account: ({})
        function openFor(a) { account = a; keepSwitch.checked = true; open() }
        contentItem: Column {
            spacing: 12
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Konto „%1“ löschen?").arg((deletePopup.account.name || ""))
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: 18
                font.bold: true
            }
            Text {
                width: parent.width
                wrapMode: Text.WordWrap
                text: deletePopup.account.active
                      ? I18n.tr("Das Konto ist gerade angemeldet. Bitte dort zuerst abmelden.")
                      : I18n.tr("Das Konto kann sich danach nicht mehr anmelden.")
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
            SwitchRow {
                id: keepSwitch
                text: I18n.tr("Persönliche Dateien behalten?")
                hint: I18n.tr("Sie kommen in /var/home/geloeschte-konten")
                onToggled: value => keepSwitch.checked = value
            }
            Text {
                visible: !keepSwitch.checked
                width: parent.width
                wrapMode: Text.WordWrap
                text: I18n.tr("Alle Dateien von ") + (deletePopup.account.login || "") + I18n.tr(" werden endgültig gelöscht.")
                color: "#ff8a8e"
                font.family: Theme.fontFamily
                font.pixelSize: 13
            }
            Item { width: 1; height: 4 }
            Row {
                anchors.right: parent.right
                spacing: 8
                CButton { text: I18n.tr("Abbrechen"); onClicked: deletePopup.close() }
                CButton {
                    text: I18n.tr("Konto löschen")
                    danger: true
                    enabled: !users.busy && !deletePopup.account.active
                    onClicked: users.remove(deletePopup.account.login, keepSwitch.checked)
                }
            }
        }
    }
}
