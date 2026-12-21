"""Game-Hub-Turbo: Läuft ein Spiel, stellt Gibeon OS alles aufs Spielen um – danach wieder zurück.

Erkennt Steam-Spiele (auch Proton) am Steam-Startprozess „reaper … SteamLaunch AppId=…“, egal ob
sie aus dem Game Hub oder aus Steam gestartet wurden. Solange eins läuft (Schalter „Turbo“ im
Game Hub, Standard an):
  - Nicht stören an (Meldungen landen nur im Benachrichtigungscenter), danach wieder wie vorher
  - die lokale KI (Qwen 4) gibt ihren Grafikspeicher sofort frei
  - die Dateisuche von KDE (Baloo) pausiert, falls sie läuft
  - die Lüftersteuerung nimmt die Kurve „Leistung“ statt „Leise“/„Ausgewogen“ (Datei
    $XDG_RUNTIME_DIR/gibeon-turbo, die der Lüfterdienst sieht; „Automatisch“ und eigene Kurven
    bleiben unangetastet)
FPS-Anzeige (zweiter Schalter): MangoHud für Vulkan-Spiele (auch DXVK/Proton), oben links, klein,
mit Umschalt rechts + F12 aus- und einblendbar; gilt ab der nächsten Anmeldung.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, Signal

from creative_shell import config

TAKT_MS = 4000
DBUS = ["dbus-send", "--session", "--type=method_call", "--dest=org.freedesktop.Notifications",
        "/org/freedesktop/Notifications", "org.gibeon.Benachrichtigungen.NichtStoeren"]

MANGOHUD_CONF = """# Gibeon OS – FPS-Anzeige (Game Hub › FPS). Umschalt rechts + F12 blendet sie aus und ein.
legacy_layout=false
position=top-left
font_size=18
background_alpha=0.35
round_corners=8
table_columns=3
fps
frametime=0
gpu_stats
gpu_temp
cpu_stats
cpu_temp
toggle_hud=Shift_R+F12
"""


def runtime_dir():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")


def laufendes_spiel(proc=Path("/proc")):
    """Steam-AppId des laufenden Spiels (als Text) oder None."""
    try:
        eintraege = os.listdir(proc)
    except OSError:
        return None
    for pid in eintraege:
        if not pid.isdigit():
            continue
        try:
            if (proc / pid / "comm").read_text().strip() != "reaper":
                continue
            args = (proc / pid / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if b"SteamLaunch" not in args:
            continue
        for a in args:
            if a.startswith(b"AppId="):
                appid = a[6:].decode(errors="replace")
                if appid and appid != "0":
                    return appid
    return None


def dnd_an():
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    try:
        return bool(json.loads((Path(base) / "gibeon" / "benachrichtigungen.json").read_text()).get("dnd"))
    except (OSError, ValueError, AttributeError):
        return False


def fps_dateien():
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "environment.d" / "90-gibeon-fps.conf", base / "MangoHud" / "MangoHud.conf"


def fps_setzen(on):
    """FPS-Anzeige für die nächste Anmeldung ein- oder ausschalten."""
    env, conf = fps_dateien()
    try:
        if on:
            env.parent.mkdir(parents=True, exist_ok=True)
            env.write_text("# Gibeon OS – FPS-Anzeige im Spiel (Game Hub › FPS)\nMANGOHUD=1\n", encoding="utf-8")
            if not conf.exists() or "Gibeon OS" in conf.read_text(encoding="utf-8", errors="replace"):
                conf.parent.mkdir(parents=True, exist_ok=True)
                conf.write_text(MANGOHUD_CONF, encoding="utf-8")
        elif env.exists():
            env.unlink()
    except OSError:
        return False
    return True


def _still(cmd):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


class GameTurbo(QObject):
    changed = Signal()

    def __init__(self, ki=None, parent=None):
        super().__init__(parent)
        self._ki = ki
        self._enabled = bool(config.load().get("gameTurbo", True))
        self._spiel = None
        self._dnd_von_uns = False
        self._baloo_von_uns = False
        self._timer = QTimer(self, interval=TAKT_MS)
        self._timer.timeout.connect(self._pruefen)
        self._timer.start()
        try:
            config.config_dir().mkdir(parents=True, exist_ok=True)
            self._watch = QFileSystemWatcher([str(config.config_dir())], self)
            self._watch.directoryChanged.connect(lambda *_: QTimer.singleShot(150, self._reload))
        except OSError:
            self._watch = None

    def _reload(self):
        on = bool(config.load().get("gameTurbo", True))
        if on != self._enabled:
            self._enabled = on
            if not on and self._spiel:
                self._aus()
            self.changed.emit()

    def _pruefen(self):
        spiel = laufendes_spiel() if self._enabled else None
        if spiel and not self._spiel:
            self._spiel = spiel
            self._an()
            self.changed.emit()
        elif not spiel and self._spiel:
            self._aus()
            self.changed.emit()
        if self._spiel:
            self._lebenszeichen()

    def _lebenszeichen(self):
        """Für den Lüfterdienst: Datei frisch halten (eine alte Datei zählt nach 20 s nicht mehr)."""
        try:
            (runtime_dir() / "gibeon-turbo").write_text(self._spiel or "", encoding="utf-8")
        except OSError:
            pass

    def _an(self):
        self._lebenszeichen()
        if not dnd_an():
            self._dnd_von_uns = True
            _still(DBUS + ["boolean:true"])
        if self._ki is not None:
            for name in ("unload_now", "unload"):
                fn = getattr(self._ki, name, None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        pass
                    break
        if shutil.which("balooctl6") and subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "baloo_file"],
                                                        stdout=subprocess.DEVNULL).returncode == 0:
            self._baloo_von_uns = True
            _still(["balooctl6", "suspend"])

    def _aus(self):
        self._spiel = None
        try:
            (runtime_dir() / "gibeon-turbo").unlink()
        except OSError:
            pass
        if self._dnd_von_uns:
            self._dnd_von_uns = False
            _still(DBUS + ["boolean:false"])
        if self._baloo_von_uns:
            self._baloo_von_uns = False
            _still(["balooctl6", "resume"])

    enabled = Property(bool, lambda self: self._enabled, notify=changed)
    active = Property(bool, lambda self: bool(self._spiel), notify=changed)
