"""3D Painter: Mal-Seite, Startmenü-Eintrag und Speichername."""

import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

ORDNER = Path(__file__).resolve().parent.parent / "malen3d"


class Malen3D(unittest.TestCase):
    def test_seite_hat_werkzeuge(self):
        html = (ORDNER / "malen.html").read_text()
        for teil in ('data-tool="pinsel"', 'data-tool="pipette"', "GLTFExporter", "GLTFLoader", "qwebchannel.js",
                     "applyBoneTransform", "animations:"):
            self.assertIn(teil, html)

    def test_startmenue(self):
        text = (ORDNER / "gibeon-3dmalen.desktop").read_text()
        self.assertIn("Exec=gibeon-3dmalen %f", text)
        self.assertIn("Icon=gibeon-3dmalen", text)

    def test_speichername(self):
        try:
            import PySide6  # noqa: F401
        except ImportError:
            self.skipTest("PySide6 fehlt")
        loader = importlib.machinery.SourceFileLoader("gibeon_3dmalen", str(ORDNER / "gibeon-3dmalen"))
        spec = importlib.util.spec_from_loader("gibeon_3dmalen", loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
        self.assertEqual(mod.ziel_name("/a/Figur.glb"), "/a/Figur bemalt.glb")
