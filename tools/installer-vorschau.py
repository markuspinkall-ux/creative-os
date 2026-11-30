"""Fotos der Gibeon-Installation (Demo-Modus) auf Deutsch und Englisch.

Aufruf:  python3 tools/installer-vorschau.py <ausgabeordner>
Füllt die Schritte mit Beispieldaten und fotografiert jeden Schritt in beiden Sprachen.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(ROOT / "installer"), str(ROOT / "shell"), str(ROOT / "dialogs")]

from PySide6.QtCore import QEventLoop, QUrl  # noqa: E402
from PySide6.QtGui import QFont, QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402

from creative_installer.__main__ import HERE, Installer  # noqa: E402


def warten(app, sekunden):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        time.sleep(0.03)


def main():
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv[:1])
    app.setFont(QFont("Arial", 10))
    engine = QQmlApplicationEngine()
    qml_root = ROOT / "shell" / "creative_shell" / "qml"
    engine.addImportPath(str(qml_root))
    installer = Installer(demo=True)
    ctx = engine.rootContext()
    ctx.setContextProperty("installer", installer)
    ctx.setContextProperty("wallpaperUrl", QUrl.fromLocalFile(str(qml_root / "Creative" / "wallpapers" / "graphit.svg")))
    ctx.setContextProperty("startStep", 0)
    ctx.setContextProperty("autoMode", False)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    win = engine.rootObjects()[0]
    warten(app, 2)
    disks = installer.disks or []
    disk = next((d["path"] for d in disks if d.get("eligible")), "")
    print("Demo-Festplatten:", [d.get("path") for d in disks])
    names = ["1-willkommen", "2-festplatte", "3-benutzer", "4-ueberblick"]
    for lang in ("de", "en"):
        win.setProperty("lang", lang)
        from PySide6.QtCore import QMetaObject, Q_ARG
        QMetaObject.invokeMethod(win, "setLang", Q_ARG("QVariant", lang))
        win.setProperty("disk", disk)
        win.setProperty("fullName", "Markus Pinkall" if lang == "de" else "Anna Miller")
        win.setProperty("userName", "markus" if lang == "de" else "anna")
        win.setProperty("password", "geheim123")
        win.setProperty("password2", "geheim123")
        win.setProperty("understood", True)
        for step, name in enumerate(names):
            win.setProperty("step", step)
            warten(app, 1.5)
            path = OUT / f"installer-{lang}-{name}.png"
            win.grabWindow().save(str(path))
            print("Foto:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
