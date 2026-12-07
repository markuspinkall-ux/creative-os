"""Design Graphit/Porzellan: Einstellungen lesen/schreiben, Paletten, erzeugte Dateien aktuell."""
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
        css = "background:#12151b; color:#DCE6FF; border:1px solid rgba(255,255,255,0.1); a:#8fb3ff; x:#123456"
        self.assertEqual(look.themed(css), css)            # Graphit + Blau: unverändert
        look.write("porzellan", "blau")
        out = look.themed(css)
        self.assertIn("#e9eef6", out)
        self.assertIn("#1c2433", out)
        self.assertIn("rgba(28,36,51,0.1)", out)
        self.assertIn("#3d6fe0", out)
        self.assertIn("#123456", out)                      # unbekannte Farben bleiben
        look.write("graphit", "gruen")
        self.assertEqual(look.themed("#8fb3ff"), "#6fdcc0")
        self.assertEqual(look.themed(None), None)

    def test_default_and_write(self):
        self.assertEqual(look.read(), ("graphit", "blau"))
        self.assertEqual(look.write("porzellan"), ("porzellan", "blau"))
        self.assertEqual(look.write(accent="lila"), ("porzellan", "lila"))
        self.assertEqual(look.write("quatsch", "pink"), ("porzellan", "lila"))
        text = look.path().read_text()
        self.assertIn("[Look]", text)
        self.assertIn("design=porzellan", text)
        self.assertTrue(look.is_light())

    def test_palette(self):
        dark = look.palette({"ground": "x", "eigene": "y"})
        self.assertEqual(dark, {"ground": "#12151b", "eigene": "y"})
        look.write("porzellan", "gruen")
        pal = look.palette()
        self.assertEqual((pal["ground"], pal["text"], pal["accent"], pal["accentText"]),
                         ("#e9eef6", "#1c2433", "#1f9e7f", "#ffffff"))

    def test_default_wallpaper(self):
        """Standard ist die Welle – als Standbild in Design und Akzentfarbe."""
        qml = ROOT / "shell/creative_shell/qml"
        self.assertEqual(look.default_wallpaper(qml).relative_to(qml).as_posix(),
                         "Creative/wallpapers/szenen/welle/bild.svg")
        look.write("porzellan", "lila")
        self.assertEqual(look.default_wallpaper(qml).relative_to(qml).as_posix(),
                         "Creative/wallpapers-light/szenen/welle/bild-lila.svg")

    def test_eigene_farben(self):
        """Fenster-/Startmenüfarbe und Deckkraft: bleiben beim Designwechsel erhalten, färben Flächen ein."""
        self.assertEqual(look.read_colors(), {"windowHue": -1, "menuHue": -1, "menuOpacity": 0})
        look.write("graphit", "orange")
        self.assertEqual(look.write_colors(windowHue=120, menuOpacity=40),
                         {"windowHue": 120, "menuHue": -1, "menuOpacity": 40})
        self.assertEqual(look.read(), ("graphit", "orange"))
        look.write("porzellan")
        self.assertEqual(look.read_colors()["windowHue"], 120)
        self.assertEqual(look.read(), ("porzellan", "orange"))
        look.write("graphit")
        ground = look.palette()["ground"]
        r, g, b = (int(ground[i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(g > r and g > b, ground)              # grünlich statt blaugrau
        self.assertEqual(look.themed("background:#12151b"), "background:" + look.tinted("#12151b", 120, False))
        self.assertEqual(look.themed("color:#dce6ff"), "color:#dce6ff")   # Schrift bleibt
        look.write_colors(windowHue=-1, menuOpacity=500)
        self.assertEqual(look.read_colors(), {"windowHue": -1, "menuHue": -1, "menuOpacity": 0})

    def test_nur_welle_ohne_rakete(self):
        qml = ROOT / "shell/creative_shell/qml/Creative"
        for base in ("wallpapers", "wallpapers-light"):
            self.assertEqual(sorted(p.name for p in (qml / base / "szenen").iterdir()), ["welle"])
            self.assertFalse((qml / base / "szenen/welle/rakete.svg").exists())
        self.assertEqual([s for s, _ in look.SCENES], ["welle"])

    def test_welle_in_akzentfarbe(self):
        import json
        data = json.loads((ROOT / "shell/creative_shell/qml/Creative/wallpapers/szenen/welle/ebenen.json").read_text())
        self.assertFalse(any(l.get("file") == "rakete.svg" for l in data["layers"]))
        look.write("graphit", "orange")
        out = look.accent_scene(json.loads(json.dumps(data)))
        self.assertEqual(out["grund"], "grund-orange.svg")
        self.assertEqual({l["color"] for l in out["layers"] if l["kind"] == "waves"}, {data["accents"]["orange"]["color"]})
        for acc in data["accents"].values():
            self.assertTrue((ROOT / "shell/creative_shell/qml/Creative/wallpapers/szenen/welle" / acc["grund"]).exists())
            self.assertTrue((ROOT / "login/creative/welle/graphit" / acc["grund"]).exists())

    def test_generated_files_current(self):
        res = subprocess.run([sys.executable, str(ROOT / "tools/porzellan.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout)
        icons = sorted(p.name for p in (ROOT / "shell/creative_shell/qml/Creative/icons").glob("*.svg"))
        light = sorted(p.name for p in (ROOT / "shell/creative_shell/qml/Creative/icons-light").glob("*.svg"))
        self.assertEqual(icons, light)


if __name__ == "__main__":
    unittest.main()


def test_obsidian_entfernt(tmp_path, monkeypatch):
    """Obsidian gibt es nicht mehr: ein gespeichertes „obsidian“ gilt als Graphit."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from creative_shell import look
    look.path().parent.mkdir(parents=True, exist_ok=True)
    look.path().write_text("[Look]\ndesign=obsidian\naccent=grau\n")
    assert look.read() == ("graphit", "grau") and not look.is_light()
    assert look.palette()["ground"] == "#12151b"
    assert "obsidian" not in look.DESIGNS
