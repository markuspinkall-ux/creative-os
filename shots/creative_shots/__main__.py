"""Startpunkt: `creative-shots` (Fenster), `creative-shots --snip` (sofort Auswahl) oder
`creative-shots --record` (gleich ein Video vom Desktop aufnehmen)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .backend import Shots

HERE = Path(__file__).resolve().parent


def main():
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Creative Shots")
    app.setOrganizationName("Creative OS")
    app.setDesktopFileName("creative-shots")
    app.setWindowIcon(QIcon.fromTheme("creative-shots"))

    engine = QQmlApplicationEngine()
    for d in (HERE.parent.parent / "shell" / "creative_shell" / "qml", Path("/usr/lib/creative-shell/creative_shell/qml")):
        if (d / "Creative" / "qmldir").exists():
            engine.addImportPath(str(d))
            break
    shots = Shots()
    snip = "--snip" in sys.argv
    shots.set_close_after(snip)
    for m in ("rect", "window", "screen", "free"):
        if f"--{m}" in sys.argv:
            shots.mode = m
    engine.rootContext().setContextProperty("shots", shots)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    win = engine.rootObjects()[0]
    if "--selftest" in sys.argv:
        from PySide6.QtGui import QImage
        from .backend import paint_strokes
        img = QImage(200, 100, QImage.Format.Format_RGB32)
        img.fill(0xFF202020)
        strokes = [{"tool": t, "color": "#ff5a5a", "width": 4, "pts": [10, 10, 60, 50, 90, 20]}
                   for t in ("pen", "marker", "arrow", "rect")]
        out = paint_strokes(img, strokes)
        assert out.pixelColor(10, 10).red() > 100, tr("Stift fehlt")
        shots._image = img
        shots.crop(strokes, 5, 5, 50, 40)
        assert shots._image.width() == 50 and shots._image.height() == 40
        print("Shots: Selbsttest bestanden")
        return 0
    if "--layout-test" in sys.argv:
        # Werkzeugleiste bei verschiedenen Fensterbreiten: Knöpfe dürfen sich nie überlappen
        from PySide6.QtGui import QImage
        from PySide6.QtQuick import QQuickItem
        out_dir = Path(sys.argv[sys.argv.index("--layout-test") + 1])
        out_dir.mkdir(parents=True, exist_ok=True)
        img = QImage(1600, 900, QImage.Format.Format_RGB32)
        img.fill(0xFF2A3040)
        shots._set_image(img)
        win.show()
        bad = []
        widths = [640, 820, 1040, 1280]

        def step():
            if not widths:
                print("Shots-Werkzeugleiste:", "FEHLER " + ", ".join(bad) if bad else "keine Überlappung")
                app.exit(1 if bad else 0)
                return
            w = widths.pop(0)
            win.setWidth(w)

            def check():
                edit = win.findChild(QQuickItem, "editArea")
                right = win.findChild(QQuickItem, "rightTools")
                left = win.findChild(QQuickItem, "leftTools")
                er = edit.mapRectToScene(edit.boundingRect())
                rr = right.mapRectToScene(right.boundingRect())
                lr = left.mapRectToScene(left.boundingRect())
                if er.right() > rr.left() + 0.5 or lr.right() > er.left() + 0.5 or lr.right() > rr.left():
                    bad.append(f"{w}px (links bis {lr.right():.0f}, Werkzeuge {er.left():.0f}–{er.right():.0f}, rechts ab {rr.left():.0f})")
                win.grabWindow().save(str(out_dir / f"shots-{w}.png"))
                step()
            QTimer.singleShot(400, check)
        QTimer.singleShot(300, step)
        return app.exec()
    app.aboutToQuit.connect(shots.shutdown)
    if "--record" in sys.argv:              # gleich ein Video aufnehmen
        shots.set_close_after(True)
        QTimer.singleShot(150, shots.startRecording)
    elif snip:
        QTimer.singleShot(150, shots.startSnip)
    else:
        win.show()

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
