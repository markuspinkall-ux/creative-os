"""Let it snow, lebendiger Hintergrund und Game-Hub-Turbo."""

import datetime
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("PySide6")
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "settings"))

from creative_shell import jahreszeit as J  # noqa: E402
from creative_shell import turbo as T  # noqa: E402
from creative_settings import luefter_kern as K  # noqa: E402


# ---- Lebendiger Hintergrund ----------------------------------------------------------------------
def test_tageszeit_farben():
    assert J.tageszeit(13)["staerke"] == 0                     # mittags klar
    nacht, abend, morgen = J.tageszeit(23.5), J.tageszeit(18.5), J.tageszeit(7)
    assert nacht["staerke"] > 0.2 and nacht["oben"] == "#1b2a70"
    assert abend["oben"] == "#ffb07a" and morgen["oben"] == "#ffd9b0"
    # weicher Übergang: zwischen Tag und Abend halb so stark, Farbe schon die des Abends
    m = J.tageszeit(17.25)
    assert 0 < m["staerke"] < abend["staerke"] and m["oben"] == "#ffb07a"
    assert J.tageszeit(24.5) == J.tageszeit(0.5)


def test_wetter_schicht():
    assert J.wetter(None)[1] == 0 and J.wetter(0)[1] == 0
    assert J.wetter(63)[0] == "#7d91b6"          # Regen
    assert J.wetter(73)[0] == "#ffffff" and J.wetter(73)[1] > 0      # Schnee
    assert J.wetter(45)[1] > J.wetter(3)[1] > 0  # Nebel milchiger als bedeckt
    assert J.wetter(95)[0] == "#3f4a72"          # Gewitter


# ---- Let it snow -------------------------------------------------------------------------------
def test_schnee_nur_im_dezember_und_januar():
    assert J.schneesaison(datetime.date(2026, 12, 24))
    assert J.schneesaison(datetime.date(2027, 1, 31))
    assert not J.schneesaison(datetime.date(2027, 2, 1))
    assert not J.schneesaison(datetime.date(2026, 11, 30))


def _qt():
    from PySide6.QtCore import QCoreApplication
    return QCoreApplication.instance()


@pytest.mark.skipif(_qt() is None and os.environ.get("CI_KEIN_QT"), reason="kein Qt")
def test_schneefall_ablauf(monkeypatch, tmp_path):
    """Schnee fällt, die Decke wächst, nach dem Schneefall schmilzt sie – ohne Qt-Anwendung."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(J, "schneesaison", lambda heute=None: True)
    j = J.Jahreszeit.__new__(J.Jahreszeit)                # ohne Timer/Watcher (keine Qt-Anwendung nötig)
    J.QObject.__init__(j)
    j._snowing, j._level, j._snow_left = False, 0.0, 0
    started = []
    j._snow_timer = type("T", (), {"start": lambda s: started.append(1), "stop": lambda s: started.append(0)})()
    j.letItSnow()
    assert j._snowing and j._snow_left == J.SCHNEE_SEKUNDEN
    for _ in range(J.SCHNEE_SEKUNDEN):
        j._snow_step()
    assert not j._snowing and j._level == pytest.approx(1.0)
    for _ in range(J.SCHMELZEN_SEKUNDEN // 2):
        j._snow_step()
    assert 0.4 < j._level < 0.6                             # halb geschmolzen
    for _ in range(J.SCHMELZEN_SEKUNDEN):
        j._snow_step()
    assert j._level == 0 and started[-1] == 0               # Timer aus, nichts läuft mehr
    j.letItSnow(); j.letItSnow()                            # zweiter Klick beendet den Schneefall
    assert not j._snowing
    monkeypatch.setattr(J, "schneesaison", lambda heute=None: False)
    j.letItSnow()
    assert not j._snowing                                   # außerhalb der Saison: nichts


def test_schnee_bausteine():
    creative = ROOT / "shell/creative_shell/qml/Creative"
    qmldir = (creative / "qmldir").read_text()
    assert "Schneefall 1.0 Schneefall.qml" in qmldir and "SchneeKnopf 1.0 SchneeKnopf.qml" in qmldir
    for f in ("flocke.png", "kristall.png"):
        assert (creative / "schnee" / f).stat().st_size < 10_000
    tb = (ROOT / "shell/creative_shell/qml/surfaces/Taskbar.qml").read_text()
    assert "visible: jahreszeit.snowSeason" in tb and "jahreszeit.letItSnow()" in tb
    wp = (ROOT / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text()
    assert "Schneefall {" in wp and "jahreszeit.livingWallpaper" in wp
    sf = (creative / "Schneefall.qml").read_text()
    assert "paused: snow.paused" in sf                    # verdeckt: anhalten


# ---- Game-Hub-Turbo ----------------------------------------------------------------------------
def _proc(tmp_path, procs):
    for pid, (comm, args) in procs.items():
        d = tmp_path / str(pid)
        d.mkdir()
        (d / "comm").write_text(comm + "\n")
        (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in args) + b"\0")
    (tmp_path / "self").mkdir()
    return tmp_path


def test_spiel_erkennen(tmp_path):
    p = _proc(tmp_path, {
        10: ("steam", ["/usr/bin/steam"]),
        11: ("reaper", ["reaper", "SteamLaunch", "AppId=1145350", "--", "proton", "waitforexitandrun", "hades2.exe"]),
    })
    assert T.laufendes_spiel(p) == "1145350"


def test_kein_spiel(tmp_path):
    p = _proc(tmp_path, {
        20: ("reaper", ["reaper", "SteamLaunch", "AppId=0"]),          # Steam selbst / Shader-Vorbereitung
        21: ("python3", ["python3", "-m", "creative_shell"]),
    })
    assert T.laufendes_spiel(p) is None
    assert T.laufendes_spiel(tmp_path / "fehlt") is None


def test_fps_anzeige(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    env, conf = T.fps_dateien()
    assert T.fps_setzen(True)
    assert "MANGOHUD=1" in env.read_text() and "toggle_hud=Shift_R+F12" in conf.read_text()
    conf.write_text("fps\n# eigene Einstellungen\n")          # eigene MangoHud-Datei bleibt unangetastet
    assert T.fps_setzen(True) and conf.read_text().startswith("fps")
    assert T.fps_setzen(False) and not env.exists()


def test_luefter_beim_spielen(tmp_path):
    assert K.spiel_modus("leise") == "leistung" and K.spiel_modus("ausgewogen") == "leistung"
    assert K.spiel_modus("auto") == "auto" and K.spiel_modus("eigen") == "eigen"
    assert not K.spiel_laeuft(tmp_path)
    (tmp_path / "1000").mkdir()
    f = tmp_path / "1000" / "gibeon-turbo"
    f.write_text("1145350")
    assert K.spiel_laeuft(tmp_path)
    assert not K.spiel_laeuft(tmp_path, jetzt=time.time() + K.TURBO_LAUFZEIT + 5)   # alte Datei zählt nicht
    daemon = (ROOT / "luefter/gibeon-luefter").read_text()
    assert daemon.count("kern.spiel_modus(") == 2


def test_turbo_an_und_aus(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    calls = []
    monkeypatch.setattr(T, "_still", calls.append)
    monkeypatch.setattr(T.shutil, "which", lambda _n: None)
    t = T.GameTurbo.__new__(T.GameTurbo)
    T.QObject.__init__(t)

    class Ki:
        def __init__(self):
            self.frei = 0

        def unload_now(self):
            self.frei += 1
    t._ki, t._enabled, t._spiel = Ki(), True, None
    t._dnd_von_uns = t._baloo_von_uns = False
    monkeypatch.setattr(T, "laufendes_spiel", lambda: "1145350")
    t._pruefen()
    assert t._spiel == "1145350" and (tmp_path / "gibeon-turbo").exists() and t._ki.frei == 1
    assert calls and calls[0][-1] == "boolean:true"                  # Nicht stören an
    monkeypatch.setattr(T, "laufendes_spiel", lambda: None)
    t._pruefen()
    assert t._spiel is None and not (tmp_path / "gibeon-turbo").exists()
    assert calls[-1][-1] == "boolean:false"                           # wieder wie vorher
