"""Systemsteuerung › Apps: Liste der installierten Apps und Schalter fürs Startmenü."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "settings"))
pytest.importorskip("PySide6")
from creative_settings import apps  # noqa: E402
from creative_shell import config  # noqa: E402


def _desktop(folder, name, text):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("[Desktop Entry]\nType=Application\n" + text, encoding="utf-8")


@pytest.fixture
def home(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "leer"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("HOME", str(tmp_path))
    d = data / "applications"
    _desktop(d, "creative-writer.desktop", "Name=Writer\nExec=true\nCategories=Office;\n")
    _desktop(d, "creative-settings.desktop", "Name=Systemsteuerung\nExec=true\nCategories=Settings;\n")
    _desktop(d, "org.gimp.GIMP.desktop", "Name=GIMP\nExec=true\nCategories=Graphics;\n")
    _desktop(d, "creative-widgets.desktop", "Name=Widgets\nExec=true\n")             # nie im Startmenü
    _desktop(d, "versteckt.desktop", "Name=Versteckt\nExec=true\nNoDisplay=true\n")
    return tmp_path


def test_liste_eigene_und_fremde(home):
    rows = {r["desktopId"]: r for r in apps.installed_apps(["de"])}
    assert set(rows) == {"creative-writer.desktop", "creative-settings.desktop", "org.gimp.GIMP.desktop"}
    assert rows["creative-writer.desktop"]["own"] and not rows["org.gimp.GIMP.desktop"]["own"]
    assert rows["creative-settings.desktop"]["locked"]
    assert all(r["enabled"] for r in rows.values())


def test_ausschalten_und_wieder_einschalten(home, monkeypatch):
    monkeypatch.setattr(apps.AppsModel, "_ask_shell", lambda self, m, d: None)   # keine Shell
    model = apps.AppsModel()
    model.refresh()
    model.setEnabled("org.gimp.GIMP.desktop", False)
    assert config.load()["hiddenStartApps"] == ["org.gimp.GIMP.desktop"]
    assert not next(r for r in model.apps if r["desktopId"] == "org.gimp.GIMP.desktop")["enabled"]
    assert model.enabledCount == 2
    model.setEnabled("org.gimp.GIMP.desktop", True)
    assert config.load()["hiddenStartApps"] == []
    # Die Systemsteuerung selbst lässt sich nicht ausschalten
    model.setEnabled("creative-settings.desktop", False)
    assert config.load()["hiddenStartApps"] == []
