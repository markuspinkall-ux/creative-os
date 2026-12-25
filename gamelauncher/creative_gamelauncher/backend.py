"""Daten und Aktionen des Game Launchers für die Oberfläche."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal, Slot

from creative_shell.mainthread import post

from . import breitbild, kindershop, steam
from .pad import Pads

CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "creative-gamelauncher"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os" / "gamelauncher.json"
# Im Kinder-Launcher ausgeblendete Steam-Spiele eines Kinderkontos (eine appid pro Zeile) –
# schreibt nur creative-users-helper (Administrator-Passwort), das Kind kann sie nur lesen.
KINDER_SPIELE = Path(os.environ.get("GIBEON_KINDER_SPIELE", "/var/lib/creative-os/kinder-spiele-aus"))
# Bildschirmzeit (gibeon-kinderzeit, nur root schreibt): Tageslimit und heute genutzte Minuten
KINDER_ZEIT = Path(os.environ.get("GIBEON_KINDERZEIT_DIR", "/var/lib/creative-os/kinder-zeit"))
# Was beim Ende der Bildschirmzeit weiterlaufen darf (Sitzung, Ton, Launcher selbst)
SITZUNG_BLEIBT = ("kwin", "plasma", "dbus", "pipewire", "wireplumber", "systemd", "xdg-", "at-spi", "kded", "kglobalaccel",
                  "polkit", "gvfs", "ksmserver", "kactivitymanage", "baloo", "Xwayland", "startplasma", "sddm",
                  "ssh-agent", "gpg-agent", "bash", "sh", "pulseaudio", "obexd", "kwalletd")
SITZUNG_BLEIBT_BEFEHL = ("creative_gamelauncher", "creative-gamelauncher", "creative-shell", "creative_shell",
                         "/usr/libexec/gibeon-", "/usr/libexec/creative-")
MBLOCK_URL = "https://ide.mblock.cc/"
IMMER_FUER_KINDER = ["gibeon-lesestift.desktop"]


def bereich(kategorien):
    """Freedesktop-Kategorien → Bereich im Kinder-Launcher (Spiele, Lernen, Malen, Musik)."""
    k = set(kategorien or ())
    if k & {"Game"}:
        return "spiele"
    if k & {"Audio", "Music", "AudioVideo"}:
        return "musik"
    if k & {"Graphics", "2DGraphics", "RasterGraphics", "VectorGraphics", "Art"}:
        return "malen"
    if k & {"Education", "Science", "Math", "Languages", "Geography", "Development"}:
        return "lernen"
    return ""


def bereich_der_datei(pfad):
    try:
        for zeile in Path(pfad).read_text(encoding="utf-8", errors="replace").splitlines():
            if zeile.startswith("Categories="):
                return bereich(c for c in zeile[11:].split(";") if c)
    except OSError:
        pass
    return ""


def shop_mit_bereich():
    """Im Kinder-Shop installierte Apps mit Bereich (aus der .desktop-Datei von Flatpak)."""
    basis = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "flatpak/exports/share/applications"
    return [dict(a, bereich=bereich_der_datei(basis / (a["id"] + ".desktop"))) for a in kindershop.installiert()]     # Webversion von mBlock (Makeblock) – Kachel im Kinder-Launcher


def load_config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(**changes):
    data = {**load_config(), **changes}
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(CONFIG)


def size_text(n):
    if n <= 0:
        return ""
    gb = n / 1e9
    return (f"{gb:.1f} GB" if gb >= 1 else f"{n / 1e6:.0f} MB").replace(".", ",")


def play_text(minutes):
    if minutes <= 0:
        return ""
    if minutes < 60:
        return f"{minutes} Min. gespielt"
    hours = minutes / 60
    return (f"{hours:.1f}".replace(".", ",").replace(",0", "") if hours < 10 else str(round(hours))) + tr(" Std. gespielt")


def last_text(stamp):
    if stamp <= 0:
        return ""
    days = (time.time() - stamp) / 86400
    if days < 1 and time.localtime(stamp).tm_yday == time.localtime().tm_yday:
        return "heute"
    if days < 2:
        return "gestern"
    if days < 14:
        return f"vor {int(days)} Tagen"
    return time.strftime("%d.%m.%Y", time.localtime(stamp))


def wallpaper_url():
    """Hintergrund des Kontos (wie auf dem Desktop) – für die anderen Bildschirme im Kindermodus."""
    try:
        import creative_shell
        from creative_shell import config, look
        qml = Path(creative_shell.__file__).resolve().parent / "qml"
        raw = config.load().get("wallpaper") or ""
        scene = None
        if not raw:
            scene = look.scene_dir(qml, look.DEFAULT_SCENE)
        elif raw.startswith(look.SCENE_PREFIX):
            scene = look.scene_dir(qml, raw[len(look.SCENE_PREFIX):]) or look.scene_dir(qml, look.DEFAULT_SCENE)
        if scene is not None:
            return QUrl.fromLocalFile(str(look.accent_file(scene, "bild.svg"))).toString()
        path = os.path.expanduser(raw)
        if not path or not os.path.exists(path):
            path = str(look.default_wallpaper(qml))
        return QUrl.fromLocalFile(path).toString()
    except Exception:      # noqa: BLE001 – ohne Hintergrund bleibt der Bildschirm einfach dunkel
        return ""


def user_name():
    """Vorname des angemeldeten Kontos (für „Hallo, Lena!“)."""
    import pwd
    if os.environ.get("CREATIVE_KINDER_NAME"):          # Vorschau-Fotos
        return os.environ["CREATIVE_KINDER_NAME"]
    try:
        p = pwd.getpwuid(os.getuid())
        return (p.pw_gecos.split(",")[0].strip() or p.pw_name).split()[0]
    except (KeyError, IndexError):
        return ""


def kid_hidden(login=None):
    """appids der Spiele, die Eltern im Kinder-Launcher ausgeblendet haben."""
    import pwd
    try:
        login = login or pwd.getpwuid(os.getuid()).pw_name
        text = (KINDER_SPIELE / login).read_text(encoding="utf-8")
    except (OSError, KeyError):
        return []
    return [int(x) for x in text.split() if x.isdigit()]


def steam_command():
    for c in ("steam",):
        if shutil.which(c):
            return [c]
    if shutil.which("flatpak") and (Path.home() / ".var/app/com.valvesoftware.Steam").is_dir():
        return ["flatpak", "run", "com.valvesoftware.Steam"]
    return None


def _pid_alive(pidfile):
    try:
        pid = int(Path(pidfile).read_text().strip())
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, ValueError):
        return False
    return b"steam" in cmd.lower()


def steam_running():
    """Läuft Steam schon (auch unsichtbar im Hintergrund)?"""
    home = Path.home()
    for pidfile in (home / ".steam/steam.pid", home / ".var/app/com.valvesoftware.Steam/.steam/steam.pid"):
        if _pid_alive(pidfile):
            return True
    return False


class Launcher(QObject):
    changed = Signal()
    gamesChanged = Signal()
    action = Signal(str)            # Controller-Taste: a, b, x, y, lb, rb, menu, view, guide, left, right, up, down
    toast = Signal(str)
    parentUnlocked = Signal()       # Kinder-Launcher: Eltern-Passwort richtig → Eltern-Menü zeigen
    zeitChanged = Signal()          # Bildschirmzeit

    def __init__(self, parent=None):
        super().__init__(parent)
        self._root = None
        self._games = []
        self._hidden = kid_hidden()
        self._blocked = []
        self._pads = 0
        self._loading = True
        self._images = queue.Queue()
        self._asked = set()
        CACHE.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._image_worker, daemon=True).start()
        self._padreader = Pads(lambda name: post(self.action.emit, name),
                               lambda n: post(self._set_pads, n))
        self._padreader.start()
        self._poll = QTimer(self)
        self._poll.setInterval(4000)
        self._poll.timeout.connect(self._refresh_progress)
        self._poll.start()
        # Steam leise im Hintergrund starten und erst dann den Auftrag schicken
        self._pending = []                 # wartende steam://-Aufträge
        self._wait_since = 0.0
        self._ready_at = 0.0
        self._steam_wait = QTimer(self)
        self._steam_wait.setInterval(1000)
        self._steam_wait.timeout.connect(self._check_steam_started)
        # Bildschirmzeit: alle 20 Sekunden den Stand lesen
        self._zeit = {}
        self._zeit_warnung = False
        self._zeit_timer = QTimer(self)
        self._zeit_timer.setInterval(20_000)
        self._zeit_timer.timeout.connect(self._zeit_lesen)
        self._zeit_timer.start()
        self._zeit_lesen()
        self.refresh()

    # ---- Bildschirmzeit (Kinderkonten) -----------------------------------------------------
    def _zeit_lesen(self):
        import datetime as dt
        login = os.environ.get("USER") or ""
        try:
            data = json.loads((KINDER_ZEIT / f"{login}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        try:
            limits = json.loads((KINDER_ZEIT / "limits.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            limits = {}
        if data.get("datum") != dt.date.today().isoformat():
            data = {"minuten": 0, "bonus": 0}
        neu = {"limit": int(limits.get(login, 0) or 0), "minuten": int(data.get("minuten", 0) or 0),
               "bonus": int(data.get("bonus", 0) or 0)}
        if neu != self._zeit:
            war_aus = self.zeitAus
            self._zeit = neu
            self.zeitChanged.emit()
            if self.zeitAus and not war_aus:
                self.stopKidApps()
        if self.zeitLimit and 0 < self.zeitRest <= 5 and not self._zeit_warnung:
            self._zeit_warnung = True
            self.toast.emit(tr("Noch {n} Minuten Bildschirmzeit für heute.", n=self.zeitRest))
        if self.zeitRest > 5:
            self._zeit_warnung = False

    def _zeit_rest(self):
        z = self._zeit
        if not z.get("limit"):
            return -1
        return max(0, z["limit"] + z.get("bonus", 0) - z.get("minuten", 0))

    @Slot()
    def stopKidApps(self):
        """Zeit ist um: alle Programme des Kindes beenden (Spiele, Steam, Browser, Kinder-Apps) –
        Sitzung, Ton und der Launcher selbst bleiben. Nur in einer echten Kindersitzung."""
        import signal
        if not os.environ.get("GIBEON_KINDERKONTO"):
            return
        uid, ich = os.getuid(), os.getpid()
        eltern = set()
        p = ich
        while p > 1:                                # eigene Vorfahren nie anfassen
            eltern.add(p)
            try:
                p = int(Path(f"/proc/{p}/stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                break
        for d in Path("/proc").iterdir():
            if not d.name.isdigit() or int(d.name) in eltern:
                continue
            try:
                if d.stat().st_uid != uid:
                    continue
                name = (d / "comm").read_text().strip()
                cmd = (d / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
            except OSError:
                continue
            if name == "sh" or any(name.startswith(k) for k in SITZUNG_BLEIBT if k != "sh") \
                    or any(k in cmd for k in SITZUNG_BLEIBT_BEFEHL):
                continue
            try:
                os.kill(int(d.name), signal.SIGTERM)
            except OSError:
                pass

    @Slot(int)
    def zeitPlus(self, minuten):
        """Eltern: heute mehr Zeit (Administrator-Passwort über pkexec)."""
        proc = QProcess(self)

        def fertig(code, _status=None):
            if code == 0:
                self._zeit_lesen()
                self.toast.emit(tr("Heute {n} Minuten mehr.", n=minuten))
            elif code not in (126, 127):
                self.toast.emit(tr("Das hat nicht geklappt."))
        proc.finished.connect(fertig)
        proc.start("pkexec", ["/usr/libexec/creative-users-helper", "kind-zeit-plus", str(int(minuten))])
        self._zeit_proc = proc

    zeitLimit = Property(int, lambda self: self._zeit.get("limit", 0), notify=zeitChanged)
    zeitGenutzt = Property(int, lambda self: self._zeit.get("minuten", 0), notify=zeitChanged)
    zeitGesamt = Property(int, lambda self: self._zeit.get("limit", 0) + self._zeit.get("bonus", 0), notify=zeitChanged)
    zeitRest = Property(int, _zeit_rest, notify=zeitChanged)
    zeitAus = Property(bool, lambda self: self._zeit_rest() == 0, notify=zeitChanged)

    # ---- Bibliothek ------------------------------------------------------------------------
    @Slot()
    def refresh(self):
        def work():
            try:
                if not steam_running():           # gemeinsamen Spieleordner in Steam eintragen
                    steam.register_shared(steam.steam_root())
                    if os.environ.get("GIBEON_KINDERKONTO") and (Path.home() / ".local/share/Steam").is_dir():
                        # Windows-Spiele mit eigenem Proton-Prefix im Kinderkonto (siehe steam.py)
                        steam.set_default_compat_tool(Path.home() / ".local/share/Steam")
                root, games = steam.library()
                if not steam_running():           # Breitbild: Startoptionen passend setzen
                    self._breitbild_abgleichen(root, games)
            except Exception as exc:  # noqa: BLE001 – kaputte Steam-Dateien dürfen nichts abstürzen lassen
                print("Game Launcher: Bibliothek nicht lesbar:", exc)
                root, games = steam.steam_root(), []
            post(self._apply, root, games)
        threading.Thread(target=work, daemon=True).start()

    def _apply(self, root, games):
        self._root = root
        self._hidden = kid_hidden()
        self._blocked = steam.drive_libraries()[1]
        self._games = [self._decorate(g) for g in games]
        self._loading = False
        self.gamesChanged.emit()
        self.changed.emit()

    def _decorate(self, g):
        appid = g["appid"]
        out = dict(g)
        out["sizeText"] = size_text(g.get("size", 0))
        out["playText"] = play_text(g.get("minutes", 0))
        out["lastText"] = last_text(g.get("lastPlayed", 0))
        for kind in ("cover", "hero"):
            local = steam.image(self._root, appid, kind) if self._root else ""
            if not local and kind == "hero":
                local = steam.image(self._root, appid, "header") if self._root else ""
            cached = CACHE / f"{appid}_{kind}.jpg"
            if not local and cached.is_file() and cached.stat().st_size > 0:
                local = str(cached)
            out[kind] = QUrl.fromLocalFile(local).toString() if local else ""
            if not local and (appid, kind) not in self._asked:
                self._asked.add((appid, kind))
                self._images.put((appid, kind))
        return out

    def _image_worker(self):
        while True:
            appid, kind = self._images.get()
            target = CACHE / f"{appid}_{kind}.jpg"
            missing = CACHE / f"{appid}_{kind}.fehlt"
            if missing.exists():
                continue
            try:
                req = Request(steam.CDN.format(appid=appid, name=steam.CDN_NAMES[kind]),
                              headers={"User-Agent": "CreativeOS-GameLauncher/1.0"})
                with urlopen(req, timeout=10) as r:
                    data = r.read(8 * 1024 * 1024)
                tmp = target.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(target)
                post(self._image_ready, appid, kind, str(target))
            except OSError as exc:
                if getattr(exc, "code", None) == 404:
                    missing.touch()

    def _image_ready(self, appid, kind, path):
        for g in self._games:
            if g["appid"] == appid:
                g[kind] = QUrl.fromLocalFile(path).toString()
                self.gamesChanged.emit()
                return

    def _refresh_progress(self):
        """Download-Fortschritt und neu installierte Spiele (nur Manifeste, schnell)."""
        if self._root is None:
            return
        try:
            now = steam.installed_games(self._root)
        except Exception:  # noqa: BLE001
            return
        changed = False
        known = {g["appid"]: g for g in self._games}
        for appid, g in now.items():
            cur = known.get(appid)
            if cur is None:
                self.refresh()
                return
            for key in ("installed", "ready", "progress", "size"):
                if cur.get(key) != g[key]:
                    cur[key] = g[key]
                    changed = True
            cur["sizeText"] = size_text(cur.get("size", 0))
        for appid, cur in known.items():
            if cur.get("installed") and appid not in now:     # deinstalliert
                cur.update(installed=False, ready=False, progress=0.0, size=0, sizeText="")
                changed = True
        if changed:
            self.gamesChanged.emit()

    def _set_pads(self, n):
        if n != self._pads:
            self._pads = n
            self.changed.emit()

    # ---- Aktionen ---------------------------------------------------------------------------
    def _steam(self, url, message, quiet=False):
        """Auftrag an Steam schicken. quiet: Steam vorher unsichtbar starten (nur Tray-Symbol),
        damit sich nicht das große Steam-Fenster öffnet – z. B. beim Installieren und Spielen."""
        cmd = steam_command()
        if cmd is None:
            self.toast.emit(tr("Steam ist nicht installiert."))
            return False
        if quiet and not steam_running():
            try:                                  # Breitbild: Startoptionen setzen, bevor Steam startet
                self._breitbild_abgleichen(self._root, self._games)
            except Exception as exc:  # noqa: BLE001
                print("Game Hub: Breitbild-Startoptionen:", exc)
            self._pending.append(url)
            if not self._steam_wait.isActive():
                QProcess.startDetached(cmd[0], cmd[1:] + ["-silent"])
                self._wait_since = time.monotonic()
                self._ready_at = 0.0
                self._steam_wait.start()
                self.changed.emit()
            if message:
                self.toast.emit(tr("Steam startet im Hintergrund … ") + message)
            return True
        QProcess.startDetached(cmd[0], cmd[1:] + [url])
        if message:
            self.toast.emit(message)
        return True

    def _check_steam_started(self):
        """Warten, bis Steam läuft und bereit ist – dann die wartenden Aufträge schicken."""
        now = time.monotonic()
        if not self._ready_at and steam_running():
            self._ready_at = now + 8          # Steam braucht nach dem Start noch einen Moment
        if self._ready_at and now >= self._ready_at:
            self._steam_wait.stop()
            self.changed.emit()
            cmd = steam_command()
            for url in self._pending:
                QProcess.startDetached(cmd[0], cmd[1:] + [url])
            self._pending = []
            return
        if now - self._wait_since > 180:      # z. B. Steam-Update beim ersten Start dauert zu lange
            self._steam_wait.stop()
            self.changed.emit()
            cmd = steam_command()
            for url in self._pending:          # trotzdem schicken – notfalls öffnet sich Steam normal
                QProcess.startDetached(cmd[0], cmd[1:] + [url])
            self._pending = []

    @Slot(int, str)
    def play(self, appid, name):
        if self._zeit and os.environ.get("GIBEON_KINDERKONTO") and self._zeit_rest() == 0:
            self.toast.emit(tr("Die Bildschirmzeit für heute ist vorbei."))
            return
        self._steam(f"steam://rungameid/{appid}", tr("„{name}“ startet …", name=name), quiet=True)

    @Slot(int, str)
    def install(self, appid, name):
        self._steam(f"steam://install/{appid}",
                    tr("Gleich fragt Steam in einem kleinen Fenster, wohin „{name}“ installiert werden soll. Den Fortschritt siehst du hier im Game Hub.", name=name), quiet=True)

    @Slot(int)
    def details(self, appid):
        self._steam(f"steam://nav/games/details/{appid}", "")

    @Slot()
    def openStore(self):
        self._steam("steam://store", tr("Der Steam-Shop öffnet sich …"))

    # ---- Kinder-Launcher -------------------------------------------------------------------
    @Slot()
    def youtubeKids(self):
        if self._zeit and os.environ.get("GIBEON_KINDERKONTO") and self._zeit_rest() == 0:
            self.toast.emit(tr("Die Bildschirmzeit für heute ist vorbei."))
            return
        """YouTube Kids als eigenes Fenster ohne Adressleiste (Links nach draußen gehen im Kinderkonto nicht)."""
        QProcess.startDetached("creative-browser", ["--class=creative-youtubekids", "--app=https://www.youtubekids.com",
                                                    "--app-name=youtubekids"])
        self.toast.emit(tr("YouTube Kids startet …"))

    @Slot()
    def mblock(self):
        if self._zeit and os.environ.get("GIBEON_KINDERKONTO") and self._zeit_rest() == 0:
            self.toast.emit(tr("Die Bildschirmzeit für heute ist vorbei."))
            return
        """mBlock (ide.mblock.cc): Roboter mit Bausteinen programmieren – eigenes Fenster ohne
        Adressleiste. Vorher startet mLink, der Treiber für Roboter am USB-Kabel (gibeon-mlink)."""
        QProcess.startDetached("systemctl", ["--user", "start", "gibeon-mlink.service"])
        QProcess.startDetached("creative-browser", ["--class=creative-mblock", f"--app={MBLOCK_URL}",
                                                    "--app-name=mblock"])
        self.toast.emit(tr("mBlock startet …"))

    def _kid_apps(self):
        """Programme, die ein Erwachsener per Rechtsklick im Startmenü für Kinder freigegeben hat."""
        try:
            from creative_shell import apps as shell_apps
        except ImportError:
            return []
        out = []
        # tiptoi (Bücher auf den tiptoi-Stift laden) steht im Kinderkonto immer bereit – nur dort, nicht im Startmenü
        for did in [d for d in IMMER_FUER_KINDER if d not in shell_apps.kinder_apps()] + shell_apps.kinder_apps():
            for d in shell_apps.application_dirs():
                f = d / did
                if f.is_file():
                    try:
                        e = shell_apps.parse_desktop_file(f, did, ["de"])
                    except Exception:     # noqa: BLE001 – kaputte .desktop-Datei: weglassen
                        e = None
                    if e is not None:
                        out.append({"id": did, "name": e.name, "icon": e.icon or "", "path": str(f),
                                    "bereich": bereich(e.categories)})
                    break
        return out

    @Slot(str)
    def launchApp(self, path):
        if self._zeit and os.environ.get("GIBEON_KINDERKONTO") and self._zeit_rest() == 0:
            self.toast.emit(tr("Die Bildschirmzeit für heute ist vorbei."))
            return
        if path:
            QProcess.startDetached("gio", ["launch", path])

    # ---- Kinder-App-Shop ---------------------------------------------------------------------
    shopChanged = Signal()

    def _shop_init(self):
        if getattr(self, "_shop_ready", False):
            return
        self._shop_ready = True
        self._shop = []
        self._shop_loading = False
        self._shop_busy = ""          # App-Kennung, die gerade installiert/entfernt wird
        self._shop_status = ""
        self._shop_queue = []

    @Slot()
    def shopLoad(self):
        """Katalog lesen; fehlt er (oder ist er alt), Flathub fürs Kinderkonto einrichten und laden."""
        self._shop_init()
        self._shop = kindershop.katalog()
        if self._shop:
            self.shopChanged.emit()
        if self._shop_loading or os.environ.get("CREATIVE_KINDERSHOP_APPSTREAM"):
            return
        self._shop_loading = True
        self._shop_status = tr("Der Shop lädt die neuesten Apps …") if not self._shop else ""
        self.shopChanged.emit()
        self._flatpak([kindershop.befehl_quelle(), kindershop.befehl_katalog()], self._shop_loaded)

    def _shop_loaded(self, ok):
        self._shop_loading = False
        self._shop = kindershop.katalog()
        self._shop_status = "" if self._shop else (tr("Der Shop ist gerade nicht erreichbar – ist das Internet an?") if not ok else tr("Keine Apps gefunden."))
        self.shopChanged.emit()

    def _flatpak(self, befehle, fertig, ok=True):
        """Befehle nacheinander ausführen, dann fertig(ok)."""
        if not befehle:
            fertig(ok)
            return
        proc = QProcess(self)
        self._shop_proc = proc
        args = befehle[0]

        def weiter(code, _status=None):
            self._flatpak(befehle[1:], fertig, ok and code == 0)
        proc.finished.connect(weiter)
        proc.errorOccurred.connect(lambda _e: (proc.state() == QProcess.NotRunning) and weiter(1))
        proc.start(args[0], args[1:])

    @Slot(str)
    def shopInstall(self, app_id):
        self._shop_init()
        app = next((a for a in self._shop if a["id"] == app_id), None)
        if app is None or self._shop_busy:
            return
        self._shop_busy = app_id
        self._shop_status = tr("„{name}“ wird installiert …", name=app["name"])
        self.shopChanged.emit()

        def fertig(ok):
            self._shop_busy = ""
            if ok:
                kindershop.merken(app, True)
                self._shop_status = ""
                self.toast.emit(tr("„{name}“ ist da!", name=app["name"]))
            else:
                self._shop_status = tr("„{name}“ ließ sich nicht installieren.", name=app["name"])
            self.shopChanged.emit()
        self._flatpak([kindershop.befehl_quelle(), kindershop.befehl_installieren(app_id)], fertig)

    @Slot(str)
    def shopRemove(self, app_id):
        self._shop_init()
        app = next((a for a in kindershop.installiert() if a["id"] == app_id), None)
        if app is None or self._shop_busy:
            return
        self._shop_busy = app_id
        self._shop_status = tr("„{name}“ wird entfernt …", name=app["name"])
        self.shopChanged.emit()

        def fertig(ok):
            self._shop_busy = ""
            kindershop.merken(app, False)
            self._shop_status = ""
            self.shopChanged.emit()
        self._flatpak([kindershop.befehl_entfernen(app_id)], fertig)

    @Slot(str)
    def launchKidApp(self, app_id):
        if self._zeit and os.environ.get("GIBEON_KINDERKONTO") and self._zeit_rest() == 0:
            self.toast.emit(tr("Die Bildschirmzeit für heute ist vorbei."))
            return
        cmd = kindershop.befehl_starten(app_id)
        QProcess.startDetached(cmd[0], cmd[1:])

    def _shop_apps(self):
        self._shop_init()
        drin = {a["id"] for a in kindershop.installiert()}
        return [{**a, "installiert": a["id"] in drin} for a in self._shop]

    shopApps = Property("QVariantList", _shop_apps, notify=shopChanged)
    shopInstalled = Property("QVariantList", lambda self: shop_mit_bereich(), notify=shopChanged)
    shopBusy = Property(str, lambda self: (self._shop_init(), self._shop_busy)[1], notify=shopChanged)
    shopStatus = Property(str, lambda self: (self._shop_init(), self._shop_status)[1], notify=shopChanged)
    shopLoading = Property(bool, lambda self: (self._shop_init(), self._shop_loading)[1], notify=shopChanged)
    shopMaxAge = Property(int, lambda self: kindershop.ALTER_MAX, constant=True)
    shopStartOpen = Property(bool, lambda self: bool(os.environ.get("CREATIVE_KINDERSHOP_OFFEN")), constant=True)

    @Slot()
    def adultMode(self):
        """Für Erwachsene: Passwort eines Administrators abfragen (pkexec), dann das Eltern-Menü
        zeigen – „Einträge löschen“ oder „Desktop-Modus starten“."""
        proc = QProcess(self)

        def fertig(code, _status=None):
            if code == 0:
                self.parentUnlocked.emit()
            elif code not in (126, 127):
                self.toast.emit(tr("Das hat nicht geklappt."))
        proc.finished.connect(fertig)
        proc.start("pkexec", ["/usr/libexec/creative-users-helper", "kind-pause"])
        self._adult_proc = proc

    # ---- Turbo und FPS-Anzeige (Schalter in der Kopfleiste; die Arbeit macht creative_shell.turbo) ----
    turboChanged = Signal()

    def _turbo(self):
        from creative_shell import config as shell_config
        return bool(shell_config.load().get("gameTurbo", True))

    def _fps(self):
        from creative_shell import turbo
        return turbo.fps_dateien()[0].exists()

    @Slot(bool)
    def setTurbo(self, on):
        from creative_shell import config as shell_config
        shell_config.set_value("gameTurbo", bool(on))
        self.turboChanged.emit()
        self.toast.emit(tr("Turbo an: Beim Spielen ist Nicht stören an, der Grafikspeicher frei und die Lüfter auf Leistung.")
                        if on else tr("Turbo aus"))

    @Slot(bool)
    def setFps(self, on):
        from creative_shell import turbo
        if turbo.fps_setzen(bool(on)):
            self.toast.emit(tr("FPS-Anzeige an – ab der nächsten Anmeldung. Umschalt rechts + F12 blendet sie aus und ein.")
                            if on else tr("FPS-Anzeige aus – ab der nächsten Anmeldung."))
        self.turboChanged.emit()

    turbo = Property(bool, _turbo, notify=turboChanged)
    fps = Property(bool, _fps, notify=turboChanged)

    # ---- Breitbild über mehrere Monitore (Schalter im Game Hub; Start über gibeon-spiel) ----------
    breitbildChanged = Signal()

    def _breitbild_abgleichen(self, root, games):
        """Startoptionen aller installierten Spiele an den Schalter anpassen. Nur ohne laufendes Steam."""
        an = breitbild.ist_an()
        appids = [g["appid"] for g in games if g.get("installed")]
        if appids and root is not None:
            steam.startoptionen_setzen(root, appids, an)
        self._bb_wartet = False
        post(self.breitbildChanged.emit)

    def _bb_monitore(self):
        alle = getattr(self, "_bb_alle", [])
        cfg = breitbild.lesen()
        auswahl = {m["name"] for m in breitbild.gewaehlt(alle, cfg)}
        return [{"name": m["name"], "text": f"{m['pw']} × {m['ph']} · {m['hz']} Hz", "an": m["name"] in auswahl,
                 "nummer": n} for n, m in enumerate(alle, 1)]

    def _bb_text(self):
        alle = getattr(self, "_bb_alle", [])
        auswahl = breitbild.gewaehlt(alle)
        if len(auswahl) < 2:
            return tr("Dafür braucht es mindestens zwei Monitore nebeneinander.")
        f = breitbild.flaeche(auswahl)
        return tr("{n} Monitore · zusammen {w} × {h} · {hz} Hz", n=len(auswahl), w=f["rw"], h=f["rh"], hz=f["hz"])

    def _bb_hinweis(self):
        alle = getattr(self, "_bb_alle", [])
        auswahl = breitbild.gewaehlt(alle)
        if not shutil.which("gamescope"):
            return tr("Gamescope fehlt – bitte Gibeon OS aktualisieren.")
        if len(auswahl) < 2:
            return ""
        h = breitbild.flaeche(auswahl)["hinweise"]
        if "ungleich" in h:
            return tr("Die Monitore sind unterschiedlich hoch oder versetzt – am besten gleiche Monitore auf einer Höhe (Systemsteuerung › Bildschirme).")
        if "luecke" in h:
            return tr("Zwischen den Monitoren ist eine Lücke – in Systemsteuerung › Bildschirme direkt nebeneinander stellen.")
        if "hz" in h:
            return tr("Die Monitore haben verschiedene Bildwiederholraten – das Spiel läuft mit der niedrigsten.")
        return ""

    @Slot()
    def breitbildAktualisieren(self):
        self._bb_alle = breitbild.monitore()
        self.breitbildChanged.emit()

    @Slot(bool)
    def setBreitbild(self, on):
        breitbild.speichern(an=bool(on))
        if steam_running():
            # Ausschalten wirkt sofort (gibeon-spiel startet dann einfach das Spiel). Einschalten braucht
            # die Startoptionen – die lassen sich nur bei beendetem Steam setzen.
            installiert = [g["appid"] for g in self._games if g.get("installed")]
            fehlt = set(installiert) - steam.startoptionen_stand(self._root, installiert) if self._root else set()
            self._bb_wartet = bool(on and fehlt)
        else:
            threading.Thread(target=self._breitbild_abgleichen, args=(self._root, list(self._games)), daemon=True).start()
        self.breitbildChanged.emit()
        if on:
            self.toast.emit(tr("Breitbild an: Spiele laufen über alle gewählten Monitore. Im Spiel die volle Breite als Auflösung wählen."))
        else:
            self.toast.emit(tr("Breitbild aus: Spiele laufen wieder auf einem Monitor."))

    @Slot(str, bool)
    def setBreitbildMonitor(self, name, on):
        alle = getattr(self, "_bb_alle", [])
        aktuell = {m["name"] for m in breitbild.gewaehlt(alle)}
        if on:
            aktuell.add(name)
        else:
            aktuell.discard(name)
        if len(aktuell) < 2:
            self.toast.emit(tr("Mindestens zwei Monitore müssen mitmachen."))
            self.breitbildChanged.emit()
            return
        breitbild.speichern(monitore=[m["name"] for m in alle if m["name"] in aktuell])
        self.breitbildChanged.emit()

    @Slot()
    def steamNeuStarten(self):
        """Steam beenden, Startoptionen setzen, Steam wieder leise starten."""
        cmd = steam_command()
        if cmd is None:
            return
        QProcess.startDetached(cmd[0], cmd[1:] + ["-shutdown"])
        self.toast.emit(tr("Steam startet neu …"))
        self._bb_seit = time.monotonic()
        if not hasattr(self, "_bb_timer"):
            self._bb_timer = QTimer(self)
            self._bb_timer.setInterval(1000)
            self._bb_timer.timeout.connect(self._bb_warte_auf_steam)
        self._bb_timer.start()

    def _bb_warte_auf_steam(self):
        if steam_running() and time.monotonic() - self._bb_seit < 40:
            return
        self._bb_timer.stop()
        if steam_running():
            self.toast.emit(tr("Steam lässt sich gerade nicht beenden – bitte Steam selbst schließen."))
            return
        self._breitbild_abgleichen(self._root, self._games)
        cmd = steam_command()
        QProcess.startDetached(cmd[0], cmd[1:] + ["-silent"])
        self.toast.emit(tr("Fertig – Breitbild gilt ab dem nächsten Spielstart."))

    breitbildAn = Property(bool, lambda self: breitbild.ist_an(), notify=breitbildChanged)
    breitbildWartet = Property(bool, lambda self: getattr(self, "_bb_wartet", False), notify=breitbildChanged)
    breitbildMonitore = Property("QVariantList", _bb_monitore, notify=breitbildChanged)
    breitbildText = Property(str, _bb_text, notify=breitbildChanged)
    breitbildHinweis = Property(str, _bb_hinweis, notify=breitbildChanged)

    # ---- Lautstärke (Kinder-Launcher) ------------------------------------------------------------
    volumeChanged = Signal()
    volume = Property(int, lambda self: getattr(self, "_volume", 0), notify=volumeChanged)
    muted = Property(bool, lambda self: getattr(self, "_muted", False), notify=volumeChanged)

    @Slot()
    def refreshVolume(self):
        """Lautstärke des Standard-Ausgabegeräts lesen (wpctl: „Volume: 0.45 [MUTED]“)."""
        try:
            out = subprocess.run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], capture_output=True,
                                 text=True, timeout=3).stdout
        except (OSError, subprocess.SubprocessError):
            return
        m = re.search(r"([0-9.]+)", out)
        if m:
            self._volume = round(float(m.group(1)) * 100)
            self._muted = "MUTED" in out
            self.volumeChanged.emit()

    @Slot(int)
    def stepVolume(self, delta):
        schritt = f"{abs(int(delta))}%{'+' if delta > 0 else '-'}"
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], capture_output=True, timeout=3)
        subprocess.run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", schritt], capture_output=True, timeout=3)
        self.refreshVolume()

    @Slot()
    def toggleMute(self):
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], capture_output=True, timeout=3)
        self.refreshVolume()

    @Slot()
    def startDesktop(self):
        """Eltern-Menü › Desktop-Modus: bis zum Abmelden den normalen Desktop zeigen (die Sitzung
        startet ihn, sobald der Launcher sich beendet). Das Passwort wurde gerade geprüft."""
        QProcess.startDetached("pkexec", ["/usr/libexec/gibeon-kinder-spiele", "--ende"])
        frei = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "gibeon-kinder-frei"
        frei.write_text(os.environ.get("XDG_SESSION_ID") or "1")   # gilt nur für diese Sitzung
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.quit()

    @Slot()
    def parentDone(self):
        """Eltern-Menü ohne Speichern geschlossen: die Marke für gibeon-kinder-spiele verfällt."""
        QProcess.startDetached("pkexec", ["/usr/libexec/gibeon-kinder-spiele", "--ende"])

    @Slot("QVariantList")
    def saveKidGames(self, appids):
        """Eltern-Menü › Einträge löschen: ausgeblendete Spiele speichern. Kein zweites Passwort –
        gibeon-kinder-spiele prüft die Marke, die „Für Erwachsene“ gerade hinterlegt hat."""
        ids = sorted({int(a) for a in appids if str(a).isdigit() or isinstance(a, (int, float))})
        proc = QProcess(self)

        def fertig(code, _status=None):
            if code == 0:
                self._hidden = kid_hidden()
                self.gamesChanged.emit()
                self.toast.emit(tr("Gespeichert."))
            elif code == 3:
                self.toast.emit(tr("Bitte über „Für Erwachsene“ noch einmal das Passwort eingeben."))
            elif code not in (126, 127):
                self.toast.emit(tr("Das hat nicht geklappt."))
        proc.finished.connect(fertig)
        proc.start("pkexec", ["/usr/libexec/gibeon-kinder-spiele", ",".join(map(str, ids))])
        self._kid_proc = proc

    @Slot()
    def powerOff(self):
        QProcess.startDetached("systemctl", ["poweroff"])

    @Slot()
    def openSteam(self):
        self._steam("steam://open/main", "")

    # ---- QML -------------------------------------------------------------------------------
    games = Property("QVariantList", lambda self: self._games, notify=gamesChanged)
    userName = Property(str, lambda self: user_name(), constant=True)
    wallpaper = Property(str, lambda self: wallpaper_url(), constant=True)
    kidApps = Property("QVariantList", lambda self: self._kid_apps(), notify=gamesChanged)
    kidHidden = Property("QVariantList", lambda self: self._hidden, notify=gamesChanged)
    blockedDrives = Property("QVariantList", lambda self: self._blocked, notify=gamesChanged)
    steamFound = Property(bool, lambda self: self._root is not None, notify=changed)
    steamInstalled = Property(bool, lambda self: steam_command() is not None, constant=True)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    steamStarting = Property(bool, lambda self: self._steam_wait.isActive(), notify=changed)
    pads = Property(int, lambda self: self._pads, notify=changed)
    padSupport = Property(bool, lambda self: self._padreader.available, constant=True)
