"""Cut – Videoschnitt für Gibeon OS auf der Kdenlive-Engine (MLT).

Links die Ablage (Medien, Effekte, Übergänge, Titel), in der Mitte ein großer Monitor, rechts die
Eigenschaften, unten die Mehrspur-Zeitleiste. Start: `creative-cut [Projekt.cutp | Mediendateien …]`.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import copy
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QProcess, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QActionGroup, QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QMenu, QMenuBar, QMessageBox, QProgressBar, QPushButton, QSlider, QSplitter,
    QToolButton, QVBoxLayout, QWidget,
)
try:  # Gibeon-Dialoge statt der Qt-Standarddialoge
    from creative_dialogs import QFileDialog, QMessageBox  # noqa: F811
except ImportError:
    pass

from . import catalog, engine, media
from .inspector import Inspector
from .model import Clip, EffectInst, History, Project, SUFFIX, new_id
from .monitor import Monitor
from .panels import Library
from .player import Preview
from .style import ICONS, STYLE, icon
from .timeline import Timeline, timecode, validate_transitions

PRESETS = (
    ("1080p30", tr("Full HD 1920×1080 · 30 Bilder/s"), 1920, 1080, 30, 1),
    ("1080p25", tr("Full HD 1920×1080 · 25 Bilder/s"), 1920, 1080, 25, 1),
    ("1080p60", tr("Full HD 1920×1080 · 60 Bilder/s"), 1920, 1080, 60, 1),
    ("2160p30", tr("4K 3840×2160 · 30 Bilder/s"), 3840, 2160, 30, 1),
    ("2160p60", tr("4K 3840×2160 · 60 Bilder/s"), 3840, 2160, 60, 1),
    ("720p30", tr("HD 1280×720 · 30 Bilder/s"), 1280, 720, 30, 1),
    ("hochkant", tr("Hochkant 1080×1920 · 30 Bilder/s (Shorts, Reels, TikTok)"), 1080, 1920, 30, 1),
    ("quadrat", tr("Quadrat 1080×1080 · 30 Bilder/s"), 1080, 1080, 30, 1),
)
EXPORT_SIZES = ((0, tr("Wie das Projekt")), (2160, "2160p (4K)"), (1440, "1440p"), (1080, "1080p"), (720, "720p"), (480, "480p"))


def data_dir():
    d = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "creative-cut"
    d.mkdir(parents=True, exist_ok=True)
    return d


class CutWindow(QMainWindow):
    def __init__(self, selftest=False):
        super().__init__()
        self.selftest = selftest
        self.project = Project.new()
        self.path = None
        self.modified = False
        self.history = History()
        self._merge, self._merge_time = None, 0.0
        self.pos = 0
        self.selected = []
        self.tool = "select"
        self.snap = True
        self.strips, self.thumbs, self.waves = {}, {}, {}
        self.clipboard = []
        self.monitor_mode = "timeline"
        self.source = None            # MediaItem im Quell-Modus
        self.source_pos = 0
        self.mark_in = self.mark_out = None
        self.quality = 2
        self.export_proc = None
        self.resize(1480, 920)
        self.setAcceptDrops(True)
        self.setWindowIcon(QIcon.fromTheme("creative-cut"))
        self.worker = media.Worker()
        self.worker.probed.connect(self.on_probed)
        self.worker.thumbReady.connect(self.on_thumb)
        self.worker.stripReady.connect(self.on_strip)
        self.worker.waveReady.connect(self.on_wave)
        self.worker.proxyProgress.connect(self.on_proxy)
        self._pending_imports = 0
        self.preview = Preview()
        self.preview.frame.connect(self.on_frame)
        self.preview.stateChanged.connect(self.on_play_state)
        self.preview.ended.connect(lambda: self.monitor.set_playing(False))
        self.reload_timer = QTimer(self, singleShot=True, interval=90)
        self.reload_timer.timeout.connect(lambda: self.preview.load(self.project, self.project.use_proxies))
        self.autosave_timer = QTimer(self, singleShot=True, interval=4000)
        self.autosave_timer.timeout.connect(self.autosave)
        self.build_ui()
        self.build_menus()
        self.build_shortcuts()
        self.after_change(reload=True)
        QTimer.singleShot(400, self.update_preview_size)

    # ---- Aufbau ----------------------------------------------------------------------------
    def build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        # Kopfzeile: Logo, Menüs, Projektname, Exportieren
        header = QWidget()
        header.setObjectName("header")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 12, 0)
        logo = QLabel()
        logo.setPixmap(icon(ICONS["razor"], 18, "#ffffff", 2.2).pixmap(18, 18))
        logo.setFixedSize(28, 28)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("QLabel { background: #8fb3ff; border-radius: 8px; }")
        hl.addWidget(logo)
        name = QLabel("Cut")
        name.setStyleSheet("QLabel { font-weight: bold; font-size: 14px; }")
        hl.addWidget(name)
        self.menubar = QMenuBar()
        hl.addWidget(self.menubar)
        hl.addStretch(1)
        self.title_label = QLabel()
        self.title_label.setObjectName("muted")
        hl.addWidget(self.title_label)
        hl.addStretch(1)
        self.toast = QLabel("")
        self.toast.setObjectName("hint")
        hl.addWidget(self.toast)
        self.toast_timer = QTimer(self, singleShot=True, interval=4000)
        self.toast_timer.timeout.connect(lambda: self.toast.setText(""))
        exp = QPushButton(tr("Exportieren"))
        exp.setObjectName("primary")
        exp.setIcon(icon(ICONS["export"], 15, "#12151b"))
        exp.clicked.connect(self.export_dialog)
        hl.addWidget(exp)
        outer.addWidget(header)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(8, 8, 8, 8)
        bl.setSpacing(8)
        outer.addWidget(body, 1)
        self.vsplit = QSplitter(Qt.Orientation.Vertical)
        self.vsplit.setChildrenCollapsible(False)
        bl.addWidget(self.vsplit)
        self.hsplit = QSplitter(Qt.Orientation.Horizontal)
        self.hsplit.setChildrenCollapsible(False)
        self.library = Library()
        self.library.importRequested.connect(self.import_dialog)
        self.library.mediaActivated.connect(self.open_source)
        self.library.mediaToTimeline.connect(lambda mid: self.add_media_clip(mid, None, self.pos))
        self.library.proxyRequested.connect(self.make_proxy)
        self.library.mediaRemove.connect(self.remove_media)
        self.library.effectActivated.connect(lambda key: self.add_effect(self.selected[0], key) if self.selected
                                             else self.say(tr("Wähle zuerst einen Clip aus.")))
        self.library.transitionActivated.connect(lambda key: self.add_transition(self.selected[0], key) if self.selected
                                                 else self.say(tr("Wähle zuerst den hinteren Clip aus.")))
        self.library.titleActivated.connect(lambda key: self.add_title(key, None, self.pos))
        self.library.setMinimumWidth(280)
        self.monitor = Monitor()
        self.monitor.seekRequested.connect(self.monitor_seek)
        self.monitor.playToggled.connect(self.toggle_play)
        self.monitor.stepRequested.connect(self.step)
        self.monitor.jumpRequested.connect(lambda w: self.monitor_seek(0 if w == "start" else 10 ** 9))
        self.monitor.markIn.connect(self.set_mark_in)
        self.monitor.markOut.connect(self.set_mark_out)
        self.monitor.insertSource.connect(self.insert_source)
        self.monitor.modeChanged.connect(self.set_monitor_mode)
        self.monitor.qualityChanged.connect(self.set_quality)
        self.monitor.fullscreen.connect(self.toggle_monitor_fullscreen)
        self.monitor.screen.resized.connect(lambda _s: self.update_preview_size())
        self.inspector = Inspector(self)
        self.hsplit.addWidget(self.library)
        self.hsplit.addWidget(self.monitor)
        self.hsplit.addWidget(self.inspector)
        self.hsplit.setSizes([320, 780, 380])
        self.hsplit.setStretchFactor(1, 1)
        self.vsplit.addWidget(self.hsplit)
        # Zeitleiste mit Werkzeugleiste
        tlframe = QFrame()
        tlframe.setObjectName("panel")
        tl = QVBoxLayout(tlframe)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        tl.addWidget(self.build_timeline_bar())
        self.timeline = Timeline(self)
        tl.addWidget(self.timeline, 1)
        self.vsplit.addWidget(tlframe)
        self.vsplit.setSizes([520, 360])
        self.vsplit.setStretchFactor(0, 1)

    def build_timeline_bar(self):
        bar = QWidget()
        bar.setFixedHeight(42)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(4)
        self.tool_buttons = {}
        for key, tip in (("select", tr("Auswahl (V)")), ("razor", tr("Rasierklinge (X)")), ("slip", tr("Inhalt verschieben – Slip (Y)"))):
            b = QToolButton()
            b.setCheckable(True)
            b.setIcon(icon(ICONS[key], 17))
            b.setIconSize(QSize(17, 17))
            b.setFixedSize(34, 30)
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.clicked.connect(lambda _c=False, k=key: self.set_tool(k))
            lay.addWidget(b)
            self.tool_buttons[key] = b
        self.tool_buttons["select"].setChecked(True)
        lay.addSpacing(6)
        self.snap_btn = QPushButton(tr("Einrasten"))
        self.snap_btn.setCheckable(True)
        self.snap_btn.setChecked(True)
        self.snap_btn.setIcon(icon(ICONS["magnet"], 14, "#8fb3ff"))
        self.snap_btn.setToolTip(tr("Clips rasten an Kanten, Abspielkopf und Markern ein (N)"))
        self.snap_btn.toggled.connect(lambda on: setattr(self, "snap", on))
        lay.addWidget(self.snap_btn)
        lay.addSpacing(10)
        for key, tip, fn in (("undo", tr("Rückgängig (Strg+Z)"), lambda: self.undo(True)),
                             ("redo", tr("Wiederholen (Strg+Umschalt+Z)"), lambda: self.undo(False)),
                             ("razor", tr("Am Abspielkopf teilen (S)"), self.split_playhead),
                             ("trash", tr("Löschen (Entf)"), lambda: self.delete_selected(False)),
                             ("marker", tr("Marker setzen (M)"), self.add_marker)):
            b = QToolButton()
            b.setIcon(icon(ICONS[key], 16))
            b.setFixedSize(32, 30)
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.clicked.connect(fn)
            lay.addWidget(b)
        lay.addStretch(1)
        for key, tip, fn in (("zoomout", tr("Verkleinern (−)"), lambda: self.zoom(0.75)),):
            b = QToolButton()
            b.setIcon(icon(ICONS[key], 16))
            b.setToolTip(tip)
            b.clicked.connect(fn)
            lay.addWidget(b)
        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(0, 1000)
        self.zoom_slider.setFixedWidth(140)
        self.zoom_slider.setAccessibleName(tr("Zoom der Zeitleiste"))
        self.zoom_slider.valueChanged.connect(self._zoom_from_slider)
        lay.addWidget(self.zoom_slider)
        b = QToolButton()
        b.setIcon(icon(ICONS["zoomin"], 16))
        b.setToolTip(tr("Vergrößern (+)"))
        b.clicked.connect(lambda: self.zoom(1.33))
        lay.addWidget(b)
        fit = QPushButton(tr("Einpassen"))
        fit.setToolTip(tr("Ganze Zeitleiste zeigen (Z)"))
        fit.clicked.connect(lambda: self.timeline.view.fit())
        lay.addWidget(fit)
        return bar

    def build_menus(self):
        mb = self.menubar
        std = QKeySequence.StandardKey
        file = mb.addMenu(tr("Datei"))
        file.addAction(tr("Neues Projekt …"), self.new_project, std.New)
        file.addAction(tr("Projekt öffnen …"), self.open_dialog, std.Open)
        file.addAction(tr("Speichern"), self.save, std.Save)
        file.addAction(tr("Speichern unter …"), self.save_as, std.SaveAs)
        file.addSeparator()
        file.addAction(tr("Medien importieren …"), self.import_dialog, QKeySequence("Ctrl+I"))
        file.addAction(tr("Exportieren …"), self.export_dialog, QKeySequence("Ctrl+E"))
        file.addSeparator()
        file.addAction(tr("Beenden"), self.close, std.Quit)
        edit = mb.addMenu(tr("Bearbeiten"))
        self.undo_action = edit.addAction(tr("Rückgängig"), lambda: self.undo(True), std.Undo)
        self.redo_action = edit.addAction(tr("Wiederholen"), lambda: self.undo(False), QKeySequence("Ctrl+Shift+Z"))
        edit.addSeparator()
        edit.addAction(tr("Ausschneiden"), lambda: (self.copy_clips(), self.delete_selected(False)), std.Cut)
        edit.addAction(tr("Kopieren"), self.copy_clips, std.Copy)
        edit.addAction(tr("Einfügen"), self.paste_clips, std.Paste)
        edit.addAction(tr("Löschen"), lambda: self.delete_selected(False), QKeySequence("Delete"))
        edit.addAction(tr("Löschen und Lücke schließen"), lambda: self.delete_selected(True), QKeySequence("Shift+Delete"))
        edit.addSeparator()
        edit.addAction(tr("Alles auswählen"), lambda: self.select([c.id for c in self.project.clips]), std.SelectAll)
        view = mb.addMenu(tr("Ansicht"))
        view.addAction(tr("Zeitleiste einpassen"), lambda: self.timeline.view.fit(), QKeySequence("Z"))
        view.addAction(tr("Zeitleiste vergrößern"), lambda: self.zoom(1.33), QKeySequence("+"))
        view.addAction(tr("Zeitleiste verkleinern"), lambda: self.zoom(0.75), QKeySequence("-"))
        view.addSeparator()
        view.addAction(tr("Monitor im Vollbild"), self.toggle_monitor_fullscreen, QKeySequence("F"))
        proj = mb.addMenu(tr("Projekt"))
        proj.addAction(tr("Projekteinstellungen …"), self.project_settings)
        self.proxy_action = proj.addAction(tr("Proxy-Clips für die Vorschau verwenden"))
        self.proxy_action.setCheckable(True)
        self.proxy_action.setChecked(True)
        self.proxy_action.toggled.connect(lambda on: self.change(tr("Proxy-Clips"), lambda p: setattr(p, "use_proxies", on)))
        proj.addAction(tr("Proxy-Clips für alle großen Videos erstellen"), self.proxies_for_all)
        proj.addSeparator()
        proj.addAction(tr("Videospur hinzufügen"), lambda: self.change(tr("Spur hinzufügen"), lambda p: p.add_track("video")))
        proj.addAction(tr("Tonspur hinzufügen"), lambda: self.change(tr("Spur hinzufügen"), lambda p: p.add_track("audio")))
        clip = mb.addMenu(tr("Clip"))
        clip.addAction(tr("Am Abspielkopf teilen"), self.split_playhead, QKeySequence("S"))
        clip.addAction(tr("Überblenden zum vorherigen Clip"), lambda: self.selected and self.add_transition(self.selected[0], "blende"))
        clip.addAction(tr("Ton abtrennen"), lambda: self.selected and self.detach_audio(self.selected[0]))
        clip.addSeparator()
        clip.addAction(tr("Titel einfügen"), lambda: self.add_title("gross", None, self.pos), QKeySequence("Ctrl+T"))
        clip.addAction(tr("Farbfläche einfügen"), self.add_color_clip)
        tlm = mb.addMenu(tr("Zeitleiste"))
        group = QActionGroup(self)
        self.tool_actions = {}
        for key, label, sc in (("select", tr("Auswahl"), "V"), ("razor", tr("Rasierklinge"), "X"), ("slip", tr("Slip"), "Y")):
            a = tlm.addAction(label, lambda k=key: self.set_tool(k), QKeySequence(sc))
            a.setCheckable(True)
            a.setChecked(key == "select")
            group.addAction(a)
            self.tool_actions[key] = a
        tlm.addSeparator()
        tlm.addAction(tr("Einrasten ein/aus"), lambda: self.snap_btn.toggle(), QKeySequence("N"))
        tlm.addAction(tr("Marker setzen"), self.add_marker, QKeySequence("M"))
        tlm.addAction(tr("Lücke am Abspielkopf schließen"), self.close_gap)
        helpm = mb.addMenu(tr("Hilfe"))
        helpm.addAction(tr("Tastenkürzel"), self.show_shortcuts, QKeySequence("F1"))

    def build_shortcuts(self):
        for keys, fn in ((("Space",), self.toggle_play), (("K",), lambda: self.preview.play(False)),
                         (("L",), lambda: self.shuttle(1)), (("J",), lambda: self.shuttle(-1)),
                         (("Left",), lambda: self.step(-1)), (("Right",), lambda: self.step(1)),
                         (("Shift+Left",), lambda: self.step(-round(self.project.fps))),
                         (("Shift+Right",), lambda: self.step(round(self.project.fps))),
                         (("Home",), lambda: self.monitor_seek(0)), (("End",), lambda: self.monitor_seek(10 ** 9)),
                         (("I",), self.set_mark_in), (("O",), self.set_mark_out),
                         (("Ctrl+B",), self.split_playhead), (("Ctrl+Y",), lambda: self.undo(False)),
                         (("Escape",), self.escape), (("Up",), lambda: self.jump_edit(-1)), (("Down",), lambda: self.jump_edit(1))):
            for k in keys:
                s = QShortcut(QKeySequence(k), self)
                s.setContext(Qt.ShortcutContext.WindowShortcut)
                s.activated.connect(fn)

    # ---- Zustand & Änderungen --------------------------------------------------------------
    def say(self, text):
        self.toast.setText(text)
        self.toast_timer.start()

    def change(self, label, fn, merge=None, reload=True):
        now = time.monotonic()
        if not (merge is not None and merge == self._merge and now - self._merge_time < 1.5):
            self.history.push(self.project, label)
        self._merge, self._merge_time = merge, now
        fn(self.project)
        self.modified = True
        self.after_change(reload=reload)

    def after_change(self, reload=True):
        self.selected = [i for i in self.selected if self.project.clip(i)]
        self.timeline.update()
        self.inspector.refresh()
        self.undo_action.setEnabled(bool(self.history.undo))
        self.redo_action.setEnabled(bool(self.history.redo))
        self.undo_action.setText(tr("Rückgängig: {v0}", v0=self.history.undo[-1][0]) if self.history.undo else tr("Rückgängig"))
        self.redo_action.setText(tr("Wiederholen: {v0}", v0=self.history.redo[-1][0]) if self.history.redo else tr("Wiederholen"))
        name = (Path(self.path).stem if self.path else self.project.name)
        self.title_label.setText(f"{name}{' •' if self.modified else ''}  ·  {self.project.width}×{self.project.height}  ·  "
                                 f"{self.project.fps:g} " + tr("Bilder/s"))
        self.setWindowTitle(f"{name}{' •' if self.modified else ''} – Cut")
        self.monitor.screen.aspect = self.project.width / max(1, self.project.height)
        if self.monitor_mode == "timeline":
            self.monitor.set_position(self.pos, max(1, self.project.duration), self.project.fps)
        if reload:
            self.reload_timer.start()
            if self.modified:
                self.autosave_timer.start()

    def undo(self, back):
        state, label = self.history.step(self.project, back)
        if state is None:
            return
        self.project = state
        self.modified = True
        self.say((tr("Rückgängig: {v0}") if back else tr("Wiederholt: {v0}")).format(v0=label))
        self.after_change()

    def select(self, ids):
        self.selected = list(dict.fromkeys(ids))
        self.timeline.update()
        self.inspector.refresh()

    def set_tool(self, key):
        self.tool = key
        for k, b in self.tool_buttons.items():
            b.setChecked(k == key)
        self.tool_actions[key].setChecked(True)

    def zoom(self, factor):
        self.timeline.view.set_zoom(self.timeline.view.ppf * factor)
        self._sync_zoom_slider()

    def _zoom_from_slider(self, v):
        import math
        ppf = 10 ** (math.log10(0.01) + (math.log10(24) - math.log10(0.01)) * v / 1000)
        if abs(ppf - self.timeline.view.ppf) / ppf > 0.01:
            self.timeline.view.set_zoom(ppf)

    def _sync_zoom_slider(self):
        import math
        v = (math.log10(self.timeline.view.ppf) - math.log10(0.01)) / (math.log10(24) - math.log10(0.01)) * 1000
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(round(v))
        self.zoom_slider.blockSignals(False)

    # ---- Abspielen --------------------------------------------------------------------------
    def seek(self, frame):
        self.pos = max(0, int(frame))
        if self.monitor_mode != "timeline":
            self.set_monitor_mode("timeline")
        self.preview.seek(self.pos, "timeline")
        self.monitor.set_position(self.pos, max(1, self.project.duration), self.project.fps)
        self.timeline.update()
        self.inspector.update_values()

    def monitor_seek(self, frame):
        if self.monitor_mode == "source" and self.source:
            self.source_pos = max(0, min(int(frame), max(1, self.source.duration) - 1))
            self.preview.seek(self.source_pos, "source")
            self.monitor.set_position(self.source_pos, self.source.duration or 1, self.project.fps, self.mark_in, self.mark_out)
        else:
            self.seek(min(frame, max(0, self.project.duration - 1)))

    def step(self, n):
        self.preview.play(False)
        cur = self.source_pos if self.monitor_mode == "source" else self.pos
        self.monitor_seek(cur + n)

    def toggle_play(self):
        if self.preview.playing:
            self.preview.play(False)
        else:
            if self.monitor_mode == "timeline" and self.pos >= self.project.duration - 1:
                self.seek(0)
            self.preview.play(True)

    def shuttle(self, direction):
        s = self.preview.speed if self.preview.playing else 0
        if direction > 0:
            s = 1.0 if s <= 0 else min(8.0, s * 2)
        else:
            s = -1.0 if s >= 0 else max(-8.0, s * 2)
        self.preview.play(True, s)

    def on_play_state(self, playing, _speed):
        self.monitor.set_playing(playing)

    def on_frame(self, img, pos, mode):
        self.monitor.screen.set_image(img)
        if mode == "timeline":
            if self.preview.playing:
                self.pos = pos
                self.timeline.view.ensure_visible(pos)
                self.timeline.update()
            self.monitor.set_position(self.pos, max(1, self.project.duration), self.project.fps)
        else:
            self.source_pos = pos
            self.monitor.set_position(pos, (self.source.duration if self.source else 1) or 1, self.project.fps,
                                      self.mark_in, self.mark_out)

    def set_monitor_mode(self, mode):
        if mode == "source" and self.source is None:
            self.say(tr("Doppelklicke einen Clip in der Ablage, um ihn in der Quelle anzusehen."))
            mode = "timeline"
        self.preview.play(False)
        self.monitor_mode = mode
        self.monitor.set_mode(mode)
        if mode == "timeline":
            self.monitor.caption.setText(tr("Zeitleiste"))
            self.preview.seek(self.pos, "timeline")
            self.monitor.set_position(self.pos, max(1, self.project.duration), self.project.fps)
        else:
            self.monitor.caption.setText(self.source.name)
            self.preview.seek(self.source_pos, "source")

    def open_source(self, mid):
        m = self.project.media_item(mid)
        if m is None:
            return
        self.source = m
        self.source_pos = 0
        self.mark_in = self.mark_out = None
        self.monitor_mode = "source"
        self.monitor.set_mode("source")
        self.monitor.caption.setText(m.name)
        self.preview.show_source(m.proxy if (self.project.use_proxies and m.proxy) else m.path, 0)
        self.monitor.set_position(0, m.duration or 1, self.project.fps)

    def set_mark_in(self):
        if self.monitor_mode == "source":
            self.mark_in = self.source_pos
            if self.mark_out is not None and self.mark_out <= self.mark_in:
                self.mark_out = None
            self.monitor_seek(self.source_pos)

    def set_mark_out(self):
        if self.monitor_mode == "source":
            self.mark_out = self.source_pos + 1
            if self.mark_in is not None and self.mark_in >= self.mark_out:
                self.mark_in = None
            self.monitor_seek(self.source_pos)

    def insert_source(self):
        m = self.source
        if m is None:
            return
        a = self.mark_in or 0
        b = self.mark_out or (m.duration if m.duration else round(self.project.fps * 5))
        track = self.drop_track(m, None)
        if track is None:
            return

        def fn(p):
            c = Clip(new_id(), track.id, self.pos, max(1, b - a), media=m.id, inpoint=a if m.kind != "image" else 0)
            p.make_room(track.id, c.start, c.end)
            p.clips.append(c)
            self.selected = [c.id]
        self.change(tr("Einfügen"), fn)
        self.set_monitor_mode("timeline")
        self.seek(self.pos + max(1, b - a))

    def update_preview_size(self):
        r = self.monitor.screen.frame_rect()
        dpr = self.devicePixelRatioF()
        w = min(r.width() * dpr, self.project.width / self.quality)
        h = w * self.project.height / max(1, self.project.width)
        self.preview.set_size(w, h)

    def set_quality(self, q):
        self.quality = q
        self.update_preview_size()

    def toggle_monitor_fullscreen(self):
        full = not self.library.isHidden()
        for w in (self.library, self.inspector, self.vsplit.widget(1)):
            w.setVisible(not full)
        if full:
            self.showFullScreen()
            self.say(tr("Esc beendet das Vollbild"))
        else:
            self.showNormal()

    def escape(self):
        if self.library.isHidden():
            self.toggle_monitor_fullscreen()
        else:
            self.select([])

    def jump_edit(self, d):
        """Pfeil hoch/runter: zum vorherigen/nächsten Schnitt springen."""
        cuts = sorted({0, self.project.duration} | {c.start for c in self.project.clips} | {c.end for c in self.project.clips})
        target = [x for x in cuts if (x < self.pos if d < 0 else x > self.pos)]
        if target:
            self.seek(target[-1] if d < 0 else target[0])

    # ---- Medien -----------------------------------------------------------------------------
    def import_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Medien importieren"), str(Path.home() / "Videos"), media.FILTER)
        if paths:
            self.import_files(paths)

    def import_files(self, paths):
        known = {m.path for m in self.project.media}
        paths = [str(p) for p in paths if str(p) not in known]
        if not paths:
            return
        self._pending_imports += len(paths)
        self.say(tr("Lese {v0} Datei(en) ein …", v0=len(paths)))
        self.worker.import_files(paths, self.project.fps)

    def on_probed(self, item, error):
        self._pending_imports = max(0, self._pending_imports - 1)
        if item is None:
            self.say(error)
            return
        empty = not self.project.clips and not self.project.media
        if empty and item.kind == "video" and item.width and item.fps:
            fps_num, fps_den = (30000, 1001) if abs(item.fps - 29.97) < 0.01 else (60000, 1001) if abs(item.fps - 59.94) < 0.01 \
                else (round(item.fps), 1)
            if (item.width, item.height, fps_num, fps_den) != (self.project.width, self.project.height,
                                                               self.project.fps_num, self.project.fps_den):
                self.project.width, self.project.height = item.width, item.height
                self.project.fps_num, self.project.fps_den = fps_num, fps_den
                item.duration = max(1, round(item.duration / 30 * self.project.fps)) if fps_num != 30 else item.duration
                self.say(tr("Projekt an das erste Video angepasst: {v0}×{v1}, {v2:g} Bilder/s",
                            v0=item.width, v1=item.height, v2=self.project.fps))
        self.change(tr("Medien importieren"), lambda p: p.media.append(item))
        self.refresh_library()
        self.worker.visuals(item, self.project.fps)
        if media.needs_proxy(item):
            self.make_proxy(item.id)

    def refresh_library(self):
        self.library.set_media(self.project.media, self.thumbs, self.project.fps)

    def on_thumb(self, mid, path):
        self.thumbs[mid] = QPixmap(path)
        self.refresh_library()
        self.timeline.update()

    def on_strip(self, mid, path):
        self.strips[mid] = QPixmap(path)
        self.timeline.update()

    def on_wave(self, mid, peaks):
        self.waves[mid] = peaks
        self.timeline.update()

    def make_proxy(self, mid):
        m = self.project.media_item(mid)
        if m and m.kind == "video":
            self.say(tr("Proxy-Clip für „{v0}“ wird erstellt …", v0=m.name))
            self.worker.make_proxy(m)

    def proxies_for_all(self):
        for m in self.project.media:
            if m.kind == "video" and not m.proxy:
                self.worker.make_proxy(m)

    def on_proxy(self, mid, percent):
        m = self.project.media_item(mid)
        if m is None:
            return
        if percent == -1:
            self.say(tr("Proxy-Clip für „{v0}“ fertig", v0=m.name))
            self.refresh_library()
            self.reload_timer.start()
        elif percent == -2:
            self.say(tr("Proxy-Clip für „{v0}“ fehlgeschlagen", v0=m.name))
        else:
            self.say(tr("Proxy „{v0}“: {v1} %", v0=m.name, v1=percent))

    def remove_media(self, mid):
        used = [c for c in self.project.clips if c.media == mid]
        if used and QMessageBox.question(self, tr("Medium entfernen"), tr("Das Medium wird in {v0} Clip(s) benutzt. Diese Clips werden ebenfalls entfernt.", v0=len(used))) != QMessageBox.StandardButton.Yes:
            return
        self.change(tr("Medium entfernen"), lambda p: (setattr(p, "clips", [c for c in p.clips if c.media != mid]),
                                                      setattr(p, "media", [m for m in p.media if m.id != mid])))
        self.refresh_library()

    # ---- Clips einfügen ---------------------------------------------------------------------
    def default_length(self, m):
        if m.kind == "image" or not m.duration:
            return round(self.project.fps * 5)
        return m.duration

    def drop_track(self, m, t):
        p = self.project
        if m.kind == "audio":
            return t if t is not None and t.kind == "audio" else (p.audio_tracks() or [None])[0]
        if t is not None and t.kind == "video":
            return t
        if t is not None and t.kind == "audio" and m.kind == "video" and m.has_audio:
            return t
        return (p.video_tracks() or [None])[-1]

    def add_media_clip(self, mid, t, frame):
        m = self.project.media_item(mid)
        if m is None:
            return
        track = self.drop_track(m, t)
        if track is None or track.locked:
            self.say(tr("Diese Spur ist gesperrt."))
            return
        first = not self.project.clips

        def fn(p):
            c = Clip(new_id(), track.id, max(0, frame), self.default_length(m), media=m.id)
            p.make_room(track.id, c.start, c.end)
            p.clips.append(c)
            validate_transitions(p)
            self.selected = [c.id]
        self.change(tr("Clip einfügen"), fn)
        if first:
            QTimer.singleShot(50, self.timeline.view.fit)

    def add_title(self, key, track, frame):
        _, _name, values = catalog.TITLE_BY_KEY.get(key, catalog.TITLE_TEMPLATES[0])
        length = round(self.project.fps * 5)
        p = self.project
        if track is None:
            track = next((t for t in p.video_tracks() if not t.locked and p.free_at(t.id, frame, length)), None)

        def fn(pr):
            nonlocal track
            if track is None:
                track = pr.add_track("video")
            c = Clip(new_id(), track.id, frame, length, kind="title", title=dict(values))
            pr.make_room(track.id, c.start, c.end)
            pr.clips.append(c)
            self.selected = [c.id]
        self.change(tr("Titel einfügen"), fn)

    def add_color_clip(self):
        track = (self.project.video_tracks() or [None])[-1]
        if track is None:
            return

        def fn(p):
            c = Clip(new_id(), track.id, self.pos, round(self.project.fps * 5), kind="color", color="#1b1f3a")
            p.make_room(track.id, c.start, c.end)
            p.clips.append(c)
            self.selected = [c.id]
        self.change(tr("Farbfläche einfügen"), fn)

    def add_effect(self, cid, key):
        c = self.project.clip(cid)
        eff = catalog.BY_KEY.get(key)
        if c is None or eff is None:
            return
        track = self.project.track(c.track)
        if track and track.kind == "audio" and not eff.audio:
            self.say(tr("Das ist ein Bildeffekt – auf einer Tonspur wirkt er nicht."))
            return
        self.change(tr("Effekt „{v0}“", v0=eff.name), lambda p: p.clip(cid).effects.append(EffectInst(key)))
        self.select([cid])
        self.say(tr("„{v0}“ hinzugefügt – Einstellungen rechts", v0=eff.name))

    def add_transition(self, cid, key):
        c = self.project.clip(cid)
        if c is None:
            return
        ok = {}

        def fn(p):
            ok["v"] = p.add_transition(p.clip(cid), key, round(self.project.fps))
        self.change(tr("Übergang"), fn)
        if not ok.get("v"):
            self.history.undo.pop()
            self.say(tr("Vor diesem Clip liegt auf der Spur kein anderer Clip."))
        else:
            self.select([cid])

    def set_transition_length(self, cid, length):
        c = self.project.clip(cid)
        if c is None or not c.trans_in:
            return
        key = c.trans_in.get("key", "blende")
        self.change(tr("Übergangsdauer"), lambda p: p.add_transition(p.clip(cid), key, length), merge=("tl", cid))

    def project_remove_transition(self, clip):
        self.project.remove_transition(clip)

    def set_speed(self, cid, speed):
        c = self.project.clip(cid)
        if c is None or abs(speed) < 0.05 or speed == c.speed:
            return

        def fn(p):
            cl = p.clip(cid)
            content = cl.length * abs(cl.speed)
            cl.speed = speed
            cl.length = max(1, min(round(content / abs(speed)), p.max_length(cl)))
            p.make_room(cl.track, cl.start, cl.end, ignore={cl.id})
            validate_transitions(p)
        self.change(tr("Tempo"), fn)

    def detach_audio(self, cid):
        c = self.project.clip(cid)
        m = self.project.media_item(c.media) if c else None
        if not c or not m or not m.has_audio:
            return

        def fn(p):
            cl = p.clip(cid)
            target = next((t for t in p.audio_tracks() if p.free_at(t.id, cl.start, cl.length)), None) or p.add_track("audio")
            a = copy.deepcopy(cl)
            a.id, a.track = new_id(), target.id
            a.effects = [e for e in a.effects if catalog.BY_KEY.get(e.key) and catalog.BY_KEY[e.key].audio]
            a.transform, a.transform_keys, a.trans_in = {}, {}, {}
            p.clips.append(a)
            cl.muted = True
            cl.effects = [e for e in cl.effects if not (catalog.BY_KEY.get(e.key) and catalog.BY_KEY[e.key].audio)]
        self.change(tr("Ton abtrennen"), fn)

    # ---- Schneiden --------------------------------------------------------------------------
    def split_at(self, clips, frame):
        ids = [c.id for c in clips if c.start < frame < c.end]
        if not ids:
            return

        def fn(p):
            for i in ids:
                p.split(p.clip(i), frame)
        self.change(tr("Teilen"), fn)

    def split_playhead(self):
        p = self.project
        under = [c for c in p.clips if c.start < self.pos < c.end and not p.track(c.track).locked]
        sel = [c for c in under if c.id in self.selected]
        self.split_at(sel or under, self.pos)

    def delete_selected(self, ripple):
        ids = list(self.selected)
        if not ids:
            return

        def fn(p):
            for i in ids:
                c = p.clip(i)
                if c is None or p.track(c.track).locked:
                    continue
                if ripple:
                    p.ripple_delete(c)
                else:
                    p.clips.remove(c)
            validate_transitions(p)
        self.selected = []
        self.change(tr("Löschen und nachrücken") if ripple else tr("Löschen"), fn)

    def close_gap(self):
        t = next((t for t in self.project.tracks if not t.locked and
                  not any(c.start <= self.pos < c.end for c in self.project.clips_on(t.id))
                  and any(c.start > self.pos for c in self.project.clips_on(t.id))), None)
        if t:
            self.change(tr("Lücke schließen"), lambda p: p.close_gap(t.id, self.pos))

    def copy_clips(self):
        clips = [self.project.clip(i) for i in self.selected if self.project.clip(i)]
        if clips:
            base = min(c.start for c in clips)
            self.clipboard = [(c.start - base, copy.deepcopy(c)) for c in clips]
            self.say(tr("{v0} Clip(s) kopiert", v0=len(clips)))

    def paste_clips(self):
        if not self.clipboard:
            return
        new_ids = []

        def fn(p):
            for off, c in self.clipboard:
                n = copy.deepcopy(c)
                n.id = new_id()
                n.start = self.pos + off
                n.trans_in = {}
                for e in n.effects:
                    e.id = new_id()
                if p.track(n.track) is None:
                    continue
                p.make_room(n.track, n.start, n.end)
                p.clips.append(n)
                new_ids.append(n.id)
        self.change(tr("Einfügen"), fn)
        self.select(new_ids)

    def add_marker(self):
        self.change(tr("Marker"), lambda p: p.markers.append([self.pos, ""]))

    def focus_clip(self, c):
        self.select([c.id])
        if c.kind == "media":
            self.open_source(c.media)
            m = self.project.media_item(c.media)
            if m and m.kind != "image":
                self.mark_in, self.mark_out = c.inpoint, c.inpoint + round(c.length * abs(c.speed))
                self.monitor_seek(c.inpoint)

    def clip_menu(self, c, gpos, frame):
        m = QMenu(self)
        m.addAction(tr("Hier teilen"), lambda: self.split_at([c], frame))
        m.addAction(tr("Am Abspielkopf teilen"), self.split_playhead)
        m.addSeparator()
        m.addAction(tr("Kopieren"), self.copy_clips)
        m.addAction(tr("Löschen"), lambda: self.delete_selected(False))
        m.addAction(tr("Löschen und Lücke schließen"), lambda: self.delete_selected(True))
        m.addSeparator()
        if c.trans_in:
            m.addAction(tr("Übergang entfernen"), lambda: self.change(tr("Übergang entfernen"), lambda p: p.remove_transition(p.clip(c.id))))
        else:
            m.addAction(tr("Überblenden zum vorherigen Clip"), lambda: self.add_transition(c.id, "blende"))
        track = self.project.track(c.track)
        mi = self.project.media_item(c.media) if c.kind == "media" else None
        if mi and mi.has_audio and track and track.kind == "video" and not c.muted:
            m.addAction(tr("Ton abtrennen"), lambda: self.detach_audio(c.id))
        if mi and mi.kind != "image":
            sp = m.addMenu(tr("Tempo"))
            for v in (0.25, 0.5, 1.0, 1.5, 2.0, 4.0):
                sp.addAction(f"{v:g}×", lambda val=v: self.set_speed(c.id, val * (1 if c.speed > 0 else -1)))
            sp.addAction(tr("Rückwärts"), lambda: self.set_speed(c.id, -c.speed))
        m.addAction(tr("Stumm") if not c.muted else tr("Ton an"), lambda: self.change(tr("Stumm"), lambda p: setattr(p.clip(c.id), "muted", not p.clip(c.id).muted)))
        if c.effects:
            m.addSeparator()
            m.addAction(tr("Effekte kopieren"), lambda: setattr(self, "fx_clipboard", copy.deepcopy(c.effects)) or self.say(tr("Effekte kopiert")))
        if getattr(self, "fx_clipboard", None):
            def paste_fx(p):
                for i in self.selected:
                    cl = p.clip(i)
                    for e in copy.deepcopy(self.fx_clipboard):
                        e.id = new_id()
                        cl.effects.append(e)
            m.addAction(tr("Effekte einfügen"), lambda: self.change(tr("Effekte einfügen"), paste_fx))
        if mi:
            m.addSeparator()
            m.addAction(tr("In der Quelle öffnen"), lambda: self.focus_clip(c))
        m.exec(gpos)

    # ---- Projekt ----------------------------------------------------------------------------
    def confirm_discard(self):
        if not self.modified or not self.project.clips:
            return True
        b = QMessageBox.StandardButton
        r = QMessageBox.question(self, tr("Änderungen speichern?"), tr("Das Projekt hat ungespeicherte Änderungen."),
                                 b.Save | b.Discard | b.Cancel, b.Save)
        return r == b.Discard or (r == b.Save and self.save())

    def new_project(self):
        if not self.confirm_discard():
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Neues Projekt"))
        form = QFormLayout(dlg)
        name = QLineEdit(tr("Mein Film"))
        form.addRow(tr("Name"), name)
        preset = QComboBox()
        for key, label, *_ in PRESETS:
            preset.addItem(label, key)
        form.addRow(tr("Format"), preset)
        hint = QLabel(tr("Tipp: Ziehst du in ein leeres Projekt zuerst ein Video, passt sich das Format daran an."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        form.addRow(hint)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if not dlg.exec():
            return
        _, _, w, h, num, den = next(p for p in PRESETS if p[0] == preset.currentData())
        self.project = Project.new(name=name.text().strip() or tr("Mein Film"), width=w, height=h, fps_num=num, fps_den=den)
        self.path = None
        self.modified = False
        self.history = History()
        self.selected = []
        self.pos = 0
        self.refresh_library()
        self.after_change()

    def project_settings(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Projekteinstellungen"))
        form = QFormLayout(dlg)
        name = QLineEdit(self.project.name)
        form.addRow(tr("Name"), name)
        preset = QComboBox()
        cur = 0
        for i, (key, label, w, h, num, den) in enumerate(PRESETS):
            preset.addItem(label, key)
            if (w, h, num, den) == (self.project.width, self.project.height, self.project.fps_num, self.project.fps_den):
                cur = i
        preset.setCurrentIndex(cur)
        form.addRow(tr("Format"), preset)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec():
            _, _, w, h, num, den = next(p for p in PRESETS if p[0] == preset.currentData())
            self.change(tr("Projekteinstellungen"), lambda p: [setattr(p, k, v) for k, v in
                                                              (("name", name.text().strip() or p.name), ("width", w), ("height", h),
                                                               ("fps_num", num), ("fps_den", den))])
            self.update_preview_size()

    def open_dialog(self):
        if not self.confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, tr("Projekt öffnen"), str(Path.home() / "Videos"), tr("Cut-Projekt (*{v0})", v0=SUFFIX))
        if path:
            self.open_project(path)

    def open_project(self, path):
        try:
            self.project = Project.load(path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Cut", str(exc))
            return
        self.path = str(path)
        self.modified = False
        self.history = History()
        self.selected = []
        self.pos = 0
        self.proxy_action.blockSignals(True)
        self.proxy_action.setChecked(self.project.use_proxies)
        self.proxy_action.blockSignals(False)
        missing = [m.name for m in self.project.media if not os.path.exists(m.path)]
        if missing:
            QMessageBox.warning(self, tr("Dateien fehlen"), tr("Diese Dateien wurden nicht gefunden:\n{v0}", v0="\n".join(missing[:12])))
        for m in self.project.media:
            if os.path.exists(m.path):
                self.worker.visuals(m, self.project.fps)
        self.refresh_library()
        self.after_change()
        QTimer.singleShot(60, self.timeline.view.fit)

    def save(self):
        return self.write(self.path) if self.path else self.save_as()

    def save_as(self):
        start = str(Path.home() / "Videos" / (self.project.name + SUFFIX))
        path, _ = QFileDialog.getSaveFileName(self, tr("Projekt speichern"), start, tr("Cut-Projekt (*{v0})", v0=SUFFIX))
        if not path:
            return False
        if not path.endswith(SUFFIX):
            path += SUFFIX
        return self.write(path)

    def write(self, path):
        try:
            self.project.save(path)
        except OSError as exc:
            QMessageBox.warning(self, "Cut", str(exc))
            return False
        self.path = path
        self.modified = False
        self.say(tr("Gespeichert"))
        try:
            (data_dir() / "autosave.cutp").unlink()
        except OSError:
            pass
        self.after_change(reload=False)
        return True

    def autosave(self):
        if self.modified and self.project.clips:
            try:
                self.project.save(data_dir() / "autosave.cutp")
            except OSError:
                pass

    def offer_restore(self):
        auto = data_dir() / "autosave.cutp"
        if auto.exists() and QMessageBox.question(self, tr("Wiederherstellen?"),
                                                  tr("Cut wurde beim letzten Mal nicht ordentlich beendet. Das automatisch gesicherte Projekt öffnen?")) == QMessageBox.StandardButton.Yes:
            self.open_project(str(auto))
            self.path = None
            self.modified = True
            self.after_change(reload=False)

    # ---- Export -----------------------------------------------------------------------------
    def export_dialog(self):
        if not self.project.clips:
            self.say(tr("Die Zeitleiste ist noch leer."))
            return
        if self.export_proc is not None:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Exportieren"))
        dlg.setMinimumWidth(480)
        form = QFormLayout(dlg)
        preset = QComboBox()
        for key, (label, _suf, _p) in engine.PRESETS.items():
            preset.addItem(label, key)
        form.addRow(tr("Format"), preset)
        size = QComboBox()
        for h, label in EXPORT_SIZES:
            size.addItem(label, h)
        form.addRow(tr("Auflösung"), size)
        target = QLineEdit(str(Path.home() / "Videos" / (Path(self.path).stem if self.path else self.project.name)) + ".mp4")
        row = QHBoxLayout()
        row.addWidget(target, 1)
        browse = QPushButton(tr("Ändern …"))
        row.addWidget(browse)
        form.addRow(tr("Speichern als"), row)

        def fix_suffix():
            suf = engine.PRESETS[preset.currentData()][1]
            target.setText(str(Path(target.text()).with_suffix(suf)))
        preset.currentIndexChanged.connect(lambda _i: fix_suffix())

        def choose():
            p, _ = QFileDialog.getSaveFileName(dlg, tr("Exportieren"), target.text())
            if p:
                target.setText(p)
                fix_suffix()
        browse.clicked.connect(choose)
        info = QLabel(tr("Länge {v0} · Exportiert wird immer mit den Originaldateien (nicht den Proxy-Clips).",
                         v0=timecode(self.project.duration, self.project.fps, False)))
        info.setObjectName("hint")
        info.setWordWrap(True)
        form.addRow(info)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText(tr("Exportieren"))
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec():
            h = size.currentData()
            w = 0
            if h:
                w = round(self.project.width * h / self.project.height / 2) * 2
            self.start_export(target.text(), preset.currentData(), w, h)

    def start_export(self, target, preset, width=0, height=0, wait=False):
        melt = shutil.which("melt") or shutil.which("melt-7")
        if melt is None:
            QMessageBox.warning(self, "Cut", tr("Der Export braucht „melt“ (Teil von MLT), das wurde nicht gefunden."))
            return False
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        self.export_tmp = tempfile.mkdtemp(prefix="cut-export-")
        xml = Path(self.export_tmp) / "projekt.mlt"
        missing = engine.write_xml(self.project, xml)
        if missing:
            self.say(tr("Fehlende Dateien: {v0}", v0=", ".join(Path(m).name for m in missing[:3])))
        self.export_target = target
        self.export_total = max(1, self.project.duration)
        dlg = self.export_box = QDialog(self)
        dlg.setWindowTitle(tr("Export läuft"))
        dlg.setMinimumWidth(420)
        lay = QVBoxLayout(dlg)
        self.export_label = QLabel(tr("„{v0}“ wird erstellt …", v0=Path(target).name))
        lay.addWidget(self.export_label)
        self.export_bar = QProgressBar()
        self.export_bar.setRange(0, 100)
        lay.addWidget(self.export_bar)
        bb = QHBoxLayout()
        bb.addStretch(1)
        self.export_open = QPushButton(tr("Ordner öffnen"))
        self.export_open.setVisible(False)
        self.export_open.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(target).parent))))
        bb.addWidget(self.export_open)
        self.export_cancel = QPushButton(tr("Abbrechen"))
        self.export_cancel.clicked.connect(self.cancel_export)
        bb.addWidget(self.export_cancel)
        lay.addLayout(bb)
        proc = self.export_proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyRead.connect(self._export_progress)
        proc.finished.connect(self._export_done)
        proc.start(melt, engine.melt_args(xml, target, preset, width, height))
        if not self.selftest:
            dlg.show()
        if wait:
            proc.waitForFinished(600000)
            self._export_done(proc.exitCode(), None)
            return os.path.exists(target)
        return True

    def _export_progress(self):
        text = bytes(self.export_proc.readAll()).decode(errors="ignore")
        for part in text.replace("\r", "\n").splitlines():
            if "percentage:" in part:
                try:
                    self.export_bar.setValue(int(part.rsplit("percentage:", 1)[1].strip()))
                except ValueError:
                    pass

    def _export_done(self, code, _status):
        if self.export_proc is None:
            return
        self.export_proc = None
        shutil.rmtree(getattr(self, "export_tmp", ""), ignore_errors=True)
        if code == 0 and os.path.exists(self.export_target):
            self.export_bar.setValue(100)
            self.export_label.setText(tr("Fertig: {v0}", v0=Path(self.export_target).name))
            self.export_open.setVisible(True)
            self.export_cancel.setText(tr("Schließen"))
            self.export_cancel.clicked.disconnect()
            self.export_cancel.clicked.connect(self.export_box.close)
        else:
            self.export_label.setText(tr("Der Export ist fehlgeschlagen."))
            self.export_cancel.setText(tr("Schließen"))
            self.export_cancel.clicked.disconnect()
            self.export_cancel.clicked.connect(self.export_box.close)

    def cancel_export(self):
        if self.export_proc is not None:
            proc, self.export_proc = self.export_proc, None
            proc.kill()
            proc.waitForFinished(2000)
            try:
                os.remove(self.export_target)
            except OSError:
                pass
        self.export_box.close()

    # ---- Fenster ----------------------------------------------------------------------------
    def show_shortcuts(self):
        text = "\n".join((
            tr("Leertaste – Abspielen/Pause"), tr("J / K / L – rückwärts / anhalten / vorwärts (mehrfach = schneller)"),
            tr("← / → – ein Bild, mit Umschalt eine Sekunde"), tr("↑ / ↓ – vorheriger / nächster Schnitt"),
            tr("S oder Strg+B – am Abspielkopf teilen"), tr("Entf – löschen, Umschalt+Entf – löschen und nachrücken"),
            tr("V / X / Y – Auswahl / Rasierklinge / Slip"), tr("N – Einrasten ein/aus"), tr("M – Marker"),
            tr("I / O – Ein-/Auspunkt in der Quelle"), tr("+ / − / Z – Zoom / ganze Zeitleiste"),
            tr("Strg+Mausrad – Zeitleiste zoomen"), tr("F – Monitor im Vollbild"), tr("Strg+Z / Strg+Umschalt+Z – Rückgängig / Wiederholen")))
        QMessageBox.information(self, tr("Tastenkürzel"), text)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        proj = [p for p in paths if p.endswith(SUFFIX)]
        if proj and self.confirm_discard():
            self.open_project(proj[0])
            return
        files = [p for p in paths if Path(p).suffix.lower() in media.VIDEO | media.AUDIO | media.IMAGE]
        if files:
            self.import_files(files)

    def closeEvent(self, e):
        if self.export_proc is not None and QMessageBox.question(
                self, tr("Export läuft"), tr("Der Export wird abgebrochen. Trotzdem beenden?")) != QMessageBox.StandardButton.Yes:
            e.ignore()
            return
        if not self.selftest and not self.confirm_discard():
            e.ignore()
            return
        if self.export_proc is not None:
            self.export_proc.kill()
        try:
            (data_dir() / "autosave.cutp").unlink()
        except OSError:
            pass
        self.preview.close()
        e.accept()


def selftest(win):
    """Für den Build: Test-Medien erzeugen, schneiden, Effekte, Titel, Übergang, Export."""
    import subprocess
    tmp = Path(tempfile.mkdtemp(prefix="cut-test-"))
    a, b = tmp / "a.mp4", tmp / "b.mp4"
    for path, src in ((a, "testsrc2=size=640x360:rate=30"), (b, "smptebars=size=640x360:rate=30")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", "sine=frequency=330",
                        "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)],
                       check=True, timeout=60)
    items = [media.probe(a, 30), media.probe(b, 30)]
    win.project = Project.new(width=640, height=360)
    for it in items:
        win.project.media.append(it)
    v1 = win.project.video_tracks()[-1]
    win.add_media_clip(items[0].id, v1, 0)
    win.add_media_clip(items[1].id, v1, items[0].duration)
    c2 = win.project.clips_on(v1.id)[1]
    win.add_transition(c2.id, "kreis")
    assert win.project.clip(c2.id).trans_in, "Übergang fehlt"
    win.add_effect(c2.id, "eq")
    win.add_effect(c2.id, "farbrad")
    win.add_title("unterzeile", None, 10)
    win.seek(40)
    win.split_playhead()
    assert len(win.project.clips) >= 4, "Teilen"
    win.undo(True)
    win.undo(False)
    out = tmp / "film.mp4"
    ok = win.start_export(str(out), "mp4_klein", wait=True)
    assert ok and out.stat().st_size > 10000, "Export"
    shutil.rmtree(tmp, ignore_errors=True)
    print("Cut: Selbsttest bestanden")


def main():
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Cut")
    app.setOrganizationName("Creative OS")
    app.setDesktopFileName("creative-cut")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    args = sys.argv[1:]
    test = "--selftest" in args
    win = CutWindow(selftest=test)
    win.show()
    if test:
        app.processEvents()
        try:
            selftest(win)
        finally:
            win.preview.close()
        return 0
    projects = [a for a in args if a.endswith(SUFFIX)]
    files = [a for a in args if not a.startswith("-") and not a.endswith(SUFFIX)]
    if projects:
        win.open_project(projects[0])
    elif files:
        win.import_files(files)
    else:
        QTimer.singleShot(300, win.offer_restore)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
