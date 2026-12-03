"""Epic Games Launcher: Erkennung des AppImages und Logo-Übernahme (ohne Netz)."""

import importlib.machinery
import importlib.util
import os
import stat
import tempfile
import unittest
from pathlib import Path

PFAD = Path(__file__).resolve().parent.parent / "extras/epic/gibeon-epic"


def lade():
    loader = importlib.machinery.SourceFileLoader("gibeon_epic", str(PFAD))
    spec = importlib.util.spec_from_loader("gibeon_epic", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class Epic(unittest.TestCase):
    def test_appimage_erkennung(self):
        E = lade()
        with tempfile.TemporaryDirectory() as d:
            gut = Path(d, "a"); gut.write_bytes(b"\x7fELF\x02\x01\x01\x00AI\x02" + b"\0" * 64)
            schlecht = Path(d, "b"); schlecht.write_bytes(b"<html>Fehler</html>")
            self.assertTrue(E.ist_appimage(gut))
            self.assertFalse(E.ist_appimage(schlecht))
            self.assertFalse(E.ist_appimage(Path(d, "fehlt")))

    def test_logo_aus_appimage(self):
        E = lade()
        png = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
        with tempfile.TemporaryDirectory() as d:
            # Ersatz-AppImage: entpackt .DirIcon wie ein echtes mit --appimage-extract
            fake = Path(d, "Fake.AppImage")
            fake.write_text("#!/bin/sh\nmkdir -p squashfs-root && printf '\\211PNG\\r\\n\\032\\n' > squashfs-root/.DirIcon\n")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            ziel = Path(d, "icons/gibeon-epic.png")
            self.assertTrue(E.logo_uebernehmen(fake, ziel))
            self.assertEqual(ziel.read_bytes()[:8], png[:8])

    def test_startmenue_eintrag(self):
        text = (PFAD.parent / "gibeon-epic.desktop").read_text()
        self.assertIn("Exec=gibeon-epic", text)
        self.assertIn("Icon=gibeon-epic", text)
        self.assertIn("Categories=Game;", text)


if __name__ == "__main__":
    unittest.main()
