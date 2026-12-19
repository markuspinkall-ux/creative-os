"""Vorschau der Tray-Menüs Broadcast und Deck (ohne Shell, mit Beispielwerten).
   QT_QPA_PLATFORM=offscreen python3 tools/tray-menue-vorschau.py ausgabe.png broadcast|deck"""
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

ROOT = Path(__file__).resolve().parent.parent
out, which = sys.argv[1], sys.argv[2]
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
keep = []


def ctx(name, **values):
    m = QQmlPropertyMap()
    for k, v in values.items():
        m.insert(k, v)
    keep.append(m)
    view.rootContext().setContextProperty(name, m)


ctx("shell", trayMenuOpenOn="")
ctx("tasks")
ctx("broadcast", available=True, voice=True, camera=True, strength=70, effect="blur", hasBackground=False,
    cameraInUse=True, active=True, voiceStatus="aktiv", cameraStatus="aktiv")
ctx("deckTray", available=True, connected=True, devices=["Stream Deck MK.2"], brightness=70)
view.setResizeMode(QQuickView.SizeRootObjectToView)
qml = {"broadcast": "BroadcastMenu.qml", "deck": "DeckMenu.qml"}[which]
view.setSource(QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces" / qml)))
for e in view.errors():
    print(e.toString())
view.resize(420, 640)
view.show()
QTimer.singleShot(1500, lambda: (view.grabWindow().save(out), print("gespeichert:", out), app.quit()))
sys.exit(app.exec())
