"""Gibeon OS – Benachrichtigungen (org.freedesktop.Notifications).

Zeigt Meldungen von Programmen (Steam, Discord, WhatsApp, Downloads, Updates …) unten rechts
über der Taskleiste im Gibeon-Look und merkt sie sich fürs Benachrichtigungscenter (Glocke in der
Taskleiste, siehe verlauf.py). Prüft außerdem das Postfach aus Mail auf neue E-Mails (mailcheck.py).
Startpunkt: `creative-notifyd`.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
for base in (HERE.parent.parent / "shell", Path("/usr/lib/creative-shell")):
    if (base / "creative_shell").is_dir():
        sys.path.insert(0, str(base))
        break

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402

from creative_notify.verlauf import QUELLEN, Verlauf, quelle  # noqa: E402

MAX_SHOWN = 4


class Center(QObject):
    """Hält die sichtbaren Meldungen und spricht mit D-Bus."""
    changed = Signal()

    def __init__(self, parent=None, verlauf=None):
        super().__init__(parent)
        self._items = []          # [{id, app, icon, summary, body, actions:[{key,label}], timeout}]
        self._next = 1
        self._bus = None          # D-Bus-Objekt (für Signale)
        self.verlauf = verlauf if verlauf is not None else Verlauf()
        self._live = {}           # Verlaufs-Id → Meldungs-Id, solange die Meldung noch sichtbar ist
        self.mailcheck = None

    def notify(self, app, replaces, icon, summary, body, actions, hints, timeout):
        nid = int(replaces) if replaces else self._next
        if not replaces:
            self._next += 1
        hints = hints if hasattr(hints, "get") else {}
        q = quelle(app, str(hints.get("desktop-entry", "")))
        if self.verlauf.stumm(q, app):
            return nid                                   # im Center stummgeschaltet: gar nichts zeigen
        if str(summary or body or "").strip() and not bool(hints.get("transient", False)):
            if replaces:                                 # aktualisierte Meldung: alten Eintrag ersetzen
                for old in [h for h, n in self._live.items() if n == nid]:
                    self.verlauf.entfernen(old)
                    del self._live[old]
            img = str(icon or hints.get("image-path", "") or "")
            if img.startswith("file://"):
                img = QUrl(img).toLocalFile()
            desktop = str(hints.get("desktop-entry", "") or "")
            if desktop and not desktop.endswith(".desktop"):
                desktop += ".desktop"
            hid = self.verlauf.neu(str(app or ""), str(summary or ""), str(body or ""), img, desktop, q)
            self._live[hid] = nid
        if self.verlauf.dnd and int(hints.get("urgency", 1)) < 2:
            return nid                                   # Nicht stören: nur ins Center, keine Einblendung
        acts = []
        for i in range(0, len(actions) - 1, 2):
            acts.append({"key": str(actions[i]), "label": str(actions[i + 1])})
        img = str(icon or "")
        if not img:
            for k in ("image-path", "image_path"):
                if k in hints:
                    img = str(hints[k])
        if img.startswith("file://"):
            img = QUrl(img).toLocalFile()
        urgency = int(hints.get("urgency", 1)) if hasattr(hints, "get") else 1
        if timeout is None or int(timeout) < 0:
            timeout = 6500 if urgency < 2 else 0          # kritisch: bleibt stehen
        item = {"id": nid, "app": str(app or ""), "icon": img, "summary": str(summary or ""),
                "body": str(body or ""), "actions": [a for a in acts if a["key"] != "default"],
                "hasDefault": any(a["key"] == "default" for a in acts), "timeout": int(timeout),
                "critical": urgency >= 2, "stamp": time.time()}
        self._items = [x for x in self._items if x["id"] != nid] + [item]
        self._items = self._items[-MAX_SHOWN:]
        self.changed.emit()
        return nid

    @Slot(int)
    def close(self, nid):
        self._remove(nid, 2)                 # vom Benutzer geschlossen

    @Slot(int)
    def expire(self, nid):
        self._remove(nid, 1)                 # abgelaufen

    def close_by_app(self, nid):
        self._remove(nid, 3)

    @Slot(int, str)
    def invoke(self, nid, key):
        if key == "default":
            item = next((x for x in self._items if x["id"] == nid), None)
            hid = next((h for h, n in self._live.items() if n == nid), None)
            if hid:
                self.verlauf.entfernen(hid)               # angeklickt = erledigt
            if item and item.get("app") == "Mail":        # eigene Meldung: Mail öffnen
                starte_app(QUELLEN["mail"]["desktop"])
        if self._bus is not None:
            try:
                self._bus.ActionInvoked(nid, key)
            except Exception:
                pass
        self._remove(nid, 2)

    def _remove(self, nid, reason):
        before = len(self._items)
        self._items = [x for x in self._items if x["id"] != nid]
        if len(self._items) != before:
            self.changed.emit()
            if self._bus is not None:
                try:
                    self._bus.NotificationClosed(nid, reason)
                except Exception:
                    pass

    # ---- Benachrichtigungscenter (Aufrufe aus der Taskleiste über D-Bus) --------------------
    def oeffnen(self, hid):
        """Eintrag angeklickt: läuft die Meldung noch, dem Programm Bescheid geben, sonst die App öffnen."""
        e = self.verlauf.eintrag(hid)
        nid = self._live.get(hid)
        live = next((x for x in self._items if x["id"] == nid), None) if nid else None
        if live and live.get("hasDefault"):
            self.invoke(nid, "default")
        elif e and e.get("desktop"):
            starte_app(e["desktop"])
        self.verlauf.entfernen(hid)

    def neue_mail(self, von, betreff):
        if not von:          # Sammelmeldung: Betreff ist die Anzahl weiterer Mails
            self.notify("Mail", 0, "creative-mail", tr("Weitere neue E-Mails"),
                        tr("{n} weitere ungelesene E-Mails", n=betreff), ["default", tr("Öffnen")],
                        {"desktop-entry": "creative-mail"}, -1)
        else:
            self.notify("Mail", 0, "creative-mail", tr("Neue E-Mail von {name}", name=von),
                        betreff or tr("(Ohne Betreff)"), ["default", tr("Öffnen")],
                        {"desktop-entry": "creative-mail"}, -1)

    @Slot(str, result=bool)
    def iconOk(self, name):
        from PySide6.QtGui import QIcon
        if not name:
            return False
        if name.startswith("/"):
            return os.path.exists(name)
        return QIcon.hasThemeIcon(name)

    items = Property("QVariantList", lambda self: self._items, notify=changed)


def starte_app(desktop):
    """App über ihre .desktop-Datei öffnen (läuft sie schon, holt sie sich selbst nach vorn)."""
    for d in (Path.home() / ".local/share/applications", Path("/usr/share/applications")):
        if (d / desktop).exists():
            try:
                subprocess.Popen(["gio", "launch", str(d / desktop)], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass
            return


def start_dbus(center):
    """org.freedesktop.Notifications über dbus-python (läuft in Qts GLib-Schleife mit)."""
    try:
        import dbus
        import dbus.service
        from dbus.mainloop.glib import DBusGMainLoop
    except ImportError:
        print("creative-notifyd: python3-dbus fehlt")
        return None
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    try:
        name = dbus.service.BusName("org.freedesktop.Notifications", bus, do_not_queue=True, replace_existing=True,
                                    allow_replacement=True)
    except dbus.exceptions.NameExistsException:
        print("creative-notifyd: ein anderer Benachrichtigungsdienst läuft schon")
        return None

    class Server(dbus.service.Object):
        @dbus.service.method("org.freedesktop.Notifications", in_signature="", out_signature="as")
        def GetCapabilities(self):
            return ["body", "actions", "icon-static", "persistence"]

        @dbus.service.method("org.freedesktop.Notifications", in_signature="susssasa{sv}i", out_signature="u")
        def Notify(self, app, replaces, icon, summary, body, actions, hints, timeout):
            return center.notify(app, int(replaces), icon, summary, body, list(actions),
                                 {str(k): v for k, v in hints.items()}, int(timeout))

        @dbus.service.method("org.freedesktop.Notifications", in_signature="u", out_signature="")
        def CloseNotification(self, nid):
            center.close_by_app(int(nid))

        @dbus.service.method("org.freedesktop.Notifications", in_signature="", out_signature="ssss")
        def GetServerInformation(self):
            return ("Gibeon OS", "Gibeon OS", "1.0", "1.2")

        @dbus.service.signal("org.freedesktop.Notifications", signature="uu")
        def NotificationClosed(self, nid, reason):
            pass

        @dbus.service.signal("org.freedesktop.Notifications", signature="us")
        def ActionInvoked(self, nid, key):
            pass

        # Benachrichtigungscenter (Glocke in der Taskleiste)
        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="s", out_signature="")
        def Oeffnen(self, hid):
            center.oeffnen(str(hid))

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="s", out_signature="")
        def Entfernen(self, hid):
            center.verlauf.entfernen(str(hid))

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="s", out_signature="")
        def AlleEntfernen(self, q):
            center.verlauf.alle_entfernen(str(q))

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="", out_signature="")
        def Gelesen(self):
            center.verlauf.gelesen()

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="b", out_signature="")
        def NichtStoeren(self, an):
            center.verlauf.setze_dnd(bool(an))

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="sb", out_signature="")
        def Stumm(self, key, an):
            center.verlauf.setze_stumm(str(key), bool(an))

        @dbus.service.method("org.gibeon.Benachrichtigungen", in_signature="b", out_signature="")
        def MailPruefen(self, an):
            center.verlauf.setze_mail(bool(an))
            if an and center.mailcheck is not None:
                center.mailcheck.jetzt(sofort=True)

    server = Server(bus, "/org/freedesktop/Notifications")
    server._name = name
    center._bus = server
    return server


def main():
    QQuickStyle.setStyle("Basic")
    os.environ.setdefault("QT_QPA_PLATFORM", "wayland")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Creative Benachrichtigungen")
    app.setDesktopFileName("creative-notifyd")
    app.setQuitOnLastWindowClosed(False)
    center = Center()
    engine = QQmlApplicationEngine()
    from creative_shell.icons import IconFiles
    icon_files = IconFiles()
    engine.rootContext().setContextProperty("iconFiles", icon_files)
    for d in (HERE.parent.parent / "shell" / "creative_shell" / "qml", Path("/usr/lib/creative-shell/creative_shell/qml")):
        if (d / "Creative" / "qmldir").exists():
            engine.addImportPath(str(d))
            break
    engine.rootContext().setContextProperty("center", center)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    if "--selftest" in sys.argv:
        center.notify("Test", 0, "dialog-information", tr("Selbsttest"), tr("Benachrichtigungen funktionieren."), [], {}, 1000)
        print("Benachrichtigungen: Selbsttest bestanden")
        return 0
    keep = start_dbus(center)
    if keep is None:
        return 0
    from creative_notify.mailcheck import MailCheck
    center.mailcheck = MailCheck(lambda: center.verlauf.mail_pruefen)
    center.mailcheck.neueMail.connect(center.neue_mail)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
