"""Taskleiste und Startmenü: App-Symbole im Tray-Stil (ohne runde Fläche)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
QML = ROOT / "shell" / "creative_shell" / "qml"


def test_taskbutton_ohne_runde_flaeche():
    q = (QML / "Creative" / "TaskButton.qml").read_text(encoding="utf-8")
    assert "iconFiles.flat(" in q and "iconFiles.app(" not in q
    assert "radius: 15" not in q           # keine runde Fläche hinter dem Symbol
    start = (QML / "surfaces" / "StartMenu.qml").read_text(encoding="utf-8")
    assert "iconFiles.flat(" in start      # Startmenü wie die Taskleiste (seit #294)


def test_flaches_svg(tmp_path):
    pytest.importorskip("PySide6")
    src = tmp_path / "creative-test.svg"
    tile = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect x="4" y="4" width="56" height="56" rx="16" fill="#232836" stroke="#8fb3ff" stroke-width="2"/>'
            '<path d="M20 20h24v24H20z" fill="#8fb3ff"/></svg>')
    src.write_text(tile, encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "theme" / "icons" / "round-icons.py"), str(src)], check=True)
    assert 'r="29"' in src.read_text(encoding="utf-8")
    code = (
        "import sys, os; sys.path.insert(0, %r); os.environ['XDG_CACHE_HOME'] = %r\n"
        "from creative_shell.icons import flat_svg\n"
        "p = flat_svg(%r); print(p); t = open(p).read()\n"
        "assert 'r=\"29\"' not in t and 'viewBox=\"10 10 44 44\"' in t and 'M20 20h24' in t\n"
        "assert flat_svg('/nicht/da.svg') is None\n"
    ) % (str(ROOT / "shell"), str(tmp_path / "cache"), str(src))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert out.returncode == 0, out.stderr
