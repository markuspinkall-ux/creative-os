"""Systemsteuerung › Apps: alle installierten Apps mit Schalter fürs Startmenü.

Aus = die App verschwindet sofort aus dem Startmenü, An = sie steht wieder drin.
Gespeichert wird in derselben Liste wie „Aus Startmenü entfernen“ (shell.json › hiddenStartApps),
so passen Rechtsklick im Startmenü, Darstellung › Ausgeblendete Apps und diese Seite immer zusammen.
Läuft die Shell, übernimmt sie die Änderung über D-Bus sofort.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os

from PySide6.QtCore import Property, QLocale, QObject, Signal, Slot

from creative_shell import apps as shell_apps
from creative_shell import config as shell_config

# Ohne Systemsteuerung im Startmenü kommt man (außer mit Win+I) nicht mehr an diese Seite
PROTECTED = {"creative-settings.desktop"}


def installed_apps(langs=None):
    """Alle Apps, die im Startmenü stehen können (wie die Shell sie findet), mit An/Aus-Stand."""
    if langs is None:
        locale = QLocale().name()
        langs = [locale, locale.split("_")[0]]
    found = {}
    for base in shell_apps.application_dirs():
        if not base.is_dir():
            continue
        for path in base.rglob("*.desktop"):
            desktop_id = str(path.relative_to(base)).replace(os.sep, "-")
            if desktop_id not in found:   # frühere Verzeichnisse haben Vorrang (wie in der Shell)
                found[desktop_id] = shell_apps.parse_desktop_file(path, desktop_id, langs)
    hidden = {h for h in shell_config.load().get("hiddenStartApps", []) if isinstance(h, str)}
    rows = []
    for e in found.values():
        if e is None or e.hidden or shell_apps.is_steam_game(e):
            continue
        rows.append({
            "desktopId": e.desktop_id,
            "name": e.name,
            "icon": e.icon,
            "comment": e.comment,
            "category": shell_apps.category_of(e),
            "own": not shell_apps.is_foreign(e),
            "enabled": e.desktop_id not in hidden,
            "locked": e.desktop_id in PROTECTED,
        })
    rows.sort(key=lambda r: shell_apps._plain(r["name"]))
    return rows


class AppsModel(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._apps = []
        self._shell = False

    def _bus(self):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface
        from creative_shell.dbus_service import PATH, SERVICE
        bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
        bus.setTimeout(1500)
        return bus

    def _ask_shell(self, method, desktop_id):
        """Shell ändert Liste und Startmenü sofort (wenn sie läuft)."""
        try:
            bus = self._bus()
            if bus.isValid():
                bus.call(method, desktop_id)
        except ImportError:
            pass

    @Slot()
    def refresh(self):
        self._apps = installed_apps()
        self.changed.emit()

    @Slot(str, bool)
    def setEnabled(self, desktop_id, on):
        row = next((r for r in self._apps if r["desktopId"] == desktop_id), None)
        if row is None or (row["locked"] and not on):
            return
        self._ask_shell("showInStartMenu" if on else "hideFromStartMenu", desktop_id)
        # Shell nicht erreichbar (oder kennt die App noch nicht): selbst speichern –
        # die Shell übernimmt es spätestens beim nächsten Neuladen der App-Liste.
        hidden = [h for h in shell_config.load().get("hiddenStartApps", []) if isinstance(h, str)]
        if on and desktop_id in hidden:
            shell_config.set_value("hiddenStartApps", [h for h in hidden if h != desktop_id])
        elif not on and desktop_id not in hidden:
            shell_config.set_value("hiddenStartApps", [*hidden, desktop_id])
        # Stand neu lesen (was wirklich gespeichert ist), aber Reihenfolge und Liste behalten
        now_hidden = {h for h in shell_config.load().get("hiddenStartApps", []) if isinstance(h, str)}
        self._apps = [{**r, "enabled": r["desktopId"] not in now_hidden} for r in self._apps]
        self.changed.emit()

    apps = Property("QVariantList", lambda self: self._apps, notify=changed)
    enabledCount = Property(int, lambda self: sum(1 for r in self._apps if r["enabled"]), notify=changed)
