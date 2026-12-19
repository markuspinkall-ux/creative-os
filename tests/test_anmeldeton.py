"""Anmelde-Ton „Aurora-Schimmer“: eigener Klang liegt bei und kommt vor den System-Klängen."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_eigener_anmeldeton():
    ton = ROOT / "shell/creative_shell/klaenge/anmelden.oga"
    assert ton.is_file() and ton.read_bytes()[:4] == b"OggS" and 10_000 < ton.stat().st_size < 200_000
    src = (ROOT / "shell/creative_shell/loginsound.py").read_text(encoding="utf-8")
    assert src.index('"anmelden.oga"') < src.index("desktop-login.oga")
    assert (ROOT / "tools/klang/aurora-schimmer.py").is_file()
