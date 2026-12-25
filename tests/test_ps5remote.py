"""PS5 Remote: Gibeon-Fork von chiaki-ng – Bau-Dateien, Übersetzung, Startmenü, System-Abbild."""
import configparser
import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "ps5remote")
sys.path.insert(0, os.path.join(ROOT, "shell"))


def lesen(*teile):
    with open(os.path.join(*teile), encoding="utf-8") as f:
        return f.read()


class PS5RemoteTests(unittest.TestCase):
    def test_upstream_gepinnt(self):
        tag, commit = lesen(P, "UPSTREAM").split()
        self.assertRegex(tag, r"^v\d+\.\d+\.\d+$")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")

    def test_patch_name_und_design(self):
        patch = "".join(lesen(P, "patches", f) for f in sorted(os.listdir(os.path.join(P, "patches"))))
        for teil in ('setApplicationName("PS5 Remote")', 'setDesktopFileName("ps5-remote")',
                     '"#4f5be3"', "Material.Light", "ps5remote", "QTranslator"):
            self.assertIn(teil, patch, teil)
        # Overlays über dem Spielbild bleiben dunkel
        self.assertIn("StreamView.qml", patch)
        self.assertIn("Material.Dark", patch)

    def test_build_skript(self):
        sh = lesen(P, "build.sh")
        self.assertEqual(subprocess.run(["sh", "-n", os.path.join(P, "build.sh")]).returncode, 0)
        for teil in ("--recurse-submodules", "git apply", 'mv "$PREFIX/bin/chiaki" "$PREFIX/bin/ps5-remote"',
                     "make_ts.py", "COPYING", "/usr/lib/ps5-remote"):
            self.assertIn(teil, sh, teil)
        self.assertNotIn("/opt/", sh)   # /opt ist auf Fedora Atomic veränderlich (/var/opt)

    def test_desktop_datei(self):
        c = configparser.RawConfigParser()
        c.optionxform = str
        c.read(os.path.join(P, "ps5-remote.desktop"), encoding="utf-8")
        e = c["Desktop Entry"]
        self.assertEqual(e["Name"], "PS5 Remote")
        self.assertEqual(e["Exec"], "ps5-remote")
        self.assertEqual(e["Icon"], "gibeon-ps5-remote")   # gibeon-*: einheitliches Startmenü-Symbol
        self.assertIn("Game", e["Categories"].split(";"))
        self.assertIn("Comment[en]", e)

    def test_uebersetzung(self):
        de = json.loads(lesen(P, "translations", "de.json"))
        self.assertGreater(len(de), 400)
        self.assertEqual(de["chiaki-ng"], "PS5 Remote")
        for quelle, ziel in de.items():
            self.assertTrue(ziel.strip() or not quelle.strip(), quelle)
            self.assertEqual(quelle.count("%1"), ziel.count("%1"), quelle)
            self.assertEqual(quelle.count("%2"), ziel.count("%2"), quelle)
            self.assertEqual(quelle.count("\\n"), ziel.count("\\n"), quelle)
            self.assertNotIn("chiaki", ziel.lower(), quelle)

    def test_ts_erzeugung(self):
        import tempfile
        import xml.dom.minidom
        with tempfile.TemporaryDirectory() as d:
            q = os.path.join(d, "gui", "src", "qml")
            os.makedirs(q)
            with open(os.path.join(q, "Main.qml"), "w", encoding="utf-8") as f:
                f.write('Label { text: qsTr("Settings") }\nLabel { text: qsTr("Unbekannt") }\n'
                        'Label { text: qsTr("Vulkan renderer is unavailable and chiaki-ng switched to OpenGL.\\n\\nReason: %1").arg(x) }\n')
            out = os.path.join(d, "de.ts")
            subprocess.run([sys.executable, os.path.join(P, "translations", "make_ts.py"), d, out],
                           check=True, capture_output=True)
            doc = xml.dom.minidom.parse(out)
            msgs = doc.getElementsByTagName("message")
            self.assertEqual(len(msgs), 2)
            texte = {m.getElementsByTagName("source")[0].firstChild.data:
                     m.getElementsByTagName("translation")[0].firstChild.data for m in msgs}
            self.assertEqual(texte["Settings"], "Einstellungen")
            self.assertIn("\n\nGrund: %1", texte["Vulkan renderer is unavailable and chiaki-ng switched to OpenGL.\n\nReason: %1"])

    def test_containerfile(self):
        cf = lesen(ROOT, "image", "Containerfile")
        self.assertIn("releases/download/ps5-remote/ps5-remote.tar.gz", cf)
        self.assertIn("COPY --chmod=755 ps5remote/ps5-remote /usr/bin/ps5-remote", cf)
        self.assertIn("ps5remote/ps5-remote.desktop /usr/share/applications/ps5-remote.desktop", cf)
        # Fehlt das Release, baut das System trotzdem (Warnung statt Abbruch)
        self.assertRegex(cf, r"WARNUNG: PS5 Remote nicht verfügbar")

    def test_lizenzhinweis(self):
        self.assertIn("Affero", lesen(P, "README.md"))
        self.assertIn("chiaki-ng", lesen(P, "README.md"))

    def test_startmenue(self):
        try:
            from creative_shell import apps
        except Exception as exc:   # ohne Qt im Testlauf
            self.skipTest(f"Startmenü nicht ladbar: {exc}")
        self.assertEqual(apps.CATEGORY_OVERRIDE.get("ps5-remote.desktop"), "Spiele")
        self.assertIn("ps5-remote.desktop", apps.OWN_IDS)


if __name__ == "__main__":
    unittest.main()
