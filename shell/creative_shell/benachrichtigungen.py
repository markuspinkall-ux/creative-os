"""Benachrichtigungscenter in der Taskleiste (Glocke mit Zähler).

Liest den Verlauf, den der Benachrichtigungsdienst schreibt (~/.local/state/gibeon/benachrichtigungen.json),
und schickt Änderungen per D-Bus an den Dienst (org.gibeon.Benachrichtigungen). Dazu die Schalter
pro Quelle: E-Mail (Postfach im Hintergrund prüfen), Discord und WhatsApp (mit dem PC starten,
damit Nachrichten auch ankommen, wenn das Fenster zu ist).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QSettings, QTimer, Signal, Slot

from creative_shell import autostart

DBUS = ["dbus-send", "--session", "--type=method_call", "--dest=org.freedesktop.Notifications",
        "/org/freedesktop/Notifications"]
IFACE = "org.gibeon.Benachrichtigungen."

# Quellen in der Reihenfolge im Center
QUELLEN = [
    {"key": "mail", "name": "E-Mail", "icon": "creative-mail", "desktop": "creative-mail.desktop"},
    {"key": "discord", "name": "Discord", "icon": "discord", "desktop": "discord.desktop"},
    {"key": "whatsapp", "name": "WhatsApp", "icon": "creative-whatsapp", "desktop": "creative-whatsapp.desktop"},
]


def verlauf_datei():
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "gibeon" / "benachrichtigungen.json"


def zeit_text(stamp, now=None):
    """„gerade eben“, „vor 5 Min.“, „14:32“, „gestern“, „Mo, 14. Dez“."""
    now = now or time.time()
    d = max(0, now - float(stamp or 0))
    if d < 60:
        return tr("gerade eben")
    if d < 3600:
        return tr("vor {n} Min.", n=int(d // 60))
    t, n = time.localtime(stamp), time.localtime(now)
    if t.tm_yday == n.tm_yday and t.tm_year == n.tm_year:
        return time.strftime("%H:%M", t)
    if d < 2 * 86400 and (n.tm_yday - t.tm_yday) % 365 == 1:
        return tr("gestern")
    tage = [tr("Mo"), tr("Di"), tr("Mi"), tr("Do"), tr("Fr"), tr("Sa"), tr("So")]
    return f"{tage[t.tm_wday]}, {t.tm_mday}.{t.tm_mon:02d}."


def discord_ton_datei():
    """Gemeinsame Datei mit der Discord-App: „stumm=1“ = Discord spielt gar keinen Ton ab."""
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-os" / "discord.conf"


def discord_stumm():
    try:
        text = discord_ton_datei().read_text(encoding="utf-8")
    except OSError:
        return False
    return any(z.split("=", 1)[1].strip().lower() in ("1", "true", "an", "ja")
               for z in text.splitlines() if z.strip().lower().startswith("stumm") and "=" in z)


def discord_stumm_setzen(an):
    datei = discord_ton_datei()
    datei.parent.mkdir(parents=True, exist_ok=True)
    tmp = datei.with_suffix(".tmp")
    tmp.write_text(f"stumm={1 if an else 0}\n", encoding="utf-8")
    tmp.replace(datei)


def mail_angemeldet():
    return bool(QSettings("Creative OS", "Creative Mail").value("account", "", type=str))


def desktop_vorhanden(desktop):
    return any((d / desktop).exists() for d in (Path.home() / ".local/share/applications",
                                                 Path("/usr/share/applications")))


class NoticeCenter(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {"eintraege": [], "dnd": False, "stumm": [], "mailPruefen": True}
        self._datei = verlauf_datei()
        self._watch = QFileSystemWatcher(self)
        self._watch.directoryChanged.connect(lambda _p: self._reload_bald())
        self._watch.fileChanged.connect(lambda _p: self._reload_bald())
        self._bald = QTimer(self, singleShot=True, interval=150)
        self._bald.timeout.connect(self.reload)
        self._tick = QTimer(self, interval=60_000)          # „vor 5 Min.“ weiterzählen
        self._tick.timeout.connect(self.changed.emit)
        self._tick.start()
        self._watch_setup()
        self.reload()

    def _watch_setup(self):
        try:
            self._datei.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            return
        if str(self._datei.parent) not in self._watch.directories():
            self._watch.addPath(str(self._datei.parent))
        # Discord-Ton (auch über das Tray-Menü von Discord umschaltbar)
        ton = discord_ton_datei().parent
        try:
            ton.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        if ton.is_dir() and str(ton) not in self._watch.directories():
            self._watch.addPath(str(ton))
        if self._datei.exists() and str(self._datei) not in self._watch.files():
            self._watch.addPath(str(self._datei))

    def _reload_bald(self):
        self._bald.start()

    @Slot()
    def reload(self):
        self._watch_setup()
        try:
            data = json.loads(self._datei.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._data = data
        except (OSError, ValueError):
            pass
        self.changed.emit()

    def _call(self, method, *args):
        try:
            subprocess.Popen(DBUS + [IFACE + method, *args], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass

    # ---- Aktionen aus dem Center ---------------------------------------------------------------
    @Slot(str)
    def open(self, hid):
        self._call("Oeffnen", "string:" + hid)

    @Slot(str)
    def remove(self, hid):
        self._data["eintraege"] = [e for e in self._data.get("eintraege", []) if e.get("id") != hid]
        self.changed.emit()
        self._call("Entfernen", "string:" + hid)

    @Slot(str)
    def clearAll(self, quelle=""):
        self._call("AlleEntfernen", "string:" + (quelle or ""))

    @Slot()
    def markRead(self):
        if self.unread:
            self._call("Gelesen")

    @Slot(bool)
    def setDnd(self, on):
        self._call("NichtStoeren", "boolean:" + ("true" if on else "false"))

    @Slot(str, bool)
    def setMuted(self, key, muted):
        self._call("Stumm", "string:" + key, "boolean:" + ("true" if muted else "false"))

    @Slot(str, bool)
    def setTonAus(self, key, aus):
        """Discord komplett stumm (kein Gedudel, aber auch kein Sprachchat) – wirkt sofort und bleibt."""
        if key != "discord":
            return
        try:
            discord_stumm_setzen(aus)
        except OSError:
            return
        self.changed.emit()

    @Slot(bool)
    def setMailCheck(self, on):
        self._call("MailPruefen", "boolean:" + ("true" if on else "false"))

    @Slot(str, bool)
    def setAutostart(self, key, on):
        q = next((x for x in QUELLEN if x["key"] == key), None)
        if not q or key == "mail":
            return
        if on:
            for d in (Path("/usr/share/applications"), Path.home() / ".local/share/applications"):
                if (d / q["desktop"]).exists():
                    autostart.enable(q["desktop"], str(d / q["desktop"]))
                    break
            # gleich im Hintergrund starten, damit ab jetzt Nachrichten ankommen
            cmd = autostart.tray_command(str(autostart.autostart_dir() / q["desktop"]))
            if cmd:
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     start_new_session=True)
                except (OSError, TypeError):
                    pass
        else:
            autostart.disable(q["desktop"])
        self.changed.emit()

    @Slot(str)
    def openApp(self, key):
        q = next((x for x in QUELLEN if x["key"] == key), None)
        for d in (Path.home() / ".local/share/applications", Path("/usr/share/applications")):
            if q and (d / q["desktop"]).exists():
                subprocess.Popen(["gio", "launch", str(d / q["desktop"])], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return

    # ---- Daten für die Oberfläche -----------------------------------------------------------------
    def _items(self):
        now = time.time()
        out = []
        for e in reversed(self._data.get("eintraege", [])):
            q = e.get("quelle") or ""
            out.append({**e, "quelle": q or "andere", "zeitText": zeit_text(e.get("zeit"), now),
                        "appName": next((x["name"] for x in QUELLEN if x["key"] == q), e.get("app") or tr("Programm"))})
        return out

    def _sources(self):
        stumm = set(self._data.get("stumm", []))
        out = []
        for q in QUELLEN:
            entry = dict(q, muted=q["key"] in stumm, installed=desktop_vorhanden(q["desktop"]))
            if q["key"] == "mail":
                entry["ready"] = mail_angemeldet()
                entry["background"] = bool(self._data.get("mailPruefen", True))
            else:
                entry["ready"] = True
                entry["background"] = autostart.is_enabled(q["desktop"])
            entry["tonAus"] = q["key"] == "discord" and discord_stumm()
            out.append(entry)
        return out

    items = Property("QVariantList", _items, notify=changed)
    sources = Property("QVariantList", _sources, notify=changed)
    unread = Property(int, lambda self: sum(1 for e in self._data.get("eintraege", []) if not e.get("gelesen")),
                      notify=changed)
    dnd = Property(bool, lambda self: bool(self._data.get("dnd")), notify=changed)
