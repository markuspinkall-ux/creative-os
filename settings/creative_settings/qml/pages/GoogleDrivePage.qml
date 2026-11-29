import QtQuick
import Creative
import ".."

SettingsPage {
    PageHeader {
        title: I18n.tr("Google Drive")
        subtitle: I18n.tr("Dateien aus deinem Google-Konto als Laufwerk einbinden.")
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Theme.text
        text: googleDrive.mounted ? I18n.tr("Eingebunden") : googleDrive.connected ? I18n.tr("Konto verbunden, Laufwerk ausgehängt") : I18n.tr("Kein Konto verbunden")
    }

    Row {
        spacing: 8
        CButton {
            text: googleDrive.connected ? I18n.tr("Einbinden") : I18n.tr("Mit Google anmelden")
            enabled: !googleDrive.busy && !googleDrive.mounted
            onClicked: googleDrive.connectDrive()
        }
        CButton {
            text: I18n.tr("Abbrechen")
            visible: googleDrive.busy && !googleDrive.connected
            onClicked: googleDrive.cancel()
        }
        CButton {
            text: I18n.tr("Aushängen")
            enabled: !googleDrive.busy && googleDrive.mounted
            onClicked: googleDrive.unmountDrive()
        }
        CButton {
            text: I18n.tr("Drive im Browser")
            onClicked: Qt.openUrlExternally("https://drive.google.com/")
        }
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Theme.textMuted
        text: googleDrive.message
    }

    Text {
        width: parent.width
        wrapMode: Text.WordWrap
        color: Theme.textMuted
        text: I18n.tr("Kopiere Dateien in das Laufwerk oder heraus. Speichere bearbeitete Dateien direkt dort. Uploads können nach dem Speichern noch im Hintergrund laufen. Google Docs, Tabellen und Präsentationen bearbeitest du im Browser.")
    }
}
