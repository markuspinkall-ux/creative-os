"""Taskleiste: Symbole per Ziehen umsortieren."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


class _Apps:
    def __init__(self, ids):
        self.pinned = [{"desktopId": i, "name": i, "icon": ""} for i in ids]
        self.bewegt = []

    def lookup(self, desktop_id):
        return {"desktopId": desktop_id, "name": desktop_id, "icon": ""}

    def movePin(self, desktop_id, index):
        self.bewegt.append((desktop_id, index))
        ids = [p["desktopId"] for p in self.pinned]
        ids.remove(desktop_id)
        ids.insert(index, desktop_id)
        self.pinned = [{"desktopId": i, "name": i, "icon": ""} for i in ids]


def _modell(monkeypatch, tmp_path, fenster):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from creative_shell import tasks
    monkeypatch.setattr(tasks, "tile_available", lambda _n: False)
    m = tasks.TaskModel.__new__(tasks.TaskModel)
    tasks.QObject.__init__(m)
    m._apps = _Apps(["creative-browser.desktop", "discord.desktop", "creative-files.desktop"])
    m._windows = fenster
    m._badges = {}
    m._reihenfolge = []
    m._revision = 0
    m._window_key = lambda w: w.get("key")
    return m


def test_angeheftete_dauerhaft_umsortieren(monkeypatch, tmp_path):
    from creative_shell import config
    m = _modell(monkeypatch, tmp_path, [])
    config.set_value("taskbarSortByUse", True)
    browser = m._items("DP-1")[0]["key"]
    m.verschieben("DP-1", browser, 2)                         # Browser ganz nach hinten
    assert m._apps.bewegt == [("creative-browser.desktop", 2)]
    assert config.load()["taskbarSortByUse"] is False         # eigene Ordnung bleibt beim nächsten Start
    m.verschieben("DP-1", m._items("DP-1")[0]["key"], 9)      # über das Ende hinaus: bleibt bei den angehefteten
    assert m._apps.bewegt[-1][1] == 2


def test_laufende_nur_unter_sich_und_bis_zum_abmelden(monkeypatch, tmp_path):
    fenster = [{"id": 1, "key": "steam", "output": "DP-1"}, {"id": 2, "key": "gimp", "output": "DP-1"},
               {"id": 3, "key": "vlc", "output": "DP-1"}]
    m = _modell(monkeypatch, tmp_path, fenster)
    keys = [i["key"] for i in m._items("DP-1")]
    assert keys[3:] == ["steam", "gimp", "vlc"]
    m.verschieben("DP-1", "vlc", 0)                           # nach ganz vorn gezogen: bleibt hinter den angehefteten
    assert [i["key"] for i in m._items("DP-1")][3:] == ["vlc", "steam", "gimp"]
    assert m._apps.bewegt == [] and m._revision == 1
    m._windows.append({"id": 4, "key": "obs", "output": "DP-1"})   # neue kommen hinten dazu
    assert [i["key"] for i in m._items("DP-1")][3:] == ["vlc", "steam", "gimp", "obs"]


SKRIPT = textwrap.dedent(r"""
    import json, sys
    from PySide6.QtCore import QUrl, QPoint, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuick import QQuickView
    from PySide6.QtTest import QTest
    app = QGuiApplication(sys.argv)
    v = QQuickView()
    v.engine().addImportPath(sys.argv[1])
    v.setSource(QUrl.fromLocalFile(sys.argv[2]))
    for e in v.errors(): print("QML", e.toString())
    v.resize(300, 60); v.show(); QTest.qWaitForWindowExposed(v)
    r = v.rootObject()
    # 1) kurzer Klick → clicked, kein Ziehen
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(20, 30)); QTest.qWait(50)
    # 2) ziehen → kein clicked, Ziehen aktiv, Ziel gemeldet
    QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, QPoint(20, 30))
    for x in range(22, 140, 6):
        QTest.mouseMove(v, QPoint(x, 31)); QTest.qWait(10)
    aktiv = r.property("warAktiv")
    QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, QPoint(140, 31)); QTest.qWait(50)
    print(json.dumps({"klicks": r.property("klicks"), "aktiv": aktiv, "weg": r.property("weg")}))
""")

HARNESS = """
import QtQuick
import Creative
Item {
    width: 300; height: 60
    property int klicks: 0
    property bool warAktiv: false
    property real weg: 0
    TaskButton {
        id: knopf
        x: 0; y: 10
        themeIcon: "x"
        onClicked: parent.klicks++
        DragHandler {
            target: null
            yAxis.enabled: false
            acceptedButtons: Qt.LeftButton
            dragThreshold: 10
            onActiveChanged: if (active) parent.parent.warAktiv = true
            onActiveTranslationChanged: if (active) parent.parent.weg = activeTranslation.x
        }
    }
}
"""


def test_ziehen_und_klicken_vertragen_sich(tmp_path):
    datei = tmp_path / "Harness.qml"
    datei.write_text(HARNESS, encoding="utf-8")
    r = subprocess.run([sys.executable, "-c", SKRIPT, str(ROOT / "shell" / "creative_shell" / "qml"), str(datei)],
                       capture_output=True, text=True, timeout=60, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert r.returncode == 0, r.stdout + r.stderr
    erg = json.loads(r.stdout.strip().splitlines()[-1])
    assert erg["klicks"] == 1          # nur der kurze Klick – das Ziehen löst keinen Klick aus
    assert erg["aktiv"] is True and erg["weg"] > 60


def test_taskleiste_nutzt_ziehen():
    q = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "Taskbar.qml").read_text(encoding="utf-8")
    assert "DragHandler" in q and "tasks.verschieben(root.screenName, knopf.modelData.key, ziel)" in q
    assert "function zielBei(x, vonIndex)" in q
