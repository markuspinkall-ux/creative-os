"""Startpunkt: `gibeon-vm`."""
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .backend import GibeonVM

HERE = Path(__file__).resolve().parent


def main():
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Gibeon VM")
    app.setOrganizationName("Gibeon OS")
    app.setDesktopFileName("gibeon-vm")
    app.setWindowIcon(QIcon.fromTheme("gibeon-vm"))
    engine = QQmlApplicationEngine()
    for d in (HERE.parent.parent / "shell" / "creative_shell" / "qml",
              Path("/usr/lib/creative-shell/creative_shell/qml")):
        if (d / "Creative" / "qmldir").exists():
            engine.addImportPath(str(d))
            break
    else:
        print("gibeon-vm: Gibeon-Design nicht gefunden (Shell installiert?)")
        return 1
    vm = GibeonVM()
    engine.rootContext().setContextProperty("vm", vm)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)
    code = app.exec()
    vm.beenden()
    return code


if __name__ == "__main__":
    sys.exit(main())
