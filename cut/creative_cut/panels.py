"""Linke Seite: Medien, Effekte, Übergänge und Titel – alles per Ziehen in die Zeitleiste."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

from PySide6.QtCore import QMimeData, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMenu, QPushButton,
    QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import catalog
from .style import CLIP_AUDIO, CLIP_IMAGE, CLIP_VIDEO, ICONS, icon
from .timeline import MIME_EFFECT, MIME_MEDIA, MIME_TITLE, MIME_TRANSITION, timecode

THUMB = QSize(132, 76)


def _drag(widget, mime, value, pixmap=None):
    md = QMimeData()
    md.setData(mime, value.encode())
    d = QDrag(widget)
    d.setMimeData(md)
    if pixmap is not None and not pixmap.isNull():
        d.setPixmap(pixmap.scaled(96, 54, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
    d.exec(Qt.DropAction.CopyAction)


class DragList(QListWidget):
    def __init__(self, mime):
        super().__init__()
        self.mime = mime
        self.setDragEnabled(True)

    def startDrag(self, _actions):
        it = self.currentItem()
        if it is not None:
            _drag(self, self.mime, it.data(Qt.ItemDataRole.UserRole), it.icon().pixmap(THUMB))


class DragTree(QTreeWidget):
    def __init__(self, mime):
        super().__init__()
        self.mime = mime
        self.setDragEnabled(True)
        self.setHeaderHidden(True)
        self.setIndentation(12)

    def startDrag(self, _actions):
        it = self.currentItem()
        if it is not None and it.data(0, Qt.ItemDataRole.UserRole):
            _drag(self, self.mime, it.data(0, Qt.ItemDataRole.UserRole))


def media_icon(item, thumb, fps):
    """Kachel: Vorschaubild (oder farbige Fläche) mit Dauer unten rechts."""
    pm = QPixmap(THUMB)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRect(0, 0, THUMB.width(), THUMB.height())
    base = QColor(CLIP_AUDIO if item.kind == "audio" else CLIP_IMAGE if item.kind == "image" else CLIP_VIDEO)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(base)
    p.drawRoundedRect(r, 8, 8)
    if thumb is not None and not thumb.isNull():
        scaled = thumb.scaled(THUMB, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        p.save()
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(r.toRectF() if hasattr(r, "toRectF") else r, 8, 8)
        p.setClipPath(path)
        p.drawPixmap((THUMB.width() - scaled.width()) // 2, (THUMB.height() - scaled.height()) // 2, scaled)
        p.restore()
    else:
        icon(ICONS["music" if item.kind == "audio" else "image" if item.kind == "image" else "film"], 30, "#ffffff") \
            .paint(p, QRect(THUMB.width() // 2 - 15, THUMB.height() // 2 - 15, 30, 30))
    if item.duration:
        text = timecode(item.duration, fps, False)[3:] if item.duration < fps * 3600 else timecode(item.duration, fps, False)
        f = QFont()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(text) + 10
        box = QRect(THUMB.width() - tw - 5, THUMB.height() - 19, tw, 15)
        p.setBrush(QColor(0, 0, 0, 165))
        p.drawRoundedRect(box, 4, 4)
        p.setPen(QColor("#ffffff"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
    if item.proxy:
        p.setBrush(QColor(0, 0, 0, 165))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRect(5, 5, 42, 15), 4, 4)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRect(5, 5, 42, 15), Qt.AlignmentFlag.AlignCenter, "Proxy")
    p.end()
    return QIcon(pm)


class Library(QFrame):
    importRequested = Signal()
    mediaActivated = Signal(str)              # Doppelklick: in der Quelle ansehen
    mediaToTimeline = Signal(str)
    proxyRequested = Signal(str)
    mediaRemove = Signal(str)
    effectActivated = Signal(str)
    transitionActivated = Signal(str)
    titleActivated = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        lay.addWidget(self.tabs)
        self.filter_kind = ""
        self._build_media()
        self._build_effects()
        self._build_transitions()
        self._build_titles()

    @staticmethod
    def _search(placeholder):
        s = QLineEdit()
        s.setPlaceholderText(placeholder)
        s.addAction(icon(ICONS["search"], 14, "#9aa6c4"), QLineEdit.ActionPosition.LeadingPosition)
        s.setClearButtonEnabled(True)
        return s

    # ---- Medien -----------------------------------------------------------------------------
    def _build_media(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        top = QHBoxLayout()
        self.media_search = self._search(tr("Medien suchen"))
        self.media_search.textChanged.connect(self.apply_filter)
        top.addWidget(self.media_search, 1)
        add = QPushButton(tr("Importieren"))
        add.setObjectName("primary")
        add.setIcon(icon(ICONS["plus"], 14, "#12151b"))
        add.clicked.connect(self.importRequested)
        top.addWidget(add)
        lay.addLayout(top)
        chips = QHBoxLayout()
        self.chips = {}
        for key, label in (("", tr("Alle")), ("video", tr("Video")), ("audio", tr("Ton")), ("image", tr("Bilder"))):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(key == "")
            b.setStyleSheet("QPushButton { padding: 3px 9px; border-radius: 11px; }")
            b.clicked.connect(lambda _c=False, k=key: self.set_kind(k))
            chips.addWidget(b)
            self.chips[key] = b
        chips.addStretch(1)
        lay.addLayout(chips)
        self.media = DragList(MIME_MEDIA)
        self.media.setViewMode(QListView.ViewMode.IconMode)
        self.media.setIconSize(THUMB)
        self.media.setGridSize(QSize(THUMB.width() + 12, THUMB.height() + 34))
        self.media.setResizeMode(QListView.ResizeMode.Adjust)
        self.media.setMovement(QListView.Movement.Static)
        self.media.setWordWrap(True)
        self.media.setUniformItemSizes(True)
        self.media.setSpacing(2)
        self.media.itemDoubleClicked.connect(lambda it: self.mediaActivated.emit(it.data(Qt.ItemDataRole.UserRole)))
        self.media.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.media.customContextMenuRequested.connect(self._media_menu)
        lay.addWidget(self.media, 1)
        self.empty = QLabel(tr("Noch keine Medien.\nZiehe Videos, Musik oder Bilder hierher\noder klicke auf „Importieren“."))
        self.empty.setObjectName("hint")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.empty)
        self.tabs.addTab(w, tr("Medien"))

    def set_kind(self, kind):
        self.filter_kind = kind
        for k, b in self.chips.items():
            b.setChecked(k == kind)
        self.apply_filter()

    def apply_filter(self):
        text = self.media_search.text().lower()
        for i in range(self.media.count()):
            it = self.media.item(i)
            kind = it.data(Qt.ItemDataRole.UserRole + 1)
            it.setHidden(bool(text and text not in it.text().lower()) or bool(self.filter_kind and kind != self.filter_kind))

    def set_media(self, items, thumbs, fps):
        cur = self.media.currentItem().data(Qt.ItemDataRole.UserRole) if self.media.currentItem() else None
        self.media.clear()
        for m in items:
            it = QListWidgetItem(media_icon(m, thumbs.get(m.id), fps), m.name)
            it.setData(Qt.ItemDataRole.UserRole, m.id)
            it.setData(Qt.ItemDataRole.UserRole + 1, m.kind)
            it.setToolTip(f"{m.name}\n{m.width}×{m.height}  ·  {m.fps:g} " + tr("Bilder/s") if m.width else m.name)
            it.setSizeHint(QSize(THUMB.width() + 8, THUMB.height() + 30))
            self.media.addItem(it)
            if m.id == cur:
                self.media.setCurrentItem(it)
        self.empty.setVisible(not items)
        self.media.setVisible(bool(items))
        self.apply_filter()

    def _media_menu(self, pos):
        it = self.media.itemAt(pos)
        if it is None:
            return
        mid = it.data(Qt.ItemDataRole.UserRole)
        m = QMenu(self)
        m.addAction(tr("In der Quelle ansehen"), lambda: self.mediaActivated.emit(mid))
        m.addAction(tr("Am Abspielkopf einfügen"), lambda: self.mediaToTimeline.emit(mid))
        m.addAction(tr("Proxy-Clip erstellen (flüssige Vorschau)"), lambda: self.proxyRequested.emit(mid))
        m.addSeparator()
        m.addAction(tr("Aus dem Projekt entfernen"), lambda: self.mediaRemove.emit(mid))
        m.exec(self.media.mapToGlobal(pos))

    # ---- Effekte ----------------------------------------------------------------------------
    def _build_effects(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        self.fx_search = self._search(tr("Effekte suchen"))
        lay.addWidget(self.fx_search)
        self.fx = DragTree(MIME_EFFECT)
        cats = {}
        for e in catalog.EFFECTS:
            parent = cats.get(e.category)
            if parent is None:
                parent = cats[e.category] = QTreeWidgetItem(self.fx, [e.category])
                f = parent.font(0)
                f.setBold(True)
                parent.setFont(0, f)
                parent.setFlags(parent.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
            it = QTreeWidgetItem(parent, [e.name])
            it.setData(0, Qt.ItemDataRole.UserRole, e.key)
            it.setIcon(0, icon(ICONS["speaker" if e.audio else "fx"], 15, "#8fb3ff"))
            it.setToolTip(0, e.hint or e.name)
        self.fx.expandAll()
        self.fx.itemDoubleClicked.connect(lambda it, _c: it.data(0, Qt.ItemDataRole.UserRole)
                                          and self.effectActivated.emit(it.data(0, Qt.ItemDataRole.UserRole)))
        self.fx_search.textChanged.connect(self._filter_fx)
        lay.addWidget(self.fx, 1)
        hint = QLabel(tr("Auf einen Clip ziehen oder doppelklicken (wirkt auf den ausgewählten Clip)."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.tabs.addTab(w, tr("Effekte"))

    def _filter_fx(self, text):
        text = text.lower()
        for i in range(self.fx.topLevelItemCount()):
            cat = self.fx.topLevelItem(i)
            visible = 0
            for j in range(cat.childCount()):
                ch = cat.child(j)
                hide = bool(text) and text not in ch.text(0).lower()
                ch.setHidden(hide)
                visible += not hide
            cat.setHidden(visible == 0)

    # ---- Übergänge --------------------------------------------------------------------------
    def _build_transitions(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        self.trans = DragList(MIME_TRANSITION)
        self.trans.setViewMode(QListView.ViewMode.IconMode)
        self.trans.setIconSize(QSize(72, 44))
        self.trans.setGridSize(QSize(96, 82))
        self.trans.setResizeMode(QListView.ResizeMode.Adjust)
        self.trans.setMovement(QListView.Movement.Static)
        self.trans.setWordWrap(True)
        for key, name, _svc, props in catalog.TRANSITIONS:
            it = QListWidgetItem(self._transition_icon(key), name)
            it.setData(Qt.ItemDataRole.UserRole, key)
            self.trans.addItem(it)
        self.trans.itemDoubleClicked.connect(lambda it: self.transitionActivated.emit(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.trans, 1)
        hint = QLabel(tr("Auf den Anfang eines Clips ziehen: er wird mit dem Clip davor verbunden."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.tabs.addTab(w, tr("Übergänge"))

    @staticmethod
    def _transition_icon(key):
        pm = QPixmap(72, 44)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        a, b = QColor("#4f5be3"), QColor("#f9a35b")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(a)
        p.drawRoundedRect(0, 0, 72, 44, 7, 7)
        p.setBrush(b)
        if key == "blende":
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(0, 0, 72, 0)
            g.setColorAt(0, a)
            g.setColorAt(1, b)
            p.setBrush(g)
            p.drawRoundedRect(0, 0, 72, 44, 7, 7)
        elif key in ("wisch_links", "weich_links"):
            p.drawRect(36, 0, 36, 44)
        elif key == "wisch_rechts":
            p.drawRect(0, 0, 36, 44)
        elif key == "wisch_oben":
            p.drawRect(0, 22, 72, 22)
        elif key == "wisch_unten":
            p.drawRect(0, 0, 72, 22)
        elif key == "kreis":
            p.drawEllipse(22, 8, 28, 28)
        elif key == "raute":
            from PySide6.QtGui import QPolygon
            from PySide6.QtCore import QPoint
            p.drawPolygon(QPolygon([QPoint(36, 6), QPoint(52, 22), QPoint(36, 38), QPoint(20, 22)]))
        elif key == "jalousie":
            for x in range(0, 72, 12):
                p.drawRect(x, 0, 6, 44)
        elif key == "uhr":
            p.drawPie(14, 0, 44, 44, 90 * 16, -120 * 16)
        elif key == "schach":
            for y in range(0, 44, 11):
                for x in range(0, 72, 12):
                    if (x // 12 + y // 11) % 2:
                        p.drawRect(x, y, 12, 11)
        p.end()
        return QIcon(pm)

    # ---- Titel ------------------------------------------------------------------------------
    def _build_titles(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        self.titles = DragList(MIME_TITLE)
        self.titles.setIconSize(QSize(88, 50))
        for key, name, values in catalog.TITLE_TEMPLATES:
            it = QListWidgetItem(self._title_icon(values), name)
            it.setData(Qt.ItemDataRole.UserRole, key)
            it.setSizeHint(QSize(200, 60))
            self.titles.addItem(it)
        self.titles.itemDoubleClicked.connect(lambda it: self.titleActivated.emit(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.titles, 1)
        hint = QLabel(tr("Doppelklick: Titel am Abspielkopf auf der obersten freien Videospur. Text und Aussehen rechts ändern."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.tabs.addTab(w, tr("Titel"))

    @staticmethod
    def _title_icon(values):
        from . import titles as T
        img = T.render(dict(values), 352, 200)
        pm = QPixmap(352, 200)
        pm.fill(QColor("#2b3a7a"))
        p = QPainter(pm)
        p.drawImage(0, 0, img)
        p.end()
        return QIcon(pm.scaled(88, 50, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
