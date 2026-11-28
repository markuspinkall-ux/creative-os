"""M3U8 Grabber (extras/, persönliche App): Prüfung der App und des Installers."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "extras" / "m3u8-grabber"


def test_selbsttest():
    pytest.importorskip("PySide6.QtWidgets")
    out = subprocess.run([sys.executable, str(APP / "m3u8-grabber"), "--selftest"], capture_output=True, text=True,
                         timeout=120, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Prüfung bestanden" in out.stdout


def test_nicht_im_system():
    # persönliche App: kommt nicht ins Gibeon-OS-Abbild
    for f in ("Containerfile", "Containerfile.apps"):
        assert "m3u8-grabber" not in (ROOT / "image" / f).read_text(encoding="utf-8")


def test_installer_lokal(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}
    subprocess.run(["sh", str(APP / "install.sh")], check=True, env=env, capture_output=True)
    assert (tmp_path / ".local/bin/m3u8-grabber").stat().st_mode & 0o111
    desktop = (tmp_path / ".local/share/applications/m3u8-grabber.desktop").read_text()
    assert f"Exec={tmp_path}/.local/bin/m3u8-grabber" in desktop
    assert (tmp_path / ".local/share/icons/hicolor/scalable/apps/m3u8-grabber.svg").is_file()
    subprocess.run(["sh", str(APP / "install.sh"), "--entfernen"], check=True, env=env, capture_output=True)
    assert not (tmp_path / ".local/bin/m3u8-grabber").exists()
