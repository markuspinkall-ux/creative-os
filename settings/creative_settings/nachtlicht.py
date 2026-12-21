"""Augen schonen (Systemsteuerung › Darstellung): das Bild wird abends wärmer, morgens wieder normal.

Gerechnet wird vom Nachtlicht in KWin selbst (Gruppe [NightColor] in kwinrc) – es gilt für den ganzen
Bildschirm, auch für Spiele und Videos, und blendet sanft über. Gibeon OS schreibt nur die Einstellungen:
  - Nach Uhrzeit:  ab „Abends“ warm, ab „Morgens“ wieder normal (Mode=Times)
  - Nach der Sonne: Sonnenuntergang und -aufgang am eigenen Ort (Mode=Automatic)
Die Wärme ist die Farbtemperatur am Abend (Kelvin): je kleiner, desto weniger Blau.
"""
try:
    from gibeon_i18n import tr  # noqa: F401
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import configparser
import os
import re
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

GROUP = "NightColor"
WAERME_MIN, WAERME_MAX = 2500, 5500       # Kelvin am Abend: 2500 = sehr warm, 5500 = ganz leicht
STANDARD = {"an": False, "modus": "uhrzeit", "abends": "20:00", "morgens": "07:00", "waerme": 4000}
UEBERGANG = 45                             # Minuten, in denen das Bild sanft umblendet
ZEIT = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def kwinrc():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "kwinrc"


def _uhr(wert, standard):
    """KWin speichert „hhmm“ (z. B. 2000) – für die Anzeige „20:00“."""
    w = str(wert or "").strip()
    if re.fullmatch(r"\d{3,4}", w):
        w = w.zfill(4)
        h, m = int(w[:2]), int(w[2:])
        if h < 24 and m < 60:
            return f"{h:02d}:{m:02d}"
    return standard


def lesen(pfad=None):
    """Aktuelle Einstellungen aus kwinrc (fehlt etwas: Standardwerte)."""
    d = dict(STANDARD)
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        cp.read(pfad or kwinrc(), encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return d
    if not cp.has_section(GROUP):
        return d
    g = cp[GROUP]
    d["an"] = g.get("Active", "false").strip().lower() == "true"
    d["modus"] = "sonne" if g.get("Mode", "Times").strip() in ("Automatic", "Location") else "uhrzeit"
    d["abends"] = _uhr(g.get("EveningBeginFixed"), STANDARD["abends"])
    d["morgens"] = _uhr(g.get("MorningBeginFixed"), STANDARD["morgens"])
    try:
        d["waerme"] = max(WAERME_MIN, min(WAERME_MAX, int(g.get("NightTemperature", STANDARD["waerme"]))))
    except ValueError:
        pass
    return d


def eintraege(d):
    """Schlüssel/Werte für [NightColor] aus den Einstellungen."""
    def hhmm(t):
        h, m = ZEIT.match(t).groups()
        return f"{int(h):02d}{m}"
    return [
        ("Active", "true" if d["an"] else "false"),
        ("Mode", "Automatic" if d["modus"] == "sonne" else "Times"),
        ("EveningBeginFixed", hhmm(d["abends"])),
        ("MorningBeginFixed", hhmm(d["morgens"])),
        ("TransitionTime", str(UEBERGANG)),
        ("NightTemperature", str(int(d["waerme"]))),
        ("DayTemperature", "6500"),
    ]


def schreiben(d):
    """In kwinrc schreiben und KWin Bescheid geben (gilt sofort)."""
    if not shutil.which("kwriteconfig6"):
        return False
    befehle = [["kwriteconfig6", "--file", "kwinrc", "--group", GROUP, "--key", k, "--notify", v]
               for k, v in eintraege(d)]
    try:
        for b in befehle:
            subprocess.run(b, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
        subprocess.Popen(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.KWin", "/KWin",
                          "org.kde.KWin.reconfigure"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def vorschau(waerme):
    """Wärme kurz zeigen, auch tagsüber (KWin blendet nach einigen Sekunden von selbst zurück)."""
    try:
        subprocess.Popen(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.KWin",
                          "/org/kde/KWin/NightLight", "org.kde.KWin.NightLight.preview", f"uint32:{int(waerme)}"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def vorschau_ende():
    try:
        subprocess.Popen(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.KWin",
                          "/org/kde/KWin/NightLight", "org.kde.KWin.NightLight.stopPreview"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


class NachtlichtModel(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._d = lesen()
        self._fehler = ""
        self._vorschau_aus = QTimer(self)
        self._vorschau_aus.setSingleShot(True)
        self._vorschau_aus.setInterval(2500)
        self._vorschau_aus.timeout.connect(vorschau_ende)

    def _setzen(self, **neu):
        d = {**self._d, **neu}
        if d == self._d:
            return
        self._d = d
        self._fehler = "" if schreiben(d) else tr("Die Einstellung konnte nicht übernommen werden.")
        self.changed.emit()

    @Slot(bool)
    def setAn(self, an):
        self._setzen(an=bool(an))

    @Slot(str)
    def setModus(self, modus):
        if modus in ("uhrzeit", "sonne"):
            self._setzen(modus=modus)

    @Slot(str, result=bool)
    def setAbends(self, zeit):
        if not ZEIT.match(zeit.strip()):
            return False
        self._setzen(abends=_uhr(zeit.strip().replace(":", "").zfill(4), self._d["abends"]))
        return True

    @Slot(str, result=bool)
    def setMorgens(self, zeit):
        if not ZEIT.match(zeit.strip()):
            return False
        self._setzen(morgens=_uhr(zeit.strip().replace(":", "").zfill(4), self._d["morgens"]))
        return True

    @Slot(int)
    def setWaerme(self, k):
        k = max(WAERME_MIN, min(WAERME_MAX, int(k)))
        vorschau(k)
        self._vorschau_aus.start()
        self._setzen(waerme=k)

    an = Property(bool, lambda self: self._d["an"], notify=changed)
    modus = Property(str, lambda self: self._d["modus"], notify=changed)
    abends = Property(str, lambda self: self._d["abends"], notify=changed)
    morgens = Property(str, lambda self: self._d["morgens"], notify=changed)
    waerme = Property(int, lambda self: self._d["waerme"], notify=changed)
    waermeMin = Property(int, lambda self: WAERME_MIN, constant=True)
    waermeMax = Property(int, lambda self: WAERME_MAX, constant=True)
    fehler = Property(str, lambda self: self._fehler, notify=changed)
