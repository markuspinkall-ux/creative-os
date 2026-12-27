import QtQuick
import Creative

// Knopf für eine App in der Taskleiste – angeheftet oder gerade geöffnet.
// Darunter zeigt ein Strich, ob die App läuft (kurz) oder vorne ist (lang, Akzent).
Item {
    id: root

    property string icon        // eigenes Gibeon-Symbol (files, browser, terminal)
    property string themeIcon   // sonst Symbol aus dem Icon-Theme
    property string label
    property bool running: false
    property bool active: false
    property int count: 0
    property int badge: 0       // ungelesene Nachrichten (z. B. WhatsApp)
    property real progress: -1  // 0..1: Fortschrittsring (z. B. Dateien kopieren), < 0: kein Ring

    signal clicked()
    signal middleClicked()
    signal rightClicked()
    readonly property bool hovered: mouse.containsMouse

    implicitWidth: 40
    implicitHeight: 40

    Rectangle {
        anchors.fill: parent
        radius: Theme.radiusButton
        color: mouse.pressed ? Theme.pressed : ((mouse.containsMouse || root.active) ? Theme.hover : "transparent")
    }

    // Symbole im Stil des Systemtrays: nur das einfarbige Zeichen, ohne runde Fläche
    // (im Startmenü genauso – iconFiles.flat)
    SvgIcon {
        anchors.centerIn: parent
        visible: root.icon.length > 0
        name: root.icon
        size: 20
    }
    Image {
        anchors.centerIn: parent
        visible: root.icon.length === 0
        width: 22
        height: 22
        sourceSize.width: 44
        sourceSize.height: 44
        source: root.icon.length === 0 ? iconFiles.flat(root.themeIcon) : ""
        asynchronous: true
        smooth: true
    }

    // Fortschritt: Ring in der Akzentfarbe um das Symbol (z. B. beim Kopieren in Dateien)
    Canvas {
        id: ring
        anchors.fill: parent
        visible: root.progress >= 0
        property real wert: Math.max(0, Math.min(1, root.progress))
        Behavior on wert { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
        onWertChanged: requestPaint()
        onVisibleChanged: requestPaint()
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var r = Math.min(width, height) / 2 - 2
            var cx = width / 2, cy = height / 2
            ctx.lineWidth = 2.6
            ctx.lineCap = "round"
            ctx.strokeStyle = Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.22)
            ctx.beginPath()
            ctx.arc(cx, cy, r, 0, 2 * Math.PI)
            ctx.stroke()
            if (wert > 0) {
                ctx.strokeStyle = Theme.accent
                ctx.beginPath()
                ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * wert)
                ctx.stroke()
            }
        }
        Connections {
            target: Theme
            function onAccentChanged() { ring.requestPaint() }
        }
    }

    // Ungelesen: kleine Zahl oben rechts
    Rectangle {
        visible: root.badge > 0
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.rightMargin: 1
        anchors.topMargin: 2
        height: 17
        width: Math.max(17, badgeText.implicitWidth + 9)
        radius: 9
        color: Theme.accent
        border.color: Theme.ground
        border.width: 2
        Text {
            id: badgeText
            anchors.centerIn: parent
            text: root.badge > 99 ? "99+" : root.badge
            color: Theme.ground
            font.pixelSize: 10
            font.bold: true
        }
    }

    // Laufend / aktiv
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.bottom
        anchors.topMargin: 3
        height: 3
        radius: 2
        width: root.active ? 18 : 6
        visible: root.running
        color: root.active ? Theme.accent : Theme.text
        Behavior on width { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
    }

    // Mehrere Fenster: kleiner zweiter Punkt
    Rectangle {
        anchors.left: parent.horizontalCenter
        anchors.leftMargin: root.active ? 12 : 6
        anchors.top: parent.bottom
        anchors.topMargin: 3
        width: 3
        height: 3
        radius: 2
        visible: root.count > 1
        color: Theme.text
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: (mouse) => {
            if (mouse.button === Qt.MiddleButton)
                root.middleClicked()
            else if (mouse.button === Qt.RightButton)
                root.rightClicked()
            else
                root.clicked()
        }
    }

    Accessible.role: Accessible.Button
    Accessible.name: label + (running ? (active ? I18n.tr(", aktiv") : I18n.tr(", geöffnet")) : "")
                     + (badge > 0 ? ", " + badge + I18n.tr(" ungelesen") : "")
                     + (progress >= 0 ? ", " + Math.round(progress * 100) + " %" : "")
    Accessible.onPressAction: root.clicked()
}
