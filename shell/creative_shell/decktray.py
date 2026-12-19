"""Deck im Tray: Klick öffnet ein Menü direkt am Tray (verbundene Stream Decks, Helligkeit,
„Als Fenster öffnen“ für den Editor); das Symbol zeigt, ob ein Stream Deck verbunden ist.

Der Gerätedienst (creative-deck --hintergrund) startet mit der Sitzung über den
Supervisor; hier wird nur seine Statusdatei gelesen – kostet nichts.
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


def _status_file():
    base = os.environ.get("XDG_RUNTIME_DIR") or str(Path.home() / ".cache")
    return Path(base) / "creative-deck" / "status.json"


def _config_file():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-deck" / "config.json"


def read_brightness(path=None):
    try:
        data = json.loads((path or _config_file()).read_text(encoding="utf-8"))
        return max(0, min(100, int(data.get("helligkeit", 70))))
    except (OSError, ValueError, TypeError, AttributeError):
        return 70


def write_brightness(value, path=None):
    """Nur „helligkeit“ ändern; der Gerätedienst merkt die Änderung und dimmt sofort."""
    path = path or _config_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["helligkeit"] = max(5, min(100, int(value)))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_devices(path=None):
    """Namen der verbundenen Geräte laut Dienst – leer, wenn keins da ist oder der Dienst ruht."""
    try:
        data = json.loads((path or _status_file()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get("beendet"):
        return []
    out = []
    for dev in data.get("geraete") or []:
        if isinstance(dev, dict):
            out.append(str(dev.get("modell") or "Stream Deck"))
    return out


class DeckTray(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._available = shutil.which("creative-deck") is not None
        self._devices = []
        self._brightness = 70
        self._timer = QTimer(self)
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self._tick)
        if self._available:
            self._timer.start()
            QTimer.singleShot(900, self._tick)

    def _tick(self):
        devices = read_devices()
        brightness = read_brightness()
        if devices != self._devices or brightness != self._brightness:
            self._devices = devices
            self._brightness = brightness
            self.changed.emit()

    @Slot(int)
    def setBrightness(self, value):
        try:
            write_brightness(value)
        except OSError:
            return
        self._tick()

    @Slot()
    def open(self):
        """Den Editor als Fenster öffnen."""
        subprocess.Popen(["creative-deck"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _tip(self):
        if not self._devices:
            return tr("Deck · kein Stream Deck verbunden")
        return "Deck · " + ", ".join(self._devices) + " verbunden"

    available = Property(bool, lambda self: self._available, constant=True)
    connected = Property(bool, lambda self: bool(self._devices), notify=changed)
    tooltip = Property(str, _tip, notify=changed)
    devices = Property("QStringList", lambda self: list(self._devices), notify=changed)
    brightness = Property(int, lambda self: self._brightness, notify=changed)
