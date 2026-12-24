"""Downloadable widget data and the desktop Twitch/clock models."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from . import config
from .mainthread import post

CLOCK_URL = ("https://raw.githubusercontent.com/markuspinkall-ux/creative-os/"
             "main/widgets/catalog/analog-clock.json")
NOTES_MAX = 20_000
CHANNEL = re.compile(r"[a-z0-9_]{1,25}")
DURATION = re.compile(r"\d+\s+(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)(?:\b|$)", re.I)


def read_small(url):
    request = Request(url, headers={"User-Agent": "CreativeWidgets/1.0"})
    with urlopen(request, timeout=5) as response:
        data = response.read(4097)
    if len(data) > 4096:
        raise ValueError(tr("Antwort zu groß."))
    return data.decode("utf-8").strip()


def clock_descriptor(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or data != {
        "id": "analog-clock", "version": 1, "face": "graphit"
    }:
        raise ValueError(tr("Dieses Widget-Paket wird von Gibeon OS nicht unterstützt."))
    return data


def notes_path():
    return config.config_dir() / "notizen.json"


def read_notes():
    try:
        data = json.loads(notes_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    text = data.get("text") if isinstance(data, dict) else None
    return text[:NOTES_MAX] if isinstance(text, str) else ""


def write_notes(text):
    """Notizen sicher speichern: erst in eine Hilfsdatei, dann umbenennen."""
    path = notes_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"version": 1, "text": text}, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def channels_from(text):
    names = []
    for token in re.split(r"[\s,]+", text.lower().strip()):
        if not token:
            continue
        name = re.sub(r"^https://(?:www\.)?twitch\.tv/", "", token).rstrip("/")
        if not CHANNEL.fullmatch(name):
            raise ValueError(tr("Bitte Twitch-Benutzernamen oder Twitch-Kanal-Links eingeben."))
        if name not in names:
            names.append(name)
    if len(names) > 8:
        raise ValueError(tr("Bis zu acht Twitch-Kanäle sind möglich."))
    return names


def twitch_status(name):
    offline = "creative-widgets-offline"
    query = urlencode({"offline_msg": offline})
    try:
        result = read_small(f"https://decapi.me/twitch/uptime/{name}?{query}")
    except (OSError, ValueError):
        return {"name": name, "status": "unknown"}
    return {"name": name, "status": (
        "offline" if result == offline else "live" if DURATION.match(result) else "unknown"
    )}


# ---- Mini-Player als Schreibtisch-Widget -------------------------------------------------------
# Die Karte (Kopf, Knöpfe) zeichnet die Shell wie jedes Widget – mit Ziehen auf andere Monitore.
# Das Video läuft in einem eigenen kleinen Electron-Fenster (H.264 für Twitch), das KWin genau über die
# Videofläche der Karte legt: unter allen Fenstern, nicht in Taskleiste/Fensterwechsel.
MINI_W, MINI_H = 498, 280
CHAT_GAP, CHAT_H = 8, 300            # Chat unter dem Video (wie in webbrowser/app/miniplayer/main.js)


def kwin_miniplayer_js(x, y, w, h, zeigen):
    return (
        "for (const w of workspace.windowList()) {\n"
        "    const k = String(w.resourceClass || '') + ' ' + String(w.resourceName || '');\n"
        "    if (k.indexOf('miniplayer') < 0) continue;\n"
        # nur das Video-Fenster – nicht das Anmeldefenster des Chats (eigener Titel)
        "    if (String(w.caption || '').indexOf('Mini-Player') < 0) continue;\n"
        "    w.keepAbove = false; w.keepBelow = true; w.noBorder = true;\n"
        "    w.skipTaskbar = true; w.skipSwitcher = true; w.skipPager = true; w.onAllDesktops = true;\n"
        + (f"    w.frameGeometry = {{x: {int(x)}, y: {int(y)}, width: {int(w)}, height: {int(h)}}};\n"
           "    w.minimized = false; w.opacity = 1;\n" if zeigen else "    w.opacity = 0;\n")
        + "}\n")


class MiniPlayerLink(QObject):
    """Link-Feld des Mini-Players (Fenster „Mini-Player einstellen“): value/saveInput wie die
    anderen Widgets. Der Link landet in miniplayer.json, der Player lädt ihn sofort."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        from . import miniplayer
        self._mp = miniplayer
        self._cfg = miniplayer.lade_einstellungen()

    @Slot(str, result=str)
    def saveInput(self, text):
        text = (text or "").strip()
        q = self._mp.quelle(text)
        if not q:
            return tr("Das ist kein YouTube-Link und kein Twitch-Kanal.")
        self._cfg = {**self._mp.lade_einstellungen(), "zuletzt": text[:300]}
        self._mp.speichere_einstellungen(self._cfg)
        self.changed.emit()
        return ""

    def _titel(self):
        q = self._mp.quelle(self._cfg.get("zuletzt", ""))
        if not q:
            return ""
        return "YouTube" if q["art"] == "youtube" else "Twitch · " + q.get("kanal", tr("Video"))

    def _chat_moeglich(self):
        return bool(self._mp.chat_adresse(self._mp.quelle(self._cfg.get("zuletzt", ""))))

    def _chat_zeigen(self):
        return self._chat_moeglich() and self._cfg.get("chat", True) is not False

    @Slot()
    def chatUmschalten(self):
        """Chat unter dem Video ein/aus – der Player liest miniplayer.json und ordnet sich neu an."""
        self._cfg = {**self._mp.lade_einstellungen(), "chat": not self._chat_zeigen()}
        self._mp.speichere_einstellungen(self._cfg)
        self.changed.emit()

    value = Property(str, lambda self: self._cfg.get("zuletzt", ""), notify=changed)
    titel = Property(str, _titel, notify=changed)
    breite = Property(int, lambda self: MINI_W, constant=True)
    videoHoehe = Property(int, lambda self: MINI_H, constant=True)
    chatMoeglich = Property(bool, _chat_moeglich, notify=changed)
    chatAn = Property(bool, _chat_zeigen, notify=changed)
    hoehe = Property(int, lambda self: MINI_H + (CHAT_GAP + CHAT_H if self._chat_zeigen() else 0), notify=changed)


class WidgetExtras(QObject):
    changed = Signal()
    _ready = Signal(object)
    miniPlayerBereit = Signal()         # Player-Fenster ist (neu) da → Karte legt es an seinen Platz

    def __init__(self):
        super().__init__()
        self._settings = config.load()["desktopExtras"]
        self._rows = []
        self._busy = False
        self._notes = read_notes()
        self._ready.connect(self._apply)
        self._timer = QTimer(self)
        self._timer.setInterval(120_000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        QTimer.singleShot(0, self.refresh)
        if self._settings.get("miniplayerEnabled", False):     # nach der Anmeldung / Neustart der Shell
            QTimer.singleShot(2500, self.startMiniPlayer)

    def _save(self, **changes):
        # frisch lesen: der KI-Helfer speichert im selben Abschnitt
        settings = {**config.load()["desktopExtras"], **changes}
        if not config.set_value("desktopExtras", settings):
            return False
        self._settings = settings
        self.changed.emit()
        return True

    def installClock(self, raw):
        if not self._save(clock=clock_descriptor(raw), clockEnabled=True):
            raise ValueError(tr("Das Widget konnte nicht gespeichert werden."))

    def removeClock(self):
        # wie bei den Notizen: Position bleibt gespeichert, beim erneuten Herunterladen ist die Uhr wieder dort
        if not self._save(clock=None, clockEnabled=False):
            raise ValueError(tr("Das Widget konnte nicht entfernt werden."))

    def installNotes(self):
        if not self._save(notesInstalled=True, notesEnabled=True):
            raise ValueError(tr("Das Widget konnte nicht gespeichert werden."))

    def installAkku(self):
        if not self._save(akkuInstalled=True, akkuEnabled=True):
            raise ValueError(tr("Das Widget konnte nicht gespeichert werden."))

    def removeAkku(self):
        if not self._save(akkuInstalled=False, akkuEnabled=False):
            raise ValueError(tr("Das Widget konnte nicht entfernt werden."))

    def removeNotes(self):
        # Der Text bleibt in notizen.json – beim erneuten Installieren ist er wieder da.
        if not self._save(notesInstalled=False, notesEnabled=False):
            raise ValueError(tr("Das Widget konnte nicht entfernt werden."))

    @Slot(str, result=str)
    def saveNotes(self, text):
        text = text[:NOTES_MAX]
        if text == self._notes:
            return ""
        try:
            write_notes(text)
        except OSError:
            return tr("Die Notizen konnten nicht gespeichert werden.")
        self._notes = text
        self.changed.emit()
        return ""

    def setEnabled(self, name, enabled):
        if name == "clock" and not self.clockInstalled:
            raise ValueError(tr("Lade zuerst die analoge Uhr herunter."))
        if name == "notes" and not self.notesInstalled:
            raise ValueError(tr("Installiere zuerst das Notizen-Widget."))
        if name == "akku" and not self.akkuInstalled:
            raise ValueError(tr("Installiere zuerst das Akku-Widget."))
        if name not in ("clock", "twitch", "notes", "akku", "miniplayer"):
            raise ValueError(tr("Unbekanntes Widget."))
        if not self._save(**{name + "Enabled": enabled}):
            raise ValueError(tr("Die Einstellung konnte nicht gespeichert werden."))
        if name == "twitch" and enabled:
            self.refresh()
        if name == "miniplayer" and enabled:
            self.startMiniPlayer()

    kwin = None                          # KWinBridge (setzt __main__)

    @Slot(float, float, float, float, bool)
    def placeMiniPlayer(self, x, y, w, h, zeigen):
        if self.kwin is not None:
            self.kwin.run_script(kwin_miniplayer_js(x, y, w, h, zeigen))

    @Slot(str)
    def disable(self, name):
        try:
            self.setEnabled(name, False)
        except ValueError:
            pass

    def startMiniPlayer(self):
        """Mini-Player als eigenes, schwebendes Fenster starten – läuft er schon, beendet sich der
        neue sofort wieder. Ausgeschaltet beendet er sich selbst (er beobachtet shell.json)."""
        from .runner import spawn_detached
        spawn_detached(["creative-miniplayer"])

    def saveChannels(self, text):
        names = channels_from(text)
        if not self._save(channels=names):
            raise ValueError(tr("Die Kanäle konnten nicht gespeichert werden."))
        self._rows = []
        self.changed.emit()
        self.refresh()

    def channel_names(self):
        saved = self._settings.get("channels", [])
        return tuple(n for n in saved[:8] if isinstance(n, str) and CHANNEL.fullmatch(n)) if isinstance(saved, list) else ()

    @Slot(str, float, float)
    def setPosition(self, name, x, y):
        if name in ("clock", "twitch", "notes", "akku", "miniplayer"):
            self._save(**{name + "Pos": [max(0, min(1, x)), max(0, min(1, y))]})

    def _position(self, name, axis):
        value = self._settings.get(name + "Pos")
        if isinstance(value, list) and len(value) == 2 and all(
            type(n) in (float, int) and 0 <= n <= 1 for n in value
        ):
            return float(value[axis])
        return -1.0

    @Slot()
    def refresh(self):
        names = self.channel_names()
        if self._busy or not self.twitchEnabled or not names:
            return
        self._busy = True
        self.changed.emit()

        def work():
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows = list(pool.map(twitch_status, names))
            post(self._ready.emit, (names, rows))

        threading.Thread(target=work, daemon=True).start()

    def _apply(self, result):
        names, rows = result
        self._busy = False
        if names != self.channel_names():
            self.refresh()
        elif self.twitchEnabled:
            self._rows = rows
        self.changed.emit()

    clockInstalled = Property(bool, lambda self: self._settings.get("clock") == {
        "id": "analog-clock", "version": 1, "face": "graphit"
    }, notify=changed)
    clockEnabled = Property(bool, lambda self: self.clockInstalled and self._settings.get("clockEnabled", False), notify=changed)
    # Akku-Widget aus dem Katalog: Schreibtisch-Widget + Anzeige in der Taskleiste (nur mit Akku sichtbar)
    akkuInstalled = Property(bool, lambda self: bool(self._settings.get("akkuInstalled", False)), notify=changed)
    akkuEnabled = Property(bool, lambda self: bool(self._settings.get("akkuInstalled", False))
                           and bool(self._settings.get("akkuEnabled", False)), notify=changed)
    akkuX = Property(float, lambda self: self._position("akku", 0), notify=changed)
    akkuY = Property(float, lambda self: self._position("akku", 1), notify=changed)
    twitchEnabled = Property(bool, lambda self: bool(self._settings.get("twitchEnabled", False)), notify=changed)
    miniplayerEnabled = Property(bool, lambda self: bool(self._settings.get("miniplayerEnabled", False)), notify=changed)
    twitchRows = Property("QVariantList", lambda self: self._rows, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    clockX = Property(float, lambda self: self._position("clock", 0), notify=changed)
    clockY = Property(float, lambda self: self._position("clock", 1), notify=changed)
    miniplayerX = Property(float, lambda self: self._position("miniplayer", 0), notify=changed)
    miniplayerY = Property(float, lambda self: self._position("miniplayer", 1), notify=changed)
    twitchX = Property(float, lambda self: self._position("twitch", 0), notify=changed)
    twitchY = Property(float, lambda self: self._position("twitch", 1), notify=changed)
    notesInstalled = Property(bool, lambda self: bool(self._settings.get("notesInstalled", False)), notify=changed)
    notesEnabled = Property(bool, lambda self: self.notesInstalled and bool(self._settings.get("notesEnabled", False)), notify=changed)
    notesText = Property(str, lambda self: self._notes, notify=changed)
    notesMax = Property(int, lambda self: NOTES_MAX, constant=True)
    notesX = Property(float, lambda self: self._position("notes", 0), notify=changed)
    notesY = Property(float, lambda self: self._position("notes", 1), notify=changed)
