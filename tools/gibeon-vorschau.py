#!/usr/bin/env python3
"""Vorschau: Startknopf mit Aurora-Ring in allen Zuständen und Gibeons Sprechblase (echtes QML).
  xvfb-run -a python3 tools/gibeon-vorschau.py /tmp/gibeon.png"""
import sys
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


class Fake(QObject):
    changed = Signal()
    zustand = Property(str, lambda s: "spricht", notify=changed)
    aktiv = Property(bool, lambda s: True, notify=changed)
    frage = Property(str, lambda s: "wer ist Bruce Willis?", notify=changed)
    antwort = Property(str, lambda s: "Bruce Willis ist ein US-amerikanischer Schauspieler, bekannt aus „Stirb langsam“ "
                                      "und „Pulp Fiction“. Seit 2022 steht er nicht mehr vor der Kamera.", notify=changed)
    hinweis = Property(str, lambda s: "", notify=changed)
    pegel = Property(float, lambda s: 0.4, notify=changed)
    fortschritt = Property(int, lambda s: -1, notify=changed)

    @Slot()
    def stop(self):
        pass

    @Slot()
    def ausblenden(self):
        pass


QML = b"""
import QtQuick
import Creative
Rectangle {
    width: 900; height: 560
    gradient: Gradient {
        GradientStop { position: 0; color: "#fde3d8" }
        GradientStop { position: 1; color: "#dfe7ff" }
    }
    Row {
        x: 40; y: 30; spacing: 70
        Repeater {
            model: [["aus", "Aus"], ["zuhoeren", "H\\u00f6rt zu"], ["denkt", "Denkt nach"], ["spricht", "Spricht"]]
            delegate: Column {
                spacing: 18
                Item {
                    width: 140; height: 140
                    StartButton { anchors.centerIn: parent; scale: 2.6; kiZustand: modelData[0]; kiPegel: 0.5 }
                }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: modelData[1]; font.pixelSize: 16; font.bold: true; color: "#1b1f3a" }
            }
        }
    }
    Item {
        x: 20; y: 230; width: 620; height: 260
        Loader { anchors.fill: parent; source: "file://%BLASE%"; onLoaded: item.screenName = "x" }
    }
    Rectangle {
        x: 20; y: 494; width: 860; height: 52; radius: 18; color: Qt.rgba(1, 1, 1, 0.8)
        StartButton { x: 10; anchors.verticalCenter: parent.verticalCenter; kiZustand: "spricht"; kiPegel: 0.4 }
    }
}
"""


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/gibeon.png"
    app = QGuiApplication(sys.argv)
    view = QQuickView()
    view.engine().addImportPath(str(ROOT / "shell" / "creative_shell" / "qml"))
    fake = Fake()
    view.rootContext().setContextProperty("gibeon", fake)
    datei = Path("/tmp/gibeon-vorschau.qml")
    datei.write_bytes(QML.replace(b"%BLASE%", str(ROOT / "shell/creative_shell/qml/surfaces/GibeonBlase.qml").encode()))
    view.setSource(QUrl.fromLocalFile(str(datei)))
    for e in view.errors():
        print(e.toString())
    view.show()

    def grab():
        view.grabWindow().save(out)
        print("Foto:", out)
        app.quit()

    QTimer.singleShot(1300, grab)
    app.exec()


if __name__ == "__main__":
    main()
