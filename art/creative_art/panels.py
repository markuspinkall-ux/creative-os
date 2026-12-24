"""Bedienelemente im klassischen Aufbau: Werkzeugleiste mit Farbfeldern, Lineale, Navigator,
Farbe, Farbfelder, Ebenen und Protokoll."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import math
import tempfile
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QSlider,
    QSpinBox, QToolButton, QVBoxLayout, QWidget,
)

try:  # Design (Graphit/Porzellan) und Akzentfarbe von Gibeon OS
    from creative_look import themed as T
except ImportError:
    def T(value):
        return value


def svg_icon(shape, size=24, color="#dce6ff", width=1.7):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">'
           f'<g fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" '
           f'stroke-linecap="round">{shape}</g></svg>')
    pixmap = QPixmap()
    pixmap.loadFromData(T(svg).encode(), "SVG")
    return QIcon(pixmap)


EYE = '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'


def indicator_files():
    """Augen-Symbole für die Sichtbarkeit in der Ebenenliste (Qt-Stylesheets brauchen Dateien)."""
    folder = Path(tempfile.gettempdir()) / "gibeon-art"
    folder.mkdir(exist_ok=True)
    on = folder / "auge.svg"
    off = folder / "auge-aus.svg"
    on.write_text(T(f'<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24">'
                    f'<g fill="none" stroke="#dce6ff" stroke-width="1.8">{EYE}</g></svg>'), encoding="utf-8")
    off.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18"/>', encoding="utf-8")
    return on.as_posix(), off.as_posix()


class Header(QLabel):
    """Schmale Titelleiste einer Palette."""

    def __init__(self, text):
        super().__init__(text)
        self.setObjectName("paletteHead")


# ---- Werkzeugleiste ---------------------------------------------------------------------------

class ColorWell(QWidget):
    """Vorder- und Hintergrundfarbe wie in klassischen Bildprogrammen: oben links Vordergrund,
    unten rechts Hintergrund, Pfeil tauscht (X), kleines Symbol setzt Schwarz/Weiß (D)."""
    foregroundClicked = Signal()
    backgroundClicked = Signal()
    swapRequested = Signal()
    resetRequested = Signal()

    def __init__(self):
        super().__init__()
        self.foreground = QColor("#000000")
        self.background = QColor("#ffffff")
        self.setFixedSize(54, 54)
        self.setToolTip(tr("Vordergrund- und Hintergrundfarbe – X tauscht, D setzt Schwarz/Weiß"))
        self.setAccessibleName(tr("Vordergrund- und Hintergrundfarbe"))

    def set_colors(self, foreground, background):
        self.foreground, self.background = QColor(foreground), QColor(background)
        self.update()

    def paintEvent(self, _event):
        with QPainter(self) as p:
            frame = QColor(T("#8993a6"))
            p.setPen(QPen(frame, 1))
            p.setBrush(self.background)
            p.drawRect(20, 20, 26, 26)
            p.setPen(QPen(QColor(T("#1c2029")), 2))
            p.drawRect(5, 5, 26, 26)
            p.setPen(QPen(frame, 1))
            p.setBrush(self.foreground)
            p.drawRect(6, 6, 24, 24)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor(T("#9aa6c4")), 1.4)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(37, 3, 12, 12), 0, 90 * 16)     # Tauschen
            p.drawLine(QPointF(49, 9), QPointF(47, 7))
            p.drawLine(QPointF(43, 3), QPointF(45, 5))
            p.setPen(QPen(frame, 1))
            p.setBrush(QColor("#ffffff"))
            p.drawRect(7, 43, 6, 6)
            p.setBrush(QColor("#000000"))
            p.drawRect(3, 39, 6, 6)

    def mousePressEvent(self, event):
        x, y = event.position().x(), event.position().y()
        if x >= 34 and y <= 18:
            self.swapRequested.emit()
        elif x <= 16 and y >= 36:
            self.resetRequested.emit()
        elif x <= 32 and y <= 32:
            self.foregroundClicked.emit()
        elif x >= 18 and y >= 18:
            self.backgroundClicked.emit()


class ToolBox(QWidget):
    """Zweispaltige Werkzeugleiste, darunter die Farbfelder."""

    def __init__(self, actions):
        super().__init__()
        self.setObjectName("toolbox")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 8, 6, 8)
        layout.setSpacing(8)
        grip = QFrame()
        grip.setObjectName("grip")
        grip.setFixedHeight(5)
        layout.addWidget(grip)
        grid = QGridLayout()
        grid.setSpacing(2)
        self.buttons = []
        for index, action in enumerate(actions):
            if action is None:          # Trennlinie zwischen Werkzeuggruppen
                continue
            button = QToolButton()
            button.setDefaultAction(action)
            button.setAutoRaise(True)
            button.setIconSize(QSize(18, 18))
            button.setFixedSize(30, 28)
            button.setAccessibleName(action.text())
            grid.addWidget(button, len(self.buttons) // 2, len(self.buttons) % 2)
            self.buttons.append(button)
        layout.addLayout(grid)
        self.colors = ColorWell()
        layout.addWidget(self.colors, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)


# ---- Lineale ----------------------------------------------------------------------------------

STEPS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000)


class Ruler(QWidget):
    THICK = 18

    def __init__(self, orientation, canvas):
        super().__init__()
        self.horizontal = orientation == Qt.Orientation.Horizontal
        self.canvas = canvas
        if self.horizontal:
            self.setFixedHeight(self.THICK)
        else:
            self.setFixedWidth(self.THICK)
        self.setObjectName("ruler")

    def paintEvent(self, _event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(T("#171a22")))
            line = QColor(T("#2a303d"))
            p.setPen(line)
            if self.horizontal:
                p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
            else:
                p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
            zoom = self.canvas.zoom
            origin = self.mapFromGlobal(self.canvas.mapToGlobal(QPoint(0, 0)))
            start = origin.x() if self.horizontal else origin.y()
            length = self.width() if self.horizontal else self.height()
            step = next((s for s in STEPS if s * zoom >= 52), STEPS[-1])
            minor = step / 5 if step >= 5 else step / 2
            font = QFont(self.font())
            font.setPixelSize(9)
            p.setFont(font)
            text = QColor(T("#9aa6c4"))
            first = math.floor(-start / zoom / minor) * minor
            value = first
            while start + value * zoom <= length:
                pos = round(start + value * zoom)
                major = abs(value / step - round(value / step)) < 1e-6
                size = self.THICK - 3 if major else 5
                p.setPen(text if major else line.darker(140))
                if self.horizontal:
                    p.drawLine(pos, self.height() - size, pos, self.height() - 1)
                    if major:
                        p.drawText(pos + 3, 10, f"{int(value)}")
                else:
                    p.drawLine(self.width() - size, pos, self.width() - 1, pos)
                    if major:
                        p.save()
                        p.translate(1, pos + 3)
                        p.rotate(-90)
                        p.drawText(-30, 0, 30, 10, Qt.AlignmentFlag.AlignRight, f"{int(value)}")
                        p.restore()
                value += minor
            hover = self.canvas.hover
            if hover is not None:
                p.setPen(QPen(QColor(T("#8fb3ff")), 1))
                pos = round(start + (hover.x() if self.horizontal else hover.y()) * zoom)
                if self.horizontal:
                    p.drawLine(pos, 0, pos, self.height())
                else:
                    p.drawLine(0, pos, self.width(), pos)


# ---- Navigator --------------------------------------------------------------------------------

class NavigatorView(QWidget):
    """Kleines Gesamtbild mit rotem Rahmen um den sichtbaren Ausschnitt; Klicken und Ziehen
    verschiebt den Ausschnitt."""
    moveTo = Signal(QPointF)        # Bildpunkt, der in die Mitte soll

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(120)
        self.thumb = QPixmap()
        self.image_size = QSize(1, 1)
        self.view = QRectF()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Klicken oder ziehen, um den Ausschnitt zu verschieben"))

    def set_image(self, image):
        self.image_size = image.size()
        box = self.contentsRect().size() - QSize(12, 12)
        self.thumb = QPixmap.fromImage(image.scaled(box, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
        self.update()

    def set_view(self, rect):
        self.view = QRectF(rect)
        self.update()

    def _frame(self):
        size = self.thumb.size()
        return QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                     size.width(), size.height())

    def paintEvent(self, _event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(T("#101218")))
            if self.thumb.isNull():
                return
            frame = self._frame()
            for y in range(frame.top(), frame.bottom(), 8):       # Schachbrett für Transparenz
                for x in range(frame.left(), frame.right(), 8):
                    if ((x - frame.left()) // 8 + (y - frame.top()) // 8) % 2:
                        p.fillRect(QRect(x, y, 8, 8).intersected(frame), QColor("#d6d9e0"))
                    else:
                        p.fillRect(QRect(x, y, 8, 8).intersected(frame), QColor("#ffffff"))
            p.drawPixmap(frame.topLeft(), self.thumb)
            if not self.view.isEmpty():
                scale = frame.width() / max(1, self.image_size.width())
                r = QRectF(frame.left() + self.view.left() * scale, frame.top() + self.view.top() * scale,
                           self.view.width() * scale, self.view.height() * scale).intersected(QRectF(frame))
                p.setPen(QPen(QColor("#e5383b"), 2))
                p.drawRect(r.adjusted(1, 1, -1, -1))

    def _emit(self, position):
        frame = self._frame()
        if frame.width() <= 0:
            return
        scale = self.image_size.width() / frame.width()
        self.moveTo.emit(QPointF((position.x() - frame.left()) * scale, (position.y() - frame.top()) * scale))

    def mousePressEvent(self, event):
        self._emit(event.position())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._emit(event.position())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized = True


# ---- Farbe ------------------------------------------------------------------------------------

class ColorPanel(QWidget):
    """Regler für Rot, Grün und Blau der Vordergrundfarbe, dazu der Hex-Wert."""
    colorPicked = Signal(QColor)

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(5)
        self.color = QColor("#000000")
        self.sliders, self.spins = [], []
        for key in "RGB":
            row = QHBoxLayout()
            label = QLabel(key)
            label.setFixedWidth(12)
            label.setStyleSheet("QLabel { font-weight: bold; }")
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 255)
            slider.setAccessibleName({"R": tr("Rot"), "G": tr("Grün"), "B": tr("Blau")}[key])
            spin = QSpinBox()
            spin.setRange(0, 255)
            spin.setFixedWidth(52)
            spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            spin.valueChanged.connect(self._changed)
            row.addWidget(label)
            row.addWidget(slider, 1)
            row.addWidget(spin)
            layout.addLayout(row)
            self.sliders.append(slider)
            self.spins.append(spin)
        row = QHBoxLayout()
        row.addWidget(QLabel("#"))
        self.hex = QLineEdit()
        self.hex.setMaxLength(6)
        self.hex.setFixedWidth(76)
        self.hex.setAccessibleName(tr("Farbwert als Hex"))
        self.hex.editingFinished.connect(self._hex)
        row.addWidget(self.hex)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)
        self._quiet = False
        self.set_color(self.color)

    def set_color(self, color):
        self.color = QColor(color)
        self._quiet = True
        for spin, value in zip(self.spins, (color.red(), color.green(), color.blue())):
            spin.setValue(value)
        self._quiet = False
        self._style()

    def _style(self):
        c = self.color
        ends = (((0, c.green(), c.blue()), (255, c.green(), c.blue())),
                ((c.red(), 0, c.blue()), (c.red(), 255, c.blue())),
                ((c.red(), c.green(), 0), (c.red(), c.green(), 255)))
        for slider, (a, b) in zip(self.sliders, ends):
            slider.setStyleSheet(
                "QSlider::groove:horizontal { height: 8px; border: 1px solid #3a4252; border-radius: 2px; "
                f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgb{a}, stop:1 rgb{b}); }}"
                "QSlider::handle:horizontal { width: 8px; margin: -4px 0; background: #ffffff; "
                "border: 1px solid #12151b; border-radius: 2px; }")
        self.hex.setText(c.name()[1:].upper())

    def _changed(self):
        if self._quiet:
            return
        self.color = QColor(*(spin.value() for spin in self.spins))
        self._style()
        self.colorPicked.emit(self.color)

    def _hex(self):
        color = QColor("#" + self.hex.text().strip())
        if color.isValid() and color != self.color:
            self.set_color(color)
            self.colorPicked.emit(color)


SWATCHES = ("#000000 #ffffff #ff3b30 #ff9500 #ffcc00 #34c759 #00c7be #32ade6 #1d3b8f #5856d6 #af52de "
            "#ff2d55 #a2845e #8e8e93 #404040 #808080 #c0c0c0 #7f1d1d #b45309 #a16207 #166534 #0f766e "
            "#0369a1 #1e3a8a #4c1d95 #831843 #5b4636 #d6d3d1 #fde2e4 #fff1c1 #dcfce7 #dbeafe #ede9fe "
            "#ffe4c4 #f5deb3 #2b3a7a #e98a6a #f6c98c #3b2f5c #241f42 #ffe3a8 #6b7f3a").split()


class SwatchPanel(QWidget):
    """Feste Farbfelder: Linksklick setzt die Vordergrund-, Rechtsklick die Hintergrundfarbe."""
    foregroundPicked = Signal(QColor)
    backgroundPicked = Signal(QColor)

    def __init__(self):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(10, 10, 10, 10)
        grid.setSpacing(3)
        for index, name in enumerate(SWATCHES):
            button = QToolButton()
            button.setFixedSize(18, 18)
            button.setToolTip(tr("{v0} – Linksklick: Vordergrund, Rechtsklick: Hintergrund", v0=name))
            button.setAccessibleName(name)
            button.setStyleSheet(f"QToolButton {{ background: {name}; border: 1px solid #5a6171; border-radius: 2px; }}"
                                 "QToolButton:hover { border: 1px solid #dce6ff; }")
            button.clicked.connect(lambda _c=False, n=name: self.foregroundPicked.emit(QColor(n)))
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            button.customContextMenuRequested.connect(lambda _p, n=name: self.backgroundPicked.emit(QColor(n)))
            grid.addWidget(button, index // 14, index % 14)
        grid.setRowStretch(len(SWATCHES) // 14 + 1, 1)


# ---- Ebenen -----------------------------------------------------------------------------------

def layer_thumbnail(layer, size=QSize(36, 26)):
    """Vorschau einer Ebene auf Schachbrett, eingepasst in size."""
    pixmap = QPixmap(size)
    pixmap.fill(QColor("#ffffff"))
    with QPainter(pixmap) as p:
        for y in range(0, size.height(), 5):
            for x in range(0, size.width(), 5):
                if (x // 5 + y // 5) % 2:
                    p.fillRect(x, y, 5, 5, QColor("#d6d9e0"))
        image = layer.rendered().scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
        p.drawImage((size.width() - image.width()) // 2, (size.height() - image.height()) // 2, image)
        p.setPen(QColor("#8993a6"))
        p.drawRect(0, 0, size.width() - 1, size.height() - 1)
    return QIcon(pixmap)


class HistoryList(QListWidget):
    """Protokoll: erster Eintrag ist der Ausgangszustand, danach jeder Schritt.
    Rückgängig gemachte Schritte stehen blass darunter; ein Klick springt zu jedem Stand."""
    jump = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("history")
        self.itemClicked.connect(lambda item: self.jump.emit(item.data(Qt.ItemDataRole.UserRole)))

    def show_history(self, start, done, undone):
        self.blockSignals(True)
        self.clear()
        icon = svg_icon('<path d="M4 20c3 0 4-2 4-4l9-11 2 2-11 9c-2 0-4 1-4 4z"/>', 16)
        for index, name in enumerate([start] + done + undone):
            item = QListWidgetItem(icon if index else svg_icon('<rect x="4" y="5" width="16" height="14"/>', 16), name)
            item.setData(Qt.ItemDataRole.UserRole, index)
            if index > len(done):
                item.setForeground(QColor(T("#6f7a92")))
            self.addItem(item)
        self.setCurrentRow(len(done))
        self.scrollToItem(self.currentItem())
        self.blockSignals(False)
