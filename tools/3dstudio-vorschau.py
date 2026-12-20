"""Vorschau 3D Studio: beide Bereiche („Figur erstellen“, „Bemalen“) als Bild.
   QT_QPA_PLATFORM=offscreen python3 tools/3dstudio-vorschau.py ausgabeordner"""
import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
loader = importlib.machinery.SourceFileLoader("creative3d", str(ROOT / "creative3d/creative-3d"))
spec = importlib.util.spec_from_loader("creative3d", loader)
c3d = importlib.util.module_from_spec(spec)
loader.exec_module(c3d)
c3d.register_scheme()
from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QApplication(sys.argv[:1])
w = c3d.Creative3D(preview_web=False)
w.resize(1240, 780)
w.show()
w.show_area(0)
print("Bemalen verfügbar:", c3d.malen_modul() is not None)


def shot(name):
    w.grab().save(str(out / name))
    print("gespeichert:", name)


QTimer.singleShot(1500, lambda: (shot("3dstudio-erstellen.png"), w.show_area(1)))
QTimer.singleShot(9000, lambda: (shot("3dstudio-bemalen.png"), app.quit()))
sys.exit(app.exec())
