"""Dateien › Geräte › Server hinzufügen – echt gegen einen SFTP-Server auf diesem Rechner.

   Erwartet: Benutzer SERVER_USER mit Passwort SERVER_PASS, sshd auf localhost:22, eine laufende
   D-Bus-Sitzung mit gvfs (dbus-run-session). Ohne diese Umgebung werden nur die Fotos gemacht.
   QT_QPA_PLATFORM=offscreen python3 tools/dateien-server-test.py [fotoordner]"""
import os
import stat
import sys
import tempfile
from pathlib import Path

# HOME bleibt (gvfsd-sftp liest ~/.ssh/known_hosts des echten Kontos); Einstellungen getrennt
home = Path(tempfile.mkdtemp())
os.environ["XDG_CONFIG_HOME"] = str(home / ".config")
os.environ["XDG_DATA_HOME"] = str(home / ".local" / "share")

fotos = Path(sys.argv[1]) if len(sys.argv) > 1 else None
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "files"))
USER = os.environ.get("SERVER_USER", "")
PASS = os.environ.get("SERVER_PASS", "")
SERVER_HOME = Path(os.environ.get("SERVER_HOME", f"/home/{USER}")) if USER else None

from PySide6.QtCore import QMetaObject, QPoint, QPointF, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
from creative_files import serververbindungen  # noqa: E402
from creative_files.backend import FileManager  # noqa: E402

# Kein Schlüsselbund auf dem Prüfrechner: Passwort im Speicher halten
_pw = {}
serververbindungen.passwort_speichern = lambda v, pw: _pw.__setitem__(v["id"], pw)
serververbindungen.passwort = lambda v: _pw.get(v["id"], "")
serververbindungen.passwort_vergessen = lambda v: _pw.pop(v["id"], None)

engine = QQmlApplicationEngine()
engine.addImportPath(str(root / "shell" / "creative_shell" / "qml"))
fm = FileManager(None)
engine.rootContext().setContextProperty("fm", fm)
engine.load(QUrl.fromLocalFile(str(root / "files" / "creative_files" / "qml" / "Main.qml")))
assert engine.rootObjects(), "Main.qml lädt nicht"
win = engine.rootObjects()[0]
win.resize(1100, 700)
win.show()
fehler = []
ergebnis = {}
fm.serverResult.connect(lambda ok, text: ergebnis.update(ok=ok, text=text))


def items(node):
    for child in node.childItems():
        yield child
        yield from items(child)


def alle():
    return items(win.contentItem().parentItem() or win.contentItem())


def find(text=None, name=None):
    for it in alle():
        try:
            if ((text is not None and it.property("text") == text) or (name and it.objectName() == name)) \
                    and it.isVisible() and it.width() > 0:
                return it
        except RuntimeError:
            pass
    return None


def click(text):
    it = find(text)
    assert it is not None, f"„{text}“ nicht gefunden"
    p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
    print(f"Klick auf „{text}“")
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y())))


def setze(name, wert):
    it = find(name=name)
    assert it is not None, f"Feld {name} fehlt"
    it.setProperty("text", wert)


def shot(name):
    if fotos:
        fotos.mkdir(parents=True, exist_ok=True)
        win.grabWindow().save(str(fotos / name))


steps = []


def step(wait=900):
    def deco(fn):
        steps.append((fn, wait))
        return fn
    return deco


@step()
def dieser_pc():
    fm.openPage("pc")


@step()
def oeffnen():
    shot("1-dieser-pc.png")
    click("Server hinzufügen")


@step()
def ausfuellen():
    setze("hostField", "localhost")
    setze("userField", USER or "anna")
    setze("passField", PASS or "geheim")
    setze("nameField", "Mein Webspace")
    setze("folderField", "www")
    shot("2-server-hinzufuegen.png")
    if not USER:
        print("Ohne Testserver: nur Fotos")
        steps.clear()
        steps.append((lambda: app.exit(0), 100))
        return
    click("Verbinden")


@step(wait=500)
def warten():
    # bis zu 45 s auf das Ergebnis der Anmeldung warten
    for _ in range(90):
        if ergebnis:
            break
        QTest.qWait(500)


@step()
def verbunden():
    shot("3-verbunden.png")
    if not ergebnis.get("ok"):
        fehler.append(f"Verbinden fehlgeschlagen: {ergebnis}")
        return
    if "gvfs" not in fm._path:
        fehler.append(f"Nicht im Server-Ordner: {fm._path}")
    print("Ordner:", fm._path)


@step()
def ziehen():
    # Hineinziehen = Kopieren in den Ordner; dasselbe wie Ablegen per Maus
    quelle = home / "hallo.txt"
    quelle.write_text("Hallo Server")
    fm.dropUrls([QUrl.fromLocalFile(str(quelle)).toString()], fm._path, "copy")


@step(wait=2500)
def angekommen():
    fm.refresh()
    ziel = SERVER_HOME / "www" / "hallo.txt"
    if not ziel.exists() or ziel.read_text() != "Hallo Server":
        fehler.append(f"Datei nicht auf dem Server: {ziel}")
    else:
        print("Datei liegt auf dem Server")


@step()
def rechte():
    shot("4-datei-auf-server.png")
    pfad = str(Path(fm._path) / "hallo.txt")
    ok = fm.setPermissions(pfad, 0o640)
    mode = stat.S_IMODE((SERVER_HOME / "www" / "hallo.txt").stat().st_mode)
    if not ok or mode != 0o640:
        fehler.append(f"Rechte nicht gesetzt: {oct(mode)}")
    else:
        print("Rechte 640 gesetzt")


@step(wait=1500)
def eigenschaften_oeffnen():
    fm.selectAll()
    QTest.qWait(300)
    QMetaObject.invokeMethod(win, "properties")


@step(wait=1500)
def eigenschaften():
    shot("5-rechte.png")
    QTest.keyClick(win, Qt.Key_Escape)
    fm.refresh()
    QTest.qWait(800)
    fm.selectAll()
    print("Auswahl zum Löschen:", fm.property("selectedCount"))
    fm.deleteSelection()


@step(wait=2500)
def geloescht():
    if (SERVER_HOME / "www" / "hallo.txt").exists():
        fehler.append("Löschen auf dem Server fehlgeschlagen")
    else:
        print("Löschen auf dem Server: ok")
    fm.openPage("pc")


@step(wait=1500)
def trennen():
    shot("6-geraete-verbunden.png")
    idx = next(i for i, d in enumerate(fm.property("drives")) if d.get("remote"))
    fm.ejectDrive(idx)


@step(wait=4000)
def ende():
    shot("7-getrennt.png")
    v = serververbindungen.laden()
    if not v or serververbindungen.pfad(v[0]):
        fehler.append("Trennen fehlgeschlagen")
    print("FEHLER:\n  " + "\n  ".join(fehler) if fehler else "Server im Dateimanager: alles in Ordnung")
    app.exit(1 if fehler else 0)


def run_next():
    if steps:
        fn, wait = steps.pop(0)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            fehler.append(f"{fn.__name__}: {e}")
        QTimer.singleShot(wait, run_next)


QTimer.singleShot(1500, run_next)
QTimer.singleShot(90000, lambda: (print("FEHLER: Zeitüberschreitung", fehler), app.exit(2)))
sys.exit(app.exec())
