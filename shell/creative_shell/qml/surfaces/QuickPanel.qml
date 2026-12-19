import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Window
import QtQuick.Controls.Basic
import Creative

// Schnellzugriff aus dem Tray – je nach angeklicktem Symbol nur ein Teil:
// Lautstärke, Drucker, Kalender (Uhr) oder Netzwerk (WLAN, VPN, Helligkeit, Nicht sperren).
Item {
    id: root
    // Lage der Fläche: oben unter der Leiste (links/rechts) oder unten über der Taskleiste
    readonly property string place: Window.window ? Window.window.placement : ""
    readonly property bool atTop: place === "topleft" || place === "topright"

    property string screenName
    // Welcher Teil gezeigt wird: Klick auf Lautstärke, Drucker, Uhr (Kalender) – sonst Netzwerk & Co.
    readonly property string sec: ["volume", "printer", "calendar", "konto"].indexOf(shell.panelFocus) >= 0 ? shell.panelFocus : "network"
    property var avatarChoices: []
    property string avatarError: ""

    onSecChanged: if (root.visible) root.opened()

    function opened() {
        passwordBox.visible = false
        password.text = ""
        audioOutput.refresh()
        network.rescan()
        brightness.refresh()
        printers.refresh()
        calendar.reset()
        if (root.sec === "konto") { root.avatarChoices = session.avatarChoices(); root.avatarError = "" }
        flick.contentY = 0
        root.forceActiveFocus()
    }

    focus: true
    Keys.onEscapePressed: shell.closePopups()

    component SectionTitle: Text {
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 14
        font.bold: true
    }
    component BodyText: Text {
        color: Theme.text
        font.family: Theme.fontFamily
        font.pixelSize: 12
        wrapMode: Text.WordWrap
    }

    // Klick in den freien Bereich über dem Schnellzugriff schließt ihn
    MouseArea {
        anchors.fill: parent
        onClicked: shell.closePopups()
    }

    Rectangle {
        id: panel
        anchors.left: root.place === "topleft" ? parent.left : undefined
        anchors.leftMargin: 10
        anchors.right: root.place === "topleft" ? undefined : parent.right
        anchors.rightMargin: root.place === "topright" ? 10 : 24
        anchors.top: root.atTop ? parent.top : undefined
        anchors.topMargin: 6
        anchors.bottom: root.atTop ? undefined : parent.bottom
        anchors.bottomMargin: 10
        // So hoch wie der Inhalt – nur bei kleinen Bildschirmen scrollbar
        height: Math.min(parent.height - 10, content.implicitHeight + 36)
        width: 360
        radius: Theme.radiusMenu
        color: Theme.surface
        border.color: Theme.hairline
        border.width: 1

        MouseArea { anchors.fill: parent }   // Klicks auf das Panel nicht durchreichen

        Flickable {
            id: flick
            anchors.fill: parent
            anchors.margins: 18
            contentHeight: content.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {
                policy: flick.contentHeight > flick.height + 2 ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
                contentItem: Rectangle { implicitWidth: 4; radius: 2; color: Theme.tint(0.2) }
            }

            Column {
                id: content
                width: flick.width
                spacing: 12

                Column {
                    width: parent.width
                    spacing: 12
                    visible: root.sec === "volume"
                    SectionTitle { text: I18n.tr("Systemlautstärke") }
                    Item {
                        width: parent.width
                        height: 32
                        visible: audioOutput.available

                        IconButton {
                            id: muteOutput
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: 30; height: 30; iconSize: 17
                            icon: audioOutput.muted || audioOutput.value === 0 ? "volume-off" : "volume"
                            label: audioOutput.muted ? I18n.tr("Ton einschalten") : I18n.tr("Ton stummschalten")
                            onClicked: audioOutput.toggleMute()
                        }
                        CSlider {
                            anchors.left: muteOutput.right
                            anchors.right: volumeText.left
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            value: audioOutput.value
                            Accessible.name: I18n.tr("Systemlautstärke")
                            onMoved: audioOutput.setVolume(Math.round(value))
                        }
                        BodyText {
                            id: volumeText
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            text: audioOutput.value + " %"
                        }
                    }
                    BodyText {
                        visible: !audioOutput.available
                        text: I18n.tr("Kein Audioausgang verfügbar.")
                    }
                }
                Column {
                    width: parent.width
                    spacing: 12
                    visible: root.sec === "network"
                    // ---------- WLAN ----------
                    Item {
                        width: parent.width
                        height: 24
                        SectionTitle { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("WLAN") }
                        CSwitch {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            label: I18n.tr("WLAN")
                            checked: network.wifiEnabled
                            onToggled: (value) => network.setWifiEnabled(value)
                        }
                    }

                    BodyText {
                        width: parent.width
                        text: !network.available ? I18n.tr("NetworkManager ist nicht verfügbar")
                            : network.connected ? I18n.tr("Verbunden mit ") + network.ssid
                            : network.wired ? I18n.tr("Kabelverbindung aktiv")
                            : network.wifiEnabled ? I18n.tr("Nicht verbunden") : I18n.tr("WLAN ist ausgeschaltet")
                    }

                    Column {
                        width: parent.width
                        spacing: 2
                        visible: network.wifiEnabled

                        Repeater {
                            model: network.networks
                            delegate: Rectangle {
                                id: netRow
                                required property var modelData
                                width: parent.width
                                height: 40
                                radius: Theme.radiusRow
                                color: modelData.inUse ? Qt.rgba(143 / 255, 179 / 255, 255 / 255, 0.12)
                                       : (netMouse.containsMouse ? Theme.hover : "transparent")

                                SvgIcon {
                                    id: netIcon
                                    x: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    name: "wifi"
                                    size: 16
                                    opacity: netRow.modelData.strength > 60 ? 1 : (netRow.modelData.strength > 30 ? 0.75 : 0.5)
                                }
                                Text {
                                    anchors.left: netIcon.right
                                    anchors.leftMargin: 12
                                    anchors.right: badges.left
                                    anchors.rightMargin: 8
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: netRow.modelData.ssid
                                    elide: Text.ElideRight
                                    color: Theme.text
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    font.bold: netRow.modelData.inUse
                                }
                                Row {
                                    id: badges
                                    anchors.right: parent.right
                                    anchors.rightMargin: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 8
                                    SvgIcon { name: "secure"; size: 14; visible: netRow.modelData.secured }
                                    SvgIcon { name: "check"; size: 14; visible: netRow.modelData.inUse }
                                }
                                MouseArea {
                                    id: netMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    enabled: !netRow.modelData.inUse && !network.busy
                                    onClicked: {
                                        if (netRow.modelData.secured && !netRow.modelData.known) {
                                            passwordBox.ssid = netRow.modelData.ssid
                                            passwordBox.visible = true
                                            password.text = ""
                                            password.forceActiveFocus()
                                        } else {
                                            passwordBox.visible = false
                                            network.connectTo(netRow.modelData.ssid, "")
                                        }
                                    }
                                }
                                Accessible.role: Accessible.Button
                                Accessible.name: I18n.tr("WLAN ") + modelData.ssid + (modelData.inUse ? I18n.tr(", verbunden") : "")
                            }
                        }
                    }

                    Column {
                        id: passwordBox
                        property string ssid
                        visible: false
                        width: parent.width
                        spacing: 8

                        BodyText { width: parent.width; text: I18n.tr("Passwort für „%1“").arg(passwordBox.ssid) }
                        TextField {
                            GibeonT.ContextMenu.menu: CTextMenu {}
                            id: password
                            width: parent.width
                            height: 38
                            echoMode: TextInput.Password
                            color: Theme.text
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            leftPadding: 12
                            background: Rectangle { radius: 10; color: Theme.ground; border.color: Theme.accent; border.width: 1 }
                            Keys.onReturnPressed: connectButton.clicked()
                            Keys.onEnterPressed: connectButton.clicked()
                            Accessible.name: I18n.tr("WLAN-Passwort")
                        }
                        Row {
                            spacing: 8
                            CButton {
                                id: connectButton
                                text: I18n.tr("Verbinden")
                                primary: true
                                enabled: password.text.length >= 8 && !network.busy
                                onClicked: {
                                    if (!enabled)
                                        return
                                    network.connectTo(passwordBox.ssid, password.text)
                                    passwordBox.visible = false
                                    password.text = ""
                                }
                            }
                            CButton {
                                text: I18n.tr("Abbrechen")
                                onClicked: { passwordBox.visible = false; password.text = "" }
                            }
                        }
                    }

                    BodyText {
                        width: parent.width
                        visible: network.message.length > 0
                        text: network.message
                    }

                    Divider { width: parent.width }

                    // ---------- Proton VPN ----------
                    Item {
                        width: parent.width
                        height: 24
                        visible: vpn.available
                        SectionTitle { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Proton VPN") }
                        CSwitch {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            label: I18n.tr("Proton VPN")
                            visible: vpn.servers.length > 0
                            enabled: !vpn.busy
                            checked: vpn.connected
                            onToggled: (value) => vpn.setEnabled(value)
                        }
                    }
                    BodyText {
                        width: parent.width
                        visible: vpn.available
                        text: vpn.message ? vpn.message
                            : vpn.busy ? I18n.tr("Einen Moment …")
                            : vpn.connected ? I18n.tr("Geschützt über ") + vpn.activeCountry + I18n.tr(". Deine Verbindung läuft verschlüsselt über Proton.")
                            : vpn.servers.length > 0 ? I18n.tr("Aus – beim Einschalten: ") + vpn.lastCountry
                            : I18n.tr("Noch kein Server eingerichtet.")
                    }
                    CButton {
                        visible: vpn.available
                        text: vpn.servers.length > 0 ? I18n.tr("Server wählen …") : I18n.tr("VPN einrichten …")
                        onClicked: { shell.closePopups(); vpn.openSettings() }
                    }

                    Divider { width: parent.width }

                    // ---------- Helligkeit ----------
                    SectionTitle { text: I18n.tr("Helligkeit") }

                    Repeater {
                        model: brightness.displays
                        delegate: Column {
                            required property var modelData
                            width: content.width
                            spacing: 2
                            BodyText { width: parent.width; text: parent.modelData.name }
                            Row {
                                width: parent.width
                                spacing: 10
                                SvgIcon { anchors.verticalCenter: parent.verticalCenter; name: "brightness"; size: 14 }
                                CSlider {
                                    width: parent.width - 24
                                    value: modelData.value
                                    onMoved: brightness.setValue(modelData.key, Math.round(value))
                                    Accessible.name: I18n.tr("Helligkeit ") + modelData.name
                                }
                            }
                        }
                    }

                    BodyText {
                        width: parent.width
                        visible: brightness.displays.length === 0
                        text: I18n.tr("Keine regelbaren Bildschirme gefunden. Bei externen Monitoren muss im Monitor-Menü DDC/CI eingeschaltet sein.")
                    }

                    Divider { width: parent.width }

                    // ---------- Nicht sperren (nur diese Sitzung) ----------
                    Item {
                        width: parent.width
                        height: 24
                        visible: session.keepAwakeAvailable
                        SectionTitle { anchors.verticalCenter: parent.verticalCenter; text: I18n.tr("Nicht sperren") }
                        CSwitch {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            label: I18n.tr("Nicht sperren")
                            checked: session.keepAwake
                            onToggled: (value) => session.setKeepAwake(value)
                        }
                    }
                    BodyText {
                        width: parent.width
                        visible: session.keepAwakeAvailable
                        text: session.keepAwake
                              ? I18n.tr("Der PC wechselt nicht von selbst in den Anmeldebildschirm und der Bildschirm bleibt an – bis du dich abmeldest oder es wieder ausschaltest.")
                              : I18n.tr("Nach 10 Minuten ohne Eingabe wird gesperrt. Einschalten, damit das in dieser Sitzung nicht passiert (z. B. bei einem Film oder Download).")
                    }
                }
                Column {
                    width: parent.width
                    spacing: 12
                    visible: root.sec === "printer"
                    // ---------- Drucker ----------
                    SectionTitle { text: I18n.tr("Drucker") }

                    Row {
                        spacing: 12
                        Rectangle {
                            width: 40
                            height: 40
                            radius: 12
                            color: Theme.tint(0.07)
                            SvgIcon {
                                anchors.centerIn: parent
                                name: printers.attention ? "printer-alert" : "printer"
                                size: 20
                            }
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 3
                            Text {
                                text: printers.available ? printers.name : I18n.tr("Drucker")
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: 13
                                font.bold: true
                            }
                            BodyText { text: printers.statusText }
                        }
                    }

                    CButton {
                        text: printers.available ? I18n.tr("Druckereinstellungen") : I18n.tr("Drucker hinzufügen")
                        onClicked: {
                            shell.closePopups()
                            printers.openSettings()
                        }
                    }
                }
                Column {
                    width: parent.width
                    spacing: 12
                    visible: root.sec === "calendar"
                    // ---------- Kalender ----------
                    SectionTitle { text: I18n.tr("Kalender") }
                    CalendarView {
                        id: calendar
                        width: parent.width
                    }
                }
                Column {
                    id: konto
                    width: parent.width
                    spacing: 14
                    visible: root.sec === "konto"
                    readonly property bool previewing: session.avatarPreview.length > 0
                    // ---------- Konto: Profilbild ändern ----------
                    Row {
                        spacing: 14
                        Item {
                            width: 72; height: 72
                            Avatar {
                                anchors.centerIn: parent
                                size: 68
                                source: konto.previewing ? session.avatarPreview : session.avatar
                                initials: session.initials
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: width / 2
                                color: "transparent"
                                border.width: 3
                                border.color: konto.previewing ? Theme.accent : "transparent"
                            }
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 4
                            SectionTitle { text: session.fullName; font.pixelSize: 16 }
                            BodyText {
                                width: 230
                                text: konto.previewing ? I18n.tr("Vorschau – so sieht dein neues Profilbild aus.")
                                      : I18n.tr("Profilbild für Startmenü, Sperr- und Anmeldebildschirm")
                                color: konto.previewing ? Theme.accent : Theme.textMuted
                            }
                        }
                    }
                    Row {
                        visible: konto.previewing
                        spacing: 8
                        CButton {
                            text: I18n.tr("Übernehmen")
                            primary: true
                            onClicked: root.avatarError = session.applyAvatar()
                        }
                        CButton { text: I18n.tr("Verwerfen"); onClicked: { session.discardAvatar(); root.avatarError = "" } }
                    }
                    BodyText {
                        visible: root.avatarError.length > 0
                        width: parent.width
                        text: root.avatarError
                        color: Theme.flame
                    }
                    SectionTitle { text: I18n.tr("Aus deinen Bildern"); visible: root.avatarChoices.length > 0 }
                    Grid {
                        visible: root.avatarChoices.length > 0
                        columns: 4
                        spacing: 10
                        Repeater {
                            model: root.avatarChoices
                            delegate: Item {
                                required property string modelData
                                width: 72; height: 72
                                Image {
                                    anchors.fill: parent
                                    anchors.margins: 2
                                    source: modelData
                                    sourceSize.width: 144
                                    sourceSize.height: 144
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                }
                                // Ecken abrunden (ohne Maske, läuft auch mit Software-Grafik)
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 16
                                    color: "transparent"
                                    border.width: 4
                                    border.color: Theme.surface
                                }
                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: 1
                                    radius: 15
                                    color: "transparent"
                                    border.width: 2
                                    border.color: pick.containsMouse ? Theme.accent : Theme.hairline
                                }
                                MouseArea {
                                    id: pick
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.avatarError = session.previewAvatar(modelData)
                                }
                                Accessible.role: Accessible.Button
                                Accessible.name: I18n.tr("Als Profilbild wählen")
                            }
                        }
                    }
                    BodyText {
                        visible: root.avatarChoices.length === 0
                        width: parent.width
                        text: I18n.tr("Leg Bilder in deinen Ordner „Bilder“ – dann kannst du sie hier mit einem Klick wählen.")
                        color: Theme.textMuted
                    }
                    Row {
                        spacing: 8
                        CButton {
                            text: I18n.tr("Anderes Bild wählen …")
                            onClicked: { shell.closePopups(); session.openAccountSettings() }
                        }
                        CButton {
                            visible: session.avatar.length > 0 && !konto.previewing
                            text: I18n.tr("Bild entfernen")
                            onClicked: session.removeAvatar()
                        }
                    }
                }
            }
        }
    }
}
