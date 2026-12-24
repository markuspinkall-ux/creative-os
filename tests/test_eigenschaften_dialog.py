"""Eigenschaften-Dialog (Entwurf C): Vorschau links, Details und Rechte als Auswahlfelder rechts."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML_FILES = ROOT / "files" / "creative_files" / "qml"
QML_SHELL = ROOT / "shell" / "creative_shell" / "qml"

SKRIPT = textwrap.dedent('''
    import json, sys
    from PySide6.QtCore import QObject, Slot, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlEngine, QQmlComponent
    app = QGuiApplication(sys.argv)
    class FM(QObject):
        @Slot(str, int, result=bool)
        def setPermissions(self, p, m): return True
        @Slot(str)
        def copyPath(self, p): pass
        @Slot(str)
        def showInFolder(self, p): pass
    fm = FM()
    e = QQmlEngine(); e.addImportPath(sys.argv[1]); e.rootContext().setContextProperty("fm", fm)
    c = QQmlComponent(e)
    c.setData(b'import QtQuick\\nimport "."\\nPropertiesDialog {}',
              QUrl.fromLocalFile(sys.argv[2] + "/x.qml"))
    root = c.create()
    if root is None:
        print(json.dumps({"fehler": [x.toString() for x in c.errors()]})); sys.exit(1)
    d = root
    erg = {}
    def lauf(info, schritte):
        d.setProperty("info", info)
        aus = [d.property("mode")]
        for art, *arg in schritte:
            if art == "stufe":
                from PySide6.QtCore import QMetaObject, Q_ARG
                QMetaObject.invokeMethod(d, "setzeStufe", Q_ARG("QVariant", arg[0]), Q_ARG("QVariant", arg[1]))
            else:
                from PySide6.QtCore import QMetaObject, Q_ARG
                QMetaObject.invokeMethod(d, "setzeStartbar", Q_ARG("QVariant", arg[0]))
            aus.append(d.property("mode"))
        return aus
    datei = {"path": "/tmp/a.sh", "isDir": False, "mode": 0o644, "single": True}
    erg["datei"] = lauf(datei, [("stufe", 0, "Kein Zugriff"), ("start", True), ("stufe", 3, "Lesen und schreiben"),
                                ("start", False)])
    ordner = {"path": "/tmp/o", "isDir": True, "mode": 0o755, "single": True}
    erg["ordner"] = lauf(ordner, [("stufe", 0, "Kein Zugriff"), ("stufe", 3, "Lesen und schreiben"),
                                  ("stufe", 0, "Nur lesen")])
    print(json.dumps(erg))
''')


def test_rechte_logik_im_dialog():
    r = subprocess.run([sys.executable, "-c", SKRIPT, str(QML_SHELL), str(QML_FILES)], capture_output=True, text=True,
                       timeout=60, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert r.returncode == 0, r.stdout + r.stderr
    erg = json.loads(r.stdout.strip().splitlines()[-1])
    # Datei 644 → Alle: kein Zugriff (640) → startbar (Besitzer+Gruppe lesen: 750) → Gruppe rw (770) → nicht startbar (660)
    assert erg["datei"] == [0o644, 0o640, 0o750, 0o770, 0o660]
    # Ordner: Lesen schließt „hinein dürfen“ ein → 755 → 750 → 770 → 775
    assert erg["ordner"] == [0o755, 0o750, 0o770, 0o775]


def test_dialog_aufbau():
    q = (QML_FILES / "PropertiesDialog.qml").read_text(encoding="utf-8")
    for teil in ("CCombo {", "fm.showInFolder(", "fm.copyPath(", "Darf als Programm gestartet werden", "DETAILS", "RECHTE"):
        assert teil in q
    assert (QML_FILES / "CCombo.qml").is_file()


def test_backend_kurzer_ort_und_pfad(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "files"))
    sys.path.insert(0, str(ROOT / "shell"))
    from creative_files import backend
    monkeypatch.setattr(backend.Path, "home", classmethod(lambda cls: Path("/var/home/markus")))
    k = backend.FileManager._kurzer_ort if hasattr(backend, "FileManager") else None
    if k is None:
        k = next(getattr(c, "_kurzer_ort") for c in vars(backend).values() if hasattr(c, "_kurzer_ort"))
    assert k(Path("/var/home/markus/Bilder/Urlaub")) == "~/Bilder/Urlaub"
    assert k(Path("/var/home/markus")) == "~"
    assert k(Path("/var/home/markusx/a")) == "/var/home/markusx/a"
    assert k(Path("/mnt/Spiele")) == "/mnt/Spiele"
    quelle = (ROOT / "files" / "creative_files" / "backend.py").read_text(encoding="utf-8")
    assert "def copyPath" in quelle and "def showInFolder" in quelle and '" Byte)"' in quelle
    assert "pwd.getpwuid(st2.st_uid).pw_name" in quelle and "grp.getgrgid(st2.st_gid).gr_name" in quelle
