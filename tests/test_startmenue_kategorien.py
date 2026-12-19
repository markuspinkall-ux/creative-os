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
    assert apps.category_of(_e("creative-settings.desktop", ["Settings", "System"])) == "Werkzeuge"
    # keine Gruppe „System“ mehr – Software steht unter „Werkzeuge“
    assert "System" not in apps.CATEGORY_ORDER
    assert apps.category_of(_e("creative-software.desktop", ["System", "PackageManager"])) == "Werkzeuge"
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
                "gibeon-musik.desktop", "gibeon-lieder.desktop"):
        assert apps.category_of(_e(app, ["Graphics"])) == "KI Tools", app
    for app in ("gibeon-epic.desktop", "steam.desktop"):
        assert apps.category_of(_e(app, ["Game"])) == "Gamelauncher", app
    assert set(apps.CATEGORY_OVERRIDE.values()) | {g for _, g in apps.FREEDESKTOP} <= set(apps.CATEGORY_ORDER)


def test_gruppen_kommunikation_support_und_stern():
    assert apps.category_of(_e("creative-gamelauncher.desktop", ["Game"])) == "Gamelauncher"
    for app in ("creative-whatsapp.desktop", "discord.desktop", "creative-mail.desktop"):
        assert apps.category_of(_e(app, ["Network"])) == "Kommunikation", app
    for app in ("gibeon-forum.desktop", "gibeon-fehler-melden.desktop"):
        assert apps.category_of(_e(app, ["Network"])) == "Support", app
        # stehen als runde Knöpfe oben rechts auf dem Schreibtisch, nicht im Startmenü
        assert app in apps.ALWAYS_HIDDEN, app
    # Steam, Epic Games Launcher und Terminal werden mit Gibeon OS ausgeliefert – kein Stern
    assert not apps.is_foreign(_e("steam.desktop", ["Game"]))
    assert not apps.is_foreign(_e("com.valvesoftware.Steam.desktop", ["Game"]))
    assert not apps.is_foreign(_e("gibeon-epic.desktop", ["Game"]))
    assert not apps.is_foreign(_e("org.kde.konsole.desktop", ["System"]))
    assert apps.is_foreign(_e("org.gimp.GIMP.desktop", ["Graphics"]))
    assert not apps.is_foreign(_e("creative-writer.desktop", ["Office"]))
    assert not apps.is_foreign(_e("discord.desktop", ["Network"]))


def test_selbst_angelegte_verknuepfung_hat_stern(tmp_path, monkeypatch):
    """Eine eigene Verknüpfung im Benutzerordner (z. B. ein Lösungsbuch) stammt nicht von Gibeon OS –
    auch wenn ihr Name wie eine Gibeon-App beginnt. Eine lokale Kopie einer System-App bleibt eigen."""
    data, system = tmp_path / "data", tmp_path / "sys"
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    monkeypatch.setenv("XDG_DATA_DIRS", str(system))
    monkeypatch.setenv("HOME", str(tmp_path))
    for d in (data / "applications", system / "applications"):
        d.mkdir(parents=True)
    (system / "applications" / "creative-writer.desktop").write_text("x", encoding="utf-8")
    buch = apps.AppEntry("gibeon-ocarina.desktop", str(data / "applications" / "gibeon-ocarina.desktop"),
                         "Ocarina of Time Lösungsbuch", "", "", "", "true", False)
    kopie = apps.AppEntry("creative-writer.desktop", str(data / "applications" / "creative-writer.desktop"),
                          "Writer", "", "", "", "true", False)
    assert apps.is_foreign(buch)
    assert not apps.is_foreign(kopie)


def test_schnellstart_stil(tmp_path, monkeypatch):
    """Schnellstart unter der Suche: Symbole (Standard), Kacheln oder Chips – Systemsteuerung › Darstellung."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert apps.start_menu_quick() == "symbole"
    from creative_shell import config
    for stil in ("kacheln", "chips", "symbole"):
        config.set_value("startMenuQuick", stil)
        assert apps.start_menu_quick() == stil
    config.set_value("startMenuQuick", "quatsch")
    assert apps.start_menu_quick() == "symbole"


def test_schnellstart_apps_nicht_in_der_liste(tmp_path, monkeypatch):
    """Dateien, Terminal, Systemsteuerung und Software stehen im Schnellstart – nicht in der Liste, aber in der Suche."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "sys"))
    d = tmp_path / "sys" / "applications"
    d.mkdir(parents=True)
    for did, name in (("creative-files.desktop", "Dateien"), ("org.kde.konsole.desktop", "Terminal"),
                      ("creative-settings.desktop", "Systemsteuerung"), ("creative-software.desktop", "Software"),
                      ("creative-notes.desktop", "Notes")):
        (d / did).write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\nCategories=Utility;\n", encoding="utf-8")
    m = apps.AppModel([])

    def namen():
        return [m.data(m.index(i, 0), apps.DESKTOP_ID) for i in range(m.rowCount())]
    assert namen() == ["creative-notes.desktop"]
    m.filterText = "terminal"
    assert namen() == ["org.kde.konsole.desktop"]
    assert m.quickId("terminal") == "org.kde.konsole.desktop"
    assert m.quickId("dateien") == "creative-files.desktop"


def test_android_entfernt(tmp_path):
    """Android-Apps sind entfernt: keine Gruppe mehr, alte Waydroid-Verknüpfungen erscheinen nicht."""
    assert "Android" not in apps.CATEGORY_ORDER
    f = tmp_path / "waydroid.com.whatsapp.desktop"
    f.write_text("[Desktop Entry]\nType=Application\nName=WhatsApp\nExec=waydroid app launch com.whatsapp\n"
                 "Categories=X-WayDroid-App;\n", encoding="utf-8")
    e = apps.parse_desktop_file(f, f.name, ["de"])
    assert e is None or e.hidden


def test_deinstallierte_und_android_verknuepfungen_fehlen(tmp_path):
    """Kontakte/Messages aus der alten Android-Funktion und Verknüpfungen auf gelöschte Programme
    erscheinen nirgends mehr – auch nicht unter „Ausgeblendete Apps“."""
    android = tmp_path / "waydroid.com.android.contacts.desktop"
    android.write_text("[Desktop Entry]\nType=Application\nName=Kontakte\nExec=waydroid app launch com.android.contacts\n")
    weg = tmp_path / "alt.desktop"
    weg.write_text("[Desktop Entry]\nType=Application\nName=Alt\nExec=/home/x/Apps/gibtsnicht.AppImage %U\n")
    da = tmp_path / "da.desktop"
    da.write_text("[Desktop Entry]\nType=Application\nName=Da\nExec=env A=1 /bin/sh -c true\n")
    assert apps.parse_desktop_file(android, android.name, ["de"]) is None
    assert apps.parse_desktop_file(weg, weg.name, ["de"]) is None
    assert apps.parse_desktop_file(da, da.name, ["de"]) is not None
    assert not apps.program_missing("discord --start-minimized")      # ohne Pfad: nicht prüfen
