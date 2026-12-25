"""Lesestift: Katalog, GME-Kopf, Stift-Erkennung, Laden auf den Stift, Einbindung ins System."""
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "lesestift"), str(ROOT / "shell"), str(ROOT / "dialogs")]

from gibeon_lesestift import kern  # noqa: E402


def gme(pid, datum="20240115", groesse=600):
    b = bytearray(groesse)
    struct.pack_into("<I", b, 0x14, pid)
    t = b"CHOMPTECH DATA FORMAT CopyRight 2009 Ver2.10.0901"
    b[0x20] = len(t)
    b[0x21:0x21 + len(t)] = t
    b[0x21 + len(t):0x29 + len(t)] = datum.encode()
    return bytes(b)


KATALOG = (b"id,version,url,name\n"
           b"100,20240115,https://cdn.example/db/applications/Jahreszeiten.gme,Jahreszeiten\n"
           b"100,20230101,https://cdn.example/db/applications/Jahreszeiten_alt.gme,Jahreszeiten\n"
           b"200,20240301,https://cdn.example/db/applications/Spiel_Monsterjagd.gme,Spiel_Monsterjagd\n"
           b"300,20240301,https://cdn.example/db/applications/Puzzle_Bauernhof.gme,Puzzle_Bauernhof\n"
           b"301,20240301,https://cdn.example/db/applications/Kaese.gme,K\xe4se_Gl\xfcck\n"
           b"kaputt,zeile\n"
           b"400,1,https://cdn.example/db/applications/bild.png,Kein Stift-Inhalt\n")


class Kern(unittest.TestCase):
    def test_katalog(self):
        k = kern.katalog_lesen(KATALOG)
        self.assertEqual(sorted(k), [100, 200, 300, 301])
        self.assertEqual(k[100].version, 20240115)          # höchste Version gewinnt
        self.assertEqual(k[100].datei, "Jahreszeiten.gme")
        self.assertEqual(k[200].bereich, "spiel")
        self.assertEqual(k[300].bereich, "puzzle")
        self.assertEqual(k[301].titel, "Käse Glück")          # ISO-8859-1 wie beim Hersteller
        self.assertEqual(k[100].bereich, "buch")

    def test_suche(self):
        k = kern.katalog_lesen(KATALOG)
        self.assertEqual([p.pid for p in kern.suchen(k, "kase")], [301])
        self.assertEqual([p.pid for p in kern.suchen(k, "MONSTER")], [200])
        self.assertEqual([p.pid for p in kern.suchen(k, "", "puzzle")], [300])
        self.assertEqual(len(kern.suchen(k, "")), 4)

    def test_gme_kopf(self):
        self.assertEqual(kern.gme_kopf(gme(1234, "20211231")), (1234, 20211231))
        self.assertIsNone(kern.gme_kopf(b"\x00" * 10))
        self.assertIsNone(kern.gme_kopf(b"PNG" + b"\xff" * 300))

    def test_stift_und_zustand(self):
        k = kern.katalog_lesen(KATALOG)
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(kern.ist_stift(d, "USB-STICK"))
            self.assertTrue(kern.ist_stift(d, "tiptoi"))
            Path(d, "Jahreszeiten.gme").write_bytes(gme(100, "20230101"))
            Path(d, "notiz.txt").write_text("x")
            self.assertTrue(kern.ist_stift(d))
            inhalt = kern.stift_inhalt(d)
            self.assertEqual([(i.pid, i.version) for i in inhalt], [(100, 20230101)])
            self.assertEqual(kern.zustand(k[100], inhalt), "neuer")
            self.assertEqual(kern.zustand(k[200], inhalt), "fehlt")
            self.assertEqual(kern.stifte_finden([(d, "x"), (d, "x"), ("/gibt/es/nicht", "y")]), [d])

    def test_dateiname(self):
        self.assertEqual(kern.sicherer_dateiname("../../etc/x"), "x.gme")
        self.assertEqual(kern.sicherer_dateiname("A b/c?.gme"), "c_.gme")


class Laden(unittest.TestCase):
    """Ganzer Ablauf mit Qt: Katalog von einer Datei, Buch laden, alte Version ersetzen, löschen."""

    def test_ablauf(self):
        try:
            from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
        except ImportError:
            self.skipTest("PySide6 fehlt")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "srv").mkdir()
            (d / "stift").mkdir()
            (d / "srv" / "Jahreszeiten.gme").write_bytes(gme(100, "20240115", 5000))
            (d / "stift" / "Jahreszeiten_v1.gme").write_bytes(gme(100, "20230101"))
            (d / "katalog.csv").write_text(f"100,20240115,file://{d}/srv/Jahreszeiten.gme,Jahreszeiten\n")
            os.environ.update(GIBEON_LESESTIFT_KATALOG=f"file://{d}/katalog.csv",
                              GIBEON_LESESTIFT_STIFT=str(d / "stift"), GIBEON_LESESTIFT_CACHE=str(d / "cache"))
            os.environ.pop("GIBEON_KINDERKONTO", None)
            app = QCoreApplication.instance() or QCoreApplication([])
            from gibeon_lesestift import backend
            backend.CACHE = d / "cache"
            backend.KINDERKONTO = False
            s = backend.Lesestift()

            def warte(bed, ms=5000):
                loop = QEventLoop()
                t = QTimer(interval=20)
                t.timeout.connect(lambda: loop.quit() if bed() else None)
                t.start()
                QTimer.singleShot(ms, loop.quit)
                loop.exec()
                t.stop()
                return bed()

            self.assertTrue(warte(lambda: s.katalogAnzahl == 1 and s.stiftDa))
            self.assertEqual(s.updates, 1)
            s.alleAktualisieren()
            self.assertTrue(warte(lambda: s.aktiv == 0 and s.updates == 0))
            self.assertEqual(sorted(p.name for p in (d / "stift").iterdir()), ["Jahreszeiten.gme"])
            self.assertEqual(kern.gme_kopf(d / "stift" / "Jahreszeiten.gme"), (100, 20240115))
            self.assertEqual(s.aufDemStift[0]["zustand"], "aktuell")
            s.entfernen(100)
            self.assertEqual(list((d / "stift").iterdir()), [])
            del app


class System(unittest.TestCase):
    def test_einbindung(self):
        cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
        for teil in ("COPY lesestift/gibeon_lesestift /usr/lib/gibeon-lesestift/gibeon_lesestift",
                     "/usr/bin/gibeon-lesestift", "gibeon-lesestift.desktop",
                     "/usr/lib/gibeon-lesestift/gibeon_lesestift/qml/Main.qml"):
            self.assertIn(teil, cf)
        desk = (ROOT / "lesestift" / "gibeon-lesestift.desktop").read_text(encoding="utf-8")
        self.assertIn("Categories=Education;", desk)     # Kinder-Launcher: Bereich „Lernen“
        self.assertIn("gibeon-lesestift.desktop",
                      (ROOT / "gamelauncher/creative_gamelauncher/backend.py").read_text(encoding="utf-8"))
        # nur im Kinder-Launcher: im Startmenü ausgeblendet
        self.assertIn("NoDisplay=true", desk)
        self.assertIn("Name=tiptoi", desk)
        self.assertNotIn('"gibeon-lesestift.desktop"', (ROOT / "theme/apps/creative-apps-sync").read_text(encoding="utf-8"))
        self.assertIn('"gibeon-lesestift.desktop"}', (ROOT / "shell/creative_shell/apps.py").read_text(encoding="utf-8"))

    def test_kinder_loeschen_aus(self):
        qml = (ROOT / "lesestift/gibeon_lesestift/qml/Main.qml").read_text(encoding="utf-8")
        self.assertIn("!stift.kinder", qml)
        self.assertIn("if KINDERKONTO:\n            return",
                      (ROOT / "lesestift/gibeon_lesestift/backend.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
