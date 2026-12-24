"""Art im klassischen Aufbau: Werkzeugleiste, Paletten, Protokoll mit benannten Schritten."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "art" / "creative_art" / "__main__.py").read_text(encoding="utf-8")


def test_klassische_paletten_und_menues():
    for name in ('tr("Navigator")', 'tr("Farbe")', 'tr("Farbfelder")', 'tr("Ebenen")', 'tr("Protokoll")',
                 'tr("B&ild")', 'tr("&Ebene")', 'tr("&Auswahl")', 'tr("&Fenster")'):
        assert name in SRC, name
    assert '("hand", tr("Hand"), "H"' in SRC and '("zoom", tr("Zoom"), "Z"' in SRC
    assert 'self.action(tr("Farben tauschen"), self.swap_colors, "X")' in SRC


def test_protokoll_benennt_und_springt():
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from PySide6.QtGui import QGuiApplication; app = QGuiApplication([])\n"
        "from PySide6.QtCore import QSize\n"
        "from creative_art.document import Document, transparent\n"
        "d = Document(transparent(QSize(20, 20)))\n"
        "d.add_layer('A'); d.label_hint = 'Pinsel'; d.checkpoint(); d.add_layer('B')\n"
        "assert d.history_names() == (['Neue Ebene', 'Pinsel', 'Neue Ebene'], []), d.history_names()\n"
        "d.go_to(1)\n"
        "assert d.history_names() == (['Neue Ebene'], ['Pinsel', 'Neue Ebene']), d.history_names()\n"
        "d.go_to(3); assert len(d.layers) == 3 and not d.redo\n"
        "print('ok')\n" % str(ROOT / "art"))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=60)
    assert out.stdout.strip().endswith("ok"), out.stderr


def test_selbsttest_im_neuen_aufbau():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(ROOT / "art"))
    out = subprocess.run([sys.executable, "-m", "creative_art", "--selftest"], capture_output=True,
                         text=True, env=env, timeout=120, cwd=str(ROOT / "art"))
    assert "Selbsttest bestanden" in out.stdout, out.stderr[-2000:]
