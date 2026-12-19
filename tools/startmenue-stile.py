"""Fotos des Startmenüs in allen drei Stilen (Kategorien · A–Z · Kacheln) mit dem echten App-Modell.
   QT_QPA_PLATFORM=offscreen python3 tools/startmenue-stile.py <ordner>"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp")
OUT.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp())
os.environ.update(HOME=str(tmp), XDG_CONFIG_HOME=str(tmp / "cfg"), XDG_DATA_HOME=str(tmp / "data"),
                  XDG_DATA_DIRS=str(tmp / "sys"))
apps_dir = tmp / "sys/applications"
apps_dir.mkdir(parents=True)
for f in ROOT.rglob("*.desktop"):
    if ".git" in f.parts or "Categories=" not in f.read_text(encoding="utf-8", errors="ignore"):
        continue
    text = f.read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if not l.startswith(("TryExec", "OnlyShowIn", "NotShowIn", "NoDisplay")))
    (apps_dir / f.name).write_text(text + "\n", encoding="utf-8")
for name, cat in (("Steam", "Game;"), ("Discord", "Network;InstantMessaging;"), ("GIMP", "Graphics;"),
                  ("LibreOffice Calc", "Office;Spreadsheet;"), ("VS Code", "Development;IDE;")):
    (apps_dir / f"{name.lower().replace(' ', '-')}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\nCategories={cat}\n", encoding="utf-8")
# Fest mitgeliefert (kein Stern): Terminal; selbst angelegt (Stern): ein Lösungsbuch im Benutzerordner
(apps_dir / "org.kde.konsole.desktop").write_text(
    "[Desktop Entry]\nType=Application\nName=Terminal\nExec=true\nCategories=System;TerminalEmulator;\n", encoding="utf-8")
user_dir = tmp / "data/applications"
user_dir.mkdir(parents=True)
(user_dir / "gibeon-ocarina-loesungsbuch.desktop").write_text(
    "[Desktop Entry]\nType=Application\nName=Ocarina of Time Lösungsbuch\nExec=true\nCategories=Game;\n", encoding="utf-8")
# Darstellung ausprobieren: STARTMENUE_LOOK="accent=orange menuOpacity=90" (Akzent tönt das Startmenü)
LOOK = os.environ.get("STARTMENUE_LOOK", "")
if LOOK:
    (tmp / "cfg/creative-os").mkdir(parents=True, exist_ok=True)
    werte = {"design": "graphit", "accent": "blau", **dict(w.split("=", 1) for w in LOOK.split())}
    (tmp / "cfg/creative-os/look.conf").write_text("[Look]\n" + "".join(f"{k}={v}\n" for k, v in werte.items()))
sys.path.insert(0, str(ROOT / "shell"))

from PySide6.QtCore import QObject, QTimer, QUrl, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlPropertyMap  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402

QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
from creative_shell import config  # noqa: E402
from creative_shell.apps import AppModel  # noqa: E402


def _hell(path):
    """Wie im System (Aurora = helles Symbol-Design „CreativePorzellan“): Symbol umfärben."""
    import importlib.util
    import tempfile as _t
    spec = importlib.util.spec_from_file_location("porzellan_icons", ROOT / "theme/icons/porzellan-icons.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = Path(_t.gettempdir()) / "hell-symbole" / Path(path).name
    out.parent.mkdir(exist_ok=True)
    out.write_text(mod.recolor(Path(path).read_text(encoding="utf-8")), encoding="utf-8")
    return str(out)


class Icons(QObject):
    @Slot(str, result=str)
    def app(self, name):
        return self.url(name.replace("creative-", "").replace("gibeon-", ""))

    @Slot(str, result=str)
    def flat(self, name):
        """Wie im System (Taskleiste/Startmenü): Gibeon-Symbol ohne runde Fläche."""
        from creative_shell.icons import flat_svg
        stem = Path(name).stem
        for cand in (stem, "creative-" + stem, "gibeon-" + stem):
            hits = [p for p in ROOT.rglob(cand + ".svg") if ".git" not in p.parts and "icons-light" not in p.parts]
            if hits:
                return QUrl.fromLocalFile(_hell(flat_svg(str(hits[0])) or str(hits[0]))).toString()
        return self.app(name)

    @Slot(str, result=str)
    def url(self, name):
        p = ROOT / "shell/creative_shell/qml/Creative/icons" / f"{name}.svg"
        return QUrl.fromLocalFile(str(p)).toString() if p.exists() else ""


class Dummy(QObject):
    @Slot()
    def closePopups(self): pass

    @Slot(str)
    def addApp(self, d): pass

    @Slot()
    def refreshServer(self): pass

    @Slot()
    def refreshAvatar(self): pass

    @Slot()
    def lock(self): pass


# Systemsteuerung › Apps: „Magazin“ ist ausgeschaltet – darf in keiner Ansicht und in keiner Suche auftauchen
config.set_value("hiddenStartApps", ["creative-magazin.desktop"])
apps = AppModel([])
from creative_shell.apps import DESKTOP_ID  # noqa: E402


def ids():
    return [apps.data(apps.index(i, 0), DESKTOP_ID) for i in range(apps.rowCount())]


assert "creative-magazin.desktop" not in ids(), "ausgeschaltete App steht im Startmenü"
apps.filterText = "magazin"
assert "creative-magazin.desktop" not in ids(), "ausgeschaltete App erscheint in der Suche"
apps.filterText = ""
print("Ausgeschaltete App (Magazin) taucht nicht auf – auch nicht in der Suche")
view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
session = QQmlPropertyMap()
for k, v in {"userName": "Markus", "initials": "M", "avatar": "", "serverMode": False, "serverModeAvailable": False}.items():
    session.insert(k, v)
icons, dummy = Icons(), Dummy()
ctx = view.rootContext()
for name, obj in {"apps": apps, "iconFiles": icons, "shell": dummy, "shelf": dummy}.items():
    ctx.setContextProperty(name, obj)
ctx.setContextProperty("session", session)
menu_url = QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces/StartMenu.qml")).toString()
Path(tmp / "test.qml").write_text(f'''
import QtQuick
import Creative
Rectangle {{ width: 600; height: 720; color: Theme.ground
    property alias menu: ld.item
    Loader {{ id: ld; anchors.fill: parent; source: "{menu_url}" }} }}
''')
view.setSource(QUrl.fromLocalFile(str(tmp / "test.qml")))
errs = [e.toString() for e in view.errors()]
if errs:
    print("\n".join(errs))
    sys.exit(1)
view.resize(600, 720)
view.show()
# Startseite mit echtem Modell: ein paar Apps „zuletzt geöffnet“
import time  # noqa: E402
for i, d in enumerate(("creative-mail.desktop", "creative-notes.desktop", "steam.desktop", "creative-files.desktop")):
    if d in apps._by_id:
        u = dict(config.load().get("appUsage") or {})
        u[d] = [1.0, int(time.time()) - 600 * (i + 1) ** 2]
        config.set_value("appUsage", u)
apps.refreshStyle()
steps = [("start", "", ""), ("kategorien", "", ""), ("alphabet", "", ""), ("kacheln", "", ""), ("kacheln", "Kreativ und Medien", "")]
# Schnellstart unter der Suche in allen Entwürfen: STARTMENUE_SCHNELL=1
if os.environ.get("STARTMENUE_SCHNELL"):
    steps = [("kategorien", "", v) for v in ("symbole", "kacheln", "chips")]
failed = []


def step():
    if not steps:
        app.exit(1 if failed else 0)
        return
    style, cat, quick = steps.pop(0)
    menu = view.rootObject().property("menu")
    if style == "start":
        menu.setProperty("allApps", False)
        QTimer.singleShot(700, lambda: (view.grabWindow().save(str(OUT / (("farbe-" if LOOK else "") + "startmenue-startseite.png"))),
                                        print("Foto: Startseite", [p["name"] for p in apps.property("startPins")],
                                              [r["name"] for r in apps.property("recent")]), step()))
        return
    menu.setProperty("allApps", True)          # die Stile gelten für „Alle Apps“
    if quick:
        menu.setProperty("quickStyle", quick)
    config.set_value("startMenuStyle", style)
    apps.refreshStyle()
    apps.setCategory(cat)
    if apps.property("style") != style:
        failed.append(style)
    if "creative-magazin.desktop" in ids():
        failed.append(style + ": Magazin sichtbar")

    def shoot():
        name = f"startmenue-{style}{'-' + cat.split()[0].lower() if cat else ''}.png"
        if quick:
            name = f"schnellstart-{quick}.png"
        if LOOK:
            name = "farbe-" + name
        view.grabWindow().save(str(OUT / name))
        print("Foto:", name, "Kategorien:", apps.property("categories"))
        step()
    QTimer.singleShot(700, shoot)


QTimer.singleShot(500, step)
sys.exit(app.exec())
