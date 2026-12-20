"""Kino-Widget: aktuelle Kinofilme und Filmsuche über TMDB, Mini-Player als Schreibtisch-Widget,
keine Bildschirmecken."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


def test_tmdb_daten(monkeypatch):
    pytest.importorskip("PySide6")
    from creative_shell import desktopwidgets as dw
    gesehen = []

    def read(url, headers=None):
        gesehen.append((url, headers))
        return json.dumps({"results": [
            {"id": 1, "title": "Leiser Film", "release_date": "2026-12-03", "vote_average": 6.24, "vote_count": 10,
             "poster_path": "/a.jpg", "popularity": 5},
            {"id": 2, "title": "Großer Film", "original_title": "Big Film", "release_date": "2026-12-17",
             "vote_average": 8.0, "vote_count": 300, "popularity": 90},
            {"id": 3, "title": "Ohne", "adult": True},
        ]}).encode()

    monkeypatch.setattr(dw, "read", read)
    data, rows, msg = dw.kino("0123456789abcdef0123456789abcdef")
    assert [f["titel"] for f in data["kino"]] == ["Großer Film", "Leiser Film"]
    gross = data["kino"][0]
    assert gross["original"] == "Big Film" and gross["jahr"] == "2026" and gross["wertung"] == 8.0
    assert gross["link"] == "https://www.themoviedb.org/movie/2" and gross["bild"] == ""
    assert data["kino"][1]["bild"].endswith("/a.jpg")
    assert "region=DE" in gesehen[0][0] and "api_key=" in gesehen[0][0] and "language=de-DE" in gesehen[0][0]
    # Lese-Token geht als Bearer im Kopf, nicht in der Adresse
    dw.filmsuche("eyJhbGciOiJIUzI1NiJ9.eyJhIjoxfQ.abc", "Film")
    url, headers = gesehen[-1]
    assert "api_key" not in url and "query=Film" in url and headers["Authorization"].startswith("Bearer eyJ")


def test_schluessel_pruefung():
    src = (ROOT / "shell/creative_shell/desktopwidgets.py").read_text(encoding="utf-8")
    assert 'self._kind == "Movies"' in src and "TMDB_KEY.fullmatch" in src


def test_kino_ueberall_eingebunden():
    main = (ROOT / "shell/creative_shell/__main__.py").read_text(encoding="utf-8")
    wall = (ROOT / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text(encoding="utf-8")
    assert 'DesktopWidget("Movies")' in main and '"kino": models["kinoWidget"]' in main
    assert 'key: "kino"' in wall and "id: kinoSuche" in wall and 'kinoWidget.setPos' in wall
    assert '("kino", tr("Kino")' in (ROOT / "shell/creative_shell/widgets_app.py").read_text(encoding="utf-8")
    assert '"kino": "desktopWidgetMovies"' in (ROOT / "settings/creative_settings/system.py").read_text(encoding="utf-8")


def test_miniplayer_bleibt_unten():
    src = (ROOT / "shell/creative_shell/miniplayer.py").read_text(encoding="utf-8")
    assert "w.keepBelow = true" in src and "w.skipTaskbar = true" in src and "keepAbove = true" not in src


def test_keine_bildschirmecken():
    sess = (ROOT / "shell/session/creative-session").read_text(encoding="utf-8")
    rc = (ROOT / "shell/kwin/kwinrc").read_text(encoding="utf-8")
    assert "--key overviewEnabled false" in sess and "for ecke in Top TopRight" in sess
    for ecke in ("TopLeft", "TopRight", "BottomLeft", "BottomRight"):
        assert f"{ecke}=None" in rc
