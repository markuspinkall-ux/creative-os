"""Regenradar für das Wetter-Widget: die letzten zwei Stunden Niederschlag rund um den Ort.

Radar: RainViewer (öffentliche Weather-Maps-Schnittstelle, ohne Schlüssel; höchste Zoomstufe 7,
Farbschema „Universal Blue“, Hinweis „Weather data by RainViewer“ im Widget).
Karte: OpenStreetMap-Kacheln, aufgehellt passend zum Aurora-Design, eine Woche zwischengespeichert.
Die Bilder setzt Python zusammen (QImage/QPainter im Hintergrund-Thread) und legt sie unter
~/.cache/gibeon-os/radar ab – das Widget blendet nur noch die fertigen Bilder durch.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import math
import os
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Property, QObject, QRectF, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QImage, QPainter

from .mainthread import post

MAPS_URL = "https://api.rainviewer.com/public/weather-maps.json"
OSM_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
ZOOM = 7                    # höchste freie Zoomstufe bei RainViewer
WIDTH, HEIGHT = 560, 340    # Ausschnitt um den Ort (Pixel bei Zoom 7, ca. 400 × 250 km in Mitteleuropa)
FRAMES = 6                  # jedes zweite Bild der letzten zwei Stunden (unter 100 Abrufen pro Minute)
AGENT = "GibeonOS-Wetterradar/1.0 (+https://github.com/markuspinkall-ux/creative-os)"
MAP_DAYS = 7


def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    path = Path(base) / "gibeon-os" / "radar"
    path.mkdir(parents=True, exist_ok=True)
    return path


def tile_xy(lat, lon, zoom=ZOOM):
    """Kachelkoordinaten (mit Nachkommastellen) für Web-Mercator."""
    n = 2 ** zoom
    x = (lon + 180.0) / 360.0 * n
    lat_r = math.radians(max(-85.0, min(85.0, lat)))
    y = (1.0 - math.asinh(math.tan(lat_r)) / math.pi) / 2.0 * n
    return x, y


def tiles_for(lat, lon, width=WIDTH, height=HEIGHT, zoom=ZOOM):
    """Welche Kacheln den Ausschnitt abdecken und wo der Ausschnitt in ihnen liegt."""
    fx, fy = tile_xy(lat, lon, zoom)
    left, top = fx * 256 - width / 2, fy * 256 - height / 2
    x0, y0 = int(left // 256), int(top // 256)
    x1, y1 = int((left + width - 1) // 256), int((top + height - 1) // 256)
    n = 2 ** zoom
    tiles = [(x % n, y, (x - x0) * 256, (y - y0) * 256) for y in range(y0, y1 + 1) if 0 <= y < n
             for x in range(x0, x1 + 1)]
    return tiles, left - x0 * 256, top - y0 * 256, (x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256


def fetch(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        data = res.read(3_000_001)
    if len(data) > 3_000_000:
        raise ValueError(tr("Antwort zu groß"))
    return data


def map_tile(z, x, y):
    """OSM-Kachel aus dem Zwischenspeicher (höchstens eine Woche alt) oder frisch geladen."""
    path = cache_dir() / f"karte-{z}-{x}-{y}.png"
    try:
        if time.time() - path.stat().st_mtime < MAP_DAYS * 86400:
            return path.read_bytes()
    except OSError:
        pass
    data = fetch(OSM_URL.format(z=z, x=x, y=y))
    path.write_bytes(data)
    return data


def compose(parts, canvas, crop, light=False):
    """Kacheln zu einem Bild zusammensetzen und den Ausschnitt ausschneiden."""
    cw, ch = canvas
    img = QImage(cw, ch, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    for data, ox, oy in parts:
        tile = QImage.fromData(data)
        if not tile.isNull():
            p.drawImage(ox, oy, tile)
    p.end()
    if light:      # Karte entsättigen und aufhellen – passt zum hellen Aurora-Design
        grau = img.convertToFormat(QImage.Format.Format_Grayscale8).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(grau)
        p.setOpacity(0.35)                    # ein Hauch der echten Farben bleibt (Wasser, Wald)
        p.drawImage(0, 0, img)
        p.setOpacity(1.0)
        p.fillRect(grau.rect(), QColor(246, 247, 252, 120))
        p.end()
        img = grau
    cx, cy = crop
    return img.copy(int(cx), int(cy), WIDTH, HEIGHT)


def build(lat, lon):
    """Karte und Radarbilder erzeugen; gibt (Kartenpfad, [(Bildpfad, Uhrzeit)]) zurück."""
    tiles, cx, cy, cw, ch = tiles_for(lat, lon)
    folder = cache_dir()
    stamp = f"{lat:.2f}_{lon:.2f}"
    karte = folder / f"karte-{stamp}.png"
    if not karte.exists() or time.time() - karte.stat().st_mtime > MAP_DAYS * 86400:
        with ThreadPoolExecutor(max_workers=2) as pool:      # OSM: höchstens zwei gleichzeitig
            parts = list(pool.map(lambda t: (map_tile(ZOOM, t[0], t[1]), t[2], t[3]), tiles))
        compose(parts, (cw, ch), (cx, cy), light=True).save(str(karte), "PNG")
    meta = json.loads(fetch(MAPS_URL))
    host = meta.get("host") or "https://tilecache.rainviewer.com"
    past = (meta.get("radar") or {}).get("past") or []
    chosen = past[::-1][::2][:FRAMES][::-1]          # neuestes zuletzt, jedes zweite Bild
    frames = []
    lauf = int(time.time())                  # neue Dateinamen je Abruf: das Widget lädt sicher neu
    for i, frame in enumerate(chosen):
        path = folder / f"radar-{lauf}-{i}.png"
        def kachel(t, path=frame["path"]):
            x, y, ox, oy = t
            try:
                return fetch(f"{host}{path}/256/{ZOOM}/{x}/{y}/2/1_1.png"), ox, oy
            except OSError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:      # vier gleichzeitig – schnell, aber schonend
            parts = [p for p in pool.map(kachel, tiles) if p]
        compose(parts, (cw, ch), (cx, cy)).save(str(path), "PNG")
        frames.append((path, time.strftime("%H:%M", time.localtime(int(frame.get("time", 0))))))
    for old in folder.glob("radar-*.png"):              # Bilder früherer Abrufe aufräumen
        if not old.name.startswith(f"radar-{lauf}-"):
            try:
                old.unlink()
            except OSError:
                pass
    for old in folder.glob("karte-*_*.png"):            # alte Orte aufräumen
        if old != karte and time.time() - old.stat().st_mtime > 86400:
            try:
                old.unlink()
            except OSError:
                pass
    return karte, frames


class Radar(QObject):
    changed = Signal()
    _ready = Signal(object)

    def __init__(self, weather=None):
        super().__init__()
        self._place = None
        self._map = ""
        self._frames = []
        self._times = []
        self._message = ""
        self._busy = False
        self._weather = weather
        self._ready.connect(self._apply)
        self._timer = QTimer(self)
        self._timer.setInterval(10 * 60 * 1000)    # RainViewer: alle 10 Minuten ein neues Bild
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        if weather is not None:
            weather.placeFound.connect(self.setPlace)

    @Slot(float, float)
    def setPlace(self, lat, lon):
        place = (round(lat, 2), round(lon, 2))
        if place != self._place:
            self._place = place
            self.refresh()

    @Slot()
    def refresh(self):
        if self._busy or self._place is None:
            return
        if self._weather is not None and not self._weather.enabled:
            return
        self._busy = True
        lat, lon = self._place

        def run():
            try:
                result = build(lat, lon)
                post(self._ready.emit, (result, ""))
            except Exception as exc:  # noqa: BLE001 – nie hängen bleiben
                post(self._ready.emit, (None, tr("Regenradar nicht erreichbar: {fehler}", fehler=exc)))

        threading.Thread(target=run, daemon=True).start()

    def _apply(self, payload):
        self._busy = False
        result, message = payload
        self._message = message
        if result:
            karte, frames = result
            self._map = QUrl.fromLocalFile(str(karte)).toString()
            self._frames = [QUrl.fromLocalFile(str(p)).toString() for p, _t in frames]
            self._times = [t for _p, t in frames]
        self.changed.emit()

    mapUrl = Property(str, lambda self: self._map, notify=changed)
    frames = Property("QVariantList", lambda self: self._frames, notify=changed)
    times = Property("QVariantList", lambda self: self._times, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    attribution = Property(str, lambda self: "Weather data by RainViewer · © OpenStreetMap", constant=True)
