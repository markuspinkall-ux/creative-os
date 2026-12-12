import QtQuick
import QtQuick.Window
import Creative

// Gamemode: graue Fläche auf jedem Monitor außer dem Hauptbildschirm – wie im Kindermodus.
// Nimmt keinen Fokus, damit ein Klick daneben das Spiel nicht in den Hintergrund schickt.
// Der Titel dient KWin (kwin_to_output) dazu, das Fenster auf seinen Monitor zu legen.
Window {
    id: w
    property string ausgabe: ""
    title: "gibeon-gamemode-abdunkeln:" + ausgabe
    color: "#16181c"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus

    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }

    Column {
        anchors.centerIn: parent
        spacing: 18
        opacity: 0.28
        SvgIcon {
            anchors.horizontalCenter: parent.horizontalCenter
            name: "games"
            size: Math.round(Math.min(w.width, w.height) * 0.08)
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: I18n.tr("Gamemode läuft auf dem Hauptbildschirm")
            color: "#ffffff"
            font.family: Theme.fontFamily
            font.pixelSize: Math.round(Math.min(w.width, w.height) * 0.025)
        }
    }
}
