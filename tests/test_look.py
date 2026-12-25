"""Design Aurora (früher Graphit/Porzellan): Einstellungen lesen/schreiben, Paletten, erzeugte Dateien aktuell."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shell"))
from creative_shell import look  # noqa: E402


class LookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["XDG_CONFIG_HOME"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("XDG_CONFIG_HOME", None)

    def test_themed(self):
        """Graphit-Farben fertiger Apps landen im hellen Aurora-Design."""
        css = "background:#12151b; color:#DCE6FF; border:1px solid rgba(255,255,255,0.1); a:#8fb3ff; x:#123456"
        out = look.themed(css)
        self.assertIn("#eef0f8", out)
        self.assertIn("#1b1f3a", out)
        self.assertIn("rgba(27,31,58,0.1)", out)
        self.assertIn("#4f5be3", out)
        self.assertIn("#123456", out)                      # unbekannte Farben bleiben
        self.assertEqual(look.themed(None), None)

    def test_gedaempfte_schrift_lesbar(self):
        """Überschriften wie „WAS MÖCHTEST DU?“ (rgba der hellen Graphit-Schrift) werden dunkel."""
        out = look.themed("QLabel#section { color:rgba(220,230,255,0.6); } x { background:rgba(143,179,255,0.22); }")
        self.assertIn("rgba(27,31,58,0.80)", out)
        self.assertIn("rgba(79,91,227,0.22)", out)
        self.assertNotIn("220,230,255", out)

    def test_default_and_write(self):
        """Nur noch Aurora (intern „porzellan“) mit festem Indigo – alte Einstellungen zählen nicht."""
        self.assertEqual(look.read(), ("porzellan", "blau"))
        self.assertEqual(look.write("graphit", "orange"), ("porzellan", "blau"))
        self.assertTrue(look.is_light())
        self.assertIsNone(look.tint_for())

    def test_palette(self):
        pal = look.palette()
        self.assertEqual((pal["ground"], pal["text"], pal["accent"], pal["accentText"]),
                         ("#eef0f8", "#1b1f3a", "#4f5be3", "#ffffff"))
        self.assertEqual(look.palette({"ground": "x", "eigene": "y"}), {"ground": "#eef0f8", "eigene": "y"})

    def test_default_wallpaper(self):
        """Standard ist „Jupiter“ (Gibeon OS 5: Pastell-Planet über den Aurora-Wellen) – als Standbild."""
        qml = ROOT / "shell/creative_shell/qml"
        self.assertEqual(look.default_wallpaper(qml).relative_to(qml).as_posix(),
                         "Creative/wallpapers-light/szenen/jupiter/bild.svg")

    def test_kein_einfaerben(self):
        """Akzentfarbe und Tönung gibt es nicht mehr – auch alte look.conf färbt nichts mehr ein."""
        look.path().parent.mkdir(parents=True, exist_ok=True)
        look.path().write_text("[Look]\ndesign=graphit\naccent=orange\naccentTint=1\nmenuOpacity=40\n")
        self.assertEqual(look.read(), ("porzellan", "blau"))
        self.assertIsNone(look.tint_for())
        self.assertEqual(look.palette()["surface"], look.PORZELLAN["surface"])
        self.assertEqual(look.read_colors()["menuOpacity"], 40)            # Deckkraft des Startmenüs bleibt
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(look.write_kde_scheme(ROOT / "theme", d), "CreativeAurora")
        theme = (ROOT / "shell/creative_shell/qml/Creative/Theme.qml").read_text()
        self.assertIn("readonly property bool light: true", theme)
        self.assertIn("readonly property var surfaceTint: null", theme)
        seite = (ROOT / "settings/creative_settings/qml/pages/LookPage.qml").read_text()
        self.assertNotIn("look.setDesign", seite)
        self.assertNotIn("look.setAccent", seite)
        self.assertNotIn("setMenuOpacity", seite)                         # kein „Glas des Startmenüs“ mehr
        self.assertIn("readonly property real menuOpacity: 0", theme)
        self.assertNotIn("setAccentTint", seite)

    def test_szenen(self):
        """Gibeon OS 5: „Jupiter“ ist Standard, „Aurora“ bleibt wählbar."""
        qml = ROOT / "shell/creative_shell/qml/Creative"
        for base in ("wallpapers", "wallpapers-light"):
            self.assertEqual(sorted(p.name for p in (qml / base / "szenen").iterdir() if p.is_dir()), ["aurora", "jupiter"])
        self.assertEqual([s for s, _ in look.SCENES], ["jupiter", "aurora"])
        self.assertEqual(look.DEFAULT_SCENE, "jupiter")

    def test_jupiter(self):
        """Planet dreht sich im Shader, Monde kreisen ohne sich zu drehen, die Runde schließt nahtlos."""
        import json
        for base in ("wallpapers", "wallpapers-light"):
            d = ROOT / "shell/creative_shell/qml/Creative" / base / "szenen/jupiter"
            data = json.loads((d / "ebenen.json").read_text())
            arten = [l["kind"] for l in data["layers"]]
            self.assertEqual(arten.count("planet"), 1)
            self.assertEqual(arten.count("waves"), 2)
            for l in data["layers"]:
                if "file" in l:
                    self.assertTrue((d / l["file"]).exists(), l["file"])
                if l["kind"] in ("planet", "orbit"):
                    self.assertEqual(l["speed"], int(l["speed"]))
                if l["kind"] == "orbit":
                    self.assertIs(l["turn"], False)
            self.assertTrue((d / "planet.png").exists() and (d / "bild.svg").exists())
        self.assertTrue((ROOT / "shell/creative_shell/qml/Creative/shaders/jupiter.frag.qsb").exists())

    def test_aurora_wellen(self):
        """Die Wellen bewegen sich langsam (eine Runde 90 s), Bänder mit eigenem Farbverlauf und Lichtkanten."""
        import json
        data = json.loads((ROOT / "shell/creative_shell/qml/Creative/wallpapers/szenen/aurora/ebenen.json").read_text())
        self.assertGreaterEqual(data["duration"], 60000)
        wellen = [l for l in data["layers"] if l["kind"] == "waves"]
        self.assertEqual(len(wellen), 2)
        for l in wellen:
            for r in l["ribbons"]:
                self.assertEqual(len(r["c"]), 3)
        # Altdaten: eine früher gewählte Szene zeigt Aurora
        look.write("graphit", "orange")
        self.assertEqual(look.accent_scene(json.loads(json.dumps(data))), data)

    def test_generated_files_current(self):
        res = subprocess.run([sys.executable, str(ROOT / "tools/porzellan.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout)
        icons = sorted(p.name for p in (ROOT / "shell/creative_shell/qml/Creative/icons").glob("*.svg"))
        light = sorted(p.name for p in (ROOT / "shell/creative_shell/qml/Creative/icons-light").glob("*.svg"))
        self.assertEqual(icons, light)


if __name__ == "__main__":
    unittest.main()
