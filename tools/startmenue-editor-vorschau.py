"""Startmenü-Editor (Strg + Rechtsklick): mit dem echten App-Modell öffnen, eine App per Ziehen in eine
andere Kategorie legen, Ordner anlegen und befüllen. Fotos zum Ansehen.
   QT_QPA_PLATFORM=offscreen python3 tools/startmenue-editor-vorschau.py <ordner>"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp")
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="sm-editor-"))
os.environ.update({"XDG_CONFIG_HOME": str(TMP / "cfg"), "XDG_DATA_HOME": str(TMP / "data"),
                   "XDG_DATA_DIRS": str(TMP / "sys")})
apps_dir = TMP / "sys" / "applications"
apps_dir.mkdir(parents=True)
for did, name, icon, cat in (
        ("creative-mail.desktop", "Mail", "mail", "Network;Email"), ("creative-writer.desktop", "Writer", "notes", "Office"),
        ("steam.desktop", "Steam", "games", "Game"), ("x-retroarch.desktop", "RetroArch", "games", "Game"),
        ("x-dolphin.desktop", "Dolphin Emulator", "games", "Game"), ("creative-cut.desktop", "Cut", "video", "AudioVideo"),
        ("creative-art.desktop", "Art", "palette", "Graphics"), ("creative-calculator.desktop", "Rechner", "calculator", "Utility")):
    (apps_dir / did).write_text(f"[Desktop Entry]\nType=Application\nName={name}\nIcon={icon}\nExec=true\nCategories={cat};\n",
                                encoding="utf-8")
sys.path.insert(0, str(ROOT / "shell"))

from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QTimer, QUrl, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlPropertyMap  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
from creative_shell import apps as appsmod  # noqa: E402


class Icons(QObject):
    @Slot(str, result=str)
    def flat(self, name):
        p = ROOT / "shell/creative_shell/qml/Creative/icons-light" / f"{name}.svg"
        return QUrl.fromLocalFile(str(p)).toString() if p.exists() else ""

    @Slot(str, result=str)
    def app(self, name):
        return self.flat(name)


class Dummy(QObject):
    @Slot()
    def closePopups(self): pass

    @Slot(str)
    def addApp(self, d): pass

    @Slot()
    def refreshServer(self): pass

    @Slot()
    def refreshAvatar(self): pass

    blurAvailable = False

    @Slot("QVariant", "QVariant")
    def setBlur(self, w, r): pass


model = appsmod.AppModel([])
view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
session = QQmlPropertyMap()
for k, v in {"userName": "Alex", "initials": "A", "avatar": "", "serverMode": False, "serverModeAvailable": False}.items():
    session.insert(k, v)
icons, dummy = Icons(), Dummy()
ctx = view.rootContext()
for name, obj in {"apps": model, "iconFiles": icons, "shell": dummy, "shelf": dummy, "session": session}.items():
    ctx.setContextProperty(name, obj)
menu_url = QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces/StartMenu.qml")).toString()
Path(TMP / "t.qml").write_text(f'''
import QtQuick
import Creative
Rectangle {{
    width: 600; height: 820; color: Theme.ground
    Loader {{ anchors.fill: parent; source: "{menu_url}" }}
}}
''')
view.setSource(QUrl.fromLocalFile(str(TMP / "t.qml")))
for e in view.errors():
    print(e.toString())
view.resize(600, 820)
view.show()


def items(root=None):
    root = root or view.rootObject()
    for child in root.childItems():
        yield child
        yield from items(child)


def find(name):
    return next((it for it in items() if it.objectName() == name and it.isVisible()), None)


def mitte(it):
    p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
    return QPoint(int(p.x()), int(p.y()))


def text_item(text, root=None):
    """Sichtbarer Text – ist der Editor offen, nur darin (die Liste dahinter ist auch „sichtbar“)."""
    ed = root or find("startMenuEditor")
    pool = items(ed) if ed is not None else items()
    return next((it for it in pool if it.property("text") == text and it.isVisible()), None)


def shot(name):
    view.grabWindow().save(str(OUT / name))
    print("Foto:", OUT / name)


def step():
    try:
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mitte(find("allAppsButton")))
        QTest.qWait(300)
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.ControlModifier, mitte(text_item("Mail")))
        QTest.qWait(400)
        ed = find("startMenuEditor")
        assert ed is not None, "Editor öffnet nicht mit Strg + Rechtsklick"
        shot("startmenue-editor.png")
        # Steam per Ziehen nach „Büro“ (nur zum Testen) – Ziel: Karte mit Überschrift „Büro“
        start, ziel = mitte(text_item("Steam")), mitte(text_item("Büro"))
        QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        for i in range(1, 16):
            QTest.mouseMove(view, QPoint(start.x() + (ziel.x() - start.x()) * i // 15, start.y() + (ziel.y() - start.y()) * i // 15))
            QTest.qWait(20)
        shot("startmenue-editor-ziehen.png")
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ziel)
        QTest.qWait(300)
        daten = {k["name"]: k for k in model.editorDaten()}
        assert "Steam" in [a["name"] for a in daten["Büro"]["apps"]], daten["Büro"]
        # Ordner in „Spiele“ anlegen, benennen, Emulatoren hineinlegen
        oid = model.editorOrdnerNeu("Spiele", "Emulatoren")
        model.editorAppVerschieben("x-retroarch.desktop", "", oid)
        model.editorAppVerschieben("x-dolphin.desktop", "", oid)
        model.editorKategorieNeu("Lieblinge")
        QTest.qWait(300)
        shot("startmenue-editor-ordner.png")
        # Rechtsklick auf eine App: Verschieben nach …
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, mitte(text_item("Cut")))
        QTest.qWait(300)
        assert find("editorMoveMenu") is not None
        shot("startmenue-editor-verschieben.png")
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mitte(text_item("Kommunikation", find("editorMoveMenu"))))
        QTest.qWait(300)
        daten = {k["name"]: k for k in model.editorDaten()}
        assert "Cut" in [a["name"] for a in daten["Kommunikation"]["apps"]], daten["Kommunikation"]
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mitte(find("editorDone")))
        QTest.qWait(400)
        shot("startmenue-editor-ergebnis.png")
        print("Startmenü-Editor: alles in Ordnung")
        app.exit(0)
    except BaseException as e:  # noqa: BLE001
        print("FEHLER:", e)
        shot("startmenue-editor-fehler.png")
        app.exit(1)


QTimer.singleShot(1200, step)
sys.exit(app.exec())
