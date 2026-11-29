// Fenster-Hülle für den Testmodus (--dev) oder X11: normale rahmenlose
// Fenster, die Python an die richtige Stelle setzt.
import QtQuick
import Creative
import QtQuick.Window

Window {
    id: host

    property url contentSource
    property string screenName
    property string placement: "bar"
    property string popupKey: ""        // start | panel | trash
    property int surfaceWidth: 400
    property int surfaceHeight: 52
    property bool wantsKeyboard: false

    width: surfaceWidth
    height: surfaceHeight
    visible: false
    color: "transparent"
    title: placement === "bar" ? I18n.tr("Taskleiste") : (placement === "top" ? I18n.tr("Obere Leiste") : I18n.tr("Menü"))
    flags: placement === "bar" || placement === "top"
        ? (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        : (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
           | (popupKey === "tasktip" ? (Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus) : 0))

    Loader {
        id: loader
        anchors.fill: parent
        focus: true
    }

    Component.onCompleted: loader.setSource(contentSource, { screenName: screenName })

    onVisibleChanged: {
        if (visible && placement !== "bar" && placement !== "top" && popupKey !== "bubble" && popupKey !== "tasktip") {
            requestActivate()
            if (loader.item && loader.item.opened)
                loader.item.opened()
        }
    }
    onActiveChanged: {
        if (!active && visible && placement !== "bar" && placement !== "top" && popupKey !== "bubble" && popupKey !== "tasktip")
            shell.popupLostFocus(screenName, popupKey || placement)
    }
}
