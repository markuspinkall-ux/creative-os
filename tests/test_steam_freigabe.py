"""Steam-Spiele für alle Konten: eine Festplatte (Spiele der Eltern in den gemeinsamen Ordner),
weitere Platten (fstab, NTFS-Rechte), Kinderkonten (eigenes Proton-Prefix), Bibliothek unter neuem Pfad."""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gamelauncher"))


def lade(tmp):
    os.environ.update(GIBEON_GAMELAUNCHER_LIB=str(ROOT / "gamelauncher"), GIBEON_FREIGABE_TEST="1",
                      GIBEON_KINDERKONTEN=str(tmp / "kinderkonten"), GIBEON_FSTAB=str(tmp / "fstab"),
                      GIBEON_FREIGABE_RUN=str(tmp / "run"), GIBEON_VAR_MNT=str(tmp / "mnt"))
    loader = importlib.machinery.SourceFileLoader("gibeon_steam_freigabe", str(ROOT / "users/gibeon-steam-freigabe"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    mod.run = lambda *a: subprocess.CompletedProcess(a, 0, "", "")      # kein setfacl/mount im Test
    mod.share_tree = lambda root: None
    return mod


def manifest(sa, appid, name, flags="4"):
    (sa / "common" / name).mkdir(parents=True)
    (sa / "common" / name / "spiel.exe").write_text("x")
    (sa / f"appmanifest_{appid}.acf").write_text(
        f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n\t"StateFlags"\t\t"{flags}"\n'
        f'\t"installdir"\t\t"{name}"\n}}\n')


class FreigabeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.mod = lade(self.tmp)
        self.shared = self.tmp / "gibeon-steam/SteamLibrary"
        (self.shared / "steamapps").mkdir(parents=True)
        self.mod.steam.GEMEINSAM = self.shared
        self.home = self.tmp / "home/markus"
        self.kid = self.tmp / "home/lena"
        uid, gid = os.getuid(), os.getgid()
        konten = {"markus": self.home, "lena": self.kid}
        self.mod.pwd = types.SimpleNamespace(getpwnam=lambda n: types.SimpleNamespace(
            pw_dir=str(konten[n]), pw_uid=uid, pw_gid=gid) if n in konten else (_ for _ in ()).throw(KeyError(n)))
        self.mod.admins = lambda: ["markus"]

    def test_eine_festplatte_spiele_wandern(self):
        sa = self.home / ".local/share/Steam/steamapps"
        manifest(sa, 620, "Portal 2")
        manifest(sa, 730, "Halb fertig", flags="1026")                 # Update läuft: bleibt
        (sa / "compatdata/620/pfx").mkdir(parents=True)
        (self.tmp / "kinderkonten").write_text("")
        self.mod.move_home_games()
        self.assertTrue((sa / "appmanifest_620.acf").exists(), "ohne Kinderkonto wird nichts verschoben")
        (self.tmp / "kinderkonten").write_text("lena\n")
        self.mod.move_home_games()
        ziel = self.shared / "steamapps"
        self.assertTrue((ziel / "appmanifest_620.acf").exists())
        self.assertTrue((ziel / "common/Portal 2/spiel.exe").exists())
        self.assertTrue((ziel / "compatdata/620/pfx").is_dir())
        self.assertFalse((sa / "common/Portal 2").exists())
        self.assertTrue((sa / "appmanifest_730.acf").exists())
        vdf = (sa / "libraryfolders.vdf").read_text()
        self.assertIn(str(self.shared), vdf)

    def test_kinderkonto_proton_und_bibliothek(self):
        (self.tmp / "kinderkonten").write_text("lena\n")
        (self.kid / ".local/share/Steam/steamapps").mkdir(parents=True)
        self.mod.setup_kids()
        cfg = self.mod.steam.parse_vdf((self.kid / ".local/share/Steam/config/config.vdf").read_text())
        self.assertEqual(cfg["InstallConfigStore"]["Software"]["Valve"]["Steam"]["CompatToolMapping"]["0"]["name"],
                         "gibeon-proton")
        self.assertIn(str(self.shared), (self.kid / ".local/share/Steam/steamapps/libraryfolders.vdf").read_text())

    def test_ntfs_fstab_fuer_alle(self):
        (self.tmp / "fstab").write_text("# Creative OS\nUUID=ABCD /var/mnt/Spiele ntfs3 uid=1000,gid=1000,umask=022,nofail 0 0\n")
        self.mod.blockinfo = lambda dev: {"uuid": "ABCD", "fstype": "ntfs", "rm": False, "hotplug": False}
        self.mod.group_gid = lambda: 977
        self.mod.fix_fstab("/dev/sdb1", str(self.tmp), "ntfs3")
        zeile = (self.tmp / "fstab").read_text().splitlines()[1]
        self.assertIn("gid=977", zeile)
        self.assertIn("umask=002", zeile)
        self.assertIn("uid=1000", zeile)
        self.assertNotIn("umask=022", zeile)

    def test_interne_platte_fest_einbinden(self):
        (self.tmp / "fstab").write_text("")
        self.mod.blockinfo = lambda dev: {"uuid": "1234-uuid", "fstype": "ext4", "rm": False, "hotplug": False,
                                          "label": "Spiele 5TB"}
        self.mod.fix_fstab("/dev/sdb1", "/run/media/markus/Spiele 5TB", "ext4")
        text = (self.tmp / "fstab").read_text()
        self.assertIn("UUID=1234-uuid " + str(self.tmp / "mnt/Spiele_5TB") + " ext4 defaults,nofail", text)
        # USB-Platten bleiben, wie sie sind
        (self.tmp / "fstab").write_text("")
        self.mod.blockinfo = lambda dev: {"uuid": "usb", "fstype": "ext4", "rm": True, "hotplug": True}
        self.mod.fix_fstab("/dev/sdc1", "/run/media/markus/Stick", "ext4")
        self.assertEqual((self.tmp / "fstab").read_text(), "")


class NeuerPfadTest(unittest.TestCase):
    def test_gleiche_bibliothek_neuer_pfad(self):
        from creative_gamelauncher import steam
        tmp = Path(tempfile.mkdtemp())
        lib = tmp / "mnt/Spiele/SteamLibrary"
        (lib / "steamapps").mkdir(parents=True)
        (lib / "libraryfolder.vdf").write_text('"libraryfolder"\n{\n\t"contentid"\t\t"4711"\n}\n')
        root = tmp / "Steam"
        (root / "steamapps").mkdir(parents=True)
        (root / "steamapps/libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"' + str(root) + '"\n\t}\n'
            '\t"1"\n\t{\n\t\t"path"\t\t"/run/media/markus/Spiele/SteamLibrary"\n\t\t"contentid"\t\t"4711"\n\t}\n}\n')
        self.assertTrue(steam._register(root, lib))
        data = steam.parse_vdf((root / "steamapps/libraryfolders.vdf").read_text())["libraryfolders"]
        self.assertEqual(len(data), 2)
        self.assertEqual(data["1"]["path"], str(lib))


class KinderSitzungTest(unittest.TestCase):
    def test_desktop_modus_nur_fuer_diese_sitzung(self):
        s = (ROOT / "shell/session/creative-shell-supervisor").read_text(encoding="utf-8")
        self.assertIn('"${sitzung:-1}"', s)
        self.assertIn("gibeon-kinder-waechter", s)
        b = (ROOT / "gamelauncher/creative_gamelauncher/backend.py").read_text(encoding="utf-8")
        self.assertIn('frei.write_text(os.environ.get("XDG_SESSION_ID") or "1")', b)

    def test_waechter_beendet_gesperrte_sitzung(self):
        tmp = Path(tempfile.mkdtemp())
        b = tmp / "bin"
        b.mkdir()
        log = tmp / "log"
        (b / "loginctl").write_text(f'#!/bin/sh\necho "$*" >> {log}\n'
                                    'case "$1" in show-session) [ -e ' + str(tmp / "weg") + ' ] && exit 1\n'
                                    '  echo State=active; echo Active=yes; echo LockedHint=yes;;\n'
                                    '  terminate-session) touch ' + str(tmp / "weg") + ';; esac\n')
        (b / "sleep").write_text("#!/bin/sh\nexit 0\n")
        (b / "logger").write_text("#!/bin/sh\nexit 0\n")
        for f in b.iterdir():
            f.chmod(0o755)
        r = subprocess.run(["bash", str(ROOT / "users/gibeon-kinder-waechter"), "7"], capture_output=True, text=True,
                           env=dict(os.environ, PATH=f"{b}:{os.environ['PATH']}"), timeout=20)
        self.assertEqual(r.returncode, 0)
        self.assertIn("terminate-session 7", log.read_text())


if __name__ == "__main__":
    unittest.main()
