"""Übersetzer-Widget (Qt-Seite). Rechenteil und Paketverwaltung: uebersetzer_kern.py.

Texte laufen über gibeon_i18n (tr kommt aus uebersetzer_kern).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import shutil
import tempfile
import threading
from urllib.request import Request, urlopen

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from . import config
from .uebersetzer_kern import (
    AGENT, CODE, DATA, GRUND, INDEX_URL, MAX_PAKET, MAX_ZEICHEN, Engine, engine_available, installed_pairs,
    languages, name_of, pair_dir, parse_index, route, safe_extract, tr,
)


class Uebersetzer(QObject):
    changed = Signal()
    _result = Signal(int, str, str)
    _progressSig = Signal(int, str)
    _installed = Signal(str)
    _indexSig = Signal(object, str)

    def __init__(self):
        super().__init__()
        self._settings = config.load()["desktopExtras"]
        self._engine = Engine()
        self._available = engine_available()
        self._pairs = installed_pairs()
        self._index = {}
        self._index_error = ""
        self._index_loading = False
        self._job = ""               # Sprachcode, der gerade geladen wird ("grund" = Deutsch/Englisch)
        self._pending = None         # wartet auf die Sprachliste: (job, paare)
        self._progress = 0
        self._status = ""
        self._busy = False
        self._ticket = 0
        self._input = ""
        self._output = ""
        self._error = ""
        self._result.connect(self._on_result)
        self._progressSig.connect(self._on_progress)
        self._installed.connect(self._on_installed)
        self._indexSig.connect(self._on_index)
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(10 * 60 * 1000)          # nach zehn Minuten Ruhe Arbeitsspeicher freigeben
        self._idle.timeout.connect(self._engine.unload)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(450)
        self._debounce.timeout.connect(self._run)
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._engine.unload)

    # ---- Einstellungen -------------------------------------------------------------
    def _save(self, **changes):
        settings = {**config.load()["desktopExtras"], **changes}
        if config.set_value("desktopExtras", settings):
            self._settings = settings
            self.changed.emit()
            return True
        return False

    def _get_enabled(self):
        return bool(self._settings.get("uebersetzerEnabled", False))

    def setEnabled(self, enabled):
        if not self._save(uebersetzerEnabled=bool(enabled)):
            raise ValueError(tr("Die Einstellung konnte nicht gespeichert werden."))
        if not enabled:
            self._engine.unload()

    @Slot()
    def toggle(self):
        try:
            self.setEnabled(not self.enabled)
        except ValueError:
            pass

    @Slot(float, float)
    def setPos(self, x, y):
        self._save(uebersetzerPos=[max(0, min(1, x)), max(0, min(1, y))])

    def _position(self, axis):
        value = self._settings.get("uebersetzerPos")
        if isinstance(value, list) and len(value) == 2 and all(type(n) in (float, int) and 0 <= n <= 1 for n in value):
            return float(value[axis])
        return -1.0

    def _lang(self, key, default):
        code = self._settings.get(key)
        return code if code in self._langs() else default

    def _langs(self):
        return languages(self._pairs)

    # ---- Zustand für QML -----------------------------------------------------------
    def _state(self):
        if not self._available:
            return "fehlt"
        if self._job == "grund":
            return "laedt"
        if not (route("de", "en", self._pairs) and route("en", "de", self._pairs)):
            return "einrichten"
        return "bereit"

    def _language_list(self):
        return [{"code": c, "name": name_of(c)} for c in self._langs()]

    def _catalogue(self):
        """Ladbare Sprachen: alles, was mit Englisch in beide Richtungen verbunden ist."""
        codes = sorted({a for a, b in self._index if b == "en"} & {b for a, b in self._index if a == "en"})
        out = []
        for c in codes:
            if c in GRUND:
                continue
            info = self._index.get((c, "en"), {})
            out.append({"code": c, "name": name_of(c, info.get("von_name", "")),
                        "installed": c in self._langs(), "loading": self._job == c})
        out.sort(key=lambda e: (not e["installed"], e["name"]))
        return out

    enabled = Property(bool, _get_enabled, notify=changed)
    posX = Property(float, lambda self: self._position(0), notify=changed)
    posY = Property(float, lambda self: self._position(1), notify=changed)
    state = Property(str, _state, notify=changed)
    progress = Property(int, lambda self: self._progress, notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    job = Property(str, lambda self: self._job, notify=changed)
    source = Property(str, lambda self: self._lang("uebersetzerVon", "de"), notify=changed)
    target = Property(str, lambda self: self._lang("uebersetzerNach", "en"), notify=changed)
    languageList = Property("QVariantList", _language_list, notify=changed)
    catalogue = Property("QVariantList", _catalogue, notify=changed)
    catalogueLoading = Property(bool, lambda self: self._index_loading, notify=changed)
    catalogueError = Property(str, lambda self: self._index_error, notify=changed)
    input = Property(str, lambda self: self._input, notify=changed)
    output = Property(str, lambda self: self._output, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    maxChars = Property(int, lambda self: MAX_ZEICHEN, constant=True)

    # ---- Übersetzen ----------------------------------------------------------------
    @Slot(str)
    def setInput(self, text):
        text = text[:MAX_ZEICHEN]
        if text == self._input:
            return
        self._input = text
        if not text.strip():
            self._ticket += 1
            self._output, self._error, self._busy = "", "", False
        self.changed.emit()
        if text.strip():
            self._debounce.start()

    @Slot()
    def translateNow(self):
        self._debounce.stop()
        self._run()

    @Slot(str, str)
    def setLanguages(self, src, dst):
        langs = self._langs()
        if src not in langs or dst not in langs:
            return
        if src == dst:                      # gleiche Sprache auf beiden Seiten: tauschen
            src, dst = (src, self.source) if src == self.target else (self.target, dst)
            if src == dst:
                return
        self._save(uebersetzerVon=src, uebersetzerNach=dst)
        if self._input.strip():
            self._run()

    @Slot()
    def swap(self):
        src, dst = self.source, self.target
        if self._output.strip():
            self._input, self._output = self._output, ""
        self._save(uebersetzerVon=dst, uebersetzerNach=src)
        if self._input.strip():
            self._run()

    @Slot()
    def copyResult(self):
        app = QGuiApplication.instance()
        if app is not None and self._output:
            QGuiApplication.clipboard().setText(self._output)

    def _run(self):
        text = self._input
        steps = route(self.source, self.target, self._pairs)
        if not text.strip() or self._state() != "bereit":
            return
        if not steps:
            self._error = tr("Für diese Sprachen fehlt ein Sprachpaket.")
            self.changed.emit()
            return
        self._ticket += 1
        ticket = self._ticket
        self._busy = True
        self._error = ""
        self.changed.emit()

        def work():
            try:
                self._result.emit(ticket, self._engine.translate(text, steps), "")
            except Exception as error:  # noqa: BLE001 – Meldung für die Oberfläche
                self._result.emit(ticket, "", str(error).splitlines()[0][:200] if str(error) else type(error).__name__)

        threading.Thread(target=work, daemon=True).start()

    def _on_result(self, ticket, text, error):
        if ticket != self._ticket:
            return
        self._busy = False
        self._output = text
        self._error = tr("Übersetzen ging nicht: %1").replace("%1", error) if error else ""
        self._idle.start()
        self.changed.emit()

    # ---- Sprachpakete --------------------------------------------------------------
    @Slot()
    def loadCatalogue(self):
        if self._index_loading or self._index:
            return
        self._index_loading = True
        self._index_error = ""
        self.changed.emit()

        def work():
            try:
                req = Request(INDEX_URL, headers={"User-Agent": AGENT})
                with urlopen(req, timeout=15) as r:
                    data = json.loads(r.read(4 * 1024 * 1024))
                self._indexSig.emit(parse_index(data), "")
            except Exception as error:  # noqa: BLE001
                self._indexSig.emit({}, str(error) or type(error).__name__)

        threading.Thread(target=work, daemon=True).start()

    def _on_index(self, index, error):
        self._index_loading = False
        self._index = index or {}
        self._index_error = tr("Die Liste der Sprachen ließ sich nicht laden. Bist du online?") if error else ""
        pending, self._pending = self._pending, None
        if pending and self._index:
            self._install(*pending)
            return
        if pending:
            self._status = ""
        self.changed.emit()

    @Slot()
    def setup(self):
        """Deutsch ↔ Englisch laden."""
        self._install("grund", [("de", "en"), ("en", "de")])

    @Slot(str)
    def installLanguage(self, code):
        if CODE.match(code) and code not in GRUND:
            self._install(code, [(code, "en"), ("en", code)])

    @Slot(str)
    def removeLanguage(self, code):
        if code in GRUND or not CODE.match(code) or self._job:
            return
        for src, dst in list(self._pairs):
            if code in (src, dst):
                shutil.rmtree(pair_dir(src, dst), ignore_errors=True)
        self._engine.unload()
        self._pairs = installed_pairs()
        if code in (self._settings.get("uebersetzerVon"), self._settings.get("uebersetzerNach")):
            self._save(uebersetzerVon="de", uebersetzerNach="en")
        self.changed.emit()

    def _install(self, job, wanted):
        if self._job or not self._available:
            return
        if not self._index:
            self._pending = (job, wanted)
            self._status = tr("Lade die Liste der Sprachen …")
            self.changed.emit()
            self.loadCatalogue()
            return
        missing = [p for p in wanted if p not in self._pairs]
        unknown = [p for p in missing if p not in self._index]
        if unknown:
            self._status = tr("Für diese Sprache gibt es gerade kein Paket.")
            self.changed.emit()
            return
        self._job, self._progress = job, 0
        self._status = tr("Lade Sprachpaket …")
        self.changed.emit()
        jobs = [(p, self._index[p]["url"]) for p in missing]

        def work():
            error = ""
            try:
                (DATA / "pakete").mkdir(parents=True, exist_ok=True)
                for n, ((src, dst), url) in enumerate(jobs):
                    self._download(url, pair_dir(src, dst), n, len(jobs), f"{name_of(src)} → {name_of(dst)}")
            except Exception as exc:  # noqa: BLE001
                error = str(exc) or type(exc).__name__
            self._installed.emit(error)

        threading.Thread(target=work, daemon=True).start()

    def _download(self, url, target, n, total, label):
        req = Request(url, headers={"User-Agent": AGENT})
        with urlopen(req, timeout=30) as r, tempfile.NamedTemporaryFile(dir=DATA / "pakete", suffix=".zip") as f:
            size = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > MAX_PAKET:
                    raise ValueError(tr("Das Sprachpaket ist zu groß."))
                f.write(chunk)
                part = got / size if size else 0.5
                self._progressSig.emit(int((n + part * 0.95) / total * 100), label)
            f.flush()
            safe_extract(f.name, target)

    def _on_progress(self, pct, label):
        self._progress = pct
        self._status = label
        self.changed.emit()

    def _on_installed(self, error):
        job = self._job
        self._job = ""
        self._pairs = installed_pairs()
        self._progress = 100 if not error else 0
        if error:
            self._status = tr("Laden ging nicht: %1").replace("%1", error[:160])
        else:
            self._status = ""
            if job not in ("grund", ""):
                self._save(uebersetzerNach=job)      # neue Sprache gleich als Ziel wählen
        self.changed.emit()
        if not error and self._input.strip():
            self._run()
