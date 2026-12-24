"""Schreibtisch › Eigenschaften zeigt denselben Dialog wie der Dateibrowser."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_schreibtisch_ruft_dateibrowser():
    wp = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "Wallpaper.qml").read_text(encoding="utf-8")
    assert 'act === "properties") { if (!desktop.propertiesInFiles())' in wp
    d = (ROOT / "shell" / "creative_shell" / "desktop.py").read_text(encoding="utf-8")
    assert 'spawn_detached(["creative-files", "--properties", *[r["path"] for r in sel]])' in d


def test_eigenschaften_fenster(tmp_path):
    datei = tmp_path / "Einkaufsliste.txt"
    datei.write_text("Hallo")
    win = (ROOT / "files" / "creative_files" / "qml" / "PropertiesWindow.qml").read_text(encoding="utf-8")
    assert "PropertiesDialog {" in win and "fm.propertiesFor(propsPaths)" in win
    sys.path.insert(0, str(ROOT / "files"))
    sys.path.insert(0, str(ROOT / "shell"))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication            # wie test_dialogs: eine Anwendung für alle Tests
    QApplication.instance() or QApplication([])
    from creative_files.backend import FileManager
    fm = FileManager(str(tmp_path))
    erhalten = []
    fm.propertiesReady.connect(lambda info: erhalten.append(dict(info)))
    fm.propertiesFor([str(datei)])
    assert erhalten and erhalten[0]["name"] == "Einkaufsliste.txt" and erhalten[0]["single"] and erhalten[0]["ext"] == "TXT"
