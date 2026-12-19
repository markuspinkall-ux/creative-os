"""Broadcast im Tray: Symbol zeigt, ob Mikrofon-Filter oder Kamera-Effekt an sind.

Klick aufs Symbol öffnet ein Menü direkt am Tray (wie Lautstärke und Bluetooth): Mikrofon
rauschfrei an/aus mit Stärke, Kamera-Effekt an/aus mit Hintergrund. Die ganze App gibt es über
„Als Fenster öffnen“. Geschaltet wird über dieselbe Einstellungsdatei wie in der App – der
Hintergrunddienst (creative-broadcastd) liest sie bei jeder Änderung neu.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot


def _cfg_file():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-os" / "broadcast.json"


def _status_file():
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "creative-broadcast" / "status.json"


DEFAULTS = {"voice": False, "voiceStrength": 70, "camera": False, "effect": "blur", "background": ""}
EFFECTS = ("blur", "replace", "green", "none")


def _write_cfg(changes):
    """Nur die genannten Schlüssel ändern, den Rest der Einstellungen (Kamera, Mikrofon …) behalten."""
    path = _cfg_file()
    cfg = _read(path)
    cfg.update(changes)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class BroadcastTray(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._available = shutil.which("creative-broadcast") is not None
        self._state = (False, False, "", "", 70, "blur", "")
        self._timer = QTimer(self)
        self._timer.setInterval(2000)
        self._timer.timeout.connect(self._tick)
        if self._available:
            self._timer.start()
            QTimer.singleShot(800, self._tick)

    def _tick(self):
        cfg = {**DEFAULTS, **_read(_cfg_file())}
        st = _read(_status_file())
        state = (bool(cfg.get("voice")), bool(cfg.get("camera")),
                 str(st.get("voice", "")), str(st.get("camera", "")),
                 int(cfg.get("voiceStrength") or 0), str(cfg.get("effect") or "blur"), str(cfg.get("background") or ""))
        if state != self._state:
            self._state = state
            self.changed.emit()

    @Slot()
    def open(self):
        """Die ganze App als Fenster."""
        subprocess.Popen(["creative-broadcast"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _ensure_daemon(self):
        try:
            r = subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "creative_broadcast.daemon"],
                               capture_output=True, timeout=3)
            if r.returncode != 0 and shutil.which("creative-broadcastd"):
                subprocess.Popen(["creative-broadcastd"], start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass

    def _set(self, **changes):
        try:
            _write_cfg(changes)
        except OSError:
            return
        if changes.get("voice") or changes.get("camera"):
            self._ensure_daemon()
        self._tick()

    @Slot(bool)
    def setVoice(self, on):
        self._set(voice=bool(on))

    @Slot(int)
    def setStrength(self, value):
        self._set(voiceStrength=max(0, min(100, int(value))))

    @Slot(bool)
    def setCamera(self, on):
        self._set(camera=bool(on))

    @Slot(str)
    def setEffect(self, effect):
        # „Eigenes Bild“ braucht ein Bild – das wählt man in der App
        if effect in EFFECTS and (effect != "replace" or self._state[6]):
            self._set(effect=effect)

    def _tip(self):
        voice, cam, vst, cst = self._state[:4]
        parts = ["Broadcast"]
        parts.append(tr("Mikrofon: ") + ("rauschfrei" if voice else "aus"))
        if cam:
            parts.append(tr("Kamera: ") + (tr("wird benutzt") if cst.startswith("aktiv") else tr("bereit")))
        else:
            parts.append(tr("Kamera: aus"))
        return " · ".join(parts)

    available = Property(bool, lambda self: self._available, constant=True)
    active = Property(bool, lambda self: self._state[0] or self._state[1], notify=changed)
    cameraInUse = Property(bool, lambda self: self._state[1] and self._state[3].startswith("aktiv"), notify=changed)
    tooltip = Property(str, _tip, notify=changed)
    voice = Property(bool, lambda self: self._state[0], notify=changed)
    camera = Property(bool, lambda self: self._state[1], notify=changed)
    voiceStatus = Property(str, lambda self: self._state[2], notify=changed)
    cameraStatus = Property(str, lambda self: self._state[3], notify=changed)
    strength = Property(int, lambda self: self._state[4], notify=changed)
    effect = Property(str, lambda self: self._state[5], notify=changed)
    hasBackground = Property(bool, lambda self: bool(self._state[6]), notify=changed)
