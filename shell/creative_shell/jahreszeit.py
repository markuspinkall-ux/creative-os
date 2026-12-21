"""Lebendiger Hintergrund und „Let it snow“.

Lebendiger Hintergrund (Systemsteuerung › Darstellung, Standard an): Über den Aurora-Wellen liegt
eine ganz leichte Farbschicht, die sich mit der Tageszeit und dem Wetter (aus dem Wetter-Widget)
langsam ändert – morgens zart pfirsich, tagsüber klar, abends warm, nachts tiefblau; bei Regen
kühler, bei Schnee heller, bei Nebel milchig. Gerechnet wird einmal pro Minute; die Übergänge
blendet QML über eine Minute weich über. Kostet praktisch nichts.

Let it snow (nur im Dezember und Januar): Knopf in der Taskleiste. Ein Klick lässt es drei Minuten
auf dem Schreibtisch schneien (Partikel auf der Grafikkarte, hinter den Fenstern); auf der
Taskleiste sammelt sich dabei Schnee, der danach in zehn Minuten wieder schmilzt. Ein zweiter Klick
beendet den Schneefall.
"""

import datetime

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, Signal, Slot

from creative_shell import config

SCHNEE_SEKUNDEN = 180          # so lange schneit es nach einem Klick
ANWACHSEN_SEKUNDEN = 90        # bis die Schneedecke auf der Taskleiste voll ist
SCHMELZEN_SEKUNDEN = 600       # danach schmilzt sie in zehn Minuten weg
SCHNEE_MONATE = (12, 1)

# Tageszeit → (oben, unten, Stärke): Farben der Schicht über dem Hintergrund
TAG = [
    (0.0, "#1b2a70", "#26185a", 0.26),     # Nacht: tiefblau
    (5.0, "#1b2a70", "#26185a", 0.24),
    (7.0, "#ffd9b0", "#ffc2d6", 0.20),     # Morgen: pfirsich/rosa
    (10.0, "#ffffff", "#ffffff", 0.0),     # Tag: klar
    (16.0, "#ffffff", "#ffffff", 0.0),
    (18.5, "#ffb07a", "#f48fc0", 0.24),    # Abend: warm
    (20.5, "#7b5cd6", "#3d2f9a", 0.22),    # Dämmerung: violett
    (22.5, "#1b2a70", "#26185a", 0.26),
    (24.0, "#1b2a70", "#26185a", 0.26),
]


def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ra, rb))


def tageszeit(stunde):
    """Farbschicht für eine Uhrzeit (Stunde als Kommazahl, z. B. 18.75)."""
    stunde = stunde % 24
    for (h0, o0, u0, s0), (h1, o1, u1, s1) in zip(TAG, TAG[1:]):
        if h0 <= stunde <= h1:
            t = 0.0 if h1 == h0 else (stunde - h0) / (h1 - h0)
            t = t * t * (3 - 2 * t)                       # weich ein- und ausblenden
            # zu/von „klar“ (Stärke 0) die Farbe nicht über Weiß ziehen, nur die Stärke ändern
            oben = o1 if s0 == 0 else (o0 if s1 == 0 else _mix(o0, o1, t))
            unten = u1 if s0 == 0 else (u0 if s1 == 0 else _mix(u0, u1, t))
            return {"oben": oben, "unten": unten, "staerke": round(s0 + (s1 - s0) * t, 3)}
    return {"oben": TAG[0][1], "unten": TAG[0][2], "staerke": TAG[0][3]}


def wetter(code):
    """WMO-Wettercode (Open-Meteo) → (Farbe, Stärke) einer zweiten, flachen Schicht."""
    if code is None:
        return "#ffffff", 0.0
    c = int(code)
    if c >= 95:
        return "#3f4a72", 0.22          # Gewitter
    if 71 <= c <= 77 or c in (85, 86):
        return "#ffffff", 0.20          # Schnee
    if 51 <= c <= 67 or 80 <= c <= 82:
        return "#7d91b6", 0.16          # Regen
    if c in (45, 48):
        return "#e4e7ee", 0.26          # Nebel
    if c == 3:
        return "#b7c1d6", 0.12          # bedeckt
    return "#ffffff", 0.0               # klar, heiter


def schneesaison(heute=None):
    return (heute or datetime.date.today()).month in SCHNEE_MONATE


class Jahreszeit(QObject):
    changed = Signal()
    snowChanged = Signal()

    def __init__(self, weather=None, parent=None):
        super().__init__(parent)
        self._weather = weather                    # DesktopWidget("Weather") – Wettercode, falls an
        self._living = bool(config.load().get("livingWallpaper", True))
        self._mood = {}
        self._snowing = False
        self._level = 0.0
        self._snow_left = 0
        self._tick = QTimer(self, interval=60_000)
        self._tick.timeout.connect(self._update)
        self._tick.start()
        self._snow_timer = QTimer(self, interval=1000)
        self._snow_timer.timeout.connect(self._snow_step)
        try:
            config.config_dir().mkdir(parents=True, exist_ok=True)
            self._watch = QFileSystemWatcher([str(config.config_dir())], self)
            self._watch.directoryChanged.connect(lambda *_: QTimer.singleShot(150, self._reload))
        except OSError:
            self._watch = None
        if weather is not None and hasattr(weather, "changed"):
            weather.changed.connect(self._update)
        self._update()

    def _reload(self):
        on = bool(config.load().get("livingWallpaper", True))
        if on != self._living:
            self._living = on
            self.changed.emit()

    def _update(self):
        now = datetime.datetime.now()
        mood = tageszeit(now.hour + now.minute / 60)
        code = None
        try:
            code = (self._weather.data or {}).get("code") if self._weather is not None else None
        except (AttributeError, RuntimeError):
            code = None
        mood["wetter"], mood["wetterStaerke"] = wetter(code)
        if mood != self._mood:
            self._mood = mood
            self.changed.emit()

    # ---- Schnee -----------------------------------------------------------------------------
    @Slot()
    def letItSnow(self):
        if self._snowing:
            self._snowing = False
        elif schneesaison():
            self._snowing = True
            self._snow_left = SCHNEE_SEKUNDEN
        else:
            return
        self._snow_timer.start()
        self.snowChanged.emit()

    def _snow_step(self):
        if self._snowing:
            self._snow_left -= 1
            self._level = min(1.0, self._level + 1 / ANWACHSEN_SEKUNDEN)
            if self._snow_left <= 0:
                self._snowing = False
        else:
            self._level = max(0.0, self._level - 1 / SCHMELZEN_SEKUNDEN)
            if self._level <= 0:
                self._snow_timer.stop()
        self.snowChanged.emit()

    livingWallpaper = Property(bool, lambda self: self._living, notify=changed)
    mood = Property("QVariantMap", lambda self: self._mood, notify=changed)
    snowSeason = Property(bool, lambda self: schneesaison(), notify=changed)
    snowing = Property(bool, lambda self: self._snowing, notify=snowChanged)
    snowLevel = Property(float, lambda self: self._level, notify=snowChanged)
