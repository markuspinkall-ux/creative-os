"""Systemsteuerung › Updates: früheren Stand erkennen (rpm-ostree status --json)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "settings"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "shell"))

try:
    from creative_settings.system import frueherer_stand
except ImportError as error:  # ohne PySide6
    frueherer_stand = None
    GRUND = str(error)


@unittest.skipIf(frueherer_stand is None, "PySide6 fehlt")
class FruehererStand(unittest.TestCase):
    def test_normal(self):
        deps = [{"booted": True, "version": "45.20261213"},
                {"version": "45.20261212", "timestamp": 1765500000,
                 "container-image-reference": "ostree-image-signed:docker://ghcr.io/x/gibeon-os:latest"}]
        vorher, vorgemerkt = frueherer_stand(deps)
        self.assertEqual(vorher["version"], "45.20261212")
        self.assertEqual(vorher["kanal"], "stabil")
        self.assertTrue(vorher["datum"])
        self.assertFalse(vorgemerkt)

    def test_update_geladen(self):
        deps = [{"staged": True, "version": "neu"}, {"booted": True, "version": "jetzt"}, {"version": "alt"}]
        vorher, vorgemerkt = frueherer_stand(deps)
        self.assertEqual(vorher["version"], "alt")
        self.assertFalse(vorgemerkt)

    def test_vorgemerkt(self):
        deps = [{"version": "alt"}, {"booted": True, "version": "jetzt"}]
        vorher, vorgemerkt = frueherer_stand(deps)
        self.assertEqual(vorher["version"], "alt")
        self.assertTrue(vorgemerkt)

    def test_nichts_da(self):
        self.assertEqual(frueherer_stand([{"booted": True, "version": "jetzt"}]), ({}, False))


if __name__ == "__main__":
    unittest.main()
