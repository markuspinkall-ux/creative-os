"""Tray-Kapsel in der Taskleiste (auf- und zuklappbar) und Papierkorb dahinter."""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML = ROOT / "shell" / "creative_shell" / "qml"
sys.path.insert(0, str(ROOT / "shell"))


def test_taskleiste_nutzt_kapsel():
    bar = (QML / "surfaces" / "Taskbar.qml").read_text()
    assert "TrayKapsel {" in bar and "trayZeigen: shell.trayInTaskbar" in bar
    assert "\n            TrayIcons {" not in bar


def test_zustand_wird_gemerkt():
    from creative_shell import config
    assert config.DEFAULTS["trayOffen"] is False
    main = (ROOT / "shell" / "creative_shell" / "__main__.py").read_text()
    assert "def setTrayOffen" in main and 'config.set_value("trayOffen"' in main


def test_wegwerfen_nur_lokale_dateien(tmp_path, monkeypatch):
    from creative_shell import trash
    aufrufe = []
    modell = trash.TrashModel.__new__(trash.TrashModel)

    class Lauf:
        def run(self, args, callback=None, **kw):
            aufrufe.append(args)

    modell._run = Lauf()
    datei = tmp_path / "alt.png"
    datei.write_bytes(b"x")
    trash.TrashModel.wegwerfen(modell, [datei.as_uri(), "https://example.org/x", (tmp_path / "fehlt").as_uri()])
    assert aufrufe == [["gio", "trash", "--", str(datei)]]
    aufrufe.clear()
    trash.TrashModel.wegwerfen(modell, ["https://example.org/x"])
    assert aufrufe == []


SKRIPT = textwrap.dedent('''
    import json, sys
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlEngine, QQmlComponent
    app = QGuiApplication(sys.argv)
    qml, offen, unread, korb = sys.argv[1], sys.argv[2] == "1", int(sys.argv[3]), int(sys.argv[4])
    e = QQmlEngine()
    e.addImportPath(qml)
    ctx = e.rootContext()
    werte = {
        "shell": {"trayOffen": offen, "trashMenuOpenOn": "", "quickPanelOpenOn": "", "panelFocus": "",
                  "noticesOpenOn": "", "messengerOpenOn": "", "trayInTaskbar": True},
        "messenger": {"available": True, "unread": 0, "requests": [], "connected": True, "dnd": False},
        "notices": {"unread": unread, "dnd": False},
        "network": {"wired": False, "connected": True},
        "audioOutput": {"muted": False, "value": 50},
        "printers": {"available": False, "attention": False},
        "trayApps": {"items": [{"key": "a", "creative": "discord", "icon": "", "title": "A"}]},
        "broadcast": {"available": False, "active": False, "cameraInUse": False, "tooltip": ""},
        "deckTray": {"available": False, "connected": False, "tooltip": ""},
        "bluetooth": {"powered": True},
        "trash": {"full": korb > 0, "count": korb},
    }
    for k, v in werte.items():
        ctx.setContextProperty(k, v)
    c = QQmlComponent(e)
    c.setData(b'import QtQuick\\nimport "surfaces"\\nTrayKapsel { screenName: "x" }', QUrl.fromLocalFile(qml + "/x.qml"))
    o = c.create()
    if o is None:
        print(json.dumps({"fehler": [x.toString() for x in c.errors()]})); sys.exit(1)
    k = o.findChild(object, "trayKapsel"); p = o.findChild(object, "papierkorb")
    m = o.property("mini"); m = m.toVariant() if hasattr(m, "toVariant") else m
    print(json.dumps({"mini": m, "alle": o.property("alleSymbole"),
                      "kapsel": k.property("width"), "korb": p.property("width"),
                      "offen": o.property("offen")}))
''')


def _zeichne(offen, unread=0, korb=0):
    r = subprocess.run([sys.executable, "-c", SKRIPT, str(QML), "1" if offen else "0", str(unread), str(korb)],
                       capture_output=True, text=True, timeout=60,
                       env={"QT_QPA_PLATFORM": "offscreen", "PATH": "/usr/bin:/bin",
                            "PYTHONPATH": str(ROOT / "shell")})
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_kapsel_zu_und_auf():
    zu = _zeichne(False)
    assert zu["mini"] == ["wifi", "volume", "bell"]
    assert zu["alle"] == 7                      # Netz, Ton, BT, DE, Glocke, Messenger, eine App
    auf = _zeichne(True)
    assert auf["offen"] is True
    assert 60 < zu["kapsel"] < 140 < auf["kapsel"]      # zugeklappt klein, aufgeklappt breit


def test_neues_rueckt_nach_vorn_und_korb_zaehlt():
    r = _zeichne(False, unread=2, korb=3)
    assert r["mini"][0] == "bell" and len(r["mini"]) == 3
    leer = _zeichne(False)
    assert leer["korb"] == 36 and r["korb"] > 36
