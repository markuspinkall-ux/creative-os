"""Lüftersteuerung: Kurven, Prüfung der Einstellungen, Lüfter finden und der Dienst mit nachgebautem hwmon."""

import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="luefter-test-"))
os.environ["CREATIVE_LUEFTER_HWMON"] = str(TMP / "hwmon")
os.environ["CREATIVE_LUEFTER_KONFIG"] = str(TMP / "etc" / "luefter.json")
os.environ["CREATIVE_LUEFTER_STATUS"] = str(TMP / "run" / "status.json")
sys.path.insert(0, str(ROOT / "settings"))

from creative_settings import luefter_kern as kern  # noqa: E402


def datei(p, inhalt):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(inhalt))


def mainboard_bauen():
    """nct6798 mit zwei Lüftern (einer steuerbar mit Smart Fan, einer ohne Stecker), Intel coretemp."""
    hw = TMP / "hwmon"
    for f in hw.glob("*/*"):
        f.unlink()
    datei(hw / "hwmon0" / "name", "coretemp")
    datei(hw / "hwmon0" / "temp1_input", 61000)
    datei(hw / "hwmon0" / "temp1_label", "Package id 0")
    datei(hw / "hwmon0" / "temp2_input", 58000)
    datei(hw / "hwmon0" / "temp2_label", "Core 0")
    nct = hw / "hwmon3"
    datei(nct / "name", "nct6798")
    datei(nct / "fan1_input", 0)          # CPU_FAN-Anschluss leer
    datei(nct / "fan2_input", 812)
    datei(nct / "fan2_label", "SYSFAN")
    datei(nct / "pwm2", 102)
    datei(nct / "pwm2_enable", 5)
    datei(nct / "fan3_input", 0)          # ohne pwm und ohne Drehzahl → weglassen
    return nct


class KurvenTest(unittest.TestCase):
    def test_kurve(self):
        k = [[40, 30], [60, 50], [80, 100]]
        self.assertEqual(kern.kurve_wert(k, 20), 30)
        self.assertEqual(kern.kurve_wert(k, 50), 40)
        self.assertEqual(kern.kurve_wert(k, 70), 75)
        self.assertEqual(kern.kurve_wert(k, 95), 100)
        self.assertIsNone(kern.kurve_wert(k, None))

    def test_profile_gueltig(self):
        for gruppe, profile in kern.PROFILE.items():
            for name, k in profile.items():
                kern._kurve_pruefen(k, f"{gruppe}/{name}")
                self.assertEqual(k[-1][1], 100, f"{gruppe}/{name}: muss bei Hitze auf 100 % enden")

    def test_notfall_und_minimum(self):
        k = [[30, 0], [80, 60]]
        self.assertEqual(kern.ziel_prozent(k, 35, notfall=True), 100)
        self.assertEqual(kern.ziel_prozent(k, 30, False), 0)            # unter 50 °C darf er stehen
        self.assertEqual(kern.ziel_prozent([[30, 0], [90, 0]], 60, False), 20)   # darüber nicht
        self.assertEqual(kern.ziel_prozent([[30, 10], [90, 50]], 30, False, minimum=30), 30)

    def test_glaetten(self):
        self.assertEqual(kern.glaetten(30, 90), 50)    # schnell hoch
        self.assertEqual(kern.glaetten(60, 30), 56)    # langsam runter
        self.assertEqual(kern.glaetten(None, 42), 42)


class PruefenTest(unittest.TestCase):
    def test_standard(self):
        d = kern.pruefen({})
        self.assertEqual(d["grafikkarte"]["modus"], "auto")
        self.assertEqual(d["gehaeuse"]["quelle"], "max")

    def test_fehler(self):
        for falsch in ({"grafikkarte": {"modus": "turbo"}},
                       {"gehaeuse": {"modus": "eigen", "kurve": [[50, 30], [40, 60]]}},
                       {"gehaeuse": {"modus": "eigen", "kurve": [[50, 130], [60, 60]]}},
                       {"gehaeuse": {"quelle": "ram"}},
                       {"luefter": {"../etc/passwd": {}}}):
            with self.assertRaises(kern.KonfigFehler, msg=falsch):
                kern.pruefen(falsch)

    def test_namen_gekuerzt(self):
        d = kern.pruefen({"luefter": {"nct6798/pwm2": {"name": "x" * 99, "gesteuert": 0}}})
        self.assertEqual(len(d["luefter"]["nct6798/pwm2"]["name"]), 40)
        self.assertFalse(d["luefter"]["nct6798/pwm2"]["gesteuert"])


class FindenTest(unittest.TestCase):
    def test_luefter_und_temperatur(self):
        mainboard_bauen()
        fans = kern.gehaeuse_luefter()
        self.assertEqual([f["id"] for f in fans], ["nct6798/pwm2"])
        self.assertTrue(fans[0]["steuerbar"])
        self.assertEqual(fans[0]["rpm"], 812)
        self.assertEqual(fans[0]["label"], "SYSFAN")
        self.assertEqual(kern.cpu_temp(), 61.0)


def dienst_laden():
    pfad = ROOT / "luefter" / "gibeon-luefter"
    loader = importlib.machinery.SourceFileLoader("gibeon_luefter", str(pfad))
    spec = importlib.util.spec_from_loader("gibeon_luefter", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class DienstTest(unittest.TestCase):
    def setUp(self):
        self.nct = mainboard_bauen()
        self.mod = dienst_laden()

    def konfig(self, daten):
        kern.KONFIG.parent.mkdir(parents=True, exist_ok=True)
        kern.KONFIG.write_text(json.dumps(kern.pruefen(daten)))
        os.utime(kern.KONFIG, None)

    def test_auto_fasst_nichts_an(self):
        self.konfig({})
        d = self.mod.Dienst()
        st = d.durchgang()
        self.assertEqual((self.nct / "pwm2_enable").read_text(), "5")
        self.assertEqual(st["luefter"][0]["gesteuert"], False)
        self.assertEqual(st["cpu"], 61.0)

    def test_kurve_setzen_und_zurueckgeben(self):
        self.konfig({"gehaeuse": {"modus": "eigen", "quelle": "cpu", "kurve": [[40, 20], [80, 60]]}})
        d = self.mod.Dienst()
        st = d.durchgang()
        self.assertEqual((self.nct / "pwm2_enable").read_text(), "1")
        # 61 °C → 41 % → 105 von 255
        self.assertEqual((self.nct / "pwm2").read_text(), str(round(41 * 2.55)))
        self.assertEqual(st["luefter"][0]["prozent"], 41)
        # Lüfter abgewählt → zurück an das Mainboard (Smart Fan, 5)
        self.konfig({"gehaeuse": {"modus": "eigen", "quelle": "cpu", "kurve": [[40, 20], [80, 60]]},
                     "luefter": {"nct6798/pwm2": {"name": "Heck", "gesteuert": False}}})
        d.mtime = None
        st = d.durchgang()
        self.assertEqual((self.nct / "pwm2_enable").read_text(), "5")
        self.assertEqual(st["luefter"][0]["name"], "Heck")

    def test_notfall(self):
        self.konfig({"gehaeuse": {"modus": "leise", "quelle": "cpu"}})
        (TMP / "hwmon" / "hwmon0" / "temp1_input").write_text("93000")
        d = self.mod.Dienst()
        d.zuletzt["nct6798/pwm2"] = 100
        st = d.durchgang()
        self.assertTrue(st["notfall"])
        self.assertEqual((self.nct / "pwm2").read_text(), "255")
        d.an.freigeben()
        self.assertEqual((self.nct / "pwm2_enable").read_text(), "5")


class SeiteTest(unittest.TestCase):
    def test_seite_eingetragen(self):
        main = (ROOT / "settings" / "creative_settings" / "qml" / "Main.qml").read_text(encoding="utf-8")
        self.assertIn('file: "FansPage.qml"', main)
        self.assertTrue((ROOT / "settings" / "creative_settings" / "qml" / "pages" / "FansPage.qml").exists())
        for d in ("icons", "icons-light"):
            self.assertTrue((ROOT / "shell" / "creative_shell" / "qml" / "Creative" / d / "fan.svg").exists())
        cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
        for teil in ("gibeon-luefter-helper", "org.creativeos.luefter.policy", "systemctl enable gibeon-luefter.service"):
            self.assertIn(teil, cf)


if __name__ == "__main__":
    unittest.main()
