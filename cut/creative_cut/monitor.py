"""Monitor: großes Vorschaubild mit Laufleiste, Transportknöpfen, Ein-/Auspunkten für Quellclips."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout, QWidget

from .style import ICONS, color, icon
from .timeline import timecode


class Screen(QWidget):
    """Das Bild selbst, im richtigen Seitenverhältnis, mit dunklem Rand."""
    resized = Signal(QSize)
    doubleClicked = Signal()

    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.aspect = 16 / 9
        self.overlay = ""
        self.setMinimumSize(320, 180)

    def set_image(self, img):
        self.image = img
        self.update()

    def frame_rect(self):
        w, h = self.width(), self.height()
        if w / max(1, h) > self.aspect:
            fw, fh = h * self.aspect, h
        else:
            fw, fh = w, w / self.aspect
        return QRectF((w - fw) / 2, (h - fh) / 2, fw, fh)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0b0c12"))
        r = self.frame_rect()
        if not self.image.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(r, self.image)
        else:
            p.fillRect(r, QColor("#000000"))
        if self.overlay:
            p.setPen(QColor(255, 255, 255, 200))
            p.drawText(r.adjusted(14, 10, -14, -10), Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, self.overlay)
        p.end()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.resized.emit(self.frame_rect().size().toSize())

    def mouseDoubleClickEvent(self, _e):
        self.doubleClicked.emit()


class Scrubber(QWidget):
    """Laufleiste: Position ziehen; im Quell-Modus mit Ein- und Auspunkt."""
    seek = Signal(int)

    def __init__(self):
        super().__init__()
        self.length = 1
        self.pos = 0
        self.mark_in = None
        self.mark_out = None
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, pos, length, mark_in=None, mark_out=None):
        self.pos, self.length, self.mark_in, self.mark_out = pos, max(1, length), mark_in, mark_out
        self.update()

    def x_of(self, f):
        return 8 + (self.width() - 16) * f / self.length

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(8, 8, self.width() - 16, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color("#2a303d"))
        p.drawRoundedRect(track, 3, 3)
        if self.mark_in is not None or self.mark_out is not None:
            a = self.x_of(self.mark_in or 0)
            b = self.x_of(self.mark_out if self.mark_out is not None else self.length)
            p.setBrush(color("#2a3a5c"))
            p.drawRect(QRectF(a, 4, max(2, b - a), 14))
            p.setPen(QPen(color("#8fb3ff"), 2))
            p.drawLine(QPointF(a, 3), QPointF(a, 19))
            p.drawLine(QPointF(b, 3), QPointF(b, 19))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color("#8fb3ff"))
        p.drawRoundedRect(QRectF(8, 8, max(0, self.x_of(self.pos) - 8), 6), 3, 3)
        x = self.x_of(self.pos)
        p.setBrush(QColor("#e5484d"))
        p.drawEllipse(QPointF(x, 11), 6, 6)
        p.end()

    def _emit(self, x):
        self.seek.emit(int(max(0, min(self.length - 1, (x - 8) / max(1, self.width() - 16) * self.length))))

    def mousePressEvent(self, e):
        self._emit(e.position().x())

    def mouseMoveEvent(self, e):
        if e.buttons():
            self._emit(e.position().x())


class Monitor(QFrame):
    seekRequested = Signal(int)
    playToggled = Signal()
    stepRequested = Signal(int)
    jumpRequested = Signal(str)          # start | end
    markIn = Signal()
    markOut = Signal()
    insertSource = Signal()
    modeChanged = Signal(str)
    qualityChanged = Signal(int)          # Teiler: 1, 2, 4
    fullscreen = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setContentsMargins(12, 8, 12, 0)
        self.mode_timeline = QPushButton(tr("Zeitleiste"))
        self.mode_source = QPushButton(tr("Quelle"))
        for b in (self.mode_timeline, self.mode_source):
            b.setCheckable(True)
            b.setMinimumHeight(28)
            head.addWidget(b)
        self.mode_timeline.setChecked(True)
        self.mode_timeline.clicked.connect(lambda: self.modeChanged.emit("timeline"))
        self.mode_source.clicked.connect(lambda: self.modeChanged.emit("source"))
        self.caption = QLabel("")
        self.caption.setObjectName("muted")
        head.addSpacing(8)
        head.addWidget(self.caption, 1)
        self.quality = QComboBox()
        self.quality.addItem(tr("Vorschau: voll"), 1)
        self.quality.addItem(tr("Vorschau: halb"), 2)
        self.quality.addItem(tr("Vorschau: viertel"), 4)
        self.quality.setCurrentIndex(1)
        self.quality.currentIndexChanged.connect(lambda _i: self.qualityChanged.emit(self.quality.currentData()))
        head.addWidget(self.quality)
        lay.addLayout(head)
        self.screen = Screen()
        self.screen.doubleClicked.connect(self.fullscreen)
        lay.addWidget(self.screen, 1)
        self.scrub = Scrubber()
        self.scrub.seek.connect(self.seekRequested)
        sl = QHBoxLayout()
        sl.setContentsMargins(8, 0, 8, 0)
        sl.addWidget(self.scrub)
        lay.addLayout(sl)
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 0, 12, 0)
        self.tc = QLabel("00:00:00:00")
        self.tc.setObjectName("bigTimecode")
        self.tc.setMinimumWidth(120)
        bar.addWidget(self.tc)
        bar.addStretch(1)
        self.btn_in = self._tool("in", tr("Einpunkt (I)"), self.markIn)
        self.btn_out = self._tool("out", tr("Auspunkt (O)"), self.markOut)
        bar.addWidget(self.btn_in)
        bar.addSpacing(6)
        bar.addWidget(self._tool("start", tr("Zum Anfang (Pos1)"), lambda: self.jumpRequested.emit("start")))
        bar.addWidget(self._tool("prev", tr("Ein Bild zurück (←)"), lambda: self.stepRequested.emit(-1)))
        self.play = QToolButton()
        self.play.setObjectName("play")
        self.play.setIcon(icon(ICONS["play"], 18, "#12151b", fill="#12151b"))
        self.play.setIconSize(QSize(18, 18))
        self.play.setFixedSize(38, 34)
        self.play.setToolTip(tr("Abspielen/Pause (Leertaste)"))
        self.play.setAccessibleName(tr("Abspielen"))
        self.play.clicked.connect(self.playToggled)
        bar.addWidget(self.play)
        bar.addWidget(self._tool("next", tr("Ein Bild vor (→)"), lambda: self.stepRequested.emit(1)))
        bar.addWidget(self._tool("end", tr("Zum Ende (Ende)"), lambda: self.jumpRequested.emit("end")))
        bar.addSpacing(6)
        bar.addWidget(self.btn_out)
        self.btn_insert = QPushButton(tr("In Zeitleiste"))
        self.btn_insert.setToolTip(tr("Ausschnitt zwischen Ein- und Auspunkt am Abspielkopf einfügen"))
        self.btn_insert.clicked.connect(self.insertSource)
        bar.addWidget(self.btn_insert)
        bar.addStretch(1)
        self.total = QLabel("00:00:00:00")
        self.total.setObjectName("timecode")
        self.total.setMinimumWidth(110)
        self.total.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bar.addWidget(self.total)
        bar.addWidget(self._tool("fullscreen", tr("Vollbild (F)"), self.fullscreen))
        lay.addLayout(bar)
        self.set_mode("timeline")

    def _tool(self, name, tip, slot):
        b = QToolButton()
        b.setIcon(icon(ICONS[name], 18, fill="#dce6ff" if name in ("start", "end", "prev", "next") else "none"))
        b.setIconSize(QSize(18, 18))
        b.setFixedSize(32, 32)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.clicked.connect(slot)
        return b

    def set_mode(self, mode):
        self.mode_timeline.setChecked(mode == "timeline")
        self.mode_source.setChecked(mode == "source")
        for w in (self.btn_in, self.btn_out, self.btn_insert):
            w.setVisible(mode == "source")

    def set_playing(self, on):
        self.play.setIcon(icon(ICONS["pause" if on else "play"], 18, "#12151b", fill="#12151b"))
        self.play.setAccessibleName(tr("Pause") if on else tr("Abspielen"))

    def set_position(self, pos, length, fps, mark_in=None, mark_out=None):
        self.tc.setText(timecode(pos, fps))
        self.total.setText(timecode(length, fps))
        self.scrub.set_state(pos, length, mark_in, mark_out)
