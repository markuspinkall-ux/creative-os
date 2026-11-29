import QtQuick
import Creative
import ".."

SettingsPage {
    PageHeader {
        title: I18n.tr("Drucker")
        subtitle: printerList.printers.length === 0 ? I18n.tr("Kein Drucker eingerichtet")
                  : (printerList.printers.length === 1 ? "1 Drucker" : printerList.printers.length + I18n.tr(" Drucker"))
        CButton { text: I18n.tr("Aktualisieren"); onClicked: printerList.refresh() }
        CButton { text: I18n.tr("Drucker hinzufügen"); primary: true; onClicked: printerList.addPrinter() }
    }

    Message {
        text: printerList.available ? "" : I18n.tr("Der Druckdienst (CUPS) ist nicht installiert.")
        warning: true
    }

    Card {
        visible: printerList.printers.length === 0
        title: I18n.tr("So kommt dein Drucker dazu")
        SettingRow {
            label: I18n.tr("Die meisten Drucker werden automatisch erkannt")
            hint: I18n.tr("Drucker einschalten und per USB-Kabel oder im selben WLAN verbinden. Er erscheint dann nach kurzer Zeit hier.")
            last: true
            Item { width: 1; height: 1 }
        }
    }

    Repeater {
        model: printerList.printers
        delegate: Card {
            title: modelData.label
            subtitle: modelData.isDefault ? I18n.tr("Standarddrucker · ") + modelData.state : modelData.state
            SettingRow {
                label: I18n.tr("Testseite drucken")
                hint: I18n.tr("Zeigt, ob der Drucker richtig arbeitet")
                CButton { text: I18n.tr("Testseite"); onClicked: printerList.testPage(modelData.name) }
            }
            SettingRow {
                label: I18n.tr("Standarddrucker")
                hint: I18n.tr("Wird beim Drucken automatisch vorgeschlagen")
                last: true
                CButton {
                    text: modelData.isDefault ? I18n.tr("Ist Standard") : I18n.tr("Als Standard festlegen")
                    enabled: !modelData.isDefault
                    onClicked: printerList.setDefault(modelData.name)
                }
            }
        }
    }
}
