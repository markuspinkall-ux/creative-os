import QtQuick
import QtQuick.Controls.Basic
import Creative

// Farbton-Regler mit Regenbogen und Vorschau-Feld. hue: -1 = Farbe des Designs, sonst 0–359.
// Beim Loslassen wird „picked“ gemeldet (nicht bei jedem Zwischenschritt – sonst lädt alles ständig neu).
Row {
    id: root
    property int hue: -1
    property color base: Theme.surface      // Fläche, deren Helligkeit die Vorschau zeigt
    property string name: ""
    signal picked(int hue)
    spacing: 12

    function preview(h) {
        const c = Qt.lighter(base, 1.0)
        return h < 0 ? c : Qt.hsla(h / 360, Theme.light ? 0.45 : 0.28, c.hslLightness, 1)
    }

    CSwitch {
        anchors.verticalCenter: parent.verticalCenter
        checked: root.hue >= 0
        label: I18n.tr("Eigene Farbe: %1").arg(root.name)
        onToggled: (v) => root.picked(v ? Math.round(slider.value) : -1)
    }

    Slider {
        id: slider
        anchors.verticalCenter: parent.verticalCenter
        width: 220
        height: 28
        from: 0; to: 359; stepSize: 1
        value: root.hue >= 0 ? root.hue : 215
        enabled: root.hue >= 0
        opacity: enabled ? 1 : 0.4
        onPressedChanged: if (!pressed) root.picked(Math.round(value))
        Accessible.name: I18n.tr("Farbton: %1").arg(root.name)
        background: Rectangle {
            x: slider.leftPadding
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth
            height: 10
            radius: 5
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Qt.hsla(0, 0.75, 0.55, 1) }
                GradientStop { position: 0.17; color: Qt.hsla(0.17, 0.75, 0.55, 1) }
                GradientStop { position: 0.33; color: Qt.hsla(0.33, 0.75, 0.55, 1) }
                GradientStop { position: 0.5; color: Qt.hsla(0.5, 0.75, 0.55, 1) }
                GradientStop { position: 0.67; color: Qt.hsla(0.67, 0.75, 0.55, 1) }
                GradientStop { position: 0.83; color: Qt.hsla(0.83, 0.75, 0.55, 1) }
                GradientStop { position: 1.0; color: Qt.hsla(1.0, 0.75, 0.55, 1) }
            }
        }
        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: 20; height: 20; radius: 10
            color: Qt.hsla(slider.value / 360, 0.75, 0.55, 1)
            border.color: "white"
            border.width: 3
        }
    }

    // Vorschau: so sieht die Fläche aus (beim Ziehen sofort)
    Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: 34; height: 24; radius: 7
        color: root.preview(slider.enabled ? Math.round(slider.value) : -1)
        border.color: Theme.tint(0.25)
    }
}
