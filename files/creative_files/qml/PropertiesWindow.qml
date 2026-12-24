import QtQuick
import QtQuick.Controls.Basic
import Creative

// Eigenes Fenster für „Eigenschaften“ vom Schreibtisch: creative-files --properties Datei …
// Zeigt genau den Dialog des Dateibrowsers (PropertiesDialog.qml), damit beide gleich aussehen.
ApplicationWindow {
    id: win
    width: 780
    height: Math.max(300, dlg.implicitHeight + 40)
    minimumWidth: 520
    visible: true
    title: dlg.info.name ? I18n.tr("Eigenschaften") + " – " + dlg.info.name : I18n.tr("Eigenschaften")
    color: Theme.ground

    PropertiesDialog {
        id: dlg
        modal: false
        dim: false
        closePolicy: Popup.CloseOnEscape
        onClosed: Qt.quit()
        Component.onCompleted: { fm.propertiesFor(propsPaths); open() }
    }

    Connections {
        target: fm
        function onPropertiesReady(info) { dlg.info = info }
    }

    Text {
        visible: !dlg.info.name
        anchors.centerIn: parent
        text: I18n.tr("Die Datei wurde nicht gefunden.")
        color: Theme.textMuted
        font.family: Theme.fontFamily
        font.pixelSize: 14
    }

    Shortcut { sequence: "Escape"; onActivated: Qt.quit() }
}
