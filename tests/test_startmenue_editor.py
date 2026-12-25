"""Startmenü-Editor (Strg + Rechtsklick): Kategorien und Ordner selbst ordnen."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shell"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from creative_shell import apps, startlayout  # noqa: E402

STD = apps.CATEGORY_ORDER


def test_layout_grundfunktionen():
    lay = startlayout.leer()
    assert startlayout.kategorien(lay, STD) == list(STD)
    startlayout.neue_kategorie(lay, STD, "  Meine   Spiele ")
    liste = startlayout.kategorien(lay, STD)
    assert "Meine Spiele" in liste and liste[-1] == "Sonstige"
    startlayout.app_verschieben(lay, STD, "steam.desktop", "Meine Spiele")
    assert startlayout.kategorie(lay, "steam.desktop", "Spiele", liste) == "Meine Spiele"
    oid = startlayout.neuer_ordner(lay, STD, "Meine Spiele", "Emulatoren")
    startlayout.app_verschieben(lay, STD, "retroarch.desktop", "", oid)
    assert startlayout.ordner_von(lay, "retroarch.desktop")["name"] == "Emulatoren"
    startlayout.ordner_umbenennen(lay, oid, "Retro")
    eff = {"steam.desktop": "Meine Spiele", "retroarch.desktop": "Meine Spiele"}
    startlayout.kategorie_umbenennen(lay, STD, "Meine Spiele", "Zocken", eff)
    liste = startlayout.kategorien(lay, STD)
    assert "Zocken" in liste and "Meine Spiele" not in liste
    assert startlayout.kategorie(lay, "steam.desktop", "Spiele", liste) == "Zocken"
    assert startlayout.ordner(lay, oid)["kategorie"] == "Zocken"
    startlayout.kategorie_verschieben(lay, STD, "Zocken", -100)
    assert startlayout.kategorien(lay, STD)[0] == "Zocken"
    startlayout.kategorie_loeschen(lay, STD, "Zocken", {"steam.desktop": "Zocken"})
    liste = startlayout.kategorien(lay, STD)
    assert "Zocken" not in liste
    assert startlayout.kategorie(lay, "steam.desktop", "Spiele", liste) == "Sonstige"
    assert startlayout.ordner(lay, oid)["kategorie"] == "Sonstige"
    startlayout.ordner_loeschen(lay, oid)
    assert startlayout.ordner_von(lay, "retroarch.desktop") is None
    assert startlayout.kategorie(lay, "retroarch.desktop", "Spiele", liste) == "Sonstige"


def test_fehler_und_schutz():
    lay = startlayout.leer()
    for fn in (lambda: startlayout.neue_kategorie(lay, STD, "   "),
               lambda: startlayout.neue_kategorie(lay, STD, "Spiele"),
               lambda: startlayout.kategorie_loeschen(lay, STD, "Sonstige", {}),
               lambda: startlayout.kategorie_umbenennen(lay, STD, "Sonstige", "X", {}),
               lambda: startlayout.app_verschieben(lay, STD, "a.desktop", "Gibtsnicht"),
               lambda: startlayout.app_verschieben(lay, STD, "a.desktop", "", "ordner-99")):
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError("kein Fehler")
    # kaputte gespeicherte Werte machen nichts kaputt
    assert startlayout.lade("quatsch") == startlayout.leer()
    lay = startlayout.lade({"kategorien": ["A", "A", 3, ""], "zuordnung": {"x": 1}, "ordner": [{"id": 5}, "x"]})
    assert lay["kategorien"] == ["A"] and lay["zuordnung"] == {} and lay["ordner"] == []


def test_im_startmenue(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "sys"))
    d = tmp_path / "sys" / "applications"
    d.mkdir(parents=True)
    for did, name, cat in (("x-steam.desktop", "Steam", "Game"), ("x-retro.desktop", "RetroArch", "Game"),
                           ("x-gimp.desktop", "GIMP", "Graphics")):
        (d / did).write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\nCategories={cat};\n",
                             encoding="utf-8")
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    m = apps.AppModel([])
    namen = lambda: [m.data(m.index(i, 0), apps.NAME) for i in range(m.rowCount())]   # noqa: E731
    kat = lambda: [m.data(m.index(i, 0), apps.LETTER) for i in range(m.rowCount())]   # noqa: E731
    assert m.editorKategorieNeu("Retro") == ""
    assert m.editorKategorieNeu("Retro") != ""                      # gibt es schon
    oid = m.editorOrdnerNeu("Retro", "Emulatoren")
    assert oid.startswith("ordner-")
    assert m.editorAppVerschieben("x-retro.desktop", "", oid) == ""
    assert m.editorAppVerschieben("x-gimp.desktop", "Retro", "") == ""
    assert "Emulatoren" in namen() and "RetroArch" not in namen()    # App steht nur im Ordner
    i = namen().index("Emulatoren")
    assert kat()[i] == "Retro" and m.data(m.index(i, 0), apps.IS_FOLDER)
    assert "Retro" in m.categories
    assert m.launchAt(i) is False                                   # öffnet den Ordner
    assert m.folderName == "Emulatoren" and namen() == ["RetroArch"]
    m.closeFolder()
    daten = {k["name"]: k for k in m.editorDaten()}
    assert [a["name"] for a in daten["Retro"]["apps"]] == ["GIMP"]
    assert daten["Retro"]["ordner"][0]["apps"][0]["desktopId"] == "x-retro.desktop"
    assert daten["Sonstige"]["fest"] and not daten["Retro"]["standard"]
    m.editorOrdnerLoeschen(oid)
    assert "RetroArch" in namen() and "Emulatoren" not in namen()
    assert m.editorKategorieLoeschen("Retro") == ""
    assert kat()[namen().index("GIMP")] == "Sonstige"
    m.editorZuruecksetzen()
    assert kat()[namen().index("GIMP")] == "Kreativ und Medien"
