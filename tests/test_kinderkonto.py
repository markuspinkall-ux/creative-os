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

    def test_kind_spiele(self):
        """Einträge löschen: nur nach dem Eltern-Passwort (Marke von kind-pause), nur Kinderkonten,
        nur Zahlen, Marke gilt einmal."""
        b = self.tmp / "bin"
        (b / "getent").write_text('#!/bin/sh\n[ "$1 $2" = "passwd 1001" ] && echo "lena:x:1001:1001::/home/lena:/bin/bash"\nexit 0\n')
        marken = self.tmp / "marken"
        env = dict(self.env, PKEXEC_UID="1001", GIBEON_KINDER_ELTERN=str(marken),
                   GIBEON_KINDERKONTEN=str(self.tmp / "kinderkonten"),
                   GIBEON_KINDER_SPIELE=str(self.tmp / "kinder-spiele-aus"))
        spiele = ROOT / "users/gibeon-kinder-spiele"

        def run(*args):
            return subprocess.run(["bash", str(spiele), *args], env=env, capture_output=True, text=True)

        def eltern():
            return subprocess.run(["bash", str(self.helper), "kind-pause"], env=env, capture_output=True, text=True)
        self.assertNotEqual(run("620").returncode, 0)                   # lena ist (noch) kein Kind
        self.assertEqual(self.run_helper("kind", "lena", "1").returncode, 0)
        self.assertEqual(run("620").returncode, 3)                      # ohne Eltern-Passwort
        self.assertEqual(eltern().returncode, 0)
        self.assertTrue((marken / "lena").exists())
        self.assertNotEqual(run("620;rm -rf /").returncode, 0)
        self.assertNotEqual(run("../x").returncode, 0)
        self.assertEqual(run("620,1245620").returncode, 0)
        self.assertEqual((self.tmp / "kinder-spiele-aus/lena").read_text().split(), ["620", "1245620"])
        self.assertEqual(run("").returncode, 3)                         # Marke verbraucht
        eltern()
        os.utime(marken / "lena", (1, 1))                               # zu alt
        self.assertEqual(run("").returncode, 3)
        eltern()
        self.assertEqual(run("--ende").returncode, 0)
        self.assertFalse((marken / "lena").exists())
        eltern()
        self.assertEqual(run("").returncode, 0)
        self.assertEqual((self.tmp / "kinder-spiele-aus/lena").read_text().split(), [])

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


class GemeinsamerSpieleordnerTest(unittest.TestCase):
    """Steam: gemeinsamer Ordner „Gibeon-Spiele“ wird eingetragen und gelesen, Freigaben gefiltert."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.shared = self.tmp / "gemeinsam"
        (self.shared / "steamapps").mkdir(parents=True)
        (self.shared / "libraryfolder.vdf").write_text('"libraryfolder"\n{\n\t"contentid"\t\t"4711"\n}\n')
        (self.shared / "steamapps/appmanifest_620.acf").write_text(
            '"AppState"\n{\n\t"appid"\t\t"620"\n\t"name"\t\t"Portal 2"\n\t"StateFlags"\t\t"4"\n\t"SizeOnDisk"\t\t"100"\n}\n')
        os.environ["GIBEON_STEAM_GEMEINSAM"] = str(self.shared)
        sys.path.insert(0, str(ROOT / "gamelauncher"))
        import importlib
        import creative_gamelauncher.steam as steam
        self.steam = importlib.reload(steam)

    def tearDown(self):
        os.environ.pop("GIBEON_STEAM_GEMEINSAM", None)

    def test_ohne_eigenes_steam(self):
        games = self.steam.installed_games(None)
        self.assertEqual(list(games), [620])
        self.assertTrue(games[620]["ready"])

    def test_eintragen(self):
        root = self.tmp / "Steam"
        (root / "steamapps").mkdir(parents=True)
        (root / "steamapps/libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"apps"\n\t\t{\n\t\t}\n\t}\n}\n' % root)
        self.assertTrue(self.steam.register_shared(root))
        self.assertFalse(self.steam.register_shared(root))                 # nur einmal
        data = self.steam.parse_vdf((root / "steamapps/libraryfolders.vdf").read_text())["libraryfolders"]
        self.assertEqual(data["1"]["path"], str(self.shared))
        self.assertEqual(data["1"]["contentid"], "4711")
        self.assertEqual(data["0"]["path"], str(root))
        self.assertIn(620, self.steam.installed_games(root))
        # frisches Steam ohne libraryfolders.vdf
        root2 = self.tmp / "Steam2"
        (root2 / "steamapps").mkdir(parents=True)
        self.assertTrue(self.steam.register_shared(root2))
        data = self.steam.parse_vdf((root2 / "steamapps/libraryfolders.vdf").read_text())["libraryfolders"]
        self.assertEqual(sorted(v["path"] for v in data.values()), sorted([str(root2), str(self.shared)]))

    def test_spiele_platte(self):
        """Steam-Bibliothek auf einer weiteren Platte wird gefunden, auch eine Ebene tiefer."""
        platte = self.tmp / "platte"
        lib = platte / "Spiele/SteamLibrary"
        (lib / "steamapps").mkdir(parents=True)
        (lib / "libraryfolder.vdf").write_text('"libraryfolder"\n{\n\t"contentid"\t\t"99"\n}\n')
        (lib / "steamapps/appmanifest_70.acf").write_text(
            '"AppState"\n{\n\t"appid"\t\t"70"\n\t"name"\t\t"Half-Life"\n\t"StateFlags"\t\t"4"\n}\n')
        zu = self.tmp / "fremd"
        zu.mkdir(mode=0o000)
        self.steam._mountpoints = lambda: [platte, zu]
        libs, blocked = self.steam.drive_libraries()
        self.assertEqual(libs, [lib])
        if os.geteuid() != 0:
            self.assertEqual(blocked, [str(zu)])
        self.assertIn(70, self.steam.installed_games(None))
        root = self.tmp / "Steam"
        (root / "steamapps").mkdir(parents=True)
        self.assertTrue(self.steam.register_shared(root))
        paths = [v["path"] for v in self.steam.parse_vdf((root / "steamapps/libraryfolders.vdf").read_text())["libraryfolders"].values()]
        self.assertIn(str(lib), paths)
        zu.chmod(0o755)
