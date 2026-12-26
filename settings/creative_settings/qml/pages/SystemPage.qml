import QtQuick
import QtQuick.Templates as GibeonT
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root
    property bool renaming: false

    PageHeader {
        title: I18n.tr("System")
        subtitle: system.info.os
    }

    Message { text: system.message }

    // ---- Dein Konto: Profilbild mit Vorschau --------------------------------------------
    Card {
        id: accountCard
        title: I18n.tr("Dein Konto")
        subtitle: I18n.tr("Das Profilbild erscheint im Startmenü, auf dem Sperr- und dem Anmeldebildschirm.")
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
                    text: accountCard.previewing ? I18n.tr("Vorschau – so sieht dein neues Profilbild aus.")
                          : session.avatar ? I18n.tr("Eigenes Profilbild") : I18n.tr("Kein Bild – es wird dein Kürzel „%1“ gezeigt.").arg(session.initials)
                    color: accountCard.previewing ? Theme.accent : Theme.textMuted
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                }
                Item { width: 1; height: 6 }
                Row {
                    spacing: 8
                    visible: !accountCard.previewing
                    CButton { text: session.avatar ? I18n.tr("Bild ändern …") : I18n.tr("Bild wählen …"); primary: !session.avatar; onClicked: avatarDialog.open() }
                    CButton { text: I18n.tr("Bild entfernen"); visible: session.avatar.length > 0; onClicked: session.removeAvatar() }
                }
                Row {
                    spacing: 8
                    visible: accountCard.previewing
                    CButton {
                        text: I18n.tr("Übernehmen")
                        primary: true
                        onClicked: accountCard.error = session.applyAvatar()
                    }
                    CButton { text: I18n.tr("Anderes Bild …"); onClicked: avatarDialog.open() }
                    CButton { text: I18n.tr("Verwerfen"); onClicked: { session.discardAvatar(); accountCard.error = "" } }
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

    // Aus dem Konto-Menü der Taskleiste („Anderes Bild wählen …“): Bildauswahl gleich öffnen
    Component.onCompleted: if (typeof openAvatarPicker !== "undefined" && openAvatarPicker) Qt.callLater(avatarDialog.open)

    ImagePicker {
        id: avatarDialog
        title: I18n.tr("Profilbild wählen")
        acceptText: I18n.tr("Als Profilbild nehmen")
        onAccepted: (url) => accountCard.error = session.previewAvatar(url.toString())
    }

    Card {
        title: I18n.tr("Sprache")
        subtitle: I18n.tr("Sprache von Gibeon OS für dein Konto. Sie wechselt nach dem nächsten Abmelden und Anmelden.")
        SettingRow {
            label: I18n.tr("Deutsch / English")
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
        title: I18n.tr("Gerätename")
        SettingRow {
            label: system.hostName
            hint: I18n.tr("So heißt der PC im Netzwerk")
            last: !root.renaming
            CButton { text: I18n.tr("Umbenennen"); visible: !root.renaming; onClicked: { root.renaming = true; nameField.text = system.hostName; nameField.forceActiveFocus(); nameField.selectAll() } }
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
                    text: I18n.tr("Speichern")
                    primary: true
                    onClicked: {
                        const err = system.rename(nameField.text)
                        nameError.text = err
                        if (!err) root.renaming = false
                    }
                }
                CButton { text: I18n.tr("Abbrechen"); onClicked: { root.renaming = false; nameError.text = "" } }
            }
            Text { id: nameError; visible: text.length > 0; color: Theme.flame; font.family: Theme.fontFamily; font.pixelSize: 12 }
        }
    }

    Card {
        title: I18n.tr("Game Hub")
        subtitle: I18n.tr("Steam-Spiele im Vollbild mit dem Controller starten und installieren – wie Big Picture. Zurück zum Desktop mit der ☰-Taste.")
        visible: system.gameLauncherInstalled
        SettingRow {
            label: I18n.tr("Beim Start öffnen")
            hint: I18n.tr("Nach der Anmeldung öffnet sich der Game Hub auf dem Hauptbildschirm.")
            CSwitch {
                checked: system.gameLauncherAutostart
                label: I18n.tr("Game Hub beim Start öffnen")
                onToggled: (v) => system.setGameLauncherAutostart(v)
            }
        }
        SettingRow {
            label: I18n.tr("Jetzt öffnen")
            last: true
            CButton { text: I18n.tr("Game Hub öffnen"); onClicked: system.openGameLauncher() }
        }
    }

    Card {
        title: I18n.tr("Gerät")
        SettingRow { label: I18n.tr("Prozessor"); Text { text: system.info.cpu; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: I18n.tr("Arbeitsspeicher"); Text { text: system.info.ram; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow {
            label: I18n.tr("Grafik")
            Text { text: system.info.gpu; width: Math.min(implicitWidth, 520); elide: Text.ElideRight; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true }
        }
        SettingRow { label: I18n.tr("Systemlaufwerk"); Text { text: system.info.disk; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: I18n.tr("System"); Text { text: system.info.os; color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: 13; font.bold: true } }
        SettingRow { label: I18n.tr("Kernel"); last: true; Text { text: system.info.kernel; color: Theme.textMuted; font.family: Theme.fontFamily; font.pixelSize: 12 } }
    }

    Card {
        title: I18n.tr("Benutzerkonten")
        Repeater {
            model: system.accounts
            delegate: SettingRow {
                required property var modelData
                label: modelData.name
                hint: modelData.current ? I18n.tr("Aktuell angemeldet") : I18n.tr("Lokales Konto")
                CButton {
                    text: I18n.tr("Konto löschen")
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
        title: account ? I18n.tr("Konto „%1“ löschen?").arg(account.name) : I18n.tr("Konto löschen?")
        text: I18n.tr("Die Person kann sich danach nicht mehr anmelden. Ihr persönlicher Ordner bleibt erhalten. ")
              + I18n.tr("Zum Bestätigen fragt das System gleich nach deinem Passwort.")
        confirmText: I18n.tr("Konto löschen")
        onConfirmed: if (account) system.deleteAccount(account.uid, account.name)
    }

    // ---- Danke: worauf Gibeon OS aufbaut --------------------------------------------------
    Card {
        title: I18n.tr("Über Gibeon OS")
        subtitle: I18n.tr("Gibeon OS steht auf den Schultern großartiger Open-Source-Projekte. Danke an alle, die daran mitarbeiten!")
        Repeater {
            id: credits
            model: [
                { app: I18n.tr("Unterbau"), base: I18n.tr("Fedora Kinoite (Fedora-Projekt)") },
                { app: I18n.tr("Fenster, Anmeldung, Sitzung"), base: "KDE Plasma: KWin, SDDM, KDE Frameworks" },
                { app: I18n.tr("Oberflächen der Gibeon-Apps"), base: I18n.tr("Qt und PySide (The Qt Company / Qt Project)") },
                { app: I18n.tr("Software"), base: I18n.tr("Flatpak und Flathub") },
                { app: I18n.tr("Terminal"), base: I18n.tr("Konsole (KDE)") },
                { app: I18n.tr("Entpacken"), base: "Ark (KDE)" },
                { app: I18n.tr("Laufwerke"), base: "UDisks, exfatprogs, ntfsprogs" },
                { app: I18n.tr("Studio Broadcaster"), base: I18n.tr("GStreamer (Aufnehmen, Mischen und Streamen)") },
                { app: I18n.tr("Broadcast"), base: I18n.tr("DeepFilterNet (Rauschfilter), Robust Video Matting (Freistellung), v4l2loopback") },
                { app: "Iso", base: "bootc-image-builder, Lorax/mkksiso, Anaconda (Fedora-Installer)" },
                { app: I18n.tr("Automatisches Zurückrollen"), base: "greenboot" },
                { app: I18n.tr("Bildschirmfoto-Dienst für Shots"), base: I18n.tr("Spectacle (KDE)") },
                { app: I18n.tr("Ton und Bild"), base: I18n.tr("PipeWire, FFmpeg, Qt Multimedia") },
                { app: I18n.tr("Licht von Grafikkarte und Mikrofon"), base: I18n.tr("OpenRGB, QuadcastRGB (Ors1mer)") },
                { app: I18n.tr("YouTube Music im Player"), base: I18n.tr("Offizielle Webseite von YouTube Music, Qt WebEngine (Chromium)") },
                { app: I18n.tr("Mein Server"), base: I18n.tr("Caddy und PHP") },
                { app: I18n.tr("Übersetzer"), base: I18n.tr("CTranslate2 (OpenNMT, MIT), SentencePiece (Google, Apache 2.0), Sprachpakete von Argos Translate (freie Modelle, u. a. OPUS-MT)") },
                { app: I18n.tr("Browser"), base: I18n.tr("Electron (Chromium)") },
                { app: I18n.tr("Spiele, Chat"), base: I18n.tr("Steam, Discord Web (unverändert, Eigentum der jeweiligen Firmen)") }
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
        title: I18n.tr("Quellcode und Lizenzen")
        SettingRow {
            label: I18n.tr("Eigene Programme von Gibeon OS")
            hint: I18n.tr("© 2026 Markus Pinkall – freie Software unter der GPL-3.0. Du darfst sie nutzen, verändern und weitergeben; der Quellcode liegt auf GitHub.")
            CButton { text: I18n.tr("Öffnen"); onClicked: system.openUrl("https://github.com/markuspinkall-ux/creative-os") }
        }
        SettingRow {
            label: I18n.tr("Enthaltene Open-Source-Programme")
            hint: I18n.tr("Behalten ihre eigenen Lizenzen (z. B. GPL, LGPL, MIT). Die Lizenztexte liegen unter /usr/share/licenses, die Quellen stellt das Fedora-Projekt bereit.")
            last: true
            CButton { text: I18n.tr("Lizenzen ansehen"); onClicked: system.openUrl("file:///usr/share/licenses") }
        }
    }

    // ---- Gewährleistung und Haftung ---------------------------------------------------------------
    Card {
        title: I18n.tr("Gewährleistung und Haftung")
        subtitle: I18n.tr("Bitte lesen, bevor du Gibeon OS auf deinem Rechner nutzt")
        Repeater {
            id: haftung
            model: [
                { t: I18n.tr("Ohne Gewährleistung"), d: I18n.tr("Gibeon OS ist kostenlos und wird so bereitgestellt, wie es ist – ohne Zusage, dass es fehlerfrei läuft, auf jedem Rechner funktioniert oder für einen bestimmten Zweck geeignet ist (siehe GPL-3.0, Abschnitte 15 und 16).") },
                { t: I18n.tr("Haftung"), d: I18n.tr("Der Entwickler haftet nur bei Vorsatz und grober Fahrlässigkeit. Unberührt bleibt die gesetzlich zwingende Haftung, etwa für Schäden an Leben, Körper oder Gesundheit und nach dem Produkthaftungsgesetz. Darüber hinaus wird keine Haftung für Fehlfunktionen, Datenverlust oder Schäden an deiner Hardware übernommen.") },
                { t: I18n.tr("Eingriffe in die Hardware"), d: I18n.tr("Lüftersteuerung, Einstellungen für Grafikkarte und Beleuchtung, Treiber und Firmware-Updates nutzt du auf eigenes Risiko. Achte auf die Vorgaben des Herstellers – manche Änderungen können die Garantie berühren.") },
                { t: I18n.tr("Daten sichern"), d: I18n.tr("Sichere wichtige Daten vor der Installation und regelmäßig danach. Bei der Installation wird die gewählte Festplatte vollständig gelöscht.") },
                { t: I18n.tr("Programme und Dienste anderer"), d: I18n.tr("Für mitgelieferte Programme anderer Entwickler und für Online-Dienste wie Steam, Discord oder Flathub gelten deren eigene Lizenz- und Nutzungsbedingungen.") }
            ]
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.t
                hint: modelData.d
                last: index === haftung.count - 1
            }
        }
    }

    // ---- Impressum (Angaben nach § 5 DDG) – erscheint erst, wenn impressum.json vollständig ist --
    Card {
        id: impCard
        readonly property var imp: system.impressum || ({})
        visible: !!imp.name && !!imp.anschrift && !!imp.email
        title: I18n.tr("Impressum")
        subtitle: I18n.tr("Angaben nach § 5 Digitale-Dienste-Gesetz")
        SettingRow {
            label: I18n.tr("Verantwortlich")
            hint: impCard.imp.name || ""
        }
        SettingRow {
            label: I18n.tr("Anschrift")
            hint: impCard.imp.anschrift || ""
        }
        SettingRow {
            label: I18n.tr("Kontakt")
            hint: impCard.imp.email || ""
            last: !(impCard.imp.web)
            CButton { text: I18n.tr("E-Mail schreiben"); onClicked: system.openUrl("mailto:" + impCard.imp.email) }
        }
        SettingRow {
            visible: !!impCard.imp.web
            label: I18n.tr("Webseite")
            hint: impCard.imp.web || ""
            last: true
            CButton { text: I18n.tr("Öffnen"); onClicked: system.openUrl(impCard.imp.web) }
        }
    }

    // ---- Datenschutz: was Gibeon OS wohin schickt ------------------------------------------------
    Card {
        id: dsCard
        title: I18n.tr("Datenschutz")
        subtitle: I18n.tr("Gibeon OS sammelt nichts über dich. Verbindungen nach außen entstehen nur, wenn du die jeweilige Funktion nutzt.")
        SettingRow {
            label: I18n.tr("Land anonym mitteilen")
            hint: I18n.tr("Freiwillig: Einmal im Monat wird nur dein Land") + (regionConsent.land ? " (" + regionConsent.land + I18n.tr(", aus der Zeitzone)") : "")
                  + I18n.tr(" an den Entwickler gemeldet – und alle 15 Minuten „PC läuft“ –, damit er sieht, wo Gibeon OS genutzt wird und wie viele PCs gerade an sind. Keine IP, kein Name, keine Kennung. Empfänger: Cloudflare (USA) im Auftrag des Entwicklers.")
            CSwitch {
                checked: regionConsent.enabled
                label: I18n.tr("Land anonym mitteilen")
                onToggled: (v) => regionConsent.setEnabled(v)
            }
        }
        Repeater {
            id: dsRows
            model: [
                { t: I18n.tr("Keine Datensammlung"), d: I18n.tr("Keine Telemetrie, keine Nutzungsstatistik, keine Absturzberichte, kein Konto. Der Entwickler von Gibeon OS erhält keine Daten von deinem Rechner – außer du schaltest oben „Land anonym mitteilen“ ein (dann nur das Land und ob der PC gerade läuft) oder meldest selbst einen Fehler.") },
                { t: I18n.tr("Updates und Software"), d: I18n.tr("Updates kommen aus der GitHub Container Registry (GitHub Inc., USA), Apps von Flathub und den Fedora- und RPM-Fusion-Spiegeln. Diese Dienste sehen dabei deine IP-Adresse und was geladen wird.") },
                { t: I18n.tr("Nur auf deinem Rechner"), d: I18n.tr("KI-Sprachmodell und Stimme, Broadcast (Rauschfilter, Freistellung), Sicherungen, Notizen, Fotos und Dokumente bleiben lokal.") },
                { t: "Qwen 4", d: I18n.tr("Für Wissensfragen schickt er deine Suchbegriffe an die deutsche Wikipedia (Wikimedia Foundation, USA). Die Modelle lädt er einmalig von Hugging Face.") },
                { t: I18n.tr("Übersetzer"), d: I18n.tr("Übersetzt wird offline auf deinem Rechner. Nur beim Laden eines Sprachpakets verbindet er sich mit dem Paketverzeichnis von Argos Translate (GitHub) und dessen Download-Server.") },
                { t: I18n.tr("Browser"), d: "Was du aufrufst, sehen nur die jeweiligen Webseiten und deine gewählte Suchmaschine. Erweiterungen kommen aus dem Chrome Web Store (Google, USA); der Browser fragt dort regelmäßig nach Updates der installierten Erweiterungen. Erweiterungen selbst haben eigene Datenschutzerklärungen." },
                { t: I18n.tr("Widgets und Apps, nur bei Nutzung"), d: I18n.tr("Wetter: Open-Meteo (der eingegebene Ort). Twitch-Status: decapi.me. Player › Podcasts-Suche: Apple (iTunes-Suche). Player › YouTube Music: music.youtube.com. Game Hub: Steam (Spielbilder). Magazin: die Seiten, deren Feeds du abonnierst. Mein Server: ident.me und icanhazip.com für deine öffentliche IP, DuckDNS falls eingerichtet.") },
                { t: I18n.tr("Messenger"), d: "Nachrichten gehen direkt und verschlüsselt von Rechner zu Rechner, ohne Server dazwischen, und liegen nur auf euren beiden Rechnern. Um sich zu finden, melden sich die Rechner in einem verteilten Netz (HyperDHT) mit einem Schlüssel an; dabei sehen andere Teilnehmer und eure Kontakte die IP-Adresse." },
                { t: I18n.tr("Web-Apps und Konten"), d: I18n.tr("WhatsApp, Claude, Mail, YouTube Music, Proton VPN, Steam und Discord: Es gelten die Datenschutzerklärungen der jeweiligen Anbieter.") },
                { t: I18n.tr("Verantwortlich und Beschwerden"), d: I18n.tr("Für Gibeon OS selbst: siehe Impressum. Für die genannten Dienste sind deren Anbieter verantwortlich. Beschwerden: Bayerisches Landesamt für Datenschutzaufsicht (BayLDA), Ansbach.") }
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
