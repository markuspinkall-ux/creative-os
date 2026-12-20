"""Taskleiste mit mehreren Monitoren: Programm auf Monitor A, Klick auf sein Symbol auf Monitor B
holt das Fenster nach B (statt nichts zu tun oder ein zweites Fenster zu starten)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
pytest.importorskip("PySide6")

from creative_shell.tasks import TaskModel  # noqa: E402


class FakeApps:
    pinned = [{"desktopId": "creative-browser.desktop", "name": "Browser", "match": []}]

    def __init__(self):
        self.launched, self.used = [], []

    def lookup(self, _d):
        return None

    def launch(self, d):
        self.launched.append(d)

    def noteUse(self, d):
        self.used.append(d)

    class _Sig:
        def connect(self, *_):
            pass
    pinnedChanged = _Sig()


class FakeKWin:
    def __init__(self):
        self.calls = []

    def activate(self, i):
        self.calls.append(("activate", i))

    def minimize(self, i):
        self.calls.append(("minimize", i))

    def bring_to_output(self, i, out):
        self.calls.append(("hierher", i, out))


def _model(windows):
    apps, kwin = FakeApps(), FakeKWin()
    m = TaskModel(apps, kwin)
    m._windows = windows
    return m, apps, kwin


def test_minimiert_auf_anderem_monitor_wird_hergeholt():
    m, apps, kwin = _model([{"id": "w1", "app": "creative-files", "output": "DP-1", "minimized": True, "z": 3}])
    m.activate("HDMI-A-1", "creative-files", "creative-files.desktop")
    assert kwin.calls == [("hierher", "w1", "HDMI-A-1")]
    assert apps.launched == []


def test_browser_auf_anderem_monitor_oeffnet_neues_fenster(monkeypatch):
    gestartet = []
    import creative_shell.runner as runner
    monkeypatch.setattr(runner, "spawn_detached", lambda args: gestartet.append(args) or True)
    m, apps, kwin = _model([{"id": "w1", "app": "creative-browser", "output": "DP-1", "z": 3}])
    m.activate("HDMI-A-1", "creative-browser", "creative-browser.desktop")
    assert gestartet == [["creative-browser", "--neues-fenster"]]
    assert kwin.calls == []


def test_nicht_gestartet_startet():
    m, apps, kwin = _model([])
    m.activate("HDMI-A-1", "creative-browser", "creative-browser.desktop")
    assert apps.launched == ["creative-browser.desktop"] and kwin.calls == []


def test_eigener_monitor_wie_bisher():
    m, apps, kwin = _model([{"id": "w1", "app": "creative-browser", "output": "HDMI-A-1", "minimized": True}])
    m.activate("HDMI-A-1", "creative-browser", "creative-browser.desktop")
    assert kwin.calls == [("activate", "w1")]


def test_kwin_skript_nutzt_sendClientToScreen():
    src = (ROOT / "shell/creative_shell/kwin.py").read_text(encoding="utf-8")
    assert "sendClientToScreen" in src and "def bring_to_output" in src
