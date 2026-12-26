"""App-Liste für Startmenü und Taskleiste.

Liest alle .desktop-Dateien nach XDG-Standard (System, Flatpak, Benutzer),
sortiert sie alphabetisch, gruppiert nach Anfangsbuchstaben und filtert für
die Suche. Neue oder entfernte Apps erscheinen automatisch.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import configparser
import os
import shlex
import shutil
import time
import unicodedata
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QFileSystemWatcher,
    QLocale,
    QModelIndex,
    Qt,
    QTimer,
    Signal,
    Slot,
)

from . import config, startlayout
from .runner import spawn_detached

KINDER_KONTEN = Path("/var/lib/creative-os/kinderkonten")
KINDER_APPS = Path(os.environ.get("CREATIVE_KINDER_APPS", "/var/lib/creative-os/kinder-apps"))
USERS_HELPER = "/usr/libexec/creative-users-helper"


def _zeilen(path):
    try:
        return [z for z in path.read_text(encoding="utf-8").split() if z]
    except OSError:
        return []


def kindershop_ids():
    """Im Kinder-App-Shop installierte Apps (nur im Kinder-Launcher, nie im Startmenü)."""
    import json
    p = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "gibeon-kinder" / "apps.json"
    try:
        return {a["id"] + ".desktop" for a in json.loads(p.read_text(encoding="utf-8")) if isinstance(a, dict) and a.get("id")}
    except (OSError, ValueError, TypeError):
        return set()


def kinder_apps():
    """Für den Kinder-Launcher freigegebene Programme (Startmenü › Rechtsklick › „Für Kinder freigeben“)."""
    return _zeilen(KINDER_APPS)

DESKTOP_NAMES = {"creative", "kde"}

NAME, ICON, DESKTOP_ID, LETTER, COMMENT, IS_FOLDER, FOLDER_ICONS, FOLDER_COUNT, FOREIGN, KATEGORIE = range(
    Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 11)

# Früher lagen die eigenen Apps im Startmenü gesammelt im Ordner „Gibeon OS Suite“. Seit
# „Emerald Earth“ stehen alle Apps ganz normal alphabetisch im Startmenü (USE_FOLDER = False);
# der Ordner-Code bleibt, falls er einmal wieder gebraucht wird.
USE_FOLDER = False
FOLDER_ID = "creative-apps-ordner"
FOLDER_NAME = "Gibeon OS Suite"
NOT_IN_FOLDER = {"creative-installer.desktop", "creative-browser.desktop"}   # Browser gehört direkt ins Startmenü
SUITE = {
    "creative-art.desktop", "creative-3d.desktop",
    "creative-cut.desktop",
    "creative-magazin.desktop", "creative-player.desktop",
    "creative-writer.desktop", "gibeon-studio.desktop", "gibeon-bildgenerator.desktop",
    "gibeon-musik.desktop", "gibeon-lieder.desktop",
}
# Broadcast, Deck, Shots, Widgets, Pictures, 3D-Ansicht und Taskmanager stehen nicht im Startmenü (NoDisplay):
# der Taskmanager kommt wie bei Windows mit Strg+Umschalt+Esc oder Strg+Alt+Entf;
# Broadcast und Deck leben im Tray, Shots startet mit der Druck-Taste, Widgets per Rechtsklick auf den
# Schreibtisch, Pictures und 3D-Ansicht öffnen sich beim Doppelklick auf ein Bild bzw. eine .glb-Datei.
# Diese Apps stehen nie im Startmenü und nie im Ordner – auch wenn irgendwo noch eine ältere
# Desktop-Datei ohne NoDisplay liegt (z. B. eine lokale Kopie unter ~/.local/share/applications).
# Schnellstart unter der Suche im Startmenü – stehen deshalb nicht in der Liste (die Suche findet sie weiter)
QUICK = {"dateien": ("creative-files.desktop",),
         "terminal": ("org.kde.konsole.desktop", "org.gnome.Ptyxis.desktop", "org.gnome.Console.desktop"),
         "systemsteuerung": ("creative-settings.desktop",),
         "software": ("creative-software.desktop",)}
QUICK_IDS = {d for ids in QUICK.values() for d in ids}
QUICK_STYLES = ("symbole", "kacheln", "chips")
ALWAYS_HIDDEN = {"creative-widgets.desktop", "creative-pictures.desktop", "creative-3dansicht.desktop",
                 "creative-broadcast.desktop", "creative-deck.desktop", "creative-shots.desktop",
                 "creative-chatgpt.desktop", "creative-taskmanager.desktop",
                 # Forum und Fehler melden: runde Knöpfe oben rechts auf dem Schreibtisch statt im Startmenü
                 "gibeon-forum.desktop", "gibeon-fehler-melden.desktop",
                 # tiptoi (Bücher auf den tiptoi-Stift laden) gibt es nur im Kinder-Launcher
                 "gibeon-lesestift.desktop"}
OLD_PREFIX = "Creative "        # alte Namen ohne „Creative“ anzeigen


def is_creative(entry):
    """Gehört in den Ordner „Gibeon OS Suite“."""
    return entry.desktop_id not in NOT_IN_FOLDER and (entry.desktop_id in SUITE or getattr(entry, "suite", False))


def is_steam_game(entry):
    """Von Steam angelegte Spiel-Verknüpfung – Spiele gibt es im Game Hub, nicht im Startmenü."""
    return "steam://rungameid/" in (entry.exec or "")


def application_dirs():
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    dirs = [home] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    # Flatpak-Apps auch dann finden, wenn XDG_DATA_DIRS sie nicht enthält.
    dirs += [str(Path.home() / ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    seen, result = set(), []
    for d in dirs:
        p = Path(d) / "applications"
        if d and str(p) not in seen:
            seen.add(str(p))
            result.append(p)
    return result


def _plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().casefold()


# Startmenü nach Kategorien (Systemsteuerung › Darstellung › Startmenü: „kategorien“ = Standard,
# „alphabet“ = die alte A–Z-Liste, „kacheln“ = Kategorie-Leiste oben, Apps als Kacheln)
def N_(text):
    """Für die Übersetzung markiert (tools/i18n.py); übersetzt wird bei der Anzeige im Startmenü."""
    return text


CATEGORY_ORDER = [N_("Internet"), N_("Kommunikation"), N_("Kreativ und Medien"), N_("KI Tools"), N_("Büro"), N_("Spiele"),
                  N_("Werkzeuge"), N_("Entwicklung"), N_("Support"),
                  N_("Sonstige")]
FREEDESKTOP = [            # erste passende Hauptkategorie gewinnt (Reihenfolge = Vorrang)
    ("Game", "Spiele"),
    ("WebBrowser", "Internet"), ("Email", "Internet"), ("InstantMessaging", "Internet"), ("Chat", "Internet"),
    ("Network", "Internet"),
    ("Office", "Büro"), ("WordProcessor", "Büro"), ("Spreadsheet", "Büro"), ("Presentation", "Büro"),
    ("AudioVideo", "Kreativ und Medien"), ("Audio", "Kreativ und Medien"), ("Video", "Kreativ und Medien"),
    ("Graphics", "Kreativ und Medien"), ("Photography", "Kreativ und Medien"),
    ("Development", "Entwicklung"), ("IDE", "Entwicklung"),
    # keine eigene Gruppe „System“ mehr: Software, Einstellungen & Co. stehen unter „Werkzeuge“
    ("Settings", "Werkzeuge"), ("System", "Werkzeuge"), ("PackageManager", "Werkzeuge"), ("Monitor", "Werkzeuge"),
    ("Utility", "Werkzeuge"), ("Accessories", "Werkzeuge"), ("Education", "Büro"), ("Science", "Werkzeuge"),
]
CATEGORY_OVERRIDE = {      # eigene Apps, wo die Freedesktop-Kategorie nicht passt
    "creative-notes.desktop": "Büro",
    "creative-deck.desktop": "Kreativ und Medien",
    "creative-shots.desktop": "Kreativ und Medien",
    "creative-files.desktop": "Werkzeuge",
    # Hilfe und Rückmeldung
    "gibeon-fehler-melden.desktop": "Support",
    "gibeon-forum.desktop": "Support",
    # Kommunikation
    "creative-whatsapp.desktop": "Kommunikation",
    "discord.desktop": "Kommunikation",
    "creative-mail.desktop": "Kommunikation",
    # Game Launcher und Steam stehen bei den Spielen (eigene Gruppe „Gamelauncher“ entfällt)
    "creative-gamelauncher.desktop": "Spiele",
    "ps5-remote.desktop": "Spiele",             # PS5 Remote (Fork von chiaki-ng)
    "gibeon-vm.desktop": "Werkzeuge",           # Gibeon VM (virtuelle PCs)
    # KI-Werkzeuge in einer eigenen Gruppe
    "creative-3d.desktop": "KI Tools",
    "gibeon-bildgenerator.desktop": "KI Tools",
    "creative-ki.desktop": "KI Tools",
    "gibeon-musik.desktop": "KI Tools",
    "gibeon-lieder.desktop": "KI Tools",
    "steam.desktop": "Spiele",
    "com.valvesoftware.Steam.desktop": "Spiele",
}
STYLES = ("kategorien", "alphabet", "kacheln")


# Programme von Gibeon OS selbst – alles andere bekommt im Startmenü einen dezenten Stern (★, 10 % Deckkraft).
# Eigen ist, was mit dem System ausgeliefert wird: die eigenen Apps (Präfix) und fest mitgelieferte
# Programme wie Steam, Terminal und Discord.
OWN_PREFIXES = ("creative-", "gibeon-", "orbit-", "m3u8-grabber")
OWN_IDS = {"discord.desktop", "creative.desktop",
           "steam.desktop", "com.valvesoftware.Steam.desktop",          # Steam kommt mit Gibeon OS
           "org.kde.konsole.desktop",                                   # Terminal
           "ps5-remote.desktop"}                                        # PS5 Remote (eigener Fork)
def _user_app_dir():
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return os.path.join(home, "applications")


def _from_system(entry):
    """Mit dem System ausgeliefert? Selbst angelegte Verknüpfungen unter ~/.local/share/applications
    (z. B. ein Lösungsbuch) gehören nicht zu Gibeon OS – außer es ist nur eine lokale Kopie einer
    System-App (dann liegt eine gleichnamige Datei auch im System)."""
    user = _user_app_dir()
    path = entry.path or ""
    if not path.startswith(user + os.sep):
        return True
    return any((d / entry.desktop_id).exists() for d in application_dirs() if str(d) != user)


def is_foreign(entry):
    """Nicht von Gibeon OS (Flatpaks, Android-Apps, selbst angelegte Verknüpfungen …) – Stern im Startmenü."""
    if getattr(entry, "members", None) is not None:
        return False
    did = entry.desktop_id
    if did in OWN_IDS:
        return False
    return not (did.startswith(OWN_PREFIXES) and _from_system(entry))


def is_android(entry):
    """Verknüpfungen, die Waydroid früher angelegt hat – Android ist entfernt, sie starten nichts mehr."""
    did = entry.desktop_id.lower()
    return (did.startswith("waydroid") or "X-WayDroid-App" in (entry.categories or ())
            or (entry.exec or "").strip().lower().startswith(("waydroid", "/usr/bin/waydroid")))


def program_missing(exec_line):
    """Zeigt die Verknüpfung auf ein Programm, das es nicht mehr gibt (fester Pfad, deinstalliert)?
    Programme ohne Pfad werden nicht geprüft – die findet erst die Sitzung über ihren PATH."""
    import shlex
    try:
        args = shlex.split(exec_line or "")
    except ValueError:
        return False
    while args and (args[0] == "env" or ("=" in args[0] and not args[0].startswith("/"))):
        args = args[1:]
    return bool(args) and args[0].startswith("/") and not os.path.exists(args[0])


def category_of(entry):
    if entry.desktop_id in CATEGORY_OVERRIDE:
        return CATEGORY_OVERRIDE[entry.desktop_id]
    cats = set(entry.categories or ())
    for key, group in FREEDESKTOP:
        if key in cats:
            return group
    return "Sonstige"


def start_menu_quick():
    """Aussehen des Schnellstarts (Systemsteuerung › Darstellung › Startmenü)."""
    q = config.load().get("startMenuQuick", "symbole")
    return q if q in QUICK_STYLES else "symbole"


def start_menu_style():
    style = config.load().get("startMenuStyle", "kategorien")
    return style if style in STYLES else "kategorien"


def _letter(name):
    plain = _plain(name).strip()
    return plain[0].upper() if plain and plain[0].isalpha() else "#"


class AppEntry:
    __slots__ = ("desktop_id", "path", "name", "icon", "comment", "keywords", "exec", "terminal", "search", "hidden",
                 "members", "suite", "categories")

    def __init__(self, desktop_id, path, name, icon, comment, keywords, exec_line, terminal):
        self.desktop_id = desktop_id
        self.path = path
        self.suite = name.startswith(OLD_PREFIX) and len(name) > len(OLD_PREFIX)
        if self.suite:
            name = name[len(OLD_PREFIX):]
        self.name = name
        self.icon = icon
        self.comment = comment
        self.keywords = keywords
        self.exec = exec_line
        self.terminal = terminal
        self.hidden = False   # im Startmenü ausgeblendet, aber startbar (z. B. Taskleiste)
        self.members = None   # nur beim Ordner „Gibeon OS Suite“: die Apps darin
        self.categories = []  # Freedesktop-Kategorien aus der .desktop-Datei
        self.search = _plain(" ".join([name, comment, keywords, desktop_id]))


def _localized(section, key, langs):
    for lang in langs:
        value = section.get(f"{key}[{lang}]")
        if value:
            return value
    return section.get(key, "")


def parse_desktop_file(path, desktop_id, langs):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    try:
        parser.read(path, encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return None
    if "Desktop Entry" not in parser:
        return None
    s = parser["Desktop Entry"]
    if s.get("Type") != "Application":
        return None
    if s.get("Hidden", "").lower() == "true":
        return None
    no_display = s.get("NoDisplay", "").lower() == "true"
    only = {x.lower() for x in s.get("OnlyShowIn", "").split(";") if x}
    if only and not (only & DESKTOP_NAMES):
        return None
    not_in = {x.lower() for x in s.get("NotShowIn", "").split(";") if x}
    if not_in & DESKTOP_NAMES:
        return None
    try_exec = s.get("TryExec")
    if try_exec and shutil.which(try_exec) is None and not os.path.exists(try_exec):
        return None
    name = _localized(s, "Name", langs)
    if not name or not s.get("Exec"):
        return None
    entry = AppEntry(
        desktop_id,
        str(path),
        name,
        s.get("Icon", ""),
        _localized(s, "Comment", langs) or _localized(s, "GenericName", langs),
        _localized(s, "Keywords", langs).replace(";", " "),
        s.get("Exec", ""),
        s.get("Terminal", "").lower() == "true",
    )
    entry.categories = [c for c in s.get("Categories", "").split(";") if c]
    # Überreste deinstallierter Programme (Android-Apps wie Kontakte oder Messages, gelöschte
    # AppImages) gelten als nicht installiert – auch nicht unter „Ausgeblendete Apps“ oder in der
    # Systemsteuerung › Apps
    if is_android(entry) or program_missing(entry.exec):
        return None
    entry.hidden = no_display or desktop_id in ALWAYS_HIDDEN
    return entry


START_PINS_MAX = 18      # Startmenü › Angeheftet: drei Reihen à sechs
RECENT_MAX = 6           # Startmenü › Zuletzt geöffnet


class AppModel(QAbstractListModel):
    filterTextChanged = Signal()
    pinnedChanged = Signal()
    startChanged = Signal()

    def __init__(self, pinned_config, parent=None):
        super().__init__(parent)
        self._pinned_config = pinned_config
        self._all = []
        self._shown = []
        self._filter = ""
        self._folder = ""
        self._style = start_menu_style()
        self._quick = start_menu_quick()
        self._category = ""          # Kachel-Ansicht: gewählte Kategorie ("" = alle)
        self._categories = []
        self._layout = startlayout.leer()   # eigene Ordnung aus dem Startmenü-Editor
        self._folder_kat = {}               # Ordner-ID → Kategorie (für die Überschriften)
        self._kat_liste = list(CATEGORY_ORDER)
        self._pinned = []
        cfg = config.load()
        # None = Grundausstattung; sonst die eigene Liste (Desktop-IDs in Reihenfolge)
        self._user_pins = list(cfg.get("taskbarApps", [])) if cfg.get("taskbarAppsSet") else None
        locale = QLocale().name()  # z. B. de_DE
        self._langs = [locale, locale.split("_")[0]]

        self._reload_timer = QTimer(self)
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(800)
        self._reload_timer.timeout.connect(self.reload)
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(lambda _p: self._reload_timer.start())
        self.reload()
        if cfg.get("taskbarSortByUse", True):
            self.sort_pins_by_use()

    # ---- Laden --------------------------------------------------------------
    @Slot()
    def reload(self):
        found = {}
        dirs = application_dirs()
        for base in dirs:
            if not base.is_dir():
                continue
            if str(base) not in self._watcher.directories():
                self._watcher.addPath(str(base))
            for path in base.rglob("*.desktop"):
                desktop_id = str(path.relative_to(base)).replace(os.sep, "-")
                if desktop_id in found:  # frühere Verzeichnisse haben Vorrang
                    continue
                found[desktop_id] = parse_desktop_file(path, desktop_id, self._langs)
        entries = [e for e in found.values() if e is not None]
        entries.sort(key=lambda e: (_letter(e.name) == "#", _plain(e.name)))
        kinder = kindershop_ids()     # Apps aus dem Kinder-App-Shop: nur im Kinder-Launcher
        self._all = [e for e in entries if not e.hidden and not is_steam_game(e) and e.desktop_id not in kinder]
        self._by_id = {e.desktop_id: e for e in entries}
        self._by_lower = {e.desktop_id.lower(): e for e in entries}
        self._apply_filter()
        self._update_pinned()
        self.startChanged.emit()

    def _pin_meta(self, desktop_id):
        """Symbol und Fensternamen aus der Grundausstattung (z. B. für Web-Apps wie Claude)."""
        for item in self._pinned_config:
            if desktop_id in item.get("candidates", []):
                return item
        return {}

    def _update_pinned(self):
        pinned = []
        if self._user_pins is not None:
            for desktop_id in self._user_pins:
                entry = self._by_id.get(desktop_id)
                if entry:
                    item = self._pin_meta(desktop_id)
                    pinned.append({"desktopId": entry.desktop_id, "name": entry.name, "icon": item.get("icon", ""),
                                   "match": [m.lower() for m in item.get("match", [])]})
        else:
            for item in self._pinned_config:
                for candidate in item.get("candidates", []):
                    entry = self._by_id.get(candidate)
                    if entry:
                        pinned.append({"desktopId": entry.desktop_id, "name": entry.name, "icon": item.get("icon", ""),
                                       "match": [m.lower() for m in item.get("match", [])]})
                        break
        if pinned != self._pinned:
            self._pinned = pinned
            self.pinnedChanged.emit()

    def _cat(self, e):
        """Kategorie einer App oder eines Ordners – mit der eigenen Ordnung aus dem Startmenü-Editor."""
        if e.members is not None and e.desktop_id in self._folder_kat:
            return self._folder_kat[e.desktop_id]
        return startlayout.kategorie(self._layout, e.desktop_id, category_of(e), self._kat_liste)

    def _apply_filter(self):
        self.beginResetModel()
        cfg = config.load()
        self._layout = startlayout.lade(cfg.get("startMenuLayout"))
        self._kat_liste = startlayout.kategorien(self._layout, CATEGORY_ORDER)
        self._folder_kat = {}
        hidden = set(e for e in cfg['hiddenStartApps'] if isinstance(e, str))
        visible = [e for e in self._all if e.desktop_id not in hidden]
        terms = _plain(self._filter).split()
        if terms:
            hits = [e for e in visible if all(t in e.search for t in terms)]
            # Treffer am Namensanfang zuerst
            hits.sort(key=lambda e: (not _plain(e.name).startswith(terms[0]), _plain(e.name)))
            self._shown = hits
        else:
            visible = [e for e in visible if e.desktop_id not in QUICK_IDS]
            # eigene Ordner (Startmenü-Editor): ihre Apps stehen nur im Ordner
            ordner, im_ordner = [], set()
            by_id = {e.desktop_id: e for e in visible}
            for o in self._layout["ordner"]:
                members = sorted((by_id[d] for d in o["apps"] if d in by_id), key=lambda e: _plain(e.name))
                if not members:
                    continue
                f = AppEntry(o["id"], "", o["name"], members[0].icon, f"{len(members)} Apps", "", "", False)
                f.members = members
                self._folder_kat[o["id"]] = o["kategorie"] if o["kategorie"] in self._kat_liste else startlayout.SONSTIGE
                ordner.append(f)
                im_ordner.update(m.desktop_id for m in members)
            offen = next((f for f in ordner if f.desktop_id == self._folder), None)
            visible = [e for e in visible if e.desktop_id not in im_ordner] + ordner
            present = {self._cat(e) for e in visible}
            self._categories = [c for c in self._kat_liste if c in present]
            if self._category and self._category not in present:
                self._category = ""
            if offen is not None:
                self._shown = list(offen.members)
            elif self._style in ("kategorien", "kacheln"):
                order = {c: i for i, c in enumerate(self._kat_liste)}
                pool = visible if not (self._style == "kacheln" and self._category) else \
                    [e for e in visible if self._cat(e) == self._category]
                def platz(e):
                    k = self._cat(e)
                    r = startlayout.rang(self._layout, k, e.desktop_id)
                    # von Hand sortierte Einträge zuerst (in ihrer Reihenfolge), neue Apps dahinter
                    return (order.get(k, len(order)), r if r is not None else 1_000_000,
                            e.members is None, _plain(e.name))
                self._shown = sorted(pool, key=platz)
            elif not USE_FOLDER:
                self._shown = sorted(visible, key=lambda e: (_letter(e.name) == "#", _plain(e.name)))
            elif self._folder == FOLDER_ID:
                self._shown = [e for e in visible if is_creative(e)]
            else:
                creative = [e for e in visible if is_creative(e)]
                if len(creative) >= 2:
                    folder = AppEntry(FOLDER_ID, "", FOLDER_NAME, creative[0].icon,
                                      f"{len(creative)} Apps", "", "", False)
                    folder.members = creative
                    rest = [e for e in visible if not is_creative(e)] + [folder]
                    rest.sort(key=lambda e: (_letter(e.name) == "#", _plain(e.name)))
                    self._shown = rest
                else:
                    self._shown = visible
        self.endResetModel()

    # ---- Model --------------------------------------------------------------
    # ---- Taskleiste: nach Nutzung sortieren -----------------------------------------
    HALBWERTSZEIT = 14 * 24 * 3600     # alte Gewohnheiten zählen nach zwei Wochen nur noch halb

    @staticmethod
    def usage_score(usage, desktop_id, now=None):
        punkte, zeit = (usage.get(desktop_id) or (0.0, 0.0))[:2]
        alter = max(0.0, (now or time.time()) - zeit)
        return punkte * 0.5 ** (alter / AppModel.HALBWERTSZEIT)

    @Slot(str)
    def noteUse(self, desktop_id):
        """Eine App wurde gestartet oder in der Taskleiste angeklickt."""
        if not desktop_id:
            return
        now = time.time()
        usage = dict(config.load().get("appUsage") or {})
        usage[desktop_id] = [round(self.usage_score(usage, desktop_id, now) + 1, 3), round(now)]
        if len(usage) > 300:     # nicht endlos wachsen lassen: die schwächsten Einträge weg
            usage = dict(sorted(usage.items(), key=lambda kv: -self.usage_score(usage, kv[0], now))[:200])
        config.set_value("appUsage", usage)

    def sort_pins_by_use(self):
        """Angeheftete Apps nach Nutzung ordnen (meistgenutzt vorne). Gleich oft genutzte behalten
        ihre bisherige Reihenfolge – nie benutzte bleiben also, wo sie sind (hinten)."""
        ids = [p["desktopId"] for p in self._pinned]
        if len(ids) < 2:
            return
        usage = config.load().get("appUsage") or {}
        now = time.time()
        order = sorted(ids, key=lambda i: -round(self.usage_score(usage, i, now), 2))
        if order != ids:
            self._set_user_pins(order)

    # ---- Taskleiste: anheften / lösen --------------------------------------------
    def _set_user_pins(self, ids):
        self._user_pins = list(ids)
        config.set_value("taskbarApps", self._user_pins)
        config.set_value("taskbarAppsSet", True)
        self._update_pinned()

    @Slot(str, result=bool)
    def isAutostart(self, desktop_id):
        """Startet diese App beim Anmelden (~/.config/autostart)?"""
        from . import autostart
        return autostart.is_enabled(desktop_id)

    @Slot(str, bool)
    def setAutostart(self, desktop_id, on):
        from . import autostart
        entry = self._by_id.get(desktop_id)
        try:
            if on and entry is not None:
                autostart.enable(desktop_id, entry.path)
            elif not on:
                autostart.disable(desktop_id)
        except OSError as e:
            print(f"creative-shell: Autostart {desktop_id}: {e}")

    @Slot(str, result=bool)
    def isPinned(self, desktop_id):
        return any(p["desktopId"] == desktop_id for p in self._pinned)

    @Slot(str)
    def pin(self, desktop_id):
        ids = [p["desktopId"] for p in self._pinned]
        if desktop_id in self._by_id and desktop_id not in ids:
            self._set_user_pins(ids + [desktop_id])

    @Slot(str)
    def unpin(self, desktop_id):
        ids = [p["desktopId"] for p in self._pinned]
        if desktop_id in ids:
            self._set_user_pins([i for i in ids if i != desktop_id])

    @Slot(str, int)
    def movePin(self, desktop_id, index):
        ids = [p["desktopId"] for p in self._pinned]
        if desktop_id not in ids:
            return
        ids.remove(desktop_id)
        ids.insert(max(0, min(index, len(ids))), desktop_id)
        self._set_user_pins(ids)

    @Slot(str)
    def hideFromStartMenu(self, desktop_id):
        if desktop_id in self._by_id:
            hidden = config.load()["hiddenStartApps"]
            if desktop_id not in hidden:
                config.set_value("hiddenStartApps", [*hidden, desktop_id])
                self._apply_filter()

    def hidden_apps(self):
        """Ausgeblendete Apps (nur solche, die es noch gibt) – für Systemsteuerung › Darstellung.
        Deinstallierte fliegen dabei auch aus der gespeicherten Liste."""
        rows = []
        stored = config.load()["hiddenStartApps"]
        keep = []
        for desktop_id in stored:
            entry = self._by_id.get(desktop_id) if isinstance(desktop_id, str) else None
            if entry:
                keep.append(desktop_id)
                rows.append({"desktopId": desktop_id, "name": entry.name, "icon": entry.icon})
        if self._by_id and keep != list(stored):
            config.set_value("hiddenStartApps", keep)
        rows.sort(key=lambda r: _plain(r["name"]))
        return rows

    @Slot(str)
    def showInStartMenu(self, desktop_id):
        hidden = config.load()["hiddenStartApps"]
        if desktop_id in hidden:
            config.set_value("hiddenStartApps", [h for h in hidden if h != desktop_id])
            self._apply_filter()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._shown)

    def roleNames(self):
        return {
            NAME: QByteArray(b"name"),
            ICON: QByteArray(b"icon"),
            DESKTOP_ID: QByteArray(b"desktopId"),
            LETTER: QByteArray(b"letter"),
            COMMENT: QByteArray(b"comment"),
            IS_FOLDER: QByteArray(b"isFolder"),
            FOLDER_ICONS: QByteArray(b"folderIcons"),
            FOLDER_COUNT: QByteArray(b"folderCount"),
            FOREIGN: QByteArray(b"foreign"),
            KATEGORIE: QByteArray(b"kategorie"),
        }

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._shown):
            return None
        e = self._shown[index.row()]
        if role in (NAME, Qt.ItemDataRole.DisplayRole):
            return e.name
        if role == ICON:
            return e.icon
        if role == DESKTOP_ID:
            return e.desktop_id
        if role == LETTER:
            # Bei der Suche keine Überschriften; je nach Stil Kategorie oder Anfangsbuchstabe
            if self._filter.strip() or self._folder or self._style == "kacheln":
                return ""
            return self._cat(e) if self._style == "kategorien" else _letter(e.name)
        if role == COMMENT:
            return e.comment
        if role == IS_FOLDER:
            return e.members is not None
        if role == FOLDER_ICONS:
            return [m.icon for m in (e.members or [])[:4]]
        if role == FOLDER_COUNT:
            return len(e.members or [])
        if role == FOREIGN:
            return is_foreign(e)
        if role == KATEGORIE:
            return self._cat(e)
        return None

    @Slot(result=bool)
    def kannSortieren(self):
        """Einträge lassen sich nur in der Kategorien-Ansicht (Liste oder Kacheln) ohne Suche verschieben."""
        return self._style in ("kategorien", "kacheln") and not self._filter.strip() and not self._folder

    @Slot(str, str, bool, result=bool)
    def einreihen(self, desktop_id, ziel_id, dahinter):
        """Eintrag gedrückt halten und ziehen: innerhalb seiner Kategorie vor/hinter ziel_id stellen."""
        if not self.kannSortieren():
            return False
        by = {e.desktop_id: e for e in self._shown}
        if desktop_id not in by or ziel_id not in by:
            return False
        kat = self._cat(by[desktop_id])
        if self._cat(by[ziel_id]) != kat:
            return False
        ids = [e.desktop_id for e in self._shown if self._cat(e) == kat]
        return self._editor_aendern(lambda lay: startlayout.einreihen(
            lay, kat, ids, desktop_id, ziel_id, dahinter)) == ""

    # ---- Startmenü-Startseite: Angeheftet und Zuletzt geöffnet ---------------------
    def _entry_dict(self, entry):
        return {"desktopId": entry.desktop_id, "name": entry.name, "icon": entry.icon}

    def start_pin_ids(self):
        cfg = config.load()
        if cfg.get("startPinsSet"):
            ids = [d for d in cfg.get("startPins", []) if isinstance(d, str)]
        else:   # Grundausstattung: Schnellstart, dann die Apps der Taskleiste
            ids = [self.quickId(k) for k in QUICK] + [p["desktopId"] for p in self._pinned]
        out = []
        for d in ids:
            if d and d in self._by_id and d not in out:
                out.append(d)
        return out[:START_PINS_MAX]

    def _get_start_pins(self):
        return [self._entry_dict(self._by_id[d]) for d in self.start_pin_ids()]

    def _get_recent(self):
        """Zuletzt gestartete Apps (neueste zuerst) mit Zeitpunkt für „vor 5 Min.“."""
        usage = config.load().get("appUsage") or {}
        hidden = set(config.load().get("hiddenStartApps") or [])
        rows = []
        for d, val in usage.items():
            entry = self._by_id.get(d)
            if entry is None or entry.hidden or d in hidden or not isinstance(val, list) or len(val) < 2:
                continue
            rows.append((val[1], entry))
        rows.sort(key=lambda r: -r[0])
        return [dict(self._entry_dict(e), when=int(t)) for t, e in rows[:RECENT_MAX]]

    startPins = Property("QVariantList", _get_start_pins, notify=startChanged)
    recent = Property("QVariantList", _get_recent, notify=startChanged)

    @Slot(str, result=bool)
    def isStartPinned(self, desktop_id):
        return desktop_id in self.start_pin_ids()

    def _set_start_pins(self, ids):
        config.set_value("startPins", list(ids))
        config.set_value("startPinsSet", True)
        self.startChanged.emit()

    @Slot(str)
    def pinStart(self, desktop_id):
        ids = self.start_pin_ids()
        if desktop_id in self._by_id and desktop_id not in ids:
            self._set_start_pins((ids + [desktop_id])[-START_PINS_MAX:])

    @Slot(str)
    def unpinStart(self, desktop_id):
        ids = self.start_pin_ids()
        if desktop_id in ids:
            ids.remove(desktop_id)
            self._set_start_pins(ids)

    @Slot(str, int)
    def moveStartPin(self, desktop_id, index):
        ids = self.start_pin_ids()
        if desktop_id in ids:
            ids.remove(desktop_id)
            ids.insert(max(0, min(index, len(ids))), desktop_id)
            self._set_start_pins(ids)

    # ---- Startmenü-Stil und Kategorien --------------------------------------------
    styleChanged = Signal()

    @Slot()
    def refreshStyle(self):
        """Beim Öffnen des Startmenüs: Stil aus der Systemsteuerung übernehmen."""
        self.startChanged.emit()      # Angeheftet / Zuletzt geöffnet neu lesen
        quick = start_menu_quick()
        if quick != self._quick:
            self._quick = quick
            self.styleChanged.emit()
        style = start_menu_style()
        if style != self._style:
            self._style = style
            self._category = ""
            self._apply_filter()
            self.styleChanged.emit()

    @Slot(str)
    def setCategory(self, category):
        if category != self._category:
            self._category = category
            self._apply_filter()
            self.styleChanged.emit()

    style = Property(str, lambda self: self._style, notify=styleChanged)
    quickStyle = Property(str, lambda self: self._quick, notify=styleChanged)
    category = Property(str, lambda self: self._category, notify=styleChanged)
    categories = Property("QVariantList", lambda self: list(self._categories), notify=styleChanged)

    # ---- Startmenü-Editor (Strg + Rechtsklick im Startmenü) ------------------------------
    layoutChanged = Signal()

    def _editor_apps(self):
        hidden = set(e for e in config.load()["hiddenStartApps"] if isinstance(e, str))
        return [e for e in self._all if e.desktop_id not in hidden and e.desktop_id not in QUICK_IDS]

    @Slot(result="QVariantList")
    def editorDaten(self):
        """Alle Kategorien mit ihren Ordnern und Apps – so, wie das Startmenü sie zeigt."""
        lay = startlayout.lade(config.load().get("startMenuLayout"))
        liste = startlayout.kategorien(lay, CATEGORY_ORDER)
        apps = self._editor_apps()
        kats = {k: {"name": k, "standard": k in CATEGORY_ORDER, "fest": k == startlayout.SONSTIGE,
                    "ordner": [], "apps": []} for k in liste}
        ids = {e.desktop_id: e for e in apps}
        for o in lay["ordner"]:
            k = o["kategorie"] if o["kategorie"] in kats else startlayout.SONSTIGE
            kats[k]["ordner"].append({"id": o["id"], "name": o["name"], "apps": [
                self._entry_dict(ids[d]) for d in sorted((d for d in o["apps"] if d in ids),
                                                         key=lambda d: _plain(ids[d].name))]})
        for e in sorted(apps, key=lambda e: _plain(e.name)):
            if startlayout.ordner_von(lay, e.desktop_id):
                continue
            kats[startlayout.kategorie(lay, e.desktop_id, category_of(e), liste)]["apps"].append(self._entry_dict(e))
        return [kats[k] for k in liste]

    def _editor_aendern(self, fn):
        """Änderung ausführen und speichern. Rückgabe: Fehlermeldung oder ""."""
        lay = startlayout.lade(config.load().get("startMenuLayout"))
        try:
            ergebnis = fn(lay)
        except ValueError as fehler:
            return tr(str(fehler))
        config.set_value("startMenuLayout", lay)
        self._apply_filter()
        self.styleChanged.emit()
        self.folderChanged.emit()
        self.layoutChanged.emit()
        return ergebnis if isinstance(ergebnis, str) and ergebnis.startswith("ordner-") else ""

    def _effektiv(self, lay):
        liste = startlayout.kategorien(lay, CATEGORY_ORDER)
        return {e.desktop_id: startlayout.kategorie(lay, e.desktop_id, category_of(e), liste) for e in self._all}

    @Slot(str, result=str)
    def editorKategorieNeu(self, name):
        return self._editor_aendern(lambda lay: startlayout.neue_kategorie(lay, CATEGORY_ORDER, name) and None)

    @Slot(str, str, result=str)
    def editorKategorieUmbenennen(self, alt, neu):
        return self._editor_aendern(lambda lay: startlayout.kategorie_umbenennen(
            lay, CATEGORY_ORDER, alt, neu, self._effektiv(lay)) and None)

    @Slot(str, result=str)
    def editorKategorieLoeschen(self, name):
        return self._editor_aendern(lambda lay: startlayout.kategorie_loeschen(
            lay, CATEGORY_ORDER, name, self._effektiv(lay)))

    @Slot(str, int)
    def editorKategorieVerschieben(self, name, schritt):
        self._editor_aendern(lambda lay: startlayout.kategorie_verschieben(lay, CATEGORY_ORDER, name, schritt))

    @Slot(str, str, str, result=str)
    def editorAppVerschieben(self, desktop_id, kategorie, ordner_id):
        return self._editor_aendern(lambda lay: startlayout.app_verschieben(
            lay, CATEGORY_ORDER, desktop_id, kategorie, ordner_id))

    @Slot(str, str, result=str)
    def editorOrdnerNeu(self, kategorie, name):
        """Rückgabe: die ID des neuen Ordners (beginnt mit „ordner-“) oder eine Fehlermeldung."""
        return self._editor_aendern(lambda lay: startlayout.neuer_ordner(
            lay, CATEGORY_ORDER, kategorie, name or tr("Neuer Ordner")))

    @Slot(str, str, result=str)
    def editorOrdnerUmbenennen(self, ordner_id, name):
        return self._editor_aendern(lambda lay: startlayout.ordner_umbenennen(lay, ordner_id, name))

    @Slot(str, str, result=str)
    def editorOrdnerVerschieben(self, ordner_id, kategorie):
        return self._editor_aendern(lambda lay: startlayout.ordner_verschieben(
            lay, CATEGORY_ORDER, ordner_id, kategorie))

    @Slot(str)
    def editorOrdnerLoeschen(self, ordner_id):
        self._editor_aendern(lambda lay: startlayout.ordner_loeschen(lay, ordner_id))

    @Slot()
    def editorZuruecksetzen(self):
        """Alles wieder wie ausgeliefert: automatische Kategorien, keine eigenen Ordner."""
        config.set_value("startMenuLayout", {})
        self._set_folder("")
        self._apply_filter()
        self.styleChanged.emit()
        self.layoutChanged.emit()

    # ---- Für QML ------------------------------------------------------------
    def _get_filter(self):
        return self._filter

    def _set_filter(self, text):
        if text != self._filter:
            self._filter = text
            self._apply_filter()
            self.filterTextChanged.emit()

    filterText = Property(str, _get_filter, _set_filter, notify=filterTextChanged)

    folderChanged = Signal()

    def _get_folder(self):
        return self._folder

    def _set_folder(self, name):
        if name != self._folder:
            self._folder = name
            self._apply_filter()
            self.folderChanged.emit()

    folder = Property(str, _get_folder, _set_folder, notify=folderChanged)
    def _get_folder_name(self):
        if not self._folder:
            return ""
        if self._folder == FOLDER_ID:
            return FOLDER_NAME
        o = startlayout.ordner(self._layout, self._folder)
        return o["name"] if o else ""

    folderName = Property(str, _get_folder_name, notify=folderChanged)

    @Slot()
    def closeFolder(self):
        self._set_folder("")

    def _get_pinned(self):
        return self._pinned

    pinned = Property("QVariantList", _get_pinned, notify=pinnedChanged)

    def lookup(self, desktop_id):
        """Name und Symbol zu einer .desktop-Datei (Groß/Klein egal) oder None."""
        entry = self._by_id.get(desktop_id) or self._by_lower.get(desktop_id.lower())
        if entry is None:
            return None
        return {"desktopId": entry.desktop_id, "name": entry.name, "icon": entry.icon}

    @Slot(int, result=bool)
    def launchAt(self, row):
        """Startet die App – oder öffnet den Ordner „Gibeon OS Suite“ (Rückgabe False: Menü bleibt offen)."""
        if 0 <= row < len(self._shown):
            entry = self._shown[row]
            if entry.members is not None:
                self._set_folder(entry.desktop_id)
                return False
            self._launch(entry)
        return True

    # ---- Kinder-Launcher: Programme freigeben -------------------------------------------------
    @Slot(result=bool)
    def hasKids(self):
        """Gibt es Kinderkonten? Nur dann zeigt das Rechtsklick-Menü „Für Kinder freigeben“."""
        return bool(_zeilen(KINDER_KONTEN)) and not os.environ.get("GIBEON_KINDERKONTO")

    @Slot(str, result=bool)
    def isKidApp(self, desktop_id):
        return desktop_id in kinder_apps()

    @Slot(str, bool)
    def setKidApp(self, desktop_id, on):
        """Freigeben/Sperren über den Konten-Helfer (Administrator-Passwort)."""
        from PySide6.QtCore import QProcess
        QProcess.startDetached("pkexec", [USERS_HELPER, "kind-app", desktop_id, "1" if on else "0"])

    @Slot(str, result=str)
    def quickId(self, key):
        """Die .desktop-Datei hinter einem Schnellstart-Knopf (für Rechtsklick: Taskleiste, Ablage …)."""
        return next((d for d in QUICK.get(key, ()) if d in self._by_id), "")

    @Slot(str)
    def launchQuick(self, key):
        """Schnellstart unter der Suche: Dateien, Terminal, Systemsteuerung, Software."""
        for desktop_id in QUICK.get(key, ()):
            entry = self._by_id.get(desktop_id)
            if entry:
                self._launch(entry)
                return

    @Slot(str)
    def launch(self, desktop_id):
        entry = self._by_id.get(desktop_id)
        if entry:
            self._launch(entry)

    def _launch(self, entry):
        self.noteUse(entry.desktop_id)
        # gio kennt alle Feinheiten der .desktop-Spezifikation (Feldcodes, Terminal …)
        if spawn_detached(["gio", "launch", entry.path]):
            return
        args = [a for a in shlex.split(entry.exec) if not (len(a) == 2 and a.startswith("%"))]
        if entry.terminal:
            args = ["x-terminal-emulator", "-e"] + args
        spawn_detached(args)
