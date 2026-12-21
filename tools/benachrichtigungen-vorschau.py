"""Bildschirmfotos vom Benachrichtigungscenter (Glocke in der Taskleiste) mit Beispielmeldungen.
   QT_QPA_PLATFORM=offscreen python3 tools/benachrichtigungen-vorschau.py ausgabe-ordner"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shell"))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "benachrichtigungen-vorschau")
OUT.mkdir(parents=True, exist_ok=True)

tmp = Path(tempfile.mkdtemp())
os.environ["XDG_STATE_HOME"] = str(tmp / "state")
os.environ["XDG_CONFIG_HOME"] = str(tmp / "config")
now = time.time()
eintraege = [
    {"id": "h1", "app": "Steam", "quelle": "", "summary": "Download abgeschlossen", "body": "Hades II ist bereit zum Spielen.",
     "icon": "steam", "desktop": "steam.desktop", "zeit": now - 3 * 3600, "gelesen": True},
    {"id": "h2", "app": "Discord", "quelle": "discord", "summary": "Jonas (#gibeon-os)", "body": "Hat jemand schon das Solitaire probiert? 😄",
     "icon": "", "desktop": "discord.desktop", "zeit": now - 40 * 60, "gelesen": True},
    {"id": "h3", "app": "Mail", "quelle": "mail", "summary": "Neue E-Mail von DHL", "body": "Ihre Sendung kommt heute zwischen 14 und 16 Uhr",
     "icon": "creative-mail", "desktop": "creative-mail.desktop", "zeit": now - 25 * 60, "gelesen": False},
    {"id": "h4", "app": "WhatsApp", "quelle": "whatsapp", "summary": "Kathrin", "body": "Bringst du auf dem Heimweg noch Milch mit?",
     "icon": "", "desktop": "creative-whatsapp.desktop", "zeit": now - 6 * 60, "gelesen": False},
    {"id": "h5", "app": "Discord", "quelle": "discord", "summary": "Lena", "body": "Zockst du heute Abend noch eine Runde?",
     "icon": "", "desktop": "discord.desktop", "zeit": now - 2 * 60, "gelesen": False},
    {"id": "h6", "app": "Mail", "quelle": "mail", "summary": "Neue E-Mail von GitHub", "body": "[creative-os] Pull Request #382 zusammengeführt",
     "icon": "creative-mail", "desktop": "creative-mail.desktop", "zeit": now - 20, "gelesen": False},
]
(tmp / "state" / "gibeon").mkdir(parents=True)
(tmp / "state" / "gibeon" / "benachrichtigungen.json").write_text(
    json.dumps({"eintraege": eintraege, "next": 7, "dnd": False, "stumm": [], "mailPruefen": True}), encoding="utf-8")

from PySide6.QtCore import QObject, QTimer, QUrl, Slot          # noqa: E402
from PySide6.QtGui import QGuiApplication                       # noqa: E402
from PySide6.QtQuick import QQuickView                          # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle                # noqa: E402

from creative_shell.benachrichtigungen import NoticeCenter      # noqa: E402
from creative_shell.icons import IconFiles                      # noqa: E402

QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
QML = ROOT / "shell" / "creative_shell" / "qml"
model = NoticeCenter()
model.markRead = lambda: None        # Vorschau: ungelesen bleibt ungelesen


class FakeShell(QObject):
    @Slot()
    def closePopups(self):
        pass


fake_shell = FakeShell()
icons = IconFiles()
view = QQuickView()
view.engine().addImportPath(str(QML))
view.rootContext().setContextProperty("notices", model)
view.rootContext().setContextProperty("shell", fake_shell)
view.rootContext().setContextProperty("iconFiles", icons)
view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
view.resize(450, 820)
view.setColor("#dfe3f4")
view.setSource(QUrl.fromLocalFile(str(QML / "surfaces" / "NoticeMenu.qml")))
if view.status() != QQuickView.Status.Ready:
    for e in view.errors():
        print("FEHLER", e.toString())
    sys.exit(1)
view.show()


def fotos():
    view.grabWindow().save(str(OUT / "center.png"))
    view.rootObject().setProperty("showSources", True)
    QTimer.singleShot(400, lambda: (view.grabWindow().save(str(OUT / "center-quellen.png")), app.quit()))


QTimer.singleShot(1200, fotos)
app.exec()
print("Fotos in", OUT)
