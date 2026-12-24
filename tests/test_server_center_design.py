"""Server Center im hellen Gibeon-Design (Entwurf „C · Statuszentrale“)."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "server-os" / "center" / "web"


def test_hell_und_ohne_alte_graphit_farben():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    assert "color-scheme: light" in css and "--grund: #eef0f8" in css and "--akzent: #4f5be3" in css
    for alt in ("#101217", "#9cc3ff", "#0b0d11", "#161920", "rgba(255, 255, 255, 0.0"):
        assert alt not in css, alt
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"rgba\(\s*255\s*,\s*255\s*,\s*255", app)


def test_symbol_leiste_und_statusbereich():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert ".leiste { flex: 0 0 96px" in css and ".leiste .marke div" in css     # Schriftzug nur in der Leiste versteckt
    assert 'class="leiste-unten"' in app and 'data-a="abmelden"' in app            # Abmelden bleibt erreichbar
    assert 'id="geraet-name"' in app and 'id="geraet-ip"' in app                   # die Übersicht schreibt weiter hinein
    assert '<section class="status">' in app and 'class="ringe"' in app and "conic-gradient" in css
    assert "Alles läuft rund" in app


def test_logo_ist_gibeon_g():
    logo = (WEB / "logo.svg").read_text(encoding="utf-8")
    g = (Path(__file__).resolve().parents[1] / "shell" / "creative_shell" / "qml" / "Creative" / "gibeon-g.svg").read_text(encoding="utf-8")
    assert logo == g
