"""Startmenü: Eintrag gedrückt halten und innerhalb seiner Kategorie verschieben – die Reihenfolge bleibt gespeichert."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
pytest.importorskip("PySide6")
from creative_shell import apps, config, startlayout  # noqa: E402


def test_layout_einreihen():
    lay = startlayout.leer()
    startlayout.einreihen(lay, "Spiele", ["a", "b", "c"], "c", "a")
    assert lay["reihenfolge"]["Spiele"] == ["c", "a", "b"]
    startlayout.einreihen(lay, "Spiele", ["c", "a", "b"], "c", "b", dahinter=True)
    assert lay["reihenfolge"]["Spiele"] == ["a", "b", "c"]
    assert startlayout.rang(lay, "Spiele", "b") == 1 and startlayout.rang(lay, "Büro", "b") is None
    with pytest.raises(ValueError):
        startlayout.einreihen(lay, "Spiele", ["a", "b"], "a", "x")
    # kaputte Werte fallen beim Laden weg, doppelte Einträge auch
    assert startlayout.lade({"reihenfolge": {"A": ["x", "x", 3], "B": "quatsch", 4: []}})["reihenfolge"] == {"A": ["x"]}


def _modell(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "sys"))
    d = tmp_path / "sys" / "applications"
    d.mkdir(parents=True, exist_ok=True)
    for did, name, cat in (("x-steam.desktop", "Steam", "Game"), ("x-retro.desktop", "RetroArch", "Game"),
                           ("x-heroic.desktop", "Heroic", "Game"), ("x-gimp.desktop", "GIMP", "Graphics")):
        (d / did).write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\nCategories={cat};\n",
                             encoding="utf-8")
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    return apps.AppModel([])


def _namen(m, kat):
    return [m.data(m.index(i, 0), apps.NAME) for i in range(m.rowCount())
            if m.data(m.index(i, 0), apps.KATEGORIE) == kat]


def test_verschieben_und_merken(tmp_path, monkeypatch):
    m = _modell(tmp_path, monkeypatch)
    assert m.kannSortieren()
    assert _namen(m, "Spiele") == ["Heroic", "RetroArch", "Steam"]          # anfangs nach Namen
    assert m.einreihen("x-steam.desktop", "x-heroic.desktop", False)
    assert _namen(m, "Spiele") == ["Steam", "Heroic", "RetroArch"]
    assert m.einreihen("x-heroic.desktop", "x-retro.desktop", True)
    assert _namen(m, "Spiele") == ["Steam", "RetroArch", "Heroic"]
    # nicht in eine andere Kategorie
    assert not m.einreihen("x-gimp.desktop", "x-steam.desktop", False)
    assert config.load()["startMenuLayout"]["reihenfolge"]["Spiele"] == ["x-steam.desktop", "x-retro.desktop", "x-heroic.desktop"]
    # nach einem Neustart steht alles noch genauso da
    m2 = apps.AppModel([])
    assert _namen(m2, "Spiele") == ["Steam", "RetroArch", "Heroic"]
    # eine neu installierte App kommt hinter die von Hand sortierten
    (tmp_path / "sys/applications/x-lutris.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Lutris\nExec=true\nCategories=Game;\n", encoding="utf-8")
    m2.reload()
    assert _namen(m2, "Spiele") == ["Steam", "RetroArch", "Heroic", "Lutris"]
    # bei der Suche lässt sich nichts verschieben
    m2._set_filter("st")
    assert not m2.kannSortieren() and not m2.einreihen("x-heroic.desktop", "x-steam.desktop", False)


def test_qml_drag_eingebaut():
    q = (ROOT / "shell/creative_shell/qml/surfaces/StartMenu.qml").read_text(encoding="utf-8")
    assert q.count("onPressAndHold: (mouse) => { if (mouse.button === Qt.LeftButton) menu.ziehStart(") == 2
    assert q.count("onReleased: menu.ziehEnde()") == 2 and "apps.einreihen(ziehId, zielId, zielDahinter)" in q
