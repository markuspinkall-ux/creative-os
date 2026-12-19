"""Aurora-Widgets: Kalender liest iCal (auch Wiederholungen), Börse/Radar-Hilfen, Widgets im Schreibtisch."""
import datetime as dt
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _reine_funktionen(datei):
    """Die Funktionen vor der Qt-Klasse laden – ohne PySide6."""
    src = (ROOT / datei).read_text(encoding="utf-8")
    teil = src.split("\nclass ")[0]
    for zeile in ("from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot",
                  "from PySide6.QtCore import Property, QObject, QRectF, QTimer, QUrl, Signal, Slot",
                  "from PySide6.QtGui import QColor, QImage, QPainter", "from . import config", "from .mainthread import post"):
        teil = teil.replace(zeile, "")
    ns = {}
    exec(compile(teil, datei, "exec"), ns)
    return ns


ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART;VALUE=DATE:20261224
SUMMARY:Heiligabend
END:VEVENT
BEGIN:VEVENT
DTSTART:20261220T093000
SUMMARY:Zahnarzt\\, Kontrolle
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:19800105
RRULE:FREQ=YEARLY
SUMMARY:Geburtstag
END:VEVENT
BEGIN:VEVENT
DTSTART:20261201T180000
RRULE:FREQ=WEEKLY;UNTIL=20261231T000000
SUMMARY:Training
END:VEVENT
BEGIN:VEVENT
DTSTART:20250101T100000
SUMMARY:Längst vorbei
END:VEVENT
END:VCALENDAR"""


def test_ical():
    ns = _reine_funktionen("shell/creative_shell/desktopwidgets.py")
    ev = ns["ics_events"](ICS, now=dt.datetime(2026, 12, 19, 10))
    titel = [(e["title"], e["start"]) for e in ev]
    assert ("Zahnarzt, Kontrolle", "2026-12-20T09:30") in titel
    assert ("Heiligabend", "2026-12-24T00:00") in titel
    assert ("Geburtstag", "2027-01-05T00:00") in titel
    training = [s for t, s in titel if t == "Training"]
    assert training == ["2026-12-22T18:00", "2026-12-29T18:00"], training      # bis UNTIL
    assert not any(t == "Längst vorbei" for t, _ in titel)
    assert [e["start"] for e in ev] == sorted(e["start"] for e in ev)


def test_radar_kacheln():
    ns = _reine_funktionen("shell/creative_shell/radar.py")
    x, y = ns["tile_xy"](49.79, 9.95)          # Würzburg, Zoom 7
    assert 67 < x < 68 and 43 < y < 44, (x, y)
    tiles, cx, cy, cw, ch = ns["tiles_for"](49.79, 9.95)
    assert 4 <= len(tiles) <= 9 and cw >= ns["WIDTH"] + cx and ch >= ns["HEIGHT"] + cy
    assert ns["ZOOM"] <= 7 and ns["FRAMES"] * len(tiles) < 100          # RainViewer: max. Zoom 7, < 100 Abrufe/Minute


def test_widgets_im_schreibtisch():
    qml = (ROOT / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text(encoding="utf-8")
    for teil in ('key: "weather"', 'key: "kalender"', 'key: "boerse"', "component WidgetHead", "radar.frames",
                 "radar.attribution", "calendarWidget.data", "stocksWidget.data", 'icon: "code"'):
        assert teil in qml, teil
    main = (ROOT / "shell/creative_shell/__main__.py").read_text(encoding="utf-8")
    assert '"weather", "kalender", "boerse"' in main and 'DesktopWidget("Calendar")' in main and "Radar(models[\"weatherWidget\"])" in main
    app = (ROOT / "shell/creative_shell/widgets_app.py").read_text(encoding="utf-8")
    assert '("kalender", tr("Kalender")' in app and '("boerse", tr("Börse")' in app
    assert "setWidgetMonitor" not in app and "QComboBox" not in app     # keine Monitor-Auswahl mehr


def test_anmeldung_im_aurora_design():
    login = ROOT / "login/creative"
    main = (login / "Main.qml").read_text(encoding="utf-8")
    assert 'source: "AuroraLive.qml"' in main and 'aurora/bild.svg' in main
    assert "readonly property bool light: true" in main and 'accent: "#4f5be3"' in main
    assert "id: loginCard" in main and "WelleLive" not in main
    for f in ("grund.svg", "bild.svg", "ebenen.json"):
        assert (login / "aurora" / f).exists(), f
    import json
    data = json.loads((login / "aurora/ebenen.json").read_text())
    desk = json.loads((ROOT / "shell/creative_shell/qml/Creative/wallpapers/szenen/aurora/ebenen.json").read_text())
    assert data == desk, "Anmeldung und Schreibtisch zeigen dieselben Wellen"


def test_bildschirmzeit(tmp_path):
    import os
    import subprocess
    import sys
    env = dict(os.environ, GIBEON_KINDERZEIT_DIR=str(tmp_path / "z"))
    tool = str(ROOT / "users/gibeon-kinderzeit")
    run = lambda *a: subprocess.run([sys.executable, tool, *a], env=env, capture_output=True, text=True)
    assert run("limit", "lena", "90").returncode == 0
    assert run("plus", "lena", "15").returncode == 0
    import json
    stand = json.loads(run("stand", "lena").stdout)
    assert stand["limit"] == 90 and stand["bonus"] == 15 and stand["minuten"] == 0
    assert run("limit", "Lena; rm", "5").returncode != 0          # nur gültige Namen
    assert run("limit", "lena", "0").returncode == 0
    assert json.loads(run("stand", "lena").stdout)["limit"] == 0
    helper = (ROOT / "users/creative-users-helper").read_text(encoding="utf-8")
    assert "kind-zeit)" in helper and "kind-zeit-plus)" in helper
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "systemctl enable gibeon-kinderzeit.timer" in cf
    qml = (ROOT / "gamelauncher/creative_gamelauncher/qml/Kinder.qml").read_text(encoding="utf-8")
    for teil in ("launcher.zeitAus", "Für heute ist Schluss!", "launcher.zeitPlus(", "win.bereiche", "zeitRing"):
        assert teil in qml, teil
    be = (ROOT / "gamelauncher/creative_gamelauncher/backend.py").read_text(encoding="utf-8")
    assert 'if not os.environ.get("GIBEON_KINDERKONTO"):\n            return' in be      # nie außerhalb der Kindersitzung beenden


def test_installer_aurora():
    css = (ROOT / "image/netinstall/installer/anaconda-gtk.css").read_text(encoding="utf-8")
    assert "@define-color creative_accent  #4f5be3;" in css and "@define-color creative_surface #ffffff;" in css
    assert "#8fb3ff" not in css and "#12151b" not in css
    for f in (ROOT / "image/netinstall/installer/rnotes").glob("*.svg"):
        t = f.read_text(encoding="utf-8")
        assert "M56 38c8 6" not in t and "gband" in t, f.name          # Rakete raus, G rein
    qml = (ROOT / "installer/creative_installer/qml/Main.qml").read_text(encoding="utf-8")
    assert '"rocket"' not in qml and "logoUrl" in qml


def test_gamehub_sperre_grub_aurora():
    hub = (ROOT / "gamelauncher/creative_gamelauncher/qml/Main.qml").read_text(encoding="utf-8")
    assert 'text: "Game Hub"' in hub and "launcher.wallpaper" in hub
    sperre = (ROOT / "shell/lockscreen/style-lockscreen.py").read_text(encoding="utf-8")
    assert 'Kirigami.Theme.highlightColor: "#4f5be3"' in sperre and "porzellan" not in sperre
    for t in ("image/grub-theme/theme.txt", "image/netinstall/grub-theme/theme.txt"):
        text = (ROOT / t).read_text(encoding="utf-8")
        assert 'desktop-color: "#eef0f8"' in text and "#dce6ff" not in text, t
