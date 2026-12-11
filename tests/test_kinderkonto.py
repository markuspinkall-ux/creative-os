"""Kinderkonten: Markierung, Sitzung nur mit Kinder-Launcher, freigegebene Programme."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class HelferTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        s = (ROOT / "users/creative-users-helper").read_text(encoding="utf-8")
        s = s.replace("/var/lib/creative-os", str(self.tmp))
        self.helper = self.tmp / "helper"
        self.helper.write_text(s)
        b = self.tmp / "bin"
        b.mkdir()
        # „id“: lena ist UID 1001, kein Administrator; markus ist Administrator
        (b / "id").write_text('#!/bin/sh\ncase "$*" in "-u lena"|"-u markus") echo 1001;; "-nG lena") echo lena;; '
                              '"-nG markus") echo markus wheel;; *) exit 1;; esac\n')
        (b / "getent").write_text("#!/bin/sh\nexit 0\n")
        for f in b.iterdir():
            f.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}")

    def run_helper(self, *args):
        return subprocess.run(["bash", str(self.helper), *args], env=self.env, capture_output=True, text=True)

    def test_kind_markieren(self):
        self.assertEqual(self.run_helper("kind", "lena", "1").returncode, 0)
        self.assertEqual((self.tmp / "kinderkonten").read_text().split(), ["lena"])
        self.assertEqual(self.run_helper("kind", "lena", "0").returncode, 0)
        self.assertEqual((self.tmp / "kinderkonten").read_text().split(), [])

    def test_admin_kein_kind(self):
        r = self.run_helper("kind", "markus", "1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Administratoren", r.stderr)

    def test_erwachsene(self):
        r = self.run_helper("kind-pause")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_programm_freigeben(self):
        self.assertEqual(self.run_helper("kind-app", "creative-art.desktop", "1").returncode, 0)
        self.assertEqual(self.run_helper("kind-app", "creative-calculator.desktop", "1").returncode, 0)
        self.assertEqual(self.run_helper("kind-app", "creative-art.desktop", "0").returncode, 0)
        self.assertEqual((self.tmp / "kinder-apps").read_text().split(), ["creative-calculator.desktop"])
        self.assertNotEqual(self.run_helper("kind-app", "../../etc/passwd", "1").returncode, 0)


class SitzungTest(unittest.TestCase):
    def test_kindersitzung(self):
        s = (ROOT / "shell/session/creative-shell-supervisor").read_text(encoding="utf-8")
        teil = s[s.index("# Kinderkonto"):s.index("# Weitere Platten")]
        self.assertIn("creative-gamelauncher --kinder", teil)
        self.assertIn("/var/lib/creative-os/kinderkonten", teil)
        # Für Erwachsene: nach dem Administrator-Passwort weiter mit dem normalen Desktop
        self.assertIn("gibeon-kinder-frei", teil)
        # vor der Shell und vor Autostart
        self.assertLess(s.index("# Kinderkonto"), s.index("/usr/bin/creative-shell &"))
        self.assertLess(s.index("# Kinderkonto"), s.index("creative_shell.autostart"))

    def test_kein_ausweg(self):
        s = (ROOT / "shell/session/creative-shell-supervisor").read_text(encoding="utf-8")
        teil = s[s.index("# Kinderkonto"):s.index("# Weitere Platten")]
        self.assertIn("blockGlobalShortcuts", teil)
        self.assertIn("gibeon-kinder-gesperrt.desktop", teil)
        self.assertIn("sperren false", teil)          # „Für Erwachsene“ hebt es wieder auf
        sess = (ROOT / "shell/session/creative-session").read_text(encoding="utf-8")
        self.assertIn("xdg-kinder", sess)
        kwin = (ROOT / "shell/kwin/kinder/kwinrc").read_text(encoding="utf-8")
        self.assertIn("[ElectricBorders]", kwin)
        self.assertIn("overviewEnabled=false", kwin)

    def test_browser_keine_links_nach_draussen(self):
        js = (ROOT / "webbrowser/app/main.js").read_text(encoding="utf-8")
        teil = js[js.index("function openInBrowser"):js.index("function openInBrowser") + 300]
        self.assertIn("GIBEON_KINDERKONTO", teil)


class LauncherTest(unittest.TestCase):
    def test_freigegebene_programme(self):
        tmp = Path(tempfile.mkdtemp())
        share = tmp / "share/applications"
        share.mkdir(parents=True)
        (share / "kinder-malen.desktop").write_text("[Desktop Entry]\nType=Application\nName=Malen\nIcon=creative-art\nExec=true\n")
        (tmp / "liste").write_text("kinder-malen.desktop\nfehlt.desktop\n")
        code = (
            "import os, sys, json; sys.path[:0] = [%r, %r]\n"
            "from creative_shell import apps\n"
            "print(json.dumps(apps.kinder_apps()))\n" % (str(ROOT / "shell"), str(ROOT / "gamelauncher")))
        try:
            import PySide6  # noqa: F401
        except ImportError:
            self.skipTest("PySide6 fehlt")
        env = dict(os.environ, CREATIVE_KINDER_APPS=str(tmp / "liste"), XDG_DATA_HOME=str(tmp / "share"))
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), ["kinder-malen.desktop", "fehlt.desktop"])


if __name__ == "__main__":
    unittest.main()
