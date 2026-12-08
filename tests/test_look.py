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
                         ("#e9f6f3", "#1c2433", "#1f9e7f", "#ffffff"))      # Fläche leicht grün getönt

    def test_default_wallpaper(self):
        """Standard ist die Welle – als Standbild in Design und Akzentfarbe."""
        qml = ROOT / "shell/creative_shell/qml"
        self.assertEqual(look.default_wallpaper(qml).relative_to(qml).as_posix(),
                         "Creative/wallpapers/szenen/welle/bild.svg")
        look.write("porzellan", "lila")
        self.assertEqual(look.default_wallpaper(qml).relative_to(qml).as_posix(),
                         "Creative/wallpapers-light/szenen/welle/bild-lila.svg")

    def test_toenung_in_akzentfarbe(self):
        """Fenster/Startmenü nehmen den Farbton der Akzentfarbe an – Helligkeit/Sättigung des Designs."""
        import colorsys
        self.assertEqual(look.read_colors(), {"accentTint": 1, "menuOpacity": 0})
        look.write("graphit", "blau")
        self.assertEqual(look.palette()["surface"], look.GRAPHIT["surface"])     # Blau: Design unverändert
        self.assertEqual(look.themed("background:#12151b"), "background:#12151b")
        look.write("graphit", "orange")
        ground = look.palette()["ground"]
        r, g, b = (int(ground[i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(r > g > b, ground)                                       # warm statt blaugrau
        l0 = colorsys.rgb_to_hls(*(int(look.GRAPHIT["ground"][i:i + 2], 16) / 255 for i in (1, 3, 5)))[1]
        l1 = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)[1]
        self.assertAlmostEqual(l0, l1, delta=0.01)                               # gleich hell
        self.assertEqual(look.themed("background:#12151b"), "background:" + ground)
        self.assertEqual(look.themed("color:#dce6ff"), "color:#dce6ff")          # Schrift bleibt
        look.write("graphit", "grau")
        s = look.palette()["surface"]
        self.assertTrue(s[1:3] == s[3:5] == s[5:7], s)                           # neutral grau
        # ausschalten: Design-Farben, Deckkraft bleibt beim Designwechsel erhalten
        self.assertEqual(look.write_colors(accentTint=0, menuOpacity=40), {"accentTint": 0, "menuOpacity": 40})
        look.write("porzellan", "lila")
        self.assertEqual(look.read_colors(), {"accentTint": 0, "menuOpacity": 40})
        self.assertEqual(look.palette()["ground"], look.PORZELLAN["ground"])
        look.write_colors(accentTint=1, menuOpacity=500)
        self.assertEqual(look.read_colors(), {"accentTint": 1, "menuOpacity": 0})
        # alte freie Farbregler werden nicht mehr gelesen
        look.path().write_text("[Look]\ndesign=graphit\naccent=blau\nwindowHue=150\nmenuHue=280\n")
        self.assertEqual(look.palette()["surface"], look.GRAPHIT["surface"])

    def test_fensterrahmen_in_akzentfarbe(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            look.write("graphit", "blau")
            self.assertEqual(look.write_kde_scheme(ROOT / "theme", d), "CreativeGraphit")
            look.write("graphit", "gruen")
            name = look.write_kde_scheme(ROOT / "theme", d)
            self.assertEqual(name, "CreativeGraphitGruen")
            text = (Path(d) / f"{name}.colors").read_text()
            self.assertIn("ColorScheme=CreativeGraphitGruen", text)
            self.assertIn("AccentColor=111,220,192", text)                        # Akzent statt Blau
            self.assertNotIn("143,179,255", text)
            self.assertNotIn("activeBackground=28,32,41", text)                   # Titelleiste getönt
            self.assertIn("ForegroundNormal=220,230,255", text)                   # Schrift bleibt
            look.write_colors(accentTint=0)
            self.assertEqual(look.write_kde_scheme(ROOT / "theme", d), "CreativeGraphitGruenUngetoent")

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
    assert look.palette()["ground"] == "#161616"          # Graphit, mit Akzent Grau neutral getönt
    assert "obsidian" not in look.DESIGNS
