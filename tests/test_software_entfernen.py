"""Systemsteuerung › Software entfernen: Flatpak-Apps und zusätzliche Systempakete lesen."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _modul():
    src = (ROOT / "settings/creative_settings/software_entfernen.py").read_text(encoding="utf-8")
    src = src.split("\nclass ")[0].replace("from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot", "")
    ns = {"QUrl": type("U", (), {"fromLocalFile": staticmethod(lambda p: type("X", (), {"toString": lambda s: "file://" + p})())})}
    exec(compile(src, "software_entfernen", "exec"), ns)
    return ns


def test_flatpak_liste():
    ns = _modul()
    rows = ns["flatpak_rows"]("com.discordapp.Discord\tDiscord\t0.0.80\tuser\t312,4 MB\norg.gimp.GIMP\tGIMP\t3.0.6\tsystem\t421 MB\n\n")
    assert [(r["id"], r["scope"], r["kind"]) for r in rows] == [("com.discordapp.Discord", "user", "flatpak"),
                                                                ("org.gimp.GIMP", "system", "flatpak")]
    assert rows[0]["size"] == "312,4 MB" and "nur für dich" in rows[0]["source"]


def test_systempakete():
    ns = _modul()
    status = {"deployments": [
        {"booted": True, "timestamp": 10, "requested-packages": ["htop", "nmap"]},
        {"booted": False, "timestamp": 20, "requested-packages": ["htop"]},     # schon entfernt, wartet auf Neustart
    ]}
    rows = ns["paket_rows"](json.dumps(status))
    assert [r["id"] for r in rows] == ["htop"]
    assert ns["paket_rows"]("kaputt") == []


def test_seite_eingebunden():
    main = (ROOT / "settings/creative_settings/qml/Main.qml").read_text(encoding="utf-8")
    assert 'key: "software-entfernen"' in main and 'file: "RemovePage.qml"' in main
    page = (ROOT / "settings/creative_settings/qml/pages/RemovePage.qml").read_text(encoding="utf-8")
    assert "softwareRemoval.remove(" in page and "ConfirmDialog" in page
