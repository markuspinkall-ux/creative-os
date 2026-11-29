import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root
    property bool renaming: false

    PageHeader {
        title: "System"
        subtitle: system.info.os
    }

    Message { text: system.message }

    // ---- Dein Konto: Profilbild mit Vorschau --------------------------------------------
    Card {
        id: accountCard
        title: "Dein Konto"
        subtitle: "Das Profilbild erscheint im Startmenü, auf dem Sperr- und dem Anmeldebildschirm."
        property string error: ""
        readonly property bool previewing: session.avatarPreview.length > 0

        Row {
            width: parent.width
            spacing: 22
            topPadding: 4
            bottomPadding: 10

            Item {
                width: 112
                height: 112
                Avatar {
                    anchors.centerIn: parent
                    size: 104
                    source: accountCard.previewing ? session.avatarPreview : session.avatar
                    initials: session.initials
                }
                // Ring zeigt: das ist erst eine Vorschau
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: "transparent"
                    border.width: 3
                    border.color: accountCard.previewing ? Theme.accent : "transparent"
                }
            }

            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                Text { text: session.fullName; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 18; font.bold: true }
                Text {
                    text: accountCard.previewing ? "Vorschau – so sieht dein neues Profilbild aus."
                          : session.avatar ? "Eigenes Profilbild" : "Kein Bild – es wird dein Kürzel „" + session.initials + "“ gezeigt."
                    color: accountCard.previewing ? Theme.accent : Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
                Item { width: 1; height: 6 }
                Row {
                    spacing: 8
                    visible: !accountCard.previewing
                    CButton { text: session.avatar ? "Bild ändern …" : "Bild wählen …"; primary: !session.avatar; onClicked: avatarDialog.open() }
                    CButton { text: "Bild entfernen"; visible: session.avatar.length > 0; onClicked: session.removeAvatar() }
                }
                Row {
                    spacing: 8
                    visible: accountCard.previewing
                    CButton {
                        text: "Übernehmen"
                        primary: true
                        onClicked: accountCard.error = session.applyAvatar()
                    }
                    CButton { text: "Anderes Bild …"; onClicked: avatarDialog.open() }
                    CButton { text: "Verwerfen"; onClicked: { session.discardAvatar(); accountCard.error = "" } }
                }
                Text {
                    visible: accountCard.error.length > 0
                    text: accountCard.error
                    color: Theme.flame
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                }
            }
        }
    }

    ImagePicker {
        id: avatarDialog
        title: "Profilbild wählen"
        acceptText: "Als Profilbild nehmen"
        onAccepted: (url) => accountCard.error = session.previewAvatar(url.toString())
    }

    Card {
        title: I18n.tr("Sprache")
        subtitle: I18n.tr("Sprache von Gibeon OS für dein Konto. Sie wechselt nach dem nächsten Abmelden und Anmelden.")
        SettingRow {
            label: "Deutsch / English"
            hint: I18n.tr("Noch nicht übersetzte Programme bleiben vorerst auf Deutsch.")
            last: true
            Row {
                spacing: 6
                CButton { text: "Deutsch"; primary: system.language === "de"; onClicked: system.setLanguage("de") }
                CButton { text: "English"; primary: system.language === "en"; onClicked: system.setLanguage("en") }
            }
        }
    }

    Card {
        title: "Gerätename"
        SettingRow {
            label: system.hostName
            hint: "So heißt der PC im Netzwerk"
            last: !root.renaming
            CButton { text: "Umbenennen"; visible: !root.renaming; onClicked: { root.renaming = true; nameField.text = system.hostName; nameField.forceActiveFocus(); nameField.selectAll() } }
        }
        Column {
            visible: root.renaming
            width: parent.width
            spacing: 8
            bottomPadding: 6
            Row {
                spacing: 8
                TextField {
                    GibeonT.ContextMenu.menu: CTextMenu {}
                    id: nameField
                    width: 260
                    height: 36
                    color: Theme.text
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    leftPadding: 12
                    background: Rectangle { radius: 10; color: Theme.ground; border.color: nameField.activeFocus ? Theme.accent : Theme.hairline }
                    onAccepted: saveBtn.clicked()
                }
                CButton {
                    id: saveBtn
                    text: "Speichern"
                    primary: true
                    onClicked: {
                        const err = system.rename(nameField.text)
                        nameError.text = err
                        if (!err) root.renaming = false
                    }
                }
                CButton { text: "Abbrechen"; onClicked: { root.renaming = false; nameError.text = "" } }
            }
            Text { id: nameError; visible: text.length > 0; color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 12 }
        }
    }

    Card {
        title: "Game Launcher"
        subtitle: "Steam-Spiele im Vollbild mit dem Controller starten und installieren – wie Big Picture. Zurück zum Desktop mit der ☰-Taste."
        visible: system.gameLauncherInstalled
        SettingRow {
            label: "Beim Start öffnen"
            hint: "Nach der Anmeldung öffnet sich der Game Launcher auf dem Hauptbildschirm."
            CSwitch {
                checked: system.gameLauncherAutostart
                label: "Game Launcher beim Start öffnen"
                onToggled: (v) => system.setGameLauncherAutostart(v)
            }
        }
        SettingRow {
            label: "Jetzt öffnen"
            last: true
            CButton { text: "Game Launcher öffnen"; onClicked: system.openGameLauncher() }
        }
    }

    Card {
        title: "Gerät"
        SettingRow { label: "Prozessor"; Text { text: system.info.cpu; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: "Arbeitsspeicher"; Text { text: system.info.ram; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow {
            label: "Grafik"
            Text { text: system.info.gpu; width: Math.min(implicitWidth, 520); elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
        }
        SettingRow { label: "Systemlaufwerk"; Text { text: system.info.disk; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: "System"; Text { text: system.info.os; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: "Kernel"; last: true; Text { text: system.info.kernel; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 } }
    }

    Card {
        title: "Benutzerkonten"
        Repeater {
            model: system.accounts
            delegate: SettingRow {
                required property var modelData
                label: modelData.name
                hint: modelData.current ? "Aktuell angemeldet" : "Lokales Konto"
                CButton {
                    text: "Konto löschen"
                    visible: !modelData.current
                    enabled: !system.accountBusy
                    onClicked: {
                        deleteAccountDialog.account = modelData
                        deleteAccountDialog.open()
                    }
                }
            }
        }
    }

    ConfirmDialog {
        id: deleteAccountDialog
        property var account
        danger: true
        title: account ? "Konto „" + account.name + "“ löschen?" : "Konto löschen?"
        text: "Die Person kann sich danach nicht mehr anmelden. Ihr persönlicher Ordner bleibt erhalten. "
              + "Zum Bestätigen fragt das System gleich nach deinem Passwort."
        confirmText: "Konto löschen"
        onConfirmed: if (account) system.deleteAccount(account.uid, account.name)
    }

    // ---- Danke: worauf Gibeon OS aufbaut --------------------------------------------------
    Card {
        title: "Über Gibeon OS"
        subtitle: "Gibeon OS steht auf den Schultern großartiger Open-Source-Projekte. Danke an alle, die daran mitarbeiten!"
        Repeater {
            id: credits
            model: [
                { app: "Unterbau", base: "Fedora Kinoite (Fedora-Projekt)" },
                { app: "Fenster, Anmeldung, Sitzung", base: "KDE Plasma: KWin, SDDM, KDE Frameworks" },
                { app: "Oberflächen der Gibeon-Apps", base: "Qt und PySide (The Qt Company / Qt Project)" },
                { app: "Software", base: "Flatpak und Flathub" },
                { app: "Terminal", base: "Konsole (KDE)" },
                { app: "Entpacken", base: "Ark (KDE)" },
                { app: "Laufwerke", base: "UDisks, exfatprogs, ntfsprogs" },
                { app: "Studio", base: "GStreamer (Aufnehmen, Mischen und Streamen)" },
                { app: "Broadcast", base: "DeepFilterNet (Rauschfilter), Robust Video Matting (Freistellung), v4l2loopback" },
                { app: "Iso", base: "bootc-image-builder, Lorax/mkksiso, Anaconda (Fedora-Installer)" },
                { app: "Automatisches Zurückrollen", base: "greenboot" },
                { app: "Bildschirmfoto-Dienst für Shots", base: "Spectacle (KDE)" },
                { app: "Ton und Bild", base: "PipeWire, FFmpeg, Qt Multimedia" },
                { app: "Licht von Grafikkarte und Mikrofon", base: "OpenRGB, QuadcastRGB (Ors1mer)" },
                { app: "YouTube Music im Player", base: "Offizielle Webseite von YouTube Music, Qt WebEngine (Chromium)" },
                { app: "Mein Server", base: "Caddy und PHP" },
                { app: "Browser", base: "Electron (Chromium)" },
                { app: "Spiele, Chat", base: "Steam, Discord Web (unverändert, Eigentum der jeweiligen Firmen)" }
            ]
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.app
                hint: modelData.base
                last: index === credits.count - 1
            }
        }
    }

    // ---- Quellcode und Lizenzen -------------------------------------------------------------
    Card {
        title: "Quellcode und Lizenzen"
        SettingRow {
            label: "Eigene Programme von Gibeon OS"
            hint: "© 2026 Markus Pinkall – freie Software unter der GPL-3.0. Du darfst sie nutzen, verändern und weitergeben; der Quellcode liegt auf GitHub."
            CButton { text: "Öffnen"; onClicked: system.openUrl("https://github.com/markuspinkall-ux/creative-os") }
        }
        SettingRow {
            label: "Enthaltene Open-Source-Programme"
            hint: "Behalten ihre eigenen Lizenzen (z. B. GPL, LGPL, MIT). Die Lizenztexte liegen unter /usr/share/licenses, die Quellen stellt das Fedora-Projekt bereit."
            last: true
            CButton { text: "Lizenzen ansehen"; onClicked: system.openUrl("file:///usr/share/licenses") }
        }
    }

    // ---- Impressum (Angaben nach § 5 DDG) – erscheint erst, wenn impressum.json vollständig ist --
    Card {
        id: impCard
        readonly property var imp: system.impressum || ({})
        visible: !!imp.name && !!imp.anschrift && !!imp.email
        title: "Impressum"
        subtitle: "Angaben nach § 5 Digitale-Dienste-Gesetz"
        SettingRow {
            label: "Verantwortlich"
            hint: impCard.imp.name || ""
        }
        SettingRow {
            label: "Anschrift"
            hint: impCard.imp.anschrift || ""
        }
        SettingRow {
            label: "Kontakt"
            hint: impCard.imp.email || ""
            last: !(impCard.imp.web)
            CButton { text: "E-Mail schreiben"; onClicked: system.openUrl("mailto:" + impCard.imp.email) }
        }
        SettingRow {
            visible: !!impCard.imp.web
            label: "Webseite"
            hint: impCard.imp.web || ""
            last: true
            CButton { text: "Öffnen"; onClicked: system.openUrl(impCard.imp.web) }
        }
    }

    // ---- Datenschutz: was Gibeon OS wohin schickt ------------------------------------------------
    Card {
        id: dsCard
        title: "Datenschutz"
        subtitle: "Gibeon OS sammelt nichts über dich. Verbindungen nach außen entstehen nur, wenn du die jeweilige Funktion nutzt."
        SettingRow {
            label: "Land anonym mitteilen"
            hint: "Freiwillig: Einmal im Monat wird nur dein Land" + (regionConsent.land ? " (" + regionConsent.land + ", aus der Zeitzone)" : "")
                  + " an den Entwickler gemeldet, damit er sieht, wo Gibeon OS genutzt wird. Keine IP, kein Name, keine Kennung. Empfänger: Cloudflare (USA) im Auftrag des Entwicklers."
            CSwitch {
                checked: regionConsent.enabled
                label: "Land anonym mitteilen"
                onToggled: (v) => regionConsent.setEnabled(v)
            }
        }
        Repeater {
            id: dsRows
            model: [
                { t: "Keine Datensammlung", d: "Keine Telemetrie, keine Nutzungsstatistik, keine Absturzberichte, kein Konto. Der Entwickler von Gibeon OS erhält keine Daten von deinem Rechner – außer du schaltest oben „Land anonym mitteilen“ ein (dann nur das Land) oder meldest selbst einen Fehler." },
                { t: "Updates und Software", d: "Updates kommen aus der GitHub Container Registry (GitHub Inc., USA), Apps von Flathub und den Fedora- und RPM-Fusion-Spiegeln. Diese Dienste sehen dabei deine IP-Adresse und was geladen wird." },
                { t: "Nur auf deinem Rechner", d: "KI-Sprachmodell und Stimme, Broadcast (Rauschfilter, Freistellung), Sicherungen, Notizen, Fotos und Dokumente bleiben lokal." },
                { t: "KI-Helfer", d: "Für Wissensfragen schickt er deine Suchbegriffe an die deutsche Wikipedia (Wikimedia Foundation, USA). Die Modelle lädt er einmalig von Hugging Face." },
                { t: "Browser", d: "Was du aufrufst, sehen nur die jeweiligen Webseiten und deine gewählte Suchmaschine. Erweiterungen kommen aus dem Chrome Web Store (Google, USA); der Browser fragt dort regelmäßig nach Updates der installierten Erweiterungen. Erweiterungen selbst haben eigene Datenschutzerklärungen." },
                { t: "Widgets und Apps, nur bei Nutzung", d: "Wetter: Open-Meteo (der eingegebene Ort). Twitch-Status: decapi.me. Player › Podcasts-Suche: Apple (iTunes-Suche). Player › YouTube Music: music.youtube.com. Game Launcher: Steam (Spielbilder). Magazin: die Seiten, deren Feeds du abonnierst. Mein Server: ident.me und icanhazip.com für deine öffentliche IP, DuckDNS falls eingerichtet." },
                { t: "Messenger", d: "Nachrichten gehen direkt und verschlüsselt von Rechner zu Rechner, ohne Server dazwischen, und liegen nur auf euren beiden Rechnern. Um sich zu finden, melden sich die Rechner in einem verteilten Netz (HyperDHT) mit einem Schlüssel an; dabei sehen andere Teilnehmer und eure Kontakte die IP-Adresse." },
                { t: "Web-Apps und Konten", d: "WhatsApp, Claude, Mail, YouTube Music, Proton VPN, Steam und Discord: Es gelten die Datenschutzerklärungen der jeweiligen Anbieter." },
                { t: "Verantwortlich und Beschwerden", d: "Für Gibeon OS selbst: siehe Impressum. Für die genannten Dienste sind deren Anbieter verantwortlich. Beschwerden: Bayerisches Landesamt für Datenschutzaufsicht (BayLDA), Ansbach." }
            ]
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.t
                hint: modelData.d
                last: index === dsRows.count - 1
            }
        }
    }
}
