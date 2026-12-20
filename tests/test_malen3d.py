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

    def test_im_3d_studio(self):
        """Seit Dez. 2026 kein eigenes Programm mehr: Bereich „Bemalen“ im 3D Studio."""
        self.assertFalse((ORDNER / "gibeon-3dmalen.desktop").exists())
        studio = (ORDNER.parent / "creative3d/creative-3d").read_text(encoding="utf-8")
        self.assertIn("def malen_modul", studio)
        self.assertIn('tr("Bemalen")', studio)
        desktop = (ORDNER.parent / "creative3d/creative-3d.desktop").read_text(encoding="utf-8")
        self.assertIn("MimeType=model/gltf-binary;", desktop)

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
