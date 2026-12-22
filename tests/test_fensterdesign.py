"""Neues Fensterdesign (Systemsteuerung, Dateien): gemeinsame Bausteine im Creative-Modul,
Vorschau der Auswahl und freier Speicher im Dateibrowser."""
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODUL = ROOT / "shell" / "creative_shell" / "qml" / "Creative"


def test_bausteine_im_modul():
    qmldir = (MODUL / "qmldir").read_text()
    for name in ("NavKarte", "Einlass", "GibeonLogo"):
        assert f"{name} 1.0 {name}.qml" in qmldir
        assert (MODUL / f"{name}.qml").exists()


def test_systemsteuerung_sagt_sofort():
    main = (ROOT / "settings" / "creative_settings" / "qml" / "Main.qml").read_text()
    assert "NavKarte" in main and "Änderungen gelten sofort" in main
    # kein Übernehmen/OK: Einstellungen wirken weiterhin sofort
    assert "Übernehmen\")" not in main


def test_vorschau_und_speicher(tmp_path):
    ordner = tmp_path / "Bilder"
    ordner.mkdir()
    (ordner / "foto.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (ordner / "b.txt").write_text("hallo")
    skript = textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {str(ROOT / "files")!r})
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication([])
        from creative_files.backend import FileManager
        fm = FileManager({str(ordner)!r})
        assert fm.selectedInfo == {{}}
        namen = [r["name"] for r in fm.files.rows()]
        fm.select(namen.index("foto.png"), "single")
        info = fm.selectedInfo
        assert info["name"] == "foto.png" and info["ext"] == "PNG" and not info["isDir"], info
        fm.selectAll()
        assert fm.selectedInfo == {{}}
        for _ in range(100):
            app.processEvents()
            if fm.speicher:
                break
            time.sleep(0.05)
        s = fm.speicher
        assert s["frei"] and s["gesamt"] and 0 <= s["anteil"] <= 1, s
        fm.openPage("pc")
        app.processEvents()
        assert fm.speicher == {{}}
        print("ok")
    """)
    out = subprocess.run([sys.executable, "-c", skript], capture_output=True, text=True, timeout=60,
                         env={**__import__("os").environ, "QT_QPA_PLATFORM": "offscreen"})
    assert out.stdout.strip().endswith("ok"), out.stderr[-2000:]
