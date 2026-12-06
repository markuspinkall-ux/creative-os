"""Startmenü nach Kategorien: Einteilung der Apps und Stil-Wahl."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
pytest.importorskip("PySide6")
from creative_shell import apps  # noqa: E402


def _e(did, cats):
    e = apps.AppEntry(did, "", did, "", "", "", "true", False)
    e.categories = cats
    return e


def test_einteilung():
    assert apps.category_of(_e("x-spiel.desktop", ["Game"])) == "Spiele"
    assert apps.category_of(_e("x-mail.desktop", ["Network", "Email"])) == "Internet"
    assert apps.category_of(_e("gibeon-studio.desktop", ["AudioVideo", "Video"])) == "Kreativ und Medien"
    assert apps.category_of(_e("orbit-tabellen.desktop", ["Office", "Spreadsheet"])) == "Büro"
    assert apps.category_of(_e("creative-notes.desktop", ["Utility", "TextEditor", "Development"])) == "Büro"
    assert apps.category_of(_e("creative-settings.desktop", ["Settings", "System"])) == "System"
    assert apps.category_of(_e("x.desktop", [])) == "Sonstige"


def test_standard_ist_kategorien(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert apps.start_menu_style() == "kategorien"
    from creative_shell import config
    config.set_value("startMenuStyle", "alphabet")
    assert apps.start_menu_style() == "alphabet"
    config.set_value("startMenuStyle", "quatsch")
    assert apps.start_menu_style() == "kategorien"


def test_kategorien_aus_desktop_datei(tmp_path):
    f = tmp_path / "x.desktop"
    f.write_text("[Desktop Entry]\nType=Application\nName=X\nExec=true\nCategories=Graphics;3DGraphics;\n", encoding="utf-8")
    e = apps.parse_desktop_file(f, "x.desktop", ["de"])
    assert e.categories == ["Graphics", "3DGraphics"] and apps.category_of(e) == "Kreativ und Medien"


def test_eigene_gruppen_ki_und_gamelauncher():
    """KI-Werkzeuge und Spiele-Plattformen haben eigene Gruppen; Kategorien bleiben deutsche Kennungen
    (übersetzt wird erst bei der Anzeige – sonst passt die Sortierung auf Englisch nicht)."""
    for app in ("creative-3d.desktop", "gibeon-3dmalen.desktop", "gibeon-bildgenerator.desktop",
                "gibeon-musik.desktop", "gibeon-lieder.desktop", "gibeon-thumbnail.desktop"):
        assert apps.category_of(_e(app, ["Graphics"])) == "KI Tools", app
    for app in ("gibeon-epic.desktop", "steam.desktop"):
        assert apps.category_of(_e(app, ["Game"])) == "Gamelauncher", app
    assert set(apps.CATEGORY_OVERRIDE.values()) | {g for _, g in apps.FREEDESKTOP} <= set(apps.CATEGORY_ORDER)


def test_gruppen_kommunikation_support_android_und_stern():
    assert apps.category_of(_e("creative-gamelauncher.desktop", ["Game"])) == "Gamelauncher"
    for app in ("creative-whatsapp.desktop", "discord.desktop", "creative-mail.desktop"):
        assert apps.category_of(_e(app, ["Network"])) == "Kommunikation", app
    for app in ("gibeon-forum.desktop", "gibeon-fehler-melden.desktop"):
        assert apps.category_of(_e(app, ["Network"])) == "Support", app
    assert apps.category_of(_e("gibeon-android.desktop", ["System"])) == "Android"
    assert apps.category_of(_e("waydroid.com.whatsapp.desktop", ["X-WayDroid-App"])) == "Android"
    assert apps.is_foreign(_e("steam.desktop", ["Game"]))
    assert apps.is_foreign(_e("gibeon-epic.desktop", ["Game"]))
    assert apps.is_foreign(_e("org.gimp.GIMP.desktop", ["Graphics"]))
    assert not apps.is_foreign(_e("creative-writer.desktop", ["Office"]))
    assert not apps.is_foreign(_e("discord.desktop", ["Network"]))
