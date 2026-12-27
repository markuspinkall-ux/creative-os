"""Startpunkt: `python3 -m creative_shell [--dev]`.

Pro Monitor entsteht eine eigene Taskleiste. Startmenü und Schnellzugriff
werden pro Monitor bei Bedarf erzeugt und öffnen sich auf dem Monitor, auf
dem geklickt wurde. Werden Monitore an- oder abgesteckt, passt sich alles an.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import argparse
import json
import os
import signal
import sys
import time
from pathlib import Path

from PySide6.QtCore import Property, QFileSystemWatcher, QMetaObject, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QRegion, QWindow
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtQuickControls2 import QQuickStyle

from . import config
from . import glas
from . import speicher
from .apps import AppModel
from .brightness import BrightnessModel
from .volume import VolumeModel
from .dbus_service import ShellBus
from .kwin import KWinBridge
from .desktop import DesktopModel
from .tasks import TaskModel
from .fensteranimation import WindowAnimation
from .entwickler import DevStats
from .region import RegionConsent, start_reporting
from .icons import IconFiles
from .network import NetworkModel
from .vpn import VpnModel
from .bluetooth import BluetoothModel
from .printers import PrinterModel
from .session import SessionModel
from .sni import TrayItems
from .trash import TrashModel
from .akku import Akku
from .desktopstats import DesktopStats
from .desktopwidgets import DesktopWidget, TerminListe
from .radar import Radar
from .widget_extras import MiniPlayerLink, WidgetExtras
from .ki import KiHelfer
from .uebersetzer import Uebersetzer
from .visualizer import Visualizer
from .loginsound import play_login_sound
from .nowplaying import NowPlaying
from .broadcasttray import BroadcastTray
from .decktray import DeckTray
from .shelf import ShelfModel
from .messenger import MessengerModel
from .jahreszeit import Jahreszeit
from .turbo import GameTurbo
from .benachrichtigungen import NoticeCenter

QML_DIR = Path(__file__).resolve().parent / "qml"
BAR_HEIGHT = 52       # Leiste über die ganze Breite, bündig am unteren Rand (Fluid-Design)
POPUP_GAP = 10        # Abstand zwischen Leiste und Menü
TOP_HEIGHT = 50       # obere Leiste: Tray links, Uhrzeit rechts (Fluid-Design)
# Menüs des Trays öffnen sich oben unter der Leiste: Schnellzugriff/Bluetooth/Messenger links,
# der Kalender (Klick auf die Uhr) rechts.
TRAY_POPUPS = ("panel", "bluetooth", "messenger", "appmenu", "broadcast", "deck", "notices")
START_WIDTH = 24 + 540
PANEL_WIDTH = 360 + 24
TRASH_WIDTH = 270 + 8
POPUPS = ("start", "panel", "trash", "appmenu", "bluetooth", "taskmenu", "messenger", "broadcast", "deck", "notices",
          "ueberlauf")
# Geschlossene Menüs nach dieser Zeit ganz freigeben (beim nächsten Öffnen neu anlegen) – spart pro Menü
# und Monitor einige zehn MB. Der Messenger bleibt, damit ein angefangener Text nicht verloren geht.
MENUE_FREIGEBEN_S = 120
MENUES_FREIGEBBAR = tuple(k for k in POPUPS if k != "messenger")
SURFACES = POPUPS + ("tasktip", "bubble")   # „tasktip“: Name über dem Taskleisten-Symbol (nimmt keine Eingaben)
# „bubble“: Sprechblase von Gibeon (Sprachassistent) über dem Startknopf
DESKTOP_WIDGETS = ("rss", "weather", "kalender", "boerse", "kino", "miniplayer", "stats", "shelf", "clock", "twitch", "notes", "akku", "ki",
                   "entwickler", "uebersetzer")


# Kleine Helfer: Die in QML erzeugten Fenster werden über das Qt-Metasystem
# angesprochen. Das funktioniert auch dann, wenn PySide das Objekt nur als
# allgemeines QObject kennt.
def _win_show(win):
    QMetaObject.invokeMethod(win, "show")


def _win_hide(win):
    QMetaObject.invokeMethod(win, "hide")


def _win_visible(win):
    return bool(win.property("visible"))


def _win_activate(win):
    QMetaObject.invokeMethod(win, "requestActivate")


def _win_set_screen(win, screen):
    if hasattr(win, "setScreen"):
        win.setScreen(screen)
    else:
        win.setProperty("screen", screen)
    # Layer-Shell: Ziel-Monitor ausdrücklich festlegen. Sonst legt KWin bei
    # mehreren Monitoren alle Leisten auf denselben (aktiven) Bildschirm.
    for child in win.children():
        meta = child.metaObject()
        if meta.className() != "LayerShellQt::Window":
            continue
        if meta.indexOfProperty("wantsToBeOnActiveScreen") >= 0:
            child.setProperty("wantsToBeOnActiveScreen", False)
        if meta.indexOfProperty("screen") >= 0:          # ab Plasma 6.7
            child.setProperty("screen", screen)
        elif meta.indexOfProperty("screenConfiguration") >= 0:
            child.setProperty("screenConfiguration", 0)   # ScreenFromQWindow


def _win_move(win, x, y):
    win.setProperty("x", x)
    win.setProperty("y", y)


def layer_shell_available(engine):
    comp = QQmlComponent(engine)
    comp.setData(b"import QtQuick\nimport org.kde.layershell 1.0\nItem {}\n", QUrl())
    return comp.status() == QQmlComponent.Status.Ready


class ShellController(QObject):
    openChanged = Signal()
    taskTipChanged = Signal()
    screensChanged = Signal()
    widgetScreensChanged = Signal()
    widgetGhostChanged = Signal()

    def __init__(self, app, engine, use_layer_shell):
        super().__init__()
        self._app = app
        self._engine = engine
        self._layer = use_layer_shell
        self._surfaces = {}  # Monitorname -> {"screen", "bg", "bar", "start", "panel", "trash"}
        self._open = {key: "" for key in POPUPS}   # welches Menü ist auf welchem Monitor offen
        self._panel_focus = ""                      # "calendar": Schnellzugriff zeigt den Kalender
        self._tray_menu_key = ""
        self._task_menu = {}
        self._ueberlauf = {}         # schmale Taskleiste: Programme hinter „⋯“
        self._task_tip = {}
        self._tip_shown_on = ""
        self._tip_timer = QTimer(self)
        self._tip_timer.setSingleShot(True)
        self._tip_timer.setInterval(450)
        self._tip_timer.timeout.connect(self._show_task_tip)
        self._tip_hide_timer = QTimer(self)        # kurz warten: von Symbol zu Symbol bleibt der Name stehen
        self._tip_hide_timer.setSingleShot(True)
        self._tip_hide_timer.setInterval(150)
        self._tip_hide_timer.timeout.connect(lambda: self._hide_task_tip())
        self._versteckt_seit = {}    # (Monitor, Menü) → seit wann geschlossen
        self._aufraeumen = QTimer(self)
        self._aufraeumen.setInterval(30_000)
        self._aufraeumen.timeout.connect(self.menues_freigeben)
        self._aufraeumen.start()
        self._last_screen = ""
        self._primary_name = ""      # Hauptbildschirm laut KWin
        self._primary_proc = None
        self._last_auto_close = ("", 0.0)
        self._widget_ghost = {}
        self._tray_side = {}
        # Systemtray: „oben“ (oben links in der oberen Leiste) oder „taskleiste“ (vor der Uhr)
        self._tray_pos = self._read_tray_pos()
        self._widget_screens = {
            key: name for key, name in config.load()["desktopWidgetScreens"].items()
            if key in DESKTOP_WIDGETS and isinstance(name, str) and name
        }
        host = "HostLayer.qml" if use_layer_shell else "HostPlain.qml"
        self._component = QQmlComponent(engine, QUrl.fromLocalFile(str(QML_DIR / host)))
        if self._component.isError():
            raise RuntimeError("\n".join(e.toString() for e in self._component.errors()))

    # ---- Hauptbildschirm: kommt von KWin (Systemsteuerung › Bildschirme) ---------
    # Qt kennt unter Wayland den von KWin festgelegten Hauptbildschirm nicht
    # zuverlässig – darum direkt bei kscreen-doctor nachfragen.
    def _read_primary(self):
        if self._primary_proc is not None:
            return
        from PySide6.QtCore import QProcess
        p = QProcess(self)
        self._primary_proc = p

        def done(_code, _status):
            self._primary_proc = None
            raw = bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            p.deleteLater()
            try:
                import json
                data = json.loads(raw[raw.index("{"):])
                outs = [o for o in data.get("outputs", []) if o.get("enabled", True) and o.get("connected", True)]
                outs.sort(key=lambda o: int(o.get("priority", 99) or 99))
                name = outs[0].get("name", "") if outs else ""
            except (ValueError, IndexError, AttributeError):
                return
            if name and name != self._primary_name:
                self._primary_name = name
                self.openChanged.emit()

        p.finished.connect(done)
        p.start("kscreen-doctor", ["-j"])

    @Slot()
    def openWidgetManager(self):
        from .runner import spawn_detached
        spawn_detached(["creative-widgets"])

    @Slot()
    def refreshPrimary(self):
        self._primary_timer.start()

    def _primary(self):
        if self._primary_name and self._primary_name in self._surfaces:
            return self._primary_name
        prim = self._app.primaryScreen()
        return prim.name() if prim else ""

    def start(self):
        self._primary_timer = QTimer(self)
        self._primary_timer.setSingleShot(True)
        self._primary_timer.setInterval(700)
        self._primary_timer.timeout.connect(self._read_primary)
        self._primary_poll = QTimer(self)
        self._primary_poll.setInterval(5000)
        self._primary_poll.timeout.connect(self._read_primary)
        self._primary_poll.start()
        self._read_primary()
        self._app.primaryScreenChanged.connect(lambda _s: self.openChanged.emit())
        self._app.primaryScreenChanged.connect(lambda _s: self.refreshPrimary())
        self._app.screenAdded.connect(lambda _s: self.refreshPrimary())
        self._app.screenRemoved.connect(lambda _s: self.refreshPrimary())
        for screen in self._app.screens():
            self._add_screen(screen)
        self._app.screenAdded.connect(self._add_screen)
        self._app.screenRemoved.connect(self._remove_screen)

    # ---- Obere Leiste bei maximierten Fenstern einfahren -----------------------------------
    # Ist auf einem Monitor ein Fenster maximiert (oder im Vollbild), gibt die obere Leiste dort
    # ihren Platz frei und fährt nach oben weg – das Fenster bekommt den ganzen Platz bis zur
    # Taskleiste. Geht die Maus an den oberen Rand, fährt die Leiste wieder herein (Topbar.qml).
    def watch_tasks(self, tasks):
        self._tasks = tasks
        self._top_hidden = set()
        tasks.revisionChanged.connect(self._update_topbars)

    @staticmethod
    def _read_tray_pos():
        return "taskleiste" if config.load().get("trayPosition") == "taskleiste" else "oben"

    def _tray_home(self):
        """Wo die Tray-Menüs aufgehen: oben links oder (Tray in der Taskleiste) unten rechts."""
        return "right" if self._tray_pos == "taskleiste" else "topleft"

    def reload_tray_pos(self, *_):
        pos = self._read_tray_pos()
        if pos == self._tray_pos:
            return
        self.closePopups()
        self._tray_pos = pos
        self._tray_side = {}
        for entry in self._surfaces.values():
            self._apply_tray_pos(entry)
        self.trayPosChanged.emit()

    def _apply_tray_pos(self, entry):
        """Tray in der Taskleiste: die obere Leiste wird nicht gebraucht und verschwindet ganz."""
        win = entry.get("top")
        if win is None:
            return
        if self._tray_pos == "taskleiste":
            _win_hide(win)
        else:
            _win_show(win)

    trayPosChanged = Signal()
    trayInTaskbar = Property(bool, lambda self: self._tray_pos == "taskleiste", notify=trayPosChanged)

    # Tray-Kapsel in der Taskleiste: zugeklappt (nur drei Mini-Symbole) oder aufgeklappt – wird gemerkt
    trayOffenChanged = Signal()

    def _tray_offen(self):
        return bool(config.load().get("trayOffen", False))

    @Slot(bool)
    def setTrayOffen(self, offen):
        if bool(offen) == self._tray_offen():
            return
        config.set_value("trayOffen", bool(offen))
        self.trayOffenChanged.emit()

    trayOffen = Property(bool, _tray_offen, notify=trayOffenChanged)

    def _update_topbars(self):
        tasks = getattr(self, "_tasks", None)
        if tasks is None:
            return
        wanted = tasks.maximized_outputs() & set(self._surfaces)
        if wanted == self._top_hidden:
            return
        for name, entry in self._surfaces.items():
            win = entry.get("top")
            if win is not None:
                win.setProperty("autoHide", name in wanted)
        self._top_hidden = wanted

    @Slot(QObject, int, int, int, int)
    def setInputRect(self, window, x, y, w, h):
        """Nur dieser Bereich der Fläche nimmt die Maus an (der Rest geht ans Fenster darunter)."""
        if isinstance(window, QWindow):
            window.setMask(QRegion(x, y, w, h) if w > 0 and h > 0 else QRegion())

    # ---- Monitore -----------------------------------------------------------
    def _add_screen(self, screen):
        name = screen.name()
        if name in self._surfaces:
            return
        entry = {"screen": screen, "bg": None, "bar": None}
        entry.update({key: None for key in SURFACES})
        self._surfaces[name] = entry
        geo = screen.geometry()
        # im Testmodus kein Hintergrund, sonst wäre der Desktop verdeckt (außer für Prüf-Fotos)
        if self._layer or os.environ.get("CREATIVE_TEST_BACKGROUND"):
            entry["bg"] = self._create(screen, "background", "Wallpaper.qml", geo.width(), geo.height(), True)
            _win_show(entry["bg"])
        entry["bar"] = self._create(screen, "bar", "Taskbar.qml", geo.width(), BAR_HEIGHT, False)
        _win_show(entry["bar"])
        entry["top"] = self._create(screen, "top", "Topbar.qml", geo.width(), TOP_HEIGHT, False)
        _win_show(entry["top"])
        self._apply_tray_pos(entry)
        screen.geometryChanged.connect(lambda _g, n=name: self._relayout(n))
        screen.geometryChanged.connect(lambda _g: self.refreshPrimary())
        self.screensChanged.emit()
        self._top_hidden = set()            # neue Leiste: Zustand neu setzen
        self._update_topbars()

    def _remove_screen(self, screen):
        entry = self._surfaces.pop(screen.name(), None)
        if not entry:
            return
        getattr(self, "_top_hidden", set()).discard(screen.name())
        for key in ("bg", "bar", "top") + SURFACES:
            win = entry.get(key)
            if win is not None:
                _win_hide(win)
                win.deleteLater()
        if screen.name() in self._open.values():
            self._open = {key: "" for key in POPUPS}
        self.screensChanged.emit()
        self.openChanged.emit()

    def _relayout(self, name):
        entry = self._surfaces.get(name)
        if not entry:
            return
        for key in SURFACES:  # Menüs bei neuer Auflösung neu bauen
            win = entry.get(key)
            if win is not None:
                _win_hide(win)
                win.deleteLater()
                entry[key] = None
        geo = entry["screen"].geometry()
        bar = entry["bar"]
        bar.setProperty("surfaceWidth", geo.width())
        if entry.get("top") is not None:
            entry["top"].setProperty("surfaceWidth", geo.width())
            if not self._layer:
                _win_move(entry["top"], geo.x(), geo.y())
        if entry.get("bg") is not None:
            entry["bg"].setProperty("surfaceWidth", geo.width())
            entry["bg"].setProperty("surfaceHeight", geo.height())
        if not self._layer:
            _win_move(bar, geo.x(), geo.y() + geo.height() - BAR_HEIGHT)

    @Slot()
    def restoreDesktop(self):
        """Sichtbarkeit und Rendering nach dem Entsperren wiederherstellen."""
        for name, entry in self._surfaces.items():
            self._relayout(name)
            for key in ("bg", "bar", "top"):
                win = entry.get(key)
                if win is not None:
                    _win_show(win)
                    QMetaObject.invokeMethod(win, "requestUpdate")
            self._apply_tray_pos(entry)
        self.refreshPrimary()

    def _popup_height(self, screen, wanted):
        return min(wanted, screen.geometry().height() - BAR_HEIGHT - TOP_HEIGHT - 40) + POPUP_GAP

    def _create(self, screen, placement, content, width, height, keyboard, key=""):
        props = {
            "popupKey": key,
            "contentSource": QUrl.fromLocalFile(str(QML_DIR / "surfaces" / content)),
            "screenName": screen.name(),
            "placement": placement,
            "surfaceWidth": width,
            "surfaceHeight": height,
            "wantsKeyboard": keyboard,
        }
        win = self._component.createWithInitialProperties(props, self._engine.rootContext())
        if win is None:
            raise RuntimeError("\n".join(e.toString() for e in self._component.errors()))
        _win_set_screen(win, screen)
        if not self._layer:
            geo = screen.geometry()
            bottom = geo.y() + geo.height()
            if placement == "bar":
                _win_move(win, geo.x(), bottom - height)
            elif placement == "top":
                _win_move(win, geo.x(), geo.y())
            elif placement == "topleft":
                _win_move(win, geo.x(), geo.y() + TOP_HEIGHT)
            elif placement == "topright":
                _win_move(win, geo.x() + geo.width() - width, geo.y() + TOP_HEIGHT)
            elif placement == "left":
                _win_move(win, geo.x(), bottom - BAR_HEIGHT - height)
            else:
                _win_move(win, geo.x() + geo.width() - width, bottom - BAR_HEIGHT - height)
        return win

    def menues_freigeben(self, jetzt=None):
        """Seit MENUE_FREIGEBEN_S geschlossene Menüs löschen; _ensure legt sie beim nächsten Öffnen neu an.
        → Anzahl freigegebener Menüs."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        weg = 0
        for name, entry in self._surfaces.items():
            for key in set(MENUES_FREIGEBBAR):
                win = entry.get(key)
                if win is None or _win_visible(win) or self._open.get(key) == name:
                    self._versteckt_seit.pop((name, key), None)
                    continue
                seit = self._versteckt_seit.setdefault((name, key), jetzt)
                if jetzt - seit >= MENUE_FREIGEBEN_S:
                    entry[key] = None
                    self._versteckt_seit.pop((name, key), None)
                    win.deleteLater()
                    weg += 1
        if weg:
            QTimer.singleShot(1000, self._speicher_zurueck)
        return weg

    def _speicher_zurueck(self):
        self._engine.collectGarbage()
        self._engine.trimComponentCache()
        speicher.freigeben()

    def _ensure(self, name, key):
        entry = self._surfaces.get(name)
        if entry is None:
            return None
        # Tray-Menüs: oben links oder (Kalender) oben rechts – bei Seitenwechsel neu anlegen
        side = self._tray_side.get(key, self._tray_home()) if key in TRAY_POPUPS else None
        if side and entry[key] is not None and entry[key].property("placement") != side:
            _win_hide(entry[key])
            entry[key].deleteLater()
            entry[key] = None
        if entry[key] is None:
            screen = entry["screen"]
            if key == "start":
                entry[key] = self._create(screen, "left", "StartMenu.qml", START_WIDTH,
                                          self._popup_height(screen, 780), True, key)
            elif key == "panel":
                entry[key] = self._create(screen, side, "QuickPanel.qml", PANEL_WIDTH,
                                          self._popup_height(screen, 940), True, key)
            elif key == "bluetooth":
                entry[key] = self._create(screen, side, "BluetoothMenu.qml", PANEL_WIDTH,
                                          self._popup_height(screen, 620), True, key)
            elif key == "broadcast":
                entry[key] = self._create(screen, side, "BroadcastMenu.qml", PANEL_WIDTH,
                                          self._popup_height(screen, 600), True, key)
            elif key == "deck":
                entry[key] = self._create(screen, side, "DeckMenu.qml", PANEL_WIDTH,
                                          self._popup_height(screen, 420), True, key)
            elif key == "messenger":
                entry[key] = self._create(screen, side, "MessengerMenu.qml", PANEL_WIDTH + 20,
                                          self._popup_height(screen, 640), True, key)
            elif key == "notices":
                entry[key] = self._create(screen, side, "NoticeMenu.qml", PANEL_WIDTH + 40,
                                          self._popup_height(screen, 760), True, key)
            elif key == "trash":
                entry[key] = self._create(screen, "right", "TrashMenu.qml", TRASH_WIDTH,
                                          200 + POPUP_GAP, True, key)
            elif key == "appmenu":
                entry[key] = self._create(screen, side, "TrayAppMenu.qml", TRASH_WIDTH,
                                          self._popup_height(screen, 460), True, key)
            elif key == "bubble":     # Gibeon: Frage und Antwort über dem Startknopf
                entry[key] = self._create(screen, "left", "GibeonBlase.qml", 620, 320, False, key)
            elif key == "tasktip":    # ganze Breite, durchlässig für die Maus
                entry[key] = self._create(screen, "left", "TaskTip.qml", screen.geometry().width(),
                                          96, False, key)   # Platz für den Fortschrittsbalken
            elif key == "ueberlauf":  # ganze Breite: das Raster sitzt über dem „⋯“
                entry[key] = self._create(screen, "left", "Ueberlauf.qml", screen.geometry().width(),
                                          300 + POPUP_GAP, True, key)
            elif key == "taskmenu":   # ganze Breite: die Karte sitzt über dem angeklickten Symbol
                entry[key] = self._create(screen, "left", "TaskMenu.qml", screen.geometry().width(),
                                          190 + POPUP_GAP, True, key)
        return entry[key]

    # ---- Für QML --------------------------------------------------------------
    def _toggle(self, name, key):
        self._last_screen = name
        current = self._open[key]
        # Klick auf den Knopf eines Menüs, das sich gerade durch den Klick selbst
        # geschlossen hat (Fokusverlust), soll es nicht sofort wieder öffnen.
        last_key, last_time = self._last_auto_close
        if last_key == f"{key}:{name}" and time.monotonic() - last_time < 0.35:
            return
        if current == name:
            self.closePopups()
            return
        self.closePopups()
        win = self._ensure(name, key)
        if win is None:
            return
        self._open[key] = name
        _win_show(win)
        _win_activate(win)
        self.openChanged.emit()

    @Slot(str)
    def toggleStartMenu(self, name):
        self._toggle(name, "start")

    def toggleStartMenuOnActiveScreen(self, output_name):
        """Windows-Taste: Startmenü auf dem Monitor mit dem aktiven Fenster."""
        if self._open["start"]:
            self.closePopups()
            return
        name = output_name if output_name in self._surfaces else next(iter(self._surfaces), "")
        if name:
            self._toggle(name, "start")

    @Slot(str)
    def toggleQuickPanel(self, name):
        """Klick auf eine freie Stelle im Tray: Netzwerk-Teil (WLAN, VPN, Helligkeit, Nicht sperren)."""
        self.toggleQuickSection(name, "network")

    @Slot(str, str)
    def toggleQuickSection(self, name, section):
        """Tray-Symbol angeklickt: nur diesen Teil des Schnellzugriffs zeigen (volume/printer/network/calendar).
        Ist der Schnellzugriff schon mit einem anderen Teil offen, wird nur umgeschaltet."""
        section = section if section in ("volume", "printer", "network", "calendar", "konto") else "network"
        # Kalender und Konto gehören zu Uhr und Profilbild unten rechts in der Taskleiste: über der
        # Taskleiste rechts aufgehen, mit demselben Abstand wie die anderen Menüs
        side = "right" if section in ("calendar", "konto") else self._tray_home()
        if self._open.get("panel") == name and self._panel_focus != section and self._tray_side.get("panel") == side:
            self._panel_focus = section
            self.openChanged.emit()
            return
        self._panel_focus = section
        self.openChanged.emit()
        self._side_for("panel", side, name)
        self._toggle(name, "panel")

    def _side_for(self, key, side, name):
        """Menü auf die richtige Seite holen; ein offenes auf der anderen Seite erst schließen."""
        if self._tray_side.get(key, self._tray_home()) != side:
            if self._open.get(key):
                self.closePopups()
            self._tray_side[key] = side

    @Slot(str)
    def toggleBluetooth(self, name):
        self._toggle(name, "bluetooth")

    @Slot(str)
    def toggleAccount(self, name):
        """Klick aufs Profilbild ganz rechts: Konto-Menü (Profilbild ändern)."""
        self.toggleQuickSection(name, "konto")

    @Slot(str)
    def toggleCalendar(self, name):
        """Klick auf Uhr/Datum: nur der Kalender."""
        self.toggleQuickSection(name, "calendar")

    @Slot(str)
    def toggleBroadcast(self, name):
        """Broadcast-Symbol im Tray: Menü direkt am Tray (wie Lautstärke)."""
        self._toggle(name, "broadcast")

    @Slot(str)
    def toggleDeck(self, name):
        """Deck-Symbol im Tray: Menü direkt am Tray (wie Lautstärke)."""
        self._toggle(name, "deck")

    @Slot(str)
    def toggleMessenger(self, name):
        self._toggle(name, "messenger")

    @Slot(str)
    def toggleNotices(self, name):
        """Glocke in der Taskleiste: Benachrichtigungscenter."""
        self._toggle(name, "notices")

    @Slot(str)
    def toggleTrashMenu(self, name):
        self._toggle(name, "trash")

    @Slot(str, str)
    def toggleTrayAppMenu(self, name, item_key):
        self._tray_menu_key = item_key
        self._toggle(name, "appmenu")

    @Slot(str, "QVariantMap", float)
    def toggleTaskMenu(self, name, item, x):
        """Rechtsklick auf ein Programm in der Taskleiste: Neues Fenster / Schließen."""
        same = self._task_menu.get("key") == item.get("key")
        if self._open["taskmenu"] == name and same:
            self.closePopups()
            return
        last_key, last_time = self._last_auto_close
        if last_key == f"taskmenu:{name}" and time.monotonic() - last_time < 0.35:
            if same:
                return                         # gerade durch diesen Klick geschlossen
            self._last_auto_close = ("", 0.0)  # anderes Programm: Menü dort öffnen
        if self._open["taskmenu"]:
            self.closePopups()
        self._task_menu = dict(item, x=float(x))
        self._toggle(name, "taskmenu")

    @Slot(str, "QVariantList", float)
    def toggleUeberlauf(self, name, items, x):
        """Schmale Taskleiste: „⋯“ zeigt die Programme, die nicht mehr passen, und den Papierkorb."""
        self._ueberlauf = {"items": list(items or []), "x": float(x)}
        self.openChanged.emit()
        self._toggle(name, "ueberlauf")

    # ---- Name beim Drüberfahren ---------------------------------------------------
    @Slot(str, str, float, int)
    def showTaskTip(self, name, text, x, count):
        self.showTaskTipFor(name, text, x, count, "")

    @Slot(str, str, float, int, str)
    def showTaskTipFor(self, name, text, x, count, key):
        """Maus über einem Programm in der Taskleiste: kurz warten, dann den Namen zeigen.
        Zwischen zwei Symbolen wandert der Name sofort mit."""
        if not text or any(self._open.values()):
            return
        self._tip_hide_timer.stop()
        self._task_tip = {"screen": name, "text": text, "x": float(x), "count": int(count), "key": key}
        self.taskTipChanged.emit()
        if self._tip_shown_on == name:
            return
        self._tip_timer.start()

    def _show_task_tip(self):
        name = self._task_tip.get("screen", "")
        if not name or any(self._open.values()):
            return
        win = self._ensure(name, "tasktip")
        if win is None:
            return
        self._hide_task_tip()
        _win_show(win)
        self._tip_shown_on = name

    @Slot(str)
    def hideTaskTip(self, name):
        """Maus hat das Symbol verlassen."""
        self._tip_timer.stop()
        self._tip_hide_timer.start()

    def _hide_task_tip(self):
        self._tip_timer.stop()
        self._tip_hide_timer.stop()
        for screen, entry in self._surfaces.items():
            win = entry.get("tasktip")
            if win is not None and _win_visible(win):
                _win_hide(win)
        self._tip_shown_on = ""

    taskTip = Property("QVariantMap", lambda self: dict(self._task_tip), notify=taskTipChanged)

    # ---- Gibeon: Sprechblase zeigen, solange es etwas zu sehen gibt ----------------------
    def gibeon_blase(self, gibeon):
        """Bei jeder Änderung des Sprachassistenten: Blase auf dem Monitor des letzten Klicks zeigen/ausblenden."""
        zeigen = gibeon.aktiv or gibeon.zustand == "aus" and bool(gibeon.hinweis)
        zeigen = zeigen and bool(gibeon.frage or gibeon.antwort or gibeon.hinweis or gibeon.zustand in ("einrichten", "laedt"))
        name = self._last_screen if self._last_screen in self._surfaces else next(iter(self._surfaces), "")
        for screen, entry in self._surfaces.items():
            win = entry.get("bubble")
            if screen != name or not zeigen:
                if win is not None and _win_visible(win):
                    _win_hide(win)
        if zeigen and name:
            win = self._ensure(name, "bubble")
            if win is not None and not _win_visible(win):
                _win_show(win)

    @Slot()
    def hideBubble(self):
        for entry in self._surfaces.values():
            win = entry.get("bubble")
            if win is not None and _win_visible(win):
                _win_hide(win)

    @Slot(str)
    def noteScreen(self, name):
        self._last_screen = name

    @Slot()
    def closePopups(self):
        self._hide_task_tip()
        for entry in self._surfaces.values():
            for key in POPUPS:
                if entry[key] is not None and _win_visible(entry[key]):
                    _win_hide(entry[key])
        if any(self._open.values()):
            self._open = {key: "" for key in POPUPS}
            self.openChanged.emit()

    @Slot(str, str)
    def popupLostFocus(self, name, key):
        if key not in POPUPS:
            key = "start" if key == "left" else "panel"
        if self._open[key] == name:
            self._last_auto_close = (f"{key}:{name}", time.monotonic())
            self.closePopups()

    startMenuOpenOn = Property(str, lambda self: self._open["start"], notify=openChanged)
    quickPanelOpenOn = Property(str, lambda self: self._open["panel"], notify=openChanged)
    trashMenuOpenOn = Property(str, lambda self: self._open["trash"], notify=openChanged)
    ueberlaufOpenOn = Property(str, lambda self: self._open["ueberlauf"], notify=openChanged)
    ueberlauf = Property("QVariantMap", lambda self: dict(self._ueberlauf), notify=openChanged)
    # Monitor, auf dem gerade ein Menü aus der oberen Leiste offen ist (dann bleibt sie draußen)
    trayMenuOpenOn = Property(str, lambda self: next((self._open[k] for k in TRAY_POPUPS
                                                      if self._open.get(k)), ""), notify=openChanged)
    messengerOpenOn = Property(str, lambda self: self._open["messenger"], notify=openChanged)
    noticesOpenOn = Property(str, lambda self: self._open["notices"], notify=openChanged)
    panelFocus = Property(str, lambda self: self._panel_focus, notify=openChanged)
    trayMenuKey = Property(str, lambda self: self._tray_menu_key, notify=openChanged)
    taskMenu = Property("QVariantMap", lambda self: dict(self._task_menu), notify=openChanged)
    screenNames = Property("QStringList", lambda self: list(self._surfaces), notify=screensChanged)
    widgetScreens = Property("QVariantMap", lambda self: self._widget_screens, notify=widgetScreensChanged)

    @Slot(str, str, result=str)
    def setWidgetScreen(self, widget, name):
        if widget not in DESKTOP_WIDGETS or (name and name not in self._surfaces):
            return tr("Dieser Monitor ist gerade nicht verfügbar.")
        if self._widget_screens.get(widget, "") == name:
            return ""
        targets = self._widget_screens.copy()
        if name:
            targets[widget] = name
        else:
            targets.pop(widget, None)
        if not config.set_value("desktopWidgetScreens", targets):
            return tr("Die Monitor-Auswahl konnte nicht gespeichert werden.")
        self._widget_screens = targets
        self.widgetScreensChanged.emit()
        return ""

    # Widgets mit gedrückter Maustaste auf einen anderen Monitor ziehen: Während des Ziehens zeigt
    # der Zielmonitor einen Umriss („Geist“), beim Loslassen wandert das Widget dorthin.
    widgetGhost = Property("QVariantMap", lambda self: dict(self._widget_ghost), notify=widgetGhostChanged)

    # Fluid-Glas: KWin zeichnet hinter Leisten und Startmenü weich (siehe glas.py)
    blurAvailable = Property(bool, lambda self: glas.available(), constant=True)

    @Slot(QObject, "QVariantList")
    def setBlur(self, window, rects):
        glas.set_blur(window, rects)

    @Slot("QVariantMap")
    def setWidgetGhost(self, ghost):
        ghost = dict(ghost or {})
        if ghost != self._widget_ghost:
            self._widget_ghost = ghost
            self.widgetGhostChanged.emit()

    @Slot(str, result="QVariantMap")
    def screenGeometry(self, name):
        for screen in QGuiApplication.screens():
            if screen.name() == name:
                g = screen.geometry()
                return {"x": g.x(), "y": g.y(), "width": g.width(), "height": g.height()}
        return {}

    @Slot(float, float, result=str)
    def screenAt(self, x, y):
        """Monitor unter einem Punkt in Desktop-Koordinaten (nur Monitore mit Schreibtisch)."""
        for screen in QGuiApplication.screens():
            g = screen.geometry()
            if g.x() <= x < g.x() + g.width() and g.y() <= y < g.y() + g.height():
                return screen.name() if screen.name() in self._surfaces else ""
        return ""

    # Schreibtisch-Symbole erscheinen nur auf dem Hauptbildschirm
    primaryScreen = Property(str, lambda self: self._primary(), notify=openChanged)


def main():
    parser = argparse.ArgumentParser(prog="creative-shell")
    parser.add_argument("--dev", action="store_true",
                        help="ohne Layer-Shell starten (zum Testen in jedem Desktop)")
    args = parser.parse_args()

    # Eigener Look nur für dieses Programm (nicht an gestartete Apps vererben)
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("creative-shell")
    app.setDesktopFileName("creative-shell")
    app.setQuitOnLastWindowClosed(False)
    # Ergebnisse von Hintergrund-Threads nur im Haupt-Thread verarbeiten (siehe mainthread.py)
    from .mainthread import install as _install_mainthread
    _mainthread_timer = _install_mainthread()  # noqa: F841 – muss am Leben bleiben

    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_DIR))
    # Symbole als Dateien (kein Python-Bildlieferant – der konnte den Start verklemmen)
    icon_files = IconFiles()
    engine.rootContext().setContextProperty("iconFiles", icon_files)

    cfg = config.load()
    apps = AppModel(cfg["pinned"])
    tasks = TaskModel(apps, KWinBridge())
    models = {
        "apps": apps,
        "tasks": tasks,
        "network": NetworkModel(),
        "vpn": VpnModel(),
        "bluetooth": BluetoothModel(),
        "brightness": BrightnessModel(),
        "audioOutput": VolumeModel(),
        "printers": PrinterModel(),
        "session": SessionModel(),
        "trash": TrashModel(),
        "desktop": DesktopModel(),
        "trayApps": TrayItems(tasks),
        "desktopStats": DesktopStats(),
        "akku": Akku(),
        "rssWidget": DesktopWidget("RSS"),
        "widgetExtras": WidgetExtras(),
        "miniPlayerLink": MiniPlayerLink(),
        "kiHelper": KiHelfer(),
        "uebersetzer": Uebersetzer(),
        "weatherWidget": DesktopWidget("Weather"),
        # Aurora-Widgets: Kalender (iCal) und Börse
        "calendarWidget": DesktopWidget("Calendar"),
        "stocksWidget": DesktopWidget("Stocks"),
        "kinoWidget": DesktopWidget("Movies"),
        "visualizer": Visualizer(),
        "nowplaying": NowPlaying(),
        "broadcast": BroadcastTray(),
        "deckTray": DeckTray(),
        "shelf": ShelfModel(apps),
        "messenger": MessengerModel(),
        # Benachrichtigungscenter (Glocke): E-Mail, Discord, WhatsApp und alle anderen Meldungen
        "notices": NoticeCenter(),
        # Fenster wachsen aus dem angeklickten Symbol (KWin-Effekt „gibeon-fenster“)
        "windowAnim": WindowAnimation(tasks),
        # Entwickler-Widget (Besuche, Downloads, Fehlermeldungen) – nur mit „gibeon-entwickler an“
        "devStats": DevStats(),
        # Land anonym mitteilen (nur mit Zustimmung) – Schalter in Willkommen/Einstellungen
        "regionConsent": RegionConsent(),
    }
    # Termine für beide Kalender (Widget und Schnellzugriff): Gibeons eigene + iCal
    models["terminListe"] = TerminListe(models["calendarWidget"])
    models["widgetExtras"].kwin = tasks._kwin       # Mini-Player-Fenster über seine Karte legen
    # Regenradar im Wetter-Widget folgt dem Ort des Wetters
    models["radar"] = Radar(models["weatherWidget"])
    # Lebendiger Hintergrund (Tageszeit, Wetter) und „Let it snow“ im Dezember/Januar
    models["jahreszeit"] = Jahreszeit(models["weatherWidget"])
    # Game-Hub-Turbo: beim Spielen Nicht stören, KI-Speicher frei, Lüfter auf Leistung
    models["turbo"] = GameTurbo(models["kiHelper"])
    # Gibeon – der Sprachassistent (Rechtsklick auf den Startknopf); nutzt das Qwen 4 des KI-Helfers
    from .assistent import GibeonAssistent, laufwerke as gibeon_laufwerke
    models["gibeon"] = GibeonAssistent(
        models["kiHelper"], models["calendarWidget"],
        apps=lambda: [(e.name, e.desktop_id, (e.keywords or "").split()) for e in apps._all],
        laufwerke=gibeon_laufwerke, starte_app=apps.launch)
    app.aboutToQuit.connect(models["gibeon"].ausschalten)
    app.aboutToQuit.connect(models["turbo"]._aus)
    use_layer = not args.dev and app.platformName() == "wayland" and layer_shell_available(engine)
    if not use_layer and not args.dev:
        print("creative-shell: Layer-Shell nicht verfügbar – starte im einfachen Fenstermodus")

    shell = ShellController(app, engine, use_layer)
    models["gibeon"].changed.connect(lambda: shell.gibeon_blase(models["gibeon"]))
    ctx = engine.rootContext()
    def _scene():
        from creative_shell import look
        raw = config.load().get("wallpaper") or ""
        if not raw:
            # Standard: bewegte Szene „Welle“ (Gibeon OS 4 „Mellow Mars“)
            return look.scene_dir(QML_DIR, look.DEFAULT_SCENE)
        if raw.startswith(look.SCENE_PREFIX):
            # Nicht mehr mitgelieferte Szenen (Emerald Earth, Umlaufbahn …) → Welle
            return (look.scene_dir(QML_DIR, raw[len(look.SCENE_PREFIX):])
                    or look.scene_dir(QML_DIR, look.DEFAULT_SCENE))
        return None

    def wallpaper_url():
        scene = _scene()
        if scene is not None:
            from creative_shell import look
            return QUrl.fromLocalFile(str(look.accent_file(scene, "bild.svg")))   # in der Akzentfarbe
        path = os.path.expanduser(config.load().get("wallpaper") or "")
        if not path or not os.path.exists(path):
            from creative_shell import look
            path = str(look.default_wallpaper(QML_DIR))
        return QUrl.fromLocalFile(path)

    def wallpaper_anim():
        """Bewegter Hintergrund (Standard „Welle“ oder eine gewählte Szene, wenn eingeschaltet):
        Ebenen-Ordner + Daten (Sterne, Ebenen) aus ebenen.json – sonst {}."""
        cfg = config.load()
        if not cfg.get("wallpaperAnimated", True):
            return {}
        scene = _scene()
        path = os.path.expanduser(cfg.get("wallpaper") or "")
        if scene is None and path and (os.path.exists(path) or path.startswith("szene:")):
            return {}
        from creative_shell import look
        if scene is None:
            return {}
        folder = scene
        try:
            data = json.loads((folder / "ebenen.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        data["folder"] = QUrl.fromLocalFile(str(folder)).toString() + "/"
        return look.accent_scene(data)          # Grund, Lichtbänder, Funkeln in der Akzentfarbe

    def wallpaper_refresh(_p=None):
        ctx.setContextProperty("wallpaperUrl", wallpaper_url())
        ctx.setContextProperty("wallpaperAnim", wallpaper_anim())

    wallpaper_refresh()
    # Neues Hintergrundbild aus der Systemsteuerung sofort übernehmen
    cfg_dir = config.config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    watcher = QFileSystemWatcher([str(cfg_dir)])
    watcher.directoryChanged.connect(wallpaper_refresh)
    # Design gewechselt (Einstellungen → Darstellung)? Dann die Oberfläche neu laden:
    # Code 75 = der Supervisor startet sofort neu, ohne es als Absturz zu zählen.
    from creative_shell import look as _look
    started_look = (_look.read(), _look.read_colors())

    def look_changed(_p=None):
        if (_look.read(), _look.read_colors()) != started_look:
            QTimer.singleShot(400, lambda: app.exit(75))
    watcher.directoryChanged.connect(look_changed)
    # Systemtray oben links ↔ Taskleiste (Systemsteuerung › Darstellung) sofort übernehmen
    watcher.directoryChanged.connect(lambda _p=None: QTimer.singleShot(150, shell.reload_tray_pos))
    # Startmenü-Ansicht (Kategorien / A–Z / Kacheln) sofort übernehmen, nicht erst nach dem Neustart
    watcher.directoryChanged.connect(lambda _p=None: QTimer.singleShot(150, apps.refreshStyle))
    ctx.setContextProperty("shell", shell)
    for name, model in models.items():
        ctx.setContextProperty(name, model)
    shell.watch_tasks(tasks)
    shell.start()
    # Anmelde-Ton, sobald der Desktop gezeichnet ist (einmal pro Sitzung)
    QTimer.singleShot(1500, play_login_sound)

    # Fensterliste von KWin und Windows-Tastenkürzel über D-Bus
    bus = ShellBus(shell, tasks, apps, models["session"], {
        "shelf": models["shelf"], "stats": models["desktopStats"],
        "rss": models["rssWidget"], "weather": models["weatherWidget"],
        "kalender": models["calendarWidget"], "boerse": models["stocksWidget"],
        "kino": models["kinoWidget"],
        "extras": models["widgetExtras"], "ki": models["kiHelper"], "uebersetzer": models["uebersetzer"], "viz": models["visualizer"],
    })
    bus.register()

    # Strg+C / systemd-Stopp sauber beenden
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)

    _region_timer = start_reporting(app)   # monatliche Land-Meldung (nur mit Zustimmung)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
