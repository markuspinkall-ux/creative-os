"""Was in der Taskleiste steht: angeheftete Apps plus laufende Programme.

Jede Taskleiste zeigt nur die Fenster ihres eigenen Monitors – wie in der
Systemsteuerung unter „Mehrere Bildschirme“ vorgesehen. Läuft ein Programm nur auf einem anderen
Monitor, holt ein Klick auf sein Symbol das Fenster hierher (statt nichts zu tun oder ein zweites
Fenster zu starten).

Klickverhalten wie bei Windows:
- App läuft nicht        → starten
- ein Fenster            → nach vorn holen; ist es schon vorn → minimieren
- mehrere Fenster        → der Reihe nach durchschalten
- mittlere Maustaste     → neues Fenster derselben App
"""

import json
import os

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QIcon


def tile_available(name):
    """Gibt es das Symbol im Thema (bzw. als Datei)? Sonst bleibt das Strich-Symbol."""
    if name.startswith("/"):
        return os.path.exists(name)
    return QIcon.hasThemeIcon(name)


def app_key(desktop_id_or_app):
    key = (desktop_id_or_app or "").strip()
    if key.endswith(".desktop"):
        key = key[: -len(".desktop")]
    return key.lower()


# Programme, deren Fenster anders heißen als ihre Startmenü-Verknüpfung
WINDOW_ALIASES = {
    "steamwebhelper": "steam",
    "steam": "steam",
    "brave-browser-stable": "brave-browser",
    "discord": "discord",
    "org.kde.kwrite": "org.kde.kwrite",
    "obs": "com.obsproject.studio",
    "brave-web.whatsapp.com__-default": "creative-whatsapp",
}


class TaskModel(QObject):
    revisionChanged = Signal()

    def __init__(self, apps, kwin, parent=None):
        super().__init__(parent)
        self._apps = apps
        self._kwin = kwin
        self._windows = []
        self._active_output = ""
        self._revision = 0
        self._badges = {}       # App → Zahl ungelesener Nachrichten (z. B. WhatsApp)
        apps.pinnedChanged.connect(self._bump)

    # ---- Daten von KWin -------------------------------------------------------
    def update_from_json(self, payload):
        try:
            data = json.loads(payload)
        except ValueError:
            return
        windows = data.get("windows", []) if isinstance(data, dict) else []
        self._windows = [w for w in windows if isinstance(w, dict) and w.get("id")]
        self._active_output = data.get("activeOutput", "") if isinstance(data, dict) else ""
        self._bump()

    def set_badge(self, app, count):
        key = app_key(app)
        count = max(0, min(int(count), 9999))
        if not key or self._badges.get(key, 0) == count:
            return
        if count:
            self._badges[key] = count
        else:
            self._badges.pop(key, None)
        self._bump()

    def _bump(self):
        self._revision += 1
        self.revisionChanged.emit()

    @property
    def active_output(self):
        return self._active_output

    def maximized_outputs(self):
        """Monitore, auf denen gerade ein maximiertes oder Vollbild-Fenster offen ist
        (nicht minimiert) – dort blendet die Shell die obere Leiste aus."""
        return {
            w.get("output") for w in self._windows
            if w.get("output") and not w.get("minimized")
            and (w.get("maximized") or w.get("fullscreen"))
        }

    def request_snapshot(self):
        self._kwin.request_snapshot()

    def toggle_tray_window(self, pid, item_id):
        windows = [w for w in self._windows if pid > 0 and w.get("pid") == pid]
        if not windows and item_id:
            key = app_key(item_id)
            key = WINDOW_ALIASES.get(key, key)
            windows = [w for w in self._windows if self._window_key(w) == key]
        if not windows:
            return False
        active = next((w for w in windows if w.get("active") and not w.get("minimized")), None)
        if active:
            self._kwin.minimize(active["id"])
        else:
            window = next((w for w in windows if not w.get("minimized")), windows[0])
            self._kwin.activate(window["id"])
        return True

    # ---- Für die Taskleiste ---------------------------------------------------
    def _window_key(self, w):
        key = app_key(w.get("app")) or (w.get("cls") or "").lower()
        key = WINDOW_ALIASES.get(key, key)
        # Web-Apps (Claude, WhatsApp …) haben eigene Fensternamen –
        # die werden der angehefteten Verknüpfung zugeordnet.
        names = {key, (w.get("cls") or "").lower()} - {""}
        for pin in self._apps.pinned:
            if any(key.startswith(m) for m in pin.get("match", [])):
                return app_key(pin["desktopId"])
            # Programme melden sich unterschiedlich: „org.kde.konsole“, „konsole“, „Konsole“ …
            pk = app_key(pin["desktopId"])
            short = pk.rsplit(".", 1)[-1]
            if any(n == pk or n == short or n.rsplit(".", 1)[-1] == short for n in names):
                return pk
        return key

    def _items(self, screen):
        on_screen = [w for w in self._windows if w.get("output") == screen or not w.get("output")]
        items, index = [], {}
        for pin in self._apps.pinned:
            key = app_key(pin["desktopId"])
            index[key] = len(items)
            # Graphit-Kachel wie im Startmenü; das Strich-Symbol nur, falls das Thema keine hat
            info = self._apps.lookup(pin["desktopId"])
            theme = info["icon"] if info and info["icon"] and tile_available(info["icon"]) else ""
            items.append({"key": key, "desktopId": pin["desktopId"], "name": pin["name"],
                          "icon": "" if theme else pin.get("icon", ""), "themeIcon": theme, "windows": [],
                          "pinned": True})
        for w in on_screen:
            key = self._window_key(w)
            if not key:
                continue
            if key not in index:
                info = self._apps.lookup(key + ".desktop")
                index[key] = len(items)
                items.append({
                    "key": key,
                    "desktopId": info["desktopId"] if info else "",
                    "name": info["name"] if info else (w.get("title") or key),
                    "icon": "",
                    "themeIcon": (info["icon"] if info and info["icon"] else w.get("cls") or key),
                    "windows": [],
                })
            items[index[key]]["windows"].append(w)
        for item in items:
            wins = item["windows"]
            item["running"] = bool(wins)
            item["active"] = any(w.get("active") and not w.get("minimized") for w in wins)
            item["count"] = len(wins)
            item["badge"] = self._badges.get(item["key"], 0)
            item["title"] = wins[0].get("title", "") if len(wins) == 1 else item["name"]
            item["windowIds"] = [w["id"] for w in wins]
            del item["windows"]
        return items

    @Slot()
    def showDesktop(self):
        """Doppelklick auf den Schreibtisch: alle Fenster weg – nochmal: wieder da (wie Win+D)."""
        self._kwin.run_script("workspace.showingDesktop = !workspace.showingDesktop;")

    @Slot(str, result=float)
    def largestWindowArea(self, screen):
        """Größte sichtbare Fensterfläche auf diesem Monitor – der bewegte Hintergrund pausiert,
        wenn er (fast) ganz verdeckt ist."""
        best = 0.0
        for w in self._windows:
            if w.get("minimized") or (w.get("output") and w.get("output") != screen):
                continue
            geo = w.get("geo") or [0, 0, 0, 0]
            best = max(best, float(geo[2]) * float(geo[3]))
        return best

    @Slot(str, result="QVariantList")
    def taskbarItems(self, screen):
        return self._items(screen)

    @Slot(str, str, str)
    def activate(self, screen, key, desktop_id):
        item = next((i for i in self._items(screen) if i["key"] == key), None)
        wins = [w for w in self._windows
                if self._window_key(w) == key and (w.get("output") == screen or not w.get("output"))]
        if not wins:
            elsewhere = [w for w in self._windows if self._window_key(w) == key]
            if elsewhere and key == app_key("creative-browser.desktop"):
                # Browser: auf diesem Monitor ein neues Fenster öffnen, das bestehende bleibt, wo es ist
                from .runner import spawn_detached
                spawn_detached(["creative-browser", "--neues-fenster"])
                if desktop_id:
                    self._apps.noteUse(desktop_id)
                return
            if elsewhere:
                # Läuft auf einem anderen Monitor (auch minimiert): Fenster hierher holen
                target = next((w for w in elsewhere if w.get("active")), None) \
                    or max(elsewhere, key=lambda w: (not w.get("minimized"), w.get("z", -1)))
                self._kwin.bring_to_output(target["id"], screen)
                if desktop_id:
                    self._apps.noteUse(desktop_id)
                return
            if desktop_id:
                self._apps.launch(desktop_id)      # zählt als Nutzung (Taskleiste nach Nutzung)
            return
        if len(wins) == 1:
            w = wins[0]
            if w.get("active") and not w.get("minimized"):
                self._kwin.minimize(w["id"])
            else:
                self._kwin.activate(w["id"])
                if desktop_id:
                    self._apps.noteUse(desktop_id)
            return
        if desktop_id:
            self._apps.noteUse(desktop_id)
        current = next((n for n, w in enumerate(wins) if w.get("active")), -1)
        target = wins[(current + 1) % len(wins)] if item else wins[0]
        self._kwin.activate(target["id"])

    @Slot(str, result=bool)
    def focusApp(self, desktop_id):
        """Hat das Programm schon ein Fenster, wird es nach vorn geholt (→ True), sonst False."""
        key = app_key(desktop_id)
        for w in self._windows:
            if self._window_key(w) == key:
                self._kwin.activate(w["id"])
                return True
        return False

    @Slot(str, str)
    def closeApp(self, screen, key):
        """Rechtsklick → Schließen: alle Fenster dieses Programms auf diesem Monitor."""
        for w in self._windows:
            if self._window_key(w) == key and (w.get("output") == screen or not w.get("output")):
                self._kwin.close(w["id"])

    @Slot(str, float, float, result=bool)
    def windowAt(self, screen, x, y):
        """Liegt an dieser Stelle (Koordinaten auf dem Monitor `screen`) ein offenes Fenster?
        Beim Ziehen vom Schreibtisch: dann wird die Datei an dieses Programm übergeben."""
        from PySide6.QtGui import QGuiApplication
        geo = next((sc.geometry() for sc in QGuiApplication.screens() if sc.name() == screen), None)
        gx, gy = (x + geo.x(), y + geo.y()) if geo is not None else (x, y)
        for w in self._windows:
            g = w.get("geo") or [0, 0, 0, 0]
            if w.get("minimized") or len(g) != 4 or g[2] <= 0:
                continue
            if g[0] <= gx < g[0] + g[2] and g[1] <= gy < g[1] + g[3]:
                return True
        return False

    @Slot()
    def refreshWindows(self):
        self.request_snapshot()

    @Slot(str)
    def launchNew(self, desktop_id):
        if desktop_id:
            self._apps.launch(desktop_id)

    revision = Property(int, lambda self: self._revision, notify=revisionChanged)
