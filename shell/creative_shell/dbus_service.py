"""D-Bus-Dienst org.creativeos.Shell.

Hierüber meldet das KWin-Skript die offenen Fenster, und die
Windows-Tastenkürzel (Win-Taste, Win+E …) erreichen die Shell.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json

from PySide6.QtCore import ClassInfo, QObject, SLOT, Slot

from .runner import spawn_detached

try:
    from PySide6.QtDBus import QDBusConnection
except ImportError:  # sehr unwahrscheinlich, aber die Shell soll trotzdem laufen
    QDBusConnection = None

SERVICE = "org.creativeos.Shell"
PATH = "/Shell"


@ClassInfo({"D-Bus Interface": "org.creativeos.Shell"})
class ShellBus(QObject):
    def __init__(self, shell, tasks, apps, session, widgets, parent=None):
        super().__init__(parent)
        self._shell = shell
        self._tasks = tasks
        self._apps = apps
        self._session = session
        self._widgets = widgets

    def register(self):
        if QDBusConnection is None:
            print("creative-shell: QtDBus fehlt – Tastenkürzel und Fensterliste sind aus")
            return False
        bus = QDBusConnection.sessionBus()
        if not bus.isConnected():
            print("creative-shell: keine D-Bus-Sitzung")
            return False
        if not bus.registerService(SERVICE):
            print("creative-shell: D-Bus-Name belegt (läuft die Shell schon?)")
        # KWin darf Layer-Shell-Flächen während der Sperre ausblenden.
        # Nach erfolgreichem Entsperren die Desktop-Flächen erneut einblenden.
        bus.connect("org.freedesktop.ScreenSaver", "/ScreenSaver",
                    "org.freedesktop.ScreenSaver", "ActiveChanged",
                    self, SLOT("screenSaverChanged(bool)"))
        ok = bus.registerObject(PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)
        if ok:
            self._tasks.request_snapshot()  # Fensterliste von KWin holen
        return ok

    @Slot(bool)
    def screenSaverChanged(self, active):
        # Sperren/Benutzerwechsel: Popups schließen. Nicht jede Oberfläche hat jede Funktion
        # (z. B. die Sprechblase des Sprachassistenten) – fehlende einfach überspringen.
        namen = ("closePopups", "hideBubble") if active else ("restoreDesktop",)
        for name in namen:
            fn = getattr(self._shell, name, None)
            if callable(fn):
                fn()

    # ---- Startmenü: ausgeblendete Apps (Systemsteuerung › Darstellung) ----
    @Slot(result=str)
    def hiddenStartApps(self):
        return json.dumps(self._apps.hidden_apps(), ensure_ascii=False)

    @Slot(str)
    def showInStartMenu(self, desktop_id):
        self._apps.showInStartMenu(desktop_id)

    # Systemsteuerung › Apps: Schalter aus = App verschwindet sofort aus dem Startmenü
    @Slot(str)
    def hideFromStartMenu(self, desktop_id):
        self._apps.hideFromStartMenu(desktop_id)

    # ---- Startmenü › Qwen 4: Chat-Fenster des KI-Helfers als eigenes Programm ----
    @Slot()
    def openKiChat(self):
        ki = self._widgets.get("ki") if isinstance(self._widgets, dict) else None
        if ki is not None:
            ki.openChat("", "")

    # ---- Zähler am Taskleisten-Symbol (z. B. ungelesene WhatsApp-Nachrichten) ----
    @Slot(str, int)
    def setBadge(self, app, count):
        self._tasks.set_badge(app, count)

    # ---- Fortschrittsring am Taskleisten-Symbol (z. B. Dateien kopieren) ----------
    @Slot(str, float, str)
    def setProgress(self, app, value, text):
        """value 0..1 zeigt den Ring, value < 0 blendet ihn aus; text erscheint beim Drüberfahren."""
        self._tasks.set_progress(app, value, text)

    # ---- vom KWin-Skript --------------------------------------------------------
    @Slot(str)
    def update(self, payload):
        self._tasks.update_from_json(payload)
        # Für den Taskmanager: welche Prozesse haben ein Fenster („Apps“)
        try:
            import os
            from pathlib import Path
            d = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "creative-shell"
            d.mkdir(mode=0o700, exist_ok=True)
            tmp = d / "windows.json.tmp"
            tmp.write_text(payload, encoding="utf-8")
            tmp.replace(d / "windows.json")
        except OSError:
            pass

    @Slot(result=str)
    def widgetState(self):
        extras = self._widgets["extras"]
        return json.dumps({
            **{name: self._widgets[name].enabled for name in ("shelf", "stats", "rss", "weather", "kalender", "boerse", "kino")
               if name in self._widgets},
            "clock": extras.clockEnabled, "clockInstalled": extras.clockInstalled,
            "twitch": extras.twitchEnabled, "channels": extras.channel_names(),
            "miniplayer": extras.miniplayerEnabled,
            "notes": extras.notesEnabled, "notesInstalled": extras.notesInstalled,
            "akku": extras.akkuEnabled, "akkuInstalled": extras.akkuInstalled,
            "ki": self._widgets["ki"].enabled,
            "uebersetzer": self._widgets["uebersetzer"].enabled if "uebersetzer" in self._widgets else False,
            "viz": self._widgets["viz"].enabled if "viz" in self._widgets else False,
            "screens": self._shell.screenNames, "targets": self._shell.widgetScreens,
        })

    @Slot()
    def miniPlayerReady(self):
        """Das Video-Fenster des Mini-Players ist da – die Karte legt es an seinen Platz."""
        self._widgets["extras"].miniPlayerBereit.emit()

    @Slot(str, bool, result=str)
    def setWidgetEnabled(self, name, enabled):
        try:
            if name in ("shelf", "stats", "rss", "weather", "kalender", "boerse", "kino", "ki", "uebersetzer", "viz"):
                self._widgets[name].setEnabled(enabled)
            else:
                self._widgets["extras"].setEnabled(name, enabled)
        except ValueError as exc:
            return str(exc)
        return ""

    @Slot(str, result=str)
    def installClockWidget(self, payload):
        if len(payload) > 4096:
            return tr("Widget-Paket ist zu groß.")
        try:
            self._widgets["extras"].installClock(payload)
        except ValueError as exc:
            return str(exc)
        return ""

    @Slot(result=str)
    def removeClockWidget(self):
        try:
            self._widgets["extras"].removeClock()
        except ValueError as exc:
            return str(exc)
        return ""

    @Slot(bool, result=str)
    def installAkkuWidget(self, install):
        try:
            if install:
                self._widgets["extras"].installAkku()
            else:
                self._widgets["extras"].removeAkku()
        except ValueError as exc:
            return str(exc)
        return ""

    @Slot(bool, result=str)
    def installNotesWidget(self, install):
        try:
            if install:
                self._widgets["extras"].installNotes()
            else:
                self._widgets["extras"].removeNotes()
        except ValueError as exc:
            return str(exc)
        return ""

    @Slot(str, result=str)
    def setTwitchChannels(self, text):
        if len(text) > 2048:
            return tr("Die Kanalliste ist zu lang.")
        try:
            self._widgets["extras"].saveChannels(text)
        except ValueError as exc:
            return str(exc)
        return ""

    # ---- Tastenkürzel -------------------------------------------------------------
    @Slot()
    def refreshScreens(self):
        """Systemsteuerung hat die Bildschirme geändert (z. B. Hauptbildschirm)."""
        self._shell.refreshPrimary()

    @Slot()
    def toggleStartMenu(self):
        self._shell.toggleStartMenuOnActiveScreen(self._tasks.active_output)

    @Slot(str)
    def launchRole(self, role):
        for pin in self._apps.pinned:
            if pin.get("icon") == role:
                self._apps.launch(pin["desktopId"])
                return

    @Slot()
    def openSettings(self):
        if not spawn_detached(["creative-settings"]):
            spawn_detached(["systemsettings"])

    @Slot()
    def lock(self):
        self._session.lock()

    @Slot()
    def screenshot(self):
        if not spawn_detached(["creative-shots", "--snip"]):
            spawn_detached(["spectacle", "--region", "--background", "--copy-image"])

    @Slot()
    def taskManager(self):
        if not spawn_detached(["creative-taskmanager"]) and not spawn_detached(["plasma-systemmonitor"]):
            spawn_detached(["gnome-system-monitor"])
