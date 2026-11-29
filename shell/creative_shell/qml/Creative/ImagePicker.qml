import QtCore
import QtQuick
import Creative

// Bildauswahl im Gibeon-OS-Stil: FilePicker mit Bildfiltern, startet im Ordner „Bilder“.
FilePicker {
    title: I18n.tr("Bild wählen")
    acceptText: I18n.tr("Auswählen")
    mode: "open"
    nameFilters: ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp", "*.gif"]
    startFolder: StandardPaths.writableLocation(StandardPaths.PicturesLocation)
}
