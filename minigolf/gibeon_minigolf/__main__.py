"""Startpunkt: `gibeon-minigolf` (mit --selftest: Oberfläche laden und gleich beenden)."""

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

HERE = Path(__file__).resolve().parent


def main():
    selftest = "--selftest" in sys.argv
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication([a for a in sys.argv if a != "--selftest"])
    app.setApplicationName("Minigolf")
    app.setOrganizationName("Gibeon OS")
    app.setDesktopFileName("gibeon-minigolf")
    app.setWindowIcon(QIcon.fromTheme("gibeon-minigolf"))

    engine = QQmlApplicationEngine()
    for d in (HERE.parent.parent / "shell" / "creative_shell" / "qml",
              Path("/usr/lib/creative-shell/creative_shell/qml")):
        if (d / "Creative" / "qmldir").exists():
            engine.addImportPath(str(d))
            break
    else:
        print("gibeon-minigolf: Gibeon-Design nicht gefunden (Shell installiert?)")
        return 1

    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    if selftest:
        print("Minigolf: Oberfläche ok")
        return 0

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
