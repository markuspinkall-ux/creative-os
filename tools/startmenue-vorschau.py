"""Startmenü › Rechtsklick: angeheftete Apps nur in der Taskleiste lösen, Entfernen mit Nachfrage.
   QT_QPA_PLATFORM=offscreen python3 tools/startmenue-vorschau.py <ordner>"""
import sys
import time
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, QObject, QPoint, QPointF, Qt, QTimer, QUrl, Property, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuick import QQuickItem, QQuickView
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp")
OUT.mkdir(parents=True, exist_ok=True)
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)

ROWS = [("Dateien", "creative-files.desktop", "files", True), ("Mail", "creative-mail.desktop", "mail", False),
        ("Notes", "creative-notes.desktop", "notes", False), ("Pictures", "creative-pictures.desktop", "pictures", False),
        ("Steam", "steam.desktop", "games", True), ("Taschenrechner", "creative-calculator.desktop", "calculator", False)]
calls = []
autostart_on = set()


class Apps(QAbstractListModel):
    folderChanged = Signal()

    def rowCount(self, parent=QModelIndex()):
        return len(ROWS)

    def roleNames(self):
        return {i + 256: QByteArray(n.encode()) for i, n in enumerate(
            ["name", "icon", "desktopId", "letter", "comment", "isFolder", "folderIcons", "folderCount", "foreign", "kategorie"])}

    def data(self, index, role):
        n, d, ic, _p = ROWS[index.row()]
        return {256: n, 257: ic, 258: d, 259: n[0], 260: "", 261: False, 262: [], 263: 0, 264: False,
                265: "Büro"}.get(role)

    folder = Property(str, lambda self: "", notify=folderChanged)
    folderName = Property(str, lambda self: "", notify=folderChanged)
    filterText = Property(str, lambda self: "", lambda self, v: None, notify=folderChanged)

    style = Property(str, lambda self: "alphabet", notify=folderChanged)
    quickStyle = Property(str, lambda self: "chips", notify=folderChanged)

    @Slot(result=bool)
    def hasKids(self): return True

    @Slot(result=bool)
    def kannSortieren(self): return False

    @Slot(str, str, bool, result=bool)
    def einreihen(self, d, ziel, dahinter): calls.append(("einreihen", d, ziel, dahinter)); return True

    @Slot(str, result=bool)
    def isKidApp(self, d): return False

    @Slot(str, bool)
    def setKidApp(self, d, on): calls.append(("kind", d, on))

    @Slot(str, result=str)
    def quickId(self, key):
        return {"dateien": "creative-files.desktop", "terminal": "org.kde.konsole.desktop",
                "systemsteuerung": "creative-settings.desktop", "software": "creative-software.desktop"}.get(key, "")

    @Slot(str)
    def launchQuick(self, key): calls.append(("start", key))
    category = Property(str, lambda self: "", notify=folderChanged)
    categories = Property("QVariantList", lambda self: [], notify=folderChanged)

    @Slot()
    def refreshStyle(self): pass

    @Slot(str)
    def setCategory(self, c): pass

    @Slot()
    def closeFolder(self): pass

    @Slot(int, result=bool)
    def launchAt(self, i): return False

    @Slot(str, result=bool)
    def isPinned(self, d): return any(r[1] == d and r[3] for r in ROWS)

    @Slot(str, result=bool)
    def isAutostart(self, d): return d in autostart_on

    @Slot(str, bool)
    def setAutostart(self, d, on):
        calls.append(("autostart", d, on))
        (autostart_on.add if on else autostart_on.discard)(d)

    @Slot(str)
    def pin(self, d): calls.append(("pin", d))

    @Slot(str)
    def unpin(self, d): calls.append(("unpin", d))

    @Slot(str)
    def hideFromStartMenu(self, d): calls.append(("hide", d))

    # Startseite: Angeheftet und Zuletzt geöffnet
    startPins = Property("QVariantList", lambda self: [
        {"desktopId": d, "name": n, "icon": i} for n, d, i in (
            ("Dateien", "creative-files.desktop", "files"), ("Terminal", "org.kde.konsole.desktop", "terminal"),
            ("Systemsteuerung", "creative-settings.desktop", "settings"), ("Software", "creative-software.desktop", "store"),
            ("Mail", "creative-mail.desktop", "mail"), ("Notes", "creative-notes.desktop", "notes"),
            ("Steam", "steam.desktop", "games"), ("Taschenrechner", "creative-calculator.desktop", "calculator"))],
        notify=folderChanged)
    recent = Property("QVariantList", lambda self: [
        {"desktopId": d, "name": n, "icon": i, "when": int(time.time()) - age} for n, d, i, age in (
            ("Mail", "creative-mail.desktop", "mail", 120), ("Notes", "creative-notes.desktop", "notes", 2400),
            ("Steam", "steam.desktop", "games", 7200), ("Taschenrechner", "creative-calculator.desktop", "calculator", 100000))],
        notify=folderChanged)

    @Slot(str, result=bool)
    def isStartPinned(self, d): return d != "creative-pictures.desktop"

    @Slot(str)
    def pinStart(self, d): calls.append(("startPin", d))

    @Slot(str)
    def unpinStart(self, d): calls.append(("startUnpin", d))

    @Slot(str)
    def launch(self, d): calls.append(("launch", d))


class Ki(QObject):
    @Slot(str, str)
    def openChat(self, screen, text): calls.append(("ki", text))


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
        return self.url(name)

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
    def addApp(self, d): calls.append(("ablage", d))

    @Slot()
    def refreshServer(self): pass

    @Slot()
    def refreshAvatar(self): pass

    @Slot()
    def lock(self): pass


view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
apps, icons, dummy = Apps(), Icons(), Dummy()
session = QQmlPropertyMap()
for k, v in {"userName": "Markus", "initials": "M", "avatar": "", "serverMode": False, "serverModeAvailable": False}.items():
    session.insert(k, v)
ctx = view.rootContext()
for name, obj in {"apps": apps, "iconFiles": icons, "shell": dummy, "shelf": dummy}.items():
    ctx.setContextProperty(name, obj)
ctx.setContextProperty("session", session)
ki = Ki()
ctx.setContextProperty("kiHelper", ki)
menu_url = QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces/StartMenu.qml")).toString()
Path("/tmp/startmenue-test.qml").write_text(f'''
import QtQuick
import Creative
Rectangle {{
    width: 600; height: 760; color: Theme.ground
    Loader {{ anchors.fill: parent; source: "{menu_url}" }}
}}
''')
view.setSource(QUrl.fromLocalFile("/tmp/startmenue-test.qml"))
errors = [e.toString() for e in view.errors()]
view.resize(600, 760)
view.show()
ok = []


def items(root=None):
    """Alle sichtbaren Kinder (auch ListView-Delegates, die keinen QObject-Elternteil haben)."""
    root = root or view.rootObject()
    for child in root.childItems():
        yield child
        yield from items(child)


def find(name):
    return next((it for it in items() if it.objectName() == name and it.isVisible()), None) \
        or next((it for it in items() if it.objectName() == name), None)


def click_item(item):
    p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))


def row_point(text):
    for it in items():
        if it.property("text") == text and it.isVisible():
            p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
            return QPoint(int(p.x()), int(p.y()))
    raise SystemExit(f"Zeile {text} nicht gefunden")


def shot(name):
    view.grabWindow().save(str(OUT / name))
    print("Foto:", OUT / name)


def step():
    try:
        # 0) Startseite: Angeheftet + Zuletzt geöffnet, Rechtsklick „Vom Start lösen“, dann „Alle Apps“
        home = find("startHome")
        assert home and home.isVisible(), "Startseite fehlt"
        assert find("startPins").property("count") == 8, find("startPins").property("count")
        assert find("startRecent").property("count") == 4
        shot("startmenue-start.png")
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, row_point("Software"))
        QTest.qWait(300)
        sp = find("startPinRow")
        assert sp and sp.isVisible() and sp.property("label") == "Vom Start lösen", sp and sp.property("label")
        shot("startmenue-start-rechtsklick.png")
        click_item(sp)
        QTest.qWait(200)
        assert calls == [("startUnpin", "creative-software.desktop")], calls
        click_item(find("startPins").childItems()[0].childItems()[0])     # erste Kachel: Dateien
        QTest.qWait(200)
        assert calls[-1] == ("launch", "creative-files.desktop"), calls
        calls.clear()
        ok.append("Startseite: Angeheftet, Zuletzt geöffnet, vom Start lösen, Start per Klick")
        # 0b) Suche: „AI fragen“ schickt die Frage an die Gibeon KI
        search = next(it for it in items() if it.property("placeholderText") == "In Gibeon OS suchen oder AI fragen…")
        search.setProperty("text", "Wie wird das Wetter morgen?")
        QTest.qWait(300)
        shot("startmenue-ai.png")
        ai = next(it for it in items() if it.property("text") == "AI fragen" and it.isVisible())
        click_item(ai.parentItem())
        QTest.qWait(200)
        assert calls == [("ki", "Wie wird das Wetter morgen?")], calls
        calls.clear()
        search.setProperty("text", "")
        QTest.qWait(200)
        ok.append("„AI fragen“ öffnet den KI-Chat mit der Frage")
        click_item(find("allAppsButton"))
        QTest.qWait(400)
        assert not find("startHome").isVisible(), "„Alle Apps“ zeigt die Liste nicht"
        shot("startmenue-alle-apps.png")
        # 1) angeheftete App: kein „lösen“ im Startmenü
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, row_point("Steam"))
        QTest.qWait(300)
        pin = find("pinRow")
        assert pin and pin.isVisible() and pin.property("active") is False, "angeheftete App lässt sich im Startmenü lösen"
        assert pin.property("label") == "In der Taskleiste angeheftet", pin.property("label")
        click_item(pin)
        QTest.qWait(100)
        assert not any(c[0] == "unpin" for c in calls), calls
        ok.append("angeheftete App nur in der Taskleiste lösbar")
        shot("startmenue-angeheftet.png")
        # 2) nicht angeheftet: anheften geht
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, row_point("Notes"))
        QTest.qWait(300)
        assert find("pinRow").property("active") is True
        # 2b) Autostart: an und wieder aus
        auto = find("autostartRow")
        assert auto and auto.isVisible() and "Beim Anmelden starten" in auto.property("label"), auto.property("label")
        shot("startmenue-autostart.png")
        click_item(auto)
        QTest.qWait(200)
        assert calls == [("autostart", "creative-notes.desktop", True)], calls
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, row_point("Notes"))
        QTest.qWait(300)
        assert "ausschalten" in find("autostartRow").property("label"), find("autostartRow").property("label")
        click_item(find("autostartRow"))
        QTest.qWait(200)
        assert calls[-1] == ("autostart", "creative-notes.desktop", False), calls
        calls.clear()
        ok.append("Autostart per Rechtsklick an und aus")
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, row_point("Notes"))
        QTest.qWait(300)
        # 3) Entfernen fragt nach
        click_item(find("hideRow"))
        QTest.qWait(300)
        assert not calls, f"ohne Nachfrage entfernt: {calls}"
        assert find("hideConfirm").isVisible(), "keine Nachfrage"
        shot("startmenue-nachfrage.png")
        click_item(find("hideCancel"))
        QTest.qWait(200)
        assert not calls, calls
        ok.append("Abbrechen entfernt nichts")
        click_item(find("hideRow"))
        QTest.qWait(300)
        click_item(find("hideConfirm"))
        QTest.qWait(200)
        assert calls == [("hide", "creative-notes.desktop")], calls
        ok.append("Entfernen nach Bestätigung")
        # 4) Schnellstart: Rechtsklick auf „Terminal“ – Taskleiste und Ablage gehen, Entfernen gibt es dort nicht
        calls.clear()
        term = find("quick-terminal")
        assert term and term.isVisible(), "Schnellstart „Terminal“ fehlt"
        p = term.mapToScene(QPointF(term.width() / 2, term.height() / 2))
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))
        QTest.qWait(300)
        assert find("pinRow").isVisible() and find("pinRow").property("active") is True, "anheften fehlt"
        assert not find("hideRow").isVisible(), "„Aus Startmenü entfernen“ beim Schnellstart"
        shot("startmenue-schnellstart-rechtsklick.png")
        click_item(find("shelfRow"))
        QTest.qWait(200)
        assert calls == [("ablage", "org.kde.konsole.desktop")], calls
        QTest.mouseClick(view, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))
        QTest.qWait(300)
        click_item(find("pinRow"))
        QTest.qWait(200)
        assert calls[-1] == ("pin", "org.kde.konsole.desktop"), calls
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(p.x()), int(p.y())))
        QTest.qWait(200)
        assert calls[-1] == ("start", "terminal"), calls
        ok.append("Schnellstart: Rechtsklick an Taskleiste und Ablage, Linksklick startet")
        print("\n".join("✓ " + o for o in ok))
        print("Startmenü-Rechtsklick: alles in Ordnung")
        app.exit(0)
    except BaseException as e:  # noqa: BLE001
        print("FEHLER:", e)
        shot("startmenue-fehler.png")
        app.exit(1)


if errors:
    print("\n".join(errors))
QTimer.singleShot(1500, step)
sys.exit(app.exec())
