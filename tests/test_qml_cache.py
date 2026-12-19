"""Nach Updates keine alten Oberflächen: ostree gibt allen Dateien unter /usr dieselbe Zeit, Qt würde
zwischengespeicherte QML-Fassungen sonst weiterverwenden (z. B. alte Farben am Anmeldebildschirm)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_anmeldebildschirm_ohne_qml_zwischenspeicher():
    conf = (ROOT / "login/sddm-creative.conf").read_text(encoding="utf-8")
    env = next(l for l in conf.splitlines() if l.startswith("GreeterEnvironment="))
    assert "QML_DISABLE_DISK_CACHE=1" in env and "QML_XHR_ALLOW_FILE_READ=1" in env


def test_sitzung_leert_qmlcache_nach_update():
    s = (ROOT / "shell/session/creative-session").read_text(encoding="utf-8")
    assert "ostree=" in s and "-name qmlcache" in s and "gibeon-qml-stand" in s
