"""Mauszeiger „Gibeon“ (lila Pfeil) und Qwen 4 als eigenes Programm im Startmenü."""
import configparser
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THEMA = ROOT / "theme" / "cursor" / "Gibeon"


def _xcursor(pfad):
    roh = pfad.read_bytes()
    magic, kopf, _version, anzahl = struct.unpack_from("<4sIII", roh, 0)
    assert magic == b"Xcur" and kopf == 16
    bilder = []
    for i in range(anzahl):
        typ, nenn, pos = struct.unpack_from("<III", roh, 16 + 12 * i)
        assert typ == 0xFFFD0002
        _l, _t, n2, _v, w, h, xh, yh, _d = struct.unpack_from("<IIIIIIIII", roh, pos)
        assert n2 == nenn and len(roh) >= pos + 36 + w * h * 4
        bilder.append((nenn, w, h, xh, yh))
    return bilder


def test_zeiger_datei():
    bilder = _xcursor(THEMA / "cursors" / "left_ptr")
    assert {b[0] for b in bilder} >= {24, 32, 48, 64, 96}
    for nenn, w, h, xh, yh in bilder:
        assert w == h == nenn
        assert 0 <= xh < w // 3 and 0 <= yh < h // 3        # Spitze oben links


def test_zeiger_aliasse_und_erbe():
    for a in ("default", "arrow", "top_left_arrow"):
        p = THEMA / "cursors" / a
        assert p.is_symlink() and p.resolve().name == "left_ptr"
    assert "Inherits=breeze_cursors" in (THEMA / "index.theme").read_text()


def test_zeiger_ist_standard():
    install = (ROOT / "theme" / "install.sh").read_text()
    assert "cursorTheme=Gibeon" in install and "cp -a cursor/Gibeon /usr/share/icons/Gibeon" in install
    assert "cursor-theme='Gibeon'" in install
    for p in ("theme/gtk/gtk-3.0/settings.ini", "theme/gtk/gtk-4.0/settings.ini"):
        assert "gtk-cursor-theme-name=Gibeon" in (ROOT / p).read_text()
    assert "CursorTheme=Gibeon" in (ROOT / "login" / "sddm-creative.conf").read_text()
    assert 'XCURSOR_THEME="${zeiger:-Gibeon}"' in (ROOT / "shell" / "session" / "creative-session").read_text()


def test_ki_programm_im_startmenue():
    d = configparser.ConfigParser(interpolation=None)
    d.optionxform = str
    d.read(ROOT / "ki" / "creative-ki.desktop", encoding="utf-8")
    e = d["Desktop Entry"]
    assert e["Name"] == "Qwen 4" and e["Exec"] == "creative-ki-chat" and e["Icon"] == "creative-ki"
    assert "org.creativeos.Shell.openKiChat" in (ROOT / "ki" / "creative-ki-chat").read_text()
    cf = (ROOT / "image" / "Containerfile").read_text()
    for z in ("/usr/bin/creative-ki-chat", "/usr/share/applications/creative-ki.desktop",
              "/usr/share/icons/hicolor/scalable/apps/creative-ki.svg"):
        assert z in cf
    assert '"creative-ki.desktop": "KI Tools"' in (ROOT / "shell" / "creative_shell" / "apps.py").read_text()
    assert '"creative-ki.desktop": (None, None)' in (ROOT / "theme" / "apps" / "creative-apps-sync").read_text()
    dbus = (ROOT / "shell" / "creative_shell" / "dbus_service.py").read_text()
    assert "def openKiChat(self)" in dbus
