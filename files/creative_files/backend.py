"""Verbindung zwischen Datei-Logik (fsops) und Oberfläche (QML).

Ein Objekt „fm“ steuert ein Fenster: aktuelle Seite (Dieser PC, Ordner,
Papierkorb), Verlauf, Auswahl, Zwischenablage und „Rückgängig“.
Langsame Dinge (Kopieren, Ordnergröße) laufen im Hintergrund.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import errno
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QFileSystemWatcher,
    QMimeData,
    QMimeDatabase,
    QModelIndex,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication

from . import fsops, serververbindungen


def _groesse(n):
    """Bytes in lesbarer Form mit deutschem Komma: 2,1 GB."""
    for einheit, f in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if n >= f:
            return f"{n / f:.1f} {einheit}".replace(".", ",")
    return f"{n} B"


def _restzeit(sek):
    if sek < 60:
        return tr("noch ca. {n} Sek.", n=max(1, int(round(sek / 5.0)) * 5))
    if sek < 3600:
        return tr("noch ca. {n} Min.", n=int(round(sek / 60.0)))
    return tr("noch ca. {h} Std. {m} Min.", h=int(sek // 3600), m=int(sek % 3600 // 60))

ROLES = ["name", "path", "isDir", "typeName", "sizeText", "dateText", "tint", "ext", "selected", "extra", "eigen"]
ROLE_IDS = {name: Qt.ItemDataRole.UserRole + 1 + i for i, name in enumerate(ROLES)}

QUICK = [
    ("DESKTOP", [tr("Schreibtisch"), "Desktop"], "Desktop", "#5a6b8c"),
    ("DOWNLOAD", ["Downloads"], tr("Downloads"), "#6fdcc0"),
    ("DOCUMENTS", [tr("Dokumente"), "Documents"], tr("Dokumente"), "#8fb3ff"),
    ("PICTURES", ["Bilder", "Pictures"], tr("Bilder"), "#ffb07a"),
    ("MUSIC", ["Musik", "Music"], tr("Musik"), "#f2a0b4"),
    ("VIDEOS", ["Videos"], "Videos", "#b79bff"),
]


FOLDER_DEFAULT = "#5a6b8c"
CUT_MIME = "application/x-kde-cutselection"


def file_color(mime):
    """Einheitliche Farbe je Dateiart (statt bunter Fremd-Symbole)."""
    if mime == "application/pdf":
        return "#e5484d"
    major = mime.split("/", 1)[0]
    if major == "image":
        return "#b79bff"
    if major == "audio":
        return "#f2a0b4"
    if major == "video":
        return "#ffb07a"
    if any(k in mime for k in ("spreadsheet", "presentation", "csv")):
        return "#6fdcc0"
    if major == "text" or any(k in mime for k in ("document", "msword", "rtf")):
        return "#8fb3ff"
    return "#7f8898"


def xdg_dir(kind, fallbacks):
    if shutil.which("xdg-user-dir"):
        try:
            out = subprocess.run(["xdg-user-dir", kind], capture_output=True, text=True, timeout=3).stdout.strip()
            if out and Path(out).is_dir() and Path(out) != fsops.HOME:
                return Path(out)
        except (OSError, subprocess.SubprocessError):
            pass
    for name in fallbacks:
        if (fsops.HOME / name).is_dir():
            return fsops.HOME / name
    return None



def _oeffne(pfad):
    """Flatpak-Pakete immer mit der Software-Verwaltung (installieren ohne Terminal), sonst Standardprogramm."""
    if str(pfad).lower().endswith((".flatpak", ".flatpakref")) and shutil.which("creative-software"):
        subprocess.Popen(["creative-software", str(pfad)], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    QDesktopServices.openUrl(QUrl.fromLocalFile(pfad))

class FileList(QAbstractListModel):
    """Die Einträge der aktuellen Seite samt Auswahl."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all, self._rows, self._filter = [], [], ""

    def set_items(self, items):
        self.beginResetModel()
        self._all = items
        self._apply()
        self.endResetModel()

    def set_filter(self, text):
        self.beginResetModel()
        self._filter = text
        self._apply()
        self.endResetModel()

    def _apply(self):
        t = self._filter.casefold().strip()
        self._rows = [i for i in self._all if not t or t in i["name"].casefold()]
        for i in self._rows:
            i.setdefault("selected", False)

    def rows(self):
        return self._rows

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self):
        return {rid: QByteArray(name.encode()) for name, rid in ROLE_IDS.items()}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        item = self._rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return item["name"]
        for name, rid in ROLE_IDS.items():
            if rid == role:
                return item.get(name, "")
        return None

    def set_selected(self, rows):
        rows = set(rows)
        for n, item in enumerate(self._rows):
            item["selected"] = n in rows
        if self._rows:
            self.dataChanged.emit(self.index(0), self.index(len(self._rows) - 1), [ROLE_IDS["selected"]])

    def selected(self):
        return [i for i in self._rows if i.get("selected")]


class FileManager(QObject):
    changed = Signal()          # Seite, Verlauf, Statuszeile
    locationChanged = Signal()  # anderer Ordner/andere Seite
    selectionChanged = Signal()
    toastChanged = Signal()
    drivesChanged = Signal()
    busyChanged = Signal()
    workDone = Signal(object)   # aus Hintergrund-Threads
    _fortschrittSig = Signal(float, str)   # Kopier-Fortschritt aus dem Hintergrund (0..1, Text)
    propertiesReady = Signal("QVariantMap")   # als JS-Objekt in QML (object käme dort leer an)
    cloudFolderReady = Signal(object)
    serverResult = Signal(bool, str)   # Ergebnis von „Server hinzufügen“ (ok, Fehlertext)
    serverLinkRequested = Signal("QVariantMap")  # ftp://-Link ohne gespeicherte Verknüpfung: Dialog vorbelegen
    speicherChanged = Signal()
    _speicherFertig = Signal(object)      # (Pfad, Angaben) aus dem Hintergrund

    def __init__(self, start_path=None, parent=None):
        super().__init__(parent)
        self._mime = QMimeDatabase()
        self._files = FileList(self)
        self._page = "pc"           # pc | folder | trash
        self._path = ""
        self._folder_request = 0
        self._history, self._pos = [], -1
        self._anchor = -1
        self._clipboard = QGuiApplication.clipboard()
        self._clipboard_revision = 0
        self._move_clipboard_revision = None
        self._clipboard.dataChanged.connect(self._clipboard_changed)
        self._undo = None
        self._toast, self._toast_undo = "", False
        self._busy, self._busy_text = False, ""
        self._drives = []
        self._view = "list"
        self._quick = []
        for kind, fallbacks, label, color in QUICK:
            p = xdg_dir(kind, fallbacks)
            if p:
                self._quick.append({"name": label, "path": str(p), "color": color})

        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(lambda _p: self._reload_timer.start())
        self._reload_timer = QTimer(self)
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(300)
        self._reload_timer.timeout.connect(self.refresh)
        self._drive_timer = QTimer(self)
        self._drive_timer.setInterval(4000)
        self._drive_timer.timeout.connect(self._load_drives)
        self._drive_timer.start()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(8000)
        self._toast_timer.timeout.connect(self._clear_toast)
        self.workDone.connect(self._on_work_done)
        self._fortschrittSig.connect(self._melde_taskleiste)
        self.cloudFolderReady.connect(self._show_cloud_folder)
        self._speicher = {}
        self._speicherFertig.connect(self._speicher_setzen)
        self.locationChanged.connect(self._speicher_holen)

        self._load_drives()
        if start_path and Path(start_path).is_dir():
            self.navigate(str(Path(start_path).resolve()))
        else:
            self.openPage("pc")

    # ---- Seiten & Verlauf -----------------------------------------------------
    def _go(self, page, path, record=True):
        self._page, self._path = page, path
        if record:
            self._history = self._history[: self._pos + 1] + [(page, path)]
            self._pos = len(self._history) - 1
        for d in self._watcher.directories():
            self._watcher.removePath(d)
        if page == "folder" and not fsops.is_google_drive(path):
            self._watcher.addPath(path)
        self._anchor = -1
        self.files.set_filter("")
        self.refresh()
        self.locationChanged.emit()

    @Slot(str)
    def navigate(self, path):
        p = Path(path).expanduser()
        if not fsops.is_google_drive(p) and not p.is_dir():
            self._show_toast(tr("„{v0}“ ist nicht erreichbar.", v0=p.name or path))
            return
        self._go("folder", str(p))

    @Slot(str)
    def openPage(self, page):
        self._go(page, "")

    @Slot()
    def back(self):
        if self._pos > 0:
            self._pos -= 1
            self._go(*self._history[self._pos], record=False)

    @Slot()
    def forward(self):
        if self._pos < len(self._history) - 1:
            self._pos += 1
            self._go(*self._history[self._pos], record=False)

    @Slot()
    def up(self):
        if self._page == "folder":
            parent = Path(self._path).parent
            if str(parent) != self._path:
                self.navigate(str(parent))
            else:
                self.openPage("pc")

    @Slot()
    def refresh(self):
        self._folder_request += 1
        if self._page == "folder" and fsops.is_google_drive(self._path):
            self.files.set_items([])
            self._load_cloud_folder(self._path, self._folder_request)
        elif self._page == "folder":
            try:
                entries = fsops.list_folder(self._path)
            except OSError as exc:
                self._show_toast(tr("Ordner kann nicht geöffnet werden: {v0}", v0=exc.strerror or exc))
                entries = []
            self.files.set_items([self._decorate(e) for e in entries])
        elif self._page == "trash":
            items = []
            for t in fsops.trash_items():
                item = self._decorate(t)
                item["dateText"] = t["deleted"].replace("T", " ")[:16]
                item["extra"] = str(Path(t["original"]).parent)
                item["trashName"] = t["trashName"]
                items.append(item)
            self.files.set_items(items)
        else:
            self.files.set_items([])
        self.changed.emit()
        self.selectionChanged.emit()

    def _load_cloud_folder(self, path, request):
        def read():
            try:
                mount = fsops.google_drive_path()
                if not mount or not mount.is_mount():
                    raise OSError(tr("Google Drive ist nicht eingebunden."))
                entries, error = fsops.list_folder(path), ""
            except OSError as exc:
                entries, error = [], exc.strerror or str(exc)
            self.cloudFolderReady.emit((request, entries, error))

        threading.Thread(target=read, daemon=True).start()

    @Slot(object)
    def _show_cloud_folder(self, result):
        request, entries, error = result
        if request != self._folder_request:
            return
        if error:
            self._show_toast(tr("Ordner kann nicht geöffnet werden: {error}", error=error))
        self.files.set_items([self._decorate(entry, extension_only=True) for entry in entries])
        self.changed.emit()
        self.selectionChanged.emit()

    def _decorate(self, e, extension_only=False):
        if e["isDir"]:
            type_name, color, ext = tr("Ordner"), self._folder_color(e["path"]), ""
        else:
            mime = (self._mime.mimeTypeForFile(e["path"], QMimeDatabase.MatchMode.MatchExtension)
                    if extension_only else self._mime.mimeTypeForFile(e["path"]))
            type_name = mime.comment() or tr("Datei")
            color = file_color(mime.name())
            ext = Path(e["name"]).suffix[1:5].upper()
        return {
            "name": e["name"], "path": e["path"], "isDir": e["isDir"], "typeName": type_name,
            "sizeText": "" if e["isDir"] else fsops.format_size(e.get("size")),
            "dateText": fsops.format_date(e["mtime"]) if e.get("mtime") else "",
            "tint": color, "ext": ext, "selected": False, "extra": "",
            "eigen": not extension_only and fsops.ist_eigen(e["path"]),
        }

    def _folder_color(self, path):
        for q in self._quick:
            if q["path"] == path:
                return q["color"]
        return FOLDER_DEFAULT

    # ---- Öffnen ---------------------------------------------------------------
    @Slot(int)
    def activate(self, row):
        rows = self.files.rows()
        if not 0 <= row < len(rows):
            return
        item = rows[row]
        if self._page == "trash":
            self._show_toast(tr("Zum Öffnen erst wiederherstellen."))
        elif item["isDir"]:
            self.navigate(item["path"])
        else:
            _oeffne(item["path"])

    @Slot()
    def openSelection(self):
        sel = self.files.selected()
        if len(sel) == 1:
            self.activate(self.files.rows().index(sel[0]))
        else:
            for item in sel:
                if not item["isDir"]:
                    _oeffne(item["path"])

    @Slot(result="QVariantList")
    def selectedFilePaths(self):
        """Ausgewählte Dateien (ohne Ordner) – für „Öffnen mit“."""
        if self._page == "trash":
            return []
        return [item["path"] for item in self.files.selected() if not item["isDir"]]

    @Slot()
    def openTerminalHere(self):
        folder = self._path if self._page == "folder" else str(fsops.HOME)
        for term in (["konsole", "--workdir", folder], ["ptyxis", "--working-directory", folder],
                     ["foot", "-D", folder]):
            if shutil.which(term[0]):
                subprocess.Popen(term, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return

    # ---- Auswahl --------------------------------------------------------------
    @Slot(int, str)
    def select(self, row, mode):
        """mode: single | toggle | range | keep (Rechtsklick auf Ausgewähltes)"""
        current = {n for n, i in enumerate(self.files.rows()) if i.get("selected")}
        if mode == "keep" and row in current:
            return
        if mode == "toggle":
            current ^= {row}
            self._anchor = row
        elif mode == "range" and self._anchor >= 0:
            lo, hi = sorted((self._anchor, row))
            current = set(range(lo, hi + 1))
        else:
            current = {row} if row >= 0 else set()
            self._anchor = row
        self.files.set_selected(current)
        self.selectionChanged.emit()

    @Slot()
    def selectAll(self):
        self.files.set_selected(range(len(self.files.rows())))
        self.selectionChanged.emit()

    @Slot()
    def clearSelection(self):
        self.files.set_selected([])
        self.selectionChanged.emit()

    @Slot(str)
    def setFilter(self, text):
        self.files.set_filter(text)
        self.selectionChanged.emit()

    def _selected_paths(self):
        return [i["path"] for i in self.files.selected()]

    # ---- Neu, Umbenennen ------------------------------------------------------
    @Slot(str, result=str)
    def newFolder(self, name):
        if self._page != "folder":
            return tr("Hier kann kein Ordner angelegt werden.")
        err = fsops.check_name(name)
        if err:
            return err
        target = Path(self._path) / name.strip()
        if target.exists():
            return tr("Diesen Namen gibt es hier schon.")
        try:
            target.mkdir()
        except OSError as exc:
            return self._friendly(exc)
        self._undo = ("newfolder", str(target))
        self.refresh()
        self._select_path(str(target))
        self._show_toast(tr("Ordner „{name}“ angelegt", name=target.name), undo=True)
        return ""

    @Slot(str, result=str)
    def newTextFile(self, name):
        if self._page != "folder":
            return tr("Hier kann keine Datei angelegt werden.")
        err = fsops.check_name(name)
        if err:
            return err
        name = name.strip()
        if "." not in name:
            name += ".txt"
        target = Path(self._path) / name
        if target.exists():
            return tr("Diesen Namen gibt es hier schon.")
        try:
            target.touch()
        except OSError as exc:
            return self._friendly(exc)
        self._undo = ("newfolder", str(target))
        self.refresh()
        self._select_path(str(target))
        return ""

    @Slot(str, result=str)
    def renameSelected(self, new_name):
        sel = self.files.selected()
        if len(sel) != 1:
            return tr("Bitte genau eine Datei auswählen.")
        err = fsops.check_name(new_name)
        if err:
            return err
        src = Path(sel[0]["path"])
        dst = src.with_name(new_name.strip())
        if dst == src:
            return ""
        if dst.exists():
            return tr("Diesen Namen gibt es hier schon.")
        try:
            src.rename(dst)
        except OSError as exc:
            return self._friendly(exc)
        self._undo = ("rename", str(dst), str(src))
        self.refresh()
        self._select_path(str(dst))
        return ""

    def _select_path(self, path):
        for n, i in enumerate(self.files.rows()):
            if i["path"] == path:
                self.select(n, "single")
                return

    # ---- Zwischenablage -------------------------------------------------------
    @Slot()
    def copySelection(self):
        self._set_clip(self._selected_paths(), cut=False)

    @Slot()
    def cutSelection(self):
        self._set_clip(self._selected_paths(), cut=True)

    def _set_clip(self, paths, cut):
        if not paths:
            return
        urls = [QUrl.fromLocalFile(path) for path in paths]
        data = QMimeData()
        data.setUrls(urls)
        data.setText("\n".join(url.toString() for url in urls))
        data.setData(CUT_MIME, QByteArray(b"1" if cut else b"0"))
        self._clipboard.setMimeData(data)
        n = len(paths)
        what = f"„{Path(paths[0]).name}“" if n == 1 else f"{n} Elemente"
        self._show_toast(tr("{what} {v1} – mit Einfügen ablegen", what=what, v1='ausgeschnitten' if cut else 'kopiert'))

    def _clipboard_changed(self):
        self._clipboard_revision += 1
        self.changed.emit()

    def _clipboard_files(self):
        data = self._clipboard.mimeData()
        if data is None:
            return [], False
        urls = data.urls() if data.hasUrls() else [QUrl(line) for line in data.text().splitlines()]
        sources = list(dict.fromkeys(
            url.toLocalFile() for url in urls
            if url.isLocalFile() and url.host() in ("", "localhost") and os.path.isabs(url.toLocalFile())
        ))
        return sources, data.data(CUT_MIME) == b"1"

    @Slot()
    def paste(self):
        if self._page != "folder" or self._busy:
            return
        sources, cut = self._clipboard_files()
        if not sources:
            return
        target = self._path
        if cut and any(fsops.is_google_drive(p) for p in [target, *sources]):
            self._show_toast(tr("Für Google Drive bitte Kopieren statt Ausschneiden verwenden."))
            return
        if cut:
            self._move_clipboard_revision = self._clipboard_revision
        self._run_bg(tr("Verschiebe …") if cut else tr("Kopiere …"),
                     lambda: ("move" if cut else "copy", (fsops.move_into if cut else fsops.copy_into)(sources, target)))

    # ---- Ziehen & Ablegen -----------------------------------------------------
    def _selection_uris(self):
        return "\r\n".join(QUrl.fromLocalFile(p).toString() for p in self._selected_paths())

    @staticmethod
    def _local_paths(urls):
        paths = []
        for u in urls or []:
            url = u if isinstance(u, QUrl) else QUrl(str(u))
            if url.isLocalFile() and url.host() in ("", "localhost") and os.path.isabs(url.toLocalFile()):
                paths.append(os.path.normpath(url.toLocalFile()))
        return list(dict.fromkeys(paths))

    @Slot("QVariantList", str, str)
    def dropUrls(self, urls, target, mode):
        """Abgelegte Dateien: target = Zielordner ("" = aktueller Ordner, "trash" = Papierkorb).
        mode: auto (gleiches Laufwerk → verschieben, sonst kopieren) | copy | move."""
        if self._busy:
            self._show_toast(tr("Bitte warten – es läuft noch etwas."))
            return
        sources = self._local_paths(urls)
        if target == "trash":
            sources = [s for s in sources if not s.startswith(str(fsops.trash_dir()))]
            if sources:
                self._run_bg(tr("In den Papierkorb …"),
                             lambda: ("trash", [(p, fsops.move_to_trash(p)) for p in sources]))
            return
        target = target or (self._path if self._page == "folder" else "")
        if not target or not sources:
            return
        target = os.path.normpath(target)
        sources = [s for s in sources if s != target]
        if not sources:
            return
        gdrive = any(fsops.is_google_drive(p) for p in [target, *sources])
        if mode == "copy" or gdrive:
            copy = True
        elif mode == "move":
            copy = False
        else:
            try:
                dev = os.stat(target).st_dev
                copy = any(os.lstat(s).st_dev != dev for s in sources)
            except OSError:
                copy = True
        if not copy and all(os.path.dirname(s) == target for s in sources):
            return  # liegt schon hier
        self._run_bg(tr("Kopiere …") if copy else tr("Verschiebe …"),
                     lambda: ("copy" if copy else "move",
                              (fsops.copy_into if copy else fsops.move_into)(sources, target)))

    # ---- Papierkorb -----------------------------------------------------------
    @Slot()
    def trashSelection(self):
        if self._page != "folder" or self._busy:
            return
        paths = self._selected_paths()
        if not paths:
            return

        def work():
            names = []
            for p in paths:
                names.append(fsops.move_to_trash(p))
            return ("trash", list(zip(paths, names)))

        self._run_bg(tr("In den Papierkorb …"), work)

    @Slot(result=bool)
    def selectionWithoutTrash(self):
        """Liegt etwas von der Auswahl auf einer Server-Freigabe (ohne Papierkorb)? Dann fragt die
        Oberfläche, ob endgültig gelöscht werden soll."""
        return self._page == "folder" and any(not fsops.has_trash(p) for p in self._selected_paths())

    @Slot()
    def deleteSelection(self):
        """Endgültig löschen – für Server-Freigaben wie „www“, die keinen Papierkorb haben."""
        if self._page != "folder" or self._busy:
            return
        paths = self._selected_paths()
        if not paths:
            return

        def work():
            for p in paths:
                fsops.delete_permanently(p)
            return ("delete", [(p, "") for p in paths])

        self._run_bg(tr("Lösche …"), work)

    @Slot()
    def restoreSelection(self):
        if self._page != "trash":
            return
        restored = 0
        for item in self.files.selected():
            try:
                fsops.restore_from_trash(item["trashName"])
                restored += 1
            except OSError as exc:
                self._show_toast(self._friendly(exc))
        self.refresh()
        if restored:
            self._show_toast(f"{restored} {'Element' if restored == 1 else 'Elemente'} wiederhergestellt")

    @Slot()
    def emptyTrash(self):
        try:
            fsops.empty_trash()
        except OSError as exc:
            self._show_toast(tr("Papierkorb konnte nicht vollständig geleert werden: {exc}", exc=exc))
        else:
            self._show_toast(tr("Papierkorb geleert"))
        self.refresh()

    # ---- Rückgängig -----------------------------------------------------------
    @Slot()
    def undo(self):
        op, self._undo = self._undo, None
        self._clear_toast()
        if not op:
            return
        try:
            kind = op[0]
            if kind == "rename":
                Path(op[1]).rename(op[2])
            elif kind == "newfolder":
                p = Path(op[1])
                if p.is_dir() and not any(p.iterdir()):
                    p.rmdir()
                elif p.is_file() and p.stat().st_size == 0:
                    p.unlink()
            elif kind == "trash":
                for _original, trash_name in op[1]:
                    if trash_name:
                        fsops.restore_from_trash(trash_name)
            elif kind == "copy":
                for _src, dst in op[1]:
                    fsops.move_to_trash(dst)   # Kopien nie hart löschen
            elif kind == "move":
                for src, dst in op[1]:
                    target = fsops.unique_path(Path(src).parent, Path(src).name)
                    shutil.move(dst, target)
            self._show_toast(tr("Rückgängig gemacht"))
        except OSError as exc:
            self._show_toast(tr("Konnte nicht rückgängig gemacht werden: ") + self._friendly(exc))
        self.refresh()

    # ---- Hintergrund-Arbeit ---------------------------------------------------
    def _run_bg(self, text, fn):
        self._busy, self._busy_text = True, text
        self.busyChanged.emit()
        mit_balken = text in (tr("Kopiere …"), tr("Verschiebe …"))
        verb = tr("Kopiere") if text == tr("Kopiere …") else tr("Verschiebe")
        start = time.monotonic()
        zuletzt = [0.0]

        def melde(fs):
            # höchstens 5-mal pro Sekunde melden; fertig und Anfang immer
            jetzt = time.monotonic()
            if jetzt - zuletzt[0] < 0.2 and fs.geschafft < fs.gesamt:
                return
            zuletzt[0] = jetzt
            if fs.gesamt <= 0:
                return
            anteil = min(1.0, fs.geschafft / fs.gesamt)
            teile = [tr("{verb} {n} Dateien", verb=verb, n=fs.dateien) if fs.dateien != 1
                     else tr("{verb} „{name}“", verb=verb, name=fs.name or "…"),
                     tr("{a} von {b}", a=_groesse(fs.geschafft), b=_groesse(fs.gesamt))]
            dauer = jetzt - start
            if dauer > 1.5 and fs.geschafft > 0 and anteil < 1.0:
                rest = dauer / anteil * (1.0 - anteil)
                teile.append(_restzeit(rest))
            self._fortschrittSig.emit(anteil, " · ".join(teile))

        def runner():
            try:
                if mit_balken:
                    with fsops.mit_fortschritt(melde):
                        ergebnis = fn()
                else:
                    ergebnis = fn()
                self.workDone.emit(("ok", ergebnis))
            except Exception as exc:  # jede Panne landet als Hinweis, nie als Absturz
                self.workDone.emit(("error", exc))
            finally:
                if mit_balken:
                    self._fortschrittSig.emit(-1.0, "")

        threading.Thread(target=runner, daemon=True).start()

    def _melde_taskleiste(self, anteil, text):
        """Fortschritt an die Taskleiste (Ring um das Dateien-Symbol) und ins eigene Fenster."""
        if anteil >= 0 and self._busy:
            self._busy_text = f"{text} · {int(anteil * 100)} %"
            self.busyChanged.emit()
        try:
            from PySide6.QtDBus import QDBusConnection, QDBusMessage
            msg = QDBusMessage.createMethodCall("org.creativeos.Shell", "/Shell", "org.creativeos.Shell", "setProgress")
            msg.setArguments(["creative-files", float(anteil), text])
            QDBusConnection.sessionBus().send(msg)
        except Exception:
            pass   # ohne Shell (z. B. in einer anderen Sitzung) einfach ohne Ring

    def _on_work_done(self, result):
        self._busy = False
        self.busyChanged.emit()
        status, value = result
        revision, self._move_clipboard_revision = self._move_clipboard_revision, None
        if status == "error":
            self._show_toast(self._friendly(value))
            self.refresh()
            return
        kind, pairs = value
        if kind == "move" and revision == self._clipboard_revision:
            self._clipboard.clear()
        self._undo = (kind, pairs) if kind != "delete" else None   # endgültig gelöscht: kein Rückgängig
        self.refresh()
        n = len(pairs)
        if n == 0:
            return
        what = f"„{Path(pairs[0][0]).name}“" if n == 1 else f"{n} Elemente"
        verb = {"copy": "kopiert", "move": "verschoben", "trash": tr("in den Papierkorb verschoben"),
                "delete": tr("endgültig gelöscht")}[kind]
        self._show_toast(f"{what} {'wurde' if n == 1 else 'wurden'} {verb}", undo=kind != "delete")

    # ---- Eigenschaften --------------------------------------------------------
    @Slot()
    def requestProperties(self):
        self._eigenschaften(self.files.selected())

    @Slot("QStringList")
    def propertiesFor(self, paths):
        """Eigenschaften für bestimmte Pfade (z. B. vom Schreibtisch: creative-files --properties …)."""
        items = []
        for p in paths:
            pp = Path(p)
            try:
                st = pp.lstat()
            except OSError:
                continue
            items.append(self._decorate({"name": pp.name, "path": str(pp), "isDir": pp.is_dir() and not pp.is_symlink(),
                                         "size": st.st_size, "mtime": st.st_mtime}))
        self._eigenschaften(items)

    def _eigenschaften(self, sel):
        if not sel:
            return
        item = sel[0]
        p = Path(item["path"])
        mode = -1
        try:
            st = p.lstat()
            changed = fsops.format_date(st.st_mtime)
            if len(sel) == 1 and not p.is_symlink():
                mode = st.st_mode & 0o777
        except OSError:
            changed = ""
        owner, group = "", ""
        if len(sel) == 1:
            try:
                import grp
                import pwd
                st2 = p.lstat()
                owner = pwd.getpwuid(st2.st_uid).pw_name
                group = grp.getgrgid(st2.st_gid).gr_name
            except (OSError, KeyError, ImportError):
                pass
        info = {"name": item["name"] if len(sel) == 1 else f"{len(sel)} Elemente",
                "owner": owner, "group": group, "single": len(sel) == 1,
                "type": item["typeName"] if len(sel) == 1 else tr("Mehrere"),
                "location": self._kurzer_ort(p.parent), "changed": changed if len(sel) == 1 else "",
                "size": tr("wird berechnet …"), "tint": item["tint"], "ext": item["ext"], "isDir": item["isDir"],
                "path": str(p), "mode": mode}
        self.propertiesReady.emit(info)
        paths = [i["path"] for i in sel]

        # Auf dem Gibeon Server zeigt SMB keine echten Rechte – dort beim Server Center nachfragen
        server = self._gibeon_ort(str(p)) if len(sel) == 1 and mode >= 0 else None
        if server:
            info["mode"] = -1          # erst zeigen, wenn die echten Rechte da sind

        def work():
            if server:
                try:
                    from creative_shell import gibeon_server
                    r = gibeon_server.rechte(str(p))
                    info["mode"] = int(r.get("modus", ""), 8)
                    info["owner"] = r.get("besitzer", "")
                except Exception as e:  # noqa: BLE001 – ohne Rechte zeigen, statt gar nichts
                    info["modeHint"] = str(e)
                self.propertiesReady.emit(dict(info))
            total, count = 0, 0
            for path in paths:
                pp = Path(path)
                if pp.is_dir() and not pp.is_symlink():
                    t, c, _ = fsops.folder_size(pp)
                    total += t
                    count += c
                else:
                    try:
                        total += pp.lstat().st_size
                    except OSError:
                        pass
                    count += 1
            text = fsops.format_size(total)
            if count > 1 or any(Path(x).is_dir() for x in paths):
                text += f" · {count} {'Datei' if count == 1 else 'Dateien'}"
            elif total >= 1024:                 # eine Datei: genaue Größe dazu, z. B. „4,2 MB (4 381 902 Byte)“
                text += " (" + f"{total:,}".replace(",", "\u202f") + " Byte)"
            info2 = dict(info)
            info2["size"] = text
            self.propertiesReady.emit(info2)

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _kurzer_ort(ordner):
        """Ort zum Anzeigen: der persönliche Ordner als „~“ (z. B. ~/Bilder/Urlaub)."""
        text, heim = str(ordner), str(Path.home())
        if text == heim:
            return "~"
        return "~" + text[len(heim):] if text.startswith(heim + "/") else text

    @Slot(str)
    def copyPath(self, path):
        """Pfad als Text in die Zwischenablage (Eigenschaften › Pfad kopieren)."""
        if path:
            self._clipboard.setText(path)
            self._show_toast(tr("Pfad kopiert"))

    @Slot(str)
    def showInFolder(self, path):
        """Zum Ordner der Datei springen und sie dort auswählen (Eigenschaften › Ordner öffnen)."""
        p = Path(path)
        if not p.parent.is_dir():
            return
        self.navigate(str(p.parent))
        for row, eintrag in enumerate(self.files.rows()):
            if eintrag.get("path") == str(p):
                self.select(row, "single")
                break

    @staticmethod
    def _gibeon_ort(path):
        try:
            from creative_shell import gibeon_server
            return gibeon_server.ort_in_freigabe(path)
        except Exception:  # noqa: BLE001
            return None

    @Slot(str, int, result=bool)
    def setPermissions(self, path, mode):
        """Rechte setzen (Eigenschaften › Rechte) – lokal, auf USB-Sticks, auf SFTP-Servern und auf dem
        Gibeon Server (dort über das Server Center, weil SMB keine Linux-Rechte kennt)."""
        if self._gibeon_ort(path):
            try:
                from creative_shell import gibeon_server
                gibeon_server.rechte(path, f"{mode & 0o777:03o}")
            except Exception as e:  # noqa: BLE001
                self._show_toast(str(e))
                return False
            self._show_toast(tr("Rechte für „{v0}“ gesetzt ({v1}).", v0=Path(path).name, v1=f"{mode & 0o777:03o}"))
            self.refresh()
            return True
        try:
            os.chmod(path, mode & 0o777)
        except PermissionError:
            self._show_toast(tr("Dafür fehlen die Berechtigungen."))
            return False
        except OSError as e:
            if e.errno in (errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS):
                self._show_toast(tr("Hier lassen sich keine Rechte setzen – bei FTP-Servern geht das nur mit SFTP."))
            else:
                self._show_toast(self._friendly(e))
            return False
        self._show_toast(tr("Rechte für „{v0}“ gesetzt ({v1}).", v0=Path(path).name, v1=f"{mode & 0o777:03o}"))
        self.refresh()
        return True

    # ---- Laufwerke ------------------------------------------------------------
    _server_stand = 0.0

    def _server_auffrischen(self):
        """Freigaben-Liste des Gibeon Servers im Hintergrund neu holen (höchstens alle 2 Minuten):
        Freigaben, die erst nach dem Koppeln dazukamen – etwa „www“ mit den Webseiten –, stehen so
        ohne Umweg über die Systemsteuerung links im Dateibrowser."""
        import time
        if time.monotonic() - FileManager._server_stand < 120:
            return
        FileManager._server_stand = time.monotonic()

        def work():
            try:
                from creative_shell import gibeon_server
                v = gibeon_server.verbindung()
                if not v:
                    return
                vorher = v.get("freigaben", [])
                nachher = gibeon_server.aktualisieren()
            except Exception:  # noqa: BLE001 – Server aus, Passwort geändert …: alte Liste bleibt
                return
            if list(nachher or []) != list(vorher):
                QTimer.singleShot(0, self, self._load_drives)

        threading.Thread(target=work, daemon=True).start()

    def _load_drives(self):
        self._server_auffrischen()

        def work():
            try:
                drives = fsops.list_drives()
            except Exception:
                drives = []
            QTimer.singleShot(0, self, lambda: self._set_drives(drives))

        threading.Thread(target=work, daemon=True).start()

    def _set_drives(self, drives):
        out = []
        namen = fsops.laufwerknamen()
        for d in drives:
            d = {**d, "original": d["name"]}
            if d.get("key") in namen:
                d["name"] = namen[d["key"]]
            size, used = d.get("size"), d.get("used")
            if d["mounted"] and size and (d.get("free") is not None or used is not None):
                free = d.get("free", max(0, size - used)) if used is not None else d["free"]
                info = tr("{v0} frei von {v1}", v0=fsops.format_size(free), v1=fsops.format_size(size))
                frac = max(0, min(1, (used or 0) / size))
            elif d.get("unformatted"):
                info = tr("{v0} · nicht lesbar – zum Einrichten anklicken", v0=fsops.format_size(size)) if size else tr("Nicht lesbar – zum Einrichten anklicken")
                frac = 0
            elif d["mounted"]:
                info = tr("Speicherbelegung nicht verfügbar")
                frac = 0
            else:
                info = tr("Nicht verbunden – zum Öffnen anklicken")
                frac = 0
            out.append({**d, "info": info, "usedFraction": frac})
        cloud = fsops.google_drive_path()
        if cloud and (Path.home() / ".config/creative-drive/rclone.conf").is_file():
            try:
                mounted = cloud.is_mount()
            except OSError:
                mounted = False
            out.append({"name": "Google Drive", "tag": "Cloud", "system": False,
                        "removable": False, "mounted": mounted, "mountPath": str(cloud),
                        "device": "", "cloud": True, "usedFraction": 0,
                        "info": tr("Online-Speicher") if mounted else tr("Zum Einbinden anklicken")})
        out += self._server_drives()
        out += self._remote_drives()
        if out != self._drives:
            self._drives = out
            self.drivesChanged.emit()

    @staticmethod
    def _server_drives():
        """Freigaben von Gibeon OS Server (Systemsteuerung › Gibeon Server) – links unter den Laufwerken."""
        try:
            from creative_shell import gibeon_server
        except ImportError:
            return []
        v = gibeon_server.verbindung()
        out = []
        # ausgeblendet in der Systemsteuerung › Gibeon Server; Systemfreigabe „gibeonosserver“ nie;
        # eigene Namen (Rechtsklick › Umbenennen) gelten nur hier und nur für dieses Konto
        for share, name in gibeon_server.sichtbare_freigaben(v):
            mount = gibeon_server.pfad(share, v["host"]) or ""
            out.append({"name": name, "share": share, "tag": "Gibeon Server", "system": False, "removable": False,
                        "mounted": bool(mount), "mountPath": mount, "device": "", "server": True,
                        "gibeon": True, "usedFraction": 0,
                        "info": tr("Freigabe „{share}“ auf {host}", share=share, host=v["host"]) if mount
                        else tr("Zum Öffnen anklicken")})
        return out

    @Slot(str, str)
    def renameServerShare(self, share, name):
        """Rechtsklick › Umbenennen: nur der eigene Anzeigename der Verknüpfung (der Server bleibt, wie er ist)."""
        try:
            from creative_shell import gibeon_server
            gibeon_server.umbenennen(share, name)
        except (ImportError, OSError) as e:
            self._show_toast(str(e))
            return
        self._load_drives()

    @Slot(str, str)
    def renameDrive(self, key, name):
        """Rechtsklick › Umbenennen: eigener Name nur im Dateibrowser und nur für dieses Konto –
        die Bezeichnung auf der Festplatte und das System bleiben unverändert."""
        try:
            fsops.laufwerk_umbenennen(key, name)
        except OSError as e:
            self._show_toast(self._friendly(e))
            return
        self._load_drives()

    @Slot(str)
    def hideServerShares(self, _share=""):
        """Rechtsklick › Ausblenden: Gibeon-Server-Freigaben nicht mehr im Dateibrowser zeigen."""
        try:
            from creative_shell import gibeon_server
            gibeon_server.setze_anzeigen(False)
        except (ImportError, OSError):
            return
        self._show_toast(tr("Ausgeblendet – wieder einschalten unter Systemsteuerung › Gibeon Server."))
        self._load_drives()

    @staticmethod
    def _remote_drives():
        """Eigene Server-Verknüpfungen (FTP, FTPS, SFTP) – unter „Geräte“ wie ein Laufwerk."""
        out = []
        for v in serververbindungen.laden():
            mount = serververbindungen.pfad(v) or ""
            out.append({"name": v["name"], "tag": serververbindungen.NAMEN[v["protokoll"]], "system": False,
                        "removable": False, "mounted": bool(mount), "mountPath": mount, "device": "",
                        "server": True, "remote": True, "id": v["id"], "usedFraction": 0,
                        "info": serververbindungen.beschreibung(v) if mount
                        else tr("{v0} · zum Verbinden anklicken", v0=serververbindungen.beschreibung(v))})
        return out

    @Slot(str, str, str, int, str, str, str)
    def addServer(self, name, protokoll, host, port, benutzer, passwort, ordner):
        """„Server hinzufügen“: erst verbinden, nur bei Erfolg speichern – so landen keine
        Verknüpfungen mit Tippfehlern unter „Geräte“."""
        try:
            v = serververbindungen.pruefen(name, protokoll, host, port, benutzer, ordner)
        except serververbindungen.VerbindungsFehler as e:
            self.serverResult.emit(False, str(e))
            return

        def work():
            ziel, fehler = "", ""
            try:
                ziel = serververbindungen.einhaengen(v, passwort)
                serververbindungen.passwort_speichern(v, passwort)
                serververbindungen.hinzufuegen(v)
            except serververbindungen.VerbindungsFehler as e:
                fehler = str(e)
            except Exception as e:  # noqa: BLE001
                fehler = str(e)
            if fehler and ziel:
                serververbindungen.aushaengen(v)
                ziel = ""

            def fertig():
                self.serverResult.emit(not fehler, fehler)
                self._load_drives()
                if ziel:
                    self._show_toast(tr("„{v0}“ ist verbunden.", v0=v["name"]))
                    self.navigate(ziel)
            QTimer.singleShot(0, self, fertig)

        threading.Thread(target=work, daemon=True).start()

    @Slot(str)
    def removeServer(self, vid):
        v = serververbindungen.finden(vid)
        if not v:
            return
        if self._page == "folder":
            mount = serververbindungen.pfad(v)
            if mount and self._path.startswith(mount):
                self.openPage("pc")
        serververbindungen.entfernen(vid)
        self._show_toast(tr("Die Verknüpfung „{v0}“ wurde entfernt.", v0=v["name"]))
        self._load_drives()

    @Slot(str)
    def openLink(self, link):
        """ftp://-, ftps://- oder sftp://-Link: gespeicherten Server öffnen, sonst „Server hinzufügen“."""
        v, felder = serververbindungen.zu_link(link)
        if v:
            self._open_remote(v)
        elif felder:
            self.serverLinkRequested.emit(felder)

    def _open_remote(self, v):
        self._show_toast(tr("Verbinde mit „{v0}“ …", v0=v["name"]))

        def work():
            try:
                ziel, fehler = serververbindungen.einhaengen(v), ""
            except serververbindungen.VerbindungsFehler as e:
                ziel, fehler = "", str(e)
            except Exception as e:  # noqa: BLE001
                ziel, fehler = "", str(e)

            def fertig():
                if ziel:
                    self._clear_toast()
                    self.navigate(ziel)
                else:
                    self._show_toast(fehler)
                self._load_drives()
            QTimer.singleShot(0, self, fertig)

        threading.Thread(target=work, daemon=True).start()

    @Slot(int)
    def openDrive(self, index):
        if not 0 <= index < len(self._drives):
            return
        d = self._drives[index]
        if d.get("cloud"):
            mount = fsops.google_drive_path()
            try:
                if mount and mount.is_mount():
                    self.navigate(str(mount))
                else:
                    subprocess.Popen(["creative-settings", "--page", "google-drive"])
            except OSError:
                self._show_toast(tr("Google Drive ist nicht erreichbar."))
            return
        if d.get("remote"):
            v = serververbindungen.finden(d["id"])
            if v:
                self._open_remote(v)
            return
        if d.get("server"):
            self._open_server_share(d.get("share", d["name"]))
            return
        if d.get("unformatted"):
            subprocess.Popen(["creative-settings", "--page", "drives"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._show_toast(tr("„{v0}“ hat kein lesbares Dateisystem – in der Systemsteuerung einrichten.", v0=d['name']))
            return
        if d["system"]:
            self.navigate(str(fsops.HOME))
        elif d["mounted"]:
            self.navigate(d["mountPath"])
        else:
            r = subprocess.run(["udisksctl", "mount", "-b", d["device"]], capture_output=True, text=True)
            if r.returncode == 0 and " at " in r.stdout:
                self.navigate(r.stdout.strip().split(" at ", 1)[1].rstrip("."))
                self._load_drives()
            else:
                self._show_toast(tr("Laufwerk konnte nicht geöffnet werden."))

    def _open_server_share(self, name):
        """Freigabe im Hintergrund einhängen (gio mount) und dann öffnen."""
        from creative_shell import gibeon_server
        self._show_toast(tr("Verbinde mit „{v0}“ …", v0=name))

        def work():
            try:
                ziel, fehler = gibeon_server.einhaengen(name), ""
            except gibeon_server.ServerFehler as e:
                ziel, fehler = "", str(e)
            except Exception as e:  # noqa: BLE001
                ziel, fehler = "", str(e)

            def fertig():
                if ziel:
                    self._clear_toast()
                    self.navigate(ziel)
                else:
                    self._show_toast(fehler)
                self._load_drives()
            QTimer.singleShot(0, self, fertig)

        threading.Thread(target=work, daemon=True).start()

    @Slot(int)
    def ejectDrive(self, index):
        if not 0 <= index < len(self._drives):
            return
        d = self._drives[index]
        if d.get("remote"):
            if self._page == "folder" and d["mountPath"] and self._path.startswith(d["mountPath"]):
                self.openPage("pc")
            v = serververbindungen.finden(d["id"])
            ok = serververbindungen.aushaengen(v) if v else True
            self._show_toast(tr("„{v0}“ ist getrennt.", v0=d['name']) if ok
                             else tr("„{v0}“ wird noch benutzt – bitte offene Dateien schließen.", v0=d['name']))
            self._load_drives()
            return
        if d.get("server"):
            if self._page == "folder" and d["mountPath"] and self._path.startswith(d["mountPath"]):
                self.openPage("pc")
            from creative_shell import gibeon_server
            ok = gibeon_server.aushaengen(d.get("share", d["name"]))
            self._show_toast(tr("„{v0}“ ist getrennt.", v0=d['name']) if ok
                             else tr("„{v0}“ wird noch benutzt – bitte offene Dateien schließen.", v0=d['name']))
            self._load_drives()
            return
        if self._page == "folder" and d["mountPath"] and self._path.startswith(d["mountPath"]):
            self.openPage("pc")
        ok = False
        if d["mountPath"] and shutil.which("gio"):
            ok = subprocess.run(["gio", "mount", "-e", d["mountPath"]], capture_output=True).returncode == 0
        if not ok:
            ok = subprocess.run(["udisksctl", "unmount", "-b", d["device"]], capture_output=True).returncode == 0
        self._show_toast(tr("„{v0}“ kann jetzt sicher entfernt werden.", v0=d['name']) if ok
                         else tr("„{v0}“ wird noch benutzt – bitte offene Dateien schließen.", v0=d['name']))
        self._load_drives()

    # ---- Hinweise ---------------------------------------------------------------
    def _show_toast(self, text, undo=False):
        self._toast, self._toast_undo = text, undo and self._undo is not None
        self._toast_timer.start()
        self.toastChanged.emit()

    def _clear_toast(self):
        self._toast, self._toast_undo = "", False
        self.toastChanged.emit()

    @staticmethod
    def _friendly(exc):
        if isinstance(exc, PermissionError):
            return tr("Dafür fehlen die Berechtigungen.")
        if isinstance(exc, FileNotFoundError):
            return tr("Die Datei gibt es nicht mehr.")
        if isinstance(exc, ValueError):
            return str(exc)
        if isinstance(exc, OSError) and exc.errno == 28:
            return tr("Auf dem Laufwerk ist nicht genug Platz.")
        return str(getattr(exc, "strerror", None) or exc)

    # ---- Eigenschaften für QML --------------------------------------------------
    def _crumbs(self):
        if self._page == "pc":
            return [{"name": tr("Dieser PC"), "path": ""}]
        if self._page == "trash":
            return [{"name": tr("Papierkorb"), "path": ""}]
        p = Path(self._path)
        home = fsops.HOME
        crumbs = []
        if p == home or home in p.parents:
            crumbs.append({"name": "Persönlicher Ordner", "path": str(home)})
            for part in p.relative_to(home).parts:
                crumbs.append({"name": part, "path": str(Path(crumbs[-1]["path"]) / part)})
        else:
            acc = Path(p.anchor)
            crumbs.append({"name": tr("Dieser PC"), "path": ""})
            for part in p.parts[1:]:
                acc = acc / part
                crumbs.append({"name": part, "path": str(acc)})
        return crumbs

    def _status(self):
        n = len(self.files.rows())
        sel = self.files.selected()
        text = f"{n} {'Element' if n == 1 else 'Elemente'}"
        if sel:
            text += tr(" · {v0} ausgewählt", v0=len(sel))
            sizes = [i for i in sel if not i["isDir"]]
            if len(sel) == 1 and sizes:
                text += f" ({sel[0]['sizeText']})"
        return text

    # ---- Freier Speicher des aktuellen Ordners (Fußzeile) ------------------------
    # Im Hintergrund: auf Netz-Freigaben kann statvfs hängen, das Fenster darf das nicht.
    def _speicher_holen(self):
        path = self._path if self._page == "folder" and not fsops.is_google_drive(self._path) else ""
        if not path:
            self._speicher_setzen(("", {}))
            return

        def lesen():
            try:
                du = shutil.disk_usage(path)
                info = {"frei": fsops.format_size(du.free), "gesamt": fsops.format_size(du.total),
                        "anteil": (du.total - du.free) / du.total if du.total else 0.0}
            except OSError:
                info = {}
            self._speicherFertig.emit((path, info))

        threading.Thread(target=lesen, daemon=True).start()

    @Slot(object)
    def _speicher_setzen(self, ergebnis):
        path, info = ergebnis
        if path and path != self._path:
            return  # inzwischen woanders
        self._speicher = info
        self.speicherChanged.emit()

    def _auswahl_info(self):
        sel = self.files.selected()
        if len(sel) != 1:
            return {}
        i = sel[0]
        return {k: i.get(k, "") for k in ("name", "path", "isDir", "typeName", "sizeText", "dateText", "tint", "ext")}

    def _set_view(self, v):
        if v in ("list", "tiles") and v != self._view:
            self._view = v
            self.changed.emit()

    # Die Liste muss als Qt-Eigenschaft sichtbar sein, sonst sieht QML sie nicht
    files = Property(QObject, lambda self: self._files, constant=True)
    page = Property(str, lambda self: self._page, notify=changed)
    currentPath = Property(str, lambda self: self._path, notify=changed)
    crumbs = Property("QVariantList", _crumbs, notify=changed)
    canBack = Property(bool, lambda self: self._pos > 0, notify=changed)
    canForward = Property(bool, lambda self: self._pos < len(self._history) - 1, notify=changed)
    canUp = Property(bool, lambda self: self._page == "folder", notify=changed)
    canPaste = Property(bool, lambda self: self._page == "folder" and bool(self._clipboard_files()[0]), notify=changed)
    view = Property(str, lambda self: self._view, _set_view, notify=changed)
    quickPlaces = Property("QVariantList", lambda self: self._quick, constant=True)
    drives = Property("QVariantList", lambda self: self._drives, notify=drivesChanged)
    status = Property(str, _status, notify=selectionChanged)
    selectedInfo = Property("QVariantMap", _auswahl_info, notify=selectionChanged)
    speicher = Property("QVariantMap", lambda self: self._speicher, notify=speicherChanged)
    selectedCount = Property(int, lambda self: len(self.files.selected()), notify=selectionChanged)
    selectionUris = Property(str, _selection_uris, notify=selectionChanged)
    selectedName = Property(str, lambda self: (self.files.selected() or [{"name": ""}])[0]["name"],
                            notify=selectionChanged)
    toast = Property(str, lambda self: self._toast, notify=toastChanged)
    toastCanUndo = Property(bool, lambda self: self._toast_undo, notify=toastChanged)
    busy = Property(bool, lambda self: self._busy, notify=busyChanged)
    busyText = Property(str, lambda self: self._busy_text, notify=busyChanged)
    homePath = Property(str, lambda self: str(fsops.HOME), constant=True)
