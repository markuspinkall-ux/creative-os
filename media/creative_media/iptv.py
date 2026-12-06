"""IPTV-Senderliste aus einer M3U-Quelle.

Wie im Team Eleven Media Player 1.4.0: voreingestellte deutsche Senderliste,
Suche, Kategorien, Aktualisieren. Dazu „Meine Senderlisten“: beliebig viele
Quellen, die zu einer gemeinsamen Senderliste zusammengeführt werden (doppelte
Sender nur einmal, Sendeplätze frei sortierbar, Sender löschbar). Quellen – Internetadressen oder M3U-Dateien vom eigenen Rechner (Knopf
„M3U-Datei laden …“ mit dem Gibeon-Dateiwähler, Hineinziehen oder Doppelklick im Dateimanager). Geladene
Dateien werden in den Player kopiert, damit sie auch nach dem Verschieben oder
Löschen des Originals bleiben. Jede Liste wird zwischengespeichert, damit sie
beim nächsten Start sofort da ist.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import hashlib
import os
import re
import shutil
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    Qt,
    QTimer,
    Signal,
    Slot,
)

from . import epg

NAME, GROUP, LOGO, URL, NUMBER, KEY, NOW, NEXT, PROGRESS = range(Qt.ItemDataRole.UserRole + 1,
                                                                 Qt.ItemDataRole.UserRole + 10)
ALL = "Alle"
ATTR = re.compile(r'([\w-]+)="([^"]*)"')
STREAM_SCHEMES = ("http://", "https://", "rtmp://", "rtmps://", "rtsp://", "rtp://", "udp://", "mms://", "srt://")
M3U_SUFFIXES = (".m3u", ".m3u8")
MAX_BYTES = 20 * 1024 * 1024
DEFAULT_LIST_NAME = tr("Deutsche Sender (Standard)")


def cache_dir():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "creative-media"


def cache_file(source):
    """Zwischenspeicher je Quelle – beim Wechseln der Liste bleibt jede erhalten."""
    key = hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]
    return cache_dir() / "iptv" / f"{key}.m3u"


def lists_dir():
    """Hierhin werden geladene M3U-Dateien kopiert."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "creative-media" / "iptv-listen"


def local_path(source):
    """Dateipfad aus „/pfad“ oder „file:///pfad“ – sonst None (Internetadresse)."""
    source = (source or "").strip()
    if source.startswith("file://"):
        from urllib.parse import unquote, urlparse
        return Path(unquote(urlparse(source).path))
    if source.startswith(("/", "~")):
        return Path(source).expanduser()
    return None


def is_m3u_file(path):
    return str(path).lower().endswith(M3U_SUFFIXES)


def decode(data):
    """UTF-8 (auch mit BOM); ältere Listen aus Windows-Programmen sind oft Latin-1."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def read_local(path):
    with Path(path).open("rb") as fh:
        return decode(fh.read(MAX_BYTES))


def _name_from_url(url):
    tail = url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return re.sub(r"\.(m3u8?|ts|mpd)$", "", tail, flags=re.I)


def parse_m3u(text):
    """Liest erweiterte M3U-Listen (#EXTINF) und einfache Listen, die nur Adressen enthalten."""
    channels, pending, group = [], None, ""
    for raw in text.splitlines():
        line = raw.strip().lstrip("\ufeff")
        if not line:
            continue
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR.findall(line))
            rest = ATTR.sub("", line)
            name = rest.split(",", 1)[1].strip() if "," in rest else ""
            pending = {"name": name or attrs.get("tvg-name", "").strip(),
                       "group": attrs.get("group-title", "").strip() or group,
                       "logo": attrs.get("tvg-logo", ""), "tvg": attrs.get("tvg-id", "").strip()}
        elif line.startswith("#EXTGRP:"):
            group = line.split(":", 1)[1].strip()
            if pending is not None and not pending["group"]:
                pending["group"] = group
        elif line.startswith("#"):
            continue
        elif line.lower().startswith(STREAM_SCHEMES):
            ch = pending or {"name": _name_from_url(line), "group": group, "logo": "", "tvg": ""}
            ch["url"] = line
            channels.append(ch)
            pending = None
        else:
            pending = None
    for n, ch in enumerate(channels, 1):
        ch["number"] = n
        if not ch["name"]:
            ch["name"] = tr("Sender {n}", n=n)
    return channels


def epg_urls(text):
    """Programmführer (XMLTV), den eine M3U-Liste im Kopf angibt: url-tvg="…" oder x-tvg-url="…"."""
    for raw in text.splitlines()[:5]:
        line = raw.strip().lstrip("\ufeff")
        if line.startswith("#EXTM3U"):
            attrs = dict(ATTR.findall(line))
            urls = (attrs.get("url-tvg") or attrs.get("x-tvg-url") or "").replace(";", ",").split(",")
            return [u.strip() for u in urls if u.strip().lower().startswith(("http://", "https://"))]
    return []


def display_name(name, n):
    """Kryptische Namen (z. B. Prüfsummen als Dateiname) als „Liste 3“ zeigen."""
    stem = (name or "").strip()
    if not stem or re.fullmatch(r"[0-9a-fA-F]{12,}(\.m3u8?)?", stem) or re.fullmatch(r"[\w-]{24,}", stem):
        return f"Liste {n}"
    return stem


def list_name(source):
    """Anzeigename einer Quelle: Dateiname ohne Endung bzw. letzter Teil der Adresse."""
    path = local_path(source)
    tail = path.name if path else source.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return re.sub(r"\.m3u8?$", "", tail, flags=re.I) or tr("Senderliste")


def normalize_lists(stored, current, default):
    """Gespeicherte Listen bereinigen; ältere Einstellungen (nur eine Quelle) übernehmen."""
    lists, seen = [], set()
    for item in stored if isinstance(stored, list) else []:
        if isinstance(item, dict) and isinstance(item.get("source"), str) and item["source"].strip():
            src = item["source"].strip()
            if src not in seen:
                seen.add(src)
                name = item.get("name") if isinstance(item.get("name"), str) else ""
                lists.append({"name": name.strip() or list_name(src), "source": src})
    if not lists:
        lists.append({"name": DEFAULT_LIST_NAME, "source": default})
        seen.add(default)
    if current and current not in seen:
        lists.append({"name": list_name(current), "source": current})
    return lists


def copy_into_library(path, target_dir=None):
    """Kopiert eine M3U-Datei in den Player (eindeutiger Name, gleiche Datei nicht doppelt)."""
    path = Path(path)
    target_dir = Path(target_dir or lists_dir())
    if target_dir in path.parents:
        return path                                   # liegt schon im Player
    target_dir.mkdir(parents=True, exist_ok=True)
    data = path.read_bytes()
    stem = re.sub(r"[^\w .()+-]", "_", path.stem).strip() or "senderliste"
    suffix = path.suffix.lower() if path.suffix.lower() in M3U_SUFFIXES else ".m3u"
    n = 1
    while True:
        target = target_dir / (f"{stem}{suffix}" if n == 1 else f"{stem} ({n}){suffix}")
        if not target.exists():
            break
        if target.read_bytes() == data:                # dieselbe Datei schon einmal geladen
            return target
        n += 1
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    return target


def channel_key(name):
    """Kennung eines Senders über alle Listen hinweg: Name ohne Groß-/Kleinschreibung,
    Leer- und Sonderzeichen („Das Erste HD“ = „das-erste hd“)."""
    return re.sub(r"[\W_]+", "", (name or "").casefold())


def url_key(url):
    return (url or "").strip().rstrip("/").casefold()


def merge_playlist(per_list, order=(), hidden=()):
    """Eine Senderliste aus allen M3U-Listen.

    per_list: Sender je Liste in der Reihenfolge der Listen. Doppelte Sender (gleicher Name
    oder gleiche Adresse) kommen nur einmal vor – der erste gewinnt. order: gespeicherte
    Reihenfolge (Sender-Kennungen); neue Sender kommen hinten dazu. hidden: gelöschte Sender.
    Gibt die Sender mit fortlaufendem Sendeplatz (number) und Kennung (key) zurück.
    """
    merged, names, urls = {}, set(), set()
    for channels in per_list:
        for ch in channels:
            key, uk = channel_key(ch["name"]), url_key(ch["url"])
            if not key or key in names or uk in urls:
                continue
            names.add(key)
            urls.add(uk)
            merged[key] = dict(ch, key=key)
    hidden = set(hidden)
    result, placed = [], set()
    for key in order:
        if key in merged and key not in placed and key not in hidden:
            result.append(merged[key])
            placed.add(key)
    for key, ch in merged.items():
        if key not in placed and key not in hidden:
            result.append(ch)
    for n, ch in enumerate(result, 1):
        ch["number"] = n
    return result


def moved(keys, key, position):
    """Reihenfolge mit dem Sender „key“ auf Sendeplatz „position“ (ab 1)."""
    if key not in keys:
        return list(keys)
    rest = [k for k in keys if k != key]
    position = max(1, min(int(position), len(rest) + 1))
    return rest[:position - 1] + [key] + rest[position - 1:]


class IptvModel(QAbstractListModel):
    """Alle Senderlisten zu einer Liste zusammengeführt: ohne doppelte Sender, eigene
    Reihenfolge (Sendeplätze) und gelöschte Sender werden gespeichert."""

    changed = Signal()
    loaded = Signal(object, str)
    epgLoaded = Signal(object)
    epgChanged = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._per = {}                                  # Quelle → Sender
        self._all, self._shown = [], []
        self._filter, self._category = "", ALL
        self._pending = set()                           # Quellen, die gerade laden
        self._errors = {}
        self._status = ""
        self._generation = 0
        self._epg_heads = {}                            # Quelle → XMLTV-Adressen aus dem M3U-Kopf
        self._shows = {}                                # Sender-Kennung → Sendungen
        self._epg_busy, self._epg_at = False, 0.0
        self._apk_busy = False
        self.loaded.connect(self._on_loaded)
        self.epgLoaded.connect(self._on_epg)
        self.apkDone.connect(self._on_apk)
        self._epg_timer = QTimer(self)
        self._epg_timer.setInterval(60_000)             # jede Minute: „läuft jetzt“ weiterrücken
        self._epg_timer.timeout.connect(self._epg_tick)
        self._epg_timer.start()
        from .settings import DEFAULT_IPTV
        self._default = DEFAULT_IPTV
        lists = normalize_lists(settings.iptvLists, settings.iptvSource, DEFAULT_IPTV)
        if lists != settings.iptvLists:
            settings.iptvLists = lists
        old = cache_dir() / "iptv.m3u"                  # Zwischenspeicher vor den Senderlisten
        if old.exists() and not cache_file(settings.iptvSource).exists():
            try:
                cache_file(settings.iptvSource).parent.mkdir(parents=True, exist_ok=True)
                old.replace(cache_file(settings.iptvSource))
            except OSError:
                pass
        self._load_all(force=False)
        QTimer.singleShot(1500, self.refreshEpg)

    def _sources(self):
        return [item["source"] for item in self._settings.iptvLists]

    # ---- Laden ------------------------------------------------------------------
    def _load_all(self, force):
        """Dateien sofort lesen, Internetlisten aus dem Zwischenspeicher – veraltete neu laden."""
        self._generation += 1
        stale = []
        for source in self._sources():
            path = local_path(source)
            if path is not None:
                try:
                    text = read_local(path)
                    self._per[source] = parse_m3u(text)
                    self._epg_heads[source] = epg_urls(text)
                    self._errors.pop(source, None)
                except OSError:
                    self._per[source] = []
                    self._errors[source] = tr("Datei nicht gefunden")
                continue
            cached = cache_file(source)
            fresh = False
            if cached.exists():
                try:
                    text = read_local(cached)
                    self._per[source] = parse_m3u(text)
                    self._epg_heads[source] = epg_urls(text)
                    fresh = time.time() - cached.stat().st_mtime <= 86400
                except OSError:
                    pass
            if force or not fresh:
                stale.append(source)
        for source in list(self._per):
            if source not in self._sources():
                del self._per[source]
        self._merge()
        for source in stale:
            self._pending.add(source)
            threading.Thread(target=self._download, args=(source, self._generation), daemon=True).start()
        self._update_status()

    @Slot()
    def reload(self):
        self._load_all(force=True)

    def _download(self, source, generation):
        try:
            req = urllib.request.Request(source, headers={"User-Agent": "GibeonPlayer/0.2"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                text = decode(resp.read(MAX_BYTES))
            channels = parse_m3u(text)
            if not channels:
                self.loaded.emit((generation, source, None, []), tr("keine Sender gefunden"))
                return
            cached = cache_file(source)
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(text, encoding="utf-8")
            self.loaded.emit((generation, source, channels, epg_urls(text)), "")
        except Exception as exc:  # Netzwerkfehler sollen nie den Player stören
            self.loaded.emit((generation, source, None, []), tr("nicht erreichbar ({name__})", name__=type(exc).__name__))

    def _on_loaded(self, result, error):
        generation, source, channels, heads = result
        self._pending.discard(source)
        if source not in self._sources():
            self._update_status()
            return                                      # Liste inzwischen entfernt
        if channels is not None:
            self._per[source] = channels
            self._epg_heads[source] = heads
            self._errors.pop(source, None)
            self._merge()
            if heads:
                self._epg_at = 0.0                      # neuer Programmführer → gleich laden
                self.refreshEpg()
        elif generation == self._generation:
            self._errors[source] = error
        self._update_status()

    def _update_status(self):
        n_lists = len(self._settings.iptvLists)
        if self._pending:
            self._status = tr("Senderlisten werden geladen …")
        else:
            self._status = (tr("{v0} Sender aus 1 Liste", v0=len(self._all)) if n_lists == 1 else tr("{v0} Sender aus {n_lists} Listen", v0=len(self._all), n_lists=n_lists))
            names = {i["source"]: i["name"] for i in self._settings.iptvLists}
            bad = [names.get(src, list_name(src)) for src in self._errors if src in names]
            if bad:
                self._status += tr(" · nicht geladen: ") + ", ".join(bad)
        self.changed.emit()

    # ---- Zusammenführen -----------------------------------------------------------
    def _merge(self):
        per_list = [self._per.get(src, []) for src in self._sources()]
        self._all = merge_playlist(per_list, self._settings.iptvOrder, self._settings.iptvHidden)
        self._apply()

    def _save_order(self, keys):
        self._settings.iptvOrder = keys
        self._merge()

    @Slot(str, int)
    def moveChannel(self, key, position):
        """Sender auf einen anderen Sendeplatz (ab 1) setzen."""
        self._save_order(moved([c["key"] for c in self._all], key, position))

    @Slot(str, int)
    def moveBy(self, key, step):
        pos = next((c["number"] for c in self._all if c["key"] == key), 0)
        if pos:
            self.moveChannel(key, pos + step)

    @Slot(str)
    def removeChannel(self, key):
        """Sender aus der Senderliste löschen (bleibt gelöscht, auch nach dem Aktualisieren)."""
        hidden = list(self._settings.iptvHidden)
        if key and key not in hidden:
            hidden.append(key)
            self._settings.iptvHidden = hidden
            self._merge()
            self._update_status()

    @Slot()
    def restoreChannels(self):
        self._settings.iptvHidden = []
        self._merge()
        self._update_status()

    @Slot()
    def resetOrder(self):
        self._save_order([])
        self._update_status()

    # ---- EPG: was läuft gerade ----------------------------------------------------
    def _epg_sources(self):
        urls = []
        for source in self._sources():
            for u in self._epg_heads.get(source, []):
                if u not in urls:
                    urls.append(u)
        own = (self._settings.iptvEpgUrl or "").strip()
        if own and own not in urls:
            urls.insert(0, own)
        return urls

    @Slot()
    def refreshEpg(self):
        """Programm im Hintergrund holen (Zapp für ARD/ZDF & Co., XMLTV für den Rest)."""
        if self._epg_busy or not self._all:
            return
        self._epg_busy = True
        self._epg_at = time.time()
        wanted = [(c["key"], c["name"], c.get("tvg", "")) for c in self._all]
        threading.Thread(target=self._epg_worker, args=(wanted, self._epg_sources()), daemon=True).start()

    def _epg_worker(self, wanted, xmltv_urls):
        result = {}
        try:
            # 1) XMLTV (eigene Adresse und M3U-Köpfe), 6 Stunden zwischengespeichert
            if xmltv_urls:
                by_id, by_name = {}, {}
                want = set()
                for _key, name, tvg in wanted:
                    want.add(epg.norm(name))
                    if tvg:
                        want.add(epg.norm(tvg))
                for url in xmltv_urls:
                    try:
                        progs, names = epg.parse_xmltv(self._xmltv_stream(url), want)
                    except Exception:  # noqa: BLE001 – ein kaputter Programmführer stört die anderen nicht
                        continue
                    for cid, items in progs.items():
                        by_id.setdefault(cid, items)
                        for n in names.get(cid, ()):
                            by_name.setdefault(n, items)
                for key, name, tvg in wanted:
                    items = (by_id.get(tvg) if tvg else None) or (by_name.get(epg.norm(tvg)) if tvg else None) \
                        or by_name.get(epg.norm(name))
                    if items:
                        result[key] = items
            # 2) Zapp für öffentlich-rechtliche Sender (genauer und ohne Einrichtung)
            for key, name, tvg in wanted:
                zid = epg.zapp_id(name, tvg)
                if zid:
                    try:
                        shows = epg.fetch_zapp(zid)
                    except Exception:  # noqa: BLE001
                        continue
                    if shows:
                        result[key] = shows
        finally:
            self.epgLoaded.emit(result)

    @staticmethod
    def _xmltv_stream(url):
        cached = cache_dir() / "epg" / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".xml")
        if cached.exists() and time.time() - cached.stat().st_mtime < 6 * 3600:
            return cached.open("rb")
        stream = epg.open_xmltv(url)
        try:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(stream.getvalue())
        except OSError:
            pass
        return stream

    def _on_epg(self, result):
        self._epg_busy = False
        if result:
            self._shows.update(result)
        self._epg_tick(fetch=False)

    def _epg_tick(self, fetch=True):
        if fetch and time.time() - self._epg_at > 300:
            self.refreshEpg()
        if self._shown:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._shown) - 1, 0), [NOW, NEXT, PROGRESS])
        self.epgChanged.emit()

    def _now_next(self, key):
        shows = self._shows.get(key)
        return epg.current(shows) if shows else (None, None)

    @Slot(str, result="QVariantMap")
    def epgFor(self, url):
        """Für die Anzeige im Bild: was läuft auf dem Sender mit dieser Adresse."""
        ch = next((c for c in self._all if c["url"] == url), None)
        if not ch:
            return {}
        now, nxt = self._now_next(ch["key"])
        if not now and not nxt:
            return {}
        return {"now": epg.label(now), "nowTime": f"{epg.clock(now['start'])}–{epg.clock(now['end'])}"
                if now and now["end"] else "", "next": epg.label(nxt),
                "nextTime": epg.clock(nxt["start"]) if nxt else "", "progress": self._progress(now)}

    @staticmethod
    def _progress(now):
        if not now or not now["end"] or now["end"] <= now["start"]:
            return -1.0
        return max(0.0, min(1.0, (time.time() - now["start"]) / (now["end"] - now["start"])))

    @Slot(str)
    def setEpgUrl(self, url):
        url = url.strip()
        if url and "://" not in url and not url.startswith("/"):
            url = "https://" + url
        self._settings.iptvEpgUrl = url
        self._epg_at = 0.0
        self.refreshEpg()
        self.changed.emit()

    # ---- Gibeon TV (Android / Fire TV) ------------------------------------------
    @Slot()
    def buildTvApk(self):
        """Gibeon TV mit dieser Senderliste als APK in den persönlichen Ordner legen."""
        if self._apk_busy:
            return
        from . import tvapk
        template = tvapk.template_path()
        if not template:
            self._status = tr("Die Gibeon-TV-Vorlage fehlt im System – bitte das nächste Update abwarten.")
            self.changed.emit()
            return
        self._apk_busy = True
        self._status = tr("Gibeon TV wird erstellt …")
        self.changed.emit()
        playlist = tvapk.playlist_for_tv(self._all)
        threading.Thread(target=self._apk_worker, args=(template, playlist), daemon=True).start()

    apkDone = Signal(str)

    def _apk_worker(self, template, playlist):
        from . import tvapk
        try:
            target = tvapk.build(template, playlist, tvapk.default_target())
            msg = tr("Gibeon TV mit {v0} Sendern erstellt: {target}", v0=playlist.count('#EXTINF'), target=target)
        except Exception as exc:  # noqa: BLE001
            msg = tr("Gibeon TV konnte nicht erstellt werden ({name__}: {exc})", name__=type(exc).__name__, exc=exc)
        self.apkDone.emit(msg)

    def _on_apk(self, msg):
        self._apk_busy = False
        self._status = msg
        self.changed.emit()

    # ---- Meine Senderlisten -----------------------------------------------------
    def _lists(self):
        return [{"name": display_name(item["name"], n), "source": item["source"],
                 "isFile": local_path(item["source"]) is not None,
                 "count": len(self._per.get(item["source"], [])),
                 "error": self._errors.get(item["source"], ""),
                 "loading": item["source"] in self._pending} for n, item in enumerate(self._settings.iptvLists, 1)]

    def _add_list(self, source, name=""):
        lists = [dict(item) for item in self._settings.iptvLists]
        if not any(item["source"] == source for item in lists):
            lists.append({"name": name or list_name(source), "source": source})
            self._settings.iptvLists = lists

    @Slot(str)
    def selectList(self, source):
        """Früher: Liste wechseln. Heute sind alle Listen zusammengeführt – lädt neu."""
        self.reload()

    @Slot(str)
    def setSource(self, source):
        """Internetadresse (oder Dateipfad) eintragen – kommt zur gemeinsamen Senderliste dazu."""
        source = source.strip()
        if not source:
            return
        path = local_path(source)
        if path is not None:
            self.importFile(str(path))
            return
        if "://" not in source:
            source = "https://" + source
        self._add_list(source)
        self._load_all(force=False)

    @Slot(str, result=str)
    def importFile(self, path_or_url):
        """M3U-Datei vom Rechner laden. Gibt eine Fehlermeldung zurück (leer = geklappt)."""
        path = local_path(path_or_url) or Path(path_or_url)
        try:
            if not path.is_file():
                raise FileNotFoundError
            text = read_local(path)
            channels = parse_m3u(text)
        except OSError:
            channels, text = None, ""
        if channels is None:
            self._status = tr("Die Datei konnte nicht gelesen werden.")
            self.changed.emit()
            return self._status
        if not channels:
            self._status = tr("In „{name}“ wurden keine Sender gefunden.", name=path.name)
            self.changed.emit()
            return self._status
        try:
            stored = copy_into_library(path)
        except OSError:
            stored = path                                # notfalls direkt vom Original lesen
        source = str(stored)
        before = len(self._all)
        self._add_list(source, list_name(path.name))
        self._per[source] = channels
        self._epg_heads[source] = epg_urls(text)
        self._category = ALL
        self._merge()
        self._update_status()
        added = len(self._all) - before
        self._status = (tr("„{name}“: {added} neue Sender übernommen", name=path.name, added=added)
                        + (tr(", {v0} doppelte übersprungen", v0=len(channels) - added) if len(channels) > added else ""))
        self.changed.emit()
        return ""

    @Slot(str)
    def removeList(self, source):
        lists = [dict(item) for item in self._settings.iptvLists if item["source"] != source]
        path = local_path(source)
        if path is not None and lists_dir() in path.parents:
            try:
                path.unlink()
            except OSError:
                pass
        else:
            try:
                cache_file(source).unlink()
            except OSError:
                pass
        if not lists:
            lists = [{"name": DEFAULT_LIST_NAME, "source": self._default}]
        self._settings.iptvLists = lists
        self._per.pop(source, None)
        self._errors.pop(source, None)
        self._load_all(force=False)

    @Slot(str, str)
    def renameList(self, source, name):
        name = name.strip()
        if not name:
            return
        lists = [dict(item, name=name) if item["source"] == source else dict(item)
                 for item in self._settings.iptvLists]
        self._settings.iptvLists = lists
        self.changed.emit()

    # ---- Filtern ----------------------------------------------------------------
    def _apply(self):
        self.beginResetModel()
        terms = self._filter.casefold().split()
        self._shown = [c for c in self._all
                       if (self._category == ALL or c["group"] == self._category)
                       and all(t in c["name"].casefold() for t in terms)]
        self.endResetModel()
        self.changed.emit()

    def _categories(self):
        groups = []
        for c in self._all:
            if c["group"] and c["group"] not in groups:
                groups.append(c["group"])
        return [ALL] + sorted(groups, key=str.casefold)

    def _set_filter(self, text):
        if text != self._filter:
            self._filter = text
            self._apply()

    def _set_category(self, cat):
        if cat != self._category:
            self._category = cat or ALL
            self._apply()

    # ---- Model ------------------------------------------------------------------
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._shown)

    def roleNames(self):
        return {NAME: QByteArray(b"name"), GROUP: QByteArray(b"group"), LOGO: QByteArray(b"logo"),
                URL: QByteArray(b"url"), NUMBER: QByteArray(b"number"), KEY: QByteArray(b"key"),
                NOW: QByteArray(b"now"), NEXT: QByteArray(b"next"), PROGRESS: QByteArray(b"progress")}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._shown):
            return None
        c = self._shown[index.row()]
        if role in (NOW, NEXT, PROGRESS):
            now, nxt = self._now_next(c["key"])
            if role == NOW:
                return epg.label(now)
            if role == NEXT:
                return f"{epg.clock(nxt['start'])} {epg.label(nxt)}".strip() if nxt else ""
            return self._progress(now)
        return {NAME: c["name"], Qt.ItemDataRole.DisplayRole: c["name"], GROUP: c["group"],
                LOGO: c["logo"], URL: c["url"], NUMBER: c["number"], KEY: c["key"]}.get(role)

    @Slot(int, result="QVariantMap")
    def get(self, row):
        if 0 <= row < len(self._shown):
            c = self._shown[row]
            now, _nxt = self._now_next(c["key"])
            return {"title": f"{c['number']} · {c['name']}", "subtitle": epg.label(now) or c["group"] or "Live",
                    "url": c["url"]}
        return {}

    @Slot(str, result=int)
    def indexOfUrl(self, url):
        return next((n for n, c in enumerate(self._shown) if c["url"] == url), -1)

    filterText = Property(str, lambda self: self._filter, _set_filter, notify=changed)
    category = Property(str, lambda self: self._category, _set_category, notify=changed)
    categories = Property("QVariantList", _categories, notify=changed)
    count = Property(int, lambda self: len(self._shown), notify=changed)
    total = Property(int, lambda self: len(self._all), notify=changed)
    hiddenCount = Property(int, lambda self: len(self._settings.iptvHidden), notify=changed)
    customOrder = Property(bool, lambda self: bool(self._settings.iptvOrder), notify=changed)
    loading = Property(bool, lambda self: bool(self._pending), notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    lists = Property("QVariantList", _lists, notify=changed)
    epgUrl = Property(str, lambda self: self._settings.iptvEpgUrl, notify=changed)
    apkBusy = Property(bool, lambda self: self._apk_busy, notify=changed)
