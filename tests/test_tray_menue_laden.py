"""Tray-Menü: kein endloses „Wird geladen …“, Discord-Titel und „Stumm“ direkt von Gibeon."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


def test_titel_von_electron():
    from creative_shell.sni import schoener_titel
    assert schoener_titel("Discord_status_icon_1") == "Discord"
    assert schoener_titel("", "chrome_status_icon_2") == "chrome"
    assert schoener_titel("Steam") == "Steam"


def _menue(monkeypatch, antworten):
    from PySide6.QtCore import QTimer
    from creative_shell import sni
    t = sni.TrayItems.__new__(sni.TrayItems)
    sni.QObject.__init__(t)
    t._items = {"k": {"key": "k", "service": ":1.5", "menu": "/m", "id": "Discord_status_icon_1", "title": "Discord"}}
    t._menu, t._menu_key, t._menu_fertig = [], "", True
    aufrufe = []

    def busctl(args, cb=None):
        aufrufe.append(args[4] if len(args) > 4 else args)
        if cb:
            if "GetLayout" in args:
                code, out = antworten.pop(0) if antworten else (1, "")
                cb(code, out, "")
            else:
                cb(0, "", "")
    t._busctl = busctl
    monkeypatch.setattr(QTimer, "singleShot", staticmethod(lambda _ms, f: f()))
    return t, aufrufe


def test_kein_endloses_laden(monkeypatch):
    t, aufrufe = _menue(monkeypatch, [(1, ""), (1, ""), (1, "")])
    t.loadMenu("k")
    assert aufrufe.count("GetLayout") == 3 and t.menuLaedt is False and t.menu == []


def test_menue_kommt_und_stumm_nicht_doppelt(monkeypatch):
    def eintrag(i, label):
        return {"type": "(ia{sv}av)", "data": [i, {"label": {"type": "s", "data": label}}, []]}
    layout = {"type": "(ia{sv}av)", "data": [0, {}, [eintrag(1, "Discord öffnen"), eintrag(2, "Stumm (kein Ton, auch kein Sprachchat)")]]}
    out = json.dumps({"type": "u(ia{sv}av)", "data": [1, layout]})
    t, _ = _menue(monkeypatch, [(0, out)])
    t.loadMenu("k")
    assert [e["label"] for e in t.menu] == ["Discord öffnen"] and t.menuLaedt is False and t.menuIstDiscord


def test_qml_zeigt_stumm_fuer_discord():
    q = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "TrayAppMenu.qml").read_text(encoding="utf-8")
    assert "visible: trayApps.menuIstDiscord" in q and 'notices.setTonAus("discord", !discordStumm.an)' in q
    assert "trayApps.menuHasItems && trayApps.menuLaedt" in q
