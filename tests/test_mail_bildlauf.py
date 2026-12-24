"""Mail: helle Bildlaufleisten im Lesebereich (Chromium) und in der Liste (Qt)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lesebereich_hat_helle_bildlaufleisten():
    src = (ROOT / "mail" / "creative-mail").read_text(encoding="utf-8")
    assert "::-webkit-scrollbar-thumb{{background:{C[\"track\"]}" in src
    assert ":root{{color-scheme:light}}" in src
    assert "QScrollBar::handle:horizontal" in src


def test_gtk_voreinstellungen_hell():
    for v in ("gtk-3.0", "gtk-4.0"):
        ini = (ROOT / "theme" / "gtk" / v / "settings.ini").read_text(encoding="utf-8")
        assert "gtk-application-prefer-dark-theme=false" in ini and "Adwaita-dark" not in ini
    inst = (ROOT / "theme" / "install.sh").read_text(encoding="utf-8")
    assert "color-scheme='prefer-light'" in inst and "gtk-theme='Adwaita'" in inst


def test_liste_bildlaufleiste_nicht_schwarz():
    """Eine durchsichtige QScrollBar über einer durchsichtigen Liste erscheint schwarz."""
    src = (ROOT / "mail" / "creative-mail").read_text(encoding="utf-8")
    assert "QScrollBar:vertical {{ background: {C['ground']};" in src
    assert "QScrollBar:vertical {{ background: transparent" not in src
