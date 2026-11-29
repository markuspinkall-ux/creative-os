import QtCore
import QtQuick
import QtQuick.Controls.Basic
import Creative
import ".."

SettingsPage {
    id: root

    PageHeader {
        title: I18n.tr("VPN")
        subtitle: vpn.connected ? I18n.tr("Geschützt über Proton VPN – ") + vpn.activeCountry
                                : vpn.servers.length ? I18n.tr("Proton VPN ist aus") : I18n.tr("Proton VPN einrichten")
        CButton {
            visible: vpn.connected
            text: I18n.tr("Trennen")
            enabled: !vpn.busy
            onClicked: vpn.disconnect()
        }
    }

    Message {
        text: !vpn.available ? I18n.tr("Die Netzwerkverwaltung (NetworkManager) läuft nicht.") : vpn.message
        warning: !vpn.available || /nicht|fehl|ungültig|abgelehnt|keine/i.test(vpn.message)
    }

    Card {
        title: I18n.tr("Server")
        subtitle: vpn.servers.length ? I18n.tr("Immer nur ein Server gleichzeitig. Auch im Schnellzugriff (Tray) ein- und ausschaltbar.")
                                     : I18n.tr("Noch kein Server – so geht's unten in drei Schritten.")
        Repeater {
            model: vpn.servers
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.country
                hint: (modelData.active ? I18n.tr("Verbunden · ") : modelData.uuid === vpn.lastUuid ? I18n.tr("Zuletzt benutzt · ") : "")
                      + (modelData.server || I18n.tr("Proton VPN"))
                last: index === vpn.servers.length - 1
                Row {
                    spacing: 8
                    CButton {
                        text: modelData.active ? I18n.tr("Trennen") : I18n.tr("Verbinden")
                        primary: !modelData.active
                        enabled: !vpn.busy
                        onClicked: modelData.active ? vpn.disconnect() : vpn.connectTo(modelData.uuid)
                    }
                    IconButton {
                        icon: "trash"
                        iconSize: 16
                        width: 34
                        height: 34
                        label: I18n.tr("„%1“ entfernen").arg(modelData.country)
                        enabled: !vpn.busy
                        onClicked: { removeDialog.server = modelData; removeDialog.open() }
                    }
                }
            }
        }
        SettingRow {
            label: I18n.tr("Konfiguration hinzufügen")
            hint: I18n.tr("Eine WireGuard-Datei (.conf) von Proton VPN auswählen")
            last: true
            CButton {
                text: I18n.tr("Datei wählen …")
                primary: vpn.servers.length === 0
                enabled: vpn.available
                onClicked: picker.open()
            }
        }
    }

    Card {
        title: I18n.tr("So richtest du Proton VPN ein")
        subtitle: I18n.tr("Proton VPN ist kostenlos nutzbar (ohne Datenlimit, Server in mehreren Ländern) – aus der Schweiz, Open Source")
        Repeater {
            model: [
                { t: I18n.tr("1. Bei Proton anmelden"), h: I18n.tr("Ein kostenloses Proton-Konto genügt. Der Knopf öffnet die Download-Seite im Browser.") },
                { t: I18n.tr("2. WireGuard-Konfiguration erstellen"), h: I18n.tr("Unter „WireGuard-Konfiguration“: einen Namen eingeben (z. B. „Gibeon OS“), als Plattform „GNU/Linux“ wählen, dann bei einem Server auf „Erstellen“ und die .conf-Datei herunterladen.") },
                { t: I18n.tr("3. Hier hinzufügen"), h: I18n.tr("Oben „Datei wählen …“ – die Datei liegt meist in Downloads. Für weitere Länder einfach weitere Dateien hinzufügen.") }
            ]
            delegate: SettingRow {
                required property var modelData
                required property int index
                label: modelData.t
                hint: modelData.h
                last: index === 2
                CButton {
                    visible: index === 0
                    text: I18n.tr("Proton öffnen")
                    onClicked: vpn.openProton()
                }
            }
        }
    }

    Card {
        title: I18n.tr("Gut zu wissen")
        SettingRow {
            label: I18n.tr("Nur für dein Konto")
            hint: I18n.tr("Die VPN-Verbindungen und Schlüssel gehören nur dir – andere Benutzerkonten auf diesem PC sehen sie nicht. Nach dem Hinzufügen kannst du die .conf-Datei löschen.")
        }
        SettingRow {
            label: I18n.tr("Startet nicht von selbst")
            hint: I18n.tr("Nach dem Neustart ist das VPN aus. Einschalten hier oder im Schnellzugriff.")
        }
        SettingRow {
            label: I18n.tr("Ganzer PC")
            hint: I18n.tr("Solange das VPN an ist, laufen alle Programme darüber – Browser, Spiele, Updates. Für Online-Spiele kann das die Latenz erhöhen.")
            last: true
        }
    }

    FilePicker {
        id: picker
        title: I18n.tr("WireGuard-Konfiguration wählen")
        nameFilters: ["*.conf"]
        startFolder: StandardPaths.writableLocation(StandardPaths.DownloadLocation)
        onAccepted: (url) => vpn.importFile(url.toString())
    }

    ConfirmDialog {
        id: removeDialog
        property var server
        danger: true
        title: server ? I18n.tr("„%1“ entfernen?").arg(server.country) : I18n.tr("Server entfernen?")
        text: I18n.tr("Die VPN-Verbindung wird von diesem PC gelöscht. Du kannst sie jederzeit mit der .conf-Datei wieder hinzufügen.")
        confirmText: I18n.tr("Entfernen")
        onConfirmed: if (server) vpn.remove(server.uuid)
    }

    Component.onCompleted: vpn.refresh()
}
